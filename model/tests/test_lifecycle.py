import math
import random
from dataclasses import replace

import pytest

from triad import hwmodel
from triad.hwmodel import HwConfig
from triad.defects import MIXES, Geometry, sample
from triad.lifecycle import (BY_NAME, POLICIES, Allocator, Arrival, LifeParams, sample_arrivals, simulate,
                             soft_due_fit)
from triad.reliability import fit

CFG = HwConfig(words=256, code_bits=30, pbits=4, rows=2)
PRM = LifeParams(hours=1000.0, hard_mean=2.0, budget=8, rewrite_h=24.0, scrub_h=1.0, boot_h=100.0)


def arr(t, word, bit, delay=0.0):
    return Arrival(t, word, bit, delay)


def run(name, arrivals, raw0=None, prm=PRM):
    return simulate(raw0 or {}, CFG, arrivals, prm, BY_NAME[name])


def test_no_arrivals_matches_static_fit():
    # five single-fault words in window 2: two spare columns and two spare words leave one word on the ECC
    raw0 = {5: 1 << 3, 40: 1 << 7, 41: 1 << 9, 42: 1 << 11, 43: 1 << 13, 44: 1 << 15}
    res = hwmodel.allocate(raw0, CFG, 8)
    assert res.repairable and res.ecc_words == 1
    for pol in POLICIES:
        out = simulate(raw0, CFG, [], PRM, pol)
        assert out.t_fail is None and out.e_end == 1 and out.promoted == 0 and out.rebists == 0
        assert out.ecc_word_hours == pytest.approx(PRM.hours)
    # the life-averaged rate equals the static model with one consumed word and the same data lifetime
    for name, tau in (("ecc_only", PRM.rewrite_h), ("scrub", PRM.scrub_h)):
        got = soft_due_fit(PRM.hours, CFG, PRM, BY_NAME[name], 1000.0)
        ref = fit(1, 256, 1000.0, tau)
        idle_and_pair = ref["due"] + ref["sdc"]  # reference also counts the consumed word's own double upsets
        assert got == pytest.approx(idle_and_pair, rel=1e-3)


def test_second_fault_in_a_word():
    two = [arr(10.0, 7, 3), arr(500.0, 7, 9)]
    out = run("ecc_only", two)
    assert (out.t_fail, out.kind) == (500.0, "double")
    assert out.ecc_word_hours == pytest.approx(490.0)
    assert run("scrub", two) == out
    out = run("promote", two)            # found at 10 + 0 + 1 h, long before the second cell
    assert out.t_fail is None and out.promoted == 1 and out.e_end == 0
    assert out.ecc_word_hours == pytest.approx(1.0)
    out = run("promote", [arr(10.0, 7, 3, delay=600.0), arr(500.0, 7, 9)])  # still masked: not found in time
    assert (out.t_fail, out.kind, out.promoted) == (500.0, "double", 0)
    out = run("reboot", two)             # the power-on BIST at 100 h steers a spare column over bit 3
    assert out.t_fail is None and out.rebists == 2 and out.e_end == 0
    assert out.ecc_word_hours == pytest.approx(90.0 + 100.0)  # 10..100 h, then the second cell 500..600 h
    out = run("reboot", [arr(110.0, 7, 3), arr(150.0, 7, 9)])  # both inside one power-on interval
    assert (out.t_fail, out.kind, out.rebists) == (150.0, "double", 0)  # the BIST at 200 h comes too late


def test_same_cell_twice_and_unused_cells_are_harmless():
    out = run("ecc_only", [arr(1.0, 7, 3), arr(2.0, 7, 3), arr(3.0, 9, 30), arr(4.0, 9, 31)])
    assert out.t_fail is None and out.e_end == 1          # spare-column cells of word 9 are not in use


def test_spares_run_out():
    three = [arr(10.0, 1, 0), arr(20.0, 2, 1), arr(30.0, 3, 2)]
    out = run("promote", three)
    assert out.promoted == 2 and out.e_end == 1 and out.t_fail is None
    assert out.ecc_word_hours == pytest.approx(1.0 + 1.0 + 970.0)
    out = run("promote", three + [arr(40.0, 1, 5), arr(41.0, 2, 6)])  # words 1, 2 now sit in spare words
    assert out.t_fail is None
    out = run("promote", three + [arr(40.0, 3, 5)])
    assert (out.t_fail, out.kind) == (40.0, "double")


