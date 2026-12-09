`timescale 1ns/1ps
// ecc_audit against ecc_audit_p at the real size (AW = 8, CW = 30, NE = 31),
// sharing all inputs; tb/test_audit.py checks the four outputs cycle by cycle.
module audit_pair_tb (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        clear,
    input  wire [4:0]  cfg_k,
    input  wire        seed_we,
    input  wire [7:0]  seed_addr,
    input  wire        a_valid,
    input  wire [7:0]  a_addr,
    input  wire [31:0] a_diff,
    input  wire [5:0]  a_s0,
    input  wire [5:0]  a_s1,
    input  wire        a_hit,
    input  wire        l_valid,
    input  wire [7:0]  l_addr,
    output wire        busy0,
    output wire [5:0]  count0,
    output wire        over0,
    output wire        multi0,
    output wire        busy1,
    output wire [5:0]  count1,
    output wire        over1,
    output wire        multi1
);
    ecc_audit #(.AW(8), .CW(30), .NE(31)) dut0 (
        .clk(clk), .rst_n(rst_n), .clear(clear), .cfg_k(cfg_k), .seed_we(seed_we), .seed_addr(seed_addr),
        .a_valid(a_valid), .a_addr(a_addr), .a_diff(a_diff), .a_s0(a_s0), .a_s1(a_s1), .a_hit(a_hit),
        .l_valid(l_valid), .l_addr(l_addr), .busy(busy0), .count(count0), .over(over0), .multi(multi0));
    ecc_audit_p #(.AW(8), .CW(30), .NE(31)) dut1 (
        .clk(clk), .rst_n(rst_n), .clear(clear), .cfg_k(cfg_k), .seed_we(seed_we), .seed_addr(seed_addr),
        .a_valid(a_valid), .a_addr(a_addr), .a_diff(a_diff), .a_s0(a_s0), .a_s1(a_s1), .a_hit(a_hit),
        .l_valid(l_valid), .l_addr(l_addr), .busy(busy1), .count(count1), .over(over1), .multi(multi1));
endmodule
