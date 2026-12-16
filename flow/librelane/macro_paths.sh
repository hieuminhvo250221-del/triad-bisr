#!/usr/bin/env bash
# Slack of the paths into and out of the SRAM macro, in every corner of a LibreLane run.
#   bash flow/librelane/macro_paths.sh <tag>
# Reads the final netlist, SDC and per-RC SPEF of the run directory (RUN_DIR, default
# $TRIAD_ROOT/build/*/runs/<tag> or flow/librelane/triad_bisr_top/runs/<tag>), the corner liberties of the
# pinned PDK and the macro liberty (typical corner only, used in every corner as in the flow itself).
# DESIGN (default triad_bisr_top), MACRO_CELLS (space separated instance names, default u_mem.g_real.u_sram) and
# MACRO_LIBS (space separated liberty file names, default the 256-word macro) parameterise it; with more than
# one cell the report has a "MACRO=<cell>" line before the groups of each macro.
# MACRO_PORT1=1 adds the paths of the macro's second port (addr1/csb1 setup and hold, dout1 launch) and restricts the
# write group to port 0; tools/sta_summaries.py then also writes macro_paths_port1.csv.
# MACRO_LIB_SPICE=<dir> reads the corner-specific macro liberty of that directory (flow/common/lib, read timing of dout0
# from circuit simulation) instead of MACRO_LIBS; OUT_NAME (default macro_path_groups.rpt) names the report.
# Writes build/export_p4/asic/<tag>/macro_path_groups.rpt (override: EXPORT_DIR) and then runs
# tools/sta_summaries.py there, which derives macro_paths.csv.
set -euo pipefail
tag="${1:?usage: macro_paths.sh <tag>}"
root="${TRIAD_ROOT:-$HOME/work/triad_bisr}"
cd "$root"
run="${RUN_DIR:-}"
if [ -z "$run" ]; then
  for c in build/*/runs/"$tag" "flow/librelane/${DESIGN:-triad_bisr_top}/runs/$tag"; do
    [ -d "$c" ] && { run="$c"; break; }
  done
fi
[ -d "$run" ] || { echo "macro_paths: no run directory for $tag (set RUN_DIR)" >&2; exit 1; }
pdk="${PDK_LIBRELANE:-$(ls -d "$HOME"/work/eda-tools/pdk-librelane/ciel/sky130/versions/*/sky130A 2>/dev/null | head -1)}"
[ -d "$pdk" ] || { echo "macro_paths: PDK root not found (set PDK_LIBRELANE)" >&2; exit 1; }
export RUN_DIR="$run" PDK_LIBRELANE="$pdk" DESIGN="${DESIGN:-triad_bisr_top}"
export MACRO_CELLS="${MACRO_CELLS:-u_mem.g_real.u_sram}"
export MACRO_LIBS="${MACRO_LIBS:-sky130_sram_1kbyte_1rw1r_32x256_8_TT_1p8V_25C.lib}"
out="${EXPORT_DIR:-build/export_p4/asic/$tag}"
[ -d "$out" ] || { echo "macro_paths: $out does not exist; run flow/librelane/export.sh first" >&2; exit 1; }

tcl="$(mktemp --suffix=.tcl)"
trap 'rm -f "$tcl"' EXIT
cat > "$tcl" <<'__TCL_END__'
set run $env(RUN_DIR)
set corner $env(CORNER)
set pv $env(PDK_LIBRELANE)
regexp {^(min|nom|max)_(.*)$} $corner -> rc pvt
set libmap {ss_100C_1v60 sky130_fd_sc_hd__ss_100C_1v60.lib tt_025C_1v80 sky130_fd_sc_hd__tt_025C_1v80.lib ff_n40C_1v95 sky130_fd_sc_hd__ff_n40C_1v95.lib}
read_liberty "$pv/libs.ref/sky130_fd_sc_hd/lib/[dict get $libmap $pvt]"
if { [info exists ::env(MACRO_LIB_SPICE)] } {
    # corner-specific macro liberty with the simulated read timing (flow/common/sram_lib_spice.py)
    set tagmap {ss_100C_1v60 SS_1p6V_100C tt_025C_1v80 TT_1p8V_25C ff_n40C_1v95 FF_1p95V_n40C}
    read_liberty "$::env(MACRO_LIB_SPICE)/sky130_sram_1kbyte_1rw1r_32x256_8_[dict get $tagmap $pvt]_spice.lib"
} else {
    foreach l $env(MACRO_LIBS) { read_liberty "$pv/libs.ref/sky130_sram_macros/lib/$l" }
}
set top $env(DESIGN)
read_verilog "$run/final/nl/$top.nl.v"
link_design $top
read_sdc "$run/final/sdc/$top.sdc"
read_spef [lindex [glob "$run/*-openroad-rcx/$rc/$top.$rc.spef"] 0]
puts "CORNER=$corner"
foreach cell $env(MACRO_CELLS) {
    if { [llength $env(MACRO_CELLS)] > 1 } { puts "MACRO=$cell" }
    set ins [get_pins -of_objects [get_cells $cell] -filter {direction == input}]
    if { [info exists ::env(MACRO_PORT1)] && $::env(MACRO_PORT1) == 1 } {
        set ins [get_pins [list $cell/din0* $cell/addr0* $cell/csb0 $cell/web0 $cell/wmask0*]]
    }
    set outs [get_pins $cell/dout0*]
    puts "=== WRITE_GROUP_MAX ==="
    report_checks -path_delay max -to $ins
    puts "=== READ_GROUP_MAX ==="
    report_checks -path_delay max -from $outs
    puts "=== WRITE_GROUP_MIN ==="
    report_checks -path_delay min -to $ins
    puts "=== READ_GROUP_MIN ==="
    report_checks -path_delay min -from $outs
    if { [info exists ::env(MACRO_PORT1)] && $::env(MACRO_PORT1) == 1 } {
        # port 1 (read only, clocked on the same clock): its address/chip-select pins and dout1
        set ins1 [get_pins [list $cell/addr1* $cell/csb1]]
        set outs1 [get_pins $cell/dout1*]
        puts "=== P1_ADDR_SETUP ==="
        report_checks -path_delay max -to $ins1
        puts "=== P1_READ_SETUP ==="
        report_checks -path_delay max -from $outs1
        puts "=== P1_ADDR_HOLD ==="
        report_checks -path_delay min -to $ins1
        puts "=== P1_READ_HOLD ==="
        report_checks -path_delay min -from $outs1
    }
}
__TCL_END__

rpt="$out/${OUT_NAME:-macro_path_groups.rpt}"
: > "$rpt"
for c in max_ss_100C_1v60 nom_ss_100C_1v60 min_ss_100C_1v60 max_tt_025C_1v80 nom_tt_025C_1v80 \
         min_tt_025C_1v80 max_ff_n40C_1v95 nom_ff_n40C_1v95 min_ff_n40C_1v95; do
  echo "=================== $c ===================" >> "$rpt"
  CORNER="$c" sta -no_init -exit "$tcl" >> "$rpt" 2>&1 </dev/null
done
[ "${OUT_NAME:-macro_path_groups.rpt}" = macro_path_groups.rpt ] && python3 tools/sta_summaries.py "$out" || true
