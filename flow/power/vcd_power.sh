#!/usr/bin/env bash
# Vector-based power of a routed LibreLane netlist of triad_bisr_top (inside WSL, from the mirror):
#   bash flow/power/vcd_power.sh <tag> [windows, default "bist active idle"]
# Per window: functional gate-level simulation (Icarus, tb/gls_power_tb.v, tb/test_gls_power.py) writes a
# value change dump of every net of the netlist; OpenSTA reads it (read_vcd) on the final netlist with
# the extracted parasitics and reports power for the typical and the slowest sign-off corner.
# Zero-delay simulation: glitches are not in the activity.  The macro is a black box whose power comes
# from its (analytical, typical-corner) Liberty file.
#   RUN_DIR    run directory (default flow/librelane/triad_bisr_top/runs/<tag>)
#   POWER_OUT  reports (default build/export/power/<tag>);  scratch in build/power/<tag> (dumps are deleted)
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../tools/env.sh"
tag="${1:?usage: flow/power/vcd_power.sh <tag> [windows]}"
windows="${2:-bist active idle}"
run="${RUN_DIR:-$TRIAD_ROOT/flow/librelane/triad_bisr_top/runs/$tag}"
out="${POWER_OUT:-$TRIAD_BUILD/export/power/$tag}"
work="$TRIAD_BUILD/power/$tag"
pdk="$LIBRELANE_PDK_ROOT/ciel/sky130/versions/8afc8346a57fe1ab7934ba5a6056ea8b43078e71/sky130A"
sc="$pdk/libs.ref/sky130_fd_sc_hd"
macro_lib="$pdk/libs.ref/sky130_sram_macros/lib/sky130_sram_1kbyte_1rw1r_32x256_8_TT_1p8V_25C.lib"
nl="$run/final/nl/triad_bisr_top.nl.v"
for f in "$nl" "$sc/verilog/sky130_fd_sc_hd.v" "$macro_lib" "$run/final/sdc/triad_bisr_top.sdc"; do
  [ -f "$f" ] || { echo "missing $f" >&2; exit 1; }
done
mkdir -p "$out" "$work/map"
# instance -> block of the flat netlist (the map of the layout figure, tools/demo/module_map.py)
ODB="$run/final/odb/triad_bisr_top.odb" OUT="$work/map/instances.tsv" openroad -no_splash -exit   "$TRIAD_ROOT/tools/demo/instdump.tcl" </dev/null > "$work/map/instdump.log" 2>&1
python3 "$TRIAD_ROOT/tools/demo/module_map.py" "$work/map/instances.tsv" "$work/map" "$tag" > "$work/map/map.log"

for w in $windows; do
  rm -rf "$work/$w"; mkdir -p "$work/$w"
  ( cd "$TRIAD_ROOT/tb" && PWR_WINDOW="$w" EXTRA_COMPILE_ARGS="-DFUNCTIONAL -I$sc/verilog" \
      make TOPLEVEL=gls_power_tb MODULE=test_gls_power SIM_BUILD="$work/$w" PLUSARGS="+vcd=$work/$w/raw.vcd" \
      SRC="$nl $sc/verilog/primitives.v $sc/verilog/sky130_fd_sc_hd.v gls_power_tb.v" \
      > "$work/$w/sim.log" 2>&1 </dev/null ) &
done
wait
for w in $windows; do
  grep -q "FAIL=0" "$work/$w/sim.log" && ! grep -q -E '<(failure|error)' "$work/$w/results.xml" \
    || { echo "simulation of window $w failed, see $work/$w/sim.log" >&2; tail -20 "$work/$w/sim.log" >&2; exit 1; }
  python3 "$TRIAD_ROOT/tools/power_vcd.py" shift "$work/$w/raw.vcd" "$work/$w/power.vcd"
  rm -f "$work/$w/raw.vcd"
  for corner in nom_tt_025C_1v80 max_ss_100C_1v60; do
    spef="$run/final/spef/${corner%%_*}/triad_bisr_top.${corner%%_*}.spef"
    lib="$sc/lib/sky130_fd_sc_hd__${corner#*_}.lib"
    cat > "$work/$w/$corner.tcl" <<EOF
read_liberty $lib
read_liberty $macro_lib
read_verilog $nl
link_design triad_bisr_top
read_sdc $run/final/sdc/triad_bisr_top.sdc
read_spef $spef
read_vcd -scope gls_power_tb/dut $work/$w/power.vcd
report_activity_annotation
report_power -digits 6
report_power -instances [get_cells *] -digits 6
EOF
    sta -no_init -exit "$work/$w/$corner.tcl" > "$work/${w}_$corner.rpt" 2>&1 </dev/null
    # the repository keeps the annotation counts and the table by group; the per-instance list stays in scratch
    grep -v "^Warning" "$work/${w}_$corner.rpt" | sed -n '/^Annotated/,/^ *Internal *Switching/p' | sed '$d' > "$out/${w}_$corner.rpt"
  done
  rm -f "$work/$w/power.vcd"
done
python3 "$TRIAD_ROOT/tools/power_vcd.py" report "$work" "$tag" "$out/power_vcd.csv" "$work/map/labels.tsv"
