`timescale 1ns/1ps
// 8N1 UART transmitter.  `start` is accepted while `busy` is low; busy stays high until the stop bit is sent.
module soc_uart_tx #(
    parameter CLKS_PER_BIT = 8
) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       start,
    input  wire [7:0] data,
    output reg        tx,
    output wire       busy
);
    localparam CW = 16;
    reg [9:0]    shreg;     // stop, data[7:0], start (LSB first)
    reg [3:0]    nbits;
    reg [CW-1:0] cnt;
    assign busy = (nbits != 4'd0);
    wire unused = &{1'b0, shreg[0]};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            tx <= 1'b1; shreg <= 10'h3FF; nbits <= 4'd0; cnt <= {CW{1'b0}};
        end else if (nbits == 4'd0) begin
            tx <= 1'b1;
            if (start) begin
                shreg <= {1'b1, data, 1'b0};
                nbits <= 4'd10;
                cnt   <= CLKS_PER_BIT[CW-1:0] - {{(CW-1){1'b0}}, 1'b1};
                tx    <= 1'b0;
            end
        end else if (cnt == {CW{1'b0}}) begin
            cnt <= CLKS_PER_BIT[CW-1:0] - {{(CW-1){1'b0}}, 1'b1};
            tx  <= shreg[1];
            shreg <= {1'b1, shreg[9:1]};
            nbits <= nbits - 4'd1;
        end else begin
            cnt <= cnt - {{(CW-1){1'b0}}, 1'b1};
        end
    end
endmodule
