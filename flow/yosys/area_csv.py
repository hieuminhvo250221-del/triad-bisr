#!/usr/bin/env python3
"""CSV rows from a yosys `stat -liberty` report written by flow/yosys/synth.sh.

    python3 flow/yosys/area_csv.py <area.rpt> <prefix>      e.g. prefix "4,2" for PBITS=4, R=2

Prints one row per module type and a TOTAL row:  <prefix>,module,area_um2,cells,ffs,instances
  module     base name (the $paramod prefix, hash and parameter suffix yosys adds are stripped)
  area_um2   cell area of one instance without its submodules; -1 if yosys does not know it
             (triad_mem holds the SRAM macro or the behavioural memory, which have no liberty area)
  cells,ffs  local cell and flip-flop count of one instance (dfxtp, dfrtp, dfstp and the enable flip-flops edfxtp)
  instances  how often the module occurs in the design
  TOTAL      the chip area, cell and flip-flop count of the whole hierarchy
The script fails unless the sum of area x instances over the modules equals the TOTAL area.
"""
import re
import sys


def base(name: str) -> str:
    m = re.match(r"\$paramod(?:\$[0-9a-f]+)?\\([^\\]+)", name)
    return m.group(1) if m else name.lstrip("\\")


def main() -> None:
    rpt, prefix = sys.argv[1], sys.argv[2]
    blocks = re.split(r"\n=== (.+?) ===\n", open(rpt).read())
    mods = {}      # full name -> (area or None, cells, ffs, {child full name: count})
    total = None
    for name, body in zip(blocks[1::2], blocks[2::2]):
        name = name.strip()
        area = re.search(r"Chip area for (?:module|top module) '.*':\s*([0-9.]+)\s*$", body, re.M)
        cells = re.search(r"^\s*(\d+)\s+[\d.E+-]*\s*cells$", body, re.M)
        ffs = sum(int(n) for n, c in re.findall(r"^\s*(\d+)\s+[\d.E+-]*\s*(\S+)$", body, re.M) if "__df" in c or "__edf" in c)
        if name == "design hierarchy":
            total = (float(area.group(1)), int(cells.group(1)), ffs)
            continue
        mods[name] = (float(area.group(1)) if area else None, int(cells.group(1)) if cells else 0, ffs, body)
    if total is None:
        sys.exit(f"area_csv: no design hierarchy block in {rpt}")
    children = {}
    for name, (_, _, _, body) in mods.items():
        children[name] = {}
        for n, child in re.findall(r"^\s*(\d+)\s+\S+\s+(\S+)\s*$", body, re.M):
            if child in mods:
                children[name][child] = int(n)
    called = {c for kids in children.values() for c in kids}
    tops = [m for m in mods if m not in called]
    if len(tops) != 1:
        sys.exit(f"area_csv: expected one top module, found {tops}")
    inst = {m: 0 for m in mods}

    def walk(m: str, times: int) -> None:
        inst[m] += times
        for child, n in children[m].items():
            walk(child, times * n)

    walk(tops[0], 1)
    check = sum(a * inst[m] for m, (a, _, _, _) in mods.items() if a is not None)
    if abs(check - total[0]) > 1.0:
        sys.exit(f"area_csv: {rpt}: modules add up to {check:.1f}, the hierarchy reports {total[0]:.1f}")
    for m, (a, c, f, _) in mods.items():
        print(f"{prefix},{base(m)},{a:.0f},{c},{f},{inst[m]}" if a is not None else f"{prefix},{base(m)},-1,{c},{f},{inst[m]}")
    print(f"{prefix},TOTAL,{total[0]:.0f},{total[1]},{total[2]},1")


if __name__ == "__main__":
    main()
