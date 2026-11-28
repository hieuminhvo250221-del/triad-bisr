"""TRIAD-M: several memories behind one analyser, with pooled spare words and one ECC budget.

The memories share one codeword width and one analysis window.  They tile a power-of-two
*virtual* address space: memory m occupies [base_m, base_m + words_m) and every base is a
multiple of the memory's size.  The self-repair core sees that space as one memory whose address
partitions are the windows of all memories, so the allocator is `hwmodel.allocate` on the virtual
memory (docs/09_multi_memory.md).  This module maps fault maps and results between the two views
and provides the reference scheme with one independent self-repair block per memory.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Optional, Sequence

from .hwmodel import SAT, HwConfig, HwResult, allocate, analyse_window, effective

RawMap = Mapping[int, int]  # local word address -> bitmask over the physical bits


@dataclass(frozen=True)
class MultiConfig:
    words: tuple[int, ...] = (512, 256, 256)  # words per memory, in virtual-address order
    code_bits: int = 30
    win: int = 16  # words per analysis window (address partition)
    rows: int = 2  # pooled spare words

    def __post_init__(self) -> None:
        if self.win < 1 or self.win & (self.win - 1):
            raise ValueError("window size must be a power of two")
        base = 0
        for n in self.words:
            if n < self.win or n & (n - 1):
                raise ValueError(f"memory size {n} must be a power of two of at least one window")
            if base % n:
                raise ValueError(f"memory of {n} words would start at {base}, which is not a multiple of its size")
            base += n
        if base == 0 or base & (base - 1):
            raise ValueError(f"the memories must fill a power-of-two address space, not {base} words")

    @property
    def bases(self) -> tuple[int, ...]:
        out, base = [], 0
        for n in self.words:
            out.append(base)
            base += n
        return tuple(out)

    @property
    def total(self) -> int:
        return sum(self.words)

    @property
    def virtual(self) -> HwConfig:
        """The single memory the shared analyser sees."""
        return HwConfig(self.total, self.code_bits, (self.total // self.win).bit_length() - 1, self.rows)

    def local(self, m: int, rows: int) -> HwConfig:
        """Memory m with its own self-repair block and `rows` private spare words."""
        return HwConfig(self.words[m], self.code_bits, (self.words[m] // self.win).bit_length() - 1, rows)


@dataclass(frozen=True)
class MultiResult:
    repairable: bool
    ecc_words: int
    steer: tuple[tuple[tuple[Optional[int], Optional[int]], ...], ...]  # per memory, per window (c0, c1)
    spare_words: tuple[frozenset[int], ...]  # per memory, local addresses


def to_virtual(raws: Sequence[RawMap], cfg: MultiConfig) -> dict[int, int]:
    if len(raws) != len(cfg.words):
        raise ValueError("one fault map per memory")
    out: dict[int, int] = {}
    for base, n, raw in zip(cfg.bases, cfg.words, raws):
        for w, m in raw.items():
            if not 0 <= w < n:
                raise ValueError(f"word {w} outside a memory of {n} words")
            if m:
                out[base + w] = m
    return out


def from_virtual(res: HwResult, cfg: MultiConfig) -> MultiResult:
    steer = tuple(tuple(res.steer[b // cfg.win:(b + n) // cfg.win]) for b, n in zip(cfg.bases, cfg.words))
    spare = tuple(frozenset(a - b for a in res.spare_words if b <= a < b + n) for b, n in zip(cfg.bases, cfg.words))
    return MultiResult(res.repairable, res.ecc_words, steer, spare)


def allocate_multi(raws: Sequence[RawMap], cfg: MultiConfig, budget: int) -> MultiResult:
    """Pooled allocation: `cfg.rows` spare words and `budget` ECC-reliant words for all memories."""
    return from_virtual(allocate(to_virtual(raws, cfg), cfg.virtual, budget), cfg)


def allocate_split(raws: Sequence[RawMap], cfg: MultiConfig, rows: Sequence[int], budgets: Sequence[int]) -> MultiResult:
    """Reference: memory m has its own block with rows[m] spare words and budget budgets[m]."""
    parts = [allocate(raw, cfg.local(m, rows[m]), budgets[m]) for m, raw in enumerate(raws)]
    return MultiResult(all(p.repairable for p in parts), min(SAT, sum(p.ecc_words for p in parts)),
                       tuple(p.steer for p in parts), tuple(p.spare_words for p in parts))


def check_multi(raws: Sequence[RawMap], cfg: MultiConfig, budget: int, res: MultiResult,
                rows: Optional[int] = None) -> bool:
    """Independent validation of a claimed repair on the per-memory view."""
    if not res.repairable:
        return True
    if sum(len(s) for s in res.spare_words) > (cfg.rows if rows is None else rows):
        return False
    ecc = 0
    for n, raw, steer, spare in zip(cfg.words, raws, res.steer, res.spare_words):
        if len(steer) != n // cfg.win or any(not 0 <= w < n for w in spare):
            return False
        for w, m in raw.items():
            if w in spare:
                continue
            v = effective(m, steer[w // cfg.win], cfg.code_bits)
            if v & (v - 1):
                return False
            ecc += v != 0
    return ecc == res.ecc_words and ecc <= budget


def window_costs(raw: RawMap, cfg: HwConfig) -> list[list[int]]:
    """Per window of one memory: e[q] = minimum ECC words if the window receives q spare words."""
    windows = [{w: m for w, m in raw.items() if w // cfg.win == p and m} for p in range(cfg.parts)]
    return [analyse_window(window, cfg)[0] for window in windows]


def min_ecc(costs: Iterable[Sequence[int]], rows: int) -> int:
    """Minimum total number of ECC words over the given windows with at most `rows` spare words
    (the first pass of `hwmodel.allocate`; SAT = not repairable)."""
    best = [0] * (rows + 1)
    for e in costs:
        best = [min(min(SAT, best[r - q] + e[q]) for q in range(r + 1)) for r in range(rows + 1)]
    return best[rows]
