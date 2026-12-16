#!/usr/bin/env python3
"""Shared reader for the phase-12/13 option evidence (SKIP_CLEAN, CLK_GATE, macro SPICE check).

    from tools.optnums import read_options
    o = read_options(ROOT / "results")

Returns a dict of raw values; paper/gen_tables.py formats them into \num keys and
tools/site_data.py writes them to options.json. Missing or inconsistent input exits.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

GROUPS = ("WRITE_GROUP_MAX", "READ_GROUP_MAX", "WRITE_GROUP_MIN", "READ_GROUP_MIN")


def _die(msg: str):
    sys.exit(f"optnums: {msg}")


def _read(path: Path) -> list[dict]:
    if not path.is_file():
        _die(f"missing {path}")
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


def _group_slacks(path: Path) -> dict:
    """{(corner, group): slack} from a macro_path_groups*.rpt (same parsing as tools/sta_summaries.py)."""
    if not path.is_file():
        _die(f"missing {path}")
    table = {}
    corner = group = None
    for ln in path.read_text(errors="replace").splitlines():
        m = re.match(r"CORNER=(\S+)", ln)
        if m:
            corner = m.group(1)
            continue
        m = re.match(r"=== (\S+) ===", ln)
        if m:
            group = m.group(1)
            continue
        m = re.match(r"\s*(-?[0-9.]+)\s+slack \((MET|VIOLATED)\)", ln)
        if m and corner and group:
            if (corner, group) in table:
                _die(f"{path.name}: two slack lines for {corner} {group}")
            table[corner, group] = float(m.group(1))
    if len({c for c, _ in table}) != 9 or any((c, g) not in table for c in {x for x, _ in table} for g in GROUPS):
        _die(f"{path.name}: not nine corners x four groups")
    return table


def read_options(res: Path) -> dict:
    o: dict = {"tag2": "p13_c1"}
    o["tag"] = (res / "asic" / "CURRENT_OPT").read_text().strip()
    tag, tag2 = o["tag"], o["tag2"]

    bt = {(r["config"], r["rtl"]): r for r in _read(res / "verification" / "bist_time_skip.csv")}
    base = bt.get(("a8d24p4r2n6", "base")) or _die("bist_time_skip.csv: no a8d24p4r2n6/base row")
    opt = bt.get(("a8d24p4r2n6", "opt+skip")) or _die("bist_time_skip.csv: no a8d24p4r2n6/opt+skip row")
    for r in (base, opt):
        if int(r["outside_model"]) or int(r["saving_mismatch"]):
            _die("bist_time_skip.csv has outside_model or saving_mismatch != 0")
    o["bt"] = {"maps": int(base["maps"]), "clean_base": int(base["clean_cycles"]),
               "clean_opt": int(opt["clean_cycles"]),
               "mean_base": float(base["faulty_mean"]), "mean_opt": float(opt["faulty_mean"]),
               "max_base": int(base["faulty_max"]), "max_opt": int(opt["faulty_max"])}

    def die_cycles(name: str) -> int:
        m = re.search(r"BIST took (\d+) clock cycles", (res / "demo" / name).read_text())
        return int(m.group(1)) if m else _die(f"no 'BIST took' line in results/demo/{name}")

    o["die"] = {"base": die_cycles("die_log_spares_and_ecc_k1.txt"),
                "opt": die_cycles("die_log_11faults_opt.txt")}

    pw = {}
    pins = None
    for run in ("p10_c1", tag):
        for r in _read(res / "power" / run / "power_vcd.csv"):
            if r["kind"] == "group" and r["part"] == "Total":
                pw[run, r["window"], r["corner"]] = float(r["power_mw"])
            if run == tag:
                if int(r["pins_unannotated"]):
                    _die(f"power_vcd.csv of {tag} has unannotated pins")
                pins = int(r["pins_annotated"])
    o["pw"] = {"nom_tt": {w: (pw["p10_c1", w, "nom_tt_025C_1v80"], pw[tag, w, "nom_tt_025C_1v80"])
                          for w in ("bist", "active", "idle")},
               "max_ss": {w: (pw["p10_c1", w, "max_ss_100C_1v60"], pw[tag, w, "max_ss_100C_1v60"])
                          for w in ("active", "idle")},
               "pins": pins}

    areas = {r["variant"]: float(r["area_um2"]) for r in _read(res / "ppa" / "synth_options.csv")
             if r["module"] == "design hierarchy"}
    if set(areas) != {"options off", "SKIP_CLEAN=1 CLK_GATE=1"}:
        _die("synth_options.csv: design-hierarchy rows are not 'options off' / 'SKIP_CLEAN=1 CLK_GATE=1'")
    o["area"] = {"base": areas["options off"], "opt": areas["SKIP_CLEAN=1 CLK_GATE=1"]}

    for t, p in ((tag, ""), (tag2, "2")):
        tc = _read(res / "asic" / t / "timing_corners.csv")
        if len(tc) != 9:
            _die(f"{t}/timing_corners.csv: {len(tc)} corners")
        o[f"ws{p}"] = min(float(r["setup_slack_ns"]) for r in tc)
        o[f"wh{p}"] = min(float(r["hold_slack_ns"]) for r in tc)
        met = json.loads((res / "asic" / t / "metrics.json").read_text())
        for k, name in (("slew", "design__max_slew_violation__count"),
                        ("fanout", "design__max_fanout_violation__count"),
                        ("cap", "design__max_cap_violation__count")):
            if name not in met:
                _die(f"{t}/metrics.json has no {name}")
            o[f"{k}{p}"] = int(met[name])

    q90, held = {}, {}
    for r in _read(res / "spice" / "sram_char.csv"):
        if float(r["period_ns"]) == 20:
            q90[r["corner"]] = float(r["q_90pct_after_fall_ns"])
            held[r["corner"]] = float(r["q_held_after_rise_ns"])
    if set(q90) != {"ss", "tt", "ff"}:
        _die("sram_char.csv: period_ns=20 rows are not ss/tt/ff")
    o["sp"] = {"q90": q90, "held": held}

    for t, p in (("p10_c1", "base"), (tag, "opt")):
        t_ = _group_slacks(res / "asic" / t / "macro_path_groups_spice.rpt")
        o["sp"][f"rs_{p}"] = min(v for (c, g), v in t_.items() if g == "READ_GROUP_MAX")
        o["sp"][f"rh_{p}"] = min(v for (c, g), v in t_.items() if g == "READ_GROUP_MIN")
    mp2 = _read(res / "asic" / tag2 / "macro_paths.csv")
    o["sp"]["rs_opt2"] = min(float(r["read_setup_ns"]) for r in mp2)
    o["sp"]["rh_opt2"] = min(float(r["read_hold_ns"]) for r in mp2)
    mpo = _read(res / "asic" / tag / "macro_paths.csv")
    o["sp"]["rh_pdk_opt"] = min(float(r["read_hold_ns"]) for r in mpo)
    mp1 = _read(res / "asic" / "p10_c1" / "macro_paths.csv")
    o["sp"]["rh_pdk_base"] = min(float(r["read_hold_ns"]) for r in mp1)

    mass = _read(res / "verification" / "rtl_mass_opt.csv")
    o["mass"] = {"maps": sum(int(r["sim_maps"]) for r in mass),
                 "mism": sum(int(r["mismatches"]) for r in mass), "cfgs": len(mass)}
    if o["mass"]["mism"]:
        _die("rtl_mass_opt.csv reports mismatches")

    b = _read(res / "verification" / "rtl_fault_models.csv")
    f = _read(res / "verification" / "rtl_fault_models_opt.csv")
    o["fm"] = {"unsafe": sum(int(r[c]) for r in f for c in ("escape", "leak", "over_budget"))}
    if o["fm"]["unsafe"]:
        _die("rtl_fault_models_opt.csv has escape, leak or over_budget != 0")
    classes = {r["fault_class"] for r in b} | {r["fault_class"] for r in f}
    bk = {(r["fault_class"], r["K"]): r for r in b}
    fk = {(r["fault_class"], r["K"]): r for r in f}
    o["fm"]["classes_same"] = sum(1 for c in classes if all(bk.get((c, k)) == fk.get((c, k)) for k in ("0", "8")))
    st0b, st0o = bk[("cf_st_other", "0")], fk[("cf_st_other", "0")]
    o["fm"]["k0_pass_base"] = int(st0b["clean_pass"]) + int(st0b["repaired"])
    o["fm"]["k0_pass_opt"] = int(st0o["clean_pass"]) + int(st0o["repaired"])
    o["fm"]["k8_diff"] = int(fk[("cf_st_other", "8")]["mismatches"])
    return o
