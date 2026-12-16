#!/usr/bin/env python3
"""tools/site_data.py — build the JSON files the website reads from the numbers in results/.

Nothing on the site may be typed by hand: every figure comes through site/src/data/generated/*.json.
A missing *required* key or file fails with a clear message; a missing *optional* input yields
{"available": false} so the section can render a "pending" note instead.

    python tools/site_data.py            # write site/src/data/generated/*.json
    python tools/site_data.py --check    # print the values of the run named in results/asic/CURRENT, write nothing
"""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
OUT = ROOT / "site" / "src" / "data" / "generated"

ASIC_KEYS = [
    "DIEAREA_mm^2", "CoreArea_um^2", "synth_cell_count", "tritonRoute_violations",
    "Magic_violations", "lvs_total_errors", "pin_antenna_violations", "wire_length",
    "vias", "suggested_clock_period", "suggested_clock_frequency", "OpenDP_Util",
]
DEFECT_RANGE = range(1, 31)


def die(msg: str) -> "NoReturn":
    raise SystemExit(f"site_data: {msg}")


def num(s: str):
    s = s.strip()
    if s in ("", "-1", "-"):
        return None if s == "" else s
    try:
        return int(s)
    except ValueError:
        try:
            return float(s)
        except ValueError:
            return s


def read_csv(path: Path) -> list[dict]:
    if not path.is_file():
        die(f"missing required file {path.relative_to(ROOT)}")
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def need(path: Path, what: str) -> Path:
    if not path.is_file():
        die(f"missing required {what}: {path.relative_to(ROOT)}")
    return path


# LibreLane exports carry final/metrics.json instead of metrics.csv; this is the
# explicit key map onto the same site fields (die on a missing key — never default).
LIBRELANE_METRIC_MAP = {
    "DIEAREA_mm^2": ("design__die__area", lambda v: v / 1e6),
    "CoreArea_um^2": ("design__core__area", None),
    "synth_cell_count": ("design__instance__count__stdcell", None),
    "tritonRoute_violations": ("route__drc_errors", None),
    "Magic_violations": ("magic__drc_error__count", None),
    "lvs_total_errors": ("design__lvs_error__count", None),
    "pin_antenna_violations": ("antenna__violating__pins", None),
    "wire_length": ("route__wirelength", None),
    "vias": ("route__vias", None),
    "OpenDP_Util": ("design__instance__utilization", lambda v: round(v * 100, 2)),
}


def librelane_metrics(d: Path, tag: str) -> dict:
    """ASIC_KEYS values from a LibreLane export dir (metrics.json + config.json)."""
    p = need(d / "metrics.json", f"metrics.json for {tag}")
    m = json.loads(p.read_text())
    if not isinstance(m, dict):
        die(f"{d.relative_to(ROOT)}/metrics.json is not an object")
    cfg = json.loads(need(d / "config.json", f"config.json for {tag}").read_text())
    period = cfg.get("CLOCK_PERIOD")
    if period is None:
        die(f"{d.relative_to(ROOT)}/config.json has no CLOCK_PERIOD")
    wns = m.get("timing__setup__wns")
    if wns is None:
        die(f"metrics.json for {tag} has no timing__setup__wns")
    out = {"suggested_clock_period": float(period),
           "suggested_clock_frequency": round(1000.0 / float(period), 3)}
    for k in ASIC_KEYS:
        if k in out:
            continue
        if k not in LIBRELANE_METRIC_MAP:
            die(f"no LibreLane metric mapping for {k!r}")
        src, conv = LIBRELANE_METRIC_MAP[k]
        if src not in m:
            die(f"metrics.json for {tag} has no key {src!r} (needed for {k})")
        v = m[src]
        out[k] = conv(v) if conv else v
    return out


def asic_json() -> dict:
    override = os.environ.get("ASIC_EXPORT_DIR")
    if override:
        d = Path(override)
        tag = d.resolve().name
        if not d.is_dir():
            die(f"ASIC_EXPORT_DIR {override} is not a directory")
    else:
        cur = need(RESULTS / "asic" / "CURRENT", "asic/CURRENT tag file")
        tag = cur.read_text().strip()
        if not tag:
            die("results/asic/CURRENT is empty")
        d = RESULTS / "asic" / tag
        if not d.is_dir():
            die(f"results/asic/CURRENT names {tag!r} but {d.relative_to(ROOT)} does not exist")

    if (d / "metrics.json").is_file():
        out: dict = {"tag": tag}
        out.update(librelane_metrics(d, tag))
        metrics = out
    else:
        rows = read_csv(need(d / "metrics.csv", f"metrics.csv for {tag}"))
        metrics = rows[0]
        out = {"tag": tag}
        for k in ASIC_KEYS:
            if k not in metrics:
                die(f"metrics.csv for {tag} has no column {k!r}")
            out[k] = num(metrics[k])

    drc = need(d / "drc_blackbox.rpt", f"drc_blackbox.rpt for {tag}").read_text()
    m = re.search(r"total:\s*(\d+)", drc)
    if not m:
        die(f"no 'total: N' line in {d.relative_to(ROOT)}/drc_blackbox.rpt")
    out["drc_gds_total"] = int(m.group(1))

    power_file = d / "rcx_sta.power.rpt"
    if not power_file.is_file():
        cand = sorted(d.glob("sta_nom_tt_*/power.rpt")) or sorted(d.glob("sta_*/power.rpt"))
        if cand:
            power_file = cand[0]
    power = need(power_file, f"power report for {tag}").read_text()
    m = re.search(r"^Total\s+((?:\S+\s+){3}\S+)\s+\S+%\s*$", power, re.M)
    if not m:
        die(f"no Total row in {d.relative_to(ROOT)}/rcx_sta.power.rpt")
    out["power_total_w"] = float(m.group(1).split()[-1])

    out["sta_checks"] = [
        {k: (num(v) if v != "" else None) for k, v in r.items()}
        for r in read_csv(need(d / "sta_checks_summary.csv", f"sta_checks_summary.csv for {tag}"))
    ]
    out["timing_corners"] = [
        {"corner": r["corner"], "setup_slack_ns": float(r["setup_slack_ns"]),
         "hold_slack_ns": float(r["hold_slack_ns"])}
        for r in read_csv(need(d / "timing_corners.csv", f"timing_corners.csv for {tag}"))
    ]
    out["gds_sha256"] = need(d / "gds.sha256", f"gds.sha256 for {tag}").read_text().split()[0]
    out["flow"] = flow_name(d)
    if (d / "metrics.json").is_file():
        out.update(librelane_extras(d, tag, out))
    return out


def flow_name(d: Path) -> str:
    if (d / "metrics.json").is_file():
        env = need(ROOT / "tools" / "env.sh", "tools/env.sh").read_text()
        m = re.search(r"LIBRELANE_IMAGE:-[^:}]+:([0-9][0-9.]*)\}", env)
        if not m:
            die("tools/env.sh has no LIBRELANE_IMAGE default with a version tag")
        return "LibreLane " + m.group(1)
    return "OpenLane 1.0.2"


def corner_split(name: str) -> tuple[str, str]:
    m = re.fullmatch(r"(min|nom|max)_((?:ss|tt|ff)_n?\d+C_\dv\d+)", name)
    if not m:
        die(f"cannot parse corner name {name!r}")
    return m.group(1), m.group(2)


SLOW_CORNER = "max_ss_100C_1v60"


def librelane_extras(d: Path, tag: str, out: dict) -> dict:
    """Per-corner checks and macro-path slacks, derived values for the sign-off text."""
    ex: dict = {}
    corners = read_csv(need(d / "sta_checks_corners.csv", f"sta_checks_corners.csv for {tag}"))
    paths = read_csv(need(d / "macro_paths.csv", f"macro_paths.csv for {tag}"))
    cols = ("max_slew", "max_fanout", "max_cap", "max_slew_diode_pins", "max_slew_pins_with_diode")
    ex["sta_corners"] = [{"corner": r["corner"], **{c: int(r[c]) for c in cols}} for r in corners]
    pcols = ("write_setup_ns", "read_setup_ns", "write_hold_ns", "read_hold_ns")
    ex["macro_paths"] = [{"corner": r["corner"], **{c: float(r[c]) for c in pcols}} for r in paths]
    if {r["corner"] for r in corners} != {r["corner"] for r in paths} or \
            {r["corner"] for r in corners} != {c["corner"] for c in out["timing_corners"]}:
        die("sta_checks_corners.csv, macro_paths.csv and timing_corners.csv list different corners")
    slow = next((r for r in ex["sta_corners"] if r["corner"] == SLOW_CORNER), None)
    if slow is None:
        die(f"no {SLOW_CORNER} row in sta_checks_corners.csv")
    typ = {c["check"]: c for c in out["sta_checks"]}
    ex["slow_corner"] = SLOW_CORNER
    ex["slew_typ"] = typ["max_slew"]["violations"]
    ex["slew_slow"] = slow["max_slew"]
    ex["fanout_viol"] = typ["max_fanout"]["violations"]
    ex["fanout_limit"] = typ["max_fanout"]["limit"]
    ex["cap_typ"] = typ["max_cap"]["violations"]
    ex["cap_slow"] = slow["max_cap"]
    ex["diode_pins"] = slow["max_slew_diode_pins"]
    ex["diode_att_pins"] = slow["max_slew_pins_with_diode"]
    ex["diode_share_pct"] = round(100 * (slow["max_slew_diode_pins"] + slow["max_slew_pins_with_diode"])
                                  / slow["max_slew"], 1)
    setups = [c["setup_slack_ns"] for c in out["timing_corners"]]
    ex["ws_min"] = min(setups)
    ex["wh_min"] = min(c["hold_slack_ns"] for c in out["timing_corners"])
    ex["min_period_ns"] = round(out["suggested_clock_period"] - min(setups), 2)
    ex["read_setup_min_ns"] = min(p["read_setup_ns"] for p in ex["macro_paths"])
    ex["n_corners"] = len(out["timing_corners"])
    rt = RESULTS / "asic" / "librelane_run_table.csv"
    ex["runs"] = len(read_csv(rt))
    return ex


