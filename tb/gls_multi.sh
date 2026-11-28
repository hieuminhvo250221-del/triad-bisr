#!/usr/bin/env bash
# Functional gate-level simulation (no SDF) of the routed triad_multi_top netlist of a LibreLane run,
# Icarus, sky130_fd_sc_hd cell models and the fault-injectable macro models (tb/sram_fault_model.v is
# added by tb/run.sh).  Usage:  bash tb/gls_multi.sh <tag>      (TESTCASE=<name,...> selects cases)
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
tag="${1:?usage: tb/gls_multi.sh <run tag>}"
run="${RUN_DIR:-../flow/librelane/triad_multi_top/runs/$tag}"
nl="$run/final/nl/triad_multi_top.nl.v"
sc="${LIBRELANE_PDK_ROOT:?source tools/env.sh}/ciel/sky130/versions/8afc8346a57fe1ab7934ba5a6056ea8b43078e71/sky130A/libs.ref/sky130_fd_sc_hd/verilog"
[ -f "$nl" ] || { echo "no routed netlist at $nl" >&2; exit 1; }
[ -f "$sc/sky130_fd_sc_hd.v" ] || { echo "no cell models at $sc" >&2; exit 1; }
export EXTRA_COMPILE_ARGS="-DFUNCTIONAL -I$sc"
bash run.sh gls_multi_tb test_gls_multi "$nl" "$sc/primitives.v" "$sc/sky130_fd_sc_hd.v" gls_multi_tb.v
