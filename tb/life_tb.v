`timescale 1ns/1ps
// Simulation top: TRIAD-L (triad_bisr_top + scrub) with the fault-injectable macro model and a
// free-running 25 MHz clock.
module life_tb #(
    parameter AW = 8, parameter DW = 24,
    parameter PBITS = 4, parameter R = 2, parameter NBG = 1,
    parameter QW = (R < 8) ? 3 : 4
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
    input  wire        req_en,
    input  wire        req_we,
    input  wire [AW-1:0] req_addr,
    input  wire [DW-1:0] req_wdata,
    output wire [DW-1:0] rdata,
    output wire        rvalid,
    output wire        rd_ce,
    output wire        rd_ue,
    input  wire        sig_shift,
    input  wire        sig_in,
    output wire        sig_out,
    input  wire        scrub_start,
    input  wire        cfg_promote,
    output wire        scrub_busy,
    output wire        scrub_done,
    output wire        ev_valid,
    output wire [1:0]  ev_kind,
    output wire [AW-1:0] ev_addr,
    output wire [7:0]  stat_soft,
    output wire [QW-1:0] stat_promoted,
    output wire [AW:0] stat_ecc_field,
    output wire        budget_alarm,
    output wire        scrub_ue,
    output wire [AW-1:0] scrub_ue_addr,
    output reg         clk
);
    initial clk = 1'b0;
    always #20 clk = ~clk;

    triad_life_top #(.AW(AW), .DW(DW), .PBITS(PBITS), .R(R), .NBG(NBG)) dut (
        .clk(clk), .rst_n(rst_n), .bist_start(bist_start), .cfg_k(cfg_k),
        .bist_busy(bist_busy), .bist_done(bist_done), .bist_pass(bist_pass),
        .stat_fail_code(stat_fail_code), .stat_ecc_words(stat_ecc_words), .stat_spare_words(stat_spare_words),
        .req_en(req_en), .req_we(req_we), .req_addr(req_addr), .req_wdata(req_wdata),
        .rdata(rdata), .rvalid(rvalid), .rd_ce(rd_ce), .rd_ue(rd_ue),
        .sig_shift(sig_shift), .sig_in(sig_in), .sig_out(sig_out),
        .scrub_start(scrub_start), .cfg_promote(cfg_promote), .scrub_busy(scrub_busy), .scrub_done(scrub_done),
        .ev_valid(ev_valid), .ev_kind(ev_kind), .ev_addr(ev_addr), .stat_soft(stat_soft),
        .stat_promoted(stat_promoted), .stat_ecc_field(stat_ecc_field), .budget_alarm(budget_alarm),
        .scrub_ue(scrub_ue), .scrub_ue_addr(scrub_ue_addr));
endmodule
