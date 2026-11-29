#!/usr/bin/env python3
"""Summaries of a LibreLane export directory, from the STA reports stored in it.

    python tools/sta_summaries.py results/asic/p4_ll8

Reads sta_<corner>/checks.rpt, metrics.json and (if present) macro_path_groups.rpt, and writes
  sta_checks_summary.csv   check,violations,limit,worst                typical corner (nom_tt_025C_1v80)
  sta_checks_corners.csv   corner,max_slew,max_fanout,max_cap,max_slew_diode_pins,max_slew_pins_with_diode
                           violation counts in every corner; of the pins over the slew limit, how many
                           are pins of antenna diodes (instances ANTENNA_<inst>_<pin>) and how many are
                           the pins such a diode is attached to
  macro_paths.csv          corner,write_setup_ns,read_setup_ns,write_hold_ns,read_hold_ns
It fails if a violation count differs from the one LibreLane recorded in metrics.json.
"""
import json
import re
import sys
from pathlib import Path

SECTIONS = {"max slew": "max_slew", "max fanout": "max_fanout", "max capacitance": "max_cap"}
TYPICAL = "nom_tt_025C_1v80"


def checks(path: Path) -> dict:
    """{check: (violations, limit, worst)} from the report_check_types part of a checks.rpt."""
    text = path.read_text(errors="replace")
    if "report_check_types" not in text:
        sys.exit(f"sta_summaries: no report_check_types section in {path}")
    out = {v: [0, "", ""] for v in SECTIONS.values()}
    slew_pins = []
    sec = None
    for ln in text.split("report_check_types", 1)[1].splitlines():
        if ln.strip() in SECTIONS:
            sec = SECTIONS[ln.strip()]
        elif ln.startswith("====") and sec:
            break
        elif sec and "(VIOLATED)" in ln:
            f = ln.split()
            if out[sec][0] == 0:
                out[sec][1:] = [f[1], f[2]]   # the list is sorted, worst first
            out[sec][0] += 1
            if sec == "max_slew":
                slew_pins.append(f[0])
    diodes = [p for p in slew_pins if p.startswith("ANTENNA_") and p.endswith("/DIODE")]
    guarded = set()
    for p in diodes:   # ANTENNA_<instance>_<pin>/DIODE sits on <instance>/<pin>
        inst, _, pin = p[len("ANTENNA_"):-len("/DIODE")].rpartition("_")
        guarded.add(f"{inst}/{pin}")
    res = {k: tuple(v) for k, v in out.items()}
    res["slew_diode_pins"] = len(diodes)
    res["slew_pins_with_diode"] = sum(p in guarded for p in slew_pins)
    return res


def main() -> None:
    d = Path(sys.argv[1])
    metrics = json.loads((d / "metrics.json").read_text())
    corners = sorted(p.name[4:] for p in d.glob("sta_*") if (p / "checks.rpt").is_file())
    if TYPICAL not in corners:
        sys.exit(f"sta_summaries: no sta_{TYPICAL}/checks.rpt in {d}")
    rows = []
    for c in corners:
        got = checks(d / f"sta_{c}" / "checks.rpt")
        for name in SECTIONS.values():
            n = got[name][0]
            ref = metrics.get(f"design__{name}_violation__count__corner:{c}")
            if ref != n:
                sys.exit(f"sta_summaries: {c} {name}: {n} in checks.rpt, {ref} in metrics.json")
        rows.append((c, got))
    with open(d / "sta_checks_corners.csv", "w", newline="\n") as fh:
        fh.write("corner,max_slew,max_fanout,max_cap,max_slew_diode_pins,max_slew_pins_with_diode\n")
        for c, got in rows:
            fh.write(f"{c},{got['max_slew'][0]},{got['max_fanout'][0]},{got['max_cap'][0]},"
                     f"{got['slew_diode_pins']},{got['slew_pins_with_diode']}\n")
    typ = dict(rows)[TYPICAL]
    with open(d / "sta_checks_summary.csv", "w", newline="\n") as fh:
        fh.write("check,violations,limit,worst\n")
        for name in ("max_slew", "max_fanout", "max_cap"):
            fh.write(f"{name},{typ[name][0]},{typ[name][1]},{typ[name][2]}\n")
    print(f"wrote sta_checks_summary.csv and sta_checks_corners.csv ({len(rows)} corners) in {d}")

    mp = d / "macro_path_groups.rpt"
    if mp.is_file():
        groups = ("WRITE_GROUP_MAX", "READ_GROUP_MAX", "WRITE_GROUP_MIN", "READ_GROUP_MIN")
        table: dict = {}
        corner = group = None
        macro = ""
        for ln in mp.read_text(errors="replace").splitlines():
            m = re.match(r"CORNER=(\S+)", ln)
            if m:
                corner = m.group(1)
                continue
            m = re.match(r"MACRO=(\S+)", ln)
            if m:
                macro = m.group(1)
                continue
            m = re.match(r"=== (\S+) ===", ln)
            if m:
                group = m.group(1)
                continue
            m = re.match(r"\s*(-?[0-9.]+)\s+slack \((MET|VIOLATED)\)", ln)
            if m and corner and group:
                if (macro, corner, group) in table:
                    sys.exit(f"sta_summaries: two slack lines for {macro} {corner} {group}")
                table[macro, corner, group] = m.group(1)
        macros = sorted({k for k, _, _ in table})
        cs = sorted({c for _, c, _ in table})
        if any((k, c, g) not in table for k in macros for c in cs for g in groups):
            sys.exit("sta_summaries: macro_path_groups.rpt lacks a group in some corner")
        with open(d / "macro_paths.csv", "w", newline="\n") as fh:
            if macros == [""]:
                fh.write("corner,write_setup_ns,read_setup_ns,write_hold_ns,read_hold_ns\n")
                for c in cs:
                    fh.write(c + "," + ",".join(table["", c, g] for g in groups) + "\n")
            else:   # several macros: one row per macro and corner
                fh.write("macro,corner,write_setup_ns,read_setup_ns,write_hold_ns,read_hold_ns\n")
                for k in macros:
                    for c in cs:
                        fh.write(k + "," + c + "," + ",".join(table[k, c, g] for g in groups) + "\n")
        print(f"wrote macro_paths.csv ({len(macros)} macro(s), {len(cs)} corners)")
        p1 = ("P1_ADDR_SETUP", "P1_READ_SETUP", "P1_ADDR_HOLD", "P1_READ_HOLD")
        if any(g in p1 for _, _, g in table):   # port 1 of the macro (MACRO_PORT1=1 in macro_paths.sh)
            if any((k, c, g) not in table for k in macros for c in cs for g in p1):
                sys.exit("sta_summaries: macro_path_groups.rpt lacks a port-1 group in some corner")
            with open(d / "macro_paths_port1.csv", "w", newline="\n") as fh:
                fh.write("macro,corner,addr_setup_ns,read_setup_ns,addr_hold_ns,read_hold_ns\n")
                for k in macros:
                    for c in cs:
                        fh.write(f"{k or 'macro'},{c}," + ",".join(table[k, c, g] for g in p1) + "\n")
            print("wrote macro_paths_port1.csv")


if __name__ == "__main__":
    main()
