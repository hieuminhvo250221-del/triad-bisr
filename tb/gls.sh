#!/usr/bin/env bash
# Gate-level simulation of a routed netlist: functional (no SDF), Icarus,
# sky130_fd_sc_hd cell models from the PDK and the fault-injectable macro model (sram_fault_model.v
# is added by tb/run.sh).  Usage:
#   bash tb/gls.sh <tag>                 # OpenLane 1 run (flow/openlane/.../runs/<tag>)
#   bash tb/gls.sh <tag> librelane       # LibreLane run   (flow/librelane/.../runs/<tag>)
#   bash tb/gls.sh <tag> librelane sdf   # one test case annotated with the max_ss SDF
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
tag="${1:?usage: tb/gls.sh <run tag> [librelane] [sdf]}"
flow="${2:-openlane}"
mode="${3:-functional}"
if [ "$flow" = "librelane" ]; then
    run="${RUN_DIR:-../flow/librelane/triad_bisr_top/runs/$tag}"
    nl="$run/final/nl/triad_bisr_top.nl.v"
    sc="${LIBRELANE_PDK_ROOT:?source tools/env.sh}/ciel/sky130/versions/8afc8346a57fe1ab7934ba5a6056ea8b43078e71/sky130A/libs.ref/sky130_fd_sc_hd/verilog"
else
    nl="../flow/openlane/triad_bisr_top/runs/$tag/results/final/verilog/gl/triad_bisr_top.nl.v"
    sc="$PDK_ROOT/$PDK/libs.ref/sky130_fd_sc_hd/verilog"
fi
[ -f "$nl" ] || { echo "no routed netlist at $nl" >&2; exit 1; }
[ -f "$sc/sky130_fd_sc_hd.v" ] || { echo "no cell models at $sc" >&2; exit 1; }
if [ "$mode" = "sdf" ]; then
    [ "$flow" = "librelane" ] || { echo "sdf mode needs a librelane run" >&2; exit 1; }
    sdf_file="$(ls "$run"/*-openroad-stapostpnr/max_ss_*/triad_bisr_top__max_ss_*.sdf 2>/dev/null | head -1)"
    [ -n "$sdf_file" ] || { echo "no max_ss SDF under $run" >&2; exit 1; }
    mkdir -p ../build/sim
    printf '`define SDF_PATH "%s"\n' "$(cd "$(dirname "$sdf_file")" && pwd)/$(basename "$sdf_file")" > ../build/sim/sdf_file.vh
    export EXTRA_COMPILE_ARGS="-gspecify -I$sc -I../build/sim -DSDF_GL"
    bash run.sh gls_tb test_gls_sdf "$nl" "$sc/primitives.v" "$sc/sky130_fd_sc_hd.v" gls_tb_sdf.v
    exit
fi
export EXTRA_COMPILE_ARGS="-DFUNCTIONAL -I$sc"
bash run.sh gls_tb test_gls "$nl" "$sc/primitives.v" "$sc/sky130_fd_sc_hd.v" gls_tb.v
