"""Vectors and report for the Verilator mass regression of TRIAD-M (tb/mass_multi.sh).

    python model/analysis/rtl_mass_multi_vectors.py gen --words 512 256 256 --rows 2 --maps 20000 --shards 6 --seed 20261127 --out build/mass_multi/m512_256_256r2n1
    python model/analysis/rtl_mass_multi_vectors.py report build/mass_multi build/export/verification

`gen` draws, per chip, 0..40 defects, assigns each to a memory with probability proportional to its
size, draws them on all physical bits of that memory (column mux 4 for 512 words, 2 for 256), runs
`multimem.allocate_multi` and writes one line per chip in the format of rtl_mass_vectors.py on the
*virtual* address space (so the same file drives triad_bisr_top when there is one memory):

    reset K nf {vaddr sa0 sa1}*nf repairable ecc nsp {vaddr}*nsp {c0 c1}*P necc {vaddr}*necc

`report` merges statistics and simulator results into rtl_mass_multi.csv (columns of rtl_mass.csv
plus `memories`; coverage counts the points of the three TRIAD-M files only).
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
from triad.hwmodel import effective
from triad.multimem import MultiConfig, allocate_multi, check_multi, to_virtual

MIX_NAMES = ("cells", "mixed", "lines", "oehler_d1", "oehler_d2", "oehler_d3", "date06", "date06_logic")
BUDGETS = (0, 1, 2, 4, 8, 16, 31)
WPR = {512: 4, 256: 2}
NEW_FILES = ("rtl/triad_mdp.v", "rtl/spare_pool.v", "rtl/triad_multi_top.v")
DW, CW, PW = 24, 30, 32


def shard(task) -> dict:
    words, rows, maps, seed, max_defects, idx, out = task
    cfg = MultiConfig(tuple(words), code_bits=CW, win=16, rows=rows)
    rng = random.Random(f"rtl_mass_multi/{seed}/{'_'.join(map(str, words))}/{rows}/{idx}")
    st = dict(maps=0, repairable=0, unrepairable=0, empty=0, no_reset=0, spare_col_faulty=0, steered=0,
              max_ecc=0, max_spares=0, uses_ecc=0, uses_spare_words=0, multi_memory_spares=0)
    with open(Path(out) / f"vec_{idx:02d}.txt", "w", newline="\n") as fh:
        for _ in range(maps):
            mix = rng.choice(MIX_NAMES)
            counts = [0] * len(words)
            for m in rng.choices(range(len(words)), words, k=rng.randint(0, max_defects)):
                counts[m] += 1
            raws = [sample_mix(rng, Geometry(n, PW, WPR[n]), k, mix) for n, k in zip(words, counts)]
            virt = to_virtual(raws, cfg)
            budget = rng.choice(BUDGETS)
            reset = int(st["maps"] == 0 or rng.random() < 0.5)
            ref = allocate_multi(raws, cfg, budget)
            assert check_multi(raws, cfg, budget, ref)
            line = [reset, budget, len(virt)]
            for a in sorted(virt):
                pol = rng.getrandbits(PW)
                line += [a, virt[a] & pol, virt[a] & ~pol]
            spare = sorted(b + w for b, s in zip(cfg.bases, ref.spare_words) for w in s)
            line += [int(ref.repairable), ref.ecc_words if ref.repairable else 0, len(spare)] + spare
            for steer in ref.steer:
                for c0, c1 in steer:
                    line += [-1 if c0 is None else c0, -1 if c1 is None else c1]
            ecc_words = sorted(b + w for b, raw, s, spares in zip(cfg.bases, raws, ref.steer, ref.spare_words)
                               for w, m in raw.items()
                               if ref.repairable and w not in spares and effective(m, s[w // cfg.win], CW))
            assert len(ecc_words) == (ref.ecc_words if ref.repairable else 0)
            line += [len(ecc_words)] + ecc_words
            fh.write(" ".join(map(str, line)) + "\n")
            st["maps"] += 1
            st["repairable"] += ref.repairable
            st["unrepairable"] += not ref.repairable
            st["empty"] += not virt
            st["no_reset"] += not reset
            st["spare_col_faulty"] += any(m >> CW for m in virt.values())
            if ref.repairable:
                st["steered"] += any(c is not None for s in ref.steer for opt in s for c in opt)
                st["uses_ecc"] += ref.ecc_words > 0
                st["uses_spare_words"] += len(spare) > 0
                st["multi_memory_spares"] += sum(bool(s) for s in ref.spare_words) > 1
                st["max_ecc"] = max(st["max_ecc"], ref.ecc_words)
                st["max_spares"] = max(st["max_spares"], len(spare))
    return st


def gen(a) -> None:
    a.out.mkdir(parents=True, exist_ok=True)
    per = [a.maps // a.shards + (i < a.maps % a.shards) for i in range(a.shards)]
    tasks = [(a.words, a.rows, n, a.seed, a.maxdefects, i, str(a.out)) for i, n in enumerate(per)]
    with ProcessPoolExecutor(a.shards) as pool:
        stats = list(pool.map(shard, tasks))
    tot = {k: (max if k.startswith("max_") else sum)(s[k] for s in stats) for k in stats[0]}
    cfg = MultiConfig(tuple(a.words), code_bits=CW, win=16, rows=a.rows)
    tot.update(aw=cfg.virtual.aw, dw=DW, pbits=cfg.virtual.pbits, rows=a.rows, seed=a.seed,
               memories="+".join(map(str, a.words)))
    (a.out / "stats.json").write_text(json.dumps(tot, indent=1) + "\n")
    print(tot)


def coverage(path: Path) -> tuple[dict, list[str]]:
    cov = dict(line_hit=0, line_total=0, toggle_hit=0, toggle_total=0)
    missed = []
    for ln in path.read_text(errors="replace").splitlines():
        if not ln.startswith("C '"):
            continue
        body, count = ln[3:].rsplit("' ", 1)
        kv = dict(item.split("\x02", 1) for item in body.split("\x01") if "\x02" in item)
        if kv.get("f", "") not in NEW_FILES or kv.get("t") not in ("line", "toggle"):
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
        (a.out / f"rtl_mass_multi_uncovered_{d.name}.txt").write_text("".join(x + "\n" for x in missed), newline="\n")
        nbg = int(re.search(r"n(\d+)$", d.name)[1])
        rows.append(dict(config=d.name, memories=st["memories"], aw=st["aw"], dw=st["dw"], pbits=st["pbits"],
                         R=st["rows"], nbg=nbg, seed=st["seed"],
                         **{k: st[k] for k in st if k not in ("aw", "dw", "pbits", "rows", "seed", "memories")},
                         **sim, **cov))
    with open(a.out / "rtl_mass_multi.csv", "w", newline="") as fh:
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
    g.add_argument("--words", type=int, nargs="+", required=True)
    g.add_argument("--maxdefects", type=int, default=40)
    g.add_argument("--rows", type=int, required=True)
    g.add_argument("--maps", type=int, required=True)
    g.add_argument("--shards", type=int, default=6)
    g.add_argument("--seed", type=int, default=20261127)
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
