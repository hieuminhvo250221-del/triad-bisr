#!/usr/bin/env python3
"""Annotated waveform of a BIST run: renders the controller state (by name), fault reports and the writes of the repair
configuration from an FST/VCD dump of tools/demo/die.sh --waves.   python tools/demo/wave_png.py <dump.fst|vcd> <out.png>"""
import re
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
STATES = {int(v, 16): n for v, n in (ln.split() for ln in (ROOT / "tools/demo/bisr_state.filter").read_text().splitlines())}
WANT = {"top_tb.dut.u_ctrl.state": "state", "top_tb.dut.u_march.f_valid": "f_valid", "top_tb.dut.u_ctrl.steer_we": "steer_we",
        "top_tb.dut.u_ctrl.spare_we": "spare_we", "top_tb.bist_done": "done", "top_tb.bist_start": "start", "top_tb.clk": "clk"}


def load(path: Path):
    vcd = path
    if path.suffix == ".fst":
        vcd = path.with_suffix(".vcd")
        subprocess.run(["fst2vcd", str(path), "-o", str(vcd)], check=True)
    ids, scope, series = {}, [], {}
    t = 0
    with open(vcd) as fh:
        for ln in fh:
            if ln.startswith("$scope"):
                scope.append(ln.split()[2])
            elif ln.startswith("$upscope"):
                scope.pop()
            elif ln.startswith("$var"):
                p = ln.split()
                full = ".".join(scope + [p[4]])
                if full in WANT:
                    ids[p[3]] = WANT[full]
                    series[WANT[full]] = []
            elif ln.startswith("#"):
                t = int(ln[1:])
            elif ln and ln[0] in "01xz" and ln[1:].strip() in ids:
                series[ids[ln[1:].strip()]].append((t, 1 if ln[0] == "1" else 0))
            elif ln.startswith("b"):
                v, i = ln[1:].split()
                if i in ids and "x" not in v and "z" not in v:
                    series[ids[i]].append((t, int(v, 2)))
    return series


def main() -> None:
    s = load(Path(sys.argv[1]))
    ns = 1e-3  # ps -> ns
    tend = max(t for v in s.values() for t, _ in v)
    fig, ax = plt.subplots(5, 1, figsize=(12, 7), sharex=True, gridspec_kw={"height_ratios": [3, 1, 1, 1, 1]})
    st = s["state"]
    ts = [t * ns / 1000 for t, _ in st] + [tend * ns / 1000]
    ax[0].step(ts[:-1], [v for _, v in st], where="post", color="#0f5c5a")
    ax[0].set_yticks(sorted(STATES)); ax[0].set_yticklabels([STATES[k] for k in sorted(STATES)], fontsize=7)
    ax[0].set_ylabel("bisr_ctrl state")
    seen = set()
    for (t, v), nxt in zip(st, ts[1:] + [ts[-1]]):
        if v in (1, 7, 16, 14) and v not in seen:
            seen.add(v)
            ax[0].annotate({1: "pass 1 starts: March per partition", 7: "pass 2: steering table written", 16: "audit: the audit store is filled", 14: "pass 3: March through the repair"}[v],
                           (t * ns / 1000, v), xytext=(10, 8), textcoords="offset points", fontsize=8, arrowprops=dict(arrowstyle="->"))
    for a, key, lab in zip(ax[1:], ("f_valid", "steer_we", "spare_we", "done"), ("fault reports", "steer_we", "spare_we", "bist_done")):
        d = s.get(key, [])
        a.step([t * ns / 1000 for t, _ in d], [v for _, v in d], where="post", color="#9a5b00")
        a.set_ylabel(lab, rotation=0, ha="right", fontsize=8); a.set_yticks([0, 1])
    ax[-1].set_xlabel("time (microseconds); the whole BIST of the die, clock period 40 ns")
    fig.suptitle("BIST of one die: three passes and an audit of bisr_ctrl, fault reports, configuration writes")
    fig.tight_layout()
    fig.savefig(sys.argv[2], dpi=110)
    print(f"wrote {sys.argv[2]}; BIST lasts {tend * ns / 1000:.0f} us")


if __name__ == "__main__":
    main()
