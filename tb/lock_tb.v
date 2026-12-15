`timescale 1ns/1ps
// Lockstep check of the optional clock gating (phase 12): two triad_bisr_top instances, a on the
// free clock and b on the gated one (CLK_GATE = 1), both with SKIP_CLEAN = SKIP_CLEAN, sharing
// every input.  At every falling clock edge all top outputs, the macro pins and the controller
// state are compared with !==; a sticky `mismatch` flag records the first difference.
// FORCE_EN = 1 is the negative control: b's gate enable is forced to bist_busy (without
// bist_start and the trailing busy_q cycle), which must produce a mismatch.
module lock_tb #(
    parameter AW = 8, parameter DW = 24,
    parameter PBITS = 4, parameter R = 2, parameter NBG = 1,
    parameter SKIP_CLEAN = 0, parameter FORCE_EN = 0,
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
    output reg         mismatch,
    output reg         clk
);
    initial clk = 1'b0;
    always #20 clk = ~clk;
    initial mismatch = 1'b0;

    triad_bisr_top #(.AW(AW), .DW(DW), .PBITS(PBITS), .R(R), .NBG(NBG),
                     .SKIP_CLEAN(SKIP_CLEAN), .CLK_GATE(0)) u_a (
        .clk(clk), .rst_n(rst_n), .bist_start(bist_start), .cfg_k(cfg_k),
        .bist_busy(bist_busy), .bist_done(bist_done), .bist_pass(bist_pass),
        .stat_fail_code(stat_fail_code), .stat_ecc_words(stat_ecc_words),
        .stat_spare_words(stat_spare_words),
        .req_en(req_en), .req_we(req_we), .req_addr(req_addr), .req_wdata(req_wdata),
        .rdata(rdata), .rvalid(rvalid), .rd_ce(rd_ce), .rd_ue(rd_ue),
        .sig_shift(sig_shift), .sig_in(sig_in), .sig_out(sig_out));

    wire        b_busy, b_done, b_pass, b_rvalid, b_rd_ce, b_rd_ue, b_sig_out;
    wire [1:0]  b_code;
    wire [5:0]  b_ecc;
    wire [QW-1:0] b_spares;
    wire [DW-1:0] b_rdata;

    triad_bisr_top #(.AW(AW), .DW(DW), .PBITS(PBITS), .R(R), .NBG(NBG),
                     .SKIP_CLEAN(SKIP_CLEAN), .CLK_GATE(1)) u_b (
        .clk(clk), .rst_n(rst_n), .bist_start(bist_start), .cfg_k(cfg_k),
        .bist_busy(b_busy), .bist_done(b_done), .bist_pass(b_pass),
        .stat_fail_code(b_code), .stat_ecc_words(b_ecc), .stat_spare_words(b_spares),
        .req_en(req_en), .req_we(req_we), .req_addr(req_addr), .req_wdata(req_wdata),
        .rdata(b_rdata), .rvalid(b_rvalid), .rd_ce(b_rd_ce), .rd_ue(b_rd_ue),
        .sig_shift(sig_shift), .sig_in(sig_in), .sig_out(b_sig_out));

    always @(negedge clk) begin
        if (rst_n) begin
            if (bist_busy      !== b_busy
             || bist_done      !== b_done
             || bist_pass      !== b_pass
             || stat_fail_code !== b_code
             || stat_ecc_words !== b_ecc
             || stat_spare_words !== b_spares
             || rdata          !== b_rdata
             || rvalid         !== b_rvalid
             || rd_ce          !== b_rd_ce
             || rd_ue          !== b_rd_ue
             || sig_out        !== b_sig_out
             || u_a.s_csb      !== u_b.s_csb
             || u_a.s_web      !== u_b.s_web
             || u_a.s_addr     !== u_b.s_addr
             || u_a.s_din      !== u_b.s_din
             || u_a.u_ctrl.state !== u_b.u_ctrl.state) begin
                if (!mismatch) $display("LOCKSTEP MISMATCH at %0t", $time);
                mismatch <= 1'b1;
            end
        end
    end

    generate if (FORCE_EN != 0) begin : g_neg
        // negative control: the enable without bist_start and the trailing busy_q cycle
        initial force u_b.g_cg.u_cg.en = b_busy;
    end endgenerate
endmodule
