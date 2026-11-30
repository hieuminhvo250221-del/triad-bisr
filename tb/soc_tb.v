`timescale 1ns/1ps
// Simulation top of TRIAD-SoC: free-running 25 MHz clock around triad_soc_top (UART bit time = 8 clocks).
// The firmware image is loaded with +firmware=<hex file>; faults are injected by the cocotb test through the
// hierarchy dut.u_triad.u_mem.g_generic.u_sram.u_core (sa0 / sa1 / mem).
module soc_tb (
    input  wire       rst_n,
    input  wire [7:0] gpio_in,
    output wire [7:0] gpio_out,
    output wire       gpio_stb,
    output wire       uart_tx,
    output wire       trap,
    output reg        clk
);
    initial clk = 1'b0;
    always #20 clk = ~clk;

    triad_soc_top #(.CLKS_PER_BIT(8)) dut (
        .clk(clk), .rst_n(rst_n), .gpio_in(gpio_in), .gpio_out(gpio_out), .gpio_stb(gpio_stb),
        .uart_tx(uart_tx), .trap(trap));
endmodule
