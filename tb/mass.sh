#!/usr/bin/env bash
# Verilator mass regression of the RTL against the golden model, with line and toggle coverage.
# Run inside WSL from the mirror, after `source tools/env.sh`:
#   bash tb/mass.sh [maps for PBITS=4 R=2] [maps for each other configuration] [seed] [jobs]
# MASS_CFGS="PBITS R NBG maps;..." overrides the configurations.
# Writes build/mass/<config>/ and build/export/verification/rtl_mass.csv; exits non-zero on any mismatch.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
main="${1:-100000}"; other="${2:-20000}"; seed="${3:-20261124}"; jobs="${4:-$(nproc)}"
RTL="rtl/ecc30_24.v rtl/triad_datapath.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/triad_bisr_top.v"
root="${MASS_DIR:-build/mass}"
mkdir -p "$root"
rc=0
# PBITS R NBG maps
cfgs="${MASS_CFGS:-4 2 1 $main;2 1 1 $other;3 4 1 $other;4 2 6 $other}"
IFS=";" read -ra list <<< "$cfgs"
for cfg in "${list[@]}"; do
  set -- $cfg
  d="$root/p$1r$2n$3"
  rm -rf "$d"; mkdir -p "$d"
  echo "== PBITS=$1 R=$2 NBG=$3: $4 maps =="
  verilator --cc --exe --build -j "$jobs" --no-timing --coverage-line --coverage-toggle --public-flat-rw -O3 \
    -Wno-fatal -Wno-DECLFILENAME -Wno-MULTIDRIVEN ${MASS_VFLAGS:-} \
    -GPBITS="$1" -GR="$2" -GNBG="$3" -CFLAGS "-O2 -DPBITS=$1 -DNROWS=$2" \
    --top-module triad_bisr_top --Mdir "$d/obj" tb/sram_fault_model.v ${MASS_RTL:-$RTL} tb/verilator/mass_main.cpp \
    > "$d/build.log" 2>&1 </dev/null || { tail -30 "$d/build.log"; exit 2; }
  PYTHONPATH=model python model/analysis/rtl_mass_vectors.py gen --pbits "$1" --rows "$2" --maps "$4" \
    --shards "$jobs" --seed "$seed" --out "$d" > "$d/gen.log" </dev/null
  for v in "$d"/vec_*.txt; do
    i="${v##*vec_}"; i="${i%.txt}"
    ( "$d/obj/Vtriad_bisr_top" "$v" "$d/cov_$i.dat" > "$d/sim_$i.txt" 2> "$d/err_$i.txt" </dev/null || true ) &
  done
  wait
  cat "$d"/err_*.txt | head -5
  awk '{m+=$2; x+=$4; c+=$6} END{printf "   maps %d mismatches %d cycles %d\n", m, x, c}' "$d"/sim_*.txt
  verilator_coverage --write "$d/cov.dat" "$d"/cov_*.dat > /dev/null </dev/null
  rm -f "$d"/cov_*.dat
done
PYTHONPATH=model python model/analysis/rtl_mass_vectors.py report "$root" "${MASS_OUT:-build/export/verification}" || rc=1
exit $rc
