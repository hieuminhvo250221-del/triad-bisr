`timescale 1ns/1ps
// Memory wrapper: the single-port SRAM behind the repair datapath.
// For the taped-out configuration (256 x 32 physical bits) this is the sky130 OpenRAM macro
// with port 1 tied off, exactly as the top level instantiated it before.  Any other
// (AW, PW) configuration instantiates triad_mem_generic, which is deliberately not part of
// rtl/: the testbench binds a fault-injectable simulation model and flow/common provides a
// blackbox for synthesis.
module triad_mem #(
    parameter AW = 8,    // address bits (2**AW words)
    parameter PW = 32    // physical data bits per word
) (
    input  wire           clk,
    input  wire           csb,
    input  wire           web,
    input  wire [AW-1:0]  addr,
    input  wire [PW-1:0]  din,
    output wire [PW-1:0]  dout
);
    generate
        if (AW == 8 && PW == 32) begin : g_real
            wire [31:0] dout1_nc;
            sky130_sram_1kbyte_1rw1r_32x256_8 u_sram (
                .clk0(clk), .csb0(csb), .web0(web), .wmask0(4'hF), .addr0(addr),
                .din0(din), .dout0(dout),
                .clk1(1'b0), .csb1(1'b1), .addr1(8'd0), .dout1(dout1_nc));
            wire unused = &{1'b0, dout1_nc};
        end else if (AW == 9 && PW == 32) begin : g_real512
            wire [31:0] dout1_nc;
            sky130_sram_2kbyte_1rw1r_32x512_8 u_sram (
                .clk0(clk), .csb0(csb), .web0(web), .wmask0(4'hF), .addr0(addr),
                .din0(din), .dout0(dout),
                .clk1(1'b0), .csb1(1'b1), .addr1(9'd0), .dout1(dout1_nc));
            wire unused = &{1'b0, dout1_nc};
        end else begin : g_generic
            triad_mem_generic #(.AW(AW), .PW(PW)) u_sram (
                .clk(clk), .csb(csb), .web(web), .addr(addr), .din(din), .dout(dout));
        end
    endgenerate
endmodule
