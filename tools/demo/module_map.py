#!/usr/bin/env python3
"""Module map of a placed design: which module owns the placed standard cells, bin by bin.

    python tools/demo/module_map.py <instances.tsv> <out_dir> <title> [grid_w grid_h]

The routed netlist is flat and the logic cells are named _NNNN_, so ownership is recovered from net names:
  1. a net called u_<module>.<signal> (the synthesis keeps the hierarchical names of registers and ports) votes for every
     cell attached to it; cells with a majority are `named`;
  2. the remaining logic cells take the majority module of the cells they share a net with (nets with more than 40 pins
     are ignored), repeated until nothing changes: `propagated`;
  3. cells of the clock tree, timing repair, I/O buffers and antenna diodes are classes of their own, and logic cells that
     reach no module stay `unassigned`.
Per-module totals add up to the placed standard-cell area (fill and tap cells are reported separately).
Writes module_map.json, module_map.png and labels.tsv (instance -> module, for tools/demo/layout.sh).
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image, ImageDraw

BUF = re.compile(r"^(clkbuf|clkload|clkinv|hold|input|output|fanout|max_cap|max_length|place|rebuffer|split|wire|load_slew|ANTENNA)")
PAL = ["#1b6ca8", "#d9822b", "#3a9a4a", "#b03a48", "#7e5aa8", "#8c6d3f", "#2aa5a5", "#c4a000", "#5c5b57", "#d86ba0"]


def main() -> None:
    tsv, out, title = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    gw, gh = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (120, 70)
    out.mkdir(parents=True, exist_ok=True)
    dbu, die, rows = 1000, None, []
    for ln in tsv.read_text().splitlines():
        if ln.startswith("#dbu"):
            dbu = int(ln.split()[1])
        elif ln.startswith("#die"):
            die = [int(x) for x in ln.split()[1:]]
        else:
            f = ln.split("\t")
            rows.append(dict(name=f[0], master=f[1], cls=f[2], w=int(f[3]), h=int(f[4]), x=int(f[5]), y=int(f[6]),
                             nets=f[7].split() if len(f) > 7 and f[7] else []))
    um2 = lambda r: r["w"] * r["h"] / dbu / dbu
    cells = [r for r in rows if r["cls"] == "cell"]
    label, how = {}, {}
    for r in cells:
        nm = r["name"]
        m = re.match(r"^(u_[a-z0-9]+)[./]", nm)
        if m:
            label[nm], how[nm] = m.group(1), "named"
        elif BUF.match(nm):
            label[nm], how[nm] = ("antenna diodes" if nm.startswith("ANTENNA") else "buffers: clock tree, timing repair, I/O"), "class"
    pins = defaultdict(list)
    for r in cells:
        for n in r["nets"]:
            pins[n].append(r["name"])
    # 1. votes of module-named nets
    for r in cells:
        if r["name"] in label:
            continue
        votes = Counter()
        for n in r["nets"]:
            m = re.match(r"^(u_[a-z0-9]+)[./]", n)
            if m:
                votes[m.group(1)] += 1
        if votes:
            label[r["name"]], how[r["name"]] = votes.most_common(1)[0][0], "named"
    # 2. propagate through shared nets
    for _ in range(60):
        new = {}
        for r in cells:
            nm = r["name"]
            if nm in label:
                continue
            votes = Counter()
            for n in r["nets"]:
                if len(pins[n]) > 40:
                    continue
                for o in pins[n]:
                    if o != nm and o in label and how[o] in ("named", "propagated"):
                        votes[label[o]] += 1
            if votes:
                top = votes.most_common(2)
                if len(top) == 1 or top[0][1] > top[1][1]:
                    new[nm] = top[0][0]
        if not new:
            break
        for k, v in new.items():
            label[k], how[k] = v, "propagated"
    mods = defaultdict(lambda: [0, 0.0, Counter()])
    for r in cells:
        nm = r["name"]
        lab = label.get(nm, "unassigned logic")
        mods[lab][0] += 1
        mods[lab][1] += um2(r)
        mods[lab][2][how.get(nm, "unassigned")] += 1
    placed = sum(um2(r) for r in cells)
    other = {k: sum(um2(r) for r in rows if r["cls"] == k) for k in ("fill", "tap", "block")}
    total_mod = sum(v[1] for v in mods.values())
    assert abs(total_mod - placed) < 1e-6 * max(1, placed), (total_mod, placed)
    names = sorted(mods, key=lambda k: -mods[k][1])
    colour = {k: PAL[i % len(PAL)] for i, k in enumerate(names)}
    # bins: module with the largest placed cell area in each bin
    x0, y0, x1, y1 = die
    area_bin = defaultdict(lambda: defaultdict(float))
    for r in cells:
        cx, cy = r["x"] + r["w"] // 2, r["y"] + r["h"] // 2
        bx = min(gw - 1, max(0, (cx - x0) * gw // (x1 - x0)))
        by = min(gh - 1, max(0, (cy - y0) * gh // (y1 - y0)))
        area_bin[(bx, by)][label.get(r["name"], "unassigned logic")] += um2(r)
    grid = [[None] * gw for _ in range(gh)]
    for (bx, by), d in area_bin.items():
        grid[by][bx] = max(d, key=d.get)
    macro = [(r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"], r["name"]) for r in rows if r["cls"] == "block"]
    S = 10
    img = Image.new("RGB", (gw * S + 340, gh * S + 20), "white")
    dr = ImageDraw.Draw(img)
    for by in range(gh):
        for bx in range(gw):
            k = grid[by][bx]
            if k:
                yy = (gh - 1 - by) * S + 10
                dr.rectangle([bx * S + 10, yy, bx * S + 9 + S, yy + S - 1], fill=colour[k])
    for (mx0, my0, mx1, my1, nm) in macro:
        dr.rectangle([10 + (mx0 - x0) * gw * S // (x1 - x0), 10 + (gh * S) - (my1 - y0) * gh * S // (y1 - y0),
                      10 + (mx1 - x0) * gw * S // (x1 - x0), 10 + (gh * S) - (my0 - y0) * gh * S // (y1 - y0)], outline="black", fill="#e8e6de")
        dr.text((16 + (mx0 - x0) * gw * S // (x1 - x0), 16 + (gh * S) - (my1 - y0) * gh * S // (y1 - y0)), "SRAM macro (not in the cell area)", fill="black")
    lx = gw * S + 24
    dr.text((lx, 12), title, fill="black")
    for i, k in enumerate(names):
        yy = 36 + i * 22
        dr.rectangle([lx, yy, lx + 14, yy + 14], fill=colour[k])
        dr.text((lx + 22, yy), f"{k}  {mods[k][1]:,.0f} um2", fill="black")
    img.save(out / "module_map.png")
    with open(out / "labels.tsv", "w") as fh:
        for r in cells:
            fh.write(f"{r['name']}\t{label.get(r['name'], 'unassigned logic')}\n")
    doc = dict(title=title, grid=[gw, gh], placed_cell_area_um2=round(placed, 1), fill_area_um2=round(other["fill"], 1),
               tap_area_um2=round(other["tap"], 1), macro_area_um2=round(other["block"], 1), cells=len(cells),
               modules=[dict(name=k, cells=mods[k][0], area_um2=round(mods[k][1], 1), pct=round(100 * mods[k][1] / placed, 2),
                             basis=dict(mods[k][2]), colour=colour[k]) for k in names],
               sum_modules_um2=round(total_mod, 1),
               bins=[[names.index(c) if c else -1 for c in row] for row in grid[::-1]])
    (out / "module_map.json").write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    print(f"{title}: placed standard-cell area {placed:,.1f} um2, sum of modules {total_mod:,.1f} um2; fill {other['fill']:,.0f}, tap {other['tap']:,.0f}, macro {other['block']:,.0f}")
    for k in names:
        print(f"  {k:42s} {mods[k][0]:7d} cells {mods[k][1]:12,.1f} um2 {100 * mods[k][1] / placed:6.2f} %  {dict(mods[k][2])}")


if __name__ == "__main__":
    main()
