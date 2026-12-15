#!/usr/bin/env bash
# Lockstep regression of the optional clock gating (run inside WSL from the mirror, after
# `source tools/env.sh`): once with SKIP_CLEAN = 0 and once with 1.
#   bash tb/regress_lock.sh [maps]
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
RTL="../rtl/ecc30_24.v ../rtl/ecc39_32.v ../rtl/triad_datapath.v ../rtl/mbist_march.v ../rtl/alloc_enum.v ../rtl/alloc_dp.v ../rtl/bisr_ctrl.v ../rtl/ecc_audit.v ../rtl/triad_mem.v ../rtl/triad_bisr_top.v"
maps="${1:-40}"
rc=0
for skip in 0 1; do
  echo "== lockstep: CLK_GATE a=0 b=1, SKIP_CLEAN=$skip, $maps maps =="
  TB_MAPS=$maps EXTRA_COMPILE_ARGS="-Plock_tb.SKIP_CLEAN=$skip" \
    bash tb/run.sh lock_tb test_lock $RTL lock_tb.v | tail -1 || rc=1
done
exit $rc
