#!/usr/bin/env bash
# Verilator mass regression of TRIAD-M against the multi-memory golden model, with coverage of
# the three new RTL files.  Run inside WSL from the mirror, after `source tools/env.sh`:
#   bash tb/mass_multi.sh [seed]
# MULTI_RUNS="words|R|NBG|maps[|single];..." overrides the runs (words joined by +); a trailing
# "single" (one memory only) also runs the same vectors on triad_bisr_top (PBITS=4) and requires
# the same total cycle count.  Default runs:
#   512+256+256 R=2 NBG=1 20000 maps; 512+256+256 R=4 NBG=1 5000; 256+256 R=2 NBG=6 5000;
#   256 R=2 NBG=1 20000 (also on triad_bisr_top).
# Writes build/mass_multi/<config>/ and build/export/verification/rtl_mass_multi.csv (MASS_MULTI_OUT
# overrides the directory); exits non-zero on any mismatch.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
seed="${1:-20261127}"
jobs=6   # the shard count is part of the random seed
root="${MASS_MULTI_DIR:-build/mass_multi}"
out="${MASS_MULTI_OUT:-build/export/verification}"
RTLC="rtl/ecc30_24.v rtl/ecc39_32.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit.v rtl/triad_mem.v"
RTL="${MASS_MULTI_RTL:-$RTLC rtl/triad_mdp.v rtl/spare_pool.v rtl/triad_multi_top.v}"
RTL1="rtl/ecc30_24.v rtl/ecc39_32.v rtl/triad_datapath.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit.v rtl/triad_mem.v rtl/triad_bisr_top.v"
VF="--cc --exe --build -j $jobs --no-timing --coverage-line --coverage-toggle --public-flat-rw -O3 -Wno-fatal -Wno-DECLFILENAME -Wno-MULTIDRIVEN"
mkdir -p "$root"
rc=0
runs="${MULTI_RUNS:-512+256+256|2|1|20000;512+256+256|4|1|5000;256+256|2|6|5000;256|2|1|20000|single}"
IFS=";" read -ra list <<< "$runs"
for run in "${list[@]}"; do
  IFS="|" read -r wl rows nbg maps extra <<< "$run"
  IFS="+" read -ra words <<< "$wl"
  nm=${#words[@]}
  name="m${wl//+/_}r${rows}n${nbg}"
  d="$root/$name"; rm -rf "$d"; mkdir -p "$d"
  base=0; defs=""; awshex=""; baseshex=""; awmax=0
  for i in "${!words[@]}"; do
    n=${words[$i]}; aw=$(python3 -c "print(($n).bit_length()-1)")
    case $aw in 8) sc=g_real ;; 9) sc=g_real512 ;; *) sc=g_generic ;; esac
    defs="$defs -DAWM$i=$aw -DBASE$i=$base -DSC$i=$sc"
    awshex=$(printf '%02x' "$aw")$awshex
    baseshex=$(printf '%04x' "$base")$baseshex
    [ "$aw" -gt "$awmax" ] && awmax=$aw
    base=$((base + n))
  done
  vaw=$(python3 -c "print(($base).bit_length()-1)")
  echo "== $name: $maps maps, $nm memories, VAW=$vaw =="
  verilator $VF -GNM=$nm -GVAW=$vaw -GAWMAX=$awmax "-GAWS=$((8*nm))'h$awshex" "-GBASES=$((16*nm))'h$baseshex" \
    -GDW=24 -GWBITS=4 -GR="$rows" -GNBG="$nbg" \
    -CFLAGS "-O2 -DNM=$nm -DAWMAX=$awmax -DR=$rows -DVAW=$vaw $defs" \
    --top-module triad_multi_top --Mdir "$d/obj" tb/sram_fault_model.v $RTL tb/verilator/mass_multi_main.cpp \
    > "$d/build.log" 2>&1 </dev/null || { tail -30 "$d/build.log"; exit 2; }
  PYTHONPATH=model python model/analysis/rtl_mass_multi_vectors.py gen --words ${words[*]} --rows "$rows" \
    --maps "$maps" --shards "$jobs" --seed "$seed" --out "$d" > "$d/gen.log" </dev/null
  for v in "$d"/vec_*.txt; do
    i="${v##*vec_}"; i="${i%.txt}"
    ( "$d/obj/Vtriad_multi_top" "$v" "$d/cov_$i.dat" > "$d/sim_$i.txt" 2> "$d/err_$i.txt" </dev/null || true ) &
  done
  wait
  cat "$d"/err_*.txt | head -5
  awk '{m+=$2; x+=$4; c+=$6} END{printf "   maps %d mismatches %d cycles %d\n", m, x, c}' "$d"/sim_*.txt
  verilator_coverage --write "$d/cov.dat" "$d"/cov_*.dat > /dev/null </dev/null
  rm -f "$d"/cov_*.dat
  if [ "${extra:-}" = "single" ]; then
    s="$d/single"; mkdir -p "$s"
    verilator $VF -GAW=8 -GDW=24 -GPBITS=4 -GR="$rows" -GNBG="$nbg" \
      -CFLAGS "-O2 -DAW=8 -DDW=24 -DPBITS=4 -DNROWS=$rows" \
      --top-module triad_bisr_top --Mdir "$s/obj" tb/sram_fault_model.v $RTL1 tb/verilator/mass_main.cpp \
      > "$s/build.log" 2>&1 </dev/null || { tail -30 "$s/build.log"; exit 2; }
    for v in "$d"/vec_*.txt; do
      i="${v##*vec_}"; i="${i%.txt}"
      ( "$s/obj/Vtriad_bisr_top" "$v" "$s/cov_$i.dat" > "$s/sim_$i.txt" 2> "$s/err_$i.txt" </dev/null || true ) &
    done
    wait
    cat "$s"/err_*.txt | head -5
    single=$(awk '{m+=$2; x+=$4; c+=$6} END{printf "maps %d mismatches %d cycles %d", m, x, c}' "$s"/sim_*.txt)
    multi=$(awk '{m+=$2; x+=$4; c+=$6} END{printf "maps %d mismatches %d cycles %d", m, x, c}' "$d"/sim_*.txt)
    echo "   triad_bisr_top: $single"
    echo "   triad_multi_top: $multi"
    if [ "$single" != "$multi" ]; then echo "   NM=1: the two tops differ"; rc=1; fi
    for f in "$d"/sim_*.txt; do cmp -s "$f" "$s/$(basename "$f")" || { echo "   NM=1: $(basename "$f") differs"; rc=1; }; done
  fi
done
PYTHONPATH=model python model/analysis/rtl_mass_multi_vectors.py report "$root" "$out" || rc=1
exit $rc
