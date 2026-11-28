`timescale 1ns/1ps
// Simulation top: TRIAD-M with the fault-injectable macro models and a free-running 25 MHz clock.
// PRESET selects the memories: 0 = 512 + 256 + 256 words, 1 = 256 + 256 words, 2 = 256 words.
module multi_tb #(
    parameter PRESET = 0,
    parameter R      = 2,
    parameter NBG    = 1,
    parameter DW     = 24,
    parameter WBITS  = 4,
    parameter NM     = (PRESET == 0) ? 3 : (PRESET == 1) ? 2 : 1,
    parameter VAW    = (PRESET == 0) ? 10 : (PRESET == 1) ? 9 : 8,
    parameter AWMAX  = (PRESET == 0) ? 9 : 8,
    parameter [8*NM-1:0]  AWS   = (PRESET == 0) ? {8'd8, 8'd8, 8'd9} : (PRESET == 1) ? {8'd8, 8'd8} : {8'd8},
    parameter [16*NM-1:0] BASES = (PRESET == 0) ? {16'd768, 16'd512, 16'd0} : (PRESET == 1) ? {16'd256, 16'd0} : {16'd0},
    parameter QW     = (R < 8) ? 3 : 4
) (
    input  wire        rst_n,
    input  wire        bist_start,
    input  wire [4:0]  cfg_k,
    output wire        bist_busy,
    output wire        bist_done,
    output wire        bist_pass,
    output wire [1:0]  stat_fail_code,
    output wire [5:0]  stat_ecc_words,
    output wire [QW-1:0] stat_spare_words,
    input  wire [NM-1:0]       req_en,
    input  wire [NM-1:0]       req_we,
    input  wire [NM*AWMAX-1:0] req_addr,
    input  wire [NM*DW-1:0]    req_wdata,
    output wire [NM*DW-1:0]    rdata,
    output wire [NM-1:0]       rvalid,
    output wire [NM-1:0]       rd_ce,
    output wire [NM-1:0]       rd_ue,
    input  wire        sig_shift,
    input  wire        sig_in,
    output wire        sig_out,
    output reg         clk
);
    initial clk = 1'b0;
    always #20 clk = ~clk;

    triad_multi_top #(.NM(NM), .VAW(VAW), .AWMAX(AWMAX), .AWS(AWS), .BASES(BASES), .DW(DW),
                      .WBITS(WBITS), .R(R), .NBG(NBG)) dut (
        .clk(clk), .rst_n(rst_n), .bist_start(bist_start), .cfg_k(cfg_k),
        .bist_busy(bist_busy), .bist_done(bist_done), .bist_pass(bist_pass),
        .stat_fail_code(stat_fail_code), .stat_ecc_words(stat_ecc_words), .stat_spare_words(stat_spare_words),
        .req_en(req_en), .req_we(req_we), .req_addr(req_addr), .req_wdata(req_wdata),
        .rdata(rdata), .rvalid(rvalid), .rd_ce(rd_ce), .rd_ue(rd_ue),
        .sig_shift(sig_shift), .sig_in(sig_in), .sig_out(sig_out));
endmodule
