#!/usr/bin/env python3
"""Copies a gtkwave save file, adding a window size and a zoom level that shows the whole simulation.
python tools/demo/gtkw_zoom.py <cocotb log> <in.gtkw> <out.gtkw>   (the simulated time is read from the cocotb summary line)"""
import math
import re
import sys

REF_NS, REF_ZOOM = 6227680.0, -31.0  # measured: zoom -31 shows a 6.23 ms dump on about 3/4 of a 1500 px window

if __name__ == "__main__":
    log, src, dst = sys.argv[1:4]
    found = re.findall(r"TESTS=\d+ PASS=\d+ FAIL=\d+ SKIP=\d+\s+([\d.]+)", open(log, encoding="utf-8", errors="replace").read())
    ns = float(found[-1]) if found else REF_NS
    zoom = REF_ZOOM - math.log2(max(ns, 1.0) / REF_NS)
    head = "[timestart] 0\n"
    text = open(src, encoding="utf-8").read()
    if head not in text:
        raise SystemExit(f"{src}: no [timestart] line")
    text = text.replace(head, head + "[size] 1500 900\n*%.6f 0%s\n" % (zoom, " -1" * 26), 1)
    with open(dst, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
