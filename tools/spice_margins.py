"""Read-path margins of a layout when the access time of the macro comes from SPICE instead of its Liberty file.

    python tools/spice_margins.py results/asic/p10_c1 results/spice/sram_char.csv results/spice/read_margins_p10_c1.csv

Inputs: macro_path_groups.rpt of the layout (flow/librelane/macro_paths.sh: per sign-off corner the worst
setup and hold path from the macro outputs to the capture flip-flops) and the 20 ns rows of sram_char.csv
(model/analysis/sram_char.py).  Per corner:

  setup   the STA slack minus (SPICE output at 90 % after the falling clock edge - Liberty delay of that path)
  hold    the Liberty file launches the output at the falling edge only, so the STA hold slack says nothing
          about the output being cleared after the NEXT rising edge, which SPICE shows.  Margin =
          (clock arrival at the macro + time the output stays above 90 % after the rising edge)
          - (data required time of the STA hold check: clock arrival at the flip-flop + uncertainty + hold time).
          The clock arrival at the macro is the one STA prints for the falling edge of the same path.

The SPICE numbers are schematic-level (no wire parasitics, one bit, one load): the result is an estimate.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path


def section(text: str, name: str) -> str:
    m = re.search(rf"=== {name} ===\n(.*?)(?:\n=== |\Z)", text, re.S)
    if not m:
        sys.exit(f"spice_margins: no {name} section")
    return m[1]


def num(pattern: str, text: str) -> float:
    m = re.search(pattern, text, re.M)
    if not m:
        sys.exit(f"spice_margins: no match for {pattern}")
    return float(m[1])


def main() -> None:
    run, char, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    spice = {r["corner"]: r for r in csv.DictReader(open(char)) if float(r["period_ns"]) == 20.0}
    text = (run / "macro_path_groups.rpt").read_text()
    rows = []
    for corner, body in re.findall(r"^CORNER=(\S+)\n(.*?)(?=^={10,} \S+ =+$|\Z)", text, re.M | re.S):
        s = spice[corner.split("_")[1]]
        mx, mn = section(body, "READ_GROUP_MAX"), section(body, "READ_GROUP_MIN")
        lib_delay = num(r"^\s*([-0-9.]+)\s+[-0-9.]+ [v^] \S+/dout0\[\d+\]", mx)
        setup_sta = num(r"^\s*([-0-9.]+)\s+slack", mx)
        hold_sta = num(r"^\s*([-0-9.]+)\s+slack", mn)
        macro_clk = num(r"clock clk \(fall edge\)\n\s*([-0-9.]+)\s+[-0-9.]+\s+clock network delay", mn)
        required = num(r"^\s*([-0-9.]+)\s+data required time", mn)
        q90, held = float(s["q_90pct_after_fall_ns"]), float(s["q_held_after_rise_ns"])
        rows.append(dict(run=run.name, corner=corner, liberty_clk_to_q_ns=lib_delay, spice_q_90pct_after_fall_ns=q90,
                         sta_read_setup_slack_ns=setup_sta, setup_slack_with_spice_ns=round(setup_sta - (q90 - lib_delay), 2),
                         sta_read_hold_slack_ns=hold_sta, macro_clock_arrival_ns=macro_clk,
                         spice_q_held_after_rise_ns=held, hold_required_ns=required,
                         hold_margin_with_spice_ns=round(macro_clk + held - required, 2)))
    if len(rows) != 9:
        sys.exit(f"spice_margins: {len(rows)} corners in {run}/macro_path_groups.rpt, 9 expected")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['corner']:18s} setup {r['sta_read_setup_slack_ns']:5.2f} -> {r['setup_slack_with_spice_ns']:5.2f} ns   "
              f"hold margin with SPICE {r['hold_margin_with_spice_ns']:5.2f} ns (STA hold slack {r['sta_read_hold_slack_ns']:.2f})")


if __name__ == "__main__":
    main()
