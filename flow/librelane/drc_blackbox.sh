#!/usr/bin/env bash
# Magic DRC on the final LibreLane GDS with the OpenRAM macro kept as an abstract view
# (pre-verified hard IP): everything else (standard cells, routing, power grid) is checked
# at full detail.  Mirrors flow/openlane/drc_blackbox.sh for the LibreLane run layout.
#   flow/librelane/drc_blackbox.sh <tag>
# DESIGN (default triad_bisr_top), MACROS (space separated macro names, default the 256-word macro) and
# EXPORT_DIR (default $TRIAD_BUILD/export_p4/asic/<tag>) parameterise it.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../tools/env.sh"
tag="$1"
design="${DESIGN:-triad_bisr_top}"
macros="${MACROS:-sky130_sram_1kbyte_1rw1r_32x256_8}"
run="${RUN_DIR:-$TRIAD_ROOT/flow/librelane/$design/runs/$tag}"
out="${EXPORT_DIR:-$TRIAD_BUILD/export_p4/asic/$tag}"; mkdir -p "$out"

gds="$run/final/gds/$design.gds"
[ -f "$gds" ] || gds="$run/final/klayout_gds/$design.klayout.gds"
[ -f "$gds" ] || { echo "no final GDS in $run/final/{gds,klayout_gds}" >&2; exit 1; }

pdk_dir=$(echo "$LIBRELANE_PDK_ROOT"/ciel/sky130/versions/*/sky130A)
pdk_root=$(dirname "$pdk_dir")
loads=""; mag=""
for m in $macros; do
  mag="$pdk_dir/libs.ref/sky130_sram_macros/maglef/$m.mag"
  [ -f "$mag" ] || { echo "no maglef for $m" >&2; exit 1; }
  loads="$loads
load $mag"
done
rcfile="$pdk_dir/libs.tech/magic/sky130A.magicrc"
[ -f "$mag" ] && [ -f "$rcfile" ] || { echo "PDK maglef/magicrc missing under $pdk_dir" >&2; exit 1; }

cat > "$run/drc_blackbox.tcl" <<EOF
drc off$loads
gds noduplicates true
gds read $gds
load $design
select top cell
expand
drc style drc(full)
drc euclidean on
drc check
drc catchup
set res [drc listall why]
set total 0
foreach {rule boxes} \$res { incr total [llength \$boxes] }
set fh [open $out/drc_blackbox.rpt w]
puts \$fh "Magic DRC, final GDS, SRAM macro as abstract view"
puts \$fh "total: \$total"
foreach {rule boxes} \$res { puts \$fh "[llength \$boxes]  \$rule" }
close \$fh
puts "DRC_BLACKBOX_TOTAL \$total"
quit -noprompt
EOF
cd "$run"
docker run --rm \
    -v "$TRIAD_ROOT:$TRIAD_ROOT" \
    -v "$TRIAD_BUILD:$TRIAD_BUILD" \
    -v "$LIBRELANE_PDK_ROOT:$LIBRELANE_PDK_ROOT" \
    -e PDK_ROOT="$pdk_root" \
    "$LIBRELANE_IMAGE_OVERRIDE" \
    magic -dnull -noconsole -rcfile "$rcfile" "$run/drc_blackbox.tcl" </dev/null \
    > "$run/drc_blackbox.log" 2>&1 || true
grep -E 'DRC_BLACKBOX_TOTAL' "$run/drc_blackbox.log" || echo "DRC_BLACKBOX: no result, see $run/drc_blackbox.log"
head -12 "$out/drc_blackbox.rpt" 2>/dev/null
