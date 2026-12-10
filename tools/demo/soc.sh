#!/usr/bin/env bash
# Demo: TRIAD-SoC.   bash tools/demo/soc.sh <s1_clean|s2_repaired|s3_rejected|s4_infield|s5_uncorrectable> [--waves]
# Runs one scenario of tb/test_soc.py (PicoRV32 running fw/ against triad_life_top) and prints the UART text line by line
# while the simulation runs, then the model-vs-RTL result.  Needs the firmware: bash fw/build.sh (done here if missing).
# --waves: dump an FST and open gtkwave with tools/demo/soc.gtkw (needs DISPLAY).
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
source tools/env.sh
sc="${1:?usage: soc.sh <s1_clean|s2_repaired|s3_rejected|s4_infield|s5_uncorrectable> [--waves]}"; waves=""
[ "${2:-}" = "--waves" ] && { waves=1; export WAVES=1; }
case "$sc" in s1_clean|s2_repaired|s3_rejected|s4_infield|s5_uncorrectable) ;; *) echo "unknown scenario $sc"; exit 2 ;; esac
[ -f build/soc/firmware.hex ] || bash fw/build.sh > /dev/null
rtl=../rtl
SRC="$rtl/ecc30_24.v $rtl/ecc39_32.v $rtl/triad_ldp.v $rtl/mbist_march.v $rtl/alloc_enum.v $rtl/alloc_dp.v $rtl/bisr_ctrl.v $rtl/ecc_audit_p.v $rtl/scrub_ctrl.v $rtl/triad_mem2.v $rtl/triad_life_top.v ../third_party/picorv32/picorv32.v $rtl/soc_bootmem.v $rtl/soc_uart_tx.v $rtl/soc_bridge.v $rtl/soc_csr.v $rtl/triad_soc_top.v soc_tb.v"
out="$PWD/build/sim/demo_soc"; rm -rf "$out"; mkdir -p "$out"
: > "$out.log"
start=$(date +%s.%N)
( cd tb && DEMO_SCENARIO="$sc" TESTCASE=soc_demo SOC_EXPORT="$out" SOC_PAYLOAD="$PWD/../build/soc/fw/payload.bin"     PLUSARGS="+firmware=$PWD/../build/soc/firmware.hex"     make TOPLEVEL=soc_tb MODULE=test_demo SRC="$SRC" SIM_BUILD="$out" COCOTB_RESULTS_FILE="$out/results.xml" >> "$out.log" 2>&1 </dev/null ) &
simpid=$!
tail -n +1 --pid=$simpid -f "$out.log" | grep --line-buffered '^@@ ' | sed -u 's/^@@ //'
wait $simpid
rc=$?
grep -q "FAIL=0" "$out.log" || { rc=1; grep -E "Error|assert|FAIL" "$out.log" | head -5; }
printf 'wall time: %.1f s\n' "$(echo "$(date +%s.%N) - $start" | bc)"
if [ -n "$waves" ]; then
  fst=$(ls "$out"/*.fst 2>/dev/null | head -1)
  [ -z "$fst" ] && { echo "no FST dump found"; exit 1; }
  python tools/demo/gtkw_zoom.py "$out.log" tools/demo/soc.gtkw "$out/soc.gtkw"
  DISPLAY="${DISPLAY:-:0}" gtkwave "$fst" "$out/soc.gtkw" </dev/null > "$out/gtkwave.log" 2>&1 &
  echo "gtkwave started (pid $!), waveform $fst"
fi
exit $rc
