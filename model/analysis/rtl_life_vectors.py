"""Vectors and report for the Verilator scoreboard of TRIAD-L (tb/mass_life.sh).

    python model/analysis/rtl_life_vectors.py gen --aw 8 --dw 24 --pbits 4 --rows 2 --chips 20000 --shards 10 --seed 20261129 --out build/mass_life/a8d24p4r2
    python model/analysis/rtl_life_vectors.py report build/mass_life build/export/verification

One script per chip (line types, executed in order by tb/verilator/mass_life_main.cpp):

    CHIP reset K nf {addr sa0 sa1}*nf rep ecc nsp {addr}*nsp {c0 c1}*P necc {addr}*necc    manufacturing map + BIST
    FILL d0 .. d(N-1)                       user writes of every word
    W a d                                   user write
    FLIP a mask                             soft error: xor `mask` into the stored physical word
    FLIPS i bit                             soft error in bit `bit` of spare word i
    HARD a sa0 sa1                          in-field stuck-at masks of address a
    QPASS promote nev {a kind}*nev pass_ecc alarm cum_soft cum_prom ue ue_addr nsp {addr}*nsp
                                            one pass without traffic; everything after `promote` comes from
                                            model/triad/scrub.py (events in order, statistics, spare table in order)
    RDALL nskip {a}*nskip                   read every word through the user port, compare with the written value
    BUSY seed density mode promote ncyc ninj {type a sa0 sa1 mask}*ninj
                                            random user traffic while passes run (mode 0 pulsed, 1 continuous),
                                            then two quiet passes and a full read-back (properties only)

Quiet episodes use the reference model; busy episodes inject at most one error per address over the life of
the chip, never at an address with a manufacturing fault or a previous injection.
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
from triad.hwmodel import HwConfig, allocate, effective
from triad.scrub import HARD_ECC, PROMOTED, SOFT, UE, ScrubCfg, ScrubState, scrub_pass

MIX_NAMES = ("cells", "mixed", "lines", "oehler_d1", "oehler_d2", "oehler_d3", "date06", "date06_logic")
BUDGETS = (0, 1, 2, 4, 8, 16, 31)
COV_FILES = {"scrub_ctrl": "rtl/scrub_ctrl.v", "triad_ldp": "rtl/triad_ldp.v"}


def shard(task) -> dict:
    aw, dw, pbits, rows, chips, seed, idx, out = task
    cb = 6 if dw == 24 else 7
    cw = dw + cb
    pw = cw + 2
    words = 1 << aw
    hcfg = HwConfig(words=words, code_bits=cw, pbits=pbits, rows=rows)
    scfg = ScrubCfg(words=words, dw=dw, pbits=pbits, rows=rows)
    geom = Geometry(words, pw, 2)
    rng = random.Random(f"rtl_life/{seed}/{aw}/{dw}/{pbits}/{rows}/{idx}")
    st_ = dict(chips=0, quiet=0, busy=0, ev_soft=0, ev_promoted=0, ev_hard=0, ev_ue=0, quiet_promote=0,
               inj_soft=0, inj_hard=0, inj_double=0, inj_spare=0, inj_ue_hs=0, busy_inj=0, no_reset=0)
    with open(Path(out) / f"vec_{idx:02d}.txt", "w", newline="\n") as fh:
        for chip in range(chips):
            for _ in range(30):
                mix = rng.choice(MIX_NAMES)
                raw = sample_mix(rng, geom, rng.randint(0, 10), mix)
                budget = rng.choice(BUDGETS)
                ref = allocate(raw, hcfg, budget)
                if ref.repairable:
                    break
            else:
                raw, budget = {}, 31
                ref = allocate(raw, hcfg, budget)
            reset = int(chip == 0 or rng.random() < 0.5)
            st_["no_reset"] += not reset
            st = ScrubState.empty(scfg)
            st.steer = tuple(ref.steer)
            line = [reset, budget, len(raw)]
            for a in sorted(raw):
                pol = rng.getrandbits(pw)
                st.sa0[a], st.sa1[a] = raw[a] & pol, raw[a] & ~pol
                line += [a, st.sa0[a], st.sa1[a]]
            order = list(ref.spare_order) if ref.spare_order else sorted(ref.spare_words)
            st.spares = [(a, 0) for a in order]
            ecc_words = sorted(w for w, m in raw.items() if w not in ref.spare_words
                               and effective(m, ref.steer[w // hcfg.win], cw))
            line += [1, ref.ecc_words, len(ref.spare_words)] + sorted(ref.spare_words)
            for c0, c1 in ref.steer:
                line += [-1 if c0 is None else c0, -1 if c1 is None else c1]
            line += [len(ecc_words)] + ecc_words
            fh.write("CHIP " + " ".join(map(str, line)) + "\n")

            logical = [rng.getrandbits(dw) for _ in range(words)]
            for a, d in enumerate(logical):
                st.write(a, d)
            fh.write("FILL " + " ".join(map(str, logical)) + "\n")

            raw_addrs = {a for a, m in raw.items() if m}
            nerr: dict[int, int] = {}
            hardinj: set[int] = set()
            hit: set[int] = set()
            corrupt: set[int] = set()
            cum_soft = cum_prom = 0
            ue_addr = None

            def pick(cond, tries=60):
                for _ in range(tries):
                    a = rng.randrange(words)
                    if cond(a):
                        return a
                return None

            for _q in range(rng.randint(2, 3)):
                for _ in range(rng.randint(0, 5)):
                    a = rng.randrange(words)
                    d = rng.getrandbits(dw)
                    st.write(a, d)
                    logical[a] = d
                    corrupt.discard(a)
                    fh.write(f"W {a} {d}\n")
                for _ in range(rng.randint(1, 5)):
                    kind = rng.choice(("soft", "soft", "hard", "double", "spare", "ue"))
                    free = lambda a: a not in raw_addrs and nerr.get(a, 0) == 0 and st.spare_index(a) is None
                    if kind == "soft":
                        a = pick(free)
                        if a is None:
                            continue
                        mask = 1 << rng.randrange(pw)
                        st.mem[a] ^= mask
                        nerr[a] = 1
                        fh.write(f"FLIP {a} {mask}\n")
                        st_["inj_soft"] += 1
                    elif kind == "hard":
                        a = pick(free)
                        if a is None:
                            continue
                        bit = rng.randrange(cw)
                        if st.mem[a] >> bit & 1:
                            st.sa0[a] |= 1 << bit
                        else:
                            st.sa1[a] |= 1 << bit
                        nerr[a] = 1
                        hardinj.add(a)
                        fh.write(f"HARD {a} {st.sa0[a]} {st.sa1[a]}\n")
                        st_["inj_hard"] += 1
                    elif kind == "double":
                        a = pick(free)
                        if a is None:
                            continue
                        b0, b1 = rng.sample(range(cw), 2)
                        mask = (1 << b0) | (1 << b1)
                        st.mem[a] ^= mask
                        nerr[a] = 2
                        fh.write(f"FLIP {a} {mask}\n")
                        st_["inj_double"] += 1
                    elif kind == "spare":
                        if not st.spares:
                            continue
                        i = rng.randrange(len(st.spares))
                        a, code = st.spares[i]
                        if nerr.get(a, 0):
                            continue
                        bit = rng.randrange(cw)
                        st.spares[i] = (a, code ^ (1 << bit))
                        nerr[a] = 1
                        fh.write(f"FLIPS {i} {bit}\n")
                        st_["inj_spare"] += 1
                    else:  # a soft error on a word that already carries one injected hard fault
                        a = pick(lambda a: a in hardinj and nerr.get(a, 0) == 1 and st.spare_index(a) is None)
                        if a is None:
                            continue
                        mask = 1 << rng.randrange(cw)
                        st.mem[a] ^= mask
                        nerr[a] = 2
                        fh.write(f"FLIP {a} {mask}\n")
                        st_["inj_ue_hs"] += 1
                    hit.add(a)
                promote = rng.randint(0, 1)
                res = scrub_pass(st, bool(promote), budget)
                cum_soft = min(255, cum_soft + res.soft)
                cum_prom += res.promoted
                if ue_addr is None and res.ue_first is not None:
                    ue_addr = res.ue_first
                corrupt |= {a for a, k in res.events if k == UE}
                for _a, k in res.events:
                    st_["ev_" + ("soft", "promoted", "hard", "ue")[k]] += 1
                st_["quiet"] += 1
                st_["quiet_promote"] += promote
                ev = [x for p in res.events for x in p]
                fh.write(f"QPASS {promote} {len(res.events)} " + " ".join(map(str, ev)) +
                         f" {res.pass_ecc} {int(res.budget_alarm)} {cum_soft} {cum_prom} {int(ue_addr is not None)} "
                         f"{0 if ue_addr is None else ue_addr} {len(st.spares)} " + " ".join(str(a) for a, _ in st.spares) + "\n")
                fh.write(f"RDALL {len(corrupt)} " + " ".join(map(str, sorted(corrupt))) + "\n")
            for a in sorted(corrupt):                       # the busy episodes start from a repaired array
                d = rng.getrandbits(dw)
                st.write(a, d)
                logical[a] = d
                fh.write(f"W {a} {d}\n")
            corrupt.clear()
            for _b in range(2):
                injs = []
                for _ in range(rng.randint(2, 12)):
                    a = pick(lambda a: a not in raw_addrs and a not in hit and st.spare_index(a) is None)
                    if a is None:
                        continue
                    hit.add(a)
                    if rng.random() < 0.5:
                        injs.append((0, a, 0, 0, 1 << rng.randrange(pw)))
                    else:
                        bit = rng.randrange(cw)
                        v = st.mem[a] >> bit & 1
                        injs.append((1, a, (1 << bit) if v else 0, 0 if v else (1 << bit), 0))
                    st_["busy_inj"] += 1
                density = rng.choice((2, 10, 30, 60, 100))
                fh.write(f"BUSY {rng.getrandbits(31)} {density} {rng.randint(0, 1)} {rng.randint(0, 1)} "
                         f"{rng.randint(1500, 5000)} {len(injs)} " + " ".join(" ".join(map(str, x)) for x in injs) + "\n")
                st_["busy"] += 1
            st_["chips"] += 1
    return st_


def gen(a) -> None:
    a.out.mkdir(parents=True, exist_ok=True)
    per = [a.chips // a.shards + (i < a.chips % a.shards) for i in range(a.shards)]
    tasks = [(a.aw, a.dw, a.pbits, a.rows, n, a.seed, i, str(a.out)) for i, n in enumerate(per)]
    with ProcessPoolExecutor(a.shards) as pool:
        stats = list(pool.map(shard, tasks))
    tot = {k: sum(s[k] for s in stats) for k in stats[0]}
    tot.update(aw=a.aw, dw=a.dw, pbits=a.pbits, rows=a.rows, seed=a.seed, shards=a.shards)
    (a.out / "stats.json").write_text(json.dumps(tot, indent=1) + "\n")
    print(tot)


def coverage(path: Path) -> tuple[dict, dict]:
    cov = {m: dict(line_hit=0, line_total=0, toggle_hit=0, toggle_total=0) for m in COV_FILES}
    missed = {m: [] for m in COV_FILES}
    for ln in path.read_text(errors="replace").splitlines():
        if not ln.startswith("C '"):
            continue
        body, count = ln[3:].rsplit("' ", 1)
        kv = dict(item.split("\x02", 1) for item in body.split("\x01") if "\x02" in item)
        for m, f in COV_FILES.items():
            if kv.get("f") == f and kv.get("t") in ("line", "toggle"):
                cov[m][kv["t"] + "_total"] += 1
                if int(count):
                    cov[m][kv["t"] + "_hit"] += 1
                else:
                    missed[m].append(f"{kv['t']:6s} {kv['f']}:{kv['l']} {kv.get('o', '')}")
    return cov, {m: sorted(set(v)) for m, v in missed.items()}


def report(a) -> None:
    rows = []
    a.out.mkdir(parents=True, exist_ok=True)
    for d in sorted(p for p in a.build.iterdir() if (p / "stats.json").is_file()):
        st = json.loads((d / "stats.json").read_text())
        sim = dict(sim_chips=0, mismatches=0, cycles=0, busy_reads=0, busy_ev_soft=0, busy_ev_promoted=0,
                   busy_ev_hard=0, busy_ev_ue=0)
        for f in sorted(d.glob("sim_*.txt")):
            txt = f.read_text()
            m = re.search(r"maps (\d+) mismatches (\d+) cycles (\d+)", txt)
            b = re.search(r"busy reads (\d+) soft (\d+) promoted (\d+) hard (\d+) ue (\d+)", txt)
            if not m or not b:
                raise SystemExit(f"no summary line in {f}")
            sim["sim_chips"] += int(m[1]); sim["mismatches"] += int(m[2]); sim["cycles"] += int(m[3])
            for k, v in zip(("busy_reads", "busy_ev_soft", "busy_ev_promoted", "busy_ev_hard", "busy_ev_ue"), b.groups()):
                sim[k] += int(v)
        if sim["sim_chips"] != st["chips"]:
            raise SystemExit(f"{d}: {sim['sim_chips']} chips simulated, {st['chips']} generated")
        cov, missed = coverage(d / "cov.dat")
        for m, lines in missed.items():
            (a.out / f"rtl_mass_life_uncovered_{m}_{d.name}.txt").write_text("".join(x + "\n" for x in lines), newline="\n")
        flat = {f"{m}_{k}": v for m, c in cov.items() for k, v in c.items()}
        rows.append(dict(config=d.name, aw=st["aw"], dw=st["dw"], pbits=st["pbits"], R=st["rows"], seed=st["seed"],
                         shards=st["shards"], **{k: st[k] for k in st if k not in ("aw", "dw", "pbits", "rows", "seed", "shards")},
                         **sim, **flat))
    with open(a.out / "rtl_mass_life.csv", "w", newline="") as fh:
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
    g.add_argument("--pbits", type=int, required=True)
    g.add_argument("--rows", type=int, required=True)
    g.add_argument("--chips", type=int, required=True)
    g.add_argument("--shards", type=int, default=10)
    g.add_argument("--seed", type=int, default=20261129)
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
