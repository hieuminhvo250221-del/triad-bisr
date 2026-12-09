#!/usr/bin/env bash
# Verilator scoreboard of TRIAD-L (scrub, hard/soft classification, promotion) against model/triad/scrub.py
# and the user-data invariants, with line and toggle coverage of scrub_ctrl.v and triad_ldp.v.
# Run inside WSL from the mirror, after `source tools/env.sh`:
#   bash tb/mass_life.sh [seed] [shards]
# LIFE_CFGS="AW DW PBITS R chips;..." overrides the configurations (default: 20000 chips 8 24 4 2, 5000 chips
# 8 24 3 4, 5000 chips 8 32 4 2).  Writes build/mass_life/<config>/ (LIFE_DIR) and
# build/export/verification/rtl_mass_life.csv (LIFE_OUT); exits non-zero on any mismatch.
# The shard count is part of the random seed: keep the default to reproduce.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
seed="${1:-20261129}"; jobs="${2:-6}"
root="${LIFE_DIR:-build/mass_life/scoreboard}"
out="${LIFE_OUT:-build/export/verification}"
RTL="${LIFE_RTL_FILES:-rtl/ecc30_24.v rtl/ecc39_32.v rtl/triad_ldp.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit_p.v rtl/scrub_ctrl.v rtl/triad_mem2.v rtl/triad_life_top.v}"
mkdir -p "$root"
rc=0
cfgs="${LIFE_CFGS:-8 24 4 2 20000;8 24 3 4 5000;8 32 4 2 5000}"
IFS=";" read -ra list <<< "$cfgs"
for cfg in "${list[@]}"; do
  set -- $cfg
  aw=$1; dw=$2; pb=$3; rows=$4; chips=$5
  d="$root/a${aw}d${dw}p${pb}r${rows}"
  rm -rf "$d"; mkdir -p "$d"
  echo "== AW=$aw DW=$dw PBITS=$pb R=$rows: $chips chips =="
  verilator --cc --exe --build -j "$jobs" --no-timing --coverage-line --coverage-toggle --public-flat-rw -O3 \
    -Wno-fatal -Wno-DECLFILENAME -Wno-MULTIDRIVEN \
    -GAW="$aw" -GDW="$dw" -GPBITS="$pb" -GR="$rows" -GNBG=1 \
    -CFLAGS "-O2 -DAW=$aw -DDW=$dw -DPBITS=$pb -DNROWS=$rows" \
    --top-module triad_life_top --Mdir "$d/obj" tb/sram_fault_model.v $RTL tb/verilator/mass_life_main.cpp \
    > "$d/build.log" 2>&1 </dev/null || { tail -30 "$d/build.log"; exit 2; }
  PYTHONPATH=model python model/analysis/rtl_life_vectors.py gen --aw "$aw" --dw "$dw" --pbits "$pb" --rows "$rows" \
    --chips "$chips" --shards "$jobs" --seed "$seed" --out "$d" > "$d/gen.log" </dev/null
  for v in "$d"/vec_*.txt; do
    i="${v##*vec_}"; i="${i%.txt}"
    ( "$d/obj/Vtriad_life_top" "$v" "$d/cov_$i.dat" > "$d/sim_$i.txt" 2> "$d/err_$i.txt" </dev/null || true ) &
  done
  wait
  cat "$d"/err_*.txt | head -5
  awk '/^maps/{m+=$2; x+=$4; c+=$6} END{printf "   chips %d mismatches %d cycles %d\n", m, x, c}' "$d"/sim_*.txt
  verilator_coverage --write "$d/cov.dat" "$d"/cov_*.dat > /dev/null </dev/null
  rm -f "$d"/cov_*.dat
done
PYTHONPATH=model python model/analysis/rtl_life_vectors.py report "$root" "$out" || rc=1
exit $rc
