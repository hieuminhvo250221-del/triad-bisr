// Unbounded check of the repair datapath (run via formal/roundtrip.sby, k-induction).
// The harness repeats a seven-step sequence from an ARBITRARY internal state of triad_datapath:
//   0 clear the repair configuration      4 read word A
//   1 program it                          5 wait
//   2 write word A (arbitrary data)       6 wait
//   3 wait                                7 check: the data comes back, no uncorrectable flag
// Task `steer`: the steering entry of A's partition is an arbitrary legal constant; the stuck-at
//   faults of word A are arbitrary as long as, after steering, at most one faulty code bit is left
//   and a spare column that is in use is fault-free (what the allocator guarantees for a word it
//   leaves to steering and ECC).
// Task `spare`: word A is given a spare word; its stuck-at faults are completely arbitrary.
// Because the sequence re-creates all state that matters, induction over one period proves the
// property for every reachable AND unreachable starting state, i.e. without a depth bound.
module roundtrip_formal #(parameter SPARE = 0) (
    input wire clk
);
    (* anyconst *) wire [7:0]  A;
    (* anyconst *) wire [31:0] sa0;     // stuck-at-0 mask of word A
    (* anyconst *) wire [31:0] sa1;     // stuck-at-1 mask of word A
    (* anyconst *) wire [5:0]  s0;      // steering entry {valid, column} of spare column 0
    (* anyconst *) wire [5:0]  s1;
    (* anyseq *)   wire [23:0] wdata;
    wire [31:0] sa = sa0 | sa1;

    reg [2:0] ph;
    reg       armed;                    // a full sequence has started since power-up
    initial begin
        ph = 3'd0;
        armed = 1'b0;
    end
    always @(posedge clk) begin
        ph <= (ph >= 3'd7) ? 3'd0 : ph + 3'd1;
        if (ph == 3'd0) armed <= 1'b1;
    end

    wire clear   = (ph == 3'd0);
    wire program = (ph == 3'd1);
    wire wr      = (ph == 3'd2);
    wire rd      = (ph == 3'd4);

    wire [23:0] rdata;
    wire        rvalid, rd_ce, rd_ue, sig_out, m_csb, m_web;
    wire [31:0] rraw, m_din;
    wire [2:0]  spare_count;
    wire [7:0]  m_addr;

    triad_datapath #(.PBITS(1), .R(1)) u_dpath (
        .clk(clk), .rst_n(1'b1),
        .en(wr | rd), .we(wr), .raw(1'b0), .addr(A), .wdata({8'd0, wdata}),
        .rvalid(rvalid), .rdata(rdata), .rd_ce(rd_ce), .rd_ue(rd_ue), .rraw(rraw),
        .cfg_clear(clear), .steer_we(program), .steer_part(A[7]),
        .steer_sel0(SPARE ? 6'd0 : s0), .steer_sel1(SPARE ? 6'd0 : s1),
        .spare_we(program && SPARE), .spare_addr(A), .spare_count(spare_count),
        .sig_shift(1'b0), .sig_in(1'b0), .sig_out(sig_out),
        .m_csb(m_csb), .m_web(m_web), .m_addr(m_addr), .m_din(m_din), .m_dout(dout_r));

    // one-word model of the macro: stuck bits are forced on every write
    reg [31:0] mem, dout_r;
    reg [23:0] expect;
    always @(posedge clk) begin
        if (!m_csb && !m_web && m_addr == A)
            mem <= (m_din & ~sa0) | sa1;
        if (!m_csb && m_web)
            dout_r <= (m_addr == A) ? mem : 32'd0;
        if (wr) expect <= wdata;
        if (armed && ph == 3'd7) begin
            assert(rvalid);
            assert(rdata == expect);
            assert(!rd_ue);
        end
    end

    reg [29:0] eff;
    always @* begin
        assume((sa0 & sa1) == 32'd0);
        eff = sa[29:0];
        if (!SPARE) begin
            if (s0[5]) begin
                assume(s0[4:0] < 30);
                eff[s0[4:0]] = 1'b0;
                assume(!sa[30]);
            end
            if (s1[5]) begin
                assume(s1[4:0] < 30);
                eff[s1[4:0]] = 1'b0;
                assume(!sa[31]);
            end
            if (s0[5] && s1[5])
                assume(s0[4:0] != s1[4:0]);
            assume((eff & (eff - 30'd1)) == 30'd0);
        end
    end
endmodule
