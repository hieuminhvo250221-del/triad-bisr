`timescale 1ns/1ps
// PicoRV32 native memory bus -> user port of the TRIAD wrapper.
//   read          : one req_en cycle, wait for rvalid, then ready with the data
//   full write    : one req_en/req_we cycle
//   partial write : read the word, merge the strobed bytes, write the word (the ECC covers the whole word)
// Requests are held while the wrapper runs its self-test.  cpu_ce / cpu_ue are one-cycle pulses, with the word
// address in cpu_ev_addr, for every read of the CPU (including the read half of a partial write) that came back
// corrected / uncorrectable.
module soc_bridge (
    input  wire        clk,
    input  wire        rst_n,
    // CPU side
    input  wire        valid,
    input  wire [7:0]  addr,      // word address
    input  wire [31:0] wdata,
    input  wire [3:0]  wstrb,
    output wire        ready,
    output wire [31:0] rdata,
    // TRIAD user port
    output wire        req_en,
    output wire        req_we,
    output wire [7:0]  req_addr,
    output wire [31:0] req_wdata,
    input  wire [31:0] t_rdata,
    input  wire        t_rvalid,
    input  wire        t_rd_ce,
    input  wire        t_rd_ue,
    input  wire        bist_busy,
    // events
    output reg         cpu_ce,
    output reg         cpu_ue,
    output reg  [7:0]  cpu_ev_addr
);
    localparam [2:0] S_IDLE = 3'd0, S_RDREQ = 3'd1, S_RDWAIT = 3'd2, S_WRREQ = 3'd3, S_DONE = 3'd4;
    reg [2:0]  state;
    reg        part;          // partial write in progress
    reg [31:0] word;          // data read / merged data
    reg [7:0]  a;
    reg [31:0] wd;
    reg [3:0]  ws;

    wire is_write = (wstrb != 4'b0000);
    wire full     = (wstrb == 4'b1111);

    assign req_en    = (state == S_RDREQ) || (state == S_WRREQ);
    assign req_we    = (state == S_WRREQ);
    assign req_addr  = a;
    assign req_wdata = part ? word : wd;
    assign ready     = (state == S_DONE);
    assign rdata     = word;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S_IDLE; part <= 1'b0; word <= 32'd0; a <= 8'd0; wd <= 32'd0; ws <= 4'd0;
            cpu_ce <= 1'b0; cpu_ue <= 1'b0; cpu_ev_addr <= 8'd0;
        end else begin
            cpu_ce <= 1'b0;
            cpu_ue <= 1'b0;
            case (state)
            S_IDLE: if (valid && !bist_busy) begin
                a <= addr; wd <= wdata; ws <= wstrb; part <= 1'b0;
                if (!is_write) state <= S_RDREQ;
                else if (full) state <= S_WRREQ;
                else begin part <= 1'b1; state <= S_RDREQ; end
            end
            S_RDREQ: state <= S_RDWAIT;
            S_RDWAIT: if (t_rvalid) begin
                if (t_rd_ce) begin cpu_ce <= 1'b1; cpu_ev_addr <= a; end
                if (t_rd_ue) begin cpu_ue <= 1'b1; cpu_ev_addr <= a; end
                if (part) begin
                    if (t_rd_ue) state <= S_DONE;   // an uncorrectable word is not written back: it stays detectable
                    else begin word <= merged_in(t_rdata); state <= S_WRREQ; end
                end
                else begin word <= t_rdata; state <= S_DONE; end
            end
            S_WRREQ: state <= S_DONE;
            S_DONE: state <= S_IDLE;
            default: state <= S_IDLE;
            endcase
        end
    end

    function [31:0] merged_in;
        input [31:0] rd;
        reg [31:0] m;
        begin
            m = {{8{ws[3]}}, {8{ws[2]}}, {8{ws[1]}}, {8{ws[0]}}};
            merged_in = (rd & ~m) | (wd & m);
        end
    endfunction

endmodule
