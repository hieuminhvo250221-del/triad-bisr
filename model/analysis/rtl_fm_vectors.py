"""Vectors and report of the RTL-against-faultsim comparison of faults beyond stuck-at (experiment E4, RTL side).

    python model/analysis/rtl_fm_vectors.py gen --dies 300 --seed 20261203 --jobs 6 --out build/mass_fm/vec
    python model/analysis/rtl_fm_vectors.py report build/mass_fm/vec build/mass_fm/res results/verification

Layout configuration (AW=8, DW=24, PBITS=4, R=2, NBG=6).  For every fault class of
model/analysis/fault_model_sweep.py and K in (0, 8), `dies` dies are drawn with `make` (1..3 faults of the class),
simulated with triad.faultsim.run_bist, and written as one line each (tb/verilator/mass_fm_main.cpp):

    DIE idx K seed  nsa0 {a m}  nsa1 {a m}  ntfu {a m}  ntfd {a m}  ncp {kind aw ab dir vw vb val}  nal {from to}
        pass code ecc  nsp {spare}  {c0 c1}*16  digest nreads          kind: 0 in, 1 id, 2 st; steering entry -1 = none

On a pass the harness fills the memory and runs 2 000 random operations from an xorshift32 stream (`seed`, defined in
`traffic_digest`, identical in the C++ file); `digest` is the FNV-1a hash of every read (data, ce, ue) of faultsim's replay.
A meta file per group (class, K, expected classification) is joined with the RTL results by `report`.
"""
from __future__ import annotations

import argparse
import csv
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from triad.faultsim import Memory, run_bist
from triad.hwmodel import HwConfig
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fault_model_sweep import BUDGETS, CFG, CLASSES, DW, NBG, PW, make  # noqa: E402

OPS = 2000
M32 = 0xFFFFFFFF
KIND = {"in": 0, "id": 1, "st": 2}


def xs32(x: int) -> int:
    x ^= (x << 13) & M32
    x ^= x >> 17
    x ^= (x << 5) & M32
    return x


