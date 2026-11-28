`timescale 1ns/1ps
// Classification of one word under a steering option: o = {valid, column} per spare column.
// The fault vector of the codeword takes the spare column's own fault bit at the steered position.
// Helper `word_class` shares this file with `alloc_enum`.
/* verilator lint_off DECLFILENAME */
module word_class #(
    parameter CW   = 30,                 // codeword width
    parameter SELW = 1 + $clog2(CW)      // steering entry {valid, column}
) (
    input  wire [CW+1:0]   row,
    input  wire [SELW-1:0] o0,
    input  wire [SELW-1:0] o1,
    output wire            multi,   // two or more faulty bits left: needs a spare word
    output wire            single   // exactly one faulty bit left: ECC, or a spare word if one is left over
);
    localparam NP = 1 << $clog2(CW);     // bit vector padded to a power of two
    reg  [CW-1:0] v;
    reg  [NP-1:0] any_n, multi_n;        // any/multi of each tree group, root at index 0
    integer       l, j;
    always @* begin
        v = row[CW-1:0];
        if (o0[SELW-1]) v[o0[SELW-2:0]] = row[CW];
        if (o1[SELW-1]) v[o1[SELW-2:0]] = row[CW+1];
        // balanced pair-count tree: multi[0] is at least two bits set, any[0] at least one
        any_n   = {NP{1'b0}};
        any_n[CW-1:0] = v;
        multi_n = {NP{1'b0}};
        for (l = 1; l < NP; l = l << 1)
            for (j = 0; j < NP; j = j + 2*l) begin
                multi_n[j] = multi_n[j] | multi_n[j+l] | (any_n[j] & any_n[j+l]);
                any_n[j]   = any_n[j] | any_n[j+l];
            end
    end
    assign multi  = multi_n[0];
    assign single = any_n[0] & ~multi_n[0];
endmodule

// Fault bitmap of one address window and exhaustive evaluation of its steering options.
// One option per clock cycle, (CW+1) x (CW+1) slots: c0 outer, c1 inner, "unused" first, then
// columns in ascending order; only columns that have a fault in the window are considered.  For
// every number q of spare words, e[q] is the minimum number of ECC-consumed words (63 =
// impossible); the first option reaching e[q_sel] is kept in (best0, best1) together with its
// number of conflict words.
// The evaluation is a four-stage pipeline, one option per cycle: S1 registers the decoded
// option (o0, o1, legality), S2a registers its per-word classification (wm conflict words,
// ws single-fault words), S2b registers the counts of those vectors, S3 updates e_flat/best.
// `done` rises three cycles after the last option was launched, when it has passed S3;
// e_flat/best then hold the same values a single-cycle evaluation would produce.
module alloc_enum #(
    parameter WBITS = 4,                 // window of 2**WBITS words
    parameter R     = 2,
    parameter CW    = 30,                // codeword width
    // derived (do not override)
    parameter PW    = CW + 2,            // physical bits: codeword + 2 spare columns
    parameter SELW  = 1 + $clog2(CW),    // steering entry {valid, column}
    parameter IW    = $clog2(CW + 1),    // option index: 0 = unused, n = column n-1
    parameter QW    = (R < 8) ? 3 : 4    // "number of spare words" width
) (
    input  wire               clk,
    input  wire               rst_n,
    input  wire               clear,
    input  wire               f_valid,
    input  wire [WBITS-1:0]   f_idx,
    input  wire [PW-1:0]      f_diff,
    input  wire               start,
    input  wire [QW-1:0]      q_sel,
    output reg                busy,
    output reg                done,
    output reg  [6*(R+1)-1:0] e_flat,
    output reg  [SELW-1:0]    best0,
    output reg  [SELW-1:0]    best1,
    output reg  [6:0]         best_nm,
    input  wire [WBITS-1:0]   c_idx,
    output wire               c_multi,
    output wire               c_single
);
    localparam WIN = 1 << WBITS;
    localparam CNTW = (WBITS < 7) ? 7 : WBITS + 1;   // width of the word counts (a full window must not wrap)
    localparam [IW-1:0] CLAST = CW[IW-1:0];   // last option index: column CW-1
    reg [PW*WIN-1:0] bm;

    reg [CW-1:0] uni;
    integer      u;
    always @* begin
        uni = {CW{1'b0}};
        for (u = 0; u < WIN; u = u + 1) uni = uni | bm[PW*u +: CW];
    end

    reg  [IW-1:0] i0, i1;   // next option to launch: 0 = spare column unused, n = column n-1
    reg           launch;   // options are still being fed into the pipeline
    wire [IW-1:0] c0 = i0 - {{(IW-1){1'b0}}, 1'b1};
    wire [IW-1:0] c1 = i1 - {{(IW-1){1'b0}}, 1'b1};
    wire [SELW-1:0] o0 = (i0 == {IW{1'b0}}) ? {SELW{1'b0}} : {1'b1, c0};
    wire [SELW-1:0] o1 = (i1 == {IW{1'b0}}) ? {SELW{1'b0}} : {1'b1, c1};
    wire       ok0 = (i0 == {IW{1'b0}}) | uni[c0];
    wire       ok1 = (i1 == {IW{1'b0}}) | uni[c1];
    wire       legal = ok0 & ok1 & ~((i0 != {IW{1'b0}}) & (i0 == i1));

    // S1: decoded option
    reg [SELW-1:0] s1_o0, s1_o1;
    reg            s1_legal, s1_v, s1_last;

    // S2a: per-word classification of the S1 option through the fault bitmap
    wire [WIN-1:0] wm, ws;
    genvar g;
    generate
        for (g = 0; g < WIN; g = g + 1) begin : g_word
            word_class #(.CW(CW)) u_wc (
                .row(bm[PW*g +: PW]), .o0(s1_o0), .o1(s1_o1), .multi(wm[g]), .single(ws[g]));
        end
    endgenerate

    reg [WIN-1:0]  s2a_wm, s2a_ws;
    reg [SELW-1:0] s2a_o0, s2a_o1;
    reg            s2a_legal, s2a_v, s2a_last;

    // S2b: counts of the S2a vectors
    function [CNTW-1:0] count;
        input [WIN-1:0] x;
        integer n;
        begin
            count = {CNTW{1'b0}};
            for (n = 0; n < WIN; n = n + 1) count = count + {{(CNTW-1){1'b0}}, x[n]};
        end
    endfunction
    wire [CNTW-1:0] nm = count(s2a_wm);
    wire [CNTW-1:0] ns = count(s2a_ws);

    reg [CNTW-1:0] s2b_nm, s2b_ns;
    reg [SELW-1:0] s2b_o0, s2b_o1;
    reg            s2b_legal, s2b_v, s2b_last;

    // S3: running minimum of ECC words per spare-word count, first option wins ties
    reg [6*(R+1)-1:0] e_next;
    reg [R:0]         better;
    reg [CNTW-1:0]    room, val;
    integer           q;
    always @* begin
        e_next = e_flat;
        better = {(R+1){1'b0}};
        room   = {CNTW{1'b0}};
        val    = {CNTW{1'b0}};
        for (q = 0; q <= R; q = q + 1) begin
            if (s2b_v && s2b_legal && (q[CNTW-1:0] >= s2b_nm)) begin
                room = q[CNTW-1:0] - s2b_nm;
                val  = (s2b_ns > room) ? (s2b_ns - room) : {CNTW{1'b0}};
                if (val > {{(CNTW-6){1'b0}}, 6'd63}) val = {{(CNTW-6){1'b0}}, 6'd63};
                if (val[5:0] < e_flat[6*q +: 6]) begin
                    e_next[6*q +: 6] = val[5:0];
                    better[q] = 1'b1;
                end
            end
        end
    end
    wire [(1<<QW)-1:0] better_pad = {{((1<<QW)-R-1){1'b0}}, better};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            bm <= {PW*WIN{1'b0}};
            busy <= 1'b0; done <= 1'b0;
            e_flat <= {(R+1){6'd63}};
            best0 <= {SELW{1'b0}}; best1 <= {SELW{1'b0}}; best_nm <= 7'd0;
            i0 <= {IW{1'b0}}; i1 <= {IW{1'b0}}; launch <= 1'b0;
            s1_o0 <= {SELW{1'b0}}; s1_o1 <= {SELW{1'b0}};
            s1_legal <= 1'b0; s1_v <= 1'b0; s1_last <= 1'b0;
            s2a_wm <= {WIN{1'b0}}; s2a_ws <= {WIN{1'b0}};
            s2a_o0 <= {SELW{1'b0}}; s2a_o1 <= {SELW{1'b0}};
            s2a_legal <= 1'b0; s2a_v <= 1'b0; s2a_last <= 1'b0;
            s2b_nm <= {CNTW{1'b0}}; s2b_ns <= {CNTW{1'b0}}; s2b_o0 <= {SELW{1'b0}}; s2b_o1 <= {SELW{1'b0}};
            s2b_legal <= 1'b0; s2b_v <= 1'b0; s2b_last <= 1'b0;
        end else begin
            done <= 1'b0;
            if (clear) bm <= {PW*WIN{1'b0}};
            else if (f_valid) bm[PW*f_idx +: PW] <= bm[PW*f_idx +: PW] | f_diff;
            if (start) begin
                busy <= 1'b1; launch <= 1'b1;
                i0 <= {IW{1'b0}}; i1 <= {IW{1'b0}};
                e_flat <= {(R+1){6'd63}};
                best0 <= {SELW{1'b0}}; best1 <= {SELW{1'b0}}; best_nm <= 7'd0;
                s1_v <= 1'b0; s2a_v <= 1'b0; s2b_v <= 1'b0;
            end else if (busy) begin
                // S3: update the cost table and the best option seen so far
                e_flat <= e_next;
                if (better_pad[q_sel]) begin
                    best0 <= s2b_o0; best1 <= s2b_o1; best_nm <= s2b_nm;
                end
                if (s2b_v && s2b_last) begin
                    busy <= 1'b0; done <= 1'b1;
                end
                // S2b: register the counts of the S2a vectors
                s2b_nm <= nm; s2b_ns <= ns;
                s2b_o0 <= s2a_o0; s2b_o1 <= s2a_o1;
                s2b_legal <= s2a_legal; s2b_v <= s2a_v; s2b_last <= s2a_last;
                // S2a: register the per-word classification of the S1 option
                s2a_wm <= wm; s2a_ws <= ws;
                s2a_o0 <= s1_o0; s2a_o1 <= s1_o1;
                s2a_legal <= s1_legal; s2a_v <= s1_v; s2a_last <= s1_last;
                // S1: decode and launch the next option
                if (launch) begin
                    s1_o0 <= o0; s1_o1 <= o1; s1_legal <= legal; s1_v <= 1'b1;
                    s1_last <= (i0 == CLAST) & (i1 == CLAST);
                    if (i1 != CLAST) i1 <= i1 + {{(IW-1){1'b0}}, 1'b1};
                    else begin
                        i1 <= {IW{1'b0}};
                        if (i0 != CLAST) i0 <= i0 + {{(IW-1){1'b0}}, 1'b1};
                        else launch <= 1'b0;
                    end
                end else s1_v <= 1'b0;
            end
        end
    end

    // scan-side classification is registered: the controller presents c_idx one cycle
    // (phase 0) and consumes c_multi/c_single the next (phase 1).
    wire c_multi_w, c_single_w;
    reg  c_multi_q, c_single_q;
    word_class #(.CW(CW)) u_cls (
        .row(bm[PW*c_idx +: PW]), .o0(best0), .o1(best1), .multi(c_multi_w), .single(c_single_w));
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            c_multi_q <= 1'b0; c_single_q <= 1'b0;
        end else begin
            c_multi_q <= c_multi_w; c_single_q <= c_single_w;
        end
    end
    assign c_multi  = c_multi_q;
    assign c_single = c_single_q;
endmodule
/* verilator lint_on DECLFILENAME */
