`timescale 1ns/1ps
// Repair datapath around the physical memory word.
//   write: data[DW-1:0] -> Hsiao encoder -> bit steering -> memory din[PW-1:0]
//   read : memory dout[PW-1:0] -> input register -> inverse steering -> spare-word mux -> decoder
//          -> output register
// Physical bits [CW-1:0] hold the codeword, bits CW and CW+1 are the two spare columns.  The
// steering select of each spare column is looked up per address partition (upper PBITS address
// bits).  Read data is valid three clock edges after the request: the memory launches dout on
// the falling edge, the input register captures it on the next rising edge together with the
// repair state of that moment (steering entry, spare-word hit and data), and steering, the
// spare-word mux and the ECC decoder work off the registers only — so a write to a
// spare-mapped address right after a read request cannot change what that read returns.
module triad_datapath #(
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
    // memory port
    output wire             m_csb,
    output wire             m_web,
    output wire [AW-1:0]    m_addr,
    output wire [PW-1:0]    m_din,
    input  wire [PW-1:0]    m_dout
);
    localparam P  = 1 << PBITS;
    localparam CW = PW - 2;   // codeword width
    localparam [QW-1:0] RQ = R[QW-1:0];

    reg [SELW*P-1:0] sel0_flat;
    reg [SELW*P-1:0] sel1_flat;
    reg [R-1:0]      sw_valid;
    reg [AW*R-1:0]   sw_addr;
    reg [CW*R-1:0]   sw_data;

    // Repair signature S = {sw_addr, sw_valid, sel1_flat, sel0_flat}, L = 2*SELW*P + (AW+1)*R:
    // S[SELW*p +: SELW] = sel0 of partition p, S[SELW*P + SELW*p +: SELW] = sel1 of p,
    // S[2*SELW*P + i] = sw_valid[i], S[2*SELW*P + R + AW*i +: AW] = spare-word address i.  A
    // shift pushes sig_in into S[0] and drops S[L-1] on sig_out, so L shifts with sig_in =
    // sig_out restore the state (export), and L shifts feeding the saved bits MSB first reload
    // it (import).  Spare-word data is not part of the signature: memory contents are lost at
    // reset anyway.
    localparam L = 2*SELW*P + (AW+1)*R;
    wire [L-1:0] sig_val  = {sw_addr, sw_valid, sel1_flat, sel0_flat};
    wire [L-1:0] sig_next = {sig_val[L-2:0], sig_in};
    assign sig_out = sig_val[L-1];

    // spare_count = popcount(sw_valid); spare words are allocated in index order, so the valid
    // bits form a thermometer code and the count is also the index of the next free word.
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
    generate
        if (DW == 24) begin : g_enc
            ecc30_24_enc u_enc (.d(wdata[DW-1:0]), .c(w_code));
        end else begin : g_enc
            ecc39_32_enc u_enc (.d(wdata[DW-1:0]), .c(w_code));
        end
    endgenerate
    wire [PW-1:0] w_pad = {2'b00, w_code};
    wire [PW-1:0] w_rep = {w_s1[SELW-1] & w_pad[w_s1[SELW-2:0]],
                           w_s0[SELW-1] & w_pad[w_s0[SELW-2:0]], w_code};

    assign m_csb  = ~en;
    assign m_web  = ~we;
    assign m_addr = addr;
    assign m_din  = raw ? wdata : w_rep;

    // ---------------------------------------------------------------- read path
    // stage 1: the request address; stage 2: the launched memory word plus the repair state of
    // the same instant (steering entry, spare-word hit and data); stage 3: inverse steering,
    // spare-word mux and ECC decode off the stage-2 registers.
    reg              q_rd, q2_rd;
    reg  [AW-1:0]    q_addr, q2_addr;
    reg  [PW-1:0]    m_dout_q;
    reg  [SELW-1:0]  q2_s0, q2_s1;
    reg              q2_hit;
    reg  [CW-1:0]    q2_swdata;

    wire [PBITS-1:0] r_part = q_addr[AW-1 -: PBITS];
    wire [SELW-1:0]  r_s0   = sel0_flat[SELW*r_part +: SELW];
    wire [SELW-1:0]  r_s1   = sel1_flat[SELW*r_part +: SELW];

    // spare-word lookup against the stage-1 address: evaluated while the memory data is being
    // captured, so a write to the same spare-mapped address on this very edge still forwards
    // the old content (nonblocking update order), exactly as the memory itself does.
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
                end
            end
        end
    end

    wire unused = &{1'b0, q2_addr};
endmodule
