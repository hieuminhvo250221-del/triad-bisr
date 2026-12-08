#!/usr/bin/env bash
# cocotb system tests of TRIAD-M (inside WSL from the mirror, after `source tools/env.sh`):
#   bash tb/regress_multi.sh [random chips per run]
# Four independent simulations run in parallel (each has its own build directory):
#   directed   512+256+256, R = 2: the directed cases
#   rand_a     512+256+256, R = 2: random chips
#   rand_b     512+256+256, R = 4: random chips
#   rand_c     256+256,     R = 2: random chips
# MULTI_RTL overrides the RTL file list (used by tb/mutation_multi.sh), MULTI_ONLY the list of
# runs, MULTI_TESTS a comma list of test names for the directed run.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root="$PWD"
RTL="${MULTI_RTL:-../rtl/ecc30_24.v ../rtl/ecc39_32.v ../rtl/mbist_march.v ../rtl/alloc_enum.v ../rtl/alloc_dp.v ../rtl/bisr_ctrl.v ../rtl/ecc_audit.v ../rtl/triad_mem.v ../rtl/triad_mdp.v ../rtl/spare_pool.v ../rtl/triad_multi_top.v}"
maps="${1:-24}"
DIRECTED="clean_chip,one_fault_class_per_memory,both_pooled_spares_go_to_memory_1,budget_boundary_across_memories,same_local_address_in_two_memories,concurrent_user_traffic,user_ports_ignored_while_busy_and_restart,verify_failure,signature_roundtrip,soft_errors_after_repair,audit_coupling_between_windows,audit_rmeta_mem1"
tag="${MULTI_TAG:-multi}"

run() {  # name preset R seed testcases
  local out="$root/build/sim/${tag}_$1"
  rm -rf "$out"; mkdir -p "$out"
  ( cd tb && TESTCASE="$5" TB_PRESET=$2 TB_R=$3 TB_SEED=$4 TB_MAPS=$maps \
      EXTRA_COMPILE_ARGS="-Pmulti_tb.PRESET=$2 -Pmulti_tb.R=$3" \
      make TOPLEVEL=multi_tb MODULE=test_multi SRC="$RTL multi_tb.v" SIM_BUILD="$out" \
           COCOTB_RESULTS_FILE="$out/results.xml" > "$out.log" 2>&1 </dev/null )
  if [ -f "$out/results.xml" ] && ! grep -q -E '<(failure|error)' "$out/results.xml"; then
    echo "PASS  $1: $(grep -c '<testcase' "$out/results.xml") tests"
  else
    echo "FAIL  $1 (see build/sim/${tag}_$1.log)"; grep -E "Error|assert|FAIL" "$out.log" | head -5
    return 1
  fi
}

only="${MULTI_ONLY:-directed rand_a rand_b rand_c}"
pids=()
for r in $only; do
  case $r in
    directed) run directed 0 2 11 "${MULTI_TESTS:-$DIRECTED}" & ;;
    rand_a)   run rand_a 0 2 21 random_chips & ;;
    rand_b)   run rand_b 0 4 22 random_chips & ;;
    rand_c)   run rand_c 1 2 23 random_chips & ;;
  esac
  pids+=($!)
done
rc=0
for p in "${pids[@]}"; do wait "$p" || rc=1; done
for r in $only; do grep -h "random chips:" "build/sim/${tag}_$r.log" 2>/dev/null | sed "s/.*random chips:/   $r random chips:/"; done
exit $rc
