"""Lifetime model of a repaired memory: stuck cells that appear in the field, under five maintenance policies.

A die leaves production repaired by `hwmodel.allocate` under the ECC budget K.  During its life new stuck cells
arrive as a Poisson process, uniformly over all words and all physical bits (code bits and the two spare
columns).  The same arrival sequence is given to every policy (common random numbers):

  ecc_only        nothing happens in the field; single hard faults stay on the ECC
  scrub           periodic scrubbing rewrites soft errors; hard faults stay on the ECC
  reboot          the power-on BIST runs every `boot_h` hours and re-allocates everything exactly
                  (spare columns, spare words, budget K), as at production
  promote         TRIAD-L: scrubbing finds a word with one hard fault and moves it to a free spare word
  promote_reboot  both

Events and what is counted (see docs/07_reliability.md, lifetime section):
  * A word in use (not mapped to a spare word) that holds one effective hard fault relies on the ECC.  The time
    such words spend in that state is accumulated in `ecc_word_hours`; the soft-error DUE rate follows from it
    as in `reliability.fit` (one upset in the other n-1 bits while the hard fault is active).
  * A second effective hard fault in a word in use is counted as an uncorrectable error at its arrival
    (`kind == "double"`).  This is conservative for every policy alike: both faults need not be active at once.
  * At a power-on BIST the accumulated fault map is re-allocated; if it is not repairable within the budget the
    die fails there (`kind == "boot"`).  A BIST is simulated only at the first power-on after a new fault,
    because the allocation is a function of the fault map alone.
  * Promotion: a stuck cell is visible only while the stored bit differs from the stuck value.  It is active at
    arrival with probability `activation`, otherwise it becomes active at a later rewrite of the word (rewrites
    are Poisson with mean distance `rewrite_h`, each activates with the same probability).  The scrubber finds it
    at most `scrub_h` later; the model promotes exactly `scrub_h` after the first activation if a spare word is
    free at that moment.
Not modelled: intermittent faults, hard failures of the spare-word flip-flops, line or cluster failures in the
field, repair of spare columns between power-on runs (the hardware does not do it either).
"""
from __future__ import annotations

import heapq
import math
import random
from dataclasses import dataclass
from math import comb
from typing import Optional, Sequence

from . import hwmodel
from .hwmodel import HwConfig
from .reliability import lam_per_bit_hour

RawMap = dict[int, int]
BOOT, DETECT, FAULT = 0, 1, 2  # processing order of simultaneous events


@dataclass(frozen=True)
class Policy:
    name: str
    scrub: bool
    promote: bool
    reboot: bool


POLICIES = (
    Policy("ecc_only", False, False, False),
    Policy("scrub", True, False, False),
    Policy("reboot", False, False, True),
    Policy("promote", True, True, False),
    Policy("promote_reboot", True, True, True),
)
BY_NAME = {p.name: p for p in POLICIES}


@dataclass(frozen=True)
class LifeParams:
    hours: float = 87_600.0      # ten years
    hard_mean: float = 2.0       # expected number of new stuck cells over `hours`, all words x physical bits
    budget: int = 8              # K, as at production
    activation: float = 0.5      # probability that a stuck cell disagrees with the stored bit
    rewrite_h: float = 24.0      # mean time between rewrites of a word with new data
    scrub_h: float = 1.0         # scrub period
    boot_h: float = 720.0        # distance between power-on BIST runs (policies with reboot)


@dataclass(frozen=True)
class Arrival:
    t: float
    word: int
    bit: int        # physical bit: code bits, then the two spare columns
    delay: float    # time from arrival to the first activation of this stuck cell


@dataclass(frozen=True)
class Outcome:
    t_fail: Optional[float]      # None: survived `hours`
    kind: str                    # "", "double" or "boot"
    ecc_word_hours: float        # word-hours spent relying on the ECC for a hard fault, up to failure or end
    t_alarm: Optional[float]     # first time more than K words rely on the ECC
    e_end: int                   # words relying on the ECC at failure or end
    promoted: int
    rebists: int


def sample_arrivals(rng: random.Random, cfg: HwConfig, prm: LifeParams) -> list[Arrival]:
    out: list[Arrival] = []
    if prm.hard_mean <= 0:
        return out
    rate = prm.hard_mean / prm.hours
    t = rng.expovariate(rate)
    while t <= prm.hours:
        word, bit = rng.randrange(cfg.words), rng.randrange(cfg.code_bits + 2)
        delay = 0.0 if rng.random() < prm.activation else rng.expovariate(prm.activation / prm.rewrite_h)
        out.append(Arrival(t, word, bit, delay))
        t += rng.expovariate(rate)
    return out


