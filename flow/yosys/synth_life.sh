#!/usr/bin/env bash
# Area of TRIAD-L against the single-memory wrapper (same recipe and library as synth.sh, memory blackboxed):
#   bash flow/yosys/synth_life.sh [out.csv]
# Columns: config,design,pbits,r,module,area_um2,cells,ffs,instances (flow/yosys/area_csv.py).  AW=8 DW=24 NBG=6 (the layout configuration).
# REPARSE=1 only re-reads the reports already in build/yosys/.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../tools/env.sh"
out_csv="${1:-$TRIAD_BUILD/export/ppa/synth_life.csv}"
lib="$PDK_ROOT/$PDK/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
cd "$TRIAD_ROOT"
mkdir -p "$(dirname "$out_csv")"
echo "config,design,pbits,r,module,area_um2,cells,ffs,instances" > "$out_csv"
ecc="rtl/ecc30_24.v rtl/ecc39_32.v"
core="rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit.v"
for pr in "4 2" "3 4"; do
  set -- $pr
  for design in triad_bisr_top triad_life_top; do
    if [ "$design" = triad_bisr_top ]; then files="$ecc rtl/triad_datapath.v $core rtl/triad_mem.v rtl/triad_bisr_top.v"
    else files="$ecc rtl/triad_ldp.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit_p.v rtl/scrub_ctrl.v rtl/triad_mem2.v rtl/triad_life_top.v"; fi
    name="${design}_p$1_r$2"
    out="$TRIAD_BUILD/yosys/$name"; mkdir -p "$out"
    if [ -z "${REPARSE:-}" ] || [ ! -f "$out/area.rpt" ]; then
      cat > "$out/synth.ys" <<EOF
read_verilog flow/common/sram_blackbox.v
read_verilog $files
chparam -set AW 8 -set DW 24 -set PBITS $1 -set R $2 -set NBG 6 $design
hierarchy -check -top $design
synth -top $design
dfflibmap -liberty $lib
abc -liberty $lib
opt_clean -purge
tee -o $out/area.rpt stat -liberty $lib
write_verilog -noattr $out/netlist.v
EOF
      yosys -q -l "$out/yosys.log" "$out/synth.ys" </dev/null
    fi
    python3 flow/yosys/area_csv.py "$out/area.rpt" "$name,$design,$1,$2" >> "$out_csv"
    echo "done $name"
  done
done
echo "wrote $out_csv"
