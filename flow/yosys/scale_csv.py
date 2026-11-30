#!/usr/bin/env python3
"""CSV tables of E3 (flow/yosys/scale.sh) from the reports in build/yosys/scale_*.

    python3 flow/yosys/scale_csv.py <build/yosys> <out_dir>

synth_scaling.csv   one row per (AW, window, R, DW): logic area of triad_bisr_top (memory blackboxed), cells, flip-flops,
                    the three largest modules (area x instances) and the area of the memory.
synth_r_sweep.csv   AW=8 DW=24 PBITS=4, R in 1 2 4 8: TOTAL and the datapath / enumerator / DP rows.

Memory area (not synthesised, taken from the macro LEF files, never from this flow):
  256 words x 32 physical bits : sky130_sram_1kbyte_1rw1r_32x256_8, LEF SIZE 479.78 x 397.5 um   -> source "macro"
  512 words x 32 physical bits : sky130_sram_2kbyte_1rw1r_32x512_8, LEF SIZE 683.1 x 416.54 um   (reference for the per-bit value)
  every other (words, physical bits): EXTRAPOLATED = words * physical bits * (512 x 32 macro area / (512 * 32 bits))
These extrapolated values are estimates for the ratio logic / memory, not measurements.
"""
import csv
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LEF = {"1kbyte_256x32": (479.78, 397.5), "2kbyte_512x32": (683.1, 416.54)}
MACRO_256 = LEF["1kbyte_256x32"][0] * LEF["1kbyte_256x32"][1]
MACRO_512 = LEF["2kbyte_512x32"][0] * LEF["2kbyte_512x32"][1]
PER_BIT = MACRO_512 / (512 * 32)


def rows_of(rpt: Path, prefix: str) -> list[dict]:
    out = subprocess.run([sys.executable, str(HERE / "area_csv.py"), str(rpt), prefix], capture_output=True, text=True,
                         check=True).stdout
    res = []
    for ln in out.splitlines():
        f = ln.split(",")[-5:]   # the prefix itself contains commas
        res.append({"module": f[0], "area": int(f[1]), "cells": int(f[2]), "ffs": int(f[3]), "inst": int(f[4])})
    return res


def memory_area(words: int, phys: int) -> tuple[float, str]:
    if words == 256 and phys == 32:
        return MACRO_256, "macro"
    return words * phys * PER_BIT, "extrapolated"


