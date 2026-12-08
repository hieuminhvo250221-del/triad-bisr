#!/usr/bin/env bash
# E3: logic area of triad_bisr_top against memory size (E3a) and against the number of spare words (E3b).
#   bash flow/yosys/scale.sh [out_dir]          default out_dir = $TRIAD_BUILD/export/ppa
# Same recipe and library as flow/yosys/synth.sh (memory blackboxed, NBG=6); every configuration is synthesised from the
# current RTL in its own directory build/yosys/scale_*.  REPARSE=1 only re-reads those reports; JOBS sets the parallelism.
# Writes synth_scaling.csv, synth_scaling_notes.txt (E3a: AW in 8 10 12, window 16 32 64, R 2 8, DW 24 32) and
# synth_r_sweep.csv (E3b: AW=8 DW=24 PBITS=4, R in 1 2 4 8), see flow/yosys/scale_csv.py.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../tools/env.sh"
out_dir="${1:-$TRIAD_BUILD/export/ppa}"
jobs="${JOBS:-6}"
lib="$PDK_ROOT/$PDK/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
cd "$TRIAD_ROOT"
mkdir -p "$out_dir"

synth_one() {  # aw dw pbits r
  local aw=$1 dw=$2 pb=$3 r=$4
  local out="$TRIAD_BUILD/yosys/scale_a${aw}d${dw}p${pb}r${r}"
  mkdir -p "$out"
  if [ -n "${REPARSE:-}" ] && [ -f "$out/area.rpt" ]; then return 0; fi
  rm -f "$out/area.rpt" "$out/error.txt"
  cat > "$out/synth.ys" <<EOF
read_verilog flow/common/sram_blackbox.v
read_verilog rtl/ecc30_24.v rtl/ecc39_32.v rtl/triad_datapath.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit.v rtl/triad_mem.v rtl/triad_bisr_top.v
chparam -set AW $aw -set DW $dw -set PBITS $pb -set R $r -set NBG 6 triad_bisr_top
hierarchy -check -top triad_bisr_top
synth -top triad_bisr_top
dfflibmap -liberty $lib
abc -liberty $lib
opt_clean -purge
tee -o $out/area.rpt stat -liberty $lib
EOF
  if ! yosys -q -l "$out/yosys.log" "$out/synth.ys" </dev/null > "$out/stdout.txt" 2>&1; then
    grep -m1 -i "error" "$out/yosys.log" > "$out/error.txt" || echo "yosys failed" > "$out/error.txt"
  fi
}
export -f synth_one
export TRIAD_BUILD lib

{
  for aw in 8 10 12; do for win in 16 32 64; do
    wb=$(python3 -c "import math;print(int(math.log2($win)))"); pb=$((aw - wb))
    for r in 2 8; do for dw in 24 32; do echo "$aw $dw $pb $r"; done; done
  done; done
  for r in 1 2 4 8; do echo "8 24 4 $r"; done
} | sort -u > "$out_dir/.scale_configs"
xargs -P "$jobs" -L 1 bash -c 'synth_one $0 $1 $2 $3' < "$out_dir/.scale_configs"
python3 flow/yosys/scale_csv.py "$TRIAD_BUILD/yosys" "$out_dir"
rm -f "$out_dir/.scale_configs"