def verification_json() -> dict:
    p = need(RESULTS / "verification" / "summary.yaml", "verification summary")
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "gates" not in data:
        die("results/verification/summary.yaml has no 'gates' list")
    return data


def _int_cols(rows: list[dict], path: str, cols: tuple) -> None:
    for col in cols:
        for r in rows:
            if r.get(col) in (None, ""):
                die(f"{path}: missing {col}")
            r[col] = int(r[col])


def _ppa_checked(rows: list[dict], path: str, group: tuple, name: str) -> None:
    """TOTAL must equal the sum of area x instances up to the per-instance rounding of the areas."""
    from collections import defaultdict
    sel = defaultdict(list)
    for r in rows:
        sel[tuple(r[g] for g in group)].append(r)
    for key, rs in sel.items():
        total = [r for r in rs if r["module"] == "TOTAL"]
        if len(total) != 1:
            die(f"{path}: {name} {key} has {len(total)} TOTAL rows")
        parts = [r for r in rs if r["module"] not in ("TOTAL", "triad_mem")]
        s = sum(r["area_um2"] * r["instances"] for r in parts)
        if abs(s - total[0]["area_um2"]) > 0.5 * sum(r["instances"] for r in parts):
            die(f"{path}: {name} {key} TOTAL differs from the sum of area x instances")


def ppa_json() -> dict:
    p = "results/ppa/synth_sweep.csv"
    rows = read_csv(RESULTS / "ppa" / "synth_sweep.csv")
    _int_cols(rows, p, ("pbits", "r", "area_um2", "cells", "ffs", "instances"))
    _ppa_checked(rows, p, ("pbits", "r"), "sweep")
    large = read_csv(RESULTS / "ppa" / "synth_large.csv")
    _int_cols(large, "results/ppa/synth_large.csv", ("aw", "dw", "pbits", "r", "area_um2", "cells", "ffs", "instances"))
    _ppa_checked(large, "results/ppa/synth_large.csv", ("aw", "dw", "pbits", "r"), "large")
    ph1 = read_csv(RESULTS / "ppa" / "synth_sweep_phase1.csv")
    _int_cols(ph1, "results/ppa/synth_sweep_phase1.csv", ("pbits", "r", "area_um2", "cells", "ffs"))
    p4 = next((r for r in ph1 if (r["pbits"], r["r"], r["module"]) == (4, 2, "TOTAL")), None)
    if p4 is None:
        die("synth_sweep_phase1.csv has no TOTAL row for pbits 4, r 2")
    cur = next((r for r in rows if (r["pbits"], r["r"], r["module"]) == (4, 2, "TOTAL")), None)
    if cur is None:
        die("synth_sweep.csv has no TOTAL row for pbits 4, r 2")
    t15 = RESULTS / "asic" / "try15"
    cfg15 = json.loads(need(t15 / "config.json", "results/asic/try15/config.json").read_text())
    if "CLOCK_PERIOD" not in cfg15:
        die("try15 config.json has no CLOCK_PERIOD")
    ws15 = min(float(r["setup_slack_ns"]) for r in read_csv(t15 / "timing_corners.csv"))
    pre = read_csv(need(RESULTS / "ppa" / "synth_sweep_before_audit.csv", "pre-audit synthesis snapshot"))
    _int_cols(pre, "results/ppa/synth_sweep_before_audit.csv", ("pbits", "r", "area_um2", "cells", "ffs"))
    pre_p4 = next((r for r in pre if (r["pbits"], r["r"], r["module"]) == (4, 2, "TOTAL")), None)
    if pre_p4 is None:
        die("synth_sweep_before_audit.csv has no TOTAL row for pbits 4, r 2")
    aud = next((r for r in rows if (r["pbits"], r["r"], r["module"]) == (4, 2, "ecc_audit")), None)
    if aud is None:
        die("synth_sweep.csv has no ecc_audit row for pbits 4, r 2")
    delta = cur["area_um2"] - pre_p4["area_um2"]
    return {"rows": rows, "large": large, "phase1_total": p4,
            "area_pct": round(100 * (cur["area_um2"] / p4["area_um2"] - 1), 1),
            "ffs_pct": round(100 * (cur["ffs"] / p4["ffs"] - 1), 1),
            "phase1_clock_ns": float(cfg15["CLOCK_PERIOD"]), "phase1_ws_min": ws15,
            "audit_area": aud["area_um2"], "audit_ffs": aud["ffs"],
            "wrapper_before_audit": pre_p4["area_um2"], "wrapper_after": cur["area_um2"],
            "audit_delta": delta, "audit_delta_pct": round(100 * delta / pre_p4["area_um2"], 1)}


def protocol_json() -> dict:
    raw_dir = RESULTS / "protocol" / "raw"
    if not raw_dir.is_dir():
        die("results/protocol/raw/ is missing — copy the Monte Carlo CSVs there first")
    series: dict[str, dict] = {}
    for f in sorted(raw_dir.glob("protocol_*.csv")):
        for r in read_csv(f):
            key = f"{r['mix']},{r['R']},{r['S']},{r['K']},{r['algo']}"
            s = series.setdefault(key, {"trials": int(r["trials"]), "rate": {}})
            s["rate"][int(r["defects"])] = round(int(r["repaired"]) / int(r["trials"]), 6)
    for key, s in series.items():
        missing = [d for d in DEFECT_RANGE if d not in s["rate"]]
        if missing:
            die(f"protocol series {key}: no rate for defects {missing[:5]}…")
    summary = [
        {k: num(v) for k, v in r.items()}
        for r in read_csv(RESULTS / "protocol" / "protocol_summary.csv")
    ]
    for col in ("provenance", "n90_lo", "n90_hi", "trials"):
        if any(r.get(col) is None for r in summary):
            die(f"protocol_summary.csv has no {col} column: re-run model/analysis/protocol_report.py")
    # where each defect mix comes from: "verified" (read from the paper), "own", or "unverified".
    # Mixes without a located source stay in results/ for reproducibility but are not shipped to the site.
    mixes = {r["mix"]: r["provenance"] for r in summary}
    shown = {m for m, p in mixes.items() if p != "unverified"}
    series = {k: v for k, v in series.items() if k.split(",")[0] in shown}
    summary = [r for r in summary if r["mix"] in shown]
    return {"defect_range": list(DEFECT_RANGE), "series": series, "summary": summary,
            "mixes": {m: mixes[m] for m in sorted(shown)}}


def reliability_json() -> dict:
    rows = [
        {k: num(v) for k, v in r.items()}
        for r in read_csv(RESULTS / "reliability" / "fit_summary.csv")
    ]
    txt = need(RESULTS / "reliability" / "fit_constants.txt", "fit_constants.txt")
    lines = txt.read_text(encoding="utf-8").splitlines()
    const = {"assumptions": None, "memory_due_fit": None,
             "per_word_due_fit": None, "no_ecc_sdc_fit": None}
    for line in lines:
        if line.startswith("assumptions:"):
            const["assumptions"] = line.split(":", 1)[1].strip()
        m = re.search(r"no consumed word: DUE ([\deE.+-]+) FIT", line)
        if m:
            const["memory_due_fit"] = float(m.group(1))
        m = re.search(r"each consumed word adds: DUE ([\deE.+-]+) FIT", line)
        if m:
            const["per_word_due_fit"] = float(m.group(1))
        m = re.search(r"without ECC: SDC ([\deE.+-]+) FIT", line)
        if m:
            const["no_ecc_sdc_fit"] = float(m.group(1))
    missing = [k for k, v in const.items() if v is None]
    if missing:
        die(f"fit_constants.txt: could not parse {missing}")
    sens = [
        {k: num(v) for k, v in r.items()}
        for r in read_csv(RESULTS / "reliability" / "fit_sensitivity.csv")
    ]
    return {"rows": rows, "constants": lines, "fit_constants": const, "sensitivity": sens}


