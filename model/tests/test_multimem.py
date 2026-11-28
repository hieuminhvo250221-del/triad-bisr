import random
from itertools import combinations

import pytest

from triad.core import Resources
from triad.defects import MIXES, Geometry, sample
from triad.hwmodel import SAT, allocate, effective
from triad.multimem import (MultiConfig, allocate_multi, allocate_split, check_multi, min_ecc, to_virtual,
                            window_costs)
from triad.oracle_ilp import solve_ilp
from triad.partitioned import solve_partitioned

WPR = {512: 4, 256: 2}


def chip(rng, cfg, n_defects, mix):
    """n_defects spread over the memories in proportion to their size."""
    counts = [0] * len(cfg.words)
    for m in rng.choices(range(len(cfg.words)), cfg.words, k=n_defects):
        counts[m] += 1
    return [sample(rng, Geometry(n, cfg.code_bits, WPR[n]), k, MIXES[mix]) for n, k in zip(cfg.words, counts)]


def test_layout_of_the_virtual_address_space():
    cfg = MultiConfig((512, 256, 256), rows=4)
    assert cfg.bases == (0, 512, 768) and cfg.total == 1024
    assert (cfg.virtual.words, cfg.virtual.parts, cfg.virtual.win, cfg.virtual.rows) == (1024, 64, 16, 4)
    assert cfg.local(0, 2).parts == 32 and cfg.local(1, 1).parts == 16
    assert to_virtual([{5: 1}, {5: 2}, {255: 4, 7: 0}], cfg) == {5: 1, 517: 2, 1023: 4}
    for bad in ((256, 512, 256), (512, 256), (256, 256, 256), (8, 8)):
        with pytest.raises(ValueError):
            MultiConfig(bad)
    with pytest.raises(ValueError):
        to_virtual([{512: 1}, {}, {}], cfg)


def test_pooled_allocation_matches_ilp_and_partition_solver():
    rng = random.Random(51)
    repaired = failed = 0
    for i in range(700):
        cfg = MultiConfig(rng.choice(((512, 256, 256), (256, 256), (256, 256, 256, 256))), rows=rng.choice((1, 2, 4, 6)))
        budget = rng.choice((0, 2, 8, 31))
        raws = chip(rng, cfg, rng.randint(1, 36), rng.choice(("cells", "mixed", "oehler_d2", "date06")))
        got = allocate_multi(raws, cfg, budget)
        assert check_multi(raws, cfg, budget, got)
        virt, res = to_virtual(raws, cfg), Resources(cfg.rows, 2, budget)
        ref = solve_ilp(virt, res, n_words=cfg.total, parts=cfg.virtual.parts)
        assert got.repairable == (ref is not None), (raws, cfg, budget)
        if i % 4 == 0:
            ref2 = solve_partitioned(virt, res, cfg.total, cfg.virtual.parts)
            assert (ref2 is None) == (ref is None) and (ref is None or ref2.ecc_words == ref.ecc_words)
        if got.repairable:
            assert got.ecc_words == ref.ecc_words, (raws, cfg, budget, got, ref)
            repaired += 1
        else:
            failed += 1
    assert repaired > 200 and failed > 100


