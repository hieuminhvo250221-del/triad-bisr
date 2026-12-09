#!/usr/bin/env bash
# Area of TRIAD-SoC (recipe of synth_life.sh; the boot memory and the TRIAD memory are blackboxes):
#   bash flow/yosys/synth_soc.sh [out.csv]
# Columns: config,design,module,area_um2,cells,ffs,instances (flow/yosys/area_csv.py).  triad_life_top is AW=8 DW=32
# PBITS=4 R=2 NBG=6, as instantiated in triad_soc_top.  REPARSE=1 only re-reads the report in build/yosys/.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/../../tools/env.sh"
out_csv="${1:-$TRIAD_BUILD/export/ppa/synth_soc.csv}"
lib="$PDK_ROOT/$PDK/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib"
cd "$TRIAD_ROOT"
mkdir -p "$(dirname "$out_csv")"
out="$TRIAD_BUILD/yosys/triad_soc_top"; mkdir -p "$out"
files="rtl/ecc30_24.v rtl/ecc39_32.v rtl/triad_ldp.v rtl/mbist_march.v rtl/alloc_enum.v rtl/alloc_dp.v rtl/bisr_ctrl.v rtl/ecc_audit_p.v rtl/scrub_ctrl.v rtl/triad_mem2.v rtl/triad_life_top.v third_party/picorv32/picorv32.v rtl/soc_uart_tx.v rtl/soc_bridge.v rtl/soc_csr.v rtl/triad_soc_top.v"
cat > "$out/bootmem_bb.v" <<EOF
(* blackbox *)
module soc_bootmem #(parameter WORDS = 4096, parameter HEX = "") (
    input wire clk, input wire valid, input wire [11:0] addr, input wire [31:0] wdata, input wire [3:0] wstrb,
    output wire ready, output wire [31:0] rdata);
endmodule
EOF
cat > "$out/synth.ys" <<EOF
read_verilog flow/common/sram_blackbox.v
read_verilog $out/bootmem_bb.v
read_verilog $files
hierarchy -check -top triad_soc_top
synth -top triad_soc_top
dfflibmap -liberty $lib
abc -liberty $lib
opt_clean -purge
tee -o $out/area.rpt stat -liberty $lib
write_verilog -noattr $out/netlist.v
EOF
if [ -z "${REPARSE:-}" ] || [ ! -f "$out/area.rpt" ]; then
  yosys -q -l "$out/yosys.log" "$out/synth.ys" </dev/null
fi
echo "config,design,module,area_um2,cells,ffs,instances" > "$out_csv"
python3 flow/yosys/area_csv.py "$out/area.rpt" "soc,triad_soc_top" >> "$out_csv"
echo "wrote $out_csv"
