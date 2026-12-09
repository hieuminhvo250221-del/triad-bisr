// Harness of rtl/ecc_audit_p.v (formal/audit_p.sby): small store (NE = 4 entries, 8 addresses), free inputs
// (events never overlap, but they may follow each other in consecutive cycles - the registered store is built for
// that).  The properties themselves are inside the module (`ifdef FORMAL`).
module audit_p_formal (input wire clk);
    (* anyseq *) wire rst_n_s, clear;
    (* anyseq *) wire [4:0] cfg_k;
    (* anyseq *) wire seed_we, a_valid, l_valid, a_hit;
    (* anyseq *) wire [2:0] seed_addr, a_addr, l_addr;
    (* anyseq *) wire [7:0] a_diff;
    (* anyseq *) wire [3:0] a_s0, a_s1;
    reg ev_q = 1'b0, init = 1'b1;
    wire ev = seed_we | l_valid | a_valid;
    always @(posedge clk) begin
        ev_q <= ev;
        init <= 1'b0;
    end
    wire rst_n = init ? 1'b0 : 1'b1;
    always @* begin
        assume (!(seed_we & l_valid) && !(seed_we & a_valid) && !(l_valid & a_valid));
    end
    wire busy, over, multi;
    wire [5:0] count;
    ecc_audit_p #(.AW(3), .CW(6), .PW(8), .SELW(4), .NE(4)) dut (
        .clk(clk), .rst_n(rst_n), .clear(clear), .cfg_k(cfg_k), .seed_we(seed_we), .seed_addr(seed_addr),
        .a_valid(a_valid), .a_addr(a_addr), .a_diff(a_diff), .a_s0(a_s0), .a_s1(a_s1), .a_hit(a_hit),
        .l_valid(l_valid), .l_addr(l_addr), .busy(busy), .count(count), .over(over), .multi(multi));
endmodule
