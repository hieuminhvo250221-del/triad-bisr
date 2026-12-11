#!/usr/bin/env bash
# Demo: reopen the dump of the last tools/demo/die.sh ... --waves run in gtkwave at a given time, zoomed to single
# clock cycles (no new simulation).   bash tools/demo/wave_at.sh <time in us> [cycles shown, default 16]
#   e.g. 0, 2.62, 500.38, 2156.18, 3389.54, 3938.82, 4353.38, 4630.22, 6145.58, 6203.06 for the demo die with K = 1
#   (the first edges of the ten views in results/demo/timing/).
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source tools/env.sh
at="${1:?usage: wave_at.sh <time in us> [cycles]}"; n="${2:-16}"
out="$PWD/build/sim/demo"; fst=$(ls "$out"/*.fst 2>/dev/null | head -1)
[ -z "$fst" ] && { echo "no dump: run tools/demo/die.sh \"<faults>\" <K> --waves first"; exit 1; }
python tools/demo/gtkw_zoom.py "$out.log" tools/demo/die.gtkw "$out/die_at.gtkw" --at-us "$at" --cycles "$n" || exit 1
DISPLAY="${DISPLAY:-:0}" gtkwave "$fst" "$out/die_at.gtkw" </dev/null > "$out/gtkwave_at.log" 2>&1 &
echo "gtkwave started (pid $!) at $at us, $n clock cycles in view"
