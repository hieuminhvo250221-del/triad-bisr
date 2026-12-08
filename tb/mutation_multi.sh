#!/usr/bin/env bash
# Can the TRIAD-M tests see bugs in the new RTL?  Each mutant of triad_mdp.v, spare_pool.v or
# triad_multi_top.v must make a directed test of tb/test_multi.py fail.
# Run inside WSL from the mirror:  bash tb/mutation_multi.sh
# The mutants are made in private copies (build/tmp/mm_<n>/), rtl/ is never touched, so the script
# may run next to other jobs that read rtl/.  MM_JOBS (default 3) simulations run in parallel;
# ONLY=<substring> selects mutants by name.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root="$PWD"
jobs="${MM_JOBS:-3}"
res="$root/build/tmp/mm_results"; rm -rf "$res"; mkdir -p "$res"
n=0
FILES="ecc30_24.v ecc39_32.v mbist_march.v alloc_enum.v alloc_dp.v bisr_ctrl.v ecc_audit.v triad_mem.v triad_mdp.v spare_pool.v triad_multi_top.v"

mutate() {  # <name> <file> <sed expression> <testcase>
  if [ -n "${ONLY:-}" ] && [[ "$1" != *"$ONLY"* ]]; then return; fi
  n=$((n + 1))
  local id=$n d="$root/build/tmp/mm_$n"
  rm -rf "$d"; mkdir -p "$d/rtl"; cp rtl/*.v "$d/rtl/"
  sed -i "$3" "$d/rtl/$2"
  if cmp -s "$d/rtl/$2" "rtl/$2"; then echo "NOT APPLIED  $1" | tee "$res/$id"; return; fi
  while [ "$(jobs -rp | wc -l)" -ge "$jobs" ]; do wait -n; done
  (
    list=""; for f in $FILES; do list="$list ../build/tmp/mm_$id/rtl/$f"; done
    if MULTI_RTL="$list" MULTI_TAG="mm$id" MULTI_ONLY=directed MULTI_TESTS="$4" bash tb/regress_multi.sh >/dev/null 2>&1; then
      echo "MISSED       $1" > "$res/$id"
    else
      echo "detected     $1" > "$res/$id"
    fi
  ) &
}

mutate "memory select ignores the lowest tag bit"        triad_multi_top.v 's/assign sel = (t_addr\[VAW-1:AWM\] == BASEV\[VAW-1:AWM\]);/assign sel = ((t_addr[VAW-1:AWM] >> 1) == (BASEV[VAW-1:AWM] >> 1));/' both_pooled_spares_go_to_memory_1
mutate "steer_we not gated by the memory"                triad_multi_top.v 's/assign steer_here = steer_we \& (dp_part\[PBITS-1:PBM\] == BASEV\[VAW-1:AWM\]);/assign steer_here = steer_we;/' one_fault_class_per_memory
mutate "pool compares only the local address bits"       spare_pool.v      's/sw_addr\[VAW\*i +: VAW\] == rd_addr\[VAW\*m +: VAW\]/sw_addr[VAW*i +: 8] == rd_addr[VAW*m +: 8]/' same_local_address_in_two_memories
mutate "pool write goes to the wrong entry"              spare_pool.v      's/sw_data\[CW\*k +: CW\] <= wr_code\[CW\*n +: CW\];/sw_data[CW*(R-1-k) +: CW] <= wr_code[CW*n +: CW];/' same_local_address_in_two_memories
mutate "pool lookup wired to the wrong port"             spare_pool.v      's/== rd_addr\[VAW\*m +: VAW\]) begin/== rd_addr[VAW*(NM-1-m) +: VAW]) begin/' same_local_address_in_two_memories
mutate "sel0 and sel1 segments swapped in the chain"     triad_multi_top.v 's/\.sig0_in(chain0\[g\]), \.sig0_out(chain0\[g+1\]),/.sig1_in(chain0[g]), .sig1_out(chain0[g+1]),/; s/\.sig1_in(chain1\[g\]), \.sig1_out(chain1\[g+1\]),/.sig0_in(chain1[g]), .sig0_out(chain1[g+1]),/' signature_roundtrip
mutate "read-back mux fixed to memory 0"                 triad_multi_top.v 's/if (mem_sel\[s\]) begin/if (s == 0) begin/' both_pooled_spares_go_to_memory_1
mutate "rvalid not gated by busy"                        triad_multi_top.v 's/assign rvalid\[g\]  = d_rvalid \& ~bist_busy;/assign rvalid[g]  = d_rvalid;/' user_ports_ignored_while_busy_and_restart
mutate "pool not cleared by cfg_clear"                   spare_pool.v      's/sw_valid <= {R{1'"'"'b0}};$/sw_valid <= sw_valid;/' user_ports_ignored_while_busy_and_restart
mutate "mdp ignores pool_hit"                            triad_mdp.v       's/q2_hit   <= pool_hit;/q2_hit   <= 1'"'"'b0;/' same_local_address_in_two_memories
mutate "mdp steering write swaps the two selects"        triad_mdp.v       's/sel0_flat\[SELW\*steer_part +: SELW\] <= steer_sel0;/sel0_flat[SELW*steer_part +: SELW] <= steer_sel1;/' one_fault_class_per_memory
mutate "pool write address drops the memory tag"         triad_multi_top.v 's/assign wv = {BASEV\[VAW-1:AWM\], d_addr_l};/assign wv = {{(VAW-AWM){1'"'"'b0}}, d_addr_l};/' same_local_address_in_two_memories
mutate "pool allocates its entries in reverse order"     spare_pool.v      's/if (spare_count == k\[QW-1:0\]) begin/if (spare_count == (R-1-k)) begin/' signature_roundtrip
mutate "audit: rmeta read back from memory 0 only"      triad_multi_top.v 's/rb_meta = rb_meta | mem_meta\[(2\*SELW+1)\*s +: (2\*SELW+1)\];/rb_meta = rb_meta | mem_meta[0 +: (2*SELW+1)];/' audit_coupling_between_windows,audit_rmeta_mem1
mutate "audit: stat_ecc_words ignores the store"         triad_multi_top.v 's/assign stat_ecc_words = (aud_count > best_total) ? aud_count : best_total;/assign stat_ecc_words = best_total;/' audit_coupling_between_windows
wait
cat "$res"/* | sort
missed=$(cat "$res"/* | grep -vc '^detected')
echo "mutants: $(ls "$res" | wc -l), not detected: $missed"
exit "$missed"
