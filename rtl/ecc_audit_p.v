`timescale 1ns/1ps
// Registered store of the words that rely on the ECC: the ecc_audit function with a registered
// look-up, used only by triad_life_top (docs/05_architecture.md, section 8).
// Fed by three kinds of events; events may follow each other in consecutive cycles:
//   seed   : a single-fault word that pass 2 leaves to the ECC (address from the controller)
//   audit  : one failing raw read of the audit pass; the fault vector is classified through the steering entry
//            and the spare-word hit of that read: spare word -> nothing, one effective bit -> insert, more -> `multi`
//   l_valid: a read of pass 3 that the ECC corrected
// The store holds NE distinct addresses; one more distinct address sets count = NE + 1 (sticky overflow).
// The ports busy, count, over, multi are cycle-for-cycle identical to ecc_audit for any input sequence;
// that is proved by formal/audit_eq.sby (miter against ecc_audit) and exercised by tb/test_audit.py.
module ecc_audit_p #(
    parameter AW   = 8,
    parameter CW   = 30,                 // codeword width
    parameter PW   = CW + 2,
    parameter SELW = 1 + $clog2(CW),
    parameter NE   = 31
) (
    input  wire            clk,
    input  wire            rst_n,
    input  wire            clear,
    input  wire [4:0]      cfg_k,
    input  wire            seed_we,
    input  wire [AW-1:0]   seed_addr,
    input  wire            a_valid,
    input  wire [AW-1:0]   a_addr,
    input  wire [PW-1:0]   a_diff,
    input  wire [SELW-1:0] a_s0,
    input  wire [SELW-1:0] a_s1,
    input  wire            a_hit,
    input  wire            l_valid,
    input  wire [AW-1:0]   l_addr,
    output wire            busy,
    output wire [5:0]      count,
    output wire            over,
    output reg             multi
);
    wire c_multi, c_single;
    word_class #(.CW(CW), .SELW(SELW)) u_cls (.row(a_diff), .o0(a_s0), .o1(a_s1), .multi(c_multi), .single(c_single));

    // stage 1: the event, registered
    reg          ev, ins_v;
    reg [AW-1:0] ins_a;
    wire         a_ev = a_valid;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ev <= 1'b0; ins_v <= 1'b0; ins_a <= {AW{1'b0}}; multi <= 1'b0;
        end else if (clear) begin
            ev <= 1'b0; ins_v <= 1'b0; multi <= 1'b0;
        end else begin
            ev    <= seed_we | l_valid | a_ev;
            ins_v <= seed_we | l_valid | (a_valid & ~a_hit & c_single);
            ins_a <= seed_we ? seed_addr : l_valid ? l_addr : a_addr;
            if (a_valid & ~a_hit & c_multi) multi <= 1'b1;
        end
    end
    assign busy = ev;

    // the look-up: an address is present if it is among the first `cnt` entries
    reg [AW-1:0] mem [0:NE-1];
    reg [5:0]    cnt;
    reg          present;
    integer      i;
    always @* begin
        present = 1'b0;
        for (i = 0; i < NE; i = i + 1)
            if (i < cnt && mem[i] == ins_a) present = 1'b1;
    end

    // stage 2: the look-up result is registered.  The insertion in flight is not in mem yet, so the look-up
    // also compares with it (events may follow each other in consecutive cycles).
    reg          v2, dup2;
    reg [AW-1:0] a2;
    wire         fwd = v2 & ~dup2 & (a2 == ins_a);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin v2 <= 1'b0; dup2 <= 1'b0; a2 <= {AW{1'b0}}; end
        else if (clear) begin v2 <= 1'b0; dup2 <= 1'b0; end
        else begin v2 <= ins_v; dup2 <= present | fwd; a2 <= ins_a; end
    end

    wire ins = v2 & ~dup2;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) cnt <= 6'd0;
        else if (clear) cnt <= 6'd0;
        else if (ins) begin
            if (cnt < NE) begin mem[cnt[4:0]] <= a2; cnt <= cnt + 6'd1; end
            else cnt <= NE + 1;
        end
    end
    // the count the outside sees includes the insertion in flight
    localparam [5:0] NEP1 = NE + 1;
    assign count = !ins ? cnt : (cnt < NE) ? cnt + 6'd1 : NEP1;
    assign over = (count > {1'b0, cfg_k});

`ifdef FORMAL
    // properties checked by formal/audit_p.sby: store invariants on cnt/mem, port properties on count
    reg f_past = 1'b0;
    reg [5:0] f_count_q;
    integer k;
    always @(posedge clk) begin
        f_past <= 1'b1;
        f_count_q <= count;
        if (rst_n) begin
            assert (cnt <= NE + 1);
            assert (count <= NE + 1);
            assert (over == (count > {1'b0, cfg_k}));
            for (i = 0; i < NE; i = i + 1)
                for (k = 0; k < NE; k = k + 1)
                    if (i < k && k < cnt) assert (mem[i] != mem[k]);
            if (f_past && !$past(clear) && $past(rst_n)) assert (count >= f_count_q);
            if (f_past && $past(clear) && $past(rst_n)) assert (count == 0);
            // induction helper, not an assumption: the insertion in flight is not in the store yet
            for (i = 0; i < NE; i = i + 1)
                if (v2 & ~dup2 && i < cnt) assert (mem[i] != a2);
        end
    end
`endif
endmodule
