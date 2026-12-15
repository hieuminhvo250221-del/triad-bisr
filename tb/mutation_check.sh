#!/usr/bin/env bash
# Are the system tests able to see bugs?  Each mutant of the RTL must make the directed test fail.
# Run inside WSL from the mirror:  bash tb/mutation_check.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
RTL="../rtl/ecc30_24.v ../rtl/ecc39_32.v ../rtl/triad_datapath.v ../rtl/mbist_march.v ../rtl/alloc_enum.v ../rtl/alloc_dp.v ../rtl/bisr_ctrl.v ../rtl/ecc_audit.v ../rtl/triad_mem.v ../rtl/triad_bisr_top.v"
keep=build/tmp/rtl_orig; rm -rf "$keep"; mkdir -p build/tmp; cp -r rtl "$keep"
missed=0
# MASS=<maps>: use the Verilator mass regression (random maps only) instead of the cocotb tests, to
# see which mutants random maps alone catch.
run_test() {
  if [ -n "${MASS:-}" ]; then
    # clean 256x24 maps need < 300 k cycles; the 2M guard only cuts hanging mutants short (still a mismatch)
    export MASS_MAX_CYCLES=2000000 MASS_STOP_ON_MISMATCH=1
    MASS_CFGS="4 2 1 $MASS" MASS_DIR=build/mass_mut MASS_OUT=build/mass_mut/out bash tb/mass.sh >/dev/null 2>&1
    rc=$?; [ "$rc" -eq 2 ] && echo "BUILD FAILED"; return "$rc"
  fi
  if [ "$1" = audit_seed_needed ]; then   # needs six March backgrounds
    TB_NBG=6 TESTCASE="$1" EXTRA_COMPILE_ARGS="-Ptop_tb.NBG=6" bash tb/run.sh top_tb test_top $RTL top_tb.v >/dev/null 2>&1
    return
  fi
  TESTCASE="$1" bash tb/run.sh top_tb test_top $RTL top_tb.v >/dev/null 2>&1
}
mutate() {  # <name> <file> <sed expression> [testcase]
  if [ -n "${ONLY:-}" ] && [[ "$1" != *"$ONLY"* ]]; then return; fi
  cp "$keep"/*.v rtl/
  sed -i "$3" "rtl/$2"
  if cmp -s "rtl/$2" "$keep/$2"; then echo "ERROR: sed target not found, mutant NOT APPLIED:  $1" | tee /dev/stderr; missed=$((missed + 1)); return; fi
  if run_test "${4:-directed_cases}"; then
    echo "MISSED       $1"; missed=$((missed + 1))
  else
    echo "detected     $1"
  fi
}
if [ -n "${OPT:-}" ]; then
  # Phase-12 mutants of the optional features (SKIP_CLEAN / CLK_GATE); OPT=1 runs ONLY these five,
  # always with the option parameters on (top_tb.SKIP_CLEAN=1, top_tb.CLK_GATE=1).
  OPTARGS="-Ptop_tb.SKIP_CLEAN=1 -Ptop_tb.CLK_GATE=1"
  omut() {  # <name> <file> <sed expression> [testcase]
    cp "$keep"/*.v rtl/
    sed -i "$3" "rtl/$2"
    if cmp -s "rtl/$2" "$keep/$2"; then echo "ERROR: sed target not found, mutant NOT APPLIED:  $1" | tee /dev/stderr; missed=$((missed + 1)); return; fi
    if EXTRA_COMPILE_ARGS="$OPTARGS" TESTCASE="${4:-directed_cases}" \
        bash tb/run.sh top_tb test_top $RTL top_tb.v >/dev/null 2>&1; then
      echo "MISSED       $1"; missed=$((missed + 1))
    else
      echo "detected     $1"
    fi
  }
  omut "skip: pf never records a fault"      bisr_ctrl.v      's/if (f_valid && state == P1_MARCH) pf\[part\] <= 1'"'"'b1;/if (f_valid \&\& state == P1_MARCH) pf[part] <= 1'"'"'b0;/'
  omut "skip: pass-2 polarity inverted"      bisr_ctrl.v      's/(state == P2_GO) & ~skip/(state == P2_GO) \& skip/; s/P2_GO:  if (skip) begin/P2_GO:  if (~skip) begin/'
  omut "skip: pf not cleared at start"       bisr_ctrl.v      's/pf <= 0;/pf <= pf;/' skip_clean_time
  omut "gate: enable lacks bist_start"       triad_bisr_top.v 's/bist_start | bist_busy | busy_q/bist_busy | busy_q/' restart_without_reset
  omut "skip: pass-1 skip ignores pf"        bisr_ctrl.v      's/(SKIP_CLEAN != 0) & ~pf\[part\]/(SKIP_CLEAN != 0)/'
  cp "$keep"/*.v rtl/; rm -rf "$keep"
  echo "mutants not detected: $missed"
  exit "$missed"
fi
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
mutate "verification result ignored"               bisr_ctrl.v      's/pass <= ~m_fail & ~aud_over;/pass <= 1'"'"'b1;/' verify_failure
mutate "signature chain shifts the wrong way"      triad_datapath.v 's/{sig_val\[L-2:0\], sig_in}/{sig_in, sig_val[L-2:0]}/' signature_roundtrip
mutate "cfg_clear does not clear sw_valid"         triad_datapath.v 's/; sw_valid <= {R{1'"'"'b0}};/; sw_valid <= sw_valid;/' restart_without_reset
mutate "fault report drops stuck-at-0 cells"       mbist_march.v    's/f_diff <= rraw ^ pat_r;/f_diff <= (rraw ^ pat_r) \& ~pat_r;/' opposite_polarity_in_one_word
mutate "decoder never flags a double error"        ecc30_24.v       's/assign ue = (|s) \& ~ce;/assign ue = 1'"'"'b0;/' soft_errors_after_repair
mutate "budget comparison accepts one word more"   bisr_ctrl.v      's/else if (best_total > {1'"'"'b0, cfg_k}) begin/else if (best_total > {1'"'"'b0, cfg_k} + 6'"'"'d1) begin/' budget_boundary
# ECC-budget audit (docs/05_architecture.md section 8); the tests are the audit_* tests of tb/test_top.py
mutate "audit result ignored (AUD_END goes to P3_GO)" bisr_ctrl.v   's/if (aud_multi) begin/if (1'"'"'b0) begin/; s/end else if (aud_over) begin/end else if (1'"'"'b0) begin/' audit_rejects_at_aud_end
mutate "audit: over uses >= instead of >"          ecc_audit.v      's/assign over = (count > {1'"'"'b0, cfg_k});/assign over = (count >= {1'"'"'b0, cfg_k});/' audit_fault_free
mutate "audit: store does not de-duplicate"        ecc_audit.v      's/if (i < count \&\& mem\[i\] == ins_a) present = 1'"'"'b1;/;/' audit_cross_partition_coupling
mutate "audit: spare-word hit ignored"             ecc_audit.v      's/(a_valid \& ~a_hit \& c_single)/(a_valid \& c_single)/; s/if (a_valid \& ~a_hit \& c_multi)/if (a_valid \& c_multi)/' audit_victim_has_spare_word
mutate "audit: planned ECC words not seeded"       bisr_ctrl.v      's/assign seed_we    = (state == P2_SCAN_S) \& scan_ph \& c_single \& (need == 7'"'"'d0);/assign seed_we    = 1'"'"'b0;/' audit_seed_needed
mutate "audit marches one partition only"          bisr_ctrl.v      's/(state != P3_MARCH) \& ~aud_active;/(state != P3_MARCH);/' audit_rejects_at_aud_end
mutate "audit: corrected reads of pass 3 not recorded" mbist_march.v 's/if (rd_ce) begin ce_valid <= 1'"'"'b1; f_addr <= cur; end/;/' audit_pass3_records
mutate "audit: steering entries swapped in rmeta"  triad_bisr_top.v 's/\.rmeta({rhit, rs1, rs0})/.rmeta({rhit, rs0, rs1})/' directed_cases
mutate "pass-3 verdict ignores the ECC-word count" bisr_ctrl.v     's/pass <= ~m_fail \& ~aud_over;/pass <= ~m_fail;/; s/fail_code <= m_fail ? 2'"'"'d2 : aud_over ? 2'"'"'d3 : 2'"'"'d0;/fail_code <= m_fail ? 2'"'"'d2 : 2'"'"'d0;/' audit_pass3_records
cp "$keep"/*.v rtl/; rm -rf "$keep"
echo "mutants not detected: $missed"
exit "$missed"
