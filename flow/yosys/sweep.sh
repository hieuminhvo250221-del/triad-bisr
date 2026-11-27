#!/usr/bin/env bash
# Synthesis sweep: PBITS x R grid through flow/yosys/synth.sh, collected into one CSV.
#   bash flow/yosys/sweep.sh [out.csv]
# Columns: pbits,r,module,area_um2,cells,ffs,instances  (see flow/yosys/area_csv.py; the TOTAL row is
# the whole hierarchy, i.e. the sum of area x instances over the module rows).
# REPARSE=1 skips the synthesis and only re-reads the reports already in build/yosys/.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../tools/env.sh"
out_csv="${1:-$TRIAD_BUILD/export/ppa/synth_sweep.csv}"
mkdir -p "$(dirname "$out_csv")"
echo "pbits,r,module,area_um2,cells,ffs,instances" > "$out_csv"
for pbits in 1 2 3 4; do
    for r in 1 2 4; do
        [ -n "${REPARSE:-}" ] || bash flow/yosys/synth.sh "$pbits" "$r" >/dev/null
        python3 flow/yosys/area_csv.py "$TRIAD_BUILD/yosys/a8d24p${pbits}r${r}/area.rpt" "$pbits,$r" >> "$out_csv"
        echo "done PBITS=$pbits R=$r"
    done
done
echo "wrote $out_csv"
