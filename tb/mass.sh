#!/usr/bin/env bash
# Verilator mass regression of the RTL against the golden model, with line and toggle coverage.
# Run inside WSL from the mirror, after `source tools/env.sh`:
#   bash tb/mass.sh [maps for PBITS=4 R=2] [maps for each other configuration] [seed] [jobs]
# MASS_CFGS="AW DW PBITS R NBG maps;..." overrides the configurations; the old four-field form
# "PBITS R NBG maps" means AW=8 DW=24.
# MASS_TOP (default triad_bisr_top) selects another top with the same parameters (e.g. triad_life_top with
# MASS_RTL naming its files); its copy of the C++ harness is made with the module name substituted.
# Writes build/mass/<config>/ and build/export/verification/rtl_mass.csv; exits non-zero on any mismatch.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
main="${1:-100000}"; other="${2:-20000}"; seed="${3:-20261124}"; jobs="${4:-10}"   # the shard count is part of the random seed: keep 10 to reproduce results/
RTL="rtl/ecc30_24.v rtl/ecc39_32.v rtl/triad_datapath.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit.v rtl/triad_mem.v rtl/triad_bisr_top.v"
root="${MASS_DIR:-build/mass}"
top="${MASS_TOP:-triad_bisr_top}"
mkdir -p "$root"
rc=0
# [AW DW] PBITS R NBG maps
cfgs="${MASS_CFGS:-4 2 1 $main;2 1 1 $other;3 4 1 $other;4 2 6 $other}"
IFS=";" read -ra list <<< "$cfgs"
for cfg in "${list[@]}"; do
  set -- $cfg
  if [ "$#" -eq 4 ]; then aw=8; dw=24; else aw=$1; dw=$2; shift 2; fi
  d="$root/a${aw}d${dw}p$1r$2n$3"
  rm -rf "$d"; mkdir -p "$d"
  echo "== AW=$aw DW=$dw PBITS=$1 R=$2 NBG=$3: $4 maps =="
  main_cpp=tb/verilator/mass_main.cpp
  if [ "$top" != triad_bisr_top ]; then
    main_cpp="$d/mass_main.cpp"; sed "s/triad_bisr_top/$top/g" tb/verilator/mass_main.cpp > "$main_cpp"
  fi
  verilator --cc --exe --build -j "$jobs" --no-timing --coverage-line --coverage-toggle --public-flat-rw -O3 \
    -Wno-fatal -Wno-DECLFILENAME -Wno-MULTIDRIVEN ${MASS_VFLAGS:-} \
    -GAW="$aw" -GDW="$dw" -GPBITS="$1" -GR="$2" -GNBG="$3" \
    -CFLAGS "-O2 -DAW=$aw -DDW=$dw -DPBITS=$1 -DNROWS=$2" \
    --top-module "$top" --Mdir "$d/obj" tb/sram_fault_model.v ${MASS_RTL:-$RTL} "$main_cpp" \
    > "$d/build.log" 2>&1 </dev/null || { tail -30 "$d/build.log"; exit 2; }
  PYTHONPATH=model python model/analysis/rtl_mass_vectors.py gen --aw "$aw" --dw "$dw" \
    --maxdefects "${MASS_DEFECTS:-24}" --pbits "$1" --rows "$2" --maps "$4" \
    --shards "$jobs" --seed "$seed" --out "$d" > "$d/gen.log" </dev/null
  for v in "$d"/vec_*.txt; do
    i="${v##*vec_}"; i="${i%.txt}"
    ( "$d/obj/V$top" "$v" "$d/cov_$i.dat" > "$d/sim_$i.txt" 2> "$d/err_$i.txt" </dev/null || true ) &
  done
  wait
  cat "$d"/err_*.txt | head -5
  awk '{m+=$2; x+=$4; c+=$6} END{printf "   maps %d mismatches %d cycles %d\n", m, x, c}' "$d"/sim_*.txt
  verilator_coverage --write "$d/cov.dat" "$d"/cov_*.dat > /dev/null </dev/null
  rm -f "$d"/cov_*.dat
done
PYTHONPATH=model python model/analysis/rtl_mass_vectors.py report "$root" "${MASS_OUT:-build/export/verification}" || rc=1
exit $rc