def main() -> None:
    ydir, odir = Path(sys.argv[1]), Path(sys.argv[2])
    cols = ["aw", "words", "dw", "code_bits", "phys_bits", "pbits", "partitions", "window", "r", "logic_area_um2", "cells", "ffs",
            "top1_module", "top1_um2", "top2_module", "top2_um2", "top3_module", "top3_um2",
            "mem_area_um2", "mem_area_source", "logic_over_mem", "note"]
    out = []
    for aw in (8, 10, 12):
        for win in (16, 32, 64):
            pb = aw - int(math.log2(win))
            for r in (2, 8):
                for dw in (24, 32):
                    cb = 6 if dw == 24 else 7
                    code, phys = dw + cb, dw + cb + 2
                    row = dict(aw=aw, words=1 << aw, dw=dw, code_bits=code, phys_bits=phys, pbits=pb, partitions=1 << pb,
                               window=win, r=r)
                    d = ydir / f"scale_a{aw}d{dw}p{pb}r{r}"
                    mem, src = memory_area(1 << aw, phys)
                    row.update(mem_area_um2=round(mem), mem_area_source=src)
                    if not (d / "area.rpt").is_file():
                        err = (d / "error.txt").read_text().strip() if (d / "error.txt").is_file() else "no report"
                        row["note"] = f"did not elaborate: {err}"
                        out.append(row)
                        continue
                    mods = rows_of(d / "area.rpt", f"{aw},{dw},{pb},{r}")
                    tot = next(m for m in mods if m["module"] == "TOTAL")
                    parts = sorted((m for m in mods if m["module"] != "TOTAL" and m["area"] > 0),
                                   key=lambda m: -m["area"] * m["inst"])[:3]
                    row.update(logic_area_um2=tot["area"], cells=tot["cells"], ffs=tot["ffs"],
                               logic_over_mem=round(tot["area"] / mem, 4))
                    for i, m in enumerate(parts, 1):
                        row[f"top{i}_module"], row[f"top{i}_um2"] = m["module"], m["area"] * m["inst"]
                    out.append(row)
    with open(odir / "synth_scaling.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, cols, restval="")
        w.writeheader()
        w.writerows(out)
    (odir / "synth_scaling_notes.txt").write_text(
        "synth_scaling.csv: logic area of triad_bisr_top (standard cells after Yosys + ABC, sky130_fd_sc_hd tt 25C 1.8V, memory\n"
        "blackboxed, NBG=6) for AW in 8 10 12, window (words per partition) 16 32 64, R in 2 8, DW in 24 32.\n"
        "Memory area is NOT part of that synthesis:\n"
        f"  256 x 32 physical bits: real macro sky130_sram_1kbyte_1rw1r_32x256_8, LEF SIZE 479.78 x 397.5 um = {MACRO_256:.0f} um2 (source: macro)\n"
        f"  512 x 32 physical bits: real macro sky130_sram_2kbyte_1rw1r_32x512_8, LEF SIZE 683.1 x 416.54 um = {MACRO_512:.0f} um2\n"
        f"  per-bit value of the 512 x 32 macro: {PER_BIT:.4f} um2 per bit\n"
        "  every other (words, physical bits) is EXTRAPOLATED = words * physical bits * per-bit value (source: extrapolated).\n"
        "  Only the AW=8, DW=24 rows use a real macro. The extrapolated areas are estimates and must not be presented as\n"
        "  measured; the 512 x 32 macro is the reference for the per-bit value and is not itself a row (AW=9 is not in the grid).\n"
        "logic_over_mem = logic_area_um2 / mem_area_um2.\n"
        "top1..3: the three largest modules by area x instances in the synthesised hierarchy.\n"
        "synth_r_sweep.csv: AW=8 DW=24 PBITS=4, R in 1 2 4 8; R=1, 2, 4 equal the stored rows of results/ppa/synth_sweep.csv.\n")

    stored = {(r["pbits"], r["r"], r["module"]): r for r in csv.DictReader(open(ROOT / "results" / "ppa" / "synth_sweep.csv"))}
    rc = ["r", "total_um2", "total_cells", "total_ffs", "datapath_um2", "datapath_cells", "datapath_ffs", "alloc_enum_um2",
          "alloc_enum_cells", "alloc_enum_ffs", "alloc_dp_um2", "alloc_dp_cells", "alloc_dp_ffs", "note"]
    rr = []
    for r in (1, 2, 4, 8):
        mods = {m["module"]: m for m in rows_of(ydir / f"scale_a8d24p4r{r}" / "area.rpt", f"8,24,4,{r}")}
        t = mods["TOTAL"]
        row = {"r": r, "total_um2": t["area"], "total_cells": t["cells"], "total_ffs": t["ffs"]}
        for key, name in (("datapath", "triad_datapath"), ("alloc_enum", "alloc_enum"), ("alloc_dp", "alloc_dp")):
            m = mods[name]
            row.update({f"{key}_um2": m["area"], f"{key}_cells": m["cells"], f"{key}_ffs": m["ffs"]})
        if r in (1, 2, 4):
            s = stored[("4", str(r), "TOTAL")]
            if (str(t["area"]), str(t["cells"]), str(t["ffs"])) != (s["area_um2"], s["cells"], s["ffs"]):
                sys.exit(f"scale_csv: R={r} TOTAL {t['area']}/{t['cells']}/{t['ffs']} differs from results/ppa/synth_sweep.csv "
                         f"{s['area_um2']}/{s['cells']}/{s['ffs']}")
            row["note"] = "equals the stored row of synth_sweep.csv"
        else:
            row["note"] = "synthesised only at this size; the regression covers R=8 at 4096 x 32"
        rr.append(row)
    with open(odir / "synth_r_sweep.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, rc)
        w.writeheader()
        w.writerows(rr)
    print(f"wrote {odir}/synth_scaling.csv, synth_scaling_notes.txt, synth_r_sweep.csv")


if __name__ == "__main__":
    main()
