#!/usr/bin/env bash
# RTL against model/triad/faultsim.py on faults beyond stuck-at (experiment E4), layout configuration, Verilator.
# Run inside WSL from the mirror, after `source tools/env.sh`:   bash tb/mass_fm.sh [dies per class and K] [seed] [jobs]
# 13 fault classes x K in (0, 8) x `dies` dies (default 300 -> 7 800).  Writes build/mass_fm/ and
# build/export/verification/rtl_fault_models.csv; exits non-zero on any mismatch.  MASS_FM_DIR selects the scratch directory.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
dies="${1:-300}"; seed="${2:-20261203}"; jobs="${3:-6}"
d="${MASS_FM_DIR:-build/mass_fm}"
RTL="rtl/ecc30_24.v rtl/ecc39_32.v rtl/triad_datapath.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit.v rtl/triad_mem.v rtl/triad_bisr_top.v"
rm -rf "$d"; mkdir -p "$d/vec" "$d/res"
verilator --cc --exe --build -j "$jobs" --no-timing --public-flat-rw -O3 -Wno-fatal -Wno-DECLFILENAME -Wno-MULTIDRIVEN ${MASS_FM_VFLAGS:-} \
  -GAW=8 -GDW=24 -GPBITS=4 -GR=2 -GNBG=6 -CFLAGS "-O2" \
  --top-module triad_bisr_top --Mdir "$d/obj" tb/sram_fault_model.v $RTL tb/verilator/mass_fm_main.cpp \
  > "$d/build.log" 2>&1 </dev/null || { tail -30 "$d/build.log"; exit 2; }
PYTHONPATH=model python model/analysis/rtl_fm_vectors.py gen --dies "$dies" --seed "$seed" --jobs "$jobs" --out "$d/vec" \
  > "$d/gen.log" </dev/null
ls "$d"/vec/vec_*.txt > "$d/files.txt"
for s in $(seq 0 $((jobs - 1))); do
  sel=$(awk -v s="$s" -v j="$jobs" '(NR-1)%j==s' "$d/files.txt" | tr '\n' ' ')
  ( "$d/obj/Vtriad_bisr_top" "$d/res/sim_$s.txt" $sel > "$d/res/log_$s.txt" 2> "$d/res/err_$s.txt" </dev/null || true ) &
done
wait
cat "$d"/res/log_*.txt
cat "$d"/res/err_*.txt | head -10
PYTHONPATH=model python model/analysis/rtl_fm_vectors.py report "$d/vec" "$d/res" "${MASS_FM_OUT:-build/export/verification}"
