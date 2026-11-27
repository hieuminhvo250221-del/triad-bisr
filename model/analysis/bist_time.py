"""BIST time in clock cycles, measured on the RTL (tb/bist_time.sh).

    python model/analysis/bist_time.py patch tb/verilator/mass_main.cpp build/bist_time/x/mass_main.cpp
    python model/analysis/bist_time.py clean --pbits 4 > vec.txt
    python model/analysis/bist_time.py report build/bist_time build/export/verification/bist_time.csv

`patch` copies the harness of the mass regression and makes it write one line per fault map to the
file named by a third argument:  nf repairable bist_cycles.  bist_cycles counts the clock periods
from the one in which bist_start is sampled until bist_done is high.  The same five edits apply to
the harness of every commit that has it; each must match exactly once.
`clean` prints the vector line of a fault-free memory (format of rtl_mass_vectors.py).
`report` collects build/bist_time/<rtl>/<config>/{meta.json,trace.txt,sim.txt} into one CSV: the time
of the fault-free memory, and the shortest and longest time over the random maps that have faults,
separately for repairable and unrepairable ones.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

EDITS = [
    (r'''    std::ifstream in(argv[1]);
''', r'''    std::ifstream in(argv[1]);
    std::FILE* trace = argc > 3 ? std::fopen(argv[3], "w") : nullptr;
'''),
    (r'''        top->bist_start = 1; tick();
''', r'''        const uint64_t bist_t0 = cycles;
        top->bist_start = 1; tick();
'''),
    (r'''        tick();

        std::string why;
''', r'''        const uint64_t bist_cycles = cycles - bist_t0;
        tick();

        std::string why;
'''),
    (r'''        ++maps;
''', r'''        ++maps;
        if (trace) std::fprintf(trace, "%ld %ld %llu\n", nf, rep, (unsigned long long)bist_cycles);
'''),
    (r'''    top->final();
''', r'''    if (trace) std::fclose(trace);
    top->final();
'''),
]


def patch(a) -> None:
    src = a.src.read_text(encoding="utf-8").replace("\r\n", "\n")
    for old, new in EDITS:
        if src.count(old) != 1:
            sys.exit(f"bist_time patch: {src.count(old)} matches in {a.src} for:\n{old}")
        src = src.replace(old, new)
    a.dst.parent.mkdir(parents=True, exist_ok=True)
    a.dst.write_text(src, encoding="utf-8", newline="\n")


def clean(a) -> None:
    # reset K nf | repairable ecc nsp | {c0 c1}*P | necc
    print(" ".join(["1", "0", "0", "1", "0", "0"] + ["-1", "-1"] * (1 << a.pbits) + ["0"]))


def report(a) -> None:
    rows = []
    for meta_file in sorted(a.build.glob("*/*/meta.json")):
        d = meta_file.parent
        meta = json.loads(meta_file.read_text())
        m = re.search(r"maps (\d+) mismatches (\d+) cycles (\d+)", (d / "sim.txt").read_text())
        if not m:
            sys.exit(f"bist_time report: no summary line in {d}/sim.txt")
        trace = [tuple(int(x) for x in ln.split()) for ln in (d / "trace.txt").read_text().splitlines() if ln.strip()]
        if len(trace) != meta["maps"] + 1 or int(m[1]) != len(trace):
            sys.exit(f"bist_time report: {d}: {len(trace)} trace lines, {m[1]} simulated, {meta['maps']} + 1 expected")
        nf0, rep0, clean_cycles = trace[0]
        if nf0 != 0 or rep0 != 1:
            sys.exit(f"bist_time report: {d}: the first map is not the fault-free one")
        if any(c != clean_cycles for nf, _, c in trace[1:] if nf == 0):
            sys.exit(f"bist_time report: {d}: two fault-free maps took different times")
        rep = [c for nf, r, c in trace[1:] if r and nf]
        unrep = [c for _, r, c in trace[1:] if not r]
        lo = lambda v: min(v) if v else ""
        hi = lambda v: max(v) if v else ""
        rows.append(dict(**meta, clean_cycles=clean_cycles, mismatches=int(m[2]),
                         faulty_repairable=len(rep), rep_min_cycles=lo(rep), rep_max_cycles=hi(rep),
                         unrepairable=len(unrep), unrep_min_cycles=lo(unrep), unrep_max_cycles=hi(unrep)))
    if not rows:
        sys.exit(f"bist_time report: nothing under {a.build}")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)
    if any(r["mismatches"] for r in rows):
        sys.exit("bist_time report: RTL and golden model disagree")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("patch")
    p.add_argument("src", type=Path)
    p.add_argument("dst", type=Path)
    p.set_defaults(fn=patch)
    c = sub.add_parser("clean")
    c.add_argument("--pbits", type=int, required=True)
    c.set_defaults(fn=clean)
    r = sub.add_parser("report")
    r.add_argument("build", type=Path)
    r.add_argument("out", type=Path)
    r.set_defaults(fn=report)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
