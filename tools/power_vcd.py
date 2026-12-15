"""Helpers of flow/power/vcd_power.sh.

    python tools/power_vcd.py shift raw.vcd power.vcd       # move the first time stamp of a dump to 0
    python tools/power_vcd.py report <report dir> <tag> out.csv <labels.tsv>

`shift`: the dump of a window starts late in the simulation; with the first time stamp at 0 the time
span of the file is the window, whatever the reader takes as the start.
`report`: reads <window>_<corner>.rpt (OpenSTA report_power by group, then by instance) and writes one
row per window, corner and part: the groups of the tool, and the instances summed by block (labels.tsv
of tools/demo/module_map.py; clkbuf/clkload/clkinv cells are the class `clock tree`).  The instance sum
must equal the group total: checked to 0.5 %.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

def shift(src: Path, dst: Path) -> None:
    t0 = None
    with open(src) as fi, open(dst, "w", newline="\n") as fo:
        for ln in fi:
            if ln.startswith("#"):
                t = int(ln[1:])
                if t0 is None:
                    t0 = t
                ln = f"#{t - t0}\n"
            fo.write(ln)
    if t0 is None:
        sys.exit(f"power_vcd: no time stamp in {src}")


def load_labels(path: Path) -> dict[str, str]:
    """instance -> block (labels.tsv of tools/demo/module_map.py); clock-tree cells get a class of their own."""
    labels = {}
    for ln in path.read_text().splitlines():
        name, _, block = ln.partition("	")
        if re.match(r"clk(buf|load|inv)", name):
            block = "clock tree"
        elif block.startswith("buffers"):
            block = "buffers: timing repair, I/O"
        labels[name] = block
    return labels


def report(d: Path, tag: str, out: Path, labels: dict[str, str]) -> None:
    rows = []
    num = r"([-+0-9.eE]+)"
    for rpt in sorted(d.glob("*_*.rpt")):
        window, _, corner = rpt.stem.partition("_")
        text = rpt.read_text()
        groups = {m[1]: float(m[5]) for m in re.finditer(
            rf"^(Sequential|Combinational|Clock|Macro|Pad|Total)\s+{num}\s+{num}\s+{num}\s+{num}", text, re.M)}
        if "Total" not in groups:
            sys.exit(f"power_vcd: no power table in {rpt}")
        ann = re.search(r"^vcd\s+(\d+)", text, re.M)
        unann = re.search(r"^unannotated\s+(\d+)", text, re.M)
        blocks: dict[str, float] = {}
        inst_total = 0.0
        for m in re.finditer(rf"^\s*{num}\s+{num}\s+{num}\s+{num}\s+(\S+)\s*$", text, re.M):
            p = float(m[4])
            inst_total += p
            b = labels.get(m[5].replace("\\", ""), "macro" if "u_sram" in m[5] else "unlabelled")
            blocks[b] = blocks.get(b, 0.0) + p
        if abs(inst_total - groups["Total"]) > 0.005 * groups["Total"]:
            sys.exit(f"power_vcd: {rpt}: instances sum to {inst_total:.6e} W, total is {groups['Total']:.6e} W")
        base = dict(run=tag, window=window, corner=corner,
                    pins_annotated=ann[1] if ann else "", pins_unannotated=unann[1] if unann else "")
        for g, p in groups.items():
            rows.append(dict(**base, kind="group", part=g, power_mw=round(p * 1e3, 4)))
        for b, p in sorted(blocks.items()):
            rows.append(dict(**base, kind="block", part=b, power_mw=round(p * 1e3, 4)))
    if not rows:
        sys.exit(f"power_vcd: no reports in {d}")
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        if r["kind"] == "group":
            print(f"{r['window']:7s} {r['corner']:18s} {r['part']:14s} {r['power_mw']:9.4f} mW")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "shift":
        shift(Path(sys.argv[2]), Path(sys.argv[3]))
    elif len(sys.argv) == 6 and sys.argv[1] == "report":
        report(Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]), load_labels(Path(sys.argv[5])))
    else:
        sys.exit(__doc__)
