"""The search solver, the column enumeration and the partition dynamic programme against an
independent integer-programming formulation (triad.oracle_ilp).  The large sweeps are run by
model/analysis/oracle_sweep.py and recorded in results/verification/oracle_sweep.csv."""
import random
from itertools import product

import pytest

from triad.colenum import solve_by_columns
from triad.core import Policy, Resources, brute_force
from triad.defects import MIXES, Geometry, sample_mix
from triad.oracle_ilp import solve_ilp
from triad.partitioned import evaluate_part, solve_partitioned
from triad.solver import solve


def check_ilp(faults, res, sol, n_words=None, parts=1):
    """The ILP answer must itself be a valid repair (checked with the plain evaluator)."""
    assert len(sol.rows) <= res.rows and all(len(c) <= res.cols for c in sol.cols)
    ecc = evaluate_part(faults, n_words or (max(faults, default=0) + 1), parts, sol.rows, sol.cols)
    assert ecc is not None and ecc == sol.ecc_words <= res.ecc_budget, (faults, res, sol)


@pytest.mark.parametrize("policy", list(Policy))
@pytest.mark.parametrize("shape", [(2, 3), (3, 2)])
def test_every_small_fault_map(policy, shape):
    """All fault maps of a tiny array, all resource settings: four implementations agree."""
    n_words, n_bits = shape
    checked = repairable = 0
    for cells in product(range(1 << n_bits), repeat=n_words):
        faults = {w: m for w, m in enumerate(cells) if m}
        for rows, cols, budget in product((0, 1, 2), (0, 1, 2), (0, 1, 99)):
            res = Resources(rows, cols, budget)
            ref = solve_ilp(faults, res, policy)
            others = [solve(faults, res, policy), solve_by_columns(faults, res, policy), brute_force(faults, res, policy)]
            for got in others:
                assert (got is None) == (ref is None), (faults, res)
                if ref is not None:
                    assert got.objective(policy) == ref.objective(policy), (faults, res, got, ref)
            if ref is not None:
                check_ilp(faults, res, ref)
                repairable += 1
            checked += 1
    assert checked == (1 << n_bits) ** n_words * 27 and repairable > checked // 3


@pytest.mark.parametrize("policy", list(Policy))
def test_random_maps_on_a_larger_array(policy):
    rng = random.Random(31)
    geom = Geometry(64, 12, 2)
    repaired = unrepairable = 0
    for _ in range(600):
        res = Resources(rng.randint(0, 4), rng.randint(0, 3), rng.choice((0, 1, 2, 4, 8, 99)))
        faults = sample_mix(rng, geom, rng.randint(1, 14), rng.choice(("cells", "mixed", "lines", "oehler_d2", "date06_logic")))
        ref, got, enum = solve_ilp(faults, res, policy), solve(faults, res, policy), solve_by_columns(faults, res, policy)
        assert (ref is None) == (got is None) == (enum is None), (faults, res)
        if ref is None:
            unrepairable += 1
        else:
            check_ilp(faults, res, ref)
            assert ref.objective(policy) == got.objective(policy) == enum.objective(policy), (faults, res, ref, got, enum)
            repaired += 1
    assert repaired > 200 and unrepairable > 80


@pytest.mark.parametrize("policy", list(Policy))
def test_partitioned_allocation(policy):
    rng = random.Random(32)
    geom = Geometry(64, 12, 2)
    repaired = unrepairable = 0
    for _ in range(400):
        parts = rng.choice((2, 4, 8))
        res = Resources(rng.randint(0, 3), rng.randint(0, 2), rng.choice((0, 1, 2, 4, 99)))
        faults = sample_mix(rng, geom, rng.randint(1, 16), rng.choice(("cells", "mixed", "lines", "oehler_d2")))
        ref = solve_ilp(faults, res, policy, geom.words, parts)
        got = solve_partitioned(faults, res, geom.words, parts, policy)
        assert (ref is None) == (got is None), (faults, res, parts)
        if ref is None:
            unrepairable += 1
        else:
            check_ilp(faults, res, ref, geom.words, parts)
            assert ref.objective(policy) == got.objective(policy), (faults, res, parts, ref, got)
            repaired += 1
    assert repaired > 100 and unrepairable > 40
