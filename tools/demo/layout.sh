#!/usr/bin/env bash
# Demo: layout views.   bash tools/demo/layout.sh <p4_ll8|p5_m3|p6_l2> [klayout|openroad]       (default klayout)
#   klayout : final GDS with the sky130 layer properties and the named views "whole die", "SRAM macro",
#             "datapath row", "power grid" (Bookmarks menu).
#   openroad: openroad -gui on the final ODB, cells coloured by module (labels from flow/librelane/module_map.sh, run here
#             if missing).  Needs DISPLAY (WSLg: DISPLAY=:0).   Set VERIFY=1 to open, save a screenshot and quit.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source tools/env.sh
tag="${1:?usage: layout.sh <p4_ll8|p5_m3|p6_l2> [klayout|openroad]}"; tool="${2:-klayout}"
case "$tag" in p4_ll8) d=triad_bisr_top ;; p5_m3) d=triad_multi_top ;; p6_l2) d=triad_life_top ;; *) echo "unknown run $tag"; exit 2 ;; esac
run="flow/librelane/$d/runs/$tag"; export DISPLAY="${DISPLAY:-:0}"
case "$tool" in
  klayout)
    lyp=$(ls "$PDK_ROOT"/sky130A/libs.tech/klayout/tech/sky130A.lyp 2>/dev/null | head -1)
    export GDS="$PWD/$run/final/gds/$d.gds" LYP="$lyp"; args=()
    if [ -n "${VERIFY:-}" ]; then
      SHOT="$PWD/build/export/demo/$tag/klayout_gui.png" timeout 120 klayout -rm tools/demo/layout_view.py </dev/null; echo "klayout exit $?"
    else
      klayout -rm tools/demo/layout_view.py </dev/null &
      echo "klayout started (pid $!), use the Bookmarks menu"
    fi ;;
  openroad)
    [ -f "build/export/demo/$tag/labels.tsv" ] || bash flow/librelane/module_map.sh "$d" "$tag" > /dev/null
    export ODB="$PWD/$run/final/odb/$d.odb" LABELS="$PWD/build/export/demo/$tag/labels.tsv"
    if [ -n "${VERIFY:-}" ]; then
      timeout 60 openroad -no_splash -gui tools/demo/layout_or.tcl </dev/null > "build/export/demo/$tag/openroad_gui.log" 2>&1 &
      pid=$!; sleep 25; if kill -0 $pid 2>/dev/null; then echo "openroad GUI alive after 25 s (pid $pid)"; import -display "$DISPLAY" -window root "build/export/demo/$tag/openroad_gui.png" 2>/dev/null || true; kill $pid; else echo "openroad GUI exited"; fi
      tail -3 "build/export/demo/$tag/openroad_gui.log"
    else
      openroad -no_splash -gui tools/demo/layout_or.tcl </dev/null &
      echo "openroad started (pid $!)"
    fi ;;
  *) echo "tool: klayout|openroad"; exit 2 ;;
esac
