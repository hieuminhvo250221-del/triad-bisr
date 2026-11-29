"""Lifetime comparison of the in-field policies (triad.lifecycle) on common fault arrivals.

    PYTHONPATH=model python model/analysis/lifecycle_report.py --trials 100000 --out build/export/lifecycle

For every start state (production defect mix and count), expected number of new stuck cells H and budget K, the
same repaired dies and the same arrival sequences are given to every policy and every power-on distance.
Writes lifecycle.csv (one row per policy and point, with Wilson 95 % intervals) and lifecycle_params.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

from triad.defects import Geometry, sample_mix
from triad.hwmodel import HwConfig
from triad.lifecycle import BY_NAME, Allocator, LifeParams, sample_arrivals, simulate, soft_due_fit

CFG = HwConfig(words=256, code_bits=30, pbits=4, rows=2)   # the layout configuration
GEOM = Geometry(CFG.words, CFG.code_bits + 2, 2)             # all physical bits, column multiplexer 2
BASE = LifeParams()                                          # ten years, rewrite 24 h, scrub 1 h, activation 1/2
FIT_PER_MBIT = 1000.0                                        # as in fit_report.py (assumed, no measurement)
STARTS = (("none", 0), ("oehler_d2", 4), ("date06_logic", 4))
HARD_MEANS = (0.5, 1.0, 2.0, 4.0, 8.0)
BUDGETS = (0, 8)
BOOTS = (24.0, 720.0, 8760.0)
FIELDS = ["mix", "defects", "K", "hard_mean", "boot_h", "policy", "trials", "discarded", "fail", "fail_double",
          "fail_boot", "p_fail", "p_lo", "p_hi", "alarm", "mean_e_end", "mean_promoted", "mean_rebists",
          "mean_ecc_word_hours", "soft_due_fit"]


def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, mid - half), min(1.0, mid + half)


def run_task(task: tuple) -> list[dict]:
    mix, defects, budget, hard_mean, trials, seed, base = task
    prm = replace(base, hard_mean=hard_mean, budget=budget)
    rng = random.Random(f"{seed}/{mix}/{defects}/{budget}/{hard_mean}")
    runs = [("ecc_only", None), ("promote", None)]
    runs += [(name, b) for b in BOOTS for name in ("reboot", "promote_reboot")]
    acc = {r: dict(fail=0, fail_double=0, fail_boot=0, alarm=0, e_end=0, promoted=0, rebists=0, wh=0.0) for r in runs}
    discarded = 0
    alloc = Allocator(CFG)
    for _ in range(trials):
        while True:
            raw = sample_mix(rng, GEOM, defects, mix) if defects else {}
            if alloc(raw, budget).repairable:
                break
            discarded += 1
        arrivals = sample_arrivals(rng, CFG, prm)
        for r in runs:
            name, boot = r
            out = simulate(raw, CFG, arrivals, prm if boot is None else replace(prm, boot_h=boot), BY_NAME[name],
                           alloc)
            a = acc[r]
            a["fail"] += out.t_fail is not None
            a["fail_double"] += out.kind == "double"
            a["fail_boot"] += out.kind == "boot"
            a["alarm"] += out.t_alarm is not None
            a["e_end"] += out.e_end
            a["promoted"] += out.promoted
            a["rebists"] += out.rebists
            a["wh"] += out.ecc_word_hours
    rows = []
    for (name, boot), a in acc.items():
        # scrubbing alone changes no hard-fault event: its row differs from ecc_only only in the soft-error term
        for label in ((name, "scrub") if name == "ecc_only" else (name,)):
            lo, hi = wilson(a["fail"], trials)
            rows.append(dict(
                mix=mix, defects=defects, K=budget, hard_mean=hard_mean, boot_h="" if boot is None else boot,
                policy=label, trials=trials, discarded=discarded, fail=a["fail"], fail_double=a["fail_double"],
                fail_boot=a["fail_boot"], p_fail=a["fail"] / trials, p_lo=lo, p_hi=hi, alarm=a["alarm"],
                mean_e_end=a["e_end"] / trials, mean_promoted=a["promoted"] / trials,
                mean_rebists=a["rebists"] / trials, mean_ecc_word_hours=a["wh"] / trials,
                soft_due_fit=soft_due_fit(a["wh"] / trials, CFG, prm, BY_NAME[label], FIT_PER_MBIT)))
    return rows


SUMMARY_ROWS = (("ecc_only", "", "ECC only (scrubbing alone: same hard-fault events)"),
                ("promote", "", "scrub + promotion (TRIAD-L), no power-on BIST"),
                ("reboot", "24.0", "power-on BIST every day"),
                ("reboot", "720.0", "power-on BIST every 30 days"),
                ("promote_reboot", "720.0", "promotion + power-on BIST every 30 days"),
                ("reboot", "8760.0", "power-on BIST every year"),
                ("promote_reboot", "8760.0", "promotion + power-on BIST every year"))


def summary(out: Path) -> None:
    """lifecycle_summary.md: per start state and budget, events per 100 000 dies and the soft-error DUE rate."""
    rows = list(csv.DictReader(open(out / "lifecycle.csv")))
    meta = json.loads((out / "lifecycle_params.json").read_text())
    prm = meta["params"]
    means = sorted({float(r["hard_mean"]) for r in rows})
    text = ["# Lifetime comparison of the in-field policies", "",
            f"Generated by `model/analysis/lifecycle_report.py` from `lifecycle.csv` ({meta['trials']} dies per point, "
            f"seed {meta['seed']}).", "",
            f"Memory {meta['config']['words']} x {meta['config']['code_bits']} code bits + 2 spare columns, "
            f"{1 << meta['config']['pbits']} partitions, {meta['config']['rows']} spare words.  Life {prm['hours']:.0f} h, "
            f"rewrite distance {prm['rewrite_h']:.0f} h, scrub period {prm['scrub_h']:.0f} h, activation "
            f"{prm['activation']}, soft-error rate {meta['fit_per_mbit']:.0f} FIT/Mbit (assumed).", "",
            "H = expected number of new stuck cells over the life (all words x all physical bits).  Each cell: "
            "`a / b / c` = dies per 100 000 with an uncorrectable word in operation / dies per 100 000 rejected by "
            "the power-on BIST because the map no longer fits the budget K / life-averaged soft-error DUE in mFIT.", ""]
    for mix, defects in meta["starts"]:
        for budget in meta["budgets"]:
            sel = [r for r in rows if r["mix"] == mix and int(r["K"]) == budget]
            if not sel:
                continue
            text += [f"## Start: {defects} production defects ({mix}), K = {budget}", "",
                     "| Policy | " + " | ".join(f"H = {h:g}" for h in means) + " |", "|---|" + "---|" * len(means)]
            for pol, boot, label in SUMMARY_ROWS:
                cells = []
                for h in means:
                    r = [r for r in sel if r["policy"] == pol and r["boot_h"] == boot and float(r["hard_mean"]) == h][0]
                    scale = 100000 / int(r["trials"])
                    cells.append(f"{int(r['fail_double']) * scale:.0f} / {int(r['fail_boot']) * scale:.0f} / "
                                 f"{float(r['soft_due_fit']) * 1000:.2f}")
                text.append(f"| {label} | " + " | ".join(cells) + " |")
            text.append("")
    (out / "lifecycle_summary.md").write_text("\n".join(text) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=100000)
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--scrub-h", type=float, default=BASE.scrub_h, help="scrub period (sensitivity runs)")
    ap.add_argument("--rewrite-h", type=float, default=BASE.rewrite_h, help="mean rewrite distance (sensitivity runs)")
    ap.add_argument("--starts", default="", help="comma-separated subset of the start mixes, e.g. none")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--summary-only", action="store_true", help="rebuild lifecycle_summary.md from lifecycle.csv")
    args = ap.parse_args()
    if args.summary_only:
        summary(args.out)
        return
    args.out.mkdir(parents=True, exist_ok=True)
    base = replace(BASE, scrub_h=args.scrub_h, rewrite_h=args.rewrite_h)
    starts = [s for s in STARTS if not args.starts or s[0] in args.starts.split(",")]
    tasks = [(mix, d, k, h, args.trials, args.seed, base) for mix, d in starts for k in BUDGETS for h in HARD_MEANS]
    t0 = time.time()
    rows: list[dict] = []
    with ProcessPoolExecutor(args.jobs) as pool:
        for part in pool.map(run_task, tasks):
            rows += part
    with open(args.out / "lifecycle.csv", "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    meta = dict(config=asdict(CFG), params=asdict(base), fit_per_mbit=FIT_PER_MBIT, starts=starts,
                hard_means=HARD_MEANS, budgets=BUDGETS, boots_h=BOOTS, trials=args.trials, seed=args.seed)
    (args.out / "lifecycle_params.json").write_text(json.dumps(meta, indent=1) + "\n")
    summary(args.out)
    print(f"{len(rows)} rows, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
