#!/usr/bin/env bash
# TRIAD-SoC scenarios S1-S5 and random dies (cocotb + Icarus), inside WSL from the mirror after `source tools/env.sh`:
#   bash fw/build.sh && bash tb/regress_soc.sh
# SOC_TESTS selects tests (comma list), SOC_DIES the number of random dies (default 20), SOC_RTLDIR an RTL copy
# (mutation runs), SOC_TAG the build tag.  Logs: build/export/soc/<scenario>.log, soc_summary.csv, soc_random.csv.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root="$PWD"
rtl="${SOC_RTLDIR:-../rtl}"
tag="${SOC_TAG:-soc}"
out="$root/build/sim/$tag"
exp="${SOC_EXPORT:-$root/build/export/soc}"
mkdir -p "$exp"
rm -rf "$out"; mkdir -p "$out"
rm -f "$exp"/soc_summary.csv "$exp"/soc_random.csv "$exp"/s[1-5]_*.log "$exp"/random_*.log
SRC="$rtl/ecc30_24.v $rtl/ecc39_32.v $rtl/triad_ldp.v $rtl/mbist_march.v $rtl/alloc_enum.v $rtl/alloc_dp.v $rtl/bisr_ctrl.v $rtl/ecc_audit_p.v $rtl/scrub_ctrl.v $rtl/triad_mem2.v $rtl/triad_life_top.v ../third_party/picorv32/picorv32.v $rtl/soc_bootmem.v $rtl/soc_uart_tx.v $rtl/soc_bridge.v $rtl/soc_csr.v $rtl/triad_soc_top.v soc_tb.v"
( cd tb && TESTCASE="${SOC_TESTS:-}" SOC_EXPORT="$exp" SOC_PAYLOAD="$root/build/soc/fw/payload.bin" \
    PLUSARGS="+firmware=$root/build/soc/firmware.hex" \
    make TOPLEVEL=soc_tb MODULE=test_soc SRC="$SRC" SIM_BUILD="$out" COCOTB_RESULTS_FILE="$out/results.xml" \
    > "$out.log" 2>&1 </dev/null )
if [ -f "$out/results.xml" ] && ! grep -q -E '<(failure|error)' "$out/results.xml"; then
  echo "PASS  $(grep -c '<testcase' "$out/results.xml") tests"
else
  echo "FAIL  (see build/sim/$tag.log)"; grep -E "Error|assert|failed|FAIL" "$out.log" | head -12
  exit 1
fi