def reference(raws, cfg, budget):
    """Exhaustive optimum on the per-memory view, spare columns possibly faulty (tiny memories)."""
    cols = [None] + list(range(cfg.code_bits))
    opts = [(a, b) for a in cols for b in cols if a is None or a != b]
    faulty = [(m, w) for m, raw in enumerate(raws) for w in sorted(raw)]
    best = None
    for n in range(min(cfg.rows, len(faulty)) + 1):
        for xs in map(set, combinations(faulty, n)):
            total = 0
            for m, raw in enumerate(raws):
                for p in range(cfg.words[m] // cfg.win):
                    part_best = None
                    for opt in opts:
                        ecc = 0
                        for w, mask in raw.items():
                            if w // cfg.win != p or (m, w) in xs:
                                continue
                            v = effective(mask, opt, cfg.code_bits)
                            if v & (v - 1):
                                ecc = None
                                break
                            ecc += v != 0
                        if ecc is not None and (part_best is None or ecc < part_best):
                            part_best = ecc
                    if part_best is None:
                        total = None
                        break
                    total += part_best
                if total is None:
                    break
            if total is not None and (best is None or total < best):
                best = total
    return best if best is not None and best <= budget else None


def test_pooled_allocation_matches_exhaustive_search_with_faulty_spare_columns():
    rng = random.Random(52)
    repaired = failed = 0
    for _ in range(900):
        cfg = MultiConfig(rng.choice(((8, 4, 4), (4, 4), (4, 2, 2))), code_bits=4,
                          win=2, rows=rng.choice((0, 1, 2, 3)))
        budget = rng.choice((0, 1, 2, 8))
        density = rng.choice((0.05, 0.12, 0.25))
        raws = []
        for n in cfg.words:
            raw = {}
            for w in range(n):
                mask = sum(1 << b for b in range(cfg.code_bits + 2) if rng.random() < density)
                if mask:
                    raw[w] = mask
            raws.append(raw)
        ref = reference(raws, cfg, budget)
        got = allocate_multi(raws, cfg, budget)
        assert got.repairable == (ref is not None), (raws, cfg, budget, got, ref)
        assert check_multi(raws, cfg, budget, got)
        if got.repairable:
            assert got.ecc_words == ref, (raws, cfg, budget, got, ref)
            repaired += 1
        else:
            failed += 1
    assert repaired > 250 and failed > 100


def test_pooling_dominates_independent_blocks():
    rng = random.Random(53)
    split_ok = pooled_only = 0
    for _ in range(500):
        rows, budgets = rng.choice((((2, 2, 2), (4, 2, 2)), ((2, 1, 1), (0, 0, 0)), ((1, 1, 1), (2, 1, 1))))
        cfg = MultiConfig((512, 256, 256), rows=sum(rows))
        raws = chip(rng, cfg, rng.randint(1, 30), rng.choice(("mixed", "oehler_d2", "date06_logic")))
        split = allocate_split(raws, cfg, rows, budgets)
        for m, raw in enumerate(raws):  # the split scheme is the single-memory allocator, memory by memory
            one = allocate(raw, cfg.local(m, rows[m]), budgets[m])
            assert split.steer[m] == one.steer and split.spare_words[m] == one.spare_words
        pooled = allocate_multi(raws, cfg, sum(budgets))
        costs = [window_costs(raw, cfg.local(m, cfg.rows)) for m, raw in enumerate(raws)]
        assert min_ecc([e for c in costs for e in c], cfg.rows) == pooled.ecc_words
        assert split.repairable == all(min_ecc(c, r) <= k for c, r, k in zip(costs, rows, budgets))
        if split.repairable:
            assert check_multi(raws, cfg, sum(budgets), split)
            assert pooled.repairable and pooled.ecc_words <= split.ecc_words
            assert split.ecc_words == sum(min_ecc(c, r) for c, r in zip(costs, rows))
            split_ok += 1
        elif pooled.repairable:
            pooled_only += 1
    assert split_ok > 100 and pooled_only > 20


def test_pooled_spare_words_can_all_go_to_one_memory():
    cfg = MultiConfig((512, 256, 256), rows=2)
    raws = [{}, {3: 0b111, 40: 0b111000}, {}]  # two conflict words in memory 1, windows 0 and 2
    pooled = allocate_multi(raws, cfg, 0)
    assert pooled.repairable and pooled.spare_words == (frozenset(), frozenset({3, 40}), frozenset())
    assert not allocate_split(raws, cfg, (1, 1, 0), (0, 0, 0)).repairable
    one = MultiConfig((512, 256, 256), rows=1)  # one spare word: the other word needs both columns and ECC
    assert not allocate_multi(raws, one, 0).repairable and allocate_multi(raws, one, 1).ecc_words == 1
    wide = [{}, {3: 0b1111, 40: 0b1111000}, {}]  # four faults per word: columns and ECC are not enough
    assert allocate_multi(wide, one, 31).ecc_words == SAT
