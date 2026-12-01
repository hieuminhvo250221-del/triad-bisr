#!/usr/bin/env bash
# Images of the saved stages of a LibreLane run, rendered headless with KLayout from the per-step DEF files
# (OpenROAD's own save_image gives black images without a display in this version, so it is not used):
#   bash flow/librelane/stages.sh <triad_bisr_top|triad_multi_top|triad_life_top> <run tag>
# -> build/export/demo/<tag>/stage_{floorplan,pdn,place,cts,route}.png and stage_final.png (the final GDS).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source tools/env.sh
design="${1:?design}"; tag="${2:?run tag}"
run="flow/librelane/$design/runs/$tag"; out="$PWD/build/export/demo/$tag"; mkdir -p "$out"
pdk=$(ls -d ~/work/eda-tools/pdk-librelane/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd | head -1)
lefs="$pdk/techlef/sky130_fd_sc_hd__nom.tlef:$pdk/lef/sky130_fd_sc_hd.lef:$(ls $SRAM_MACRO_DIR/lef/sky130_sram_*.lef | grep -v sram_1rw1r_32_256 | tr '\n' ':')"
render() {  # name file [cells|pdn|route]
  SHOW="${3:-cells}" IN="$2" OUT="$out/$1.png" LEFS="$lefs" W="${W:-1600}" klayout -zz -r tools/demo/klayout_render.py </dev/null > "$out/$1.log" 2>&1 || true
  [ -s "$out/$1.png" ] && echo "$1.png" || { echo "FAILED $1 (see $out/$1.log)"; return 1; }
}
find_def() { ls "$run"/$1-*/*.def 2>/dev/null | head -1; }
render stage_floorplan "$(find_def 13)"
render stage_pdn "$(find_def 21)" pdn
render stage_place "$(find_def 28)"
render stage_cts "$(find_def 35)"
render stage_route "$(find_def 47)" route
render stage_final "$run/final/gds/$design.gds"
