#!/usr/bin/env bash
# Synthesis sweep of TRIAD-M (same recipe and library as synth.sh, memories blackboxed), collected
# into one CSV, NBG = 6:
#   bash flow/yosys/synth_multi.sh [out.csv]
# Columns: config,memories,r,module,area_um2,cells,ffs,instances  (flow/yosys/area_csv.py; the TOTAL
# row is the whole hierarchy).  Configurations:
#   triad_multi_top for {256}, {256,256}, {512,256,256}, {256x4} with R = 2 and 4, {512,256,256} with R = 6
#   triad_bisr_top as independent references: AW=8 PBITS=4 and AW=9 PBITS=5 with R = 1, 2 and 4
# REPARSE=1 skips the synthesis of configurations whose report already exists in build/yosys/.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../tools/env.sh"
out_csv="${1:-$TRIAD_BUILD/export/ppa/synth_multi.csv}"
lib="$PDK_ROOT/$PDK/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
cd "$TRIAD_ROOT"
mkdir -p "$(dirname "$out_csv")"
echo "config,memories,r,module,area_um2,cells,ffs,instances" > "$out_csv"
nbg=6

synth() {  # <name> <read-and-chparam script lines> <top>
  local out="$TRIAD_BUILD/yosys/$1"; mkdir -p "$out"
  if [ -z "${REPARSE:-}" ] || [ ! -f "$out/area.rpt" ]; then
    cat > "$out/synth.ys" <<EOF
read_verilog flow/common/sram_blackbox.v
$2
hierarchy -check -top $3
synth -top $3
dfflibmap -liberty $lib
abc -liberty $lib
opt_clean -purge
tee -o $out/area.rpt stat -liberty $lib
write_verilog -noattr $out/netlist.v
EOF
    yosys -q -l "$out/yosys.log" "$out/synth.ys" </dev/null
  fi
}

multi() {  # <words joined by +> <R>
  local wl="$1" r="$2" base=0 awshex="" baseshex="" awmax=0 nm=0 n aw
  IFS="+" read -ra words <<< "$wl"
  for n in "${words[@]}"; do
    aw=$(python3 -c "print(($n).bit_length()-1)")
    awshex=$(printf '%02x' "$aw")$awshex
    baseshex=$(printf '%04x' "$base")$baseshex
    [ "$aw" -gt "$awmax" ] && awmax=$aw
    base=$((base + n)); nm=$((nm + 1))
  done
  local vaw name="multi_${wl//+/_}_r$r"
  vaw=$(python3 -c "print(($base).bit_length()-1)")
  synth "$name" "read_verilog rtl/ecc30_24.v rtl/ecc39_32.v rtl/triad_mdp.v rtl/spare_pool.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit.v rtl/triad_mem.v rtl/triad_multi_top.v
chparam -set NM $nm -set VAW $vaw -set AWMAX $awmax -set AWS $((8*nm))'h$awshex -set BASES $((16*nm))'h$baseshex -set DW 24 -set WBITS 4 -set R $r -set NBG $nbg triad_multi_top" triad_multi_top
  python3 flow/yosys/area_csv.py "$TRIAD_BUILD/yosys/$name/area.rpt" "$name,$wl,$r" >> "$out_csv"
  echo "done $name"
}

single() {  # <AW> <PBITS> <R>
  local name="single_aw$1_p$2_r$3"
  synth "$name" "read_verilog rtl/ecc30_24.v rtl/ecc39_32.v rtl/triad_datapath.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit.v rtl/triad_mem.v rtl/triad_bisr_top.v
chparam -set AW $1 -set DW 24 -set PBITS $2 -set R $3 -set NBG $nbg triad_bisr_top" triad_bisr_top
  python3 flow/yosys/area_csv.py "$TRIAD_BUILD/yosys/$name/area.rpt" "$name,$((1 << $1)),$3" >> "$out_csv"
  echo "done $name"
}

for r in 2 4; do
  for wl in 256 256+256 512+256+256 256+256+256+256; do multi "$wl" "$r"; done
done
multi 512+256+256 6
for aw_p in "8 4" "9 5"; do
  for r in 1 2 4; do single $aw_p $r; done
done
echo "wrote $out_csv"
