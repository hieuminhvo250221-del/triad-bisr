"""Liberty files of the SRAM macro whose read timing on port 0 comes from circuit simulation.

    python flow/common/sram_lib_spice.py <macro TT .lib of the PDK> <sram_char_loads.csv> <output directory>

The PDK ships one analytical Liberty file (typical corner) for sky130_sram_1kbyte_1rw1r_32x256_8.  This
script writes three files, one per process corner of the sign-off STA (tt 1.80 V 25 C, ss 1.60 V 100 C,
ff 1.95 V -40 C), identical to the PDK file except for the output dout0:

  * arc clk0 (falling edge) -> dout0: cell_rise/cell_fall = the time after the falling clock edge at which
    the output of a read has reached 90 % of VDD (model/analysis/sram_char.py, column q_90pct_after_fall_ns),
    for the three output loads of the table of the PDK file;
  * a second arc clk0 (rising edge) -> dout0, which the PDK file does not have: the macro clears its output
    after the next rising edge.  cell_rise/cell_fall = the time after the rising edge during which the old
    value is still above 90 % of VDD (q_held_after_rise_ns).  STA then checks the hold of the capturing
    register against this early change;
  * rise/fall transitions = the simulated 10-90 % times (the thresholds of the file).

Not changed, still the analytical values of the PDK file in all three corners: setup and hold of the macro
inputs, the minimum clock pulse widths, the power tables, and everything of port 1.  The simulation is
schematic-level (no wire parasitics) and has one input slew, so the table does not vary with the input slew.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

CORNERS = {"tt": ("TT_1p8V_25C", 1.8, 25), "ss": ("SS_1p6V_100C", 1.6, 100), "ff": ("FF_1p95V_n40C", 1.95, -40)}
NAME = "sky130_sram_1kbyte_1rw1r_32x256_8"


def table(kind: str, vals: list[float]) -> str:
    row = '"' + ", ".join(f"{v:.3f}" for v in vals) + '"'
    return (f"            {kind}(CELL_TABLE) {{\n            values({row},\\\n                   {row},\\\n"
            f"                   {row});\n            }}\n")


def arc(edge: str, delay: list[float], rise: list[float], fall: list[float]) -> str:
    return ("        timing(){ \n            timing_sense : non_unate; \n            related_pin : \"clk0\"; \n"
            f"            timing_type : {edge}; \n" + table("cell_rise", delay) + table("cell_fall", delay)
            + table("rise_transition", rise) + table("fall_transition", fall) + "        }\n")


def main() -> None:
    src, char, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    text = src.read_text()
    loads = [float(x) * 1e3 for x in re.search(r'lu_table_template\(CELL_TABLE\)\{.*?index_2\("([^"]+)"\)', text, re.S)[1].split(",")]  # fF
    rows = [r for r in csv.DictReader(open(char)) if float(r["period_ns"]) == 20.0]
    a = text.index("pin(dout0[31:0]){")
    a = text.index("        timing(){", a)
    b = text.index("        }\n        }\n    }", a)  # end of the timing group, of the pin, of the bus
    out.mkdir(parents=True, exist_ok=True)
    for corner, (tag, vdd, temp) in CORNERS.items():
        sel = {}
        for r in rows:
            if r["corner"] == corner and int(r["reads_correct"]) == 1:
                sel[min(range(len(loads)), key=lambda j: abs(loads[j] - float(r["load_ff"])))] = r
        if sorted(sel) != [0, 1, 2] or any(abs(float(sel[j]["load_ff"]) - loads[j]) > 0.01 for j in sel):
            sys.exit(f"sram_lib_spice: {corner}: need one passing 20 ns run for each load {loads} fF")
        col = lambda key: [float(sel[j][key]) for j in range(3)]
        new = (arc("falling_edge", col("q_90pct_after_fall_ns"), col("q_rise_1090_ns"), col("q_fall_1090_ns"))
               + arc("rising_edge", col("q_held_after_rise_ns"), col("q_rise_1090_ns"), col("q_fall_1090_ns")))
        t = text[:a] + new + text[b + len("        }\n"):]
        t = t.replace(f"library ({NAME}_TT_1p8V_25C_lib)", f"library ({NAME}_{tag}_spice_lib)", 1)
        t = re.sub(r"(operating_conditions\(OC\)\{\s*process : 1\.0 ;\s*voltage : )1\.8( ;\s*temperature : )25;", rf"\g<1>{vdd}\g<2>{temp};", t, count=1)
        t = t.replace("nom_voltage : 1.8;", f"nom_voltage : {vdd};", 1).replace("nom_temperature : 25;", f"nom_temperature : {temp};", 1)
        t = t.replace("voltage_map ( VCCD1, 1.8 );", f"voltage_map ( VCCD1, {vdd} );", 1)
        head = (f"/* {NAME}, corner {corner} ({vdd} V, {temp} C): the Liberty file of the PDK with the read timing of dout0\n"
                f"   replaced by circuit simulation (flow/common/sram_lib_spice.py, model/analysis/sram_char.py).\n"
                f"   Input constraints, pulse widths, power and port 1 are the analytical typical-corner values of the PDK file. */\n")
        if t.count("timing_type : rising_edge;") != 1 + text.count("timing_type : rising_edge;") or f"voltage : {vdd} ;" not in t:
            sys.exit(f"sram_lib_spice: {corner}: the PDK file does not have the expected structure")
        (out / f"{NAME}_{tag}_spice.lib").write_text(head + t)
        print(corner, "falling-edge delay", col("q_90pct_after_fall_ns"), "held after rising edge", col("q_held_after_rise_ns"))


if __name__ == "__main__":
    main()
