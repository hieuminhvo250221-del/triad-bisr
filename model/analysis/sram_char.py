"""Read access time of the sky130 OpenRAM macro from a transistor-level simulation (ngspice).

    source tools/env.sh && python model/analysis/sram_char.py build/spice [--runs tt:20,ss:20,ff:20,ss:10] [--jobs 4]

What is simulated: the schematic netlist of sky130_sram_1kbyte_1rw1r_32x256_8 shipped with the PDK
(`Trimmed: False, LVS: True`; it carries NO wire resistance or capacitance), with the bit-cell array
reduced the way OpenRAM trims a netlist for characterisation: the cells of rows 0 and 127 and of
columns 0 and 1 are kept, the other 7,812 cells of `bitcell_array` are removed.  The two word lines and
the bit lines of data bit 0 therefore see their full transistor load; replica columns, dummy rows,
decoders, sense amplifiers, write drivers, flip-flops and control logic are complete.  Only dout0[0]
is measured (the other bits have bit lines with two cells).

Stimulus on port 0 (port 1 disabled), inputs change in the middle of the low clock phase:
    write 1 to word 0x00, write 0 to word 0xFE, read 0xFE, read 0x00, read 0xFE
The macro reads in the low clock phase.  Reported per run, for the read of a 1 after a 0: the time from
the rising clock edge (50 %) to dout0[0] crossing 50 %, the same time and the 90 % point measured from
the falling clock edge, when the word line and the sense enable rise after that edge, when the output
of the previous read is cleared (after the rising edge), and whether every read had settled to the
written value 0.1 ns before the next rising edge.  Corners are the three of the sign-off STA; the
10 ns run is a probe of a 100 MHz clock and is allowed to fail.

Device models: in the PDK every transistor is a subcircuit that carries its own .model card, and
ngspice 41 did not finish reading the 19,000 of them in 15 minutes.  The script therefore asks ngspice
what MOSFET line it makes of ONE call of each device class (model, W, L, multiplier: `listing expand`),
writes that line for every call of the class, and points it at the model card ngspice builds for one
grounded instance of the class that the deck adds.  The model cards are thus still produced by the PDK
library in the wanted corner; only their number changes.  Before a corner is simulated, the drain
current of every class is compared between the PDK subcircuit and the flattened line.

The numbers are a schematic-level check of the analytical timing model, not a sign-off
characterisation: no layout parasitics, one output load, one input slew, no setup/hold search.
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PDK = Path(os.environ["PDK_ROOT"]) / os.environ["PDK"]
LIB = PDK / "libs.tech/ngspice/sky130.lib.spice"
MACRO_NAME = "sky130_sram_1kbyte_1rw1r_32x256_8"
MACRO = Path(os.environ["SRAM_MACRO_DIR"]) / f"spice/{MACRO_NAME}.spice"

CORNERS = {"tt": ("tt", 1.80, 25), "ss": ("ss", 1.60, 100), "ff": ("ff", 1.95, -40)}  # model corner, VDD, deg C
KEEP_ROWS, KEEP_COLS = {0, 127}, {0, 1}
ADDR_A, ADDR_B = 0x00, 0xFE  # row 0 and row 127, column-mux input 0
SLEW = 0.2e-9  # 0-100 % edge of every input
LOAD = 20e-15  # default load on each data output; --loads sweeps it
T_FIRST = 5e-9  # first rising clock edge
IDLE = 1  # clock cycles before the first access
TMAX = 100e-12  # largest time step
# ngspice start-up file of every run directory: the PDK switches of the ngspice manual and the threads
# of the device evaluation
SPICEINIT = "set ngbehavior=hsa\nset skywaterpdk\nset ng_nomodcheck\nset num_threads=4\n"
# active cycles: (write enable, data, word)
CYCLES = [(1, 1, ADDR_A), (1, 0, ADDR_B), (0, None, ADDR_B), (0, None, ADDR_A), (0, None, ADDR_B)]
READS = {2: 0, 3: 1, 4: 0}  # active cycle -> expected dout0[0]
PROBES = ["clk", "q0", "xsram.xbank0.wl_0_0", "xsram.xbank0.wl_0_127", "xsram.s_en0", "xsram.wl_en0",
          "xsram.p_en_bar0", "xsram.rbl_bl0", "xsram.xbank0.bl_0_0", "xsram.xbank0.br_0_0"]


def trimmed_netlist() -> tuple[str, list[str], dict[str, int]]:
    """The macro netlist with the reduced array, the port list of the macro, and cell counts."""
    lines = MACRO.read_text().splitlines()
    out, ports, in_array = [], [], False
    kept = removed = 0
    for i, ln in enumerate(lines):
        if ln.startswith(".SUBCKT bitcell_array "):
            in_array = True
        elif in_array and ln.upper().startswith(".ENDS"):
            in_array = False
        if in_array:
            m = re.match(r"Xbit_r(\d+)_c(\d+) ", ln)
            if m:
                if int(m[1]) in KEEP_ROWS or int(m[2]) in KEEP_COLS:
                    kept += 1
                else:
                    removed += 1
                    continue
        if ln.startswith(f".SUBCKT {MACRO_NAME} "):
            ports = ln.split()[2:]
            j = i + 1
            while lines[j].startswith("+"):
                ports += lines[j][1:].split()
                j += 1
        out.append(ln)
    if kept + removed != 8192 or kept != 64 * len(KEEP_ROWS) + 128 * len(KEEP_COLS) - len(KEEP_ROWS) * len(KEEP_COLS):
        sys.exit(f"sram_char: unexpected array: kept {kept}, removed {removed}")
    if len(ports) != 32 + 8 + 8 + 5 + 4 + 32 + 32 + 2:
        sys.exit(f"sram_char: unexpected port list ({len(ports)} ports)")
    return "\n".join(out) + "\n", ports, dict(kept=kept, removed=removed)


DEVICE = re.compile(r"^(X\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(sky130_fd_pr__\S+)\s*(.*)$")


def ngspice(work: Path, deck_name: str) -> str:
    (work / ".spiceinit").write_text(SPICEINIT)
    with open(work / "ngspice.log", "w") as log:
        rc = subprocess.run(["ngspice", "-b", deck_name], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL).returncode
    text = (work / "ngspice.log").read_text()
    if rc:
        sys.exit(f"sram_char: ngspice exit {rc} in {work}")
    return text


def classes_of(netlist: str) -> dict[tuple[str, str], int]:
    """Device classes of the netlist: (PDK subcircuit, instance parameters) -> number."""
    classes: dict[tuple[str, str], int] = {}
    for ln in netlist.splitlines():
        m = DEVICE.match(ln)
        if m:
            classes.setdefault((m[6], " ".join(m[7].lower().split())), len(classes) + 1)
    return classes


MOS = re.compile(r"^\s*\d+\s*:\s*(m\.x1\.\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(x1\S*:\S+)\s+(.*)$")
BIAS = lambda dev: "dp gp sp bp" if "pfet" in dev else "dn gn sn bn"


def resolve_class(task) -> tuple[int, tuple]:
    """The MOSFET line ngspice makes of one PDK subcircuit call: (device path, node order, model, parameters)."""
    work, model, dev, par, k = task
    work.mkdir(parents=True, exist_ok=True)
    (work / "one.spice").write_text("\n".join([
        "* one device class", f'.lib "{LIB}" {model}', f"X1 {BIAS(dev)} {dev} {par}",
        "Vdn dn 0 0", "Vgn gn 0 0", "Vsn sn 0 0", "Vbn bn 0 0", "Vdp dp 0 0", "Vgp gp 0 0", "Vsp sp 0 0", "Vbp bp 0 0",
        ".control", "listing expand > expand.txt", "op", ".endc", ".end"]) + "\n")
    ngspice(work, "one.spice")
    found = [m for m in map(MOS.match, (work / "expand.txt").read_text().splitlines()) if m]
    if len(found) != 1:
        sys.exit(f"sram_char: class {k} ({dev} {par}) expands to {len(found)} MOSFETs")
    m = found[0]
    return k, (m[1][len("m.x1."):], m.groups()[1:5], m[6][len("x1"):], " ".join(m[7].split()).replace("= ", "="))


def resolve(root: Path, corner: str, classes: dict[tuple[str, str], int], jobs: int) -> dict[int, tuple]:
    tasks = [(root / f"models_{corner}" / f"c{k}", CORNERS[corner][0], dev, par, k) for (dev, par), k in classes.items()]
    with ThreadPoolExecutor(jobs) as ex:
        return dict(ex.map(resolve_class, tasks))


def mos_line(name: str, nets: tuple[str, ...], dev: str, k: int, info: tuple) -> str:
    """The MOSFET of class k on `nets` (the four nets of the subcircuit call), on the model card that ngspice
    builds for the class instance X<k> of the deck."""
    _, nodes, model, par = info
    port = dict(zip(BIAS(dev).split(), nets))
    return f"{name} {' '.join(port[x] for x in nodes)} x{k}{model} {par}"


def flatten(root: Path, corner: str, netlist: str, classes: dict[tuple[str, str], int], info: dict[int, tuple]) -> int:
    """Write root/sram_flat_<corner>.spice: subcircuit calls of PDK devices become MOSFET lines on shared model cards."""
    out, n = [], 0
    for ln in netlist.splitlines():
        m = DEVICE.match(ln)
        if m:
            k = classes[(m[6], " ".join(m[7].lower().split()))]
            ln = mos_line("M" + m[1], m.groups()[1:5], m[6], k, info[k])
            n += 1
        out.append(ln)
    (root / f"sram_flat_{corner}.spice").write_text("\n".join(out) + "\n")
    return n


def providers(classes: dict[tuple[str, str], int], nets=lambda dev: "0 0 0 0") -> list[str]:
    """One PDK instance per class: ngspice builds the model card of the class from it."""
    return [f"X{k} {nets(dev)} {dev} {par}" for (dev, par), k in classes.items()]


def check_models(root: Path, corner: str, classes: dict[tuple[str, str], int], info: dict[int, tuple]) -> dict:
    """Drain current of every class at full gate drive: PDK subcircuit against the flattened line."""
    model, vdd, temp = CORNERS[corner]
    work = root / f"models_{corner}"
    lines = ["* every device class: PDK subcircuit and flattened line", f'.lib "{LIB}" {model}', f".temp {temp}"]
    lines += providers(classes, BIAS)
    lines += [mos_line(f"M{k}", tuple(BIAS(dev).split()), dev, k, info[k]) for (dev, _), k in classes.items()]
    lines += [f"Vdn dn 0 {vdd}", f"Vgn gn 0 {vdd}", "Vsn sn 0 0", "Vbn bn 0 0",
              "Vdp dp 0 0", "Vgp gp 0 0", f"Vsp sp 0 {vdd}", f"Vbp bp 0 {vdd}", ".control", "op"]
    lines += [f"print @m.x{k}.{info[k][0]}[id] @m{k}[id]" for k in sorted(info)]
    (work / "check.spice").write_text("\n".join(lines + [".endc", ".end"]) + "\n")
    log = ngspice(work, "check.spice")
    ref = {int(m[1]): float(m[2]) for m in re.finditer(r"^@m\.x(\d+)\.\S+\[id\] = (\S+)", log, re.M)}
    got = {int(m[1]): float(m[2]) for m in re.finditer(r"^@m(\d+)\[id\] = (\S+)", log, re.M)}
    if not (set(ref) == set(got) == set(classes.values())):
        sys.exit(f"sram_char: {corner}: {len(classes)} classes, {len(ref)} PDK currents, {len(got)} flattened currents")
    worst = max(abs(got[k] - ref[k]) / abs(ref[k]) for k in ref)
    if worst > 1e-9 or min(abs(v) for v in ref.values()) < 1e-9:
        sys.exit(f"sram_char: {corner}: flattened devices differ from the PDK (worst relative current error {worst:.2e})")
    return dict(corner=corner, classes=len(classes), worst_rel_err=worst, min_id=min(abs(v) for v in ref.values()))


def pwl(levels: list[tuple[float, int]], first: int, vdd: float) -> str:
    """PWL source text: `first` until the first change, then each (time, level) with a SLEW ramp."""
    pts, cur = [(0.0, first)], first
    for t, lv in levels:
        if lv != cur:
            pts += [(t, cur), (t + SLEW, lv)]
            cur = lv
    return "pwl(" + " ".join(f"{t:.6e} {lv * vdd:.4f}" for t, lv in pts) + ")"


def edge(period: float, k: int) -> float:
    """Start of the rising clock edge of active cycle k."""
    return T_FIRST + (IDLE + k) * period


def deck(corner: str, period: float, ports: list[str], classes: dict[tuple[str, str], int], load: float = LOAD) -> str:
    model, vdd, temp = CORNERS[corner]
    change = lambda k: edge(period, k) - period / 2  # inputs change in the middle of the low phase
    n = len(CYCLES)
    csb = [(change(0), 0), (change(n), 1)]
    web = [(change(k), 0 if we else 1) for k, (we, _, _) in enumerate(CYCLES)] + [(change(n), 1)]
    din = [(change(k), d) for k, (_, d, _) in enumerate(CYCLES) if d is not None]
    row = [(change(k), 1 if a == ADDR_B else 0) for k, (_, _, a) in enumerate(CYCLES)]
    net = {}
    for p in ports:
        m = re.match(r"(\w+)\[(\d+)\]", p)
        if p in ("vccd1",):
            net[p] = "vdd"
        elif p == "vssd1":
            net[p] = "0"
        elif p in ("csb0", "web0"):
            net[p] = p[:-1]
        elif p == "clk0":
            net[p] = "clk"
        elif p in ("csb1",):
            net[p] = "vdd"
        elif p == "clk1":
            net[p] = "0"
        elif m and m[1] == "din0":
            net[p] = "din"
        elif m and m[1] == "addr0":
            net[p] = "0" if m[2] == "0" else "arow"
        elif m and m[1] == "addr1":
            net[p] = "0"
        elif m and m[1] == "wmask0":
            net[p] = "vdd"
        elif m and m[1] == "dout0":
            net[p] = f"q{m[2]}"
        elif m and m[1] == "dout1":
            net[p] = f"r{m[2]}"
        else:
            sys.exit(f"sram_char: unknown port {p}")
    tstop = edge(period, n) + period
    lines = [
        f"* read access of {MACRO_NAME}: corner {corner}, {vdd} V, {temp} C, period {period * 1e9:g} ns",
        f'.lib "{LIB}" {model}', f".temp {temp}", *providers(classes), f".include ../sram_flat_{corner}.spice",
        f"Vdd vdd 0 pwl(0 0 1n {vdd})",
        f"Vclk clk 0 pulse(0 {vdd} {T_FIRST:.6e} {SLEW:.3e} {SLEW:.3e} {period / 2 - SLEW:.6e} {period:.6e})",
        f"Vcsb csb 0 {pwl(csb, 1, vdd)}", f"Vweb web 0 {pwl(web, 1, vdd)}",
        f"Vdin din 0 {pwl(din, 1, vdd)}", f"Varow arow 0 {pwl(row, 0, vdd)}",
        "Xsram " + " ".join(net[p] for p in ports) + f" {MACRO_NAME}",
    ]
    lines += [f"Cq{i} q{i} 0 {load:.3e}" for i in range(32)]
    lines += [".option reltol=1e-3 abstol=1e-12 vntol=1e-5 method=gear",
              ".control", "set wr_singlescale", "set wr_vecnames",
              "save " + " ".join(f"v({p})" for p in PROBES),  # only these vectors are kept in memory
              f"tran 10p {tstop:.6e} 0 {TMAX:.3e} uic",
              "wrdata waves.txt " + " ".join(f"v({p})" for p in PROBES), ".endc", ".end"]
    return "\n".join(lines) + "\n"


def crossing(t: list[float], v: list[float], level: float, rising: bool, t0: float, t1: float):
    """First time in [t0, t1] at which v crosses `level` in the given direction (linear interpolation)."""
    for i in range(1, len(t)):
        if t[i] < t0:
            continue
        if t[i - 1] > t1:
            break
        a, b = v[i - 1], v[i]
        if (a < level <= b) if rising else (a > level >= b):
            return t[i - 1] + (level - a) / (b - a) * (t[i] - t[i - 1])
    return None


def value_at(t: list[float], v: list[float], when: float) -> float:
    for i in range(1, len(t)):
        if t[i] >= when:
            return v[i - 1] + (when - t[i - 1]) / (t[i] - t[i - 1]) * (v[i] - v[i - 1])
    return v[-1]


def measure(work: Path, corner: str, period: float, load: float = LOAD) -> dict:
    _, vdd, temp = CORNERS[corner]
    rows = [ln.split() for ln in (work / "waves.txt").read_text().splitlines()]
    names = [n.lower() for n in rows[0]]
    data = [[float(x) for x in r] for r in rows[1:] if len(r) == len(names)]
    col = {n: [r[i] for r in data] for i, n in enumerate(names)}
    t = col["time"]
    sig = lambda p: col[f"v({p})"]
    half = vdd / 2
    res = dict(corner=corner, vdd=vdd, temp_c=temp, period_ns=period * 1e9, load_ff=round(load * 1e15, 4), slew_ns=SLEW * 1e9)
    ok = True
    delays = {0: [], 1: []}
    settle = []  # rising output at 90 % of VDD
    for k, want in READS.items():
        t_clk = crossing(t, sig("clk"), half, True, edge(period, k) - SLEW, edge(period, k) + 2 * SLEW)
        end = edge(period, k + 1)
        got = value_at(t, sig("q0"), end - 0.1e-9)
        ok &= (got > 0.9 * vdd) if want else (got < 0.1 * vdd)
        wl = sig("xsram.xbank0.wl_0_0" if CYCLES[k][2] == ADDR_A else "xsram.xbank0.wl_0_127")
        ok &= max(v for tt, v in zip(t, wl) if t_clk <= tt <= end) > 0.8 * vdd  # the address selects the kept row
        if k == min(READS):
            continue  # the output before the first read is unknown
        tq = crossing(t, sig("q0"), half, bool(want), t_clk, end)
        if tq is None:
            ok = False
        else:
            delays[want].append(tq - t_clk)
            if want:
                t90 = crossing(t, sig("q0"), 0.9 * vdd, True, t_clk, end)
                settle.append(t90 - t_clk if t90 is not None else None)
    t3 = crossing(t, sig("clk"), half, True, edge(period, 3) - SLEW, edge(period, 3) + 2 * SLEW)
    fall = t3 + period / 2  # the falling clock edge of the read of word 0x00
    for name, probe in (("wl_after_fall_ns", "xsram.xbank0.wl_0_0"), ("s_en_after_fall_ns", "xsram.s_en0")):
        tx = crossing(t, sig(probe), half, True, fall, edge(period, 4))
        res[name] = round((tx - fall) * 1e9, 3) if tx is not None else ""
    worst = max([d for v in delays.values() for d in v], default=None)
    res["clk_to_q_ns"] = round(worst * 1e9, 3) if worst is not None else ""
    res["q_after_fall_ns"] = round((worst - period / 2) * 1e9, 3) if worst is not None else ""
    res["q_90pct_after_fall_ns"] = round((settle[0] - period / 2) * 1e9, 3) if settle and settle[0] is not None else ""
    res["q_low_after_rise_ns"] = round(max(delays[0]) * 1e9, 3) if delays[0] else ""
    # how long the 1 of the previous read is held after the next rising edge (output still above 90 % of VDD)
    t4 = crossing(t, sig("clk"), half, True, edge(period, 4) - SLEW, edge(period, 4) + 2 * SLEW)
    th = crossing(t, sig("q0"), 0.9 * vdd, False, t4, edge(period, 5))
    res["q_held_after_rise_ns"] = round((th - t4) * 1e9, 3) if th is not None else ""
    # 10-90 % transition times (the slew thresholds of the macro's Liberty file): the rising output of the
    # read of a 1, and the falling output when that 1 is cleared after the next rising edge
    r10 = crossing(t, sig("q0"), 0.1 * vdd, True, t3, edge(period, 4))
    r90 = crossing(t, sig("q0"), 0.9 * vdd, True, t3, edge(period, 4))
    f10 = crossing(t, sig("q0"), 0.1 * vdd, False, t4, edge(period, 5))
    res["q_rise_1090_ns"] = round((r90 - r10) * 1e9, 3) if None not in (r10, r90) else ""
    res["q_fall_1090_ns"] = round((f10 - th) * 1e9, 3) if None not in (f10, th) else ""
    res["reads_correct"] = int(ok)
    return res


def run_dir(root: Path, corner: str, period: float, load: float) -> Path:
    """Run directory; the default load keeps the name of the first runs."""
    name = f"{corner}_{period * 1e9:g}ns"
    return root / (name if abs(load - LOAD) < 1e-18 else f"{name}_{load * 1e15:g}fF")


def run(task) -> dict:
    root, corner, period, load, ports, classes = task
    work = run_dir(root, corner, period, load)
    work.mkdir(parents=True, exist_ok=True)
    (work / "tb.spice").write_text(deck(corner, period, ports, classes, load))
    (work / ".spiceinit").write_text(SPICEINIT)
    (work / "waves.txt").unlink(missing_ok=True)
    t0 = time.time()
    with open(work / "ngspice.log", "w") as log:
        rc = subprocess.run(["ngspice", "-b", "tb.spice"], cwd=work, stdout=log, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL).returncode
    if rc or not (work / "waves.txt").exists():
        return dict(corner=corner, period_ns=period * 1e9, load_ff=round(load * 1e15, 4), reads_correct=0, error=f"ngspice exit {rc}")
    res = measure(work, corner, period, load)
    res["sim_minutes"] = round((time.time() - t0) / 60, 1)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--runs", default="tt:20,ss:20,ff:20,ss:10", help="corner:period in ns, comma separated")
    ap.add_argument("--loads", default="20", help="output loads in fF, comma separated; every run is repeated for each")
    ap.add_argument("--csv", default="sram_char.csv", help="name of the result file inside the output directory")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--measure-only", action="store_true", help="re-read waves.txt of earlier runs")
    ap.add_argument("--must-pass", default="tt:20,ss:20,ff:20", help="runs whose reads must be correct")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    text, ports, counts = trimmed_netlist()
    (a.out / "sram_trim.spice").write_text(text)
    print(f"array: {counts['kept']} cells kept, {counts['removed']} removed")
    tasks = []
    for item in a.runs.split(","):
        corner, _, ns = item.partition(":")
        tasks += [(a.out, corner, float(ns) * 1e-9, float(ld) * 1e-15, ports) for ld in a.loads.split(",")]
    if not a.measure_only:
        classes = classes_of(text)
        for corner in sorted({t[1] for t in tasks}):
            info = resolve(a.out, corner, classes, a.jobs)
            n = flatten(a.out, corner, text, classes, info)
            print(check_models(a.out, corner, classes, info), f"{n} device lines rewritten")
        tasks = [t + (classes,) for t in tasks]
    if a.measure_only:
        rows = [measure(run_dir(root, c, p, ld), c, p, ld) for root, c, p, ld, *_ in tasks]
    else:
        with ThreadPoolExecutor(a.jobs) as ex:
            rows = list(ex.map(run, tasks))
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(a.out / a.csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, keys, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    need = set(a.must_pass.split(","))
    if any(not r.get("reads_correct") for r in rows if f"{r['corner']}:{r['period_ns']:g}" in need):
        sys.exit("sram_char: a run failed or returned wrong data")


if __name__ == "__main__":
    main()
