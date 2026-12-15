`timescale 1ns/1ps
// TRIAD-P: self-testing, self-repairing memory built around an SRAM macro
// (sky130_sram_1kbyte_1rw1r_32x256_8 in the taped-out configuration, see docs/05_architecture.md).
// DW selects the user data width: 24 -> Hsiao (30,24), 32 -> (39,32); the array always carries
// two spare columns past the codeword.
module triad_bisr_top #(
    parameter AW    = 8,   // log2(number of words)
    parameter DW    = 24,  // user data bits: 24 or 32
    parameter PBITS = 4,   // 2**PBITS address partitions for the spare-column steering table
    parameter R     = 2,   // spare words
    parameter NBG   = 6,   // March data backgrounds (1..6)
    parameter SKIP_CLEAN = 0,  // 1 = partitions without a fault in pass 1 are not enumerated/visited (bisr_ctrl)
    parameter CLK_GATE = 0,    // 1 = clock the BIST-only blocks only while bist_start/bist_busy
    // derived (do not override)
    parameter QW    = (R < 8) ? 3 : 4    // "number of spare words" width
) (
    input  wire        clk,
    input  wire        rst_n,
    // self-test / self-repair
    input  wire        bist_start,
    input  wire [4:0]  cfg_k,            // ECC budget: words allowed to rely on ECC for a hard fault
    output wire        bist_busy,
    output wire        bist_done,
    output wire        bist_pass,
    output wire [1:0]  stat_fail_code,
    output wire [5:0]  stat_ecc_words,
    output wire [QW-1:0] stat_spare_words,
    // user port (ignored while bist_busy); read data three clock edges after the request
    input  wire        req_en,
    input  wire        req_we,
    input  wire [AW-1:0] req_addr,
    input  wire [DW-1:0] req_wdata,
    output wire [DW-1:0] rdata,
    output wire        rvalid,
    output wire        rd_ce,
    output wire        rd_ue,
    // repair-signature serial port (export after BIST, re-import after reset; sig_shift is
    // ignored while bist_busy)
    input  wire        sig_shift,
    input  wire        sig_in,
    output wire        sig_out
);
    localparam CB    = (DW == 24) ? 6 : 7; // ECC check bits
    localparam CW    = DW + CB;            // codeword width
    localparam PW    = CW + 2;             // physical bits: codeword + 2 spare columns
    localparam SELW  = 1 + $clog2(CW);     // steering entry {valid, column}
    localparam WBITS = AW - PBITS;         // log2(words per partition)

    // March engine
    wire        m_start, m_raw, m_busy, m_done, m_fail;
    wire [AW-1:0] m_base;
    wire [AW:0]  m_len;
    wire        t_en, t_we;
    wire [AW-1:0] t_addr;
    wire [PW-1:0] t_wdata;
    wire        f_valid;
    wire [AW-1:0] f_addr;
    wire [PW-1:0] f_diff;
    wire [2*SELW:0] f_meta;
    wire        ce_valid, aud_active, aud_busy, aud_over, aud_multi, seed_we;
    wire [5:0]  aud_count;
    // analyser / dynamic programme / configuration
    wire               en_clear, en_start, en_busy, en_done, c_multi, c_single;
    wire [QW-1:0]      en_qsel, dp_rd_r, dp_rd_q;
    wire [6*(R+1)-1:0] e_flat;
    wire [5:0]         best_total;
    wire [SELW-1:0]    best0, best1, steer_sel0, steer_sel1;
    wire [6:0]         best_nm;
    wire [WBITS-1:0]   c_idx;
    wire               dp_init, dp_upd, cfg_clear, steer_we, spare_we;
    wire [PBITS-1:0]   dp_part;
    wire [AW-1:0]      spare_addr;
    // datapath
    wire        d_rvalid;
    wire [PW-1:0] rraw;
    wire [SELW-1:0] rs0, rs1;
    wire        rhit;
    wire        s_csb, s_web;
    wire [AW-1:0] s_addr;
    wire [PW-1:0] s_din, s_dout;

    wire        d_en    = bist_busy ? t_en   : req_en;
    wire        d_we    = bist_busy ? t_we   : req_we;
    wire        d_raw   = bist_busy & m_raw;
    wire [AW-1:0] d_addr  = bist_busy ? t_addr : req_addr;
    wire [PW-1:0] d_wdata = bist_busy ? t_wdata : {{(PW-DW){1'b0}}, req_wdata};

    assign rvalid           = d_rvalid & ~bist_busy;
    assign stat_ecc_words   = (aud_count > best_total) ? aud_count : best_total;

    // Optional gated clock for the four blocks that only work during BIST (u_march, u_enum, u_dp,
    // u_audit); the controller, the datapath and the memory stay on clk.  bist_start must be in the
    // enable because dp_init/cfg_clear act in the cycle start is sampled.
    wire clk_b;
    generate if (CLK_GATE != 0) begin : g_cg
        reg busy_q;   // one clock after busy falls, so the blocks see their last edge
        always @(posedge clk or negedge rst_n) if (!rst_n) busy_q <= 1'b0; else busy_q <= bist_busy;
        triad_clkgate u_cg (.clk(clk), .en(bist_start | bist_busy | busy_q), .gclk(clk_b));
    end else begin : g_nocg
        assign clk_b = clk;
    end endgenerate

    bisr_ctrl #(.AW(AW), .PBITS(PBITS), .R(R), .SKIP_CLEAN(SKIP_CLEAN), .SELW(SELW), .QW(QW), .WBITS(WBITS)) u_ctrl (
        .clk(clk), .rst_n(rst_n), .start(bist_start), .cfg_k(cfg_k),
        .busy(bist_busy), .done(bist_done), .pass(bist_pass), .fail_code(stat_fail_code),
        .m_start(m_start), .m_base(m_base), .m_len(m_len), .m_raw(m_raw), .m_done(m_done), .m_fail(m_fail),
        .f_valid(f_valid),
        .aud_busy(aud_busy), .aud_over(aud_over), .aud_multi(aud_multi), .aud_active(aud_active), .seed_we(seed_we),
        .en_clear(en_clear), .en_start(en_start), .en_qsel(en_qsel), .en_done(en_done), .e_flat(e_flat),
        .best0(best0), .best1(best1), .best_nm(best_nm), .c_idx(c_idx), .c_multi(c_multi), .c_single(c_single),
        .dp_init(dp_init), .dp_upd(dp_upd), .dp_part(dp_part), .best_total(best_total),
        .dp_rd_r(dp_rd_r), .dp_rd_q(dp_rd_q),
        .cfg_clear(cfg_clear), .steer_we(steer_we), .steer_sel0(steer_sel0), .steer_sel1(steer_sel1),
        .spare_we(spare_we), .spare_addr(spare_addr));

    mbist_march #(.AW(AW), .DW(DW), .MW(2*SELW+1)) u_march (
        .clk(clk_b), .rst_n(rst_n), .start(m_start), .base(m_base), .len(m_len), .raw(m_raw),
        .nbg(aud_active ? 3'd1 : NBG[2:0]),
        .busy(m_busy), .done(m_done), .fail(m_fail),
        .req_en(t_en), .req_we(t_we), .req_addr(t_addr), .req_wdata(t_wdata),
        .rdata(rdata), .rd_ue(rd_ue), .rraw(rraw), .rmeta({rhit, rs1, rs0}), .rd_ce(rd_ce),
        .f_valid(f_valid), .f_addr(f_addr), .f_diff(f_diff), .f_meta(f_meta), .ce_valid(ce_valid));

    alloc_enum #(.WBITS(WBITS), .R(R), .CW(CW)) u_enum (
        .clk(clk_b), .rst_n(rst_n), .clear(en_clear),
        .f_valid(f_valid & ~aud_active), .f_idx(f_addr[WBITS-1:0]), .f_diff(f_diff),
        .start(en_start), .q_sel(en_qsel), .busy(en_busy), .done(en_done), .e_flat(e_flat),
        .best0(best0), .best1(best1), .best_nm(best_nm),
        .c_idx(c_idx), .c_multi(c_multi), .c_single(c_single));

    alloc_dp #(.PBITS(PBITS), .R(R)) u_dp (
        .clk(clk_b), .rst_n(rst_n), .init(dp_init), .upd(dp_upd), .part(dp_part), .e_flat(e_flat),
        .best_total(best_total), .rd_part(dp_part), .rd_r(dp_rd_r), .rd_q(dp_rd_q));

    triad_datapath #(.AW(AW), .DW(DW), .PBITS(PBITS), .R(R)) u_dpath (
        .clk(clk), .rst_n(rst_n), .en(d_en), .we(d_we), .raw(d_raw), .addr(d_addr), .wdata(d_wdata),
        .rvalid(d_rvalid), .rdata(rdata), .rd_ce(rd_ce), .rd_ue(rd_ue), .rraw(rraw), .rs0(rs0), .rs1(rs1), .rhit(rhit),
        .cfg_clear(cfg_clear), .steer_we(steer_we), .steer_part(dp_part),
        .steer_sel0(steer_sel0), .steer_sel1(steer_sel1),
        .spare_we(spare_we), .spare_addr(spare_addr), .spare_count(stat_spare_words),
        .sig_shift(sig_shift & ~bist_busy), .sig_in(sig_in), .sig_out(sig_out),
        .m_csb(s_csb), .m_web(s_web), .m_addr(s_addr), .m_din(s_din), .m_dout(s_dout));

    ecc_audit #(.AW(AW), .CW(CW)) u_audit (
        .clk(clk_b), .rst_n(rst_n), .clear(cfg_clear), .cfg_k(cfg_k),
        .seed_we(seed_we), .seed_addr(spare_addr),
        .a_valid(f_valid & aud_active), .a_addr(f_addr), .a_diff(f_diff),
        .a_s0(f_meta[SELW-1:0]), .a_s1(f_meta[2*SELW-1:SELW]), .a_hit(f_meta[2*SELW]),
        .l_valid(ce_valid), .l_addr(f_addr),
        .busy(aud_busy), .count(aud_count), .over(aud_over), .multi(aud_multi));

    triad_mem #(.AW(AW), .PW(PW)) u_mem (
        .clk(clk), .csb(s_csb), .web(s_web), .addr(s_addr), .din(s_din), .dout(s_dout));

    wire unused = &{1'b0, m_busy, en_busy, f_addr[AW-1:WBITS]};
endmodule

// Integrated clock-gating cell for CLK_GATE: the sky130 ICG under TRIAD_ICG_SKY130, the behavioural
// model (low-active latch on the enable) elsewhere.  Kept at the end of this file so that no file
// list anywhere changes.
module triad_clkgate (input wire clk, input wire en, output wire gclk);
`ifdef TRIAD_ICG_SKY130
    sky130_fd_sc_hd__dlclkp_2 u_icg (.CLK(clk), .GATE(en), .GCLK(gclk));
`else
    reg en_l;   // enable sampled while clk is low: the gate never truncates a clock edge
    /* verilator lint_off LATCH */
    always @* if (!clk) en_l = en;
    /* verilator lint_on LATCH */
    assign gclk = clk & en_l;
`endif
endmodule