def traffic_digest(dp, seed: int) -> tuple[int, int]:
    """Fill + OPS random operations (stream shared with the C++ harness); FNV-1a 64 of every read of faultsim."""
    x = seed or 1
    dmask = (1 << DW) - 1
    for a in range(CFG.words):
        x = xs32(x)
        dp.write(a, x & dmask)
    h, reads = 0xCBF29CE484222325, 0
    for _ in range(OPS):
        x = xs32(x)
        a = x & (CFG.words - 1)
        x = xs32(x)
        if x & 1:
            x = xs32(x)
            dp.write(a, x & dmask)
        else:
            data, ce, ue = dp.read(a)
            for byte in (data & 255, data >> 8 & 255, data >> 16 & 255, data >> 24 & 255, int(ce) | int(ue) << 1):
                h = ((h ^ byte) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
            reads += 1
    return h, reads


def group(task: tuple) -> tuple[str, int, int]:
    cls, k, dies, seed, out, gid = task
    rng = random.Random(f"{seed}/{cls}/{k}")
    lines, meta = [], []
    for d in range(dies):
        f = make(rng, cls)
        res, dp = run_bist(Memory(CFG.words, PW, f), CFG, DW, k, NBG)
        tseed = rng.getrandbits(31) | 1
        parts = [f"DIE {gid * dies + d} {k} {tseed}"]
        for m in (f.sa0, f.sa1, f.tf_up, f.tf_down):
            parts.append(str(len(m)))
            parts += [f"{a} {v}" for a, v in sorted(m.items())]
        parts.append(str(len(f.coupling)))
        parts += [f"{KIND[c.kind]} {c.aw} {c.ab} {c.dir} {c.vw} {c.vb} {c.val}" for c in f.coupling]
        parts.append(str(len(f.alias)))
        parts += [f"{a} {b}" for a, b in sorted(f.alias.items())]
        parts += [str(int(res.passed)), str(res.code), str(res.ecc_words), str(len(res.spare_order))]
        parts += [str(a) for a in res.spare_order]
        parts += [str(-1 if c is None else c) for pair in res.steer for c in pair]
        digest, reads = (0, 0)
        if res.passed:
            digest, reads = traffic_digest(dp, tseed)
        parts += [format(digest, "x"), str(reads)]
        lines.append(" ".join(parts))
        meta.append((gid * dies + d, cls, k, int(res.passed), res.code, int(bool(res.observed1)), res.planned))
    (out / f"vec_{gid:02d}.txt").write_text("\n".join(lines) + "\n")
    with open(out / f"meta_{gid:02d}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerows(meta)
    return cls, k, dies


def gen(a) -> None:
    a.out.mkdir(parents=True, exist_ok=True)
    tasks = [(c, k, a.dies, a.seed, a.out, i) for i, (c, k) in enumerate((c, k) for c in CLASSES for k in BUDGETS)]
    with ProcessPoolExecutor(a.jobs) as pool:
        res = list(pool.map(group, tasks))
    print(f"generated {len(res)} groups, {sum(r[2] for r in res)} dies")


def report(a) -> None:
    meta = {}
    for f in sorted(a.vec.glob("meta_*.csv")):
        for r in csv.reader(open(f)):
            meta[int(r[0])] = r[1:]
    rtl = {}
    for f in sorted(a.res.glob("sim_*.txt")):
        for ln in open(f):
            p = ln.split()
            if p and p[0] == "D":
                rtl[int(p[1])] = [int(x) for x in p[2:]]   # pass code repaired mism wrong ue nce ecc
    if set(rtl) != set(meta):
        sys.exit(f"report: {len(rtl)} dies simulated, {len(meta)} generated")
    cols = ["fault_class", "K", "dies", "mismatches", "clean_pass", "repaired", "rejected_1", "rejected_2", "rejected_3", "escape",
            "leak", "over_budget", "passed_unplanned"]
    rows = {}
    for i, (cls, k, *_exp) in meta.items():
        k = int(k)
        r = rows.setdefault((cls, k), dict.fromkeys(cols, 0))
        r.update(fault_class=cls, K=k)
        r["dies"] += 1
        p, code, repaired, mism, wrong, ue, nce, ecc = rtl[i]
        r["mismatches"] += mism
        if not p:
            r[f"rejected_{code}"] += 1
            continue
        r["repaired" if repaired else "clean_pass"] += 1
        r["escape"] += bool(wrong or ue)
        r["leak"] += nce > ecc
        r["over_budget"] += nce > k
        r["passed_unplanned"] += ecc > int(_exp[3])      # passed with more ECC words than the plan of pass 1
    order = [(c, k) for c in sorted({m[0] for m in meta.values()}, key=lambda c: [x for x in meta.values()].index(
        next(v for v in meta.values() if v[0] == c))) for k in BUDGETS]
    a.out.mkdir(parents=True, exist_ok=True)
    with open(a.out / "rtl_fault_models.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for key in order:
            w.writerow(rows[key])
    for key in order:
        print(" ".join(f"{rows[key][c]:>13}" if c == "fault_class" else f"{rows[key][c]:>5}" for c in cols))
    total = sum(r["mismatches"] for r in rows.values())
    print(f"total mismatches {total}")
    if total:
        sys.exit("RTL and faultsim disagree")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen")
    g.add_argument("--dies", type=int, default=300)
    g.add_argument("--seed", type=int, default=20261203)
    g.add_argument("--jobs", type=int, default=6)
    g.add_argument("--out", type=Path, required=True)
    g.set_defaults(fn=gen)
    r = sub.add_parser("report")
    r.add_argument("vec", type=Path)
    r.add_argument("res", type=Path)
    r.add_argument("out", type=Path)
    r.set_defaults(fn=report)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