def automb_json() -> dict:
    p = RESULTS / "automb" / "automb_compare.csv"
    if not p.is_file():
        return {"available": False}
    rows = read_csv(p)
    per: dict[str, dict] = {}
    for r in rows:
        key = f"{r['mix']},{r['defects']}"
        cell = per.setdefault(key, {"trials": int(r["trials"])})
        for col, v in r.items():
            if col in ("mix", "defects", "trials"):
                continue
            try:
                cell[col] = round(float(v) / int(r["trials"]), 6)
            except (ValueError, ZeroDivisionError):
                cell[col] = v
    return {"available": True, "rows": per}


def n90_interp(rate: dict[int, float], max_n: int):
    """First sampled n where rate < 0.9, linearly interpolated; '> max' if never below.

    rate(0) is defined as 1.0. Returns a float, or a string "> n" when the rate
    never drops below 0.9 over the sampled range.
    """
    prev_n, prev_r = 0, 1.0
    for n in sorted(rate):
        r = rate[n]
        if r < 0.9:
            if n == prev_n:
                return float(n)
            # interpolate between (prev_n, prev_r) and (n, r)
            t = (0.9 - prev_r) / (r - prev_r)
            return prev_n + t * (n - prev_n)
        prev_n, prev_r = n, r
    return f"> {max_n}"


def protocol_large_json() -> dict:
    d = RESULTS / "protocol_large"
    files = sorted(d.glob("protocol_large_*.csv")) if d.is_dir() else []
    if not files:
        return {"available": False}
    curves: dict[tuple, dict[int, float]] = {}
    trials: set[int] = set()
    unverified = {r["mix"] for r in read_csv(RESULTS / "protocol" / "protocol_summary.csv")
                  if r.get("provenance") == "unverified"}
    for f in files:
        for r in read_csv(f):
            if r["mix"] in unverified:   # no located source: kept in results/, not shown
                continue
            key = (r["mix"], int(r["R"]), int(r["S"]), int(r["K"]), r["algo"])
            curves.setdefault(key, {})[int(r["defects"])] = int(r["repaired"]) / int(r["trials"])
            trials.add(int(r["trials"]))
    if len(trials) != 1:
        die(f"protocol_large: files disagree on trials per point: {sorted(trials)}")
    rs = {k[1] for k in curves}
    if len(rs) != 1:
        die(f"protocol_large: more than one R: {sorted(rs)}")
    order = ["triad_p64", "triad_p16", "triad_rel", "ef_exact_bb", "exact_2d"]
    present = {k[4] for k in curves}
    rows = []
    for (mix, r_, s_, k_, algo), rate in sorted(curves.items()):
        if algo not in order:
            continue
        n90 = n90_interp(rate, max(rate))
        rows.append({"mix": mix, "R": r_, "S": s_, "K": k_, "algo": algo,
                     "n90": None if isinstance(n90, str) else n90, "max_defects": max(rate)})
    return {"available": True, "R": rs.pop(), "trials": trials.pop(),
            "algos": [a for a in order if a in present], "rows": rows}


def chip3d_json() -> dict:
    cur = need(RESULTS / "asic" / "CURRENT", "asic/CURRENT tag file")
    tag = cur.read_text().strip()
    src = RESULTS / "chip3d" / tag
    idx = src / "index.json"
    if not idx.is_file():
        return {"available": False}
    meta = json.loads(idx.read_text())
    dst = ROOT / "site" / "public" / "chip3d" / tag
    dst.mkdir(parents=True, exist_ok=True)
    payload = 0
    for f in src.iterdir():
        shutil.copy2(f, dst / f.name)
        payload += f.stat().st_size
    return {"available": True, "tag": tag, "payload_bytes": payload,
            "segments": sum(v for k, v in meta.get("counts", {}).items()
                            if k.startswith(("wires_", "swires_")))}


def proofs_json() -> dict:
    p = need(ROOT / "site" / "src" / "content" / "proofs.yaml", "bilingual proofs")
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or len(data.get("steps", [])) != 7:
        die("proofs.yaml: expected seven steps")
    return data


def static_json() -> dict:
    p = ROOT / "site" / "src" / "content" / "tables" / "static.yaml"
    if not p.is_file():
        return {"available": False}
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        die("tables/static.yaml is not a mapping")
    cmds = data.get("commands", [])
    tables = {k: v for k, v in data.items() if k != "commands"}
    return {"available": True, "tables": tables, "commands": cmds}


def bist_time_json() -> dict:
    p = RESULTS / "verification" / "bist_time.csv"
    if not p.is_file():
        if "--allow-missing-bist-time" in sys.argv:
            return {"available": False}
        die("missing results/verification/bist_time.csv (use --allow-missing-bist-time to build without it)")
    cols = ("clean_cycles", "rep_min_cycles", "rep_max_cycles", "unrep_min_cycles", "unrep_max_cycles")
    rows = []
    for r in read_csv(p):
        if int(r["mismatches"]):
            die(f"bist_time.csv row {r['rtl']}/{r['config']} has mismatches")
        row = {"rtl": r["rtl"], "config": r["config"], "aw": int(r["aw"]), "dw": int(r["dw"]),
               "pbits": int(r["pbits"]), "R": int(r["R"]), "nbg": int(r["nbg"]),
               "maps": int(r["maps"]), "faulty_repairable": int(r["faulty_repairable"]),
               "unrepairable": int(r["unrepairable"])}
        for c in cols:
            row[c] = int(r[c])
        rows.append(row)
    want = {("current", f"a8d24p{p_}r2n6") for p_ in (2, 3, 4)} | {("current", "a8d24p4r2n1"), ("current", "a8d32p4r2n6"),
            ("current", "a12d32p8r8n1"), ("bfc05d1", "a8d24p4r2n6"), ("bfc05d1", "a8d24p4r2n1")}
    have = {(r["rtl"], r["config"]) for r in rows}
    if want - have:
        die(f"bist_time.csv lacks rows {sorted(want - have)}")
    by = {(r["rtl"], r["config"]): r for r in rows}
    old, new = by[("bfc05d1", "a8d24p4r2n6")], by[("current", "a8d24p4r2n6")]
    pipe = {"old_rep": [old["rep_min_cycles"], old["rep_max_cycles"]],
            "new_rep": [new["rep_min_cycles"], new["rep_max_cycles"]],
            "pct": [round(100 * (new["rep_min_cycles"] / old["rep_max_cycles"] - 1), 1),
                    round(100 * (new["rep_max_cycles"] / old["rep_min_cycles"] - 1), 1)]}
    pre_p = RESULTS / "verification" / "bist_time_before_audit.csv"
    pre_rows = { (r["rtl"], r["config"]): r for r in read_csv(need(pre_p, "pre-audit BIST-time snapshot")) }
    pre_new = pre_rows.get(("current", "a8d24p4r2n6"))
    if pre_new is None:
        die("bist_time_before_audit.csv lacks the current/a8d24p4r2n6 row")
    if pre_rows.get(("bfc05d1", "a8d24p4r2n6",)) is None or \
            int(pre_rows[("bfc05d1", "a8d24p4r2n6")]["rep_min_cycles"]) != old["rep_min_cycles"]:
        die("bist_time_before_audit.csv: the phase-1 rows differ from the current bist_time.csv")
    audit_cyc = new["rep_min_cycles"] - int(pre_new["rep_min_cycles"])
    return {"available": True, "rows": rows, "pipeline": pipe,
            "demo_cycles": new["rep_min_cycles"], "demo_cycles_before_audit": int(pre_new["rep_min_cycles"]),
            "audit_cycles": audit_cyc}


def lean_json() -> dict:
    p = need(RESULTS / "lean" / "axioms.txt", "results/lean/axioms.txt")
    names = sorted(set(re.findall(r"^'Triad\.([^']+)' depends", p.read_text(encoding="utf-8"), re.M)))
    if not names:
        die("results/lean/axioms.txt lists no theorem")
    st = static_json()
    tab = st.get("tables", {}).get("lean-map") if st.get("available") else None
    if not tab:
        die("static.yaml has no 'lean-map' table")
    for row in tab["rows"]:
        for name in re.findall(r"[A-Za-z_][A-Za-z_.0-9]*", row[1]["en"]):
            if name not in names:
                die(f"lean-map names {name!r}, which is not in results/lean/axioms.txt")
    return {"theorems": names, "count": len(names)}


