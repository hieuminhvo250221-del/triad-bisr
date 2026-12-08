"""Experiment E4, model side: what the three-pass self-repair does with faults that are not stuck-at.

    PYTHONPATH=model python model/analysis/fault_model_sweep.py --dies 300 --out build/export/verification

Layout configuration (256 x 24, 16 partitions, 2 spare words, six backgrounds), functional simulation with
triad.faultsim.  For every fault class and K, `dies` dies with 1..3 faults of that class each:
  clean_pass    BIST passes and reports nothing (the fault was never observed)
  repaired      BIST passes after a repair
  rejected_1    not repairable within the budget (fail code 1)
  rejected_2    the verification pass failed (fail code 2)
  rejected_3    the audit or the verification pass counted more ECC-reliant words than the budget (fail code 3)
After a passing BIST, random user traffic runs with the faults still present:
  escape        dies with wrong data or an uncorrectable read in that traffic  (the BIST said "pass")
  leak          dies in which more words needed an ECC correction than the BIST counted (stat_ecc_words)
  over_budget   dies in which more words needed an ECC correction than the budget K
  passed_unplanned  passing dies whose final ECC-word count is above the plan of pass 1 (found by the audit / pass 3)
"""
from __future__ import annotations

import argparse
import csv
import os
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from triad.faultsim import Coupling, Faults, Memory, run_bist, traffic
from triad.hwmodel import HwConfig

CFG = HwConfig(words=256, code_bits=30, pbits=4, rows=2)
PW, DW, NBG = 32, 24, 6
CLASSES = ("stuck_at", "transition", "cf_in_word", "cf_in_window", "cf_in_other", "cf_id_word", "cf_id_window",
           "cf_id_other", "cf_st_word", "cf_st_window", "cf_st_other", "alias_window", "alias_other")
BUDGETS = (0, 8)
FIELDS = ["fault_class", "K", "dies", "clean_pass", "repaired", "rejected_1", "rejected_2", "rejected_3", "escape", "leak",
          "over_budget", "escape_wrong_reads", "escape_ue_reads", "passed_unplanned"]


def victim(rng: random.Random, where: str, aw: int, ab: int) -> tuple[int, int]:
    win = aw // CFG.win
    while True:
        if where == "word":
            vw = aw
        elif where == "window":
            vw = win * CFG.win + rng.randrange(CFG.win)
        else:
            vw = rng.randrange(CFG.words)
        vb = rng.randrange(PW)
        if where == "word" and vb == ab:
            continue
        if where == "window" and vw == aw:
            continue
        if where == "other" and vw // CFG.win == win:
            continue
        return vw, vb


def make(rng: random.Random, cls: str) -> Faults:
    f = Faults()
    for _ in range(rng.randrange(1, 4)):
        w, b = rng.randrange(CFG.words), rng.randrange(PW)
        if cls == "stuck_at":
            d = f.sa0 if rng.random() < 0.5 else f.sa1
            d[w] = d.get(w, 0) | 1 << b
        elif cls == "transition":
            d = f.tf_up if rng.random() < 0.5 else f.tf_down
            d[w] = d.get(w, 0) | 1 << b
        elif cls.startswith("cf_"):
            _, kind, where = cls.split("_")
            vw, vb = victim(rng, where, w, b)
            f.coupling.append(Coupling(kind, w, b, rng.randrange(2), vw, vb, rng.randrange(2)))
        else:
            where = cls.split("_")[1]
            used = set(f.alias) | set(f.alias.values())
            while True:   # source and target rows must not take part in an earlier alias (both are redrawn)
                w = rng.randrange(CFG.words)
                t = (w // CFG.win) * CFG.win + rng.randrange(CFG.win) if where == "window" else rng.randrange(CFG.words)
                if t != w and (where == "window" or t // CFG.win != w // CFG.win) and w not in used and t not in used:
                    break
            f.alias[w] = t
    return f


def run(task: tuple) -> dict:
    cls, k, dies, seed = task
    rng = random.Random(f"{seed}/{cls}/{k}")
    row = dict.fromkeys(FIELDS, 0)
    row.update(fault_class=cls, K=k, dies=dies)
    for _ in range(dies):
        res, dp = run_bist(Memory(CFG.words, PW, make(rng, cls)), CFG, DW, k, NBG)
        if not res.passed:
            row[f"rejected_{res.code}"] += 1
            continue
        row["repaired" if res.observed1 else "clean_pass"] += 1
        row["passed_unplanned"] += res.counted > res.planned   # passed, with ECC words the plan did not contain
        t = traffic(dp, rng, 4000)
        if t["wrong"] or t["uncorrectable"]:
            row["escape"] += 1
            row["escape_wrong_reads"] += t["wrong"]
            row["escape_ue_reads"] += t["uncorrectable"]
        row["leak"] += len(t["corrected"]) > res.ecc_words
        row["over_budget"] += len(t["corrected"]) > k
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dies", type=int, default=300)
    ap.add_argument("--seed", type=int, default=20261202)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    tasks = [(c, k, args.dies, args.seed) for c in CLASSES for k in BUDGETS]
    with ProcessPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(run, tasks))
    with open(args.out / "fault_models_model.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS)
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(" ".join(f"{r[f]:>13}" if f == "fault_class" else f"{r[f]:>5}" for f in FIELDS))


if __name__ == "__main__":
    main()
