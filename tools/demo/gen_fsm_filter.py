#!/usr/bin/env python3
"""Writes the gtkwave translate filter of the bisr_ctrl state register (state names from the localparams of rtl/bisr_ctrl.v)
and, with --json, the same list for the website.   python tools/demo/gen_fsm_filter.py <rtl/bisr_ctrl.v> <out filter>"""
import re
import sys


def states(path: str) -> list[tuple[str, int]]:
    text = open(path, encoding="utf-8").read()
    m = re.search(r"localparam \[4:0\]\s*(IDLE\s*=.*?);", text, re.S)
    if not m:
        raise SystemExit("bisr_ctrl.v: state localparam not found")
    return [(n, int(v)) for n, v in re.findall(r"(\w+)\s*=\s*5'd(\d+)", m.group(1))]


if __name__ == "__main__":
    st = states(sys.argv[1])
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as fh:
        for n, v in st:
            for key in dict.fromkeys([f"{v:02X}", f"{v:02x}"]):
                fh.write(f"{key} {n}\n")
    print(f"{len(st)} states -> {sys.argv[2]}")
