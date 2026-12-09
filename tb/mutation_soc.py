"""Mutation check of the new TRIAD-SoC RTL; driver of tb/mutation_soc.sh.  Each mutant is a private copy of rtl/
(build/tmp/ms_<n>/rtl); scenarios S1-S5 are the detector.  Output: build/export/soc/soc_mutation.csv."""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["ecc30_24.v", "ecc39_32.v", "triad_ldp.v", "mbist_march.v", "alloc_enum.v", "alloc_dp.v", "bisr_ctrl.v", "ecc_audit_p.v",
         "scrub_ctrl.v", "triad_mem2.v", "triad_life_top.v", "soc_bootmem.v", "soc_uart_tx.v", "soc_bridge.v",
         "soc_csr.v", "triad_soc_top.v"]
ONLY = os.environ.get("ONLY", "")
JOBS = int(os.environ.get("MUT_JOBS", "4"))

MUTANTS = [
    ("partial write merges the wrong byte lane", "soc_bridge.v",
     "m = {{8{ws[3]}}, {8{ws[2]}}, {8{ws[1]}}, {8{ws[0]}}};", "m = {{8{ws[0]}}, {8{ws[2]}}, {8{ws[1]}}, {8{ws[3]}}};"),
    ("partial write skips the read", "soc_bridge.v",
     "else begin part <= 1'b1; state <= S_RDREQ; end", "else begin part <= 1'b1; state <= S_WRREQ; end"),
    ("mem_ready one cycle before rvalid", "soc_bridge.v",
     "assign ready     = (state == S_DONE);", "assign ready     = (state == S_DONE) || (state == S_RDWAIT && !part);"),
    ("bridge does not wait for bist_busy", "soc_bridge.v", "S_IDLE: if (valid && !bist_busy) begin", "S_IDLE: if (valid) begin"),
    ("cpu_ue sticky never set", "soc_csr.v", "cpu_ue_s <= 1'b1;\n            end\n            if (push && full)",
     "cpu_ue_s <= 1'b0;\n            end\n            if (push && full)"),
    ("event FIFO does not advance on a read", "soc_csr.v", "if (pop) rp <= rp + 4'd1;", "if (1'b0) rp <= rp + 4'd1;"),
    ("bist_start held as a level", "soc_csr.v", "            bist_start <= 1'b0;\n            sig_shift  <= 1'b0;",
     "            sig_shift  <= 1'b0;"),
    ("partial write on an uncorrectable word still writes", "soc_bridge.v", "if (t_rd_ue) state <= S_DONE;", "if (1'b0) state <= S_DONE;"),
    ("audit: ecc_audit l_valid tied low", "triad_life_top.v", ".l_valid(ce_valid)", ".l_valid(1'b0)"),
    ("audit: fail code not reported to the CSR", "soc_csr.v", "fail_code, bist_pass, done_s, bist_busy}", "2'b00, bist_pass, done_s, bist_busy}"),
    ("SIG rotation feeds 0 instead of sig_out", "triad_soc_top.v", ".sig_in(sig_out), .sig_out(sig_out)",
     ".sig_in(1'b0), .sig_out(sig_out)"),
]


def one(item):
    n, (name, fname, old, new) = item
    d = ROOT / f"build/tmp/ms_{n}"
    shutil.rmtree(d, ignore_errors=True)
    (d / "rtl").mkdir(parents=True)
    (d / "export").mkdir()
    for f in FILES:
        shutil.copy(ROOT / "rtl" / f, d / "rtl" / f)
    text = (d / "rtl" / fname).read_text().replace("\r\n", "\n")
    if text.count(old) != 1:
        return n, name, "not applied"
    (d / "rtl" / fname).write_text(text.replace(old, new))
    order = ["s3_rejected", "s1_clean", "s5_uncorrectable", "s2_repaired", "s4_infield", "s7_late_ecc", "s6_coupling"]   # cheapest first
    for t in order:
        env = dict(os.environ, SOC_RTLDIR=f"../build/tmp/ms_{n}/rtl", SOC_TAG=f"ms{n}", SOC_EXPORT=str(d / "export"),
                   SOC_TESTS=t)
        p = subprocess.run(["bash", "tb/regress_soc.sh"], cwd=ROOT, env=env, capture_output=True, text=True)
        (d / f"run_{t}.log").write_text(p.stdout + p.stderr)
        if p.returncode != 0:
            xml = ROOT / f"build/sim/ms{n}/results.xml"
            timeout = xml.is_file() and "timeout after" in xml.read_text()
            return n, name, f"{t} (timeout)" if timeout else t
    return n, name, "none"


def main() -> int:
    items = [(n, m) for n, m in enumerate(MUTANTS, 1) if not ONLY or ONLY in m[0]]
    with ThreadPoolExecutor(JOBS) as pool:
        results = sorted(pool.map(one, items))
    out = ["mutant,detected_by"] + [f'"{name}",{how}' for _, name, how in results]
    missed = sum(how in ("none", "not applied") for _, _, how in results)
    if not ONLY:
        csv = ROOT / "build/export/soc/soc_mutation.csv"
        csv.parent.mkdir(parents=True, exist_ok=True)
        csv.write_text("\n".join(out) + "\n", newline="\n")
    print("\n".join(out))
    print(f"mutants not detected: {missed}")
    return missed


if __name__ == "__main__":
    sys.exit(main())
