#!/usr/bin/env python3
"""Copies a gtkwave save file, adding a window size, a start time and a zoom level.

python tools/demo/gtkw_zoom.py <cocotb log> <in.gtkw> <out.gtkw>                      whole simulation in the window
python tools/demo/gtkw_zoom.py <cocotb log> <in.gtkw> <out.gtkw> --at-us T [--cycles N]   N clock cycles (default 16) from T us
The simulated time is read from the cocotb summary line of the log; the dump is in ps and the clock period is 40 ns."""
import argparse
import math
import re

WIDTH, HEIGHT = 1900, 1000
WAVE_PX = WIDTH - 890          # measured: the tree and the name column take about 890 px
REF_ZOOM, REF_NS_PER_PX = -31.0, 10800.0   # measured on this gtkwave build; one zoom step is a factor of two
PERIOD_NS = 40.0

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--at-us", type=float)
    ap.add_argument("--cycles", type=int, default=16)
    a = ap.parse_args()
    if a.at_us is None:
        found = re.findall(r"TESTS=\d+ PASS=\d+ FAIL=\d+ SKIP=\d+\s+([\d.]+)", open(a.log, encoding="utf-8", errors="replace").read())
        span_ns, start_ps = (float(found[-1]) if found else 6227680.0) * 1.05, 0
    else:
        span_ns, start_ps = a.cycles * PERIOD_NS, int(round(a.at_us * 1e6))
    zoom = REF_ZOOM + math.log2(REF_NS_PER_PX * WAVE_PX / max(span_ns, 1.0))
    head = "[timestart] 0\n"
    text = open(a.src, encoding="utf-8").read()
    if head not in text:
        raise SystemExit(f"{a.src}: no [timestart] line")
    new = "[timestart] %d\n[size] %d %d\n*%.6f %d%s\n" % (start_ps, WIDTH, HEIGHT, zoom, start_ps, " -1" * 26)
    with open(a.dst, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text.replace(head, new, 1))
