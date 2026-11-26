#!/usr/bin/env bash
# Are the system tests able to see bugs?  Each mutant of the RTL must make the directed test fail.
# Run inside WSL from the mirror:  bash tb/mutation_check.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
RTL="../rtl/ecc30_24.v ../rtl/ecc39_32.v ../rtl/triad_datapath.v ../rtl/mbist_march.v ../rtl/alloc_enum.v ../rtl/alloc_dp.v ../rtl/bisr_ctrl.v ../rtl/triad_mem.v ../rtl/triad_bisr_top.v"
keep=build/tmp/rtl_orig; rm -rf "$keep"; mkdir -p build/tmp; cp -r rtl "$keep"
missed=0
# MASS=<maps>: use the Verilator mass regression (random maps only) instead of the cocotb tests, to
# see which mutants random maps alone catch.
run_test() {
  if [ -n "${MASS:-}" ]; then
    MASS_CFGS="4 2 1 $MASS" MASS_DIR=build/mass_mut MASS_OUT=build/mass_mut/out bash tb/mass.sh >/dev/null 2>&1
    rc=$?; [ "$rc" -eq 2 ] && echo "BUILD FAILED"; return "$rc"
  fi
  TESTCASE="$1" bash tb/run.sh top_tb test_top $RTL top_tb.v >/dev/null 2>&1
}
mutate() {  # <name> <file> <sed expression> [testcase]
  if [ -n "${ONLY:-}" ] && [[ "$1" != *"$ONLY"* ]]; then return; fi
  cp "$keep"/*.v rtl/
  sed -i "$3" "rtl/$2"
  if cmp -s "rtl/$2" "$keep/$2"; then echo "NOT APPLIED  $1"; missed=$((missed + 1)); return; fi
  if run_test "${4:-directed_cases}"; then
    echo "MISSED       $1"; missed=$((missed + 1))
  else
    echo "detected     $1"
  fi
}
mutate "read path takes the wrong spare column"    triad_datapath.v 's/r_code\[q2_s0\[SELW-2:0\]\] = m_dout_q\[CW\];/r_code[q2_s0[SELW-2:0]] = m_dout_q[CW+1];/'
mutate "S3 records the un-delayed S2a option"      alloc_enum.v     's/best0 <= s2b_o0; best1 <= s2b_o1; best_nm <= s2b_nm;/best0 <= s2a_o0; best1 <= s2a_o1; best_nm <= count(s2a_wm);/'
mutate "count tree drops the root cross term"      alloc_enum.v     's/| (any_n\[j\] & any_n\[j+l\]);/| ((l != NP\/2) \& (any_n[j] \& any_n[j+l]));/'
mutate "spare-word compare uses the wrong stage"   triad_datapath.v 's/sw_addr\[AW\*i +: AW\] == q_addr)/sw_addr[AW*i +: AW] == q2_addr)/'
mutate "write path does not drive spare column 1"  triad_datapath.v 's/wire \[PW-1:0\] w_rep = {w_s1\[SELW-1\] \& w_pad\[w_s1\[SELW-2:0\]\],/wire [PW-1:0] w_rep = {1'"'"'b0,/'
mutate "spare word is not written"                 triad_datapath.v 's/sw_data\[CW\*k +: CW\] <= w_code;/sw_data[CW*k +: CW] <= sw_data[CW*k +: CW];/'
mutate "enumeration ignores a faulty spare column" alloc_enum.v     's/if (o0\[SELW-1\]) v\[o0\[SELW-2:0\]\] = row\[CW\];/if (o0[SELW-1]) v[o0[SELW-2:0]] = 1'"'"'b0;/'
mutate "enumeration never tries spare column 1"    alloc_enum.v     's/if (i1 != CLAST) i1 <=/if (1'"'"'b0) i1 <=/'
mutate "dynamic programme ignores the window cost" alloc_dp.v       's/+ {1'"'"'b0, e_flat\[6\*q +: 6\]};/+ 7'"'"'d0;/'
mutate "budget comparison off by one"              bisr_ctrl.v      's/else if (best_total > {1'"'"'b0, cfg_k}) begin/else if (best_total > {1'"'"'b0, cfg_k} + 6'"'"'d1) begin/'
mutate "spare_we asserted in both scan phases"     bisr_ctrl.v      's/(state == P2_SCAN_M) & scan_ph & c_multi)/(state == P2_SCAN_M) \& c_multi)/'
mutate "march address register one request late"   mbist_march.v    's/cur_q <= cur_next;/cur_q <= cur;/'
mutate "spare words only for conflict words"       bisr_ctrl.v      's/\& scan_ph \& c_single \& (need != 7'"'"'d0));/;/'
mutate "March expects the wrong value in element 4" mbist_march.v   's/wire e_rval  = (elem == 3'"'"'d2) | (elem == 3'"'"'d4);/wire e_rval  = (elem == 3'"'"'d2);/'
mutate "bitmap overwrites instead of accumulating" alloc_enum.v     's/<= bm\[PW\*f_idx +: PW\] | f_diff;/<= f_diff;/'
mutate "verification result ignored"               bisr_ctrl.v      's/pass <= ~m_fail;/pass <= 1'"'"'b1;/' verify_failure
mutate "signature chain shifts the wrong way"      triad_datapath.v 's/{sig_val\[L-2:0\], sig_in}/{sig_in, sig_val[L-2:0]}/' signature_roundtrip
mutate "cfg_clear does not clear sw_valid"         triad_datapath.v 's/; sw_valid <= {R{1'"'"'b0}};/; sw_valid <= sw_valid;/' restart_without_reset
mutate "fault report drops stuck-at-0 cells"       mbist_march.v    's/f_diff <= rraw ^ pat_r;/f_diff <= (rraw ^ pat_r) \& ~pat_r;/' opposite_polarity_in_one_word
mutate "decoder never flags a double error"        ecc30_24.v       's/assign ue = (|s) \& ~ce;/assign ue = 1'"'"'b0;/' soft_errors_after_repair
mutate "budget comparison accepts one word more"   bisr_ctrl.v      's/else if (best_total > {1'"'"'b0, cfg_k}) begin/else if (best_total > {1'"'"'b0, cfg_k} + 6'"'"'d1) begin/' budget_boundary
cp "$keep"/*.v rtl/; rm -rf "$keep"
echo "mutants not detected: $missed"
exit "$missed"