_TEX = {r'\"O': "Ö", r'\"o': "ö", r'\"U': "Ü", r'\"u': "ü", r'\"a': "ä", r"\'e": "é", r"\'E": "É", r"\'a": "á",
        r"\'i": "í", r"\'o": "ó", r"\`e": "è", r"\c{c}": "ç", r"\o": "ø", r"\ss": "ß", r"\&": "&", r"\_": "_",
        r"\%": "%", "--": "–", "~": "\u00a0"}


def _untex(s: str) -> str:
    s = re.sub(r"\\url\{([^}]*)\}", r"\1", s)
    for k, v in _TEX.items():
        s = s.replace("{" + k + "}", v).replace(k, v)
    s = re.sub(r"\\[A-Za-z]+\s*", "", s)
    return re.sub(r"[{}]", "", s).strip()


def _bib_entries(text: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    i = 0
    while True:
        i = text.find("@", i)
        if i < 0:
            return out
        m = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,").match(text, i)
        if not m:
            i += 1
            continue
        j, depth = m.end(), 1
        fields: dict[str, str] = {}
        while depth and j < len(text):
            fm = re.compile(r"\s*([A-Za-z]+)\s*=\s*").match(text, j)
            if not fm:
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                j += 1
                continue
            k, j = fm.group(1).lower(), fm.end()
            if text[j] == "{":
                d, s0 = 0, j
                while True:
                    d += text[j] == "{"
                    d -= text[j] == "}"
                    j += 1
                    if d == 0:
                        break
                fields[k] = text[s0 + 1:j - 1]
            else:
                vm = re.compile(r"[^,}\s]+").match(text, j)
                fields[k] = vm.group(0).strip('"')
                j = vm.end()
        out[m.group(2)] = {"type": m.group(1).lower(), **fields}
        i = j


def refs_json() -> dict:
    bib = need(ROOT / "paper" / "refs.bib", "paper/refs.bib").read_text(encoding="utf-8")
    entries = _bib_entries(bib)
    tex = need(ROOT / "paper" / "triad.tex", "paper/triad.tex").read_text(encoding="utf-8")
    order: list[str] = []
    for grp in re.findall(r"\\cite\{([^}]*)\}", tex):
        for k in (x.strip() for x in grp.split(",")):
            if k not in entries:
                die(f"paper/triad.tex cites {k!r}, which is not in refs.bib")
            if k not in order:
                order.append(k)
    order += [k for k in entries if k not in order]
    refs = []
    for n, k in enumerate(order, 1):
        e = entries[k]
        for need_ in ("title", "author", "year"):
            if need_ not in e:
                die(f"refs.bib entry {k} has no {need_}")
        authors = []
        for a in re.split(r"\s+and\s+", e["author"]):
            a = _untex(a)
            authors.append(" ".join(reversed([x.strip() for x in a.split(",", 1)])) if "," in a else a)
        venue = e.get("journal") or e.get("booktitle") or e.get("howpublished") or e.get("publisher") or e.get("note") or ""
        link = e.get("url") or (f"https://doi.org/{e['doi']}" if "doi" in e else "")
        if not link:
            um = re.search(r"\\url\{([^}]*)\}", " ".join(e.get(f, "") for f in ("howpublished", "note")))
            link = um.group(1) if um else ""
        venue = _untex(venue).replace(link, "") if link else _untex(venue)
        venue = re.sub(r"[\s,]+$", "", venue)
        refs.append({"n": n, "key": k, "authors": ", ".join(authors), "title": _untex(e["title"]),
                     "venue": re.sub(r"\s+", " ", venue), "year": e["year"], "link": link})
    return {"refs": refs}


def window128_json() -> dict:
    p = RESULTS / "verification" / "window128_check.csv"
    if not p.is_file():
        if "--allow-missing-bist-time" in sys.argv:
            return {"available": False}
        die("missing results/verification/window128_check.csv (use --allow-missing-bist-time to build without it)")
    rows = read_csv(p)
    if len(rows) != 1 or rows[0]["config"] != "a8d24p1r2n6" or int(rows[0]["mismatches"]) <= 0:
        die("window128_check.csv must hold one a8d24p1r2n6 row with mismatches > 0")
    fixed = read_csv(need(RESULTS / "verification" / "window128_fixed.csv", "window-128 check after the counter fix"))
    if len(fixed) != 1 or any(fixed[0][k] != rows[0][k] for k in ("config", "seed", "maps")) or int(fixed[0]["mismatches"]):
        die("window128_fixed.csv must hold the same run as window128_check.csv with 0 mismatches")
    return {"available": True, "bad": int(rows[0]["mismatches"]), "maps": int(rows[0]["maps"]) + 1,
            "fixed": int(fixed[0]["mismatches"])}


def mass_json() -> dict:
    rows = read_csv(RESULTS / "verification" / "rtl_mass.csv")
    cols = ("aw", "dw", "pbits", "R", "nbg", "maps", "mismatches", "cycles")
    out = []
    for r in rows:
        if int(r["mismatches"]) or r["sim_maps"] != r["maps"]:
            die(f"rtl_mass.csv row {r['config']} has mismatches")
        out.append({"config": r["config"], **{c: int(r[c]) for c in cols}})
    big = [r for r in out if r["config"] == "a12d32p8r8n1"]
    if len(big) != 1:
        die("rtl_mass.csv needs exactly one a12d32p8r8n1 row")
    return {"configs": out, "total_maps": sum(r["maps"] for r in out), "big_maps": big[0]["maps"]}


def multilayout_json() -> dict:
    """Place-and-route runs of the three-memory system (results/asic/<CURRENT_MULTI> and the run table)."""
    tag = need(RESULTS / "asic" / "CURRENT_MULTI", "tag of the multi-memory layout").read_text().strip()
    d = RESULTS / "asic" / tag
    metrics = json.loads(need(d / "metrics.json", "multi-memory layout metrics").read_text())
    cfg = json.loads(need(d / "config.json", "multi-memory layout config").read_text())
    tc = read_csv(need(d / "timing_corners.csv", "multi-memory timing"))
    mp = read_csv(need(d / "macro_paths.csv", "multi-memory macro paths"))
    summ = {r["check"]: r for r in read_csv(need(d / "sta_checks_summary.csv", "multi-memory checks"))}
    slow = {r["corner"]: r for r in read_csv(need(d / "sta_checks_corners.csv", "multi-memory checks per corner"))}["max_ss_100C_1v60"]
    drc = re.search(r"total:\s*(\d+)", need(d / "drc_blackbox.rpt", "macro-abstracted DRC").read_text())
    gls = re.search(r"^total: (\d+) of (\d+) PASS", need(d / "gls_functional.txt", "gate-level simulation").read_text(), re.M)
    if not drc or not gls:
        die(f"{tag}: cannot read drc_blackbox.rpt or gls_functional.txt")
    period = float(cfg["CLOCK_PERIOD"])
    ws = min(float(r["setup_slack_ns"]) for r in tc)

    def ff(x: str):
        return float(x) if x not in ("", None) else None

    def ii(x: str):
        return int(x) if x not in ("", None) else None

    def runrow(r: dict) -> dict:
        return {"tag": r["run_tag"], "clock_ns": ff(r["clock_period_ns"]),
                "setup_max_ss": ff(r["setup_wns_max_ss_ns"]), "setup_nom_ss": ff(r["setup_wns_nom_ss_ns"]),
                "hold": ff(r["hold_wns"]), "route": ii(r["tritonroute_drc"]), "lvs": ii(r["lvs"]),
                "antenna_pins": ii(r["antenna_pins"]), "status": r["flow_status"], "change": r["changes_vs_previous"]}

    runs = [runrow(r) for r in read_csv(need(RESULTS / "asic" / "librelane_multi_run_table.csv", "multi-memory run table"))]
    if not runs or tag not in [r["tag"] for r in runs]:
        die("librelane_multi_run_table.csv must contain the CURRENT_MULTI run")
    da = cfg["DIE_AREA"]
    old_cfg = json.loads(need(RESULTS / "asic" / "p5_m3" / "config.json", "pre-audit TRIAD-M config").read_text())
    return {"tag": tag, "clock_ns": period, "clock_mhz": 1000 / period,
            "die_wider_um": int(round((da[2] - da[0]) - (old_cfg["DIE_AREA"][2] - old_cfg["DIE_AREA"][0]))),
            "die_w_mm": (da[2] - da[0]) / 1000, "die_h_mm": (da[3] - da[1]) / 1000,
            "setup_min": ws, "hold_min": min(float(r["hold_slack_ns"]) for r in tc), "period_min": period - ws,
            "macro_write_setup_min": min(float(r["write_setup_ns"]) for r in mp),
            "macro_read_setup_min": min(float(r["read_setup_ns"]) for r in mp),
            "route": metrics["route__drc_errors"], "lvs": metrics["design__lvs_error__count"],
            "antenna_pins": metrics["antenna__violating__pins"], "antenna_nets": metrics["antenna__violating__nets"],
            "drc_abstract": int(drc.group(1)), "magic_full": metrics["magic__drc_error__count"],
            "slew_typ": int(summ["max_slew"]["violations"]), "slew_slow": int(slow["max_slew"]),
            "fanout": int(summ["max_fanout"]["violations"]), "fanout_limit": int(summ["max_fanout"]["limit"]),
            "cap_typ": int(summ["max_cap"]["violations"]), "cap_slow": int(slow["max_cap"]),
            "gls_pass": int(gls.group(1)), "gls_total": int(gls.group(2)), "runs": runs}


def multimem_json() -> dict:
    """TRIAD-M: pooled against independent repair, area and RTL regression of the multi-memory system."""
    rows = read_csv(need(RESULTS / "multimem" / "yield.csv", "multi-memory repair-rate run"))
    trials = {int(r["trials"]) for r in rows}
    if len(trials) != 1 or {r["words"] for r in rows} != {"512+256+256"}:
        die("multimem/yield.csv: expected one trial count and the 512+256+256 chip")
    curves: dict[tuple, dict[int, float]] = {}
    for r in rows:
        key = (r["mix"], r["scheme"], r["R"], r["K"], int(r["spare_words"]), int(r["ecc_budget"]))
        curves.setdefault(key, {})[int(r["defects"])] = int(r["repaired"]) / int(r["trials"])
    n90 = []
    for (mix, scheme, r_, k_, spares, budget), rate in sorted(curves.items()):
        v = n90_interp(rate, max(rate))
        n90.append({"mix": mix, "scheme": scheme, "R": r_, "K": k_, "spare_words": spares, "ecc_budget": budget,
                    "n90": None if isinstance(v, str) else v, "max_defects": max(rate)})
    total = {r["config"]: r for r in read_csv(need(RESULTS / "ppa" / "synth_multi.csv", "multi-memory synthesis"))
             if r["module"] == "TOTAL"}

    def area(*cfgs: str) -> int:
        for c in cfgs:
            if c not in total:
                die(f"synth_multi.csv has no TOTAL row for {c}")
        return sum(int(total[c]["area_um2"]) for c in cfgs)

    one, big = "single_aw8_p4_r2", "single_aw9_p5_r"
    area_rows = []
    for memories, stem, parts in (("256", "multi_256", [one]), ("256+256", "multi_256_256", [one] * 2),
                                  ("512+256+256", "multi_512_256_256", [big + "2", one, one]),
                                  ("256+256+256+256", "multi_256_256_256_256", [one] * 4)):
        ind = area(*parts)
        area_rows.append({"memories": memories, "independent_r2_each": ind,
                          "pooled_r2": area(stem + "_r2"), "pooled_r4": area(stem + "_r4"),
                          "pct_r2": round(100 * area(stem + "_r2") / ind), "pct_r4": round(100 * area(stem + "_r4") / ind)})
    mass = []
    for r in read_csv(need(RESULTS / "verification" / "rtl_mass_multi.csv", "multi-memory RTL regression")):
        if int(r["mismatches"]) or r["sim_maps"] != r["maps"]:
            die(f"rtl_mass_multi.csv row {r['config']} has mismatches")
        mass.append({"config": r["config"], "memories": r["memories"],
                     **{c: int(r[c]) for c in ("R", "nbg", "maps", "mismatches", "cycles")}})
    return {"layout": multilayout_json(),
            "trials": trials.pop(), "words": "512+256+256", "n90": n90, "area": area_rows,
            "area_three": {"pooled_r2": area("multi_512_256_256_r2"), "pooled_r4": area("multi_512_256_256_r4"),
                           "pooled_r6": area("multi_512_256_256_r6"),
                           "independent_222": area(big + "2", one, one), "independent_422": area(big + "4", one, one),
                           "pct_r6_of_422": round(100 * area("multi_512_256_256_r6") / area(big + "4", one, one))},
            "mass": mass, "mass_maps": sum(r["maps"] for r in mass)}


def infield_json() -> dict:
    """TRIAD-L: stored evidence, area, lifetime comparison and the layout of results/asic/<CURRENT_LIFE>."""
    V = RESULTS / "verification"
    tr = read_csv(need(V / "rtl_life_transparency.csv", "TRIAD-L transparency table"))
    if not tr or any(r["identical"] != "1" or int(r["mismatches_life"]) for r in tr):
        die("rtl_life_transparency.csv: the extended wrapper is not identical to the original")
    ms = read_csv(need(V / "rtl_mass_life.csv", "TRIAD-L scoreboard"))
    if not ms or any(int(r["mismatches"]) or int(r["busy_ev_ue"]) for r in ms):
        die("rtl_mass_life.csv has a mismatch or an uncorrectable event in a busy episode")
    dr = read_csv(need(V / "life_directed.csv", "TRIAD-L directed tests"))
    if not dr or any(r["passed"] != r["tests"] for r in dr):
        die("life_directed.csv: a directed test fails")
    mu = read_csv(need(V / "life_mutation.csv", "TRIAD-L mutation table"))
    if not mu or any(r["detected_by"] in ("", "none", "not applied", "build failed") for r in mu):
        die("life_mutation.csv: a mutant is not detected")
    sl = {(r["design"], r["pbits"], r["r"]): r for r in read_csv(need(RESULTS / "ppa" / "synth_life.csv", "TRIAD-L synthesis"))
          if r["module"] == "TOTAL"}
    area = []
    for pb, r_ in (("4", "2"), ("3", "4")):
        b, l = sl[("triad_bisr_top", pb, r_)], sl[("triad_life_top", pb, r_)]
        add = int(l["area_um2"]) - int(b["area_um2"])
        area.append({"pbits": int(pb), "R": int(r_), "bisr": int(b["area_um2"]), "life": int(l["area_um2"]), "added": add,
                     "pct": round(100 * add / int(b["area_um2"]), 1), "ffs_bisr": int(b["ffs"]), "ffs_life": int(l["ffs"])})
    sweep = next(r for r in read_csv(RESULTS / "ppa" / "synth_sweep.csv") if r["pbits"] == "4" and r["r"] == "2" and r["module"] == "TOTAL")
    if int(sweep["area_um2"]) != area[0]["bisr"]:
        die("synth_life.csv baseline differs from synth_sweep.csv")

    prm = json.loads(need(RESULTS / "lifecycle" / "lifecycle_params.json", "lifecycle parameters").read_text())
    lc = read_csv(need(RESULTS / "lifecycle" / "lifecycle.csv", "lifecycle results"))
    if {r["trials"] for r in lc} != {"100000"}:
        die("lifecycle.csv is not the 100 000-die run")

    def pt(rows, mix, h, policy, boot=""):
        hits = [r for r in rows if r["mix"] == mix and r["K"] == "8" and float(r["hard_mean"]) == h and r["policy"] == policy
                and (r["boot_h"] == "" or float(r["boot_h"]) == float(boot or 0))]
        if len(hits) != 1:
            die(f"lifecycle.csv: {len(hits)} rows for {mix} H={h} {policy} {boot}")
        return hits[0]

    cols = (("ecc_only", ""), ("promote", ""), ("reboot", "720"), ("promote_reboot", "720"), ("reboot", "8760"),
            ("promote_reboot", "8760"))
    tables = {}
    for mix in ("none", "oehler_d2"):
        rows = []
        for h in (1.0, 2.0, 4.0, 8.0):
            cells = [pt(lc, mix, h, p, b) for p, b in cols]
            if mix == "none" and any(c["fail_boot"] != "0" for c in cells):
                die("a fresh die was rejected at power-on in the lifetime table")
            rows.append({"H": int(h), "fail": [int(c["fail_double"]) for c in cells], "rejected": [int(c["fail_boot"]) for c in cells]})
        tables[mix] = rows
    sens = {}
    for label, d in (("1", RESULTS / "lifecycle"), ("24", RESULTS / "lifecycle" / "scrub_24"), ("720", RESULTS / "lifecycle" / "scrub_720")):
        rows = read_csv(need(d / "lifecycle.csv", f"lifecycle results (scrub period {label} h)"))
        if label == "1":
            r = pt(rows, "none", 8.0, "promote_reboot", "8760")
        else:
            hits = [x for x in rows if x["mix"] == "none" and x["K"] == "8" and float(x["hard_mean"]) == 8.0
                    and x["policy"] == "promote_reboot" and x["boot_h"] and float(x["boot_h"]) == 8760.0]
            if len(hits) != 1:
                die(f"scrub period {label} h: {len(hits)} rows for promote_reboot 8760 at H = 8")
            r = hits[0]
        sens[label] = {"fail": round(100000 * int(r["fail_double"]) / int(r["trials"])), "trials": int(r["trials"])}

    tag = need(RESULTS / "asic" / "CURRENT_LIFE", "tag of the TRIAD-L layout").read_text().strip()
    d = RESULTS / "asic" / tag
    metrics = json.loads(need(d / "metrics.json", "TRIAD-L layout metrics").read_text())
    cfg = json.loads(need(d / "config.json", "TRIAD-L layout config").read_text())
    tc = read_csv(need(d / "timing_corners.csv", "TRIAD-L timing"))
    mp = read_csv(need(d / "macro_paths.csv", "TRIAD-L macro paths"))
    p1 = read_csv(need(d / "macro_paths_port1.csv", "TRIAD-L port-1 macro paths"))
    summ = {r["check"]: r for r in read_csv(need(d / "sta_checks_summary.csv", "TRIAD-L checks"))}
    slow = {r["corner"]: r for r in read_csv(need(d / "sta_checks_corners.csv", "TRIAD-L checks per corner"))}["max_ss_100C_1v60"]
    drc = re.search(r"total:\s*(\d+)", need(d / "drc_blackbox.rpt", "macro-abstracted DRC").read_text())
    gls = re.search(r"^total: (\d+) of (\d+) PASS", need(d / "gls_functional.txt", "gate-level simulation").read_text(), re.M)
    if not drc or not gls or len(tc) != 9:
        die(f"{tag}: incomplete layout export")
    pw = sorted(d.glob("sta_nom_tt_*/power.rpt"))
    pm = re.search(r"^Total\s+(?:\S+\s+){3}(\S+)\s+\S+%\s*$", pw[0].read_text(), re.M) if pw else None
    if not pm:
        die(f"{tag}: no power total")
    runs = []
    for r in read_csv(need(RESULTS / "asic" / "librelane_life_run_table.csv", "TRIAD-L run table")):
        def ff(x: str):
            return float(x) if x not in ("", None) else None

        def ii(x: str):
            return int(x) if x not in ("", None) else None

        runs.append({"tag": r["run_tag"], "changes": r["changes_vs_previous"], "setup_max_ss": ff(r["setup_wns_max_ss_ns"]),
                     "setup_nom_ss": ff(r["setup_wns_nom_ss_ns"]), "hold": ff(r["hold_wns"]),
                     "route": ii(r["tritonroute_drc"]), "lvs": ii(r["lvs"]), "antenna_pins": ii(r["antenna_pins"]),
                     "status": r["flow_status"]})
    if tag not in [r["tag"] for r in runs]:
        die("librelane_life_run_table.csv must contain the CURRENT_LIFE run")
    ws = min(float(r["setup_slack_ns"]) for r in tc)
    wh = min(float(r["hold_slack_ns"]) for r in tc)
    if ws < 0 or wh < 0 or metrics["route__drc_errors"] or metrics["design__lvs_error__count"] or int(drc.group(1)) \
            or metrics["antenna__violating__pins"] or metrics["antenna__violating__nets"] or gls.group(1) != gls.group(2):
        die(f"layout {tag} does not satisfy what the site says")
    da = cfg["DIE_AREA"]
    layout = {"tag": tag, "clock_ns": float(cfg["CLOCK_PERIOD"]), "die_w_mm": (da[2] - da[0]) / 1000,
              "die_h_mm": (da[3] - da[1]) / 1000, "cells": metrics["design__instance__count__stdcell"],
              "setup_min": ws, "hold_min": wh,
              "macro_write_setup_min": min(float(r["write_setup_ns"]) for r in mp),
              "macro_read_setup_min": min(float(r["read_setup_ns"]) for r in mp),
              "p1_addr_setup_min": min(float(r["addr_setup_ns"]) for r in p1),
              "p1_read_setup_min": min(float(r["read_setup_ns"]) for r in p1),
              "route": metrics["route__drc_errors"], "lvs": metrics["design__lvs_error__count"],
              "antenna_pins": metrics["antenna__violating__pins"], "antenna_nets": metrics["antenna__violating__nets"],
              "drc_abstract": int(drc.group(1)), "magic_full": metrics["magic__drc_error__count"],
              "slew_typ": int(summ["max_slew"]["violations"]), "slew_slow": int(slow["max_slew"]),
              "fanout": int(summ["max_fanout"]["violations"]), "fanout_limit": int(summ["max_fanout"]["limit"]),
              "cap_typ": int(summ["max_cap"]["violations"]), "cap_slow": int(slow["max_cap"]),
              "power_mw": float(pm.group(1)) * 1000, "gls_pass": int(gls.group(1)), "gls_total": int(gls.group(2)),
              "corners": [{"corner": r["corner"], "setup": float(r["setup_slack_ns"]), "hold": float(r["hold_slack_ns"])} for r in tc],
              "runs": runs}
    lrt = {r["run_tag"]: r for r in read_csv(need(RESULTS / "asic" / "librelane_life_run_table.csv", "life run table"))}
    miss = sorted(abs(float(r["setup_wns_max_ss_ns"])) for tag, r in lrt.items()
                  if tag.startswith("p10_l") and tag != "p10_l3" and r.get("setup_wns_max_ss_ns")
                  and float(r["setup_wns_max_ss_ns"]) < 0)
    if len(miss) < 3:
        die("life run table lacks the failed 20 ns audit-RTL runs")
    old_cfg = json.loads(need(RESULTS / "asic" / "p6_l2" / "config.json", "pre-audit TRIAD-L config").read_text())

    return {"audit20_miss_lo_ns": round(miss[0], 2), "audit20_miss_hi_ns": round(miss[-1], 2),
            "audit20_misses": len(miss), "die_taller_um": int(round(cfg["DIE_AREA"][3] - old_cfg["DIE_AREA"][3])),
            "transparency": [{"config": r["config"], "maps": int(r["maps"]), "cycles": int(r["cycles_life"]),
                              "mismatches": int(r["mismatches_life"])} for r in tr],
            "transparency_maps": sum(int(r["maps"]) for r in tr),
            "scoreboard": [{"config": r["config"], "chips": int(r["chips"]), "quiet": int(r["quiet"]), "busy": int(r["busy"]),
                            "busy_reads": int(r["busy_reads"]), "mismatches": int(r["mismatches"])} for r in ms],
            "chips": sum(int(r["chips"]) for r in ms), "quiet": sum(int(r["quiet"]) for r in ms),
            "busy": sum(int(r["busy"]) for r in ms), "busy_reads": sum(int(r["busy_reads"]) for r in ms),
            "directed": int(next(r for r in dr if "DW=24" in r["config"])["tests"]),
            "directed_configs": len(dr),
            "pass_cycles": int(next(r for r in dr if "DW=24" in r["config"])["clean_pass_cycles"]),
            "mutants": len(mu), "area": area, "trials": 100000, "params": prm["params"],
            "table_none": tables["none"], "table_od": tables["oehler_d2"], "scrub_period": sens, "layout": layout}


def soc_json() -> dict:
    """TRIAD-SoC: scenarios, random dies, mutants, firmware size, area and the transcripts (results/soc)."""
    S = RESULTS / "soc"
    rows = read_csv(need(S / "soc_summary.csv", "SoC scenario summary"))
    names = [r["scenario"] for r in rows]
    if names != ["s1_clean", "s2_repaired", "s3_rejected", "s4_infield", "s5_uncorrectable", "s6_coupling", "s7_late_ecc"]             or any(r["result"] != "PASS" for r in rows):
        die("soc_summary.csv: expected S1-S7, all passing")
    rnd = read_csv(need(S / "soc_random.csv", "SoC random dies"))
    if not rnd or any(r["result"] != "PASS" or r["model_pass"] != r["rtl_pass"] for r in rnd):
        die("soc_random.csv: a die disagrees with the model")
    mu = read_csv(need(S / "soc_mutation.csv", "SoC mutation table"))
    if not mu or any(not r["detected_by"] or r["detected_by"] in ("none", "not applied") for r in mu):
        die("soc_mutation.csv: a mutant is not detected")
    fs = read_csv(need(S / "firmware_size.csv", "firmware size"))[0]
    ver = need(ROOT / "third_party" / "picorv32" / "VERSION", "PicoRV32 VERSION").read_text()
    commit = re.search(r"^commit:\s*(\w+)", ver, re.M).group(1)
    sha = re.search(r"sha256 \(picorv32\.v\):\s*(\w+)", ver).group(1)
    area = read_csv(need(RESULTS / "ppa" / "synth_soc.csv", "SoC synthesis"))
    total = next(r for r in area if r["module"] == "TOTAL")
    by = {r["module"]: r for r in area}
    own = ("picorv32", "soc_bridge", "soc_csr", "soc_uart_tx", "triad_soc_top")
    wrapper = [r for r in area if r["module"] not in own + ("TOTAL",) and int(r["area_um2"]) > 0]
    wa = sum(int(r["area_um2"]) * int(r["instances"]) for r in wrapper)
    wf = sum(int(r["ffs"]) * int(r["instances"]) for r in wrapper)
    wc = sum(int(r["cells"]) * int(r["instances"]) for r in wrapper)
    # the memory blackbox has area -1 and one placeholder cell: it is not part of the sums
    ok = (abs(sum(int(by[m]["area_um2"]) for m in own) + wa - int(total["area_um2"])) <= len(area)   # per-module rounding
          and sum(int(by[m]["ffs"]) for m in own) + wf == int(total["ffs"]))
    if not ok:
        die("synth_soc.csv: the module rows do not add up to TOTAL")
    area_rows = [{"module": m, "area": int(by[m]["area_um2"]), "ffs": int(by[m]["ffs"])}
                 for m in ("picorv32", "soc_bridge", "soc_csr", "soc_uart_tx")]
    area_rows.append({"module": "wrapper", "area": wa, "ffs": wf})
    area_rows.append({"module": "glue", "area": int(by["triad_soc_top"]["area_um2"]), "ffs": int(by["triad_soc_top"]["ffs"])})
    area_rows.append({"module": "total", "area": int(total["area_um2"]), "ffs": int(total["ffs"])})
    def last_corrected(name: str) -> str:
        """Reads corrected by the ECC at the end of the run: the last `CPU corrected=` line of the transcript."""
        found = re.findall(r"^CPU corrected=(\d+)", (S / f"{name}.log").read_text(), re.M)
        return found[-1] if found else ""

    return {
        "scenarios": [{"name": r["scenario"], "K": int(r["K"]), "cycles": int(r["cycles"]), "bist_pass": int(r["bist_pass"]),
                       "ecc": int(r["ecc"]), "spare": int(r["spare"]), "corrected": last_corrected(r["scenario"]), "events": int(r["events"]),
                       "result": r["result"]} for r in rows],
        "random": {"dies": len(rnd), "accepted": sum(r["rtl_pass"] == "1" for r in rnd),
                   "rejected": sum(r["rtl_pass"] == "0" for r in rnd)},
        "mutants": len(mu), "firmware": {k: int(v) for k, v in fs.items()},
        "picorv32": {"commit": commit, "commit7": commit[:7], "sha256": sha}, "area": area_rows,
        "transcripts": {n: (S / f"{n}.log").read_text().splitlines()
                        for n in ("s2_repaired", "s3_rejected", "s4_infield", "s5_uncorrectable")},
    }


def doubts_json() -> dict:
    """Doubts and what the data says: sweeps, yield by density, scaling, fault classes (results/explore, ppa, verification)."""
    n90 = read_csv(need(RESULTS / "explore" / "resource_n90.csv", "resource sweep"))
    cost = read_csv(need(RESULTS / "explore" / "resource_cost.csv", "resource cost"))
    rsw = {int(r["r"]): r for r in read_csv(need(RESULTS / "ppa" / "synth_r_sweep.csv", "R sweep"))}
    mixes = ("oehler_d2", "date06_logic", "mixed")

    def v(mix, P, Rr, S, K):
        hit = [float(x["n90"]) for x in n90 if x["mix"] == mix and x["P"] == str(P) and x["R"] == str(Rr) and x["S"] == str(S) and x["K"] == str(K)]
        if len(hit) != 1:
            die(f"resource_n90.csv: {len(hit)} rows for {mix} P={P} R={Rr} S={S} K={K}")
        return None if hit[0] == float("inf") else hit[0]   # inf: 90 % not reached within the largest tested defect count

    gt = max(int(x["defects"]) for x in read_csv(need(RESULTS / "explore" / "resource_sweep.csv", "resource sweep counts")))
    cb = {(c["resource"], int(c["value"])): c for c in cost}
    a1 = {"S": [{"v": s, "n90": {m: v(m, 16, 2, s, 8) for m in mixes[:2]}, "column_sets": int(cb["S", s]["column_sets"]),
                 "phys_bits": int(cb["S", s]["physical_bits"]), "fits": cb["S", s]["fits_macro"] == "1"} for s in range(5)],
          "R": [{"v": r_, "n90": {m: v(m, 16, r_, 2, 8) for m in mixes[:2]}, "ffs_p16": int(cb["R", r_]["flipflops_p16"]),
                 "logic_um2": int(rsw[r_]["total_um2"]) if r_ in rsw else None} for r_ in (0, 1, 2, 4, 8)],
          "K": [{"v": k_, "n90": {m: v(m, 16, 2, 2, k_) for m in mixes[:2]}, "fit_ceiling": float(cb["K", k_]["fit_ceiling"])} for k_ in (0, 2, 8, 32, 256)]}
    a2 = [{"mix": m, "plain_r8": v(m, 1, 8, 2, 8), "part_r2": v(m, 16, 2, 2, 8)} for m in mixes]
    yd = read_csv(need(RESULTS / "explore" / "yield_density.csv", "yield by density"))

    def y(algo, K, lam, col):
        hit = [float(x[col]) for x in yd if x["mix"] == "oehler_d2" and x["algo"] == algo and x["K"] == str(K) and x["dist"] == "poisson"
               and x["R"] == "2" and x["S"] == "2" and float(x["lam"]) == lam]
        if len(hit) != 1:
            die(f"yield_density.csv: {len(hit)} rows for {algo} K={K} lam={lam}")
        return hit[0]

    b1 = []
    for lam in (0.1, 1.0):
        b1.append({"lam": lam,
                   "single": {"none": y("exact_2d", 0, lam, "yield_no_repair"), "exact2d": y("exact_2d", 0, lam, "yield"),
                              "triad": y("triad_p16", 8, lam, "yield")},
                   "chip64": {"none": y("exact_2d", 0, lam, "no_repair_m64"), "exact2d": y("exact_2d", 0, lam, "yield_m64"),
                              "triad": y("triad_p16", 8, lam, "yield_m64")}})
    sc = read_csv(need(RESULTS / "ppa" / "synth_scaling.csv", "scaling"))
    b2 = [{"words": int(r["words"]), "window": int(r["window"]), "ratio": float(r["logic_over_mem"]), "logic": int(r["logic_area_um2"]),
           "source": r["mem_area_source"]} for r in sc if r["dw"] == "24" and r["r"] == "2"]
    fm = read_csv(need(RESULTS / "verification" / "rtl_fault_models.csv", "RTL fault models"))
    fmm = read_csv(need(RESULTS / "verification" / "fault_models_model.csv", "model fault models"))
    if sum(int(r["mismatches"]) for r in fm):
        die("rtl_fault_models.csv has mismatches")
    c1 = [{k: (r[k] if k == "fault_class" else int(r[k])) for k in ("fault_class", "K", "dies", "clean_pass", "repaired", "rejected_1",
                                                                      "rejected_2", "rejected_3", "passed_unplanned", "escape", "leak", "over_budget")} for r in fm]
    other0 = [r for r in c1 if r["fault_class"].endswith("_other") and r["fault_class"].startswith("cf_") and r["K"] == 0]
    other8 = [r for r in c1 if r["fault_class"].endswith("_other") and r["fault_class"].startswith("cf_") and r["K"] == 8]
    if len(other0) != 3 or len(other8) != 3:
        die("rtl_fault_models.csv: expected three inter-partition coupling classes at each K")
    fb = read_csv(need(RESULTS / "verification" / "rtl_fault_models_before_fix.csv", "pre-fix fault-model run"))
    bef = [int(r["over_budget"]) for r in fb
           if r["fault_class"].endswith("_other") and r["fault_class"].startswith("cf_") and r["K"] == "0"]
    if len(bef) != 3:
        die("rtl_fault_models_before_fix.csv: expected three coupling rows at K = 0")
    per_point = {r["dies"] for r in c1}
    return {"a1": a1, "a2": a2, "b1": b1, "b2": b2, "c1": c1, "c1_dies": sum(r["dies"] for r in c1),
            "c1_model_rows": len(fmm), "n90_gt": gt, "trials": int(n90[0]["trials"]),
            "fm_rej3_lo": min(int(r["rejected_3"]) for r in other0), "fm_rej3_hi": max(int(r["rejected_3"]) for r in other0),
            "fm_unpl_lo": min(int(r["passed_unplanned"]) for r in other8), "fm_unpl_hi": max(int(r["passed_unplanned"]) for r in other8),
            "fm_before_lo": min(bef), "fm_before_hi": max(bef),
            "fm_dies_per_point": per_point.pop() if len(per_point) == 1 else die("fault-model rows have differing die counts")}


FSM_LANES = {
    "analyse": ["IDLE", "P1_GO", "P1_MARCH", "P1_ENS", "P1_ENUM", "P1_UPD", "DECIDE"],
    "allocate": ["P2_GO", "P2_MARCH", "P2_ENS", "P2_ENUM", "P2_STEER", "P2_SCAN_M", "P2_SCAN_S"],
    "audit": ["AUD_GO", "AUD_MARCH", "AUD_END"],
    "verify": ["P3_GO", "P3_MARCH", "P3_END"],
}
# (from, to, condition key) read off the case statement of rtl/bisr_ctrl.v; "" = unconditional
FSM_EDGES = [
    ("IDLE", "P1_GO", "start", ""), ("P1_GO", "P1_MARCH", "", ""), ("P1_MARCH", "P1_ENS", "m_done", ""),
    ("P1_ENS", "P1_ENUM", "", ""), ("P1_ENUM", "P1_UPD", "en_done", ""), ("P1_UPD", "P1_GO", "not last_part", ""),
    ("P1_UPD", "DECIDE", "last_part", ""),
    ("DECIDE", "AUD_GO", "!any_fault", ""), ("DECIDE", "IDLE", "best_total > K", "fail code 1"),
    ("DECIDE", "P2_GO", "else", ""),
    ("P2_GO", "P2_MARCH", "", ""), ("P2_MARCH", "P2_ENS", "m_done", ""), ("P2_ENS", "P2_ENUM", "", ""),
    ("P2_ENUM", "P2_STEER", "en_done", ""),
    ("P2_STEER", "IDLE", "e_q == 63", "fail code 1"), ("P2_STEER", "P2_SCAN_M", "else", ""),
    ("P2_SCAN_M", "P2_SCAN_S", "last_idx", ""),
    ("P2_SCAN_S", "P2_GO", "last_idx, part != 0", ""), ("P2_SCAN_S", "AUD_GO", "last_idx, part == 0", ""),
    ("AUD_GO", "AUD_MARCH", "", ""), ("AUD_MARCH", "AUD_END", "m_done", ""),
    ("AUD_END", "IDLE", "aud_multi", "fail code 2"), ("AUD_END", "IDLE", "aud_over", "fail code 3"),
    ("AUD_END", "P3_GO", "!aud_multi, !aud_over", ""),
    ("P3_GO", "P3_MARCH", "", ""), ("P3_MARCH", "P3_END", "m_done", ""),
    ("P3_END", "IDLE", "!aud_busy", "pass, or code 2 / 3"),
]

def fsm_json() -> dict:
    """State names of rtl/bisr_ctrl.v and rtl/scrub_ctrl.v; the build fails if the diagram layout and the RTL disagree."""
    text = (ROOT / "rtl" / "bisr_ctrl.v").read_text(encoding="utf-8")
    m = re.search(r"localparam \[4:0\]\s*(IDLE\s*=.*?);", text, re.S)
    if not m:
        die("rtl/bisr_ctrl.v: state localparams not found")
    rtl = [(n, int(v)) for n, v in re.findall(r"(\w+)\s*=\s*5'd(\d+)", m.group(1))]
    laid = [s for lane in FSM_LANES.values() for s in lane]
    if sorted(n for n, _ in rtl) != sorted(laid):
        die(f"FSM diagram and rtl/bisr_ctrl.v disagree: only in RTL {sorted(set(n for n, _ in rtl) - set(laid))}, "
            f"only in diagram {sorted(set(laid) - set(n for n, _ in rtl))}")
    for a, b, *_ in FSM_EDGES:
        if a not in laid or b not in laid:
            die(f"FSM edge {a}->{b}: unknown state")
    sc = (ROOT / "rtl" / "scrub_ctrl.v").read_text(encoding="utf-8")
    m2 = re.search(r"localparam \[2:0\]\s*(S_IDLE\s*=.*?);", sc, re.S)
    if not m2:
        die("rtl/scrub_ctrl.v: state localparams not found")
    scrub = [n for n, _ in re.findall(r"(S_\w+)\s*=\s*3'd(\d+)", m2.group(1))]
    return {"states": [{"name": n, "code": v} for n, v in rtl], "lanes": FSM_LANES,
            "edges": [{"from": a, "to": b, "cond": c, "outcome": o} for a, b, c, o in FSM_EDGES], "scrub_states": scrub}


def layout_demo_json() -> dict:
    """Module maps and stage images of the demo kit (results/demo/<run>/); the module areas must add up to the placed cell area."""
    runs = {}
    tags = []
    for cur in ("CURRENT", "CURRENT_MULTI", "CURRENT_LIFE"):
        tags.append((RESULTS / "asic" / cur).read_text().strip())
    for tag in tags:
        p = RESULTS / "demo" / tag / "module_map.json"
        if not p.is_file():
            return {"available": False}
        d = json.loads(p.read_text(encoding="utf-8"))
        if abs(sum(m["area_um2"] for m in d["modules"]) - d["placed_cell_area_um2"]) > 1.0:
            die(f"{p}: module areas do not add up to the placed cell area")
        for f in ("stage_floorplan", "stage_pdn", "stage_place", "stage_cts", "stage_route", "stage_final"):
            src = RESULTS / "demo" / tag / f"{f}.png"
            if not src.is_file():
                die(f"missing {src}")
            dst = ROOT / "site" / "public" / "assets" / "demo" / tag
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst / f"{f}.png")
        runs[tag] = d
    wave = RESULTS / "demo" / "bist_wave.png"
    if not wave.is_file():
        die(f"missing {wave}")
    shutil.copy2(wave, ROOT / "site" / "public" / "assets" / "demo" / "bist_wave.png")
    wdir = RESULTS / "demo" / "waves"
    if wdir.is_dir():
        out = ROOT / "site" / "public" / "assets" / "demo" / "waves"
        out.mkdir(parents=True, exist_ok=True)
        for png in sorted(wdir.glob("*.png")):
            shutil.copy2(png, out / png.name)
    return {"available": True, "runs": runs}


