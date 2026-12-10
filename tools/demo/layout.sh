#!/usr/bin/env bash
# Demo: layout views.   bash tools/demo/layout.sh <run tag: p10_c1|p10_m5c|p11_l1> [klayout|openroad]   (default klayout)
#   klayout : final GDS with the sky130 layer properties and the named views "whole die", "SRAM macro",
#             "datapath row", "power grid" (Bookmarks menu).
#   openroad: openroad -gui on the final ODB, cells coloured by module (labels from flow/librelane/module_map.sh, run here
#             if missing).  Needs DISPLAY (WSLg: DISPLAY=:0).   Set VERIFY=1 to open, save a screenshot and quit.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source tools/env.sh
tag="${1:?usage: layout.sh <p10_c1|p10_m5c|p11_l1> [klayout|openroad]}"; tool="${2:-klayout}"
d=""; for c in triad_bisr_top triad_multi_top triad_life_top; do [ -d "flow/librelane/$c/runs/$tag/final" ] && d=$c; done
[ -n "$d" ] || { echo "no finished run $tag under flow/librelane/*/runs (selected runs: $(echo $(cat results/asic/CURRENT results/asic/CURRENT_MULTI results/asic/CURRENT_LIFE)))"; exit 2; }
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
    stalog=$(ls "$run"/*-openroad-stapostpnr/max_ss_100C_1v60/sta.log 2>/dev/null | head -1)
    if [ -n "$stalog" ] && [ -f "$run/final/spef/max/$d.max.spef" ]; then
      export CORNER=max_ss_100C_1v60 SDC="$PWD/$run/final/sdc/$d.sdc" SPEF="$PWD/$run/final/spef/max/$d.max.spef"
      export LIBS="$(grep -o "at '[^']*[.]lib'" "$stalog" | cut -d"'" -f2 | xargs)"
    fi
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
