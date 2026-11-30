`timescale 1ns/1ps
// Control and status registers of the TRIAD-L wrapper for the CPU (offsets from 0x3000_0000):
//   0x00 CTRL   RW [0] bist_start (write 1 = one-cycle pulse, reads 0) [1] scrub_run [2] cfg_promote
//                  [3] log_hard (HARD_ECC events enter the event FIFO) [12:8] cfg_k
//   0x04 STATUS RO [0] bist_busy [1] bist_done (sticky, cleared by a BIST start) [2] bist_pass [4:3] fail_code
//                  [5] scrub_busy [6] budget_alarm [7] scrub_ue [8] cpu_ue (sticky) [9] event overflow (sticky)
//   0x08 REPAIR RO [5:0] stat_ecc_words [11:8] stat_spare_words
//   0x0C SCRUB  RO [7:0] stat_soft [11:8] stat_promoted [24:16] stat_ecc_field
//   0x10 UEADDR RO [7:0] scrub_ue_addr [23:16] address of the first CPU uncorrectable read
//   0x14 EVENT  RO a read pops a 16-entry FIFO of scrub events: [31] valid [9:8] kind [7:0] address
//   0x18 CPUCE  RW read: saturating 16-bit count of CPU reads corrected by the ECC; a write clears it and cpu_ue
//   0x1C SIG    RW write [0]=1: one signature shift with sig_in = sig_out (rotation); read [0] = sig_out
//   0x20 PASSES RO 16-bit count of scrub_done pulses (cleared by a BIST start)
module soc_csr (
    input  wire        clk,
    input  wire        rst_n,
    // bus
    input  wire        valid,
    input  wire [3:0]  reg_idx,   // address[5:2]
    input  wire [31:0] wdata,
    input  wire [3:0]  wstrb,
    output reg         ready,
    output reg  [31:0] rdata,
    // to the wrapper
    output reg         bist_start,
    output wire        scrub_start,
    output wire        cfg_promote,
    output wire [4:0]  cfg_k,
    output reg         sig_shift,
    // from the wrapper
    input  wire        bist_busy,
    input  wire        bist_done,
    input  wire        bist_pass,
    input  wire [1:0]  fail_code,
    input  wire [5:0]  stat_ecc_words,
    input  wire [2:0]  stat_spare_words,
    input  wire        scrub_busy,
    input  wire        scrub_done,
    input  wire        ev_valid,
    input  wire [1:0]  ev_kind,
    input  wire [7:0]  ev_addr,
    input  wire [7:0]  stat_soft,
    input  wire [2:0]  stat_promoted,
    input  wire [8:0]  stat_ecc_field,
    input  wire        budget_alarm,
    input  wire        scrub_ue,
    input  wire [7:0]  scrub_ue_addr,
    input  wire        sig_out,
    // from the bridge
    input  wire        cpu_ce,
    input  wire        cpu_ue,
    input  wire [7:0]  cpu_ev_addr
);
    reg        c_scrub, c_promote, c_log;
    reg [4:0]  c_k;
    reg        done_s, done_q;
    reg [15:0] passes, cpuce_n;
    reg        cpu_ue_s, ovf;
    reg [7:0]  cpu_ue_addr;
    reg [9:0]  fifo [0:15];
    reg [4:0]  cnt;
    reg [3:0]  rp, wp;

    assign scrub_start = c_scrub;
    assign cfg_promote = c_promote;
    assign cfg_k       = c_k;

    wire access   = valid && !ready;
    wire wr       = access && (wstrb != 4'b0000);
    wire rd       = access && (wstrb == 4'b0000);
    wire push     = ev_valid && (c_log || ev_kind != 2'd2);
    wire pop      = rd && (reg_idx == 4'd5) && (cnt != 5'd0);
    wire full     = (cnt == 5'd16);
    wire bstart_w = wr && (reg_idx == 4'd0) && wdata[0];

    reg [31:0] rd_val;
    always @* begin
        case (reg_idx)
        4'd0: rd_val = {19'd0, c_k, 4'd0, c_log, c_promote, c_scrub, 1'b0};
        4'd1: rd_val = {22'd0, ovf, cpu_ue_s, scrub_ue, budget_alarm, scrub_busy, fail_code, bist_pass, done_s, bist_busy};
        4'd2: rd_val = {20'd0, 1'b0, stat_spare_words, 2'b00, stat_ecc_words};
        4'd3: rd_val = {7'd0, stat_ecc_field, 4'd0, 1'b0, stat_promoted, stat_soft};
        4'd4: rd_val = {8'd0, cpu_ue_addr, 8'd0, scrub_ue_addr};
        4'd5: rd_val = (cnt != 5'd0) ? {1'b1, 21'd0, fifo[rp][9:8], fifo[rp][7:0]} : 32'd0;
        4'd6: rd_val = {16'd0, cpuce_n};
        4'd7: rd_val = {31'd0, sig_out};
        4'd8: rd_val = {16'd0, passes};
        default: rd_val = 32'd0;
        endcase
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ready <= 1'b0; rdata <= 32'd0; bist_start <= 1'b0; sig_shift <= 1'b0;
            c_scrub <= 1'b0; c_promote <= 1'b0; c_log <= 1'b0; c_k <= 5'd0;
            done_s <= 1'b0; done_q <= 1'b0; passes <= 16'd0; cpuce_n <= 16'd0; cpu_ue_s <= 1'b0; ovf <= 1'b0;
            cpu_ue_addr <= 8'd0; cnt <= 5'd0; rp <= 4'd0; wp <= 4'd0;
        end else begin
            ready      <= 1'b0;
            bist_start <= 1'b0;
            sig_shift  <= 1'b0;
            done_q     <= bist_done;
            if (access) begin
                ready <= 1'b1;
                rdata <= rd_val;
            end
            if (wr) begin
                case (reg_idx)
                4'd0: begin
                    c_scrub <= wdata[1]; c_promote <= wdata[2]; c_log <= wdata[3]; c_k <= wdata[12:8];
                    bist_start <= wdata[0];
                end
                4'd6: begin cpuce_n <= 16'd0; cpu_ue_s <= 1'b0; end
                4'd7: sig_shift <= wdata[0];
                default: ;
                endcase
            end
            if (bist_done && !done_q) done_s <= 1'b1;
            if (bstart_w) begin done_s <= 1'b0; passes <= 16'd0; end
            else if (scrub_done && passes != 16'hFFFF) passes <= passes + 16'd1;
            if (cpu_ce && cpuce_n != 16'hFFFF && !(wr && reg_idx == 4'd6)) cpuce_n <= cpuce_n + 16'd1;
            if (cpu_ue) begin
                if (!cpu_ue_s) cpu_ue_addr <= cpu_ev_addr;
                cpu_ue_s <= 1'b1;
            end
            if (push && full) ovf <= 1'b1;
            if (push && !full) begin
                fifo[wp] <= {ev_kind, ev_addr};
                wp <= wp + 4'd1;
            end
            if (pop) rp <= rp + 4'd1;
            if (push && !full && !pop) cnt <= cnt + 5'd1;
            else if (pop && !(push && !full)) cnt <= cnt - 5'd1;
        end
    end

    wire unused = &{1'b0, wdata[31:13], wdata[7:4]};
endmodule
