"""BIST time of the TRIAD-P sequencer in clock cycles (rtl/bisr_ctrl.v), for static fault maps.

The count is the one of tb/bist_time.sh: the clock periods from the one in which bist_start is
sampled until bist_done is high.  Every term is the time one state of the sequencer is held:

    March over n words, b backgrounds     25 * n * b + 1     (w0: 1 cycle a word, four read-write
                                                              elements: 5, r0: 4; one cycle for m_done)
    enumeration of one partition          (CW + 1)**2 + 4    (all pairs of steering choices, 4 stages)
    pass 1, one partition                 1 + March + 1 + enumeration + 1
    pass 2, one partition                 1 + March + 1 + enumeration + 1 + 4 * WIN   (two scans, 2 cycles a word)
    audit                                 1 + March(all words, one background) + 1
    pass 3                                1 + March(all words, NBG backgrounds) + 1

With SKIP_CLEAN = 1 a partition in which pass 1 saw no fault costs 1 + March + 1 in pass 1 (no
enumeration, no update of the dynamic programme) and one cycle in pass 2.

`bist_cycles` returns the shortest time.  The sequencer waits in AUD_END and P3_END until the ECC-word
store has taken its last event, which adds up to two cycles each when the last read of that March
reports one; `TAIL_MAX` bounds the sum.
"""
from __future__ import annotations

from typing import Iterable

from .hwmodel import HwConfig

TAIL_MAX = 4


def march_cycles(words: int, backgrounds: int) -> int:
    return 25 * words * backgrounds + 1


def enum_cycles(cfg: HwConfig) -> int:
    return (cfg.code_bits + 1) ** 2 + 4


def faulty_partitions(raw: Iterable[int], cfg: HwConfig) -> frozenset[int]:
    """Partitions that hold a faulty word; `raw` is any iterable of faulty word addresses."""
    return frozenset(w // cfg.win for w in raw)


def bist_cycles(cfg: HwConfig, nbg: int, faulty: Iterable[int], repairable: bool, skip_clean: bool = False) -> int:
    """Shortest BIST time for a static map with faults in the partitions `faulty`.

    `repairable` is the verdict of pass 1 (hwmodel.allocate(...).repairable); a map that pass 1 rejects
    ends in DECIDE, a fault-free map goes from DECIDE to the audit without pass 2.
    """
    faulty = frozenset(faulty)
    clean = cfg.parts - len(faulty)
    march, enum = march_cycles(cfg.win, nbg), enum_cycles(cfg)
    p1_full, p1_skip = 1 + march + 1 + enum + 1, 1 + march + 1
    p2_full, p2_skip = 1 + march + 1 + enum + 1 + 4 * cfg.win, 1
    skipped = clean if skip_clean else 0
    total = 1 + (cfg.parts - skipped) * p1_full + skipped * p1_skip + 1  # start, pass 1, DECIDE
    if faulty and not repairable:
        return total
    if faulty:
        total += (cfg.parts - skipped) * p2_full + skipped * p2_skip
    total += 1 + march_cycles(cfg.words, 1) + 1  # audit
    total += 1 + march_cycles(cfg.words, nbg) + 1  # pass 3
    return total


def skip_saving(cfg: HwConfig, nbg: int, faulty: Iterable[int], repairable: bool) -> int:
    """Cycles SKIP_CLEAN = 1 saves on this map; exact, because the waits of the store are the same."""
    faulty = frozenset(faulty)
    return bist_cycles(cfg, nbg, faulty, repairable) - bist_cycles(cfg, nbg, faulty, repairable, skip_clean=True)