class Allocator:
    """`hwmodel.allocate` with the per-window analysis memoised.

    A new stuck cell changes one window, and every policy re-allocates the same maps, so most windows repeat.
    The body repeats `hwmodel.allocate` line by line; `test_lifecycle.py` checks that the results are equal.
    """

    def __init__(self, cfg: HwConfig, limit: int = 200_000) -> None:
        self.cfg, self.limit = cfg, limit
        self.cache: dict[tuple, tuple[list[int], list]] = {}

    def analyse(self, window: dict[int, int]) -> tuple[list[int], list]:
        key = tuple(sorted(window.items()))
        hit = self.cache.get(key)
        if hit is None:
            if len(self.cache) >= self.limit:
                self.cache.clear()
            hit = self.cache[key] = hwmodel.analyse_window(window, self.cfg)
        return hit

    def __call__(self, raw: RawMap, budget: int) -> hwmodel.HwResult:
        cfg, sat = self.cfg, hwmodel.SAT
        windows: list[dict[int, int]] = [{} for _ in range(cfg.parts)]
        for w in sorted(raw):
            if raw[w]:
                windows[w // cfg.win][w] = raw[w]
        best = [0] * (cfg.rows + 1)
        choice = []
        for window in windows:
            e, _ = self.analyse(window)
            new, pick = [], []
            for r in range(cfg.rows + 1):
                val, arg = sat, 0
                for q in range(r + 1):
                    cand = min(sat, best[r - q] + e[q])
                    if cand < val:
                        val, arg = cand, q
                new.append(val)
                pick.append(arg)
            best = new
            choice.append(pick)
        if best[cfg.rows] > budget:
            return hwmodel.HwResult(False, best[cfg.rows], tuple((None, None) for _ in windows), frozenset())
        steer: list = [None] * cfg.parts
        spare: list[int] = []
        r = cfg.rows
        for p in range(cfg.parts - 1, -1, -1):
            q = choice[p][r]
            r -= q
            steer[p] = self.analyse(windows[p])[1][q]
            multi, single = hwmodel.classify(windows[p], steer[p], cfg.code_bits)
            spare += multi + single[:q - len(multi)]
        return hwmodel.HwResult(True, best[cfg.rows], tuple(steer), frozenset(spare), tuple(spare))


def simulate(raw0: RawMap, cfg: HwConfig, arrivals: Sequence[Arrival], prm: LifeParams, pol: Policy,
             allocate: Optional[Allocator] = None) -> Outcome:
    if allocate is None:
        allocate = Allocator(cfg)
    raw = dict(raw0)
    res = allocate(raw, prm.budget)
    if not res.repairable:
        raise ValueError("the die is not repairable at production")
    steer = res.steer
    spare = set(res.spare_words)

    def faults(w: int) -> int:
        """Effective hard faults of word w as the user sees it (0 for a word served by a spare word)."""
        if w in spare:
            return 0
        return bin(hwmodel.effective(raw.get(w, 0), steer[w // cfg.win], cfg.code_bits)).count("1")

    single = {w for w in raw if faults(w) == 1}
    assert all(faults(w) <= 1 for w in raw)
    heap: list[tuple[float, int, int, int]] = []  # (time, kind, sequence, word or arrival index)
    seq = 0

    def push(t: float, kind: int, arg: int) -> None:
        nonlocal seq
        if t <= prm.hours:
            heapq.heappush(heap, (t, kind, seq, arg))
            seq += 1

    for i, a in enumerate(arrivals):
        push(a.t, FAULT, i)
    if pol.promote and len(spare) < cfg.rows:
        for w in sorted(single):
            push(prm.scrub_h, DETECT, w)
    boots: set[int] = set()
    now, word_hours = 0.0, 0.0
    t_fail: Optional[float] = None
    kind = ""
    t_alarm: Optional[float] = 0.0 if len(single) > prm.budget else None
    promoted = rebists = 0
    while heap:
        t, ev, _, arg = heapq.heappop(heap)
        word_hours += len(single) * (t - now)
        now = t
        if ev == FAULT:
            a = arrivals[arg]
            before = faults(a.word)
            raw[a.word] = raw.get(a.word, 0) | 1 << a.bit
            if pol.reboot:  # the next power-on BIST sees the new cell, whether or not it matters now
                k = math.floor(t / prm.boot_h) + 1
                if k not in boots:
                    boots.add(k)
                    push(k * prm.boot_h, BOOT, k)
            after = faults(a.word)
            if after >= 2:
                t_fail, kind = t, "double"
                break
            if after == 1 and before == 0:
                single.add(a.word)
                if pol.promote:
                    push(t + a.delay + prm.scrub_h, DETECT, a.word)
        elif ev == DETECT:
            if arg in single and len(spare) < cfg.rows:
                spare.add(arg)
                single.discard(arg)
                promoted += 1
        else:
            res = allocate(raw, prm.budget)
            rebists += 1
            if not res.repairable:
                t_fail, kind = t, "boot"
                break
            steer, spare = res.steer, set(res.spare_words)
            single = {w for w in raw if faults(w) == 1}
            if pol.promote and len(spare) < cfg.rows:
                for w in sorted(single):
                    push(t + prm.scrub_h, DETECT, w)
        if t_alarm is None and len(single) > prm.budget:
            t_alarm = t
    if t_fail is None:
        word_hours += len(single) * (prm.hours - now)
    return Outcome(t_fail, kind, word_hours, t_alarm, len(single), promoted, rebists)


def soft_due_fit(mean_word_hours: float, cfg: HwConfig, prm: LifeParams, pol: Policy, fit_per_mbit: float) -> float:
    """Life-averaged soft-error DUE rate in FIT, from the mean ECC word-hours of a policy.

    Main term: a word relying on the ECC fails on one upset in its other n-1 bits while the hard fault is active.
    Second term: two upsets in a clean word within the data lifetime (the scrub period with scrubbing, the
    rewrite distance without).
    """
    lam = lam_per_bit_hour(fit_per_mbit)
    n = cfg.code_bits
    tau = prm.scrub_h if pol.scrub else prm.rewrite_h
    used = prm.activation * (n - 1) * lam * mean_word_hours / prm.hours
    clean = cfg.words * comb(n, 2) * lam ** 2 * tau
    return (used + clean) * 1e9
