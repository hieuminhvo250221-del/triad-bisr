"""Mutation check of the TRIAD-L RTL; driver of tb/mutation_life.sh."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["ecc30_24.v", "ecc39_32.v", "triad_ldp.v", "mbist_march.v", "alloc_enum.v", "alloc_dp.v", "bisr_ctrl.v", "ecc_audit_p.v",
         "scrub_ctrl.v", "triad_mem2.v", "triad_life_top.v"]
CHIPS = os.environ.get("MUT_CHIPS", "120")
ONLY = os.environ.get("ONLY", "")

# (name, file, old, new)
MUTANTS = [
    ("dirty never set", "scrub_ctrl.v", "wire dirty_now = dirty | user_wr_a;", "wire dirty_now = 1'b0;"),
    ("dirty ignored in WB", "scrub_ctrl.v", "S_WB: begin\n            if (dirty_now) nstate = S_RD;",
     "S_WB: begin\n            if (1'b0) nstate = S_RD;"),
    ("dirty ignored in MIG", "scrub_ctrl.v", "S_MIG: begin\n            if (dirty_now) nstate = S_RD;",
     "S_MIG: begin\n            if (1'b0) nstate = S_RD;"),
    ("write-back fires when req_en is high", "scrub_ctrl.v", "(state == S_WB) && !dirty && !req_en;", "(state == S_WB) && !dirty;"),
    ("second-read CE classified as SOFT", "scrub_ctrl.v", "else if (!ce_q) begin", "else if (!ce_q || second) begin"),
    ("first-read CE goes straight to MIG", "scrub_ctrl.v", "end else if (!second) nstate = S_WB;",
     "end else if (!second) nstate = (cfg_promote && spare_count < RQ && !hit_q) ? S_MIG : S_WB;"),
    ("migration stores zero data", "triad_ldp.v", "u_enc_mig (.d(mig_data)", "u_enc_mig (.d({DW{1'b0}})"),
    ("promotion ignores spare_count < R", "scrub_ctrl.v", "cfg_promote && spare_count < RQ && !hit_q", "cfg_promote && !hit_q"),
    ("cfg_promote ignored", "scrub_ctrl.v", "cfg_promote && spare_count < RQ && !hit_q", "spare_count < RQ && !hit_q"),
    ("s_hit ignored in the MIG decision", "scrub_ctrl.v", "cfg_promote && spare_count < RQ && !hit_q",
     "cfg_promote && spare_count < RQ"),
    ("budget alarm >= instead of >", "scrub_ctrl.v", "(pass_ecc_n > cfg_k_ext)", "(pass_ecc_n >= cfg_k_ext)"),
    ("scrub read path uses steering entry of partition 0", "triad_ldp.v",
     "sr_s0   = sel0_flat[SELW*sr_part +: SELW];", "sr_s0   = sel0_flat[SELW*0 +: SELW];"),
    ("UE not flagged", "scrub_ctrl.v", "else if (ue_q) begin ev = 1'b1; evk = K_UE; advance = 1'b1; end",
     "else if (ue_q) begin advance = 1'b1; end"),
    ("pass_ecc not reset between passes", "scrub_ctrl.v", "a <= {AW{1'b0}}; pass_ecc <= {(AW+1){1'b0}}; second <= 1'b0;",
     "a <= {AW{1'b0}}; second <= 1'b0;"),
    ("BIST start does not abort the pass", "triad_life_top.v", ".bist_abort(bist_busy | bist_start)", ".bist_abort(1'b0)"),
    ("audit: rhit dropped from rmeta", "triad_life_top.v", ".rmeta({rhit, rs1, rs0})", ".rmeta({1'b0, rs1, rs0})"),
    ("audit: stat_ecc_words ignores the store", "triad_life_top.v",
     "assign stat_ecc_words   = (aud_count > best_total) ? aud_count : best_total;", "assign stat_ecc_words   = best_total;"),
    ("same-cycle user write at MIG not blocked", "scrub_ctrl.v", "assign mig_we     = (state == S_MIG) && !dirty_now;",
     "assign mig_we     = (state == S_MIG);"),
    ("audit pipe: forward compare dropped", "ecc_audit_p.v", "wire         fwd = v2 & ~dup2 & (a2 == ins_a);",
     "wire         fwd = 1'b0;"),
    ("audit pipe: in-flight duplicate not registered", "ecc_audit_p.v", "dup2 <= present | fwd;",
     "dup2 <= 1'b0;"),
    ("audit pipe: count ignores the insertion in flight", "ecc_audit_p.v",
     "assign count = !ins ? cnt : (cnt < NE) ? cnt + 6'd1 : NEP1;", "assign count = cnt;"),
    ("audit pipe: over uses >= instead of >", "ecc_audit_p.v", "assign over = (count > {1'b0, cfg_k});",
     "assign over = (count >= {1'b0, cfg_k});"),
    ("audit pipe: store does not de-duplicate", "ecc_audit_p.v", "if (i < cnt && mem[i] == ins_a) present = 1'b1;",
     "if (0) present = 1'b1;"),
    ("audit pipe: spare-word hit ignored", "ecc_audit_p.v", "ins_v <= seed_we | l_valid | (a_valid & ~a_hit & c_single);",
     "ins_v <= seed_we | l_valid | (a_valid & c_single);"),
]


def run(cmd, env_extra):
    env = dict(os.environ)
    env.update(env_extra)
    p = subprocess.run(["bash", "-c", cmd], cwd=ROOT, env=env, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def main() -> int:
    missed = 0
    log = ROOT / "build/life/mutation_life.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    out = []
    rows = []
    for n, (name, fname, old, new) in enumerate(MUTANTS, 1):
        if ONLY and ONLY not in name:
            continue
        d = ROOT / f"build/tmp/ml_{n}"
        shutil.rmtree(d, ignore_errors=True)
        (d / "rtl").mkdir(parents=True)
        for f in FILES:
            shutil.copy(ROOT / "rtl" / f, d / "rtl" / f)
        text = (d / "rtl" / fname).read_text().replace("\r\n", "\n")
        if text.count(old) < 1:
            out.append(f"NOT APPLIED  {name}")
            rows.append((name, "not applied"))
            missed += 1
            continue
        (d / "rtl" / fname).write_text(text.replace(old, new))
        files_abs = " ".join(f"build/tmp/ml_{n}/rtl/{f}" for f in FILES)
        rc, txt = run("bash tb/mass_life.sh 20261129 6",
                      {"LIFE_RTL_FILES": files_abs, "LIFE_CFGS": f"8 24 4 2 {CHIPS}",
                       "LIFE_DIR": f"build/mass_life/mut_{n}", "LIFE_OUT": f"build/mass_life/mut_{n}/out"})
        (d / "scoreboard.log").write_text(txt)
        if rc == 2:
            out.append(f"BUILD FAILED {name}")
            rows.append((name, "build failed"))
            missed += 1
            continue
        if rc != 0:
            out.append(f"detected     {name}   [scoreboard]")
            rows.append((name, "scoreboard"))
            continue
        if fname == "ecc_audit_p.v":
            rc, txt = run("bash tb/run.sh audit_pair_tb test_audit "
                          f"../rtl/ecc_audit.v ../build/tmp/ml_{n}/rtl/ecc_audit_p.v ../build/tmp/ml_{n}/rtl/alloc_enum.v audit_pair_tb.v", {})
            (d / "unit.log").write_text(txt)
            if rc != 0:
                out.append(f"detected     {name}   [unit]")
                rows.append((name, "unit"))
                print(out[-1], flush=True)
                continue
        files_rel = " ".join(f"../build/tmp/ml_{n}/rtl/{f}" for f in FILES)
        rc, txt = run("bash tb/regress_life.sh", {"LIFE_RTL": files_rel, "LIFE_TAG": f"ml{n}", "LIFE_ONLY": "dw24"})
        (d / "cocotb.log").write_text(txt)
        if rc != 0:
            out.append(f"detected     {name}   [cocotb]")
            rows.append((name, "cocotb"))
        else:
            out.append(f"MISSED       {name}")
            rows.append((name, "none"))
            missed += 1
        print(out[-1], flush=True)
    text = "\n".join(out) + f"\nmutants not detected: {missed}\n"
    log.write_text(text)
    if not ONLY:
        csv_path = ROOT / os.environ.get("MUT_CSV", "build/export/verification/life_mutation.csv")
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_text("mutant,detected_by\n" + "".join(f'"{n}",{d}\n' for n, d in rows), newline="\n")
    print(text)
    return missed


if __name__ == "__main__":
    sys.exit(main())
