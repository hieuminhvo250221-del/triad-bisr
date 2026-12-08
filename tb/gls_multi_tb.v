`timescale 1ns/1ps
// Gate-level simulation top: the routed triad_multi_top netlist (default parameters: memories of
// 512, 256 and 256 words, R = 2) with the fault-injectable macro models.  The macros are flattened
// into escaped-name cells that VPI cannot reach, so faults go in through a Verilog hierarchical
// reference; the test pulses inj_en once per word.
module gls_multi_tb (
    input  wire        rst_n,
    input  wire        bist_start,
    input  wire [4:0]  cfg_k,
    output wire        bist_busy,
    output wire        bist_done,
    output wire        bist_pass,
    output wire [1:0]  stat_fail_code,
    output wire [5:0]  stat_ecc_words,
    output wire [2:0]  stat_spare_words,
    input  wire [2:0]  req_en,
    input  wire [2:0]  req_we,
    input  wire [26:0] req_addr,
    input  wire [71:0] req_wdata,
    output wire [71:0] rdata,
    output wire [2:0]  rvalid,
    output wire [2:0]  rd_ce,
    output wire [2:0]  rd_ue,
    input  wire        sig_shift,
    input  wire        sig_in,
    output wire        sig_out,
    output reg         clk
);
    initial clk = 1'b0;
    always #20 clk = ~clk;

    triad_multi_top dut (
        .clk(clk), .rst_n(rst_n), .bist_start(bist_start), .cfg_k(cfg_k),
        .bist_busy(bist_busy), .bist_done(bist_done), .bist_pass(bist_pass),
        .stat_fail_code(stat_fail_code), .stat_ecc_words(stat_ecc_words),
        .stat_spare_words(stat_spare_words),
        .req_en(req_en), .req_we(req_we), .req_addr(req_addr), .req_wdata(req_wdata),
        .rdata(rdata), .rvalid(rvalid), .rd_ce(rd_ce), .rd_ue(rd_ue),
        .sig_shift(sig_shift), .sig_in(sig_in), .sig_out(sig_out));

    reg         inj_en;
    reg  [1:0]  inj_mem;
    reg  [8:0]  inj_addr;
    reg  [31:0] inj_sa0;
    reg  [31:0] inj_sa1;
    initial inj_en = 1'b0;
    always @(posedge inj_en) begin
        case (inj_mem)
        2'd0: begin
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.sa0[inj_addr] = inj_sa0;
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.sa1[inj_addr] = inj_sa1;
        end
        2'd1: begin
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.sa0[inj_addr[7:0]] = inj_sa0;
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.sa1[inj_addr[7:0]] = inj_sa1;
        end
        default: begin
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.sa0[inj_addr[7:0]] = inj_sa0;
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.sa1[inj_addr[7:0]] = inj_sa1;
        end
        endcase
    end

    // Coupling-fault injection, one table slot per pulse of inj_cp_en, into the memory selected by
    // inj_cp_mem (same channel as tb/gls_tb.v, per macro).  Memory 0 has 512 words (9-bit addresses);
    // memories 1 and 2 use the low 8 bits.
    reg        inj_cp_en;
    reg  [1:0] inj_cp_mem;
    reg  [2:0] inj_cp_slot;
    reg  [1:0] inj_cp_kind;
    reg  [8:0] inj_cp_aw;
    reg  [7:0] inj_cp_ab;
    reg        inj_cp_dir;
    reg  [8:0] inj_cp_vw;
    reg  [7:0] inj_cp_vb;
    reg        inj_cp_val;
    reg        inj_cp_clear;
    integer    ci;
    initial begin
        inj_cp_en = 1'b0;
        inj_cp_clear = 1'b0;
    end
    always @(posedge inj_cp_en) begin
        case (inj_cp_mem)
        2'd0: begin
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.cp_valid[inj_cp_slot] = 1'b1;
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.cp_kind[inj_cp_slot]  = inj_cp_kind;
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.cp_aw[inj_cp_slot]    = inj_cp_aw;
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.cp_ab[inj_cp_slot]    = inj_cp_ab;
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.cp_dir[inj_cp_slot]   = inj_cp_dir;
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.cp_vw[inj_cp_slot]    = inj_cp_vw;
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.cp_vb[inj_cp_slot]    = inj_cp_vb;
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.cp_val[inj_cp_slot]   = inj_cp_val;
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.fm_enable = 1'b1;
        end
        2'd1: begin
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.cp_valid[inj_cp_slot] = 1'b1;
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.cp_kind[inj_cp_slot]  = inj_cp_kind;
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.cp_aw[inj_cp_slot]    = inj_cp_aw[7:0];
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.cp_ab[inj_cp_slot]    = inj_cp_ab;
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.cp_dir[inj_cp_slot]   = inj_cp_dir;
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.cp_vw[inj_cp_slot]    = inj_cp_vw[7:0];
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.cp_vb[inj_cp_slot]    = inj_cp_vb;
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.cp_val[inj_cp_slot]   = inj_cp_val;
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.fm_enable = 1'b1;
        end
        default: begin
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.cp_valid[inj_cp_slot] = 1'b1;
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.cp_kind[inj_cp_slot]  = inj_cp_kind;
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.cp_aw[inj_cp_slot]    = inj_cp_aw[7:0];
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.cp_ab[inj_cp_slot]    = inj_cp_ab;
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.cp_dir[inj_cp_slot]   = inj_cp_dir;
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.cp_vw[inj_cp_slot]    = inj_cp_vw[7:0];
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.cp_vb[inj_cp_slot]    = inj_cp_vb;
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.cp_val[inj_cp_slot]   = inj_cp_val;
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.fm_enable = 1'b1;
        end
        endcase
    end
    always @(posedge inj_cp_clear) begin
        dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.fm_enable = 1'b0;
        dut.\g_mem[1].u_mem.g_real.u_sram .u_core.fm_enable = 1'b0;
        dut.\g_mem[2].u_mem.g_real.u_sram .u_core.fm_enable = 1'b0;
        for (ci = 0; ci < 8; ci = ci + 1) begin
            dut.\g_mem[0].u_mem.genblk1.g_real512.u_sram .u_core.cp_valid[ci] = 1'b0;
            dut.\g_mem[1].u_mem.g_real.u_sram .u_core.cp_valid[ci] = 1'b0;
            dut.\g_mem[2].u_mem.g_real.u_sram .u_core.cp_valid[ci] = 1'b0;
        end
    end
endmodule
