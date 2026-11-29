`timescale 1ns/1ps
/// sta-blackbox
// Black-box view of the OpenRAM macro for synthesis (the real views come from the PDK: LEF, GDS, .lib).
// A stub carries no logic, so its ports are unused/undriven by definition.
/* verilator lint_off UNUSED */
/* verilator lint_off UNDRIVEN */
/* verilator lint_off DECLFILENAME */
(* blackbox *)
module sky130_sram_1kbyte_1rw1r_32x256_8 (
`ifdef USE_POWER_PINS
    inout         vccd1,
    inout         vssd1,
`endif
    input         clk0,
    input         csb0,
    input         web0,
    input  [3:0]  wmask0,
    input  [7:0]  addr0,
    input  [31:0] din0,
    output [31:0] dout0,
    input         clk1,
    input         csb1,
    input  [7:0]  addr1,
    output [31:0] dout1
);
endmodule

(* blackbox *)
module sky130_sram_2kbyte_1rw1r_32x512_8 (
`ifdef USE_POWER_PINS
    inout         vccd1,
    inout         vssd1,
`endif
    input         clk0,
    input         csb0,
    input         web0,
    input  [3:0]  wmask0,
    input  [8:0]  addr0,
    input  [31:0] din0,
    output [31:0] dout0,
    input         clk1,
    input         csb1,
    input  [8:0]  addr1,
    output [31:0] dout1
);
endmodule

// Black-box view of triad_mem_generic: the module rtl/triad_mem.v instantiates for every
// (AW, PW) configuration other than the taped-out 256 x 32 macro.
(* blackbox *)
module triad_mem_generic #(
    parameter AW = 8,
    parameter PW = 32
) (
    input             clk,
    input             csb,
    input             web,
    input      [AW-1:0] addr,
    input      [PW-1:0] din,
    output     [PW-1:0] dout
);
endmodule
// Black-box view of triad_mem_generic2: dual-port variant used by rtl/triad_mem2.v.
(* blackbox *)
module triad_mem_generic2 #(
    parameter AW = 8,
    parameter PW = 32
) (
    input             clk,
    input             csb,
    input             web,
    input      [AW-1:0] addr,
    input      [PW-1:0] din,
    output     [PW-1:0] dout,
    input             csb1,
    input      [AW-1:0] addr1,
    output     [PW-1:0] dout1
);
endmodule
/* verilator lint_on DECLFILENAME */
/* verilator lint_on UNDRIVEN */
/* verilator lint_on UNUSED */
