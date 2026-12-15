// Equivalence of rtl/bisr_ctrl.v (SKIP parameter selects SKIP_CLEAN) against the sequencer of
// the p11 layout (formal/ref/bisr_ctrl_p11.v, git HEAD before the SKIP_CLEAN change): same free
// inputs, no assumption but reset in the first cycle.  With SKIP = 0 every output must be equal
// in every cycle; with SKIP = 1 the miter must FAIL once pass 1 finishes a clean
// partition (formal/skip_ne.sby, bounded depth 16 is enough because the free m_done may end a
// March at any time).
module skip_eq_formal #(
    parameter AW    = 8,
    parameter PBITS = 4,
    parameter R     = 2,
    parameter SKIP  = 0
) (input wire clk);
    localparam SELW  = 6;
    localparam QW    = (R < 8) ? 3 : 4;
    localparam WBITS = AW - PBITS;
    (* anyseq *) wire             start;
    (* anyseq *) wire [4:0]       cfg_k;
    (* anyseq *) wire             m_done, m_fail, f_valid;
    (* anyseq *) wire             aud_busy, aud_over, aud_multi;
    (* anyseq *) wire             en_done, c_multi, c_single;
    (* anyseq *) wire [6*(R+1)-1:0] e_flat;
    (* anyseq *) wire [SELW-1:0]  best0, best1;
    (* anyseq *) wire [6:0]       best_nm;
    (* anyseq *) wire [5:0]       best_total;
    (* anyseq *) wire [QW-1:0]    dp_rd_q;
    reg init = 1'b1;
    always @(posedge clk) init <= 1'b0;
    wire rst_n = init ? 1'b0 : 1'b1;

    wire        r_busy, r_done, r_pass, r_m_start, r_m_raw, r_aud_active, r_seed_we;
    wire        r_en_clear, r_en_start, r_dp_init, r_dp_upd, r_cfg_clear, r_steer_we, r_spare_we;
    wire [1:0]  r_fail_code;
    wire [AW-1:0] r_m_base, r_spare_addr;
    wire [AW:0]  r_m_len;
    wire [QW-1:0] r_en_qsel, r_dp_rd_r;
    wire [WBITS-1:0] r_c_idx;
    wire [PBITS-1:0] r_dp_part;
    wire [SELW-1:0] r_steer_sel0, r_steer_sel1;

    wire        n_busy, n_done, n_pass, n_m_start, n_m_raw, n_aud_active, n_seed_we;
    wire        n_en_clear, n_en_start, n_dp_init, n_dp_upd, n_cfg_clear, n_steer_we, n_spare_we;
    wire [1:0]  n_fail_code;
    wire [AW-1:0] n_m_base, n_spare_addr;
    wire [AW:0]  n_m_len;
    wire [QW-1:0] n_en_qsel, n_dp_rd_r;
    wire [WBITS-1:0] n_c_idx;
    wire [PBITS-1:0] n_dp_part;
    wire [SELW-1:0] n_steer_sel0, n_steer_sel1;

    bisr_ctrl_ref #(.AW(AW), .PBITS(PBITS), .R(R), .SELW(SELW), .QW(QW), .WBITS(WBITS)) u_ref (
        .clk(clk), .rst_n(rst_n), .start(start), .cfg_k(cfg_k),
        .busy(r_busy), .done(r_done), .pass(r_pass), .fail_code(r_fail_code),
        .m_start(r_m_start), .m_base(r_m_base), .m_len(r_m_len), .m_raw(r_m_raw),
        .m_done(m_done), .m_fail(m_fail), .f_valid(f_valid),
        .aud_busy(aud_busy), .aud_over(aud_over), .aud_multi(aud_multi),
        .aud_active(r_aud_active), .seed_we(r_seed_we),
        .en_clear(r_en_clear), .en_start(r_en_start), .en_qsel(r_en_qsel),
        .en_done(en_done), .e_flat(e_flat),
        .best0(best0), .best1(best1), .best_nm(best_nm),
        .c_idx(r_c_idx), .c_multi(c_multi), .c_single(c_single),
        .dp_init(r_dp_init), .dp_upd(r_dp_upd), .dp_part(r_dp_part),
        .best_total(best_total), .dp_rd_r(r_dp_rd_r), .dp_rd_q(dp_rd_q),
        .cfg_clear(r_cfg_clear), .steer_we(r_steer_we),
        .steer_sel0(r_steer_sel0), .steer_sel1(r_steer_sel1),
        .spare_we(r_spare_we), .spare_addr(r_spare_addr));

    bisr_ctrl #(.AW(AW), .PBITS(PBITS), .R(R), .SKIP_CLEAN(SKIP), .SELW(SELW), .QW(QW), .WBITS(WBITS)) u_new (
        .clk(clk), .rst_n(rst_n), .start(start), .cfg_k(cfg_k),
        .busy(n_busy), .done(n_done), .pass(n_pass), .fail_code(n_fail_code),
        .m_start(n_m_start), .m_base(n_m_base), .m_len(n_m_len), .m_raw(n_m_raw),
        .m_done(m_done), .m_fail(m_fail), .f_valid(f_valid),
        .aud_busy(aud_busy), .aud_over(aud_over), .aud_multi(aud_multi),
        .aud_active(n_aud_active), .seed_we(n_seed_we),
        .en_clear(n_en_clear), .en_start(n_en_start), .en_qsel(n_en_qsel),
        .en_done(en_done), .e_flat(e_flat),
        .best0(best0), .best1(best1), .best_nm(best_nm),
        .c_idx(n_c_idx), .c_multi(c_multi), .c_single(c_single),
        .dp_init(n_dp_init), .dp_upd(n_dp_upd), .dp_part(n_dp_part),
        .best_total(best_total), .dp_rd_r(n_dp_rd_r), .dp_rd_q(dp_rd_q),
        .cfg_clear(n_cfg_clear), .steer_we(n_steer_we),
        .steer_sel0(n_steer_sel0), .steer_sel1(n_steer_sel1),
        .spare_we(n_spare_we), .spare_addr(n_spare_addr));

    always @(posedge clk) begin
        if (rst_n) begin
            assert (r_busy == n_busy);
            assert (r_done == n_done);
            assert (r_pass == n_pass);
            assert (r_fail_code == n_fail_code);
            assert (r_m_start == n_m_start);
            assert (r_m_base == n_m_base);
            assert (r_m_len == n_m_len);
            assert (r_m_raw == n_m_raw);
            assert (r_aud_active == n_aud_active);
            assert (r_seed_we == n_seed_we);
            assert (r_en_clear == n_en_clear);
            assert (r_en_start == n_en_start);
            assert (r_en_qsel == n_en_qsel);
            assert (r_c_idx == n_c_idx);
            assert (r_dp_init == n_dp_init);
            assert (r_dp_upd == n_dp_upd);
            assert (r_dp_part == n_dp_part);
            assert (r_dp_rd_r == n_dp_rd_r);
            assert (r_cfg_clear == n_cfg_clear);
            assert (r_steer_we == n_steer_we);
            assert (r_steer_sel0 == n_steer_sel0);
            assert (r_steer_sel1 == n_steer_sel1);
            assert (r_spare_we == n_spare_we);
            assert (r_spare_addr == n_spare_addr);
        end
    end
endmodule
