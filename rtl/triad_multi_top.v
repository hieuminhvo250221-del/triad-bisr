`timescale 1ns/1ps
// TRIAD-M: several memories behind one self-repair core.  The core (bisr_ctrl, mbist_march,
// alloc_enum, alloc_dp) is the one of triad_bisr_top, used unchanged on a virtual address space of
// 2**VAW words; memory m occupies [BASE_m, BASE_m + 2**AW_m) with BASE_m a multiple of 2**AW_m.
// Every memory has its own datapath (triad_mdp: ECC, steering table, read pipeline) and its own
// user port; the R spare words are pooled in spare_pool and tagged with virtual addresses.
// While BIST runs the user ports are ignored.  All memories have the same word width DW; every
// memory holds at least two analysis windows of 2**WBITS words.
// Repair signature (as hwmodel.signature of the virtual memory): sig_in -> steering segment of
// spare column 0 of memory 0 .. NM-1 -> segment of spare column 1 of memory 0 .. NM-1 -> pool.
module triad_multi_top #(
    parameter NM    = 3,                 // memories
    parameter VAW   = 10,                // log2(total words)
    parameter AWMAX = 9,                 // widest local address
    parameter [8*NM-1:0]  AWS   = {8'd8, 8'd8, 8'd9},        // AWS[8*m +: 8]: log2(words of memory m)
    parameter [16*NM-1:0] BASES = {16'd768, 16'd512, 16'd0}, // BASES[16*m +: 16]: virtual base of memory m
    parameter DW    = 24,                // user data bits: 24 or 32
    parameter WBITS = 4,                 // log2(words per analysis window)
    parameter R     = 2,                 // pooled spare words
    parameter NBG   = 6,                 // March data backgrounds (1..6)
    // derived (do not override)
    parameter QW    = (R < 8) ? 3 : 4
) (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        bist_start,
    input  wire [4:0]  cfg_k,
    output wire        bist_busy,
    output wire        bist_done,
    output wire        bist_pass,
    output wire [1:0]  stat_fail_code,
    output wire [5:0]  stat_ecc_words,
    output wire [QW-1:0] stat_spare_words,
    // one user port per memory (ignored while bist_busy)
    input  wire [NM-1:0]       req_en,
    input  wire [NM-1:0]       req_we,
    input  wire [NM*AWMAX-1:0] req_addr,
    input  wire [NM*DW-1:0]    req_wdata,
    output wire [NM*DW-1:0]    rdata,
    output wire [NM-1:0]       rvalid,
    output wire [NM-1:0]       rd_ce,
    output wire [NM-1:0]       rd_ue,
    // repair-signature serial port
    input  wire        sig_shift,
    input  wire        sig_in,
    output wire        sig_out
);
    localparam CB    = (DW == 24) ? 6 : 7;
    localparam CW    = DW + CB;
    localparam PW    = CW + 2;
    localparam SELW  = 1 + $clog2(CW);
    localparam PBITS = VAW - WBITS;

`ifndef SYNTHESIS
    /* verilator lint_off WIDTHEXPAND */
    integer ci, cj;
    integer cbase_i, cbase_j, csize_i, csize_j, csum;
    initial begin
        csum = 0;
        for (ci = 0; ci < NM; ci = ci + 1) begin
            csize_i = 1 << AWS[8*ci +: 8];
            cbase_i = BASES[16*ci +: 16];
            csum = csum + csize_i;
            if (AWS[8*ci +: 8] > AWMAX || AWS[8*ci +: 8] <= WBITS || AWS[8*ci +: 8] > VAW || cbase_i % csize_i != 0
                || cbase_i + csize_i > (1 << VAW)) begin
                $display("triad_multi_top: memory %0d (AW=%0d, base=%0d) does not fit the parameters", ci, AWS[8*ci +: 8], cbase_i);
                $finish;
            end
            for (cj = 0; cj < ci; cj = cj + 1) begin
                csize_j = 1 << AWS[8*cj +: 8];
                cbase_j = BASES[16*cj +: 16];
                if (cbase_i < cbase_j + csize_j && cbase_j < cbase_i + csize_i) begin
                    $display("triad_multi_top: memories %0d and %0d overlap", cj, ci);
                    $finish;
                end
            end
        end
        if (csum != (1 << VAW) || VAW <= WBITS) begin
            $display("triad_multi_top: the memories (%0d words) do not fill the 2**%0d virtual words", csum, VAW);
            $finish;
        end
    end
    /* verilator lint_on WIDTHEXPAND */
