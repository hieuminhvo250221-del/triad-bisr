`timescale 1ns/1ps
// Memory wrapper with the second read port of the macro exposed (port 1 runs on the same clock).
// Real sky130 OpenRAM macros for 256 x 32 and 512 x 32 physical bits; any other (AW, PW)
// instantiates triad_mem_generic2 (simulation model in tb/sram_fault_model.v, blackbox in flow/common).
module triad_mem2 #(
    parameter AW = 8,    // address bits (2**AW words)
    parameter PW = 32    // physical data bits per word
) (
    input  wire           clk,
    input  wire           csb,
    input  wire           web,
    input  wire [AW-1:0]  addr,
    input  wire [PW-1:0]  din,
    output wire [PW-1:0]  dout,
    input  wire           csb1,
    input  wire [AW-1:0]  addr1,
    output wire [PW-1:0]  dout1
);
    generate
        if (AW == 8 && PW == 32) begin : g_real
            sky130_sram_1kbyte_1rw1r_32x256_8 u_sram (
                .clk0(clk), .csb0(csb), .web0(web), .wmask0(4'hF), .addr0(addr),
                .din0(din), .dout0(dout),
                .clk1(clk), .csb1(csb1), .addr1(addr1), .dout1(dout1));
        end else if (AW == 9 && PW == 32) begin : g_real512
            sky130_sram_2kbyte_1rw1r_32x512_8 u_sram (
                .clk0(clk), .csb0(csb), .web0(web), .wmask0(4'hF), .addr0(addr),
                .din0(din), .dout0(dout),
                .clk1(clk), .csb1(csb1), .addr1(addr1), .dout1(dout1));
        end else begin : g_generic
            triad_mem_generic2 #(.AW(AW), .PW(PW)) u_sram (
                .clk(clk), .csb(csb), .web(web), .addr(addr), .din(din), .dout(dout),
                .csb1(csb1), .addr1(addr1), .dout1(dout1));
        end
    endgenerate
endmodule
