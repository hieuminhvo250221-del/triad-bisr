"""Vectors and report for the Verilator mass regression of the RTL (tb/mass.sh).

    python model/analysis/rtl_mass_vectors.py gen --pbits 4 --rows 2 --maps 100000 --shards 12 --seed 20261124 --out build/mass/a8d24p4r2n1
    python model/analysis/rtl_mass_vectors.py report build/mass build/export/verification

`gen` draws raw fault maps over all physical bits (DW + check bits + the two spare columns, so the
spare columns can be faulty), runs the hardware-faithful golden model on each and writes one line
per map:

    reset K nf {addr sa0 sa1}*nf repairable ecc nsp {addr}*nsp {c0 c1}*P necc {addr}*necc

(c = -1 for an unused spare column; the last list holds the words that must rely on ECC).
`report` merges the per-configuration statistics with the simulator results.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from triad.defects import Geometry, sample_mix
from triad.hwmodel import HwConfig, allocate, check, effective

MIX_NAMES = ("cells", "mixed", "lines", "oehler_d1", "oehler_d2", "oehler_d3", "date06", "date06_logic")
BUDGETS = (0, 1, 2, 4, 8, 16, 31)


def check_bits(dw: int) -> int:
    return 6 if dw == 24 else 7


def shard(task) -> dict:
    aw, dw, pbits, rows, maps, seed, max_defects, idx, out = task
    geom = Geometry(1 << aw, dw + check_bits(dw) + 2, 2)
    cfg = HwConfig(words=1 << aw, code_bits=dw + check_bits(dw), pbits=pbits, rows=rows)
    rng = random.Random(f"rtl_mass/{seed}/{pbits}/{rows}/{idx}")
    st = dict(maps=0, repairable=0, unrepairable=0, empty=0, no_reset=0, spare_col_faulty=0, steered=0,
              max_ecc=0, max_spares=0, uses_ecc=0, uses_spare_words=0)
    with open(Path(out) / f"vec_{idx:02d}.txt", "w", newline="\n") as fh:
        for _ in range(maps):
            mix = rng.choice(MIX_NAMES)
            raw = sample_mix(rng, geom, rng.randint(0, max_defects), mix)
            budget = rng.choice(BUDGETS)
            reset = int(st["maps"] == 0 or rng.random() < 0.5)
            ref = allocate(raw, cfg, budget)
            assert check(raw, cfg, budget, ref)
            line = [reset, budget, len(raw)]
            for a in sorted(raw):
                pol = rng.getrandbits(geom.bits)
                line += [a, raw[a] & pol, raw[a] & ~pol]
            line += [int(ref.repairable), ref.ecc_words if ref.repairable else 0, len(ref.spare_words)]
            line += sorted(ref.spare_words)
            for c0, c1 in ref.steer:
                line += [-1 if c0 is None else c0, -1 if c1 is None else c1]
            ecc_words = sorted(w for w, m in raw.items() if ref.repairable and w not in ref.spare_words
                               and effective(m, ref.steer[w // cfg.win], cfg.code_bits))
            assert len(ecc_words) == (ref.ecc_words if ref.repairable else 0)
            line += [len(ecc_words)] + ecc_words
            fh.write(" ".join(map(str, line)) + "\n")
            st["maps"] += 1
            st["repairable"] += ref.repairable
            st["unrepairable"] += not ref.repairable
            st["empty"] += not raw
            st["no_reset"] += not reset
            st["spare_col_faulty"] += any(m >> cfg.code_bits for m in raw.values())
            if ref.repairable:
                st["steered"] += any(c is not None for opt in ref.steer for c in opt)
                st["uses_ecc"] += ref.ecc_words > 0
                st["uses_spare_words"] += len(ref.spare_words) > 0
                st["max_ecc"] = max(st["max_ecc"], ref.ecc_words)
                st["max_spares"] = max(st["max_spares"], len(ref.spare_words))
    return st


def gen(a) -> None:
    a.out.mkdir(parents=True, exist_ok=True)
    per = [a.maps // a.shards + (i < a.maps % a.shards) for i in range(a.shards)]
    tasks = [(a.aw, a.dw, a.pbits, a.rows, n, a.seed, a.maxdefects, i, str(a.out))
             for i, n in enumerate(per)]
    with ProcessPoolExecutor(a.shards) as pool:
        stats = list(pool.map(shard, tasks))
    tot = {k: (max if k.startswith("max_") else sum)(s[k] for s in stats) for k in stats[0]}
    tot.update(aw=a.aw, dw=a.dw, pbits=a.pbits, rows=a.rows, seed=a.seed)
    (a.out / "stats.json").write_text(json.dumps(tot, indent=1) + "\n")
    print(tot)


def coverage(path: Path) -> tuple[dict, list[str]]:
    """Coverage points of the RTL files (the SRAM simulation model is left out) in a Verilator .dat file."""
    cov = dict(line_hit=0, line_total=0, toggle_hit=0, toggle_total=0)
    missed = []
    for ln in path.read_text(errors="replace").splitlines():
        if not ln.startswith("C '"):
            continue
        body, count = ln[3:].rsplit("' ", 1)
        kv = dict(item.split("\x02", 1) for item in body.split("\x01") if "\x02" in item)
        if not kv.get("f", "").startswith("rtl/") or kv.get("t") not in ("line", "toggle"):
            continue
        cov[kv["t"] + "_total"] += 1
        if int(count):
            cov[kv["t"] + "_hit"] += 1
        else:
            missed.append(f"{kv['t']:6s} {kv['f']}:{kv['l']} {kv.get('o', '')}")
    return cov, sorted(set(missed))


def report(a) -> None:
    rows = []
    a.out.mkdir(parents=True, exist_ok=True)
    for d in sorted(p for p in a.build.iterdir() if (p / "stats.json").is_file()):
        st = json.loads((d / "stats.json").read_text())
        sim = dict(sim_maps=0, mismatches=0, cycles=0)
        for f in sorted(d.glob("sim_*.txt")):
            m = re.search(r"maps (\d+) mismatches (\d+) cycles (\d+)", f.read_text())
            if not m:
                raise SystemExit(f"no summary line in {f}")
            sim["sim_maps"] += int(m[1])
            sim["mismatches"] += int(m[2])
            sim["cycles"] += int(m[3])
        if sim["sim_maps"] != st["maps"]:
            raise SystemExit(f"{d}: {sim['sim_maps']} maps simulated, {st['maps']} generated")
        cov, missed = coverage(d / "cov.dat")
        (a.out / f"rtl_mass_uncovered_{d.name}.txt").write_text("".join(x + "\n" for x in missed), newline="\n")
        nbg = int(re.search(r"n(\d+)$", d.name)[1])
        rows.append(dict(config=d.name, aw=st["aw"], dw=st["dw"], pbits=st["pbits"], R=st["rows"],
                         nbg=nbg, seed=st["seed"],
                         **{k: st[k] for k in st if k not in ("aw", "dw", "pbits", "rows", "seed")},
                         **sim, **cov))
    a.out.mkdir(parents=True, exist_ok=True)
    with open(a.out / "rtl_mass.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    if any(r["mismatches"] for r in rows):
        raise SystemExit("RTL and golden model disagree")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen")
    g.add_argument("--aw", type=int, default=8)
    g.add_argument("--dw", type=int, default=24, choices=(24, 32))
    g.add_argument("--maxdefects", type=int, default=24)
    g.add_argument("--pbits", type=int, required=True)
    g.add_argument("--rows", type=int, required=True)
    g.add_argument("--maps", type=int, required=True)
    g.add_argument("--shards", type=int, default=8)
    g.add_argument("--seed", type=int, default=20261124)
    g.add_argument("--out", type=Path, required=True)
    g.set_defaults(fn=gen)
    r = sub.add_parser("report")
    r.add_argument("build", type=Path)
    r.add_argument("out", type=Path)
    r.set_defaults(fn=report)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
