`timescale 1ns/1ps
// TRIAD-L: triad_bisr_top plus in-field scrubbing through the second memory port, hard/soft
// classification by write-back and re-read, and promotion of hard-fault words to free spare words
// (docs/10_infield.md).  With scrub_start = 0 the module behaves like triad_bisr_top cycle for cycle.
module triad_life_top #(
    parameter AW    = 8,   // log2(number of words)
    parameter DW    = 24,  // user data bits: 24 or 32
    parameter PBITS = 4,   // 2**PBITS address partitions for the spare-column steering table
    parameter R     = 2,   // spare words
    parameter NBG   = 6,   // March data backgrounds (1..6)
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
    // repair-signature serial port (sig_shift is ignored while bist_busy or scrub_busy)
    input  wire        sig_shift,
    input  wire        sig_in,
    output wire        sig_out,
    // in-field scrub
    input  wire        scrub_start,      // level: a pass starts when idle; held high = continuous
    input  wire        cfg_promote,      // 1: move hard-fault words to free spare words
    output wire        scrub_busy,
    output wire        scrub_done,       // one-cycle pulse at the end of a pass
    output wire        ev_valid,         // one-cycle pulse
    output wire [1:0]  ev_kind,          // 0 soft, 1 promoted, 2 hard left to ECC, 3 uncorrectable
    output wire [AW-1:0] ev_addr,
    output wire [7:0]  stat_soft,
    output wire [QW-1:0] stat_promoted,
    output wire [AW:0] stat_ecc_field,
    output wire        budget_alarm,
    output wire        scrub_ue,
    output wire [AW-1:0] scrub_ue_addr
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
    wire        s_csb, s_web, s_csb1;
    wire [AW-1:0] s_addr, s_addr1;
    wire [PW-1:0] s_din, s_dout, s_dout1;
    // scrub
    wire          sc_en, sc_valid, sc_ce, sc_ue, sc_hit;
    wire [AW-1:0] sc_addr;
    wire [DW-1:0] sc_data;
    wire          wb_en, mig_we;
    wire [AW-1:0] wb_addr, mig_addr;
    wire [DW-1:0] wb_data, mig_data;
    wire [QW-1:0] spare_count;

    wire        d_en    = bist_busy ? t_en   : (req_en | wb_en);
    wire        d_we    = bist_busy ? t_we   : (req_en ? req_we : 1'b1);
    wire        d_raw   = bist_busy & m_raw;
    wire [AW-1:0] d_addr  = bist_busy ? t_addr : (req_en ? req_addr : wb_addr);
    wire [PW-1:0] d_wdata = bist_busy ? t_wdata
                          : (req_en ? {{(PW-DW){1'b0}}, req_wdata} : {{(PW-DW){1'b0}}, wb_data});

    assign rvalid           = d_rvalid & ~bist_busy;
    assign stat_ecc_words   = (aud_count > best_total) ? aud_count : best_total;
    assign stat_spare_words = spare_count;

    bisr_ctrl #(.AW(AW), .PBITS(PBITS), .R(R), .SELW(SELW), .QW(QW), .WBITS(WBITS)) u_ctrl (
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
        .clk(clk), .rst_n(rst_n), .start(m_start), .base(m_base), .len(m_len), .raw(m_raw),
        .nbg(aud_active ? 3'd1 : NBG[2:0]),
        .busy(m_busy), .done(m_done), .fail(m_fail),
        .req_en(t_en), .req_we(t_we), .req_addr(t_addr), .req_wdata(t_wdata),
        .rdata(rdata), .rd_ue(rd_ue), .rraw(rraw), .rmeta({rhit, rs1, rs0}), .rd_ce(rd_ce),
        .f_valid(f_valid), .f_addr(f_addr), .f_diff(f_diff), .f_meta(f_meta), .ce_valid(ce_valid));

    alloc_enum #(.WBITS(WBITS), .R(R), .CW(CW)) u_enum (
        .clk(clk), .rst_n(rst_n), .clear(en_clear),
        .f_valid(f_valid & ~aud_active), .f_idx(f_addr[WBITS-1:0]), .f_diff(f_diff),
        .start(en_start), .q_sel(en_qsel), .busy(en_busy), .done(en_done), .e_flat(e_flat),
        .best0(best0), .best1(best1), .best_nm(best_nm),
        .c_idx(c_idx), .c_multi(c_multi), .c_single(c_single));

    alloc_dp #(.PBITS(PBITS), .R(R)) u_dp (
        .clk(clk), .rst_n(rst_n), .init(dp_init), .upd(dp_upd), .part(dp_part), .e_flat(e_flat),
        .best_total(best_total), .rd_part(dp_part), .rd_r(dp_rd_r), .rd_q(dp_rd_q));

    ecc_audit_p #(.AW(AW), .CW(CW)) u_audit (
        .clk(clk), .rst_n(rst_n), .clear(cfg_clear), .cfg_k(cfg_k),
        .seed_we(seed_we), .seed_addr(spare_addr),
        .a_valid(f_valid & aud_active), .a_addr(f_addr), .a_diff(f_diff),
        .a_s0(f_meta[SELW-1:0]), .a_s1(f_meta[2*SELW-1:SELW]), .a_hit(f_meta[2*SELW]),
        .l_valid(ce_valid), .l_addr(f_addr),
        .busy(aud_busy), .count(aud_count), .over(aud_over), .multi(aud_multi));

    triad_ldp #(.AW(AW), .DW(DW), .PBITS(PBITS), .R(R)) u_dpath (
        .clk(clk), .rst_n(rst_n), .en(d_en), .we(d_we), .raw(d_raw), .addr(d_addr), .wdata(d_wdata),
        .rvalid(d_rvalid), .rdata(rdata), .rd_ce(rd_ce), .rd_ue(rd_ue), .rraw(rraw), .rs0(rs0), .rs1(rs1), .rhit(rhit),
        .cfg_clear(cfg_clear), .steer_we(steer_we), .steer_part(dp_part),
        .steer_sel0(steer_sel0), .steer_sel1(steer_sel1),
        .spare_we(spare_we), .spare_addr(spare_addr), .spare_count(spare_count),
        .sig_shift(sig_shift & ~bist_busy & ~scrub_busy), .sig_in(sig_in), .sig_out(sig_out),
        .s_en(sc_en), .s_addr(sc_addr), .s_valid(sc_valid), .s_data(sc_data), .s_ce(sc_ce), .s_ue(sc_ue),
        .s_hit(sc_hit),
        .mig_we(mig_we), .mig_addr(mig_addr), .mig_data(mig_data),
        .m_csb(s_csb), .m_web(s_web), .m_addr(s_addr), .m_din(s_din), .m_dout(s_dout),
        .m_csb1(s_csb1), .m_addr1(s_addr1), .m_dout1(s_dout1));

    scrub_ctrl #(.AW(AW), .DW(DW), .R(R)) u_scrub (
        .clk(clk), .rst_n(rst_n), .scrub_start(scrub_start), .cfg_promote(cfg_promote), .cfg_k(cfg_k),
        .bist_abort(bist_busy | bist_start), .cfg_clear(cfg_clear),
        .req_en(req_en), .req_we(req_we), .req_addr(req_addr),
        .s_en(sc_en), .s_addr(sc_addr), .s_valid(sc_valid), .s_data(sc_data), .s_ce(sc_ce), .s_ue(sc_ue),
        .s_hit(sc_hit), .spare_count(spare_count),
        .wb_en(wb_en), .wb_addr(wb_addr), .wb_data(wb_data),
        .mig_we(mig_we), .mig_addr(mig_addr), .mig_data(mig_data),
        .scrub_busy(scrub_busy), .scrub_done(scrub_done), .ev_valid(ev_valid), .ev_kind(ev_kind),
        .ev_addr(ev_addr), .stat_soft(stat_soft), .stat_promoted(stat_promoted),
        .stat_ecc_field(stat_ecc_field), .budget_alarm(budget_alarm), .scrub_ue(scrub_ue),
        .scrub_ue_addr(scrub_ue_addr));

    triad_mem2 #(.AW(AW), .PW(PW)) u_mem (
        .clk(clk), .csb(s_csb), .web(s_web), .addr(s_addr), .din(s_din), .dout(s_dout),
        .csb1(s_csb1), .addr1(s_addr1), .dout1(s_dout1));

    wire unused = &{1'b0, m_busy, en_busy, f_addr[AW-1:WBITS]};
endmodule
