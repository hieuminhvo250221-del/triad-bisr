"""Functional simulation of the three-pass self-repair on a memory with faults beyond stuck-at (experiment E4).

The golden model `hwmodel.allocate` works on a static fault map.  Here the memory is simulated cell by cell, so
that transition faults, coupling faults and address-decoder faults behave as they would under March C-, and the
three passes of rtl/bisr_ctrl.v are replayed in the order of the hardware:
  pass 1  per partition: raw March C- -> bitmap of failing bits -> e_p(q) -> dynamic programme
  pass 2  per partition, last to first: raw March again, steering option for the granted q, spare words
  audit   raw March C- over the WHOLE memory with one solid background, after the repair is programmed: every
          failing read is classified through the steering entry of its partition (a word that has a spare word
          is ignored); one effective faulty bit = the word relies on ECC and enters a store of at most 31
          addresses (seeded with the planned ECC words of pass 2); two or more = verification failure
  pass 3  March C- through steering, spare words and ECC on the whole memory; a corrected read (rd_ce)
          also enters the store.  More distinct words in the store than the budget K = fail code 3.
Fault semantics (identical in tb/sram_fault_model.v):
  stuck-at     applied when a word is read: (stored & ~sa0) | sa1
  transition   a cell in `tf_up` cannot go 0 -> 1, a cell in `tf_down` cannot go 1 -> 0 (decided against the stored bit)
  coupling     after a write, for every coupling fault in list order whose aggressor cell changed to `dir`:
               kind "in" inverts the stored victim bit, kind "id" sets it to `val`; no cascading.
               kind "st" acts on reads: while the stored aggressor bit equals `dir`, the victim bit reads as `val`.
  alias        every access to address a goes to row alias[a] instead (the row of a itself is never reached)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from . import ecc
from .hwmodel import SAT, HwConfig, analyse_window, classify, effective


@dataclass(frozen=True)
class Coupling:
    kind: str     # "in", "id" or "st"
    aw: int       # aggressor word, bit
    ab: int
    dir: int      # aggressor value after the transition ("in", "id") or aggressor state ("st")
    vw: int       # victim word, bit
    vb: int
    val: int = 0  # forced victim value ("id", "st")


@dataclass
class Faults:
    sa0: dict[int, int] = field(default_factory=dict)
    sa1: dict[int, int] = field(default_factory=dict)
    tf_up: dict[int, int] = field(default_factory=dict)
    tf_down: dict[int, int] = field(default_factory=dict)
    coupling: list[Coupling] = field(default_factory=list)
    alias: dict[int, int] = field(default_factory=dict)


class Memory:
    def __init__(self, words: int, pw: int, faults: Faults) -> None:
        self.words, self.pw, self.f = words, pw, faults
        self.mem = [0] * words
        self.by_aggr: dict[int, list[Coupling]] = {}
        for c in faults.coupling:
            if c.kind != "st":
                self.by_aggr.setdefault(c.aw, []).append(c)
        self.st_by_victim: dict[int, list[Coupling]] = {}
        for c in faults.coupling:
            if c.kind == "st":
                self.st_by_victim.setdefault(c.vw, []).append(c)

    def write(self, addr: int, value: int) -> None:
        a = self.f.alias.get(addr, addr)
        old = self.mem[a]
        up, down = self.f.tf_up.get(a, 0), self.f.tf_down.get(a, 0)
        new = (value & ~(up & ~old)) | (old & down & ~value)   # blocked rises stay 0, blocked falls stay 1
        self.mem[a] = new
        changed = old ^ new
        for c in self.by_aggr.get(a, ()):
            if changed >> c.ab & 1 and (new >> c.ab & 1) == c.dir:
                if c.kind == "in":
                    self.mem[c.vw] ^= 1 << c.vb
                else:
                    self.mem[c.vw] = self.mem[c.vw] & ~(1 << c.vb) | c.val << c.vb

    def read(self, addr: int) -> int:
        a = self.f.alias.get(addr, addr)
        v = (self.mem[a] & ~self.f.sa0.get(a, 0)) | self.f.sa1.get(a, 0)
        for c in self.st_by_victim.get(a, ()):
            if (self.mem[c.aw] >> c.ab & 1) == c.dir:
                v = v & ~(1 << c.vb) | c.val << c.vb
        return v


def bgpat(b: int, width: int) -> int:
    """Data background of rtl/mbist_march.v: 0 = all zeros; k >= 1: bit i = not bit (k-1) of i."""
    return 0 if b == 0 else sum(1 << i for i in range(width) if not i >> (b - 1) & 1)


def march(base: int, length: int, nbg: int, width: int, write, read, each=None) -> dict[int, int]:
    """March C- as in mbist_march: returns address -> OR of (expected ^ read) over every failing read.
    `each(addr, diff)` is called for every failing read, in order (the audit pass classifies reads one by one)."""
    full = (1 << width) - 1
    diff: dict[int, int] = {}
    for bg in range(nbg):
        p0 = bgpat(bg, width)
        p1 = ~p0 & full
        # element: (reads?, expected, writes?, written, descending)
        for rd, exp, wr, val, down in ((0, 0, 1, p0, 0), (1, p0, 1, p1, 0), (1, p1, 1, p0, 0), (1, p0, 1, p1, 1),
                                       (1, p1, 1, p0, 1), (1, p0, 0, 0, 0)):
            for i in range(length):
                a = base + (length - 1 - i if down else i)
                if rd:
                    d = read(a) ^ exp
                    if d:
                        diff[a] = diff.get(a, 0) | d
                        if each is not None:
                            each(a, d)
                if wr:
                    write(a, val)
    return diff


STORE = 31   # entries of the ECC-word store (rtl/ecc_audit.v): cfg_k is 5 bits, so K <= 31


@dataclass
class BistResult:
    passed: bool
    code: int                      # 0 ok, 1 not repairable within the budget, 2 verification failed, 3 budget exceeded in the audit or in pass 3
    ecc_words: int                 # stat_ecc_words = max(planned, counted)
    steer: tuple
    spare_order: tuple[int, ...]
    observed1: dict[int, int]      # fault map seen in pass 1
    observed2: dict[int, int]      # fault map seen in pass 2 (empty if pass 2 did not run)
    verify_fail: dict[int, int]    # addresses that failed pass 3 (logical diff or 1 << dw for an uncorrectable word)
    planned: int = 0               # best_total of pass 1
    counted: int = 0               # distinct ECC-reliant words in the store (STORE + 1 = overflow)
    audit_multi: bool = False      # the audit saw a read with two or more effective faulty bits
    store: tuple[int, ...] = ()    # the store, in insertion order


class Datapath:
    """Write and read through steering, spare words and ECC (rtl/triad_datapath.v), on a faulty memory."""

    def __init__(self, mem: Memory, cfg: HwConfig, dw: int, steer, spare_order) -> None:
        self.mem, self.cfg, self.dw = mem, cfg, dw
        self.cols = ecc.COLUMNS if dw == 24 else ecc.CODE32[1]
        self.steer = steer
        self.sw = {a: 0 for a in spare_order}

    def write(self, addr: int, data: int) -> None:
        cw = self.cfg.code_bits
        code = ecc.encode(data & (1 << self.dw) - 1, self.cols)
        phys = code
        for sp, col in enumerate(self.steer[addr // self.cfg.win]):
            if col is not None:
                phys |= (code >> col & 1) << (cw + sp)
        self.mem.write(addr, phys)
        if addr in self.sw:
            self.sw[addr] = code

    def read(self, addr: int) -> tuple[int, bool, bool]:
        cw = self.cfg.code_bits
        if addr in self.sw:
            code = self.sw[addr]
            self.mem.read(addr)
        else:
            phys = self.mem.read(addr)
            code = phys & (1 << cw) - 1
            for sp, col in enumerate(self.steer[addr // self.cfg.win]):
                if col is not None:
                    code = code & ~(1 << col) | (phys >> (cw + sp) & 1) << col
        return ecc.decode(code, self.cols)



def run_bist(mem: Memory, cfg: HwConfig, dw: int, budget: int, nbg: int = 6) -> tuple[BistResult, Optional[Datapath]]:
    pw = cfg.code_bits + 2
    none = tuple((None, None) for _ in range(cfg.parts))
    obs1: dict[int, int] = {}
    best = [0] * (cfg.rows + 1)
    choice = []
    for p in range(cfg.parts):                                   # pass 1
        win = march(p * cfg.win, cfg.win, nbg, pw, mem.write, mem.read)
        obs1.update(win)
        e, _ = analyse_window(win, cfg)
        new, pick = [], []
        for r in range(cfg.rows + 1):
            val, arg = SAT, 0
            for q in range(r + 1):
                cand = min(SAT, best[r - q] + e[q])
                if cand < val:
                    val, arg = cand, q
            new.append(val)
            pick.append(arg)
        best = new
        choice.append(pick)
    total = best[cfg.rows]
    obs2: dict[int, int] = {}
    steer = list(none)
    spare: list[int] = []
    seeds: list[int] = []
    if obs1:
        if total > budget:
            return BistResult(False, 1, total, none, (), obs1, {}, {}, total), None
        r = cfg.rows
        for p in range(cfg.parts - 1, -1, -1):                   # pass 2
            q = choice[p][r]
            win = march(p * cfg.win, cfg.win, nbg, pw, mem.write, mem.read)
            obs2.update(win)
            e, best_opt = analyse_window(win, cfg)
            if e[q] == SAT:                                      # the fault map changed between the passes
                return BistResult(False, 1, total, none, (), obs1, obs2, {}, total), None
            r -= q
            steer[p] = best_opt[q]
            multi, single = classify(win, steer[p], cfg.code_bits)
            spare += (multi + single[:q - len(multi)])[: cfg.rows - len(spare)]
            seeds += single[max(0, q - len(multi)):]      # single-fault words left to the ECC by the plan
    # ECC-word store: seeded with the planned ECC words of pass 2 (hardware order), then fed by the audit and pass 3
    store: list[int] = list(seeds)
    over = [False]
    amulti = [False]

    def insert(a: int) -> None:
        if a in store:
            return
        if len(store) < STORE:
            store.append(a)
        else:
            over[0] = True          # a 32nd distinct word: more than any budget allows

    def counted() -> int:
        return STORE + 1 if over[0] else len(store)

    def result(passed: bool, code: int, bad: dict) -> BistResult:
        return BistResult(passed, code, max(total, counted()), tuple(steer), tuple(spare), obs1, obs2, bad,
                          total, counted(), amulti[0], tuple(store))

    spare_set = set(spare)

    def audit(a: int, d: int) -> None:   # one failing raw read of the audit pass
        if a in spare_set:
            return
        v = effective(d, steer[a // cfg.win], cfg.code_bits)
        if v & (v - 1):
            amulti[0] = True
        elif v:
            insert(a)

    march(0, cfg.words, 1, pw, mem.write, mem.read, audit)      # audit: raw, whole memory, one solid background
    if amulti[0]:
        return result(False, 2, {}), None
    if counted() > budget:
        return result(False, 3, {}), None

    dp = Datapath(mem, cfg, dw, tuple(steer), spare)

    def rd(a: int) -> int:                                       # pass 3: an uncorrectable word counts as a mismatch
        data, ce, ue = dp.read(a)
        if ce:
            insert(a)
        return data | (1 << dw if ue else 0)

    bad = march(0, cfg.words, nbg, dw, dp.write, rd)
    if bad:
        return result(False, 2, bad), None
    if counted() > budget:
        return result(False, 3, {}), None
    return result(True, 0, {}), dp


def traffic(dp: Datapath, rng, ops: int) -> dict:
    """Random user traffic after a passing BIST: wrong data, uncorrectable reads, and the words the ECC corrected."""
    words = dp.cfg.words
    ref = {}
    wrong = ue_n = 0
    corrected: set[int] = set()
    for a in range(words):
        ref[a] = rng.getrandbits(dp.dw)
        dp.write(a, ref[a])
    for _ in range(ops):
        a = rng.randrange(words)
        if rng.random() < 0.5:
            ref[a] = rng.getrandbits(dp.dw)
            dp.write(a, ref[a])
        else:
            data, ce, ue = dp.read(a)
            wrong += (data != ref[a]) and not ue
            ue_n += ue
            if ce:
                corrected.add(a)
    return dict(wrong=wrong, uncorrectable=ue_n, corrected=sorted(corrected))