`endif

    // March engine
    wire          m_start, m_raw, m_busy, m_done, m_fail;
    wire [VAW-1:0] m_base;
    wire [VAW:0]  m_len;
    wire          t_en, t_we;
    wire [VAW-1:0] t_addr;
    wire [PW-1:0] t_wdata;
    wire          f_valid;
    wire [VAW-1:0] f_addr;
    wire [PW-1:0] f_diff;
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
    wire [VAW-1:0]     spare_addr;
    // read-back to the March engine
    wire [DW-1:0]      m_rdata;
    wire               m_rd_ue;
    wire [PW-1:0]      m_rraw;
    wire [2*SELW:0]    m_meta, f_meta;
    wire               m_rd_ce, ce_valid, aud_active, aud_busy, aud_over, aud_multi, seed_we;
    wire [5:0]         aud_count;

    assign stat_ecc_words = (aud_count > best_total) ? aud_count : best_total;

    bisr_ctrl #(.AW(VAW), .PBITS(PBITS), .R(R), .SELW(SELW), .QW(QW), .WBITS(WBITS)) u_ctrl (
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

    mbist_march #(.AW(VAW), .DW(DW), .MW(2*SELW+1)) u_march (
        .clk(clk), .rst_n(rst_n), .start(m_start), .base(m_base), .len(m_len), .raw(m_raw),
        .nbg(aud_active ? 3'd1 : NBG[2:0]),
        .busy(m_busy), .done(m_done), .fail(m_fail),
        .req_en(t_en), .req_we(t_we), .req_addr(t_addr), .req_wdata(t_wdata),
        .rdata(m_rdata), .rd_ue(m_rd_ue), .rraw(m_rraw), .rmeta(m_meta), .rd_ce(m_rd_ce),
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

    // ---------------------------------------------------------------- pool and per-memory datapaths
    wire [NM*VAW-1:0] pool_wr_addr, pool_rd_addr;
    wire [NM*CW-1:0]  pool_wr_code, pool_rd_data;
    wire [NM-1:0]     pool_wr_en, pool_rd_hit;
    wire              pool_sig_out;
    wire [NM:0]       chain0, chain1;
    wire [NM*DW-1:0]  mem_rdata;
    wire [NM*PW-1:0]  mem_rraw;
    wire [NM*(2*SELW+1)-1:0] mem_meta;
    wire [NM-1:0]     mem_rue, mem_sel;

    wire        sig_sh = sig_shift & ~bist_busy;

    assign chain0[0] = sig_in;
    assign chain1[0] = chain0[NM];

    spare_pool #(.NM(NM), .R(R), .VAW(VAW), .CW(CW)) u_pool (
        .clk(clk), .rst_n(rst_n), .cfg_clear(cfg_clear), .spare_we(spare_we), .spare_addr(spare_addr),
        .spare_count(stat_spare_words),
        .sig_shift(sig_sh), .sig_in(chain1[NM]), .sig_out(pool_sig_out),
        .wr_en(pool_wr_en), .wr_addr(pool_wr_addr), .wr_code(pool_wr_code),
        .rd_addr(pool_rd_addr), .rd_hit(pool_rd_hit), .rd_data(pool_rd_data));
    assign sig_out = pool_sig_out;

    genvar g;
    generate
        for (g = 0; g < NM; g = g + 1) begin : g_mem
            localparam integer AWM = {24'd0, AWS[8*g +: 8]};
            localparam [VAW-1:0] BASEV = BASES[16*g +: VAW];
            localparam integer PBM = AWM - WBITS;

            // memory select of the March address and of the partition index (a memory that fills
            // the whole virtual space needs no compare)
            wire sel, steer_here;
            wire [VAW-1:0] wv, rv;
            wire [AWM-1:0] d_addr_l, p_raddr_l;
            if (AWM == VAW) begin : g_full
                assign sel = 1'b1;
                assign steer_here = steer_we;
                assign wv = d_addr_l;
                assign rv = p_raddr_l;
                wire unused_b = &{1'b0, BASEV};
            end else begin : g_part
                assign sel = (t_addr[VAW-1:AWM] == BASEV[VAW-1:AWM]);
                assign steer_here = steer_we & (dp_part[PBITS-1:PBM] == BASEV[VAW-1:AWM]);
                assign wv = {BASEV[VAW-1:AWM], d_addr_l};
                assign rv = {BASEV[VAW-1:AWM], p_raddr_l};
                wire unused_b = &{1'b0, BASEV[AWM-1:0]};
            end
            assign mem_sel[g] = sel;

            wire [AWMAX-1:0] ureq = req_addr[AWMAX*g +: AWMAX];
            wire [AWM-1:0]   uaddr = ureq[AWM-1:0];
            wire [AWMAX-1:0] uhi   = ureq >> AWM;

            wire            d_en    = bist_busy ? (t_en & sel) : req_en[g];
            wire            d_we    = bist_busy ? t_we : req_we[g];
            wire            d_raw   = bist_busy & m_raw;
            wire [AWM-1:0]  d_addr  = bist_busy ? t_addr[AWM-1:0] : uaddr;
            assign d_addr_l = d_addr;
            wire [PW-1:0]   d_wdata = bist_busy ? t_wdata : {{(PW-DW){1'b0}}, req_wdata[DW*g +: DW]};

            wire            d_rvalid;
            wire            s_csb, s_web;
            wire [AWM-1:0]  s_addr;
            wire [PW-1:0]   s_din, s_dout;
            wire            p_wr;
            wire [CW-1:0]   p_wcode;
            wire [AWM-1:0]  p_raddr;
            assign p_raddr_l = p_raddr;

            triad_mdp #(.AW(AWM), .DW(DW), .PBITS(PBM)) u_dpath (
                .clk(clk), .rst_n(rst_n), .en(d_en), .we(d_we), .raw(d_raw), .addr(d_addr), .wdata(d_wdata),
                .rvalid(d_rvalid), .rdata(mem_rdata[DW*g +: DW]), .rd_ce(rd_ce[g]), .rd_ue(mem_rue[g]),
                .rraw(mem_rraw[PW*g +: PW]),
                .rs0(mem_meta[(2*SELW+1)*g +: SELW]), .rs1(mem_meta[(2*SELW+1)*g + SELW +: SELW]), .rhit(mem_meta[(2*SELW+1)*g + 2*SELW]),
                .cfg_clear(cfg_clear), .steer_we(steer_here), .steer_part(dp_part[PBM-1:0]),
                .steer_sel0(steer_sel0), .steer_sel1(steer_sel1),
                .sig_shift(sig_sh), .sig0_in(chain0[g]), .sig0_out(chain0[g+1]),
                .sig1_in(chain1[g]), .sig1_out(chain1[g+1]),
                .pool_wr(p_wr), .pool_wcode(p_wcode), .pool_raddr(p_raddr),
                .pool_hit(pool_rd_hit[g]), .pool_rdata(pool_rd_data[CW*g +: CW]),
                .m_csb(s_csb), .m_web(s_web), .m_addr(s_addr), .m_din(s_din), .m_dout(s_dout));

            assign rvalid[g]  = d_rvalid & ~bist_busy;
            assign rd_ue[g]   = mem_rue[g];
            assign rdata[DW*g +: DW] = mem_rdata[DW*g +: DW];

            // virtual address of this memory's pool ports: memory code above the local address
            assign pool_wr_en[g]                 = p_wr;
            assign pool_wr_code[CW*g +: CW]      = p_wcode;
            assign pool_wr_addr[VAW*g +: VAW]    = wv;
            assign pool_rd_addr[VAW*g +: VAW]    = rv;

            triad_mem #(.AW(AWM), .PW(PW)) u_mem (
                .clk(clk), .csb(s_csb), .web(s_web), .addr(s_addr), .din(s_din), .dout(s_dout));

            wire unused_g = &{1'b0, uhi};
        end
    endgenerate

    // read-back to the March engine: the memory selected by the current March address
    reg [DW-1:0] rb_data;
    reg          rb_ue;
    reg [PW-1:0] rb_raw;
    reg [2*SELW:0] rb_meta;
    reg          rb_ce;
    integer      s;
    always @* begin
        rb_data = {DW{1'b0}};
        rb_ue   = 1'b0;
        rb_raw  = {PW{1'b0}};
        rb_meta = {(2*SELW+1){1'b0}};
        rb_ce   = 1'b0;
        for (s = 0; s < NM; s = s + 1)
            if (mem_sel[s]) begin
                rb_data = rb_data | mem_rdata[DW*s +: DW];
                rb_ue   = rb_ue | mem_rue[s];
                rb_raw  = rb_raw | mem_rraw[PW*s +: PW];
                rb_meta = rb_meta | mem_meta[(2*SELW+1)*s +: (2*SELW+1)];
                rb_ce   = rb_ce | rd_ce[s];
            end
    end
    assign m_rdata = rb_data;
    assign m_rd_ue = rb_ue;
    assign m_rraw  = rb_raw;
    assign m_meta  = rb_meta;
    assign m_rd_ce = rb_ce;

    ecc_audit #(.AW(VAW), .CW(CW)) u_audit (
        .clk(clk), .rst_n(rst_n), .clear(cfg_clear), .cfg_k(cfg_k),
        .seed_we(seed_we), .seed_addr(spare_addr),
        .a_valid(f_valid & aud_active), .a_addr(f_addr), .a_diff(f_diff),
        .a_s0(f_meta[SELW-1:0]), .a_s1(f_meta[2*SELW-1:SELW]), .a_hit(f_meta[2*SELW]),
        .l_valid(ce_valid), .l_addr(f_addr),
        .busy(aud_busy), .count(aud_count), .over(aud_over), .multi(aud_multi));

    wire unused = &{1'b0, m_busy, en_busy, f_addr[VAW-1:WBITS]};
endmodule