def options_json() -> dict:
    """Phase-12/13 options SKIP_CLEAN / CLK_GATE and the circuit-level macro check;
    raw values come from the shared reader tools/optnums.py (same code as paper/gen_tables.py)."""
    sys.path.insert(0, str(ROOT / "tools"))
    from optnums import read_options
    return read_options(RESULTS)


def main() -> None:
    gen = {
        "asic": asic_json,
        "verification": verification_json,
        "ppa": ppa_json,
        "protocol": protocol_json,
        "reliability": reliability_json,
        "automb": automb_json,
        "protocol_large": protocol_large_json,
        "chip3d": chip3d_json,
        "static": static_json,
        "bist_time": bist_time_json,
        "lean": lean_json,
        "refs": refs_json,
        "mass": mass_json,
        "window128": window128_json,
        "multimem": multimem_json,
        "infield": infield_json,
        "soc": soc_json,
        "proofs": proofs_json,
        "doubts": doubts_json,
        "fsm": fsm_json,
        "layout_demo": layout_demo_json,
        "options": options_json,
    }
    if "--check" in sys.argv:
        a = gen["asic"]()
        print("asic:", json.dumps(a, indent=1))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    # the stepper traces come from the golden model in a subprocess (needs PYTHONPATH=model)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "model")
    r = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "site_traces.py")],
        env=env, capture_output=True, text=True,
    )
    sys.stdout.write(r.stdout)
    if r.returncode:
        sys.stderr.write(r.stderr)
        die("site_traces.py failed")
    r = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "site_cases.py")],
        env=env, capture_output=True, text=True,
    )
    if r.returncode:
        sys.stderr.write(r.stdout + r.stderr)
        die("site_cases.py failed")
    r = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "site_playground_vectors.py")],
        env=env, capture_output=True, text=True,
    )
    sys.stdout.write(r.stdout)
    if r.returncode:
        sys.stderr.write(r.stdout + r.stderr)
        die("site_playground_vectors.py failed")
    print(f"wrote {OUT.relative_to(ROOT)}/cases.json ({len(json.loads((OUT / 'cases.json').read_text(encoding='utf-8'))['cases'])} cases)")
    for name, fn in gen.items():
        data = fn()
        (OUT / f"{name}.json").write_text(json.dumps(data, indent=1) + "\n")
        print(f"wrote {OUT.relative_to(ROOT)}/{name}.json")
    # site assets that come from the data (layout render of the current tag)
    assets = ROOT / "site" / "public" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    png = RESULTS / "asic" / gen["asic"]()["tag"] / "layout.png"
    if png.is_file():
        shutil.copy2(png, assets / "layout.png")
    mpng = RESULTS / "asic" / (RESULTS / "asic" / "CURRENT_MULTI").read_text().strip() / "layout.png"
    if mpng.is_file():
        shutil.copy2(mpng, assets / "layout_multi.png")
    lpng = RESULTS / "asic" / (RESULTS / "asic" / "CURRENT_LIFE").read_text().strip() / "layout.png"
    if lpng.is_file():
        shutil.copy2(lpng, assets / "layout_life.png")
        print(f"copied {png.relative_to(ROOT)} -> site/public/assets/layout.png")


if __name__ == "__main__":
    main()
