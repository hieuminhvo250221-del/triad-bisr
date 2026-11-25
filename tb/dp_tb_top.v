`timescale 1ns/1ps
// Unit-test harness: repair datapath + faulty memory model.
module dp_tb_top #(
    parameter AW = 8, parameter DW = 24, parameter PBITS = 4, parameter R = 2,
    parameter PW = DW + ((DW == 24) ? 6 : 7) + 2,
    parameter SELW = 1 + $clog2(PW - 2), parameter QW = (R < 8) ? 3 : 4
) (
    input  wire             clk,
    input  wire             rst_n,
    input  wire             en,
    input  wire             we,
    input  wire             raw,
    input  wire [AW-1:0]    addr,
    input  wire [PW-1:0]    wdata,
    output wire             rvalid,
    output wire [DW-1:0]    rdata,
    output wire             rd_ce,
    output wire             rd_ue,
    output wire [PW-1:0]    rraw,
    input  wire             cfg_clear,
    input  wire             steer_we,
    input  wire [PBITS-1:0] steer_part,
    input  wire [SELW-1:0]  steer_sel0,
    input  wire [SELW-1:0]  steer_sel1,
    input  wire             spare_we,
    input  wire [AW-1:0]    spare_addr,
    output wire [QW-1:0]    spare_count,
    input  wire             sig_shift,
    input  wire             sig_in,
    output wire             sig_out
);
    wire        m_csb, m_web;
    wire [AW-1:0] m_addr;
    wire [PW-1:0] m_din, m_dout;

    triad_datapath #(.AW(AW), .DW(DW), .PBITS(PBITS), .R(R)) u_dp (
        .clk(clk), .rst_n(rst_n), .en(en), .we(we), .raw(raw), .addr(addr), .wdata(wdata),
        .rvalid(rvalid), .rdata(rdata), .rd_ce(rd_ce), .rd_ue(rd_ue), .rraw(rraw),
        .cfg_clear(cfg_clear), .steer_we(steer_we), .steer_part(steer_part),
        .steer_sel0(steer_sel0), .steer_sel1(steer_sel1),
        .spare_we(spare_we), .spare_addr(spare_addr), .spare_count(spare_count),
        .sig_shift(sig_shift), .sig_in(sig_in), .sig_out(sig_out),
        .m_csb(m_csb), .m_web(m_web), .m_addr(m_addr), .m_din(m_din), .m_dout(m_dout));

    triad_mem #(.AW(AW), .PW(PW)) u_mem (
        .clk(clk), .csb(m_csb), .web(m_web), .addr(m_addr), .din(m_din), .dout(m_dout));
endmodule
