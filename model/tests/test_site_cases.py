"""The traced toy solver of the website (tools/site_cases.py) against the project's solvers and exhaustive search."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import site_cases as sc  # noqa: E402
from triad.core import Policy, Resources, brute_force  # noqa: E402
from triad.partitioned import brute_force_part, solve_partitioned  # noqa: E402
from triad.solver import solve  # noqa: E402


def random_map(rng):
    faults = {}
    for _ in range(rng.randrange(0, 9)):
        w, b = rng.randrange(sc.WORDS), rng.randrange(sc.BITS)
        faults[w] = faults.get(w, 0) | 1 << b
    if rng.random() < 0.2:                       # a column or a word that fails several times
        b = rng.randrange(sc.BITS)
        for w in rng.sample(range(sc.WORDS), rng.randrange(2, 6)):
            faults[w] = faults.get(w, 0) | 1 << b
    return faults


def test_every_case_is_checked_when_built():
    cases = [sc.build(c) for c in sc.CASES]
    assert len(cases) >= 20
    assert {c["group"] for c in cases} == {"basic", "must", "joint", "others", "reject", "special", "partition"}
    kinds = {s["kind"] for c in cases for s in c["steps"]}
    assert kinds >= {"must_word", "must_col", "kernel", "enum", "budget", "reject", "part", "dp", "alloc"}
    assert sc.bad_spare()["ecc"] == 0


def test_traced_solver_matches_the_exact_solver_and_exhaustive_search():
    rng = random.Random(4)
    seen = [0, 0]
    for _ in range(3000):
        f = random_map(rng)
        r, s, k = rng.randrange(0, 3), rng.randrange(0, 3), rng.choice([0, 1, 2, 8])
        _, out = sc.trace_plain(f, r, s, k)
        ref = solve(f, Resources(r, s, k))
        assert out["repairable"] == (ref is not None), (f, r, s, k, out)
        if ref is not None:
            assert out["ecc"] == ref.ecc_words, (f, r, s, k, out, ref)
            assert len(out["words"]) <= r and len(out["cols"]) <= s
        seen[out["repairable"]] += 1
    assert min(seen) > 300
    for _ in range(300):
        f = random_map(rng)
        r, s, k = rng.randrange(0, 3), rng.randrange(0, 3), rng.choice([0, 1, 2])
        bf = brute_force(f, Resources(r, s, k), Policy.RELIABILITY_FIRST)
        _, out = sc.trace_plain(f, r, s, k)
        assert out["repairable"] == (bf is not None) and (bf is None or out["ecc"] == bf.ecc_words)


def test_traced_partition_solver():
    rng = random.Random(6)
    for i in range(1500):
        f = random_map(rng)
        r, s, k, p = rng.randrange(0, 3), rng.randrange(0, 3), rng.choice([0, 1, 2, 8]), rng.choice([2, 4])
        _, out = sc.trace_parts(f, r, s, k, p)
        ref = solve_partitioned(f, Resources(r, s, k), sc.WORDS, p)
        assert out["repairable"] == (ref is not None), (f, r, s, k, p)
        if ref is not None:
            assert out["ecc"] == ref.ecc_words
        if i < 150:
            bf = brute_force_part(f, Resources(r, s, k), sc.WORDS, p, Policy.RELIABILITY_FIRST)
            assert out["repairable"] == (bf is not None) and (bf is None or out["ecc"] == bf.ecc_words)
