"""Why not simply add more spare words, spare columns or ECC?  Exact repair rate over a grid of resources.

    PYTHONPATH=model python model/analysis/resource_sweep.py --trials 1000 --out build/export/explore

Every setting sees the same fault maps (256 x 30 code bits, column multiplexer 2, spares fault-free, as in the
evaluation protocol).  The allocator is the exact partitioned solver, which accepts any number S of spare columns;
the hardware of this project implements S = 2 only, so rows with S != 2 are a model result, not an RTL result.
Writes resource_sweep.csv (one row per mix, defect count and setting), resource_n90.csv (defects tolerated at a
90 % repair rate, linear interpolation; "inf" above the swept range) and resource_cost.csv (what each resource
costs, analytically: column sets to enumerate, physical bits per word, flip-flops, soft-error ceiling).
"""
from __future__ import annotations

import argparse
import csv
import os
import random
from concurrent.futures import ProcessPoolExecutor
from math import comb
from pathlib import Path

from triad.core import Policy, Resources
from triad.defects import Geometry, sample_mix
from triad.partitioned import solve_partitioned

WORDS, CODE_BITS, WPR = 256, 30, 2
ROWS = (0, 1, 2, 4, 8)
COLS = (0, 1, 2, 3, 4)
BUDGETS = (0, 2, 8, 32, 256)
PARTS = (1, 16)
MIXES = ("oehler_d2", "date06_logic", "mixed")
DEFECTS = tuple(range(2, 31, 2))
FIT_PER_ECC_WORD = 0.0145   # results/reliability/fit_constants.txt, 1000 FIT/Mbit, activation 1/2
MACRO_BITS = 32             # physical bits per word of the OpenRAM macro used


def run(task: tuple) -> list[dict]:
    mix, n, trials, seed = task
    rng = random.Random(f"{seed}/{mix}/{n}")
    geom = Geometry(WORDS, CODE_BITS, WPR)
    acc = {(p, r, s, k): [0, 0] for p in PARTS for r in ROWS for s in COLS for k in BUDGETS}
    for _ in range(trials):
        faults = sample_mix(rng, geom, n, mix)
        for p in PARTS:
            for r in ROWS:
                for s in COLS:
                    cache: dict = {}
                    for k in BUDGETS:
                        sol = solve_partitioned(faults, Resources(r, s, k), WORDS, p, Policy.RELIABILITY_FIRST, cache)
                        if sol is not None:
                            a = acc[(p, r, s, k)]
                            a[0] += 1
                            a[1] += sol.ecc_words
    return [dict(mix=mix, defects=n, trials=trials, P=p, R=r, S=s, K=k, repaired=a[0], sum_ecc=a[1])
            for (p, r, s, k), a in acc.items()]


def n90(points: list[tuple[int, float]]) -> float:
    pts = [(0, 1.0)] + sorted(points)
    for (n0, y0), (n1, y1) in zip(pts, pts[1:]):
        if y1 < 0.9 <= y0:
            return n0 + (y0 - 0.9) / (y0 - y1) * (n1 - n0)
    return float("inf")


def cost_rows() -> list[dict]:
    rows = []
    for s in COLS:
        rows.append(dict(resource="S", value=s, column_sets=sum(comb(CODE_BITS, i) for i in range(s + 1)),
                         physical_bits=CODE_BITS + s, fits_macro=int(CODE_BITS + s <= MACRO_BITS),
                         flipflops_p16=16 * s * 6, fit_ceiling=""))
    for r in ROWS:
        rows.append(dict(resource="R", value=r, column_sets="", physical_bits="", fits_macro="",
                         flipflops_p16=r * (1 + 8 + CODE_BITS), fit_ceiling=""))
    for k in BUDGETS:
        rows.append(dict(resource="K", value=k, column_sets="", physical_bits="", fits_macro="", flipflops_p16="",
                         fit_ceiling=round(k * FIT_PER_ECC_WORD, 4)))
    return rows


def write(path: Path, rows: list[dict]) -> None:
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    tasks = [(m, n, args.trials, args.seed) for m in MIXES for n in DEFECTS]
    rows: list[dict] = []
    with ProcessPoolExecutor(args.jobs) as pool:
        for part in pool.map(run, sorted(tasks, key=lambda t: -t[1])):
            rows += part
    rows.sort(key=lambda r: (r["mix"], r["P"], r["R"], r["S"], r["K"], r["defects"]))
    write(args.out / "resource_sweep.csv", rows)
    summary = []
    for m in MIXES:
        for p in PARTS:
            for r in ROWS:
                for s in COLS:
                    for k in BUDGETS:
                        pts = [(x["defects"], x["repaired"] / x["trials"]) for x in rows
                               if (x["mix"], x["P"], x["R"], x["S"], x["K"]) == (m, p, r, s, k)]
                        v = n90(pts)
                        summary.append(dict(mix=m, P=p, R=r, S=s, K=k, trials=args.trials, n90="inf" if v == float("inf") else round(v, 2)))
    write(args.out / "resource_n90.csv", summary)
    write(args.out / "resource_cost.csv", cost_rows())
    print(f"{len(rows)} rows")


if __name__ == "__main__":
    main()
