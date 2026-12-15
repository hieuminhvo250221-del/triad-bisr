`timescale 1ns/1ps
// Gate-level top for vector-based power (flow/power/vcd_power.sh): gls_tb with a 20 ns clock, the
// period of the layout constraint, so that toggle counts per cycle match the SDC clock, and a value
// change dump of the nets of the routed netlist that the test switches on (dump_on) at the start of
// the window it measures.  The simulation ends with the window.
module gls_power_tb (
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
    output reg         clk
);
    initial clk = 1'b0;
    always #10 clk = ~clk;

    reg           dump_on;
    reg [2047:0]  vcd_path;
    initial begin
        dump_on = 1'b0;
        if (!$value$plusargs("vcd=%s", vcd_path)) vcd_path = "power.vcd";
    end
    always @(posedge dump_on) begin
        $dumpfile(vcd_path);
        $dumpvars(2, dut);      // the netlist and the pins of its cells (OpenSTA annotates pins)
    end

    triad_bisr_top dut (
        .clk(clk), .rst_n(rst_n), .bist_start(bist_start), .cfg_k(cfg_k),
        .bist_busy(bist_busy), .bist_done(bist_done), .bist_pass(bist_pass),
        .stat_fail_code(stat_fail_code), .stat_ecc_words(stat_ecc_words),
        .stat_spare_words(stat_spare_words),
        .req_en(req_en), .req_we(req_we), .req_addr(req_addr), .req_wdata(req_wdata),
        .rdata(rdata), .rvalid(rvalid), .rd_ce(rd_ce), .rd_ue(rd_ue),
        .sig_shift(sig_shift), .sig_in(sig_in), .sig_out(sig_out));

    // Fault-injection channel for the test.  In the flattened netlist the macro
    // is one cell named by the escaped identifier u_mem.g_real.u_sram, which VPI
    // iteration/name lookup cannot reach; a Verilog escaped hierarchical
    // reference can.  The test pulses inj_en once per word.
    reg        inj_en;
    reg  [7:0]  inj_addr;
    reg  [31:0] inj_sa0;
    reg  [31:0] inj_sa1;
    initial inj_en = 1'b0;
    always @(posedge inj_en) begin
        dut.\u_mem.g_real.u_sram .u_core.sa0[inj_addr] = inj_sa0;
        dut.\u_mem.g_real.u_sram .u_core.sa1[inj_addr] = inj_sa1;
    end

    // Coupling-fault injection into the same model, one table slot per pulse of inj_cp_en
    // (kind 0 "in", 1 "id", 2 "st", same encoding as tb/sram_fault_model.v).  Writing a slot
    // raises fm_enable; pulsing inj_cp_clear drops it and invalidates every slot.
    reg        inj_cp_en;
    reg  [2:0] inj_cp_slot;
    reg  [1:0] inj_cp_kind;
    reg  [7:0] inj_cp_aw;
    reg  [7:0] inj_cp_ab;
    reg        inj_cp_dir;
    reg  [7:0] inj_cp_vw;
    reg  [7:0] inj_cp_vb;
    reg        inj_cp_val;
    reg        inj_cp_clear;
    integer    ci;
    initial begin
        inj_cp_en = 1'b0;
        inj_cp_clear = 1'b0;
    end
    always @(posedge inj_cp_en) begin
        dut.\u_mem.g_real.u_sram .u_core.cp_valid[inj_cp_slot] = 1'b1;
        dut.\u_mem.g_real.u_sram .u_core.cp_kind[inj_cp_slot]  = inj_cp_kind;
        dut.\u_mem.g_real.u_sram .u_core.cp_aw[inj_cp_slot]    = inj_cp_aw;
        dut.\u_mem.g_real.u_sram .u_core.cp_ab[inj_cp_slot]    = inj_cp_ab;
        dut.\u_mem.g_real.u_sram .u_core.cp_dir[inj_cp_slot]   = inj_cp_dir;
        dut.\u_mem.g_real.u_sram .u_core.cp_vw[inj_cp_slot]    = inj_cp_vw;
        dut.\u_mem.g_real.u_sram .u_core.cp_vb[inj_cp_slot]    = inj_cp_vb;
        dut.\u_mem.g_real.u_sram .u_core.cp_val[inj_cp_slot]   = inj_cp_val;
        dut.\u_mem.g_real.u_sram .u_core.fm_enable = 1'b1;
    end
    always @(posedge inj_cp_clear) begin
        dut.\u_mem.g_real.u_sram .u_core.fm_enable = 1'b0;
        for (ci = 0; ci < 8; ci = ci + 1)
            dut.\u_mem.g_real.u_sram .u_core.cp_valid[ci] = 1'b0;
    end
endmodule

