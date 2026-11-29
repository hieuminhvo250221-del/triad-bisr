"""Transparency table of TRIAD-L (invariant I1): the mass-regression vectors run on triad_life_top with the scrubber
never started give the same result and the same cycle count as on triad_bisr_top.

    # same vectors and shard count for both tops (tb/mass.sh writes sim_NN.txt per shard):
    export MASS_CFGS="4 2 1 20000;2 1 1 5000;3 4 1 5000;4 2 6 5000"
    MASS_TOP=triad_life_top MASS_RTL="<life rtl list>" MASS_DIR=build/mass_life/A_life MASS_OUT=build/mass_life/A_life/out bash tb/mass.sh 20000 5000 20261124 6
    MASS_DIR=build/mass_life/A_ref MASS_OUT=build/mass_life/A_ref/out bash tb/mass.sh 20000 5000 20261124 6
    python model/analysis/life_transparency.py build/mass_life/A_life build/mass_life/A_ref results/verification/rtl_life_transparency.csv

Columns: config,maps,cycles_life,cycles_ref,mismatches_life,identical (identical = every per-shard result file is
byte for byte the same for the two tops).
"""
import re
import sys
from pathlib import Path


def totals(d: Path):
    maps = mism = cyc = 0
    for f in sorted(d.glob("sim_*.txt")):
        m = re.search(r"maps (\d+) mismatches (\d+) cycles (\d+)", f.read_text())
        maps += int(m[1])
        mism += int(m[2])
        cyc += int(m[3])
    return maps, mism, cyc


def main() -> None:
    life, ref, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    rows = ["config,maps,cycles_life,cycles_ref,mismatches_life,identical"]
    for d in sorted(p for p in life.iterdir() if p.is_dir() and list(p.glob("sim_*.txt"))):
        r = ref / d.name
        ml, xl, cl = totals(d)
        mr, _, cr = totals(r)
        same = all((r / f.name).is_file() and f.read_bytes() == (r / f.name).read_bytes() for f in d.glob("sim_*.txt"))
        rows.append(f"{d.name},{ml},{cl},{cr},{xl},{int(same and ml == mr)}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
