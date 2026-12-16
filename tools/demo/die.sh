#!/usr/bin/env bash
# Demo: a die chosen by the examiner.   bash tools/demo/die.sh "37:5,90:17,91:3,200:22" 0 [--waves] [--opt]
#   fault list: word:bit[:0|1] (bit 0..31, 30 and 31 are the spare columns; the stuck value is random with a fixed seed unless given)
#   --opt: build the testbench with SKIP_CLEAN=1 and CLK_GATE=1 in a separate SIM_BUILD directory (does not rebuild the default one)
# Layout configuration (256 x 24, 16 partitions, R = 2, six backgrounds), triad_bisr_top on Icarus/cocotb.
# Prints the fault map, the golden model's decision, the RTL result with a MATCH/DIFF table, a write/read sweep and the cycle
# count; exits non-zero on any DIFF.  --waves: dumps an FST and opens gtkwave with tools/demo/die.gtkw (needs DISPLAY).
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source tools/env.sh
faults="${1:?usage: die.sh \"word:bit,...\" K [--waves] [--opt]}"; k="${2:-0}"; waves=""; opt=""
for a in "${@:3}"; do
  [ "$a" = "--waves" ] && { waves=1; export WAVES=1; }
  [ "$a" = "--opt" ] && opt=1
done
RTL="../rtl/ecc30_24.v ../rtl/ecc39_32.v ../rtl/triad_datapath.v ../rtl/mbist_march.v ../rtl/alloc_enum.v ../rtl/alloc_dp.v ../rtl/bisr_ctrl.v ../rtl/ecc_audit.v ../rtl/triad_mem.v ../rtl/triad_bisr_top.v"
out="$PWD/build/sim/demo"; vflags=""
if [ -n "$opt" ]; then
  out="$PWD/build/sim/demo_opt"
  vflags="-Ptop_tb.SKIP_CLEAN=1 -Ptop_tb.CLK_GATE=1"
fi
rm -rf "$out"; mkdir -p "$out"
python tools/demo/gen_fsm_filter.py rtl/bisr_ctrl.v "$PWD/tools/demo/bisr_state.filter" > /dev/null
start=$(date +%s.%N)
( cd tb && DEMO_FAULTS="$faults" DEMO_K="$k" TESTCASE=demo_die TB_PBITS=4 TB_R=2 \
  EXTRA_COMPILE_ARGS="-Ptop_tb.PBITS=4 -Ptop_tb.R=2 -Ptop_tb.NBG=6 $vflags" \
  make TOPLEVEL=top_tb MODULE=test_demo SRC="$RTL top_tb.v" SIM_BUILD="$out" > "$out.log" 2>&1 </dev/null )
rc=$?
if [ -n "$opt" ]; then echo "@@ variant: options on (SKIP_CLEAN=1 CLK_GATE=1)"; else echo "@@ variant: options off (defaults)"; fi
grep '^@@ ' "$out.log" | sed 's/^@@ //'
[ $rc -ne 0 ] && grep -E "Error|error|assert|FAIL" "$out.log" | head -5
grep -q -E "FAIL=0" "$out.log" || rc=1
printf 'wall time: %.1f s\n' "$(echo "$(date +%s.%N) - $start" | bc)"
if [ -n "$waves" ]; then
  fst=$(ls "$out"/*.fst 2>/dev/null | head -1)
  [ -z "$fst" ] && { echo "no FST dump found in $out"; exit 1; }
  echo "waveform: $fst"
  python tools/demo/gtkw_zoom.py "$out.log" tools/demo/die.gtkw "$out/die.gtkw"
  DISPLAY="${DISPLAY:-:0}" gtkwave "$fst" "$out/die.gtkw" </dev/null > "$out/gtkwave.log" 2>&1 &
  echo "gtkwave started (pid $!)"
fi
exit $rc
