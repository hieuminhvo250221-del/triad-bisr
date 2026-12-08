`timescale 1ns/1ps
// Repair datapath with an in-field scrub read port: triad_datapath plus
//   - a read through memory port 1 (s_en/s_addr) with the same staging as the user read path
//     (address register -> memory word, steering entries and spare-word lookup of the same instant ->
//      inverse steering, spare-word mux, second ECC decoder), result registered three clock edges after s_en;
//   - a migration port (mig_we/mig_addr/mig_data): the next free spare word is given to mig_addr together
//     with the encoded corrected data.
// With s_en = mig_we = 0 the module behaves like triad_datapath cycle for cycle.
module triad_ldp #(
    parameter AW    = 8,   // log2(words)
    parameter DW    = 24,  // user data bits: 24 -> Hsiao (30,24), 32 -> (39,32)
    parameter PBITS = 4,   // 2**PBITS address partitions (1..7)
    parameter R     = 2,   // spare words (1..4)
    // derived (do not override)
    parameter PW    = DW + ((DW == 24) ? 6 : 7) + 2,  // codeword + 2 spare columns
    parameter SELW  = 1 + $clog2(PW - 2),           // steering entry {valid, column}
    parameter QW    = (R < 8) ? 3 : 4               // "number of spare words" width
) (
    input  wire             clk,
    input  wire             rst_n,
    // access request
    input  wire             en,
    input  wire             we,
    input  wire             raw,        // 1: bypass ECC, steering and spare words (BIST analysis)
    input  wire [AW-1:0]    addr,
    input  wire [PW-1:0]    wdata,      // raw: PW physical bits, otherwise [DW-1:0] = data
    // read result
    output reg              rvalid,
    output reg  [DW-1:0]    rdata,
    output reg              rd_ce,
    output reg              rd_ue,
    output reg  [PW-1:0]    rraw,
    output reg  [SELW-1:0]  rs0,        // steering entry of the read address' partition, as of the read
    output reg  [SELW-1:0]  rs1,
    output reg              rhit,       // the read address has a spare word
    // repair configuration
    input  wire             cfg_clear,
    input  wire             steer_we,
    input  wire [PBITS-1:0] steer_part,
    input  wire [SELW-1:0]  steer_sel0, // {valid, column} replaced by spare column 0
    input  wire [SELW-1:0]  steer_sel1, // {valid, column} replaced by spare column 1
    input  wire             spare_we,   // give the next free spare word to spare_addr
    input  wire [AW-1:0]    spare_addr,
    output wire [QW-1:0]    spare_count,
    // repair-signature serial port (export/import without re-running BIST)
    input  wire             sig_shift,  // shift the chain once when high (ignored under cfg_clear)
    input  wire             sig_in,
    output wire             sig_out,
    // scrub read port
    input  wire             s_en,
    input  wire [AW-1:0]    s_addr,
    output reg              s_valid,
    output reg  [DW-1:0]    s_data,
    output reg              s_ce,
    output reg              s_ue,
    output reg              s_hit,
    // migration of a word to the next free spare word
    input  wire             mig_we,
    input  wire [AW-1:0]    mig_addr,
    input  wire [DW-1:0]    mig_data,
    // memory port 0
    output wire             m_csb,
    output wire             m_web,
    output wire [AW-1:0]    m_addr,
    output wire [PW-1:0]    m_din,
    input  wire [PW-1:0]    m_dout,
    // memory port 1 (read only)
    output wire             m_csb1,
    output wire [AW-1:0]    m_addr1,
    input  wire [PW-1:0]    m_dout1
);
    localparam P  = 1 << PBITS;
    localparam CW = PW - 2;   // codeword width
    localparam [QW-1:0] RQ = R[QW-1:0];

    reg [SELW*P-1:0] sel0_flat;
    reg [SELW*P-1:0] sel1_flat;
    reg [R-1:0]      sw_valid;
    reg [AW*R-1:0]   sw_addr;
    reg [CW*R-1:0]   sw_data;

    // Repair signature S = {sw_addr, sw_valid, sel1_flat, sel0_flat}, as in triad_datapath.
    localparam L = 2*SELW*P + (AW+1)*R;
    wire [L-1:0] sig_val  = {sw_addr, sw_valid, sel1_flat, sel0_flat};
    wire [L-1:0] sig_next = {sig_val[L-2:0], sig_in};
    assign sig_out = sig_val[L-1];

    integer p;
    reg [QW-1:0] pcnt;
    always @* begin
        pcnt = {QW{1'b0}};
        for (p = 0; p < R; p = p + 1)
            pcnt = pcnt + {{(QW-1){1'b0}}, sw_valid[p]};
    end
    assign spare_count = pcnt;

    // ---------------------------------------------------------------- write path
    wire [PBITS-1:0] w_part = addr[AW-1 -: PBITS];
    wire [SELW-1:0]  w_s0   = sel0_flat[SELW*w_part +: SELW];
    wire [SELW-1:0]  w_s1   = sel1_flat[SELW*w_part +: SELW];
    wire [CW-1:0]    w_code;
    wire [CW-1:0]    mig_code;
    generate
        if (DW == 24) begin : g_enc
            ecc30_24_enc u_enc (.d(wdata[DW-1:0]), .c(w_code));
            ecc30_24_enc u_enc_mig (.d(mig_data), .c(mig_code));
        end else begin : g_enc
            ecc39_32_enc u_enc (.d(wdata[DW-1:0]), .c(w_code));
            ecc39_32_enc u_enc_mig (.d(mig_data), .c(mig_code));
        end
    endgenerate
    wire [PW-1:0] w_pad = {2'b00, w_code};
    wire [PW-1:0] w_rep = {w_s1[SELW-1] & w_pad[w_s1[SELW-2:0]],
                           w_s0[SELW-1] & w_pad[w_s0[SELW-2:0]], w_code};

    assign m_csb  = ~en;
    assign m_web  = ~we;
    assign m_addr = addr;
    assign m_din  = raw ? wdata : w_rep;

    // ---------------------------------------------------------------- user read path
    reg              q_rd, q2_rd;
    reg  [AW-1:0]    q_addr, q2_addr;
    reg  [PW-1:0]    m_dout_q;
    reg  [SELW-1:0]  q2_s0, q2_s1;
    reg              q2_hit;
    reg  [CW-1:0]    q2_swdata;

    wire [PBITS-1:0] r_part = q_addr[AW-1 -: PBITS];
    wire [SELW-1:0]  r_s0   = sel0_flat[SELW*r_part +: SELW];
    wire [SELW-1:0]  r_s1   = sel1_flat[SELW*r_part +: SELW];

    reg          r_hit;
    reg  [CW-1:0] r_swdata;
    integer      i;
    always @* begin
        r_hit    = 1'b0;
        r_swdata = {CW{1'b0}};
        for (i = 0; i < R; i = i + 1)
            if (sw_valid[i] && sw_addr[AW*i +: AW] == q_addr) begin
                r_hit    = 1'b1;
                r_swdata = sw_data[CW*i +: CW];
            end
    end

    reg [CW-1:0] r_code;
    always @* begin
        if (q2_hit) begin
            r_code = q2_swdata;
        end else begin
            r_code = m_dout_q[CW-1:0];
            if (q2_s0[SELW-1]) r_code[q2_s0[SELW-2:0]] = m_dout_q[CW];
            if (q2_s1[SELW-1]) r_code[q2_s1[SELW-2:0]] = m_dout_q[CW+1];
        end
    end

    wire [DW-1:0] r_data;
    wire          r_ce, r_ue;
    generate
        if (DW == 24) begin : g_dec
            ecc30_24_dec u_dec (.c(r_code), .d(r_data), .ce(r_ce), .ue(r_ue));
        end else begin : g_dec
            ecc39_32_dec u_dec (.c(r_code), .d(r_data), .ce(r_ce), .ue(r_ue));
        end
    endgenerate

    // ---------------------------------------------------------------- scrub read path (memory port 1)
    assign m_csb1  = ~s_en;
    assign m_addr1 = s_addr;

    reg              sq_rd, sq2_rd;
    reg  [AW-1:0]    sq_addr;
    reg  [PW-1:0]    m_dout1_q;
    reg  [SELW-1:0]  sq2_s0, sq2_s1;
    reg              sq2_hit;
    reg  [CW-1:0]    sq2_swdata;

    wire [PBITS-1:0] sr_part = sq_addr[AW-1 -: PBITS];
    wire [SELW-1:0]  sr_s0   = sel0_flat[SELW*sr_part +: SELW];
    wire [SELW-1:0]  sr_s1   = sel1_flat[SELW*sr_part +: SELW];

    reg          sr_hit;
    reg  [CW-1:0] sr_swdata;
    integer      j;
    always @* begin
        sr_hit    = 1'b0;
        sr_swdata = {CW{1'b0}};
        for (j = 0; j < R; j = j + 1)
            if (sw_valid[j] && sw_addr[AW*j +: AW] == sq_addr) begin
                sr_hit    = 1'b1;
                sr_swdata = sw_data[CW*j +: CW];
            end
    end

    reg [CW-1:0] sr_code;
    always @* begin
        if (sq2_hit) begin
            sr_code = sq2_swdata;
        end else begin
            sr_code = m_dout1_q[CW-1:0];
            if (sq2_s0[SELW-1]) sr_code[sq2_s0[SELW-2:0]] = m_dout1_q[CW];
            if (sq2_s1[SELW-1]) sr_code[sq2_s1[SELW-2:0]] = m_dout1_q[CW+1];
        end
    end

    wire [DW-1:0] sr_data;
    wire          sr_ce, sr_ue;
    generate
        if (DW == 24) begin : g_sdec
            ecc30_24_dec u_sdec (.c(sr_code), .d(sr_data), .ce(sr_ce), .ue(sr_ue));
        end else begin : g_sdec
            ecc39_32_dec u_sdec (.c(sr_code), .d(sr_data), .ce(sr_ce), .ue(sr_ue));
        end
    endgenerate

    integer k;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            q_rd <= 1'b0; q_addr <= {AW{1'b0}};
            q2_rd <= 1'b0; q2_addr <= {AW{1'b0}};
            m_dout_q <= {PW{1'b0}};
            q2_s0 <= {SELW{1'b0}}; q2_s1 <= {SELW{1'b0}};
            q2_hit <= 1'b0; q2_swdata <= {CW{1'b0}};
            rvalid <= 1'b0; rdata <= {DW{1'b0}}; rd_ce <= 1'b0; rd_ue <= 1'b0; rraw <= {PW{1'b0}};
            rs0 <= {SELW{1'b0}}; rs1 <= {SELW{1'b0}}; rhit <= 1'b0;
            sq_rd <= 1'b0; sq_addr <= {AW{1'b0}}; sq2_rd <= 1'b0;
            m_dout1_q <= {PW{1'b0}};
            sq2_s0 <= {SELW{1'b0}}; sq2_s1 <= {SELW{1'b0}};
            sq2_hit <= 1'b0; sq2_swdata <= {CW{1'b0}};
            s_valid <= 1'b0; s_data <= {DW{1'b0}}; s_ce <= 1'b0; s_ue <= 1'b0; s_hit <= 1'b0;
            sel0_flat <= {SELW*P{1'b0}}; sel1_flat <= {SELW*P{1'b0}};
            sw_valid <= {R{1'b0}}; sw_addr <= {AW*R{1'b0}}; sw_data <= {CW*R{1'b0}};
        end else begin
            q_rd   <= en & ~we;
            q_addr <= addr;
            q2_rd    <= q_rd;
            q2_addr  <= q_addr;
            m_dout_q <= m_dout;
            q2_s0    <= r_s0;
            q2_s1    <= r_s1;
            q2_hit   <= r_hit;
            q2_swdata <= r_swdata;
            rvalid <= q2_rd;
            if (q2_rd) begin
                rdata <= r_data; rd_ce <= r_ce; rd_ue <= r_ue; rraw <= m_dout_q;
                rs0 <= q2_s0; rs1 <= q2_s1; rhit <= q2_hit;
            end
            sq_rd     <= s_en;
            sq_addr   <= s_addr;
            sq2_rd    <= sq_rd;
            m_dout1_q <= m_dout1;
            sq2_s0    <= sr_s0;
            sq2_s1    <= sr_s1;
            sq2_hit   <= sr_hit;
            sq2_swdata <= sr_swdata;
            s_valid   <= sq2_rd;
            if (sq2_rd) begin
                s_data <= sr_data; s_ce <= sr_ce; s_ue <= sr_ue; s_hit <= sq2_hit;
            end
            if (en && we && !raw)
                for (k = 0; k < R; k = k + 1)
                    if (sw_valid[k] && sw_addr[AW*k +: AW] == addr) sw_data[CW*k +: CW] <= w_code;
            if (cfg_clear) begin
                sel0_flat <= {SELW*P{1'b0}}; sel1_flat <= {SELW*P{1'b0}}; sw_valid <= {R{1'b0}};
            end else if (sig_shift) begin
                sel0_flat <= sig_next[SELW*P-1 : 0];
                sel1_flat <= sig_next[2*SELW*P-1 : SELW*P];
                sw_valid  <= sig_next[2*SELW*P+R-1 : 2*SELW*P];
                sw_addr   <= sig_next[L-1 : 2*SELW*P+R];
            end else begin
                if (steer_we) begin
                    sel0_flat[SELW*steer_part +: SELW] <= steer_sel0;
                    sel1_flat[SELW*steer_part +: SELW] <= steer_sel1;
                end
                if (spare_we && spare_count < RQ) begin
                    for (k = 0; k < R; k = k + 1)
                        if (spare_count == k[QW-1:0]) begin
                            sw_valid[k]        <= 1'b1;
                            sw_addr[AW*k +: AW] <= spare_addr;
                        end
                end else if (mig_we && spare_count < RQ) begin
                    for (k = 0; k < R; k = k + 1)
                        if (spare_count == k[QW-1:0]) begin
                            sw_valid[k]         <= 1'b1;
                            sw_addr[AW*k +: AW] <= mig_addr;
                            sw_data[CW*k +: CW] <= mig_code;
                        end
                end
            end
        end
    end

    wire unused = &{1'b0, q2_addr};
endmodule
