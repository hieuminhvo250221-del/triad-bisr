`timescale 1ns/1ps
// Store of the words that rely on the ECC (docs/05_architecture.md, section 8).
// Fed by three kinds of events, never closer than two cycles:
//   seed   : a single-fault word that pass 2 leaves to the ECC (address from the controller)
//   audit  : one failing raw read of the audit pass; the fault vector is classified through the steering entry
//            and the spare-word hit of that read: spare word -> nothing, one effective bit -> insert, more -> `multi`
//   l_valid: a read of pass 3 that the ECC corrected
// The store holds NE distinct addresses; one more distinct address sets count = NE + 1 (sticky overflow).
module ecc_audit #(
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
    output reg  [5:0]      count,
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

    // stage 2: append an address that is not among the first `count` entries
    reg [AW-1:0] mem [0:NE-1];
    reg          present;
    integer      i;
    always @* begin
        present = 1'b0;
        for (i = 0; i < NE; i = i + 1)
            if (i < count && mem[i] == ins_a) present = 1'b1;
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) count <= 6'd0;
        else if (clear) count <= 6'd0;
        else if (ins_v && !present) begin
            if (count < NE) begin
                mem[count[4:0]] <= ins_a;
                count <= count + 6'd1;
            end else count <= NE + 1;
        end
    end
    assign over = (count > {1'b0, cfg_k});

`ifdef FORMAL
    // properties checked by formal/audit.sby
    reg f_past = 1'b0;
    reg [5:0] f_count_q;
    always @(posedge clk) begin
        f_past <= 1'b1;
        f_count_q <= count;
        if (rst_n) begin
            assert (count <= NE + 1);
            assert (over == (count > {1'b0, cfg_k}));
            for (i = 0; i < NE; i = i + 1)
                for (k = 0; k < NE; k = k + 1)
                    if (i < k && k < count) assert (mem[i] != mem[k]);
            if (f_past && !$past(clear) && $past(rst_n)) assert (count >= f_count_q);
            if (f_past && $past(clear) && $past(rst_n)) assert (count == 0);
        end
    end
    integer k;
`endif
endmodule
