#!/usr/bin/env python3
r"""Generate the numbers and table bodies of the paper from results/ (nothing is typed by hand).

    python paper/gen_tables.py        # writes paper/gen/numbers.tex and the *_rows.tex table bodies

results/verification/bist_time.csv is required; --allow-missing-bist-time builds without it (the
tables that depend on it then print a "missing input" notice instead of numbers).

In the paper a number is used as \num{key}; an unknown key is a LaTeX error.
"""
from __future__ import annotations

import csv
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
OUT = ROOT / "paper" / "gen"
MIX = {"date06_logic": "dl", "date06": "dp", "oehler_d1": "da", "oehler_d2": "db", "oehler_d3": "dc", "mixed": "mx"}
ALGO = {"triad_p16": "P16", "triad_p4": "P4", "triad_rel": "P1", "greedy_joint": "GR", "ef_exact_bb": "EF",
        "ef_exact": "EN", "exact_2d": "TD"}
MIX_LABEL = {"date06_logic": "DATE'06, matrix", "date06": "DATE'06, physical", "oehler_d1": "\\\"Ohler d1",
             "oehler_d2": "\\\"Ohler d2", "oehler_d3": "\\\"Ohler d3", "mixed": "own mix"}


def rd(x, digits: int = 1) -> str:
    return str(Decimal(str(x)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def read(path: Path) -> list[dict]:
    if not path.is_file():
        sys.exit(f"gen_tables: missing {path.relative_to(ROOT)}")
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def n90_interp(rate: dict[int, float]) -> float | None:
    prev_n, prev_r = 0, 1.0
    for n in sorted(rate):
        if rate[n] < 0.9:
            return prev_n + (0.9 - prev_r) / (rate[n] - prev_r) * (n - prev_n)
        prev_n, prev_r = n, rate[n]
    return None


bs = chr(92)


def thin(v) -> str:
    return f"{int(v):,}".replace(",", r"\,")


def rng(lo: int, hi: int) -> str:
    return thin(lo) if lo == hi else f"{thin(lo)}--{thin(hi)}"


def corner_parts(name: str) -> tuple[str, str, str, str]:
    m = re.fullmatch(r"(min|nom|max)_(ss|tt|ff)_(n?)(\d+)C_(\d)v(\d+)", name)
    if not m:
        sys.exit(f"gen_tables: cannot parse corner name {name!r}")
    rc, pv, neg, t, v1, v2 = m.groups()
    return rc, pv, ("-" if neg else "") + str(int(t)), f"{v1}.{v2}"


def tex_name(n: str) -> str:
    return r"\texttt{" + n.replace("_", r"\_\allowbreak ").replace(".", r".\allowbreak ") + "}"


LEAN_ROWS = [
    ("Theorem 1, the three reductions", ["pad_reduction", "pend_reduction", "vc_reduction"]),
    ("Lemma 1", ["col_must_repair", "word_must_repair", "word_must_repair_zero"]),
    ("Theorem 2, reduction steps are sound",
     ["IsRepair.delCol", "IsRepair.of_delCol", "IsRepair.delWord", "IsRepair.of_delWord"]),
    ("Theorem 2, bound and tightness", ["kernel_bound", "Tight.bound_attained"]),
    ("Theorem 3, every repair contains a leaf", ["branching", "exists_leaf"]),
    ("Theorem 4", ["repairable_iff_enum", "min_ecc_eq_enum"]),
    ("Proposition 1", ["prepairable_iff"]),
]


def sweep_row(rows: list[dict], module: str, **where) -> dict:
    hit = [r for r in rows if r["module"] == module and all(r[k] == str(v) for k, v in where.items())]
    if len(hit) != 1:
        sys.exit(f"gen_tables: expected one row for {module} {where}, found {len(hit)}")
    return hit[0]


def module_sum(rows: list[dict], **where) -> tuple[int, float]:
    sel = [r for r in rows if r["module"] not in ("TOTAL", "triad_mem") and all(r[k] == str(v) for k, v in where.items())]
    return (sum(int(r["area_um2"]) * int(r["instances"]) for r in sel),
            sum(0.5 * int(r["instances"]) for r in sel))   # areas are rounded to um2 per instance


def check_total(rows: list[dict], total: int, name: str, **where) -> None:
    s, tol = module_sum(rows, **where)
    if abs(s - total) > tol:
        sys.exit(f"gen_tables: {name} TOTAL {total} differs from the sum of area x instances {s} by more than rounding")


def extra(nums: dict[str, str], allow_missing_bist: bool) -> dict:
    import json
    # ---- Lean
    ax = RES / "lean" / "axioms.txt"
    if not ax.is_file():
        sys.exit("gen_tables: missing results/lean/axioms.txt")
    names = set(re.findall(r"^'Triad\.([^']+)' depends", ax.read_text(encoding="utf-8"), re.M))
    nums["lean.theorems"] = str(len(names))
    body = []
    for stmt, ths in LEAN_ROWS:
        for t in ths:
            if t not in names:
                sys.exit(f"gen_tables: theorem {t} is not in results/lean/axioms.txt")
        body.append(f"{stmt} & " + ", ".join(tex_name(t) for t in ths) + r" \\" + r"\addlinespace[3pt]")
    (OUT / "lean_rows.tex").write_text("\n".join(body) + "\n", encoding="utf-8", newline="\n")

    # ---- synthesis area, layout configuration
    sweep = read(RES / "ppa" / "synth_sweep.csv")
    where = dict(pbits=4, r=2)
    tot = sweep_row(sweep, "TOTAL", **where)
    check_total(sweep, int(tot["area_um2"]), "synth_sweep.csv", **where)
    nums["area.total"], nums["area.cells"], nums["area.ffs"] = thin(tot["area_um2"]), thin(tot["cells"]), thin(tot["ffs"])
    for key, mod in (("enum", "alloc_enum"), ("dpath", "triad_datapath"), ("march", "mbist_march"),
                     ("dp", "alloc_dp"), ("ctrl", "bisr_ctrl"), ("top", "triad_bisr_top")):
        nums[f"area.{key}"] = thin(sweep_row(sweep, mod, **where)["area_um2"])
    wcs = [r for r in sweep if r["module"] == "word_class" and all(r[k] == str(v) for k, v in where.items())]
    if not wcs or len({r["area_um2"] for r in wcs}) != 1:
        sys.exit("gen_tables: word_class rows differ in area")
    wc_n = sum(int(r["instances"]) for r in wcs)   # 17 partition classifiers + 1 audit classifier
    nums["area.wc.n"], nums["area.wc.each"] = str(wc_n), thin(wcs[0]["area_um2"])
    nums["area.wc.ext"] = thin(int(wcs[0]["area_um2"]) * wc_n)
    nums["area.codec"] = thin(int(sweep_row(sweep, "ecc30_24_dec", **where)["area_um2"])
                              + int(sweep_row(sweep, "ecc30_24_enc", **where)["area_um2"]))
    nums["area.audit"] = thin(sweep_row(sweep, "ecc_audit", **where)["area_um2"])
    for pb in (1, 2, 3, 4):
        nums[f"area.sweep.p{pb}"] = thin(sweep_row(sweep, "TOTAL", pbits=pb, r=2)["area_um2"])
    ph1 = read(RES / "ppa" / "synth_sweep_phase1.csv")
    p1 = sweep_row(ph1, "TOTAL", **where)
    nums["p1.area"], nums["p1.ffs"], nums["p1.cells"] = thin(p1["area_um2"]), thin(p1["ffs"]), thin(p1["cells"])
    nums["area.pct"] = rd(100 * (int(tot["area_um2"]) / int(p1["area_um2"]) - 1))
    nums["ffs.pct"] = rd(100 * (int(tot["ffs"]) / int(p1["ffs"]) - 1))

    import yaml
    gates = {g["id"]: g["result"] for g in yaml.safe_load((RES / "verification" / "summary.yaml").read_text(encoding="utf-8"))["gates"]}

    def gate_int(gid: str, pattern: str) -> str:
        if gid not in gates:
            sys.exit(f"gen_tables: summary.yaml has no gate {gid}")
        m = re.search(pattern, gates[gid])
        if not m:
            sys.exit(f"gen_tables: gate {gid} result {gates[gid]!r} does not match {pattern!r}")
        return m.group(1).replace(",", r"\,")
    nums["ver.pytest"] = gate_int("model_tests", r"^(\d+) passed")
    nums["ver.datapath"] = gate_int("datapath", r"^(\d+) of \1")
    nums["ver.system"] = gate_int("system", r"^(\d+) of \1 in each of (\d+)")
    nums["ver.system.cfgs"] = re.search(r"each of (\d+)", gates["system"]).group(1)
    nums["ver.lint"] = gate_int("lint", r"^(\d+) warnings")
    nums["ver.gls"] = gate_int("gls", r"^(\d+) of \1 cases")
    fc = (RES / "reliability" / "fit_constants.txt").read_text(encoding="utf-8")
    m = re.search(r"without ECC: SDC ([0-9.eE+-]+) FIT", fc)
    if not m:
        sys.exit("gen_tables: no 'without ECC: SDC' line in fit_constants.txt")
    nums["fit.noecc"] = rd(m.group(1), 1)

    tag = (RES / "asic" / "CURRENT").read_text().strip()
    adir = RES / "asic" / tag
    for f in ("metrics.json", "config.json", "drc_blackbox.rpt", "timing_corners.csv", "macro_paths.csv",
              "sta_checks_summary.csv", "sta_checks_corners.csv"):
        if not (adir / f).is_file():
            sys.exit(f"gen_tables: missing results/asic/{tag}/{f}")
    metrics = json.loads((adir / "metrics.json").read_text())
    cfg = json.loads((adir / "config.json").read_text())

    def met(k):
        if k not in metrics:
            sys.exit(f"gen_tables: metrics.json has no {k!r}")
        return metrics[k]

    nums["macro.mm2"] = rd(met("design__instance__area__macros") / 1e6, 2)

    large = read(RES / "ppa" / "synth_large.csv")
    keys = {(r["aw"], r["dw"], r["pbits"], r["r"]) for r in large}
    if len(keys) != 1:
        sys.exit("gen_tables: synth_large.csv holds more than one configuration")
    aw, dw, pb, rr = (int(x) for x in keys.pop())
    nums["large.words"], nums["large.parts"], nums["large.r"], nums["large.dw"] = thin(2 ** aw), str(2 ** pb), str(rr), str(dw)
    lt = sweep_row(large, "TOTAL")
    nums["large.area"], nums["large.cells"], nums["large.ffs"] = thin(lt["area_um2"]), thin(lt["cells"]), thin(lt["ffs"])
    check_total(large, int(lt["area_um2"]), "synth_large.csv")
    parts = sorted(((int(r["area_um2"]) * int(r["instances"]), r["module"]) for r in large
                    if r["module"] not in ("TOTAL", "triad_mem")), reverse=True)
    for i in (0, 1):
        nums[f"large.m{i + 1}.name"] = tex_name(parts[i][1])
        nums[f"large.m{i + 1}.area"] = thin(parts[i][0])

    # ---- layout and sign-off
    period = float(cfg["CLOCK_PERIOD"])
    nums["clk.ns"] = rd(period, 0)
    nums["clk.mhz"] = rd(1000 / period, 0)
    env = (ROOT / "tools" / "env.sh").read_text()
    m = re.search(r"LIBRELANE_IMAGE:-[^:}]+:([0-9][0-9.]*)\}", env)
    if not m:
        sys.exit("gen_tables: no LibreLane version in tools/env.sh")
    nums["ll.version"] = m.group(1)
    nums["die.mm2"] = rd(met("design__die__area") / 1e6, 3)
    da = cfg["DIE_AREA"]
    nums["die.w"], nums["die.h"] = rd((da[2] - da[0]) / 1000, 2), rd((da[3] - da[1]) / 1000, 2)
    pw = sorted((adir).glob("sta_nom_tt_*/power.rpt"))
    if not pw:
        sys.exit("gen_tables: no nom_tt power report")
    pm = re.search(r"^Total\s+(?:\S+\s+){3}(\S+)\s+\S+%\s*$", pw[0].read_text(), re.M)
    if not pm:
        sys.exit("gen_tables: no Total row in power report")
    nums["power.mw"] = rd(float(pm.group(1)) * 1000)
    dm = re.search(r"total:\s*(\d+)", (adir / "drc_blackbox.rpt").read_text())
    if not dm:
        sys.exit("gen_tables: no total line in drc_blackbox.rpt")
    nums["sg.drc"] = dm.group(1)
    nums["sg.route"], nums["sg.lvs"] = str(met("route__drc_errors")), str(met("design__lvs_error__count"))
    nums["sg.ant.pins"], nums["sg.ant.nets"] = str(met("antenna__violating__pins")), str(met("antenna__violating__nets"))

    summ = {r["check"]: r for r in read(adir / "sta_checks_summary.csv")}
    for c in ("max_slew", "max_fanout", "max_cap"):
        if c not in summ:
            sys.exit(f"gen_tables: sta_checks_summary.csv has no {c}")
    ccorn = {r["corner"]: r for r in read(adir / "sta_checks_corners.csv")}
    slow = ccorn.get("max_ss_100C_1v60") or sys.exit("gen_tables: sta_checks_corners.csv has no max_ss_100C_1v60")
    nums["slew.typ"], nums["slew.slow"] = thin(summ["max_slew"]["violations"]), thin(slow["max_slew"])
    nums["fanout"], nums["fanout.limit"] = thin(summ["max_fanout"]["violations"]), summ["max_fanout"]["limit"]
    nums["cap.typ"], nums["cap.slow"] = thin(summ["max_cap"]["violations"]), thin(slow["max_cap"])
    nums["diode.n"], nums["diode.att"] = thin(slow["max_slew_diode_pins"]), thin(slow["max_slew_pins_with_diode"])
    nums["diode.share"] = rd(100 * (int(slow["max_slew_diode_pins"]) + int(slow["max_slew_pins_with_diode"]))
                             / int(slow["max_slew"]), 0)

    tc = read(adir / "timing_corners.csv")
    mp = {r["corner"]: r for r in read(adir / "macro_paths.csv")}
    if {r["corner"] for r in tc} != set(mp):
        sys.exit("gen_tables: timing_corners.csv and macro_paths.csv list different corners")
    nums["ws.min"] = rd(min(float(r["setup_slack_ns"]) for r in tc), 2)
    nums["wh.min"] = rd(min(float(r["hold_slack_ns"]) for r in tc), 2)
    nums["period.min"] = rd(period - min(float(r["setup_slack_ns"]) for r in tc), 2)
    nums["macro.read.min"] = rd(min(float(r["read_setup_ns"]) for r in mp.values()), 2)
    nums["nviol.slow.slew"] = nums["slew.slow"]
    rows = []
    for pv in ("ss", "tt", "ff"):
        grp = [r for r in tc if corner_parts(r["corner"])[1] == pv]
        if len(grp) != 3:
            sys.exit(f"gen_tables: expected three extractions for {pv}")
        _, _, t, v = corner_parts(grp[0]["corner"])
        label = f"{pv}, {t.replace('-', '$-$')}\\,$^\\circ$C, {v}\\,V"
        mg = [mp[r["corner"]] for r in grp]
        cells = [min(float(r["setup_slack_ns"]) for r in grp), min(float(r["hold_slack_ns"]) for r in grp),
                 min(float(r["write_setup_ns"]) for r in mg), min(float(r["read_setup_ns"]) for r in mg),
                 min(float(r["write_hold_ns"]) for r in mg)]
        rows.append(f"{label} & " + " & ".join(rd(c, 2) for c in cells) + r" \\")
        for ck, c in zip(("setup", "hold", "ws", "rs", "wh"), cells):
            nums[f"corner.{pv}.{ck}"] = rd(c, 2)
    (OUT / "corners_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")

    # ---- phase-1 layout and test time
    t15 = read(RES / "asic" / "try15" / "timing_corners.csv")
    c15 = json.loads((RES / "asic" / "try15" / "config.json").read_text())
    p1_period = float(c15["CLOCK_PERIOD"])
    nums["p1.clk.ns"] = rd(p1_period, 0)
    nums["p1.ws.min"] = rd(min(float(r["setup_slack_ns"]) for r in t15), 2)

    bt = RES / "verification" / "bist_time.csv"
    if not bt.is_file():
        if not allow_missing_bist:
            sys.exit("gen_tables: missing results/verification/bist_time.csv (use --allow-missing-bist-time to build without it)")
        miss = r"%s{%d}{@{}l@{}}{%semph{missing input: results/verification/bist%s_time.csv}} %s%s" % (
            bs + "multicolumn", 5, bs, bs, bs, bs)
        (OUT / "testtime_rows.tex").write_text(miss + chr(10), encoding="utf-8", newline=chr(10))
        miss2 = miss.replace("{5}{@{}l@{}}", "{2}{l}")
        pipe_tail = [miss2, miss2]
    else:
        btrows = {(r["rtl"], r["config"]): r for r in read(bt)}

        def btrow(rtl: str, config: str) -> dict:
            r = btrows.get((rtl, config)) or sys.exit(f"gen_tables: bist_time.csv has no row {rtl}/{config}")
            if int(r["mismatches"]) or int(r["maps"]) <= 0 or int(r["faulty_repairable"]) <= 0:
                sys.exit(f"gen_tables: bist_time.csv row {rtl}/{config} has mismatches or no repairable maps")
            return r

        body = []
        for pbv in (2, 3, 4):
            r = btrow("current", f"a8d24p{pbv}r2n6")
            rep = (int(r["rep_min_cycles"]), int(r["rep_max_cycles"]))
            ms = [x * period / 1e6 for x in rep]
            mstxt = rd(ms[0], 2) if rep[0] == rep[1] else f"{rd(ms[0], 2)}--{rd(ms[1], 2)}"
            unrep = rng(int(r["unrep_min_cycles"]), int(r["unrep_max_cycles"]))
            body.append(f"{2 ** pbv} & {thin(r['clean_cycles'])} & {rng(*rep)} & {unrep} & {mstxt} \\\\")
            nums[f"tt.rep.p{2 ** pbv}"] = rng(*rep)
            nums[f"tt.clean.p{2 ** pbv}"] = thin(r["clean_cycles"])
            nums[f"tt.unrep.p{2 ** pbv}"] = unrep
            nums[f"tt.ms.p{2 ** pbv}"] = mstxt
        (OUT / "testtime_rows.tex").write_text("\n".join(body) + "\n", encoding="utf-8", newline="\n")
        old, new = btrow("bfc05d1", "a8d24p4r2n6"), btrow("current", "a8d24p4r2n6")
        o = (int(old["rep_min_cycles"]), int(old["rep_max_cycles"]))
        n = (int(new["rep_min_cycles"]), int(new["rep_max_cycles"]))
        lo, hi = 100 * (n[0] / o[1] - 1), 100 * (n[1] / o[0] - 1)
        pct = rd(lo) if rd(lo) == rd(hi) else f"{rd(lo)}--{rd(hi)}"
        nums["pipe.old.rep"], nums["pipe.new.rep"], nums["pipe.rep.pct"] = rng(*o), rng(*n), pct

        def msr(c: tuple[int, int], per: float) -> str:
            a, b = (x * per / 1e6 for x in c)
            return rd(a, 2) if rd(a, 2) == rd(b, 2) else f"{rd(a, 2)}--{rd(b, 2)}"
        nums["pipe.old.ms"], nums["pipe.new.ms"] = msr(o, p1_period), msr(n, period)
        nums["pipe.old.clean"], nums["pipe.new.clean"] = rng(int(old["clean_cycles"]), int(old["clean_cycles"])), \
            rng(int(new["clean_cycles"]), int(new["clean_cycles"]))
        pipe_tail = [f"{nums['pipe.old.rep']} & {nums['pipe.new.rep']} ($+${pct}\\,\\%) \\\\",
                     f"{nums['pipe.old.ms']} & {nums['pipe.new.ms']} \\\\"]
    wc_path = RES / "verification" / "window128_check.csv"
    if wc_path.is_file():
        wr = read(wc_path)
        if len(wr) != 1 or wr[0]["config"] != "a8d24p1r2n6" or int(wr[0]["mismatches"]) <= 0:
            sys.exit("gen_tables: window128_check.csv must hold one a8d24p1r2n6 row with mismatches > 0")
        nums["w128.bad"], nums["w128.maps"] = str(int(wr[0]["mismatches"])), str(int(wr[0]["maps"]) + 1)
        wf = read(RES / "verification" / "window128_fixed.csv")   # the same maps after the counters were widened
        if len(wf) != 1 or any(wf[0][k] != wr[0][k] for k in ("config", "seed", "maps")) or int(wf[0]["mismatches"]):
            sys.exit("gen_tables: window128_fixed.csv must hold the same run as window128_check.csv with 0 mismatches")
        nums["w128.fixed"] = wf[0]["mismatches"]
    elif not allow_missing_bist:
        sys.exit("gen_tables: missing results/verification/window128_check.csv (use --allow-missing-bist-time to build without it)")
    pipe = [
        f"Clock period of the layout & {nums['p1.clk.ns']}\\,ns, macro not timed & {nums['clk.ns']}\\,ns, macro timed \\\\",
        f"Worst setup slack over its corners, ns & {nums['p1.ws.min']} & {nums['ws.min']} \\\\",
        f"Cell area after synthesis, \\textmu m$^2$ & {nums['p1.area']} & {nums['area.total']} ($+${nums['area.pct']}\\,\\%) \\\\",
        f"Flip-flops & {nums['p1.ffs']} & {nums['area.ffs']} \\\\",
        "Read latency, clock edges & 2 & 3 \\\\",
        "Self-repair of a faulty memory, cycles & " + pipe_tail[0],
        "The same at the layout clock, ms & " + pipe_tail[1],
    ]
    (OUT / "pipeline_rows.tex").write_text("\n".join(pipe) + "\n", encoding="utf-8", newline="\n")
    return {"bist": bt.is_file(), "window": wc_path.is_file()}


def multimem(nums: dict[str, str], gates: str) -> None:
    """TRIAD-M: pooled against independent repair (results/multimem), area (results/ppa/synth_multi.csv)
    and the RTL regression (results/verification/rtl_mass_multi.csv)."""
    mm = read(RES / "multimem" / "yield.csv")
    if {r["trials"] for r in mm} != {"10000"} or {r["words"] for r in mm} != {"512+256+256"}:
        sys.exit("gen_tables: results/multimem/yield.csv is not the 10 000-map run on 512+256+256 words")
    rate: dict[tuple[str, str], dict[int, float]] = {}
    for r in mm:
        sid = ("p" + r["R"] if r["scheme"] == "pooled" else "s" + r["R"].replace("+", "")) + "k" + r["ecc_budget"]
        rate.setdefault((r["mix"], sid), {})[int(r["defects"])] = int(r["repaired"]) / int(r["trials"])
    for (mix, sid), curve in rate.items():
        v = n90_interp(curve)
        nums[f"mm.{MIX[mix]}.{sid}"] = rd(v) if v is not None else f"$>${max(curve)}"
    for mix in MIX:   # the text says a pool of six beats independent wrappers with 4+2+2 words in every row
        for k in ("k0", "k8"):
            pool, split = (n90_interp(rate[(mix, sid + k)]) for sid in ("p6", "s422"))
            if split is None or (pool is not None and pool <= split):
                sys.exit(f"gen_tables: pool of 6 does not beat 4+2+2 for {mix} {k}; change the text of the paper")
    cols = ("s222k0", "s422k0", "p6k0", "p8k0", "s422k8", "p6k8", "p8k8")
    (OUT / "multimem_rows.tex").write_text("\n".join(
        f"{MIX_LABEL[mix]} & " + " & ".join(nums[f"mm.{MIX[mix]}.{c}"] for c in cols) + " \\\\"
        for mix in ("oehler_d1", "oehler_d2", "oehler_d3", "date06", "date06_logic", "mixed")) + "\n",
        encoding="utf-8", newline="\n")

    total = {r["config"]: int(r["area_um2"]) for r in read(RES / "ppa" / "synth_multi.csv") if r["module"] == "TOTAL"}

    def area(*cfgs: str) -> int:
        missing = [c for c in cfgs if c not in total]
        if missing:
            sys.exit(f"gen_tables: results/ppa/synth_multi.csv has no TOTAL row for {missing}")
        return sum(total[c] for c in cfgs)

    for c, a in total.items():
        nums["mma." + c.replace("_", ".")] = thin(a)
    one, big = "single_aw8_p4_r2", "single_aw9_p5_r"
    ind222, ind422 = area(big + "2", one, one), area(big + "4", one, one)
    nums["mma.ind222"], nums["mma.ind422"] = thin(ind222), thin(ind422)
    for r_ in (2, 4, 6):
        a = area(f"multi_512_256_256_r{r_}")
        nums[f"mma.pct222.r{r_}"], nums[f"mma.pct422.r{r_}"] = rd(100 * a / ind222, 0), rd(100 * a / ind422, 0)
    nums["mma.per256"] = thin(round((area("multi_256_256_256_256_r2") - area("multi_256_r2")) / 3))
    rows = []
    for label, stem, parts in (("256", "multi_256", [one]), ("256 + 256", "multi_256_256", [one] * 2),
                               ("512 + 256 + 256", "multi_512_256_256", [big + "2", one, one]),
                               ("4 $\\times$ 256", "multi_256_256_256_256", [one] * 4)):
        ind = area(*parts)
        rows.append(f"{label} & {thin(ind)} & " + " & ".join(
            f"{thin(area(f'{stem}_r{r_}'))} ({rd(100 * area(f'{stem}_r{r_}') / ind, 0)}\\,\\%)" for r_ in (2, 4)) + " \\\\")
    (OUT / "mmarea_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")

    mass = read(RES / "verification" / "rtl_mass_multi.csv")
    if any(int(r["mismatches"]) or r["sim_maps"] != r["maps"] for r in mass):
        sys.exit("gen_tables: rtl_mass_multi.csv reports mismatches")
    nums["mm.mass.maps"] = thin(sum(int(r["maps"]) for r in mass))
    nums["mm.mass.three"] = thin(sum(int(r["maps"]) for r in mass if r["memories"] == "512+256+256"))
    nums["mm.mass.cfgs"] = str(len(mass))
    for gid, key, pat in (("multi_mutation", "mm.mutants", r"(\d+) of (\d+)"),
                          ("multi_system", "mm.directed", r"(\d+) of (\d+) directed")):
        m = re.search(rf'id: {gid},.*?result: "{pat}', gates)
        if not m or m.group(1) != m.group(2):
            sys.exit(f"gen_tables: gate {gid} is not 'N of N' in results/verification/summary.yaml")
        nums[key] = m.group(1)


def multilayout(nums: dict[str, str]) -> None:
    """Place-and-route runs of the three-memory system: results/asic/<CURRENT_MULTI> and the run table."""
    import json
    tag = (RES / "asic" / "CURRENT_MULTI").read_text().strip()
    adir = RES / "asic" / tag
    for f in ("metrics.json", "config.json", "drc_blackbox.rpt", "timing_corners.csv", "macro_paths.csv",
              "sta_checks_summary.csv", "sta_checks_corners.csv", "gls_functional.txt", "constraints.sdc"):
        if not (adir / f).is_file():
            sys.exit(f"gen_tables: missing results/asic/{tag}/{f}")
    metrics = json.loads((adir / "metrics.json").read_text())
    cfg = json.loads((adir / "config.json").read_text())
    period = float(cfg["CLOCK_PERIOD"])
    nums["ml.clk.ns"], nums["ml.clk.mhz"] = rd(period, 0), rd(1000 / period, 1)
    da = cfg["DIE_AREA"]
    nums["ml.die.w"], nums["ml.die.h"] = rd((da[2] - da[0]) / 1000, 2), rd((da[3] - da[1]) / 1000, 2)
    nums["ml.die.mm2"] = rd(metrics["design__die__area"] / 1e6, 2)
    nums["ml.macro.mm2"] = rd(metrics["design__instance__area__macros"] / 1e6, 2)
    nums["ml.cells"] = thin(metrics["design__instance__count__stdcell"])
    nums["ml.sg.route"], nums["ml.sg.lvs"] = str(metrics["route__drc_errors"]), str(metrics["design__lvs_error__count"])
    nums["ml.sg.ant.pins"], nums["ml.sg.ant.nets"] = str(metrics["antenna__violating__pins"]), str(metrics["antenna__violating__nets"])
    nums["ml.magic"] = thin(metrics["magic__drc_error__count"])
    dm = re.search(r"total:\s*(\d+)", (adir / "drc_blackbox.rpt").read_text())
    if not dm:
        sys.exit(f"gen_tables: no total line in {tag}/drc_blackbox.rpt")
    nums["ml.sg.drc"] = dm.group(1)
    pw = sorted(adir.glob("sta_nom_tt_*/power.rpt"))
    pm = re.search(r"^Total\s+(?:\S+\s+){3}(\S+)\s+\S+%\s*$", pw[0].read_text(), re.M) if pw else None
    if not pm:
        sys.exit(f"gen_tables: no Total row in the nom_tt power report of {tag}")
    nums["ml.power.mw"] = rd(float(pm.group(1)) * 1000)

    tc = read(adir / "timing_corners.csv")
    mp = read(adir / "macro_paths.csv")
    if len(tc) != 9 or {r["corner"] for r in tc} != {r["corner"] for r in mp} or len({r["macro"] for r in mp}) != 3:
        sys.exit(f"gen_tables: {tag} needs nine corners and three macros in its timing files")
    ws, wh = (min(float(r[k]) for r in tc) for k in ("setup_slack_ns", "hold_slack_ns"))
    if ws < 0 or wh < 0 or any(float(r[k]) < 0 for r in mp for k in ("write_setup_ns", "read_setup_ns", "write_hold_ns", "read_hold_ns")):
        sys.exit(f"gen_tables: {tag} has a timing violation; the paper says it has none")
    nums["ml.ws.min"], nums["ml.wh.min"], nums["ml.period.min"] = rd(ws, 2), rd(wh, 2), rd(period - ws, 2)
    nums["ml.macro.ws.min"] = rd(min(float(r["write_setup_ns"]) for r in mp), 2)
    nums["ml.macro.rs.min"] = rd(min(float(r["read_setup_ns"]) for r in mp), 2)
    summ = {r["check"]: r for r in read(adir / "sta_checks_summary.csv")}
    slow = {r["corner"]: r for r in read(adir / "sta_checks_corners.csv")}["max_ss_100C_1v60"]
    nums["ml.slew.typ"], nums["ml.slew.slow"] = thin(summ["max_slew"]["violations"]), thin(slow["max_slew"])
    nums["ml.fanout"] = thin(summ["max_fanout"]["violations"])
    nums["ml.cap.typ"], nums["ml.cap.slow"] = thin(summ["max_cap"]["violations"]), thin(slow["max_cap"])
    nums["ml.diode.share"] = rd(100 * (int(slow["max_slew_diode_pins"]) + int(slow["max_slew_pins_with_diode"]))
                                / int(slow["max_slew"]), 0)
    g = re.search(r"^total: (\d+) of (\d+) PASS", (adir / "gls_functional.txt").read_text(), re.M)
    if not g or g.group(1) != g.group(2):
        sys.exit(f"gen_tables: {tag}/gls_functional.txt is not 'N of N PASS'")
    nums["ml.gls"] = g.group(1)

    runs = read(RES / "asic" / "librelane_multi_run_table.csv")
    if len(runs) < 3 or runs[2]["run_tag"] != "p5_m3":
        sys.exit("gen_tables: the paper describes three pre-audit runs of which the third closed at 21 ns")
    first, second = runs[0], runs[1]
    cur = [r for r in runs if r["run_tag"] == tag]
    if not cur or cur[0]["flow_status"] != "completed" or float(cur[0]["setup_wns_max_ss_ns"]) < 0             or float(cur[0]["hold_wns"]) < 0:
        sys.exit("gen_tables: CURRENT_MULTI is not a completed run that meets timing")
    if not (first["clock_period_ns"] == second["clock_period_ns"] == "20" and float(first["setup_wns_max_ss_ns"]) < 0
            and float(second["setup_wns_max_ss_ns"]) < 0 and float(first["hold_wns"]) < 0 <= float(second["hold_wns"])
            and all(float(r[k]) >= 0 for r in (first, second) for k in ("setup_wns_nom_ss_ns", "setup_wns_min_ss_ns"))):
        sys.exit("gen_tables: the first two multi-memory runs are not what the paper describes")
    nums["ml.runs"] = str(len(runs))
    nums["ml.run1.viol"], nums["ml.run2.viol"] = rd(-float(first["setup_wns_max_ss_ns"]), 2), rd(-float(second["setup_wns_max_ss_ns"]), 2)
    nums["ml.run1.rst"] = rd(-float(first["hold_wns"]), 2)


def infield(nums: dict[str, str]) -> None:
    """TRIAD-L: stored regression evidence, area, lifetime comparison and layout of results/asic/<CURRENT_LIFE>."""
    import json
    V = RES / "verification"
    tr = read(V / "rtl_life_transparency.csv")
    if not tr or any(r["identical"] != "1" or int(r["mismatches_life"]) or r["cycles_life"] != r["cycles_ref"] for r in tr):
        sys.exit("gen_tables: rtl_life_transparency.csv: the extended wrapper is not identical to the original")
    nums["lf.tr.maps"] = thin(sum(int(r["maps"]) for r in tr))
    ms = read(V / "rtl_mass_life.csv")
    if not ms or any(int(r["mismatches"]) or int(r["busy_ev_ue"]) or r["sim_chips"] != r["chips"] for r in ms):
        sys.exit("gen_tables: rtl_mass_life.csv has a mismatch or an uncorrectable event in a busy episode")
    nums["lf.cfgs"] = str(len(ms))
    for key, col in (("chips", "chips"), ("quiet", "quiet"), ("busy", "busy"), ("busy.reads", "busy_reads")):
        nums["lf." + key] = thin(sum(int(r[col]) for r in ms))
    dr = read(V / "life_directed.csv")
    if not dr or any(r["passed"] != r["tests"] for r in dr):
        sys.exit("gen_tables: life_directed.csv: not every directed test passes")
    d24 = next(r for r in dr if "DW=24" in r["config"])
    nums["lf.directed"], nums["lf.pass.cycles"] = d24["tests"], thin(d24["clean_pass_cycles"])
    mu = read(V / "life_mutation.csv")
    if not mu or any(r["detected_by"] in ("", "none", "not applied", "build failed") for r in mu):
        sys.exit("gen_tables: life_mutation.csv: a mutant is not detected")
    nums["lf.mutants"] = str(len(mu))
    sl = {(r["design"], r["pbits"], r["r"]): r for r in read(RES / "ppa" / "synth_life.csv") if r["module"] == "TOTAL"}
    base, life = sl[("triad_bisr_top", "4", "2")], sl[("triad_life_top", "4", "2")]
    sweep = next(r for r in read(RES / "ppa" / "synth_sweep.csv") if r["pbits"] == "4" and r["r"] == "2" and r["module"] == "TOTAL")
    if base["area_um2"] != sweep["area_um2"]:
        sys.exit("gen_tables: synth_life.csv baseline differs from synth_sweep.csv")
    add = int(life["area_um2"]) - int(base["area_um2"])
    nums["lf.area.add"], nums["lf.area.pct"] = thin(add), rd(100 * add / int(base["area_um2"]), 1)

    # ---- lifetime comparison
    prm = json.loads((RES / "lifecycle" / "lifecycle_params.json").read_text())
    lc = read(RES / "lifecycle" / "lifecycle.csv")
    trials = {r["trials"] for r in lc}
    if trials != {"100000"} or prm["params"]["budget"] != 8:
        sys.exit("gen_tables: lifecycle.csv is not the 100 000-die run with K = 8")
    nums["lf.life.trials"] = thin(100000)

    def pt(mix, h, policy, boot=""):
        hits = [r for r in lc if r["mix"] == mix and r["K"] == "8" and float(r["hard_mean"]) == h and r["policy"] == policy
                and (r["boot_h"] == "" or float(r["boot_h"]) == float(boot or 0))]
        if len(hits) != 1:
            sys.exit(f"gen_tables: lifecycle.csv: {len(hits)} rows for {mix} H={h} {policy} {boot}")
        return hits[0]

    cols = (("ecc_only", ""), ("promote", ""), ("reboot", "720"), ("promote_reboot", "720"), ("reboot", "8760"),
            ("promote_reboot", "8760"))
    rows = []
    for h in (1.0, 2.0, 4.0, 8.0):
        cells = []
        for pol, boot in cols:
            r = pt("none", h, pol, boot)
            if r["fail_boot"] != "0":
                sys.exit("gen_tables: a fresh die was rejected at power-on in the lifetime table")
            cells.append(thin(r["fail_double"]))
            nums[f"lf.t.{int(h)}.{len(cells) - 1}"] = thin(r["fail_double"])
        rows.append(f"{int(h)} & " + " & ".join(cells) + r" \\")
    (OUT / "life_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    e1, p1 = int(pt("none", 1.0, "ecc_only")["fail_double"]), int(pt("none", 1.0, "promote")["fail_double"])
    e8, p8 = int(pt("none", 8.0, "ecc_only")["fail_double"]), int(pt("none", 8.0, "promote")["fail_double"])
    if not (p1 and p8):
        sys.exit("gen_tables: promotion has no failures at H = 1 or 8; the gain is undefined")
    nums["lf.gain.h1"], nums["lf.gain.h8"] = rd(e1 / p1, 0), rd(e8 / p8, 1)
    nums["lf.y.h4.bist"] = thin(pt("none", 4.0, "reboot", "8760")["fail_double"])
    nums["lf.y.h4.both"] = thin(pt("none", 4.0, "promote_reboot", "8760")["fail_double"])
    nums["lf.od.ecc"] = thin(pt("oehler_d2", 2.0, "ecc_only")["fail_double"])
    nums["lf.od.prom"] = thin(pt("oehler_d2", 2.0, "promote")["fail_double"])
    od = pt("oehler_d2", 2.0, "reboot", "720")
    nums["lf.od.bist"], nums["lf.od.rej"] = thin(od["fail_double"]), thin(od["fail_boot"])

    # ---- layout of the selected run
    tag = (RES / "asic" / "CURRENT_LIFE").read_text().strip()
    adir = RES / "asic" / tag
    for f in ("metrics.json", "drc_blackbox.rpt", "timing_corners.csv", "macro_paths.csv", "macro_paths_port1.csv",
              "sta_checks_summary.csv", "sta_checks_corners.csv", "gls_functional.txt"):
        if not (adir / f).is_file():
            sys.exit(f"gen_tables: missing results/asic/{tag}/{f}")
    metrics = json.loads((adir / "metrics.json").read_text())
    tc = read(adir / "timing_corners.csv")
    if len(tc) != 9:
        sys.exit(f"gen_tables: {tag} needs nine corners")
    ws, wh = (min(float(r[k]) for r in tc) for k in ("setup_slack_ns", "hold_slack_ns"))
    dm = re.search(r"total:\s*(\d+)", (adir / "drc_blackbox.rpt").read_text())
    g = re.search(r"^total: (\d+) of (\d+) PASS", (adir / "gls_functional.txt").read_text(), re.M)
    bad = [name for name, ok in (
        ("setup", ws >= 0), ("hold", wh >= 0), ("routing", metrics["route__drc_errors"] == 0),
        ("LVS", metrics["design__lvs_error__count"] == 0),
        ("antenna", metrics["antenna__violating__pins"] == 0 and metrics["antenna__violating__nets"] == 0),
        ("abstract DRC", bool(dm) and dm.group(1) == "0"), ("GLS", bool(g) and g.group(1) == g.group(2))) if not ok]
    if bad:
        sys.exit(f"gen_tables: layout {tag} does not satisfy what the paper says: {', '.join(bad)}")
    nums["lf.ly.ws"], nums["lf.ly.wh"] = rd(ws, 2), rd(wh, 2)
    cfg_l = json.loads((adir / "config.json").read_text())
    nums["lf.ly.clk"] = rd(float(cfg_l["CLOCK_PERIOD"]), 0)
    p1m = read(adir / "macro_paths_port1.csv")
    nums["lf.ly.p1.rs"] = rd(min(float(r["read_setup_ns"]) for r in p1m), 2)
    summ = {r["check"]: r for r in read(adir / "sta_checks_summary.csv")}
    slow = {r["corner"]: r for r in read(adir / "sta_checks_corners.csv")}["max_ss_100C_1v60"]
    nums["lf.ly.slew.typ"], nums["lf.ly.slew.slow"] = thin(summ["max_slew"]["violations"]), thin(slow["max_slew"])
    nums["lf.ly.fanout"] = thin(summ["max_fanout"]["violations"])
    nums["lf.ly.cap.typ"], nums["lf.ly.cap.slow"] = thin(summ["max_cap"]["violations"]), thin(slow["max_cap"])
    nums["lf.ly.cells"] = thin(metrics["design__instance__count__stdcell"])
    pw = sorted(adir.glob("sta_nom_tt_*/power.rpt"))
    pm = re.search(r"^Total\s+(?:\S+\s+){3}(\S+)\s+\S+%\s*$", pw[0].read_text(), re.M) if pw else None
    if not pm:
        sys.exit(f"gen_tables: no Total row in the nom_tt power report of {tag}")
    nums["lf.ly.power.mw"] = rd(float(pm.group(1)) * 1000)
    runs = read(RES / "asic" / "librelane_life_run_table.csv")
    tags = [r["run_tag"] for r in runs]
    if runs[0]["run_tag"] != "p6_l1" or tag not in tags or float(runs[0]["setup_wns_max_ss_ns"]) >= 0:
        sys.exit("gen_tables: the paper describes a failed first run p6_l1 followed by the selected run")
    nums["lf.ly.run1.viol"] = rd(-float(runs[0]["setup_wns_max_ss_ns"]), 2)
    if not (adir / "path_groups.txt").is_file():
        sys.exit(f"gen_tables: no path_groups.txt for {tag} (the paper names the worst path group of the in-field layout)")
    rows = read(adir / "path_groups.txt")
    worst = min(rows, key=lambda r: float(r["worst_slack_ns"]))
    if not worst["start_net"].startswith("u_march."):
        sys.exit("gen_tables: the paper says the worst path of the in-field layout starts in the March engine")
    aud = [r for r in rows if r["start_net"].startswith("u_audit.")]
    if not aud:
        sys.exit("gen_tables: no path row starts in the ECC-word store of the in-field layout")
    nums["lf.ly.audcone"] = rd(min(float(r["worst_slack_ns"]) for r in aud), 2)
    nums["lf.gls"] = g.group(1)


def soc(nums: dict[str, str]) -> None:
    """TRIAD-SoC: the five scenarios, the random dies, the mutants and the firmware size (results/soc)."""
    S = RES / "soc"
    rows = {r["scenario"]: r for r in read(S / "soc_summary.csv")}
    need = ("s1_clean", "s2_repaired", "s3_rejected", "s4_infield", "s5_uncorrectable", "s6_coupling", "s7_late_ecc")
    if tuple(rows) != need or any(r["result"] != "PASS" for r in rows.values()):
        sys.exit("gen_tables: soc_summary.csv is not S1-S7 with every scenario passing")
    s2, s3, s4 = rows["s2_repaired"], rows["s3_rejected"], rows["s4_infield"]
    if not (s2["bist_pass"] == "1" and int(s2["ecc"]) >= 1 and s2["spare"] == "2" and s2["run_match"] == "MATCH"
            and int(s2["cpu_corrected"]) > 0 and s2["cpu_uncorrectable"] == "0"):
        sys.exit("gen_tables: S2 does not show a repaired die with ECC-reliant words and correct execution")
    if s3["bist_pass"] != "0":
        sys.exit("gen_tables: S3 must be rejected")
    if s4["loop_mismatches"] != "0" or s4["cpu_uncorrectable"] != "0":
        sys.exit("gen_tables: S4 has loop mismatches or uncorrectable processor reads")
    s5 = (S / "s5_uncorrectable.log").read_text()
    if "UNCORRECTABLE scrub=1" not in s5 or "uncorrectable=1" not in s5:
        sys.exit("gen_tables: S5 does not report the uncorrectable word")
    rnd = read(S / "soc_random.csv")
    if not rnd or any(r["result"] != "PASS" or r["model_pass"] != r["rtl_pass"] for r in rnd):
        sys.exit("gen_tables: a random die disagrees with the model")
    mu = read(S / "soc_mutation.csv")
    if not mu or any(not r["detected_by"] or r["detected_by"] in ("none", "not applied") for r in mu):
        sys.exit("gen_tables: a SoC mutant is not detected")
    fs = read(S / "firmware_size.csv")[0]
    runs = re.search(r"LOOP runs=(\d+) ", (S / "s4_infield.log").read_text())
    if not runs:
        sys.exit("gen_tables: no LOOP line in s4_infield.log")
    ecc = int(s2["ecc"])
    nums["soc.payload.bytes"] = fs["payload_bytes"]
    nums["soc.s2.ecc"] = str(ecc)
    nums["soc.s2.eccwords"] = "one ECC-reliant word" if ecc == 1 else f"{ecc} ECC-reliant words"
    nums["soc.s2.corrected"] = s2["cpu_corrected"]
    nums["soc.s4.runs"] = runs.group(1)
    nums["soc.rand.dies"] = str(len(rnd))
    nums["soc.rand.pass"] = str(sum(r["rtl_pass"] == "1" for r in rnd))
    nums["soc.rand.fail"] = str(sum(r["rtl_pass"] == "0" for r in rnd))
    nums["soc.mutants"] = str(len(mu))
    nums["soc.scenarios"] = str(len(rows))
    for name, r in rows.items():
        nums[f"soc.sc.{name}.cycles"] = thin(r["cycles"])
        nums[f"soc.sc.{name}.k"] = r["K"]


def fault_models(nums: dict[str, str]) -> None:
    """Faults beyond stuck-at: RTL against the functional reference (results/verification/rtl_fault_models.csv)."""
    rows = read(RES / "verification" / "rtl_fault_models.csv")
    if any(int(r["mismatches"]) for r in rows):
        sys.exit("gen_tables: rtl_fault_models.csv has mismatches")
    nums["fm.dies"] = thin(sum(int(r["dies"]) for r in rows))
    nums["fm.classes"] = str(len({r["fault_class"] for r in rows}))
    nums["fm.per"] = str(int(rows[0]["dies"]))
    if sum(int(r["escape"]) for r in rows):
        sys.exit("gen_tables: rtl_fault_models.csv has escapes")
    if sum(int(r["leak"]) for r in rows if r["fault_class"] != "cf_other"):
        sys.exit("gen_tables: a fault class other than inter-partition coupling leaks; the paper text assumes none does")
    if sum(int(r["over_budget"]) for r in rows if r["K"] == "8"):
        sys.exit("gen_tables: over budget at K = 8")
    nums["fm.escape"] = "0"
    # inter-partition coupling ranges across the three "*_other" classes
    for cls in ("cf_st_other", "cf_in_other", "cf_id_other"):
        if cls not in {r["fault_class"] for r in rows}:
            sys.exit(f"gen_tables: {cls} missing from rtl_fault_models.csv")
    other0 = [r for r in rows if r["fault_class"].endswith("_other") and r["fault_class"].startswith("cf_") and r["K"] == "0"]
    other8 = [r for r in rows if r["fault_class"].endswith("_other") and r["fault_class"].startswith("cf_") and r["K"] == "8"]
    c3 = [int(r["rejected_3"]) for r in other0]
    un = [int(r["passed_unplanned"]) for r in other8]
    nums["fm.rej3.lo"], nums["fm.rej3.hi"] = str(min(c3)), str(max(c3))
    nums["fm.unpl.lo"], nums["fm.unpl.hi"] = str(min(un)), str(max(un))
    before = read(RES / "verification" / "rtl_fault_models_before_fix.csv")
    bef = [int(r["over_budget"]) for r in before
           if r["fault_class"].endswith("_other") and r["fault_class"].startswith("cf_") and r["K"] == "0"]
    if not bef:
        sys.exit("gen_tables: no coupling rows in rtl_fault_models_before_fix.csv")
    nums["fm.before.lo"], nums["fm.before.hi"] = str(min(bef)), str(max(bef))
    alias = [r for r in rows if r["fault_class"].startswith("alias")]
    if any(int(r["clean_pass"]) or int(r["escape"]) for r in alias):
        sys.exit("gen_tables: an address-decoder fault passed unseen; the paper text assumes none does")


def options(nums: dict[str, str]) -> None:
    """Phase-12/13 options SKIP_CLEAN and CLK_GATE, and the circuit-level macro check
    (results/asic/<CURRENT_OPT> and p13_c1; raw values come from tools/optnums.py)."""
    sys.path.insert(0, str(ROOT / "tools"))
    from optnums import read_options
    o = read_options(RES)
    tag, tag2 = o["tag"], o["tag2"]

    def signed(x: float) -> str:
        s = rd(x)
        return s if s.startswith("-") else "+" + s

    nums["opt.tag"], nums["opt.tag2"] = tag.replace("_", r"\_"), tag2.replace("_", r"\_")
    bt = o["bt"]
    nums["opt.bt.maps"] = thin(bt["maps"])
    nums["opt.bt.clean.base"], nums["opt.bt.clean.opt"] = thin(bt["clean_base"]), thin(bt["clean_opt"])
    nums["opt.bt.clean.pct"] = rd(100 * (1 - bt["clean_opt"] / bt["clean_base"]))
    nums["opt.bt.mean.base"], nums["opt.bt.mean.opt"] = thin(round(bt["mean_base"])), thin(round(bt["mean_opt"]))
    nums["opt.bt.mean.pct"] = rd(100 * (1 - bt["mean_opt"] / bt["mean_base"]))
    nums["opt.bt.max.base"], nums["opt.bt.max.opt"] = thin(bt["max_base"]), thin(bt["max_opt"])
    d = o["die"]
    nums["opt.bt.die.base"], nums["opt.bt.die.opt"] = thin(d["base"]), thin(d["opt"])
    nums["opt.bt.die.pct"] = rd(100 * (1 - d["opt"] / d["base"]))
    for w, (b_, o_) in o["pw"]["nom_tt"].items():
        nums[f"opt.pw.{w}.base"], nums[f"opt.pw.{w}.opt"] = rd(b_, 2), rd(o_, 2)
        nums[f"opt.pw.{w}.pct"] = signed(100 * (o_ / b_ - 1))
    for w, (b_, o_) in o["pw"]["max_ss"].items():
        nums[f"opt.pw.{w}.pct.ss"] = signed(100 * (o_ / b_ - 1))
    nums["opt.pw.pins"] = thin(o["pw"]["pins"])
    nums["opt.area.base"], nums["opt.area.opt"] = thin(round(o["area"]["base"])), thin(round(o["area"]["opt"]))
    nums["opt.area.pct"] = rd(100 * (o["area"]["opt"] / o["area"]["base"] - 1))
    for p, t in (("", "opt"), ("2", "opt2")):
        nums[f"{t}.ws"], nums[f"{t}.wh"] = rd(o[f"ws{p}"], 2), rd(o[f"wh{p}"], 2)
        nums[f"{t}.slew.slow"], nums[f"{t}.fanout"], nums[f"{t}.cap.slow"] = \
            thin(o[f"slew{p}"]), thin(o[f"fanout{p}"]), thin(o[f"cap{p}"])
    for c in ("ff", "tt", "ss"):
        nums[f"sp.q90.{c}"], nums[f"sp.held.{c}"] = rd(o["sp"]["q90"][c], 2), rd(o["sp"]["held"][c], 2)
    for k in ("rs_base", "rh_base", "rs_opt", "rh_opt", "rs_opt2", "rh_opt2", "rh_pdk_base", "rh_pdk_opt"):
        nums["sp." + k.replace("_", ".")] = rd(o["sp"][k], 2)
    nums["opt.mass.maps"], nums["opt.mass.mism"], nums["opt.mass.cfgs"] = \
        thin(o["mass"]["maps"]), str(o["mass"]["mism"]), str(o["mass"]["cfgs"])
    nums["opt.fm.unsafe"] = str(o["fm"]["unsafe"])
    nums["opt.fm.classes.same"] = str(o["fm"]["classes_same"])
    nums["opt.fm.k0.pass.base"], nums["opt.fm.k0.pass.opt"] = str(o["fm"]["k0_pass_base"]), str(o["fm"]["k0_pass_opt"])
    nums["opt.fm.k8.diff"] = str(o["fm"]["k8_diff"])


def main() -> None:
    nums: dict[str, str] = {}
    summary = read(RES / "protocol" / "protocol_summary.csv")
    half = 0.0
    for r in summary:
        if r["mix"] in MIX and r["algo"] in ALGO and r["S"] == "2":
            nums[f"n90.{MIX[r['mix']]}.R{r['R']}.K{r['K']}.{ALGO[r['algo']]}"] = rd(r["n90"])
            half = max(half, (float(r["n90_hi"]) - float(r["n90_lo"])) / 2)
            if r["algo"] == "greedy_joint":
                nums[f"nrr.{MIX[r['mix']]}.R{r['R']}.K{r['K']}.GR"] = rd(100 * float(r["nrr"]), 0)
    nums["ci.half"] = rd(half)
    nums["nrr.min.other.GR"] = rd(100 * min(float(r["nrr"]) for r in summary if r["algo"] == "greedy_joint"
                                            and r["mix"] in MIX and r["mix"] != "date06_logic"), 0)
    nums["trials"] = r"10\,000" if {r["trials"] for r in summary} == {"10000"} else sys.exit("gen_tables: trials differ")
    rows = []
    for mix in ("date06_logic", "date06", "oehler_d1", "oehler_d2", "oehler_d3", "mixed"):
        for k in ("0", "8"):
            cells = [nums[f"n90.{MIX[mix]}.R2.K{k}.{a}"] for a in ("P16", "P4", "P1", "GR", "EF", "TD")]
            rows.append(f"{MIX_LABEL[mix]} & {k} & " + " & ".join(cells) + " \\\\")
    (OUT / "n90_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")

    for r in read(RES / "reliability" / "fit_summary.csv"):
        if r["mix"] in MIX and (r["R"], r["S"], r["K"]) == ("2", "2", "8") and r["defects"] in ("2", "4", "6", "8") \
                and r["algo"] in ALGO:
            key = f"{MIX[r['mix']]}.n{r['defects']}.{ALGO[r['algo']]}"
            nums[f"ecc.{key}"] = rd(r["mean_ecc_words"], 2)
            nums[f"rr.{key}"] = rd(100 * float(r["repair_rate"]))
            if r["paired_triad_ecc"]:
                nums[f"eccpair.{key}"] = rd(r["paired_triad_ecc"], 2)
    for r in read(RES / "reliability" / "fit_sensitivity.csv"):
        if r["lifetime_h"] == "8760":
            key = f"f{r['fit_per_mbit']}.m{r['mbu'].replace('0.', '')}"
            nums[f"fitword.{key}"] = rd(r["per_word_due_fit"], 4)
            nums[f"fitclean.{key}"] = rd(r["clean_memory_due_fit"], 3)
            nums[f"fitceil.{key}"] = rd(r["k8_ceiling_due_fit"], 3)

    amb = {(r["mix"], r["defects"]): r for r in read(RES / "automb" / "automb_compare.csv")}
    trials = {r["trials"] for r in amb.values()}
    nums["amb.maps"] = f"{sum(int(r['trials']) for r in amb.values()):,}".replace(",", r"\,")
    rows = []
    for mix, counts in (("oehler_d2", ("2", "4", "6")), ("date06_logic", ("4", "6", "8"))):
        for n in counts:
            r = amb.get((mix, n)) or sys.exit(f"gen_tables: automb_compare.csv has no row for {mix}, {n} defects")
            pct = lambda c: rd(100 * int(r[c]) / int(r["trials"]))
            rows.append(f"{MIX_LABEL[mix]} & {n} & " + " & ".join(pct(c) for c in (
                "amb_greedy_word", "amb_deferred_word", "amb_exact_word", "triad_k8", "triad_p16_k8")) + " \\\\")
            nums[f"amb.{MIX[mix]}.n{n}.physexact"] = pct("amb_exact_phys")
            for ci, c in enumerate(("amb_greedy_word", "amb_deferred_word", "amb_exact_word", "triad_k8", "triad_p16_k8"), 1):
                nums[f"amb.{MIX[mix]}.n{n}.c{ci}"] = pct(c)
    (OUT / "automb_rows.tex").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    if trials != {"10000"}:
        sys.exit("gen_tables: automb trials differ")

    large: dict[tuple, dict[int, float]] = {}
    ltr: set[str] = set()
    for f in sorted((RES / "protocol_large").glob("protocol_large_*.csv")):
        for r in read(f):
            if r["mix"] in MIX and r["algo"] in ("triad_p64", "triad_p16", "triad_rel", "exact_2d"):
                large.setdefault((r["mix"], r["S"], r["K"], r["algo"]), {})[int(r["defects"])] = int(r["repaired"]) / int(r["trials"])
                ltr.add(r["mix"] + ":" + r["trials"])
    for (mix, s, k, algo), rate in large.items():
        v = n90_interp(rate)
        nums[f"large.{MIX[mix]}.S{s}.K{k}.{ {'triad_p64': 'P64', 'triad_p16': 'P16', 'triad_rel': 'P1', 'exact_2d': 'TD'}[algo] }"] = \
            rd(v) if v is not None else f"$>${max(rate)}"
    for item in sorted(ltr):
        mix, t = item.split(":")
        nums[f"large.{MIX[mix]}.trials"] = f"{int(t):,}".replace(",", r"\,")

    mass = read(RES / "verification" / "rtl_mass.csv")
    if any(int(r["mismatches"]) or r["sim_maps"] != r["maps"] for r in mass):
        sys.exit("gen_tables: rtl_mass.csv reports mismatches")
    big = [r for r in mass if r["config"] == "a12d32p8r8n1"]
    if len(big) != 1:
        sys.exit("gen_tables: rtl_mass.csv needs exactly one a12d32p8r8n1 row")
    nums["large.mass.maps"] = f"{int(big[0]['maps']):,}".replace(",", r"\,")
    nums["mass.maps"] = f"{sum(int(r['maps']) for r in mass):,}".replace(",", r"\,")
    lay = next(r for r in mass if r["config"] == "a8d24p4r2n6")
    for k in ("line_hit", "line_total", "toggle_hit", "toggle_total"):
        nums[f"mass.{k.replace('_', '.')}"] = f"{int(lay[k]):,}".replace(",", r"\,")

    sweep = read(RES / "verification" / "oracle_sweep.csv")
    if any(int(r["disagreements"]) for r in sweep):
        sys.exit("gen_tables: the oracle sweep recorded disagreements")
    nums["oracle.instances"] = f"{sum(int(r['instances']) for r in sweep):,}".replace(",", r"\,")
    nums["oracle.random"] = f"{sum(int(r['instances']) for r in sweep if r['part'].startswith('random')):,}".replace(",", r"\,")

    gates = (RES / "verification" / "summary.yaml").read_text(encoding="utf-8")
    m = re.search(r'id: mutation,.*?result: "(\d+) of (\d+)"', gates)
    if not m or m.group(1) != m.group(2):
        sys.exit("gen_tables: mutation gate is not 'N of N' in results/verification/summary.yaml")
    nums["ver.mutants"] = m.group(1)

    multimem(nums, gates)
    multilayout(nums)
    infield(nums)
    soc(nums)
    fault_models(nums)
    options(nums)
    flags = extra(nums, "--allow-missing-bist-time" in sys.argv)

    lines = ["% Generated by paper/gen_tables.py from results/ -- do not edit.",
             r"\makeatletter",
             r"\newif\ifbisttime" + (r"\bisttimetrue" if flags["bist"] else r"\bisttimefalse"),
             r"\newif\ifwindowcheck" + (r"\windowchecktrue" if flags["window"] else r"\windowcheckfalse"),
             r"\newcommand{\num}[1]{\ifcsname num@#1\endcsname\csname num@#1\endcsname\else"
             r"\PackageError{triad}{unknown number '#1'}{run paper/gen_tables.py}\fi}"]
    lines += [rf"\expandafter\def\csname num@{k}\endcsname{{{v}}}" for k, v in sorted(nums.items())]
    lines.append(r"\makeatother")
    (OUT / "numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {len(nums)} numbers to paper/gen/numbers.tex")


if __name__ == "__main__":
    main()
