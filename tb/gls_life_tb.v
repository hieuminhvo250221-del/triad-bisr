`timescale 1ns/1ps
// Gate-level simulation top: the routed triad_life_top netlist (module defaults: AW=8, DW=24, PBITS=4, R=2)
// with the fault-injectable macro model.  The macro is one cell with an escaped name that VPI cannot reach,
// so the test goes through a Verilog hierarchical reference: inj_en loads stuck-at masks, flip_en flips stored
// bits (soft errors), mem_q returns the stored word of rd_addr.
module gls_life_tb (
    input  wire        rst_n,
    input  wire        bist_start,
    input  wire [4:0]  cfg_k,
    output wire        bist_busy,
    output wire        bist_done,
    output wire        bist_pass,
    output wire [1:0]  stat_fail_code,
    output wire [5:0]  stat_ecc_words,
    output wire [2:0]  stat_spare_words,
    input  wire        req_en,
    input  wire        req_we,
    input  wire [7:0]  req_addr,
    input  wire [23:0] req_wdata,
    output wire [23:0] rdata,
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
    output wire [7:0]  ev_addr,
    output wire [7:0]  stat_soft,
    output wire [2:0]  stat_promoted,
    output wire [8:0]  stat_ecc_field,
    output wire        budget_alarm,
    output wire        scrub_ue,
    output wire [7:0]  scrub_ue_addr,
    output reg         clk
);
    initial clk = 1'b0;
    always #20 clk = ~clk;

    triad_life_top dut (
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

    reg         inj_en, flip_en;
    reg  [7:0]  inj_addr, flip_addr, rd_addr;
    reg  [31:0] inj_sa0, inj_sa1, flip_mask;
    initial begin inj_en = 1'b0; flip_en = 1'b0; rd_addr = 8'd0; end
    always @(posedge inj_en) begin
        dut.\u_mem.g_real.u_sram .u_core.sa0[inj_addr] = inj_sa0;
        dut.\u_mem.g_real.u_sram .u_core.sa1[inj_addr] = inj_sa1;
    end
    always @(posedge flip_en)
        dut.\u_mem.g_real.u_sram .u_core.mem[flip_addr] = dut.\u_mem.g_real.u_sram .u_core.mem[flip_addr] ^ flip_mask;
    wire [31:0] mem_q = dut.\u_mem.g_real.u_sram .u_core.mem[rd_addr];
endmodule
