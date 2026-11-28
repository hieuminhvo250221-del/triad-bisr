"""Repair rate of three memories with pooled spare words and one ECC budget, against one
independent self-repair block per memory, on the same defect maps.

    PYTHONPATH=model python model/analysis/multimem_yield.py --trials 10000 --out build/export/multimem/yield.csv

A chip has memories of 512, 256 and 256 words of 30 code bits (column-mux ratio 4, 2, 2, as in the
sky130 OpenRAM macros).  Every defect falls into a memory with a probability proportional to its
size; the defects of one memory are drawn by `defects.sample_mix`.  Spare columns are fault-free,
as in the single-memory protocol.  Every scheme sees the same maps (common random numbers).

  pooled  R spare words and K ECC-reliant words for the whole chip (`multimem.allocate_multi`)
  split   memory m has its own R[m] spare words and budget K[m]   (`multimem.allocate_split`)

Both are evaluated from the per-window cost vectors with `multimem.min_ecc`; model/tests/
test_multimem.py checks that this gives the allocators' results.
"""
from __future__ import annotations

import argparse
import csv
import os
import random
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from triad.defects import Geometry, sample_mix
from triad.multimem import MultiConfig, min_ecc, window_costs

WORDS, WPR, CODE_BITS = (512, 256, 256), (4, 2, 2), 30
SPLIT = [(r, k) for r in ((2, 1, 1), (2, 2, 2), (4, 2, 2)) for k in ((0, 0, 0), (4, 2, 2))]
POOLED = [(r, k) for r in (2, 4, 6, 8) for k in (0, 8)]
RMAX = 8
MIXES = ["oehler_d1", "oehler_d2", "oehler_d3", "date06", "date06_logic", "mixed"]
FIELDS = ["words", "code_bits", "mix", "defects", "trials", "scheme", "R", "K", "spare_words", "ecc_budget",
          "repaired", "sum_ecc"]


def run_task(task: tuple) -> list[dict]:
    mix, n_defects, trials, seed = task
    cfg = MultiConfig(WORDS, CODE_BITS, rows=RMAX)
    rng = random.Random(f"{seed}/{mix}/{n_defects}")
    acc = {("split", s): [0, 0] for s in SPLIT} | {("pooled", s): [0, 0] for s in POOLED}
    for _ in range(trials):
        counts = [0] * len(WORDS)
        for m in rng.choices(range(len(WORDS)), WORDS, k=n_defects):
            counts[m] += 1
        costs = [window_costs(sample_mix(rng, Geometry(n, CODE_BITS, wpr), k, mix), cfg.local(m, RMAX))
                 for m, (n, wpr, k) in enumerate(zip(WORDS, WPR, counts))]
        flat = [e for c in costs for e in c]
        pooled = {r: min_ecc(flat, r) for r in {r for r, _ in POOLED}}
        for r, k in POOLED:
            if pooled[r] <= k:
                a = acc[("pooled", (r, k))]
                a[0] += 1
                a[1] += pooled[r]
        for rows, budgets in SPLIT:
            ecc = [min_ecc(c, r) for c, r in zip(costs, rows)]
            if all(e <= k for e, k in zip(ecc, budgets)):
                a = acc[("split", (rows, budgets))]
                a[0] += 1
                a[1] += sum(ecc)
                # a repair by independent blocks is a pooled repair with the summed resources
                assert sum(rows) not in pooled or pooled[sum(rows)] <= sum(ecc)
    out = []
    for (scheme, (r, k)), (ok, ecc) in acc.items():
        tot_r, tot_k = (r, k) if scheme == "pooled" else (sum(r), sum(k))
        show = (lambda v: str(v)) if scheme == "pooled" else (lambda v: "+".join(map(str, v)))
        out.append(dict(zip(FIELDS, ["+".join(map(str, WORDS)), CODE_BITS, mix, n_defects, trials, scheme,
                                     show(r), show(k), tot_r, tot_k, ok, ecc])))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mixes", nargs="+", default=MIXES)
    ap.add_argument("--defects", type=int, default=40, help="largest number of defects per chip")
    ap.add_argument("--trials", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=20261127)
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    tasks = [(mix, n, args.trials, args.seed) for mix in args.mixes for n in range(1, args.defects + 1)]
    t0 = time.time()
    rows: list[dict] = []
    with ProcessPoolExecutor(args.jobs) as pool:
        for i, part in enumerate(pool.map(run_task, sorted(tasks, key=lambda t: -t[1])), 1):
            rows += part
            if i % 20 == 0:
                print(f"[{i}/{len(tasks)}] {time.time() - t0:.0f}s", flush=True)
    rows.sort(key=lambda r: (MIXES.index(r["mix"]) if r["mix"] in MIXES else 99, r["defects"], r["scheme"], r["R"], r["K"]))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="") as fh:
        writer = csv.DictWriter(fh, FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {args.out} ({len(rows)} rows, {time.time() - t0:.0f}s)")


if __name__ == "__main__":
    main()
