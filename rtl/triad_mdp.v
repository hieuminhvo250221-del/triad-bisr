`timescale 1ns/1ps
// Per-memory repair datapath of TRIAD-M: triad_datapath without spare words.  The spare words
// live in the shared spare_pool; this module only offers the pool its write (the code word of
// every ordinary write) and asks it for the word of the stage-1 read address.
//   write: data[DW-1:0] -> Hsiao encoder -> bit steering -> memory din[PW-1:0]
//   read : memory dout[PW-1:0] -> input register -> inverse steering -> spare-word mux -> decoder
//          -> output register
// Physical bits [CW-1:0] hold the codeword, bits CW and CW+1 are the two spare columns.  The
// steering select of each spare column is looked up per address partition (upper PBITS address
// bits).  Read data is valid three clock edges after the request, as in triad_datapath: the
// pool's answer for the request address is registered together with the memory word and the
// steering entry, so a later write cannot change what an earlier read returns.
// The steering tables are two serial segments of the repair signature (sig0 for spare column 0,
// sig1 for spare column 1); each shifts towards the MSB: bit 0 takes the input, the top bit is
// the output.
module triad_mdp #(
    parameter AW    = 8,   // log2(words of this memory)
    parameter DW    = 24,  // user data bits: 24 -> Hsiao (30,24), 32 -> (39,32)
    parameter PBITS = 4,   // 2**PBITS address partitions of this memory (1..7)
    // derived (do not override)
    parameter PW    = DW + ((DW == 24) ? 6 : 7) + 2,  // codeword + 2 spare columns
    parameter SELW  = 1 + $clog2(PW - 2),           // steering entry {valid, column}
    parameter CW    = PW - 2                        // codeword width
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
    // repair-signature segments
    input  wire             sig_shift,  // shift both segments once when high (ignored under cfg_clear)
    input  wire             sig0_in,
    output wire             sig0_out,
    input  wire             sig1_in,
    output wire             sig1_out,
    // spare-word pool
    output wire             pool_wr,
    output wire [CW-1:0]    pool_wcode,
    output wire [AW-1:0]    pool_raddr,
    input  wire             pool_hit,
    input  wire [CW-1:0]    pool_rdata,
    // memory port
    output wire             m_csb,
    output wire             m_web,
    output wire [AW-1:0]    m_addr,
    output wire [PW-1:0]    m_din,
    input  wire [PW-1:0]    m_dout
);
    localparam P  = 1 << PBITS;

    reg [SELW*P-1:0] sel0_flat;
    reg [SELW*P-1:0] sel1_flat;

    wire [SELW*P-1:0] sig0_next = {sel0_flat[SELW*P-2:0], sig0_in};
    wire [SELW*P-1:0] sig1_next = {sel1_flat[SELW*P-2:0], sig1_in};
    assign sig0_out = sel0_flat[SELW*P-1];
    assign sig1_out = sel1_flat[SELW*P-1];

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

    assign pool_wr    = en & we & ~raw;
    assign pool_wcode = w_code;

    // ---------------------------------------------------------------- read path
    // stage 1: the request address; stage 2: the launched memory word plus the repair state of
    // the same instant (steering entry, pool hit and data); stage 3: inverse steering, spare-word
    // mux and ECC decode off the stage-2 registers.
    reg              q_rd, q2_rd;
    reg  [AW-1:0]    q_addr, q2_addr;
    reg  [PW-1:0]    m_dout_q;
    reg  [SELW-1:0]  q2_s0, q2_s1;
    reg              q2_hit;
    reg  [CW-1:0]    q2_swdata;

    wire [PBITS-1:0] r_part = q_addr[AW-1 -: PBITS];
    wire [SELW-1:0]  r_s0   = sel0_flat[SELW*r_part +: SELW];
    wire [SELW-1:0]  r_s1   = sel1_flat[SELW*r_part +: SELW];

    assign pool_raddr = q_addr;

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
        end else begin
            q_rd   <= en & ~we;
            q_addr <= addr;
            q2_rd    <= q_rd;
            q2_addr  <= q_addr;
            m_dout_q <= m_dout;
            q2_s0    <= r_s0;
            q2_s1    <= r_s1;
            q2_hit   <= pool_hit;
            q2_swdata <= pool_rdata;
            rvalid <= q2_rd;
            if (q2_rd) begin
                rdata <= r_data; rd_ce <= r_ce; rd_ue <= r_ue; rraw <= m_dout_q;
                rs0 <= q2_s0; rs1 <= q2_s1; rhit <= q2_hit;
            end
            if (cfg_clear) begin
                sel0_flat <= {SELW*P{1'b0}}; sel1_flat <= {SELW*P{1'b0}};
            end else if (sig_shift) begin
                sel0_flat <= sig0_next;
                sel1_flat <= sig1_next;
            end else begin
                if (steer_we) begin
                    sel0_flat[SELW*steer_part +: SELW] <= steer_sel0;
                    sel1_flat[SELW*steer_part +: SELW] <= steer_sel1;
                end
            end
        end
    end

    wire unused = &{1'b0, q2_addr};
endmodule