def test_fault_in_a_word_served_by_a_spare_word_counts_at_the_next_boot():
    raw0 = {16: 0b11}                     # two bits of one word: needs a spare word (or two columns)
    seq = [arr(10.0, 16, 4), arr(20.0, 16, 5), arr(30.0, 16, 6)]
    out = run("ecc_only", seq, raw0)
    res = hwmodel.allocate(raw0, CFG, 8)
    if 16 in res.spare_words:
        assert out.t_fail is None and out.e_end == 0
    else:                                  # repaired by two spare columns: bit 4 is single, bit 5 is double
        assert (out.t_fail, out.kind) == (20.0, "double")


def test_budget_at_boot():
    # five words of one window, five columns: two spare columns + two spare words leave one word on the ECC
    seq = [arr(1.0 + i, 32 + i, 2 * i) for i in range(5)]
    out = run("reboot", seq, prm=replace(PRM, budget=1))
    assert out.t_fail is None and out.e_end == 1 and out.rebists == 1
    out = run("reboot", seq, prm=replace(PRM, budget=0))
    assert (out.t_fail, out.kind) == (100.0, "boot")
    out = run("ecc_only", seq, prm=replace(PRM, budget=3))
    assert out.t_fail is None and out.t_alarm == 4.0 and out.e_end == 5
    out = run("promote_reboot", seq, prm=replace(PRM, budget=1))
    assert out.t_fail is None and out.e_end == 1 and out.promoted == 2


def test_promotion_never_hurts_on_the_same_arrivals():
    rng = random.Random(11)
    prm = replace(PRM, hard_mean=12.0)
    worse = 0
    for _ in range(3000):
        seq = sample_arrivals(rng, CFG, prm)
        a, b = simulate({}, CFG, seq, prm, BY_NAME["ecc_only"]), simulate({}, CFG, seq, prm, BY_NAME["promote"])
        ta = a.t_fail if a.t_fail is not None else math.inf
        tb = b.t_fail if b.t_fail is not None else math.inf
        assert tb >= ta
        assert b.ecc_word_hours <= a.ecc_word_hours + 1e-9 or tb > ta
        worse += tb > ta
    assert worse > 0


def test_ecc_only_failure_probability_matches_the_closed_form():
    # Poisson arrivals: every cell is hit independently with p = 1 - exp(-H / cells); a word fails when two of
    # its 30 code cells are hit (the two spare-column cells are unused on a die without production faults)
    h, trials = 6.0, 30000
    prm = replace(PRM, hard_mean=h)
    p = 1 - math.exp(-h / (256 * 32))
    word_ok = (1 - p) ** 30 + 30 * p * (1 - p) ** 29
    expect = 1 - word_ok ** 256
    rng = random.Random(5)
    fails = sum(simulate({}, CFG, sample_arrivals(rng, CFG, prm), prm, BY_NAME["ecc_only"]).t_fail is not None
                for _ in range(trials))
    sigma = math.sqrt(expect * (1 - expect) / trials)
    assert abs(fails / trials - expect) < 4 * sigma, (fails / trials, expect)


def test_arrivals_are_poisson_and_uniform():
    rng = random.Random(2)
    prm = replace(PRM, hard_mean=3.0)
    n, total, active = 20000, 0, 0
    for _ in range(n):
        seq = sample_arrivals(rng, CFG, prm)
        assert all(0 < a.t <= prm.hours and 0 <= a.word < 256 and 0 <= a.bit < 32 for a in seq)
        assert seq == sorted(seq, key=lambda a: a.t)
        total += len(seq)
        active += sum(a.delay == 0.0 for a in seq)
    assert abs(total / n - 3.0) < 4 * math.sqrt(3.0 / n)
    assert abs(active / total - 0.5) < 0.01


def test_memoised_allocator_equals_the_golden_model():
    rng = random.Random(9)
    geom = Geometry(256, 32, 2)
    for cfg in (CFG, HwConfig(256, 30, 3, 4), HwConfig(256, 30, 2, 1)):
        fast = Allocator(cfg, limit=50)        # small limit: the cache is flushed many times on the way
        seen = [0, 0]
        for _ in range(400):
            raw = sample(rng, geom, rng.randrange(0, 14), MIXES[rng.choice(["oehler_d2", "date06_logic", "mixed"])])
            for _ in range(rng.randrange(0, 4)):  # single cells on top, as the lifetime model adds them
                w = rng.randrange(256)
                raw[w] = raw.get(w, 0) | 1 << rng.randrange(32)
            budget = rng.choice([0, 2, 8])
            ref = hwmodel.allocate(raw, cfg, budget)
            assert fast(raw, budget) == ref
            seen[ref.repairable] += 1
        assert min(seen) > 30
