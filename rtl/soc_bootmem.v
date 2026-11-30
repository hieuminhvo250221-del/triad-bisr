`timescale 1ns/1ps
// Boot memory of the SoC demonstration: 4096 x 32 behavioural memory with byte strobes, loaded with
// $readmemh from +firmware=<file> (or the HEX parameter), ready one cycle after the request.  It is the
// CPU's boot memory, not the subject of the demonstration, and is not protected.
module soc_bootmem #(
    parameter WORDS = 4096,
    parameter HEX   = ""
) (
    input  wire        clk,
    input  wire        valid,
    input  wire [11:0] addr,     // word address
    input  wire [31:0] wdata,
    input  wire [3:0]  wstrb,
    output reg         ready,
    output reg  [31:0] rdata
);
    reg [31:0] mem [0:WORDS-1];
    reg [1023:0] fname;
    integer i;
    initial begin
        for (i = 0; i < WORDS; i = i + 1) mem[i] = 32'd0;
        ready = 1'b0;
        rdata = 32'd0;
        if ($value$plusargs("firmware=%s", fname)) $readmemh(fname, mem);
        else if (HEX != "") $readmemh(HEX, mem);
    end

    always @(posedge clk) begin
        ready <= 1'b0;
        if (valid && !ready) begin
            ready <= 1'b1;
            rdata <= mem[addr];
            if (wstrb[0]) mem[addr][7:0]   <= wdata[7:0];
            if (wstrb[1]) mem[addr][15:8]  <= wdata[15:8];
            if (wstrb[2]) mem[addr][23:16] <= wdata[23:16];
            if (wstrb[3]) mem[addr][31:24] <= wdata[31:24];
        end
    end
endmodule
