"""Transaction-level reference of one quiet in-field scrub pass (TRIAD-L, docs/10_infield.md).

Integration of known techniques (scrubbing, write-back and re-read to tell soft from hard errors,
moving a hard-fault word to a spare word); nothing here is claimed as new.  The reference follows the
FSM of rtl/scrub_ctrl.v for a pass without user traffic:

    first read of address a:  clean -> next;  uncorrectable -> event UE;  correctable -> write the
    corrected data back through the ordinary write path (encoder + steering) and read again;
    second read:  clean -> event SOFT;  uncorrectable -> UE;  still correctable (hard fault) ->
    promote to the next free spare word when `promote`, a spare word is free and `a` is not already
    spare-mapped (event PROMOTED), otherwise event HARD_ECC and count it.

State is the physical content of the array (PW bits per address, stuck-at masks applied on read), the
steering table and the ordered spare words (address -> stored codeword).  Words mapped to a spare word
run through the same procedure on the spare word's stored codeword.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .ecc import CODE32, COLUMNS, decode, encode

SOFT, PROMOTED, HARD_ECC, UE = 0, 1, 2, 3
KIND_NAMES = ("SOFT", "PROMOTED", "HARD_ECC", "UE")


@dataclass(frozen=True)
class ScrubCfg:
    words: int = 256
    dw: int = 24
    pbits: int = 4
    rows: int = 2  # spare words

    @property
    def columns(self) -> list[int]:
        return COLUMNS if self.dw == 24 else CODE32[1]

    @property
    def code_bits(self) -> int:
        return self.dw + (6 if self.dw == 24 else 7)

    @property
    def aw(self) -> int:
        return self.words.bit_length() - 1

    def part(self, a: int) -> int:
        return a >> (self.aw - self.pbits)


@dataclass
class ScrubState:
    cfg: ScrubCfg
    mem: list[int]  # stored value of every address, code_bits + 2 physical bits
    sa0: list[int] = field(default_factory=list)
    sa1: list[int] = field(default_factory=list)
    steer: tuple = ()  # per partition (c0, c1), None = spare column unused
    spares: list[tuple[int, int]] = field(default_factory=list)  # (address, codeword) in allocation order

    @classmethod
    def empty(cls, cfg: ScrubCfg) -> "ScrubState":
        return cls(cfg, [0] * cfg.words, [0] * cfg.words, [0] * cfg.words,
                   tuple((None, None) for _ in range(1 << cfg.pbits)), [])

    def copy(self) -> "ScrubState":
        return ScrubState(self.cfg, list(self.mem), list(self.sa0), list(self.sa1), self.steer, list(self.spares))

    # ---- the datapath, as in triad_ldp
    def spare_index(self, a: int) -> Optional[int]:
        for i, (addr, _) in enumerate(self.spares):
            if addr == a:
                return i
        return None

    def write(self, a: int, data: int) -> None:
        """Ordinary write of `data` (user write or scrub write-back)."""
        cfg = self.cfg
        code = encode(data, cfg.columns)
        phys = code
        for sp, col in enumerate(self.steer[cfg.part(a)]):
            if col is not None:
                phys = phys | (code >> col & 1) << (cfg.code_bits + sp)
        self.mem[a] = phys
        i = self.spare_index(a)
        if i is not None:
            self.spares[i] = (a, code)

    def read_code(self, a: int) -> int:
        cfg = self.cfg
        i = self.spare_index(a)
        if i is not None:
            return self.spares[i][1]
        phys = (self.mem[a] & ~self.sa0[a]) | self.sa1[a]
        code = phys & (1 << cfg.code_bits) - 1
        for sp, col in enumerate(self.steer[cfg.part(a)]):
            if col is not None:
                code = code & ~(1 << col) | (phys >> (cfg.code_bits + sp) & 1) << col
        return code

    def read(self, a: int) -> tuple[int, bool, bool]:
        return decode(self.read_code(a), self.cfg.columns)


@dataclass
class ScrubResult:
    events: list[tuple[int, int]]  # (address, kind) in order
    pass_ecc: int  # words left to ECC for a hard fault in this pass (stat_ecc_field)
    budget_alarm: bool
    soft: int  # stat_soft increment (saturation is applied by the caller)
    promoted: int
    ue_first: Optional[int]  # address of the first uncorrectable word


def scrub_pass(state: ScrubState, promote: bool, budget: int) -> ScrubResult:
    """Run one quiet pass over all addresses; `state` is updated in place."""
    cfg = state.cfg
    events: list[tuple[int, int]] = []
    pass_ecc = soft = promoted = 0
    ue_first: Optional[int] = None
    for a in range(cfg.words):
        data, ce, ue = state.read(a)
        if ue:
            events.append((a, UE))
            ue_first = a if ue_first is None else ue_first
            continue
        if not ce:
            continue
        state.write(a, data)
        data2, ce2, ue2 = state.read(a)
        if ue2:
            events.append((a, UE))
            ue_first = a if ue_first is None else ue_first
        elif not ce2:
            events.append((a, SOFT))
            soft += 1
        elif promote and len(state.spares) < cfg.rows and state.spare_index(a) is None:
            state.spares.append((a, encode(data2, cfg.columns)))
            events.append((a, PROMOTED))
            promoted += 1
        else:
            events.append((a, HARD_ECC))
            pass_ecc += 1
    return ScrubResult(events, pass_ecc, pass_ecc > budget, soft, promoted, ue_first)
