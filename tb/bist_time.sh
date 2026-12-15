#!/usr/bin/env bash
# BIST time in clock cycles, measured on the RTL with the Verilator harness of the mass regression.
# Run inside WSL from the mirror, after `source tools/env.sh`:
#   bash tb/bist_time.sh [seed]
# Per configuration: one fault-free memory, then random fault maps from the generator of tb/mass.sh
# (one shard, 0 to 24 defects).  A cycle count is the number of clock periods from the one in which
# bist_start is sampled until bist_done is high; every map is also checked against the golden model.
#   BIST_CFGS="AW DW PBITS R NBG maps;..."   configurations of the current RTL
#   BIST_VFLAGS="..."                        extra Verilator flags for the current RTL (e.g.
#                                          "-GSKIP_CLEAN=1 -GCLK_GATE=1")
#   BIST_LABEL=<name>                        tree directory and meta "rtl" field of the current
#                                          RTL (default "current")
#   BIST_REF=<commit>                        also measure the RTL of that commit (empty: skip)
#   BIST_REF_CFGS="PBITS R NBG maps;..."     its configurations (256 x 24 only)
# PBITS=1 at AW=8 (128-word partitions) is outside the supported range: the 7-bit word counters of
# alloc_enum wrap at 128.  The run that shows it (exits non-zero by design):
#   BIST_DIR=build/bist_time_w128 BIST_REF= BIST_OUT=build/export/verification/window128_check.csv \
#     BIST_CFGS="8 24 1 2 6 200" bash tb/bist_time.sh
# The reference RTL and its harness are taken with `git archive` from the repository on the Windows
# drive (build/.src_path).  Writes build/bist_time/<rtl>/<config>/ and
# build/export/verification/bist_time.csv; exits non-zero on any mismatch.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
top="$PWD"
seed="${1:-20261127}"
root="$top/${BIST_DIR:-build/bist_time}"
cfgs="${BIST_CFGS:-8 24 2 2 6 1000;8 24 3 2 6 1000;8 24 4 2 6 1000;8 24 4 2 1 1000;8 32 4 2 6 1000;12 32 8 8 1 20}"
ref="${BIST_REF-bfc05d1}"
ref_cfgs="${BIST_REF_CFGS:-4 2 6 1000;4 2 1 1000}"
label="${BIST_LABEL:-current}"
VFLAGS="--cc --exe --build -j 8 --no-timing --coverage-line --coverage-toggle --public-flat-rw -O3 -Wno-fatal -Wno-DECLFILENAME -Wno-MULTIDRIVEN"
rm -rf "$root"; mkdir -p "$root"

vectors() {  # dir aw dw pbits rows maps
  PYTHONPATH="$top/model" python "$top/model/analysis/rtl_mass_vectors.py" gen --aw "$2" --dw "$3" --maxdefects 24 \
    --pbits "$4" --rows "$5" --maps "$6" --shards 1 --seed "$seed" --out "$1" > "$1/gen.log" </dev/null
  python "$top/model/analysis/bist_time.py" clean --pbits "$4" > "$1/vec.txt"
  cat "$1/vec_00.txt" >> "$1/vec.txt"
}
simulate() {  # dir
  ( "$1/obj/Vtriad_bisr_top" "$1/vec.txt" "$1/cov.dat" "$1/trace.txt" > "$1/sim.txt" 2> "$1/err.txt" </dev/null || true ) &
}

IFS=";" read -ra list <<< "$cfgs"
for cfg in "${list[@]}"; do
  set -- $cfg
  name="a${1}d${2}p${3}r${4}n${5}"; d="$root/$label/$name"; mkdir -p "$d"
  echo "== $label $name: $6 maps =="
  python model/analysis/bist_time.py patch tb/verilator/mass_main.cpp "$d/mass_main.cpp"
  verilator $VFLAGS ${BIST_VFLAGS:-} -GAW="$1" -GDW="$2" -GPBITS="$3" -GR="$4" -GNBG="$5" \
    -CFLAGS "-O2 -DAW=$1 -DDW=$2 -DPBITS=$3 -DNROWS=$4" --top-module triad_bisr_top --Mdir "$d/obj" \
    tb/sram_fault_model.v rtl/ecc30_24.v rtl/ecc39_32.v rtl/triad_datapath.v rtl/mbist_march.v rtl/alloc_enum.v \
    rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit.v rtl/triad_mem.v rtl/triad_bisr_top.v "$d/mass_main.cpp" \
    > "$d/build.log" 2>&1 </dev/null || { tail -30 "$d/build.log"; exit 2; }
  vectors "$d" "$1" "$2" "$3" "$4" "$6"
  printf '{"rtl": "%s", "config": "%s", "aw": %s, "dw": %s, "pbits": %s, "R": %s, "nbg": %s, "seed": %s, "maps": %s}\n' \
    "$label" "$name" "$1" "$2" "$3" "$4" "$5" "$seed" "$6" > "$d/meta.json"
  simulate "$d"
done

if [ -n "$ref" ]; then
  src="$root/$ref/src"; mkdir -p "$src"
  git -c safe.directory='*' -C "$(cat build/.src_path)" archive "$ref" rtl tb/sram_fault_model.v tb/verilator/mass_main.cpp \
    | tar -x -C "$src"
  IFS=";" read -ra list <<< "$ref_cfgs"
  for cfg in "${list[@]}"; do
    set -- $cfg
    name="a8d24p${1}r${2}n${3}"; d="$root/$ref/$name"; mkdir -p "$d"
    echo "== $ref $name: $4 maps =="
    python model/analysis/bist_time.py patch "$src/tb/verilator/mass_main.cpp" "$d/mass_main.cpp"
    ( cd "$src" && verilator $VFLAGS -GPBITS="$1" -GR="$2" -GNBG="$3" -CFLAGS "-O2 -DPBITS=$1 -DNROWS=$2" \
        --top-module triad_bisr_top --Mdir "$d/obj" tb/sram_fault_model.v rtl/ecc30_24.v rtl/triad_datapath.v \
        rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/triad_bisr_top.v "$d/mass_main.cpp" \
        > "$d/build.log" 2>&1 </dev/null ) || { tail -30 "$d/build.log"; exit 2; }
    vectors "$d" 8 24 "$1" "$2" "$4"
    printf '{"rtl": "%s", "config": "%s", "aw": 8, "dw": 24, "pbits": %s, "R": %s, "nbg": %s, "seed": %s, "maps": %s}\n' \
      "$ref" "$name" "$1" "$2" "$3" "$seed" "$4" > "$d/meta.json"
    simulate "$d"
  done
fi
wait
cat "$root"/*/*/err.txt | head -5
python model/analysis/bist_time.py report "$root" "${BIST_OUT:-build/export/verification/bist_time.csv}"
