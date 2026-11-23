"""Large comparison of the allocators with the independent ILP oracle (triad.oracle_ilp).

    PYTHONPATH=model python model/analysis/oracle_sweep.py build/export/verification [random maps] [jobs]

Part 1, exhaustive: every fault map of a 3 x 3 and of a 4 x 3 array, R, S in {0, 1, 2}, K in {0, 1, 99},
        both policies: search solver, column enumeration, brute force and ILP must agree.
Part 2, random: fault maps of the 64 x 12 and 256 x 30 arrays from several defect mixes, random
        resources, both policies: search solver, column enumeration and ILP must agree.
Part 3, random, partitioned: partition dynamic programme against the ILP with per-partition columns.
Writes oracle_sweep.csv (one row per part and policy) and exits non-zero on any disagreement.
"""
from __future__ import annotations

import csv
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from triad.colenum import solve_by_columns
from triad.core import Policy, Resources, brute_force
from triad.defects import Geometry, sample_mix
from triad.oracle_ilp import solve_ilp
from triad.partitioned import solve_partitioned
from triad.solver import solve

MIXES = ("cells", "mixed", "lines", "oehler_d1", "oehler_d2", "oehler_d3", "date06", "date06_logic")
SETTINGS = list(product((0, 1, 2), (0, 1, 2), (0, 1, 99)))


def agree(ref, others, policy) -> bool:
    return all((o is None) == (ref is None) and (ref is None or o.objective(policy) == ref.objective(policy)) for o in others)


def exhaustive(task):
    n_words, n_bits, first, policy = task
    inst = rep = bad = 0
    example = ""
    for rest in product(range(1 << n_bits), repeat=n_words - 1):
        faults = {w: m for w, m in enumerate((first, *rest)) if m}
        for r, s, k in SETTINGS:
            res = Resources(r, s, k)
            ref = solve_ilp(faults, res, policy)
            ok = agree(ref, [solve(faults, res, policy), solve_by_columns(faults, res, policy), brute_force(faults, res, policy)], policy)
            inst, rep, bad = inst + 1, rep + (ref is not None), bad + (not ok)
            if not ok and not example:
                example = repr((faults, res))
    return (f"exhaustive {n_words}x{n_bits}", policy.value, (1 << n_bits) ** (n_words - 1), inst, rep, bad, example)


def randomised(task):
    kind, geom_t, seed, count, policy = task
    geom = Geometry(*geom_t)
    rng = random.Random(f"oracle/{kind}/{geom_t}/{seed}/{policy.value}")
    inst = rep = bad = 0
    example = ""
    for _ in range(count):
        mix = rng.choice(MIXES)
        faults = sample_mix(rng, geom, rng.randint(1, 10 if geom.words <= 64 else 14), mix)
        res = Resources(rng.randint(0, 4), rng.randint(0, 3 if kind == "plain" else 2), rng.choice((0, 1, 2, 4, 8, 99)))
        if kind == "plain":
            ref = solve_ilp(faults, res, policy)
            ok = agree(ref, [solve(faults, res, policy), solve_by_columns(faults, res, policy)], policy)
        else:
            parts = rng.choice((2, 4, 8, 16))
            ref = solve_ilp(faults, res, policy, geom.words, parts)
            ok = agree(ref, [solve_partitioned(faults, res, geom.words, parts, policy)], policy)
        inst, rep, bad = inst + 1, rep + (ref is not None), bad + (not ok)
        if not ok and not example:
            example = repr((faults, res, mix))
    return (f"random {kind} {geom.words}x{geom.bits}", policy.value, count, inst, rep, bad, example)


def run(task):
    return exhaustive(task) if isinstance(task[0], int) else randomised(task)


def main(dst: Path, n_random: int, jobs: int) -> int:
    tasks: list = []
    for policy in Policy:
        tasks += [(3, 3, first, policy) for first in range(8)]
        tasks += [(4, 3, first, policy) for first in range(8)]
        chunk = 500
        for kind, share in (("plain", 0.6), ("partitioned", 0.4)):
            for geom_t in ((64, 12, 2), (256, 30, 2)):
                n = int(n_random * share / 2 / 2)
                tasks += [(kind, geom_t, seed, min(chunk, n - seed * chunk), policy) for seed in range((n + chunk - 1) // chunk)]
    total: dict[tuple[str, str], list] = {}
    with ProcessPoolExecutor(jobs) as pool:
        for i, (part, policy, maps, inst, rep, bad, example) in enumerate(pool.map(run, tasks, chunksize=1), 1):
            t = total.setdefault((part, policy), [0, 0, 0, 0, ""])
            t[0], t[1], t[2], t[3] = t[0] + maps, t[1] + inst, t[2] + rep, t[3] + bad
            t[4] = t[4] or example
            if i % 50 == 0:
                print(f"[{i}/{len(tasks)}]", flush=True)
    dst.mkdir(parents=True, exist_ok=True)
    with open(dst / "oracle_sweep.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["part", "policy", "fault_maps", "instances", "repairable", "disagreements", "first_disagreement"])
        for (part, policy), t in sorted(total.items()):
            w.writerow([part, policy, *t])
            print(f"{part:32} {policy:18} maps {t[0]:7} instances {t[1]:8} repairable {t[2]:8} disagreements {t[3]}")
    return 1 if any(t[3] for t in total.values()) else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 100000,
                  int(sys.argv[3]) if len(sys.argv) > 3 else 11))
