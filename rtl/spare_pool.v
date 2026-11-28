`timescale 1ns/1ps
// Pooled spare words of TRIAD-M: R words shared by NM memories, each tagged with a virtual
// address (memory code and local address), so a word belongs to exactly one memory and the
// memories' write ports never compete for an entry.  Semantics as the spare words of
// triad_datapath: allocation in index order (the valid bits form a thermometer code, spare_count
// is their population count, requests are ignored when the pool is full), the data of a valid
// entry follows every ordinary write to its address, lookup is combinational.  The repair
// signature segment is {sw_addr, sw_valid} with sw_valid at the LSB end; a shift pushes sig_in
// into bit 0 and drops the top bit on sig_out.  Priority cfg_clear > sig_shift > spare_we;
// sw_data is not cleared (memory contents are lost at reset anyway).
module spare_pool #(
    parameter NM  = 3,    // memories (ports)
    parameter R   = 2,    // spare words
    parameter VAW = 10,   // virtual address bits
    parameter CW  = 30,   // codeword width
    // derived (do not override)
    parameter QW  = (R < 8) ? 3 : 4
) (
    input  wire              clk,
    input  wire              rst_n,
    input  wire              cfg_clear,
    input  wire              spare_we,
    input  wire [VAW-1:0]    spare_addr,
    output wire [QW-1:0]     spare_count,
    input  wire              sig_shift,
    input  wire              sig_in,
    output wire              sig_out,
    // one write and one lookup port per memory
    input  wire [NM-1:0]     wr_en,
    input  wire [NM*VAW-1:0] wr_addr,
    input  wire [NM*CW-1:0]  wr_code,
    input  wire [NM*VAW-1:0] rd_addr,
    output reg  [NM-1:0]     rd_hit,
    output reg  [NM*CW-1:0]  rd_data
);
    localparam [QW-1:0] RQ = R[QW-1:0];

    reg [R-1:0]     sw_valid;
    reg [VAW*R-1:0] sw_addr;
    reg [CW*R-1:0]  sw_data;

    localparam L = (VAW+1)*R;
    wire [L-1:0] sig_val  = {sw_addr, sw_valid};
    wire [L-1:0] sig_next = {sig_val[L-2:0], sig_in};
    assign sig_out = sig_val[L-1];

    integer p;
    reg [QW-1:0] pcnt;
    always @* begin
        pcnt = {QW{1'b0}};
        for (p = 0; p < R; p = p + 1)
            pcnt = pcnt + {{(QW-1){1'b0}}, sw_valid[p]};
    end
    assign spare_count = pcnt;

    integer m, i;
    always @* begin
        rd_hit  = {NM{1'b0}};
        rd_data = {(NM*CW){1'b0}};
        for (m = 0; m < NM; m = m + 1)
            for (i = 0; i < R; i = i + 1)
                if (sw_valid[i] && sw_addr[VAW*i +: VAW] == rd_addr[VAW*m +: VAW]) begin
                    rd_hit[m] = 1'b1;
                    rd_data[CW*m +: CW] = sw_data[CW*i +: CW];
                end
    end

    integer k, n;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sw_valid <= {R{1'b0}}; sw_addr <= {(VAW*R){1'b0}}; sw_data <= {(CW*R){1'b0}};
        end else begin
            for (n = 0; n < NM; n = n + 1)
                if (wr_en[n])
                    for (k = 0; k < R; k = k + 1)
                        if (sw_valid[k] && sw_addr[VAW*k +: VAW] == wr_addr[VAW*n +: VAW])
                            sw_data[CW*k +: CW] <= wr_code[CW*n +: CW];
            if (cfg_clear) begin
                sw_valid <= {R{1'b0}};
            end else if (sig_shift) begin
                sw_valid <= sig_next[R-1:0];
                sw_addr  <= sig_next[L-1:R];
            end else begin
                if (spare_we && spare_count < RQ) begin
                    for (k = 0; k < R; k = k + 1)
                        if (spare_count == k[QW-1:0]) begin
                            sw_valid[k]         <= 1'b1;
                            sw_addr[VAW*k +: VAW] <= spare_addr;
                        end
                end
            end
        end
    end
endmodule
