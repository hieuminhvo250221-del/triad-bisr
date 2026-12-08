`timescale 1ns/1ps
// March C- over the address range [base, base+len):
//   {any(w0); up(r0,w1); up(r1,w0); down(r0,w1); down(r1,w0); any(r0)}, repeated for `nbg` data
//   backgrounds (1..6) so that coupling between bits of one word is covered as well.
// A write takes one cycle, a read four (read data returns three clock edges after the request).
//   raw = 1: PW physical bits are written and compared; every failing read is reported as
//            (f_addr, f_diff), f_diff = expected ^ actual.
//   raw = 0: the DW-bit user word goes through steering, spare words and ECC; `fail` is set when a
//            read returns wrong data or an uncorrectable error.
module mbist_march #(
    parameter AW  = 8,    // log2(words)
    parameter DW  = 24,   // user data bits: 24 or 32
    parameter MW  = 1,    // width of the read metadata carried to the fault report
    // derived (do not override)
    parameter PW  = DW + ((DW == 24) ? 6 : 7) + 2   // codeword + 2 spare columns
) (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        start,
    input  wire [AW-1:0] base,
    input  wire [AW:0]  len,
    input  wire        raw,
    input  wire [2:0]  nbg,
    output reg         busy,
    output reg         done,
    output reg         fail,
    // request to the datapath (combinational)
    output wire        req_en,
    output wire        req_we,
    output wire [AW-1:0] req_addr,
    output wire [PW-1:0] req_wdata,
    input  wire [DW-1:0] rdata,
    input  wire        rd_ue,
    input  wire [PW-1:0] rraw,
    input  wire [MW-1:0] rmeta,   // metadata of the read (datapath state at the read), captured with a failing raw read
    input  wire        rd_ce,     // the user-mode read was corrected by the ECC
    // fault report, raw mode
    output reg         f_valid,
    output reg  [AW-1:0] f_addr,
    output reg  [PW-1:0] f_diff,
    output reg  [MW-1:0] f_meta,
    // corrected-read report, user mode: one-cycle pulse, address in f_addr
    output reg         ce_valid
);
    localparam S_IDLE = 3'd0, S_REQ = 3'd1, S_WAIT = 3'd2, S_WAIT2 = 3'd3, S_CHK = 3'd4;
    reg [2:0] state;
    reg [2:0] elem;     // March element 0..5
    reg       second;   // 1: the write that follows the read of this element
    reg [AW:0] idx;
    reg [2:0] bg;

    wire e_read  = (elem != 3'd0);
    wire e_write = (elem != 3'd5);
    wire e_down  = (elem == 3'd3) | (elem == 3'd4);
    wire e_rval  = (elem == 3'd2) | (elem == 3'd4);   // value the read expects
    wire e_wval  = (elem == 3'd1) | (elem == 3'd3);   // value the write stores
    wire is_write = e_read ? second : 1'b1;

    // background 0 = all zeros; background k (1..5): bit i = ~i[k-1]
    // (0x5555_5555, 0x3333_3333, 0x0F0F_0F0F, 0x00FF_00FF, 0x0000_FFFF, extended to PW bits)
    function [PW-1:0] bgpat;
        input [2:0] b;
        integer i;
        begin
            bgpat = {PW{1'b0}};
            for (i = 0; i < PW; i = i + 1)
                if (b != 3'd0) bgpat[i] = ((i >> (b - 3'd1)) & 1) == 0;
        end
    endfunction
    wire [PW-1:0] pat_w = e_wval ? ~bgpat(bg) : bgpat(bg);
    wire [PW-1:0] pat_r = e_rval ? ~bgpat(bg) : bgpat(bg);
    wire [AW:0]   last  = len - {{AW{1'b0}}, 1'b1};
    wire [AW-1:0] off   = e_down ? (last[AW-1:0] - idx[AW-1:0]) : idx[AW-1:0];
    wire [AW-1:0] cur   = base + off;

    // the request address is a register loaded at the edge that produces the next
    // request (idx/elem/second/bg advance), so req_addr at every S_REQ is the same
    // value cur had combinationally; only the path length changes.
    reg  [AW-1:0] cur_q;
    wire [2:0]   n_elem  = (e_read && e_write && !second) ? elem
                        : (idx != last) ? elem
                        : (elem != 3'd5) ? elem + 3'd1 : 3'd0;
    wire [AW-1:0] n_idx  = (e_read && e_write && !second) ? idx[AW-1:0]
                        : (idx != last) ? idx[AW-1:0] + {{(AW-1){1'b0}}, 1'b1} : {AW{1'b0}};
    wire         n_down  = (n_elem == 3'd3) | (n_elem == 3'd4);
    wire [AW-1:0] cur_next = base + (n_down ? (last[AW-1:0] - n_idx[AW-1:0]) : n_idx[AW-1:0]);

    assign req_en    = (state == S_REQ);
    assign req_we    = is_write;
    assign req_addr  = cur_q;
    assign req_wdata = pat_w;

    wire advance = ((state == S_REQ) & is_write) | (state == S_CHK);
    wire [2:0] bg_next = bg + 3'd1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S_IDLE; elem <= 3'd0; second <= 1'b0; idx <= {(AW+1){1'b0}}; bg <= 3'd0;
            cur_q <= {AW{1'b0}};
            busy <= 1'b0; done <= 1'b0; fail <= 1'b0;
            f_valid <= 1'b0; f_addr <= {AW{1'b0}}; f_diff <= {PW{1'b0}}; f_meta <= {MW{1'b0}}; ce_valid <= 1'b0;
        end else begin
            done    <= 1'b0;
            f_valid <= 1'b0;
            ce_valid <= 1'b0;
            case (state)
                S_IDLE: if (start) begin
                    busy <= 1'b1; fail <= 1'b0;
                    elem <= 3'd0; second <= 1'b0; idx <= {(AW+1){1'b0}}; bg <= 3'd0;
                    cur_q <= base;
                    state <= S_REQ;
                end
                S_REQ:  if (!is_write) state <= S_WAIT;
                S_WAIT:  state <= S_WAIT2;
                S_WAIT2: state <= S_CHK;
                default: begin  // S_CHK: the read data is valid now
                    if (raw) begin
                        if (rraw != pat_r) begin
                            f_valid <= 1'b1; f_addr <= cur; f_diff <= rraw ^ pat_r; f_meta <= rmeta;
                        end
                    end else begin
                        if (rdata != pat_r[DW-1:0] || rd_ue) fail <= 1'b1;
                        if (rd_ce) begin ce_valid <= 1'b1; f_addr <= cur; end
                    end
                end
            endcase
            if (advance) begin
                state <= S_REQ;
                cur_q <= cur_next;
                if (e_read && e_write && !second) second <= 1'b1;
                else begin
                    second <= 1'b0;
                    if (idx != last) idx <= idx + {{AW{1'b0}}, 1'b1};
                    else begin
                        idx <= {(AW+1){1'b0}};
                        if (elem != 3'd5) elem <= elem + 3'd1;
                        else if (bg_next != nbg) begin
                            elem <= 3'd0; bg <= bg_next;
                        end else begin
                            busy <= 1'b0; done <= 1'b1; state <= S_IDLE;
                        end
                    end
                end
            end
        end
    end
endmodule
