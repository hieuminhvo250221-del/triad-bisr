// Equivalence of rtl/ecc_audit.v against rtl/ecc_audit_p.v: same free inputs
// (events may overlap and come in consecutive cycles), no assumption but reset in the first cycle.
// The four ports busy, count, over, multi must be equal in every cycle.
// formal/audit_eq.sby: unbounded proof (abc pdr) at the small size (AW = 3, CW = 6, NE = 4);
// formal/audit_eq_big.sby: bounded check at the real size (AW = 8, CW = 30, NE = 31).
module audit_eq_formal #(
    parameter AW = 3,
    parameter CW = 6,
    parameter NE = 4
) (input wire clk);
    localparam PW   = CW + 2;
    localparam SELW = 1 + $clog2(CW);
    (* anyseq *) wire clear;
    (* anyseq *) wire [4:0] cfg_k;
    (* anyseq *) wire seed_we, a_valid, l_valid, a_hit;
    (* anyseq *) wire [AW-1:0] seed_addr, a_addr, l_addr;
    (* anyseq *) wire [PW-1:0] a_diff;
    (* anyseq *) wire [SELW-1:0] a_s0, a_s1;
    reg init = 1'b1;
    always @(posedge clk) init <= 1'b0;
    wire rst_n = init ? 1'b0 : 1'b1;
    wire busy0, over0, multi0, busy1, over1, multi1;
    wire [5:0] count0, count1;
    ecc_audit #(.AW(AW), .CW(CW), .NE(NE)) dut0 (
        .clk(clk), .rst_n(rst_n), .clear(clear), .cfg_k(cfg_k), .seed_we(seed_we), .seed_addr(seed_addr),
        .a_valid(a_valid), .a_addr(a_addr), .a_diff(a_diff), .a_s0(a_s0), .a_s1(a_s1), .a_hit(a_hit),
        .l_valid(l_valid), .l_addr(l_addr), .busy(busy0), .count(count0), .over(over0), .multi(multi0));
    ecc_audit_p #(.AW(AW), .CW(CW), .NE(NE)) dut1 (
        .clk(clk), .rst_n(rst_n), .clear(clear), .cfg_k(cfg_k), .seed_we(seed_we), .seed_addr(seed_addr),
        .a_valid(a_valid), .a_addr(a_addr), .a_diff(a_diff), .a_s0(a_s0), .a_s1(a_s1), .a_hit(a_hit),
        .l_valid(l_valid), .l_addr(l_addr), .busy(busy1), .count(count1), .over(over1), .multi(multi1));
    always @(posedge clk) begin
        if (rst_n) begin
            assert (busy0 == busy1);
            assert (count0 == count1);
            assert (over0 == over1);
            assert (multi0 == multi1);
        end
    end
endmodule
