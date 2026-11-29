`timescale 1ns/1ps
// Simulation models of the SRAM with injectable stuck-at faults.
// Same edge behaviour as the PDK model: inputs are sampled on the rising edge, the access
// happens on the falling edge, dout is valid from then until shortly after the next rising edge.
// Fault injection: bit b of word a reads 0 if sa0[a][b] = 1 and reads 1 if sa1[a][b] = 1.
// `triad_sram_core` holds the state and the edge behaviour; `sky130_sram_1kbyte_1rw1r_32x256_8`
// keeps the real macro port list and `triad_mem_generic` is the single-port model that
// rtl/triad_mem.v instantiates for every configuration other than 256 x 32.
/* verilator lint_off DECLFILENAME */
module triad_sram_core #(
    parameter AW = 8,
    parameter PW = 32
) (
    input              clk0,
    input              csb0,
    input              web0,
    input      [PW-1:0] wmask0,
    input      [AW-1:0] addr0,
    input      [PW-1:0] din0,
    output reg [PW-1:0] dout0,
    input              clk1,
    input              csb1,
    input      [AW-1:0] addr1,
    output reg [PW-1:0] dout1
);
    localparam WORDS = 1 << AW;
    reg [PW-1:0] mem [0:WORDS-1];
    reg [PW-1:0] sa0 [0:WORDS-1];
    reg [PW-1:0] sa1 [0:WORDS-1];

    reg           csb0_r, web0_r, csb1_r;
    reg [PW-1:0]  wmask0_r;
    reg [AW-1:0]  addr0_r, addr1_r;
    reg [PW-1:0]  din0_r;
    integer       i;

    initial begin
        for (i = 0; i < WORDS; i = i + 1) begin
            mem[i] = {PW{1'b0}};
            sa0[i] = {PW{1'b0}};
            sa1[i] = {PW{1'b0}};
        end
        csb0_r = 1'b1; web0_r = 1'b1; csb1_r = 1'b1;
    end

    // dout0/dout1 are intentionally driven from both edges (posedge invalidates, negedge drives),
    // mirroring the PDK model's structure; simulation-only model, not for synthesis.
    /* verilator lint_off MULTIDRIVENPROC */
    always @(posedge clk0) begin
        csb0_r   <= csb0;
        web0_r   <= web0;
        wmask0_r <= wmask0;
        addr0_r  <= addr0;
        din0_r   <= din0;
        dout0    <= #1 {PW{1'bx}};
    end

    always @(negedge clk0) begin
        if (!csb0_r && !web0_r)
            mem[addr0_r] <= (mem[addr0_r] & ~wmask0_r) | (din0_r & wmask0_r);
        if (!csb0_r && web0_r)
            dout0 <= #3 (mem[addr0_r] & ~sa0[addr0_r]) | sa1[addr0_r];
    end

    always @(posedge clk1) begin
        csb1_r  <= csb1;
        addr1_r <= addr1;
        dout1   <= #1 {PW{1'bx}};
    end

    // Port 0 writing the address that port 1 reads in the same cycle: the macro does not define dout1.
    wire same_cycle_write = !csb0_r && !web0_r && (addr0_r == addr1_r);
    wire [PW-1:0] rd1 = (mem[addr1_r] & ~sa0[addr1_r]) | sa1[addr1_r];
    always @(negedge clk1)
        if (!csb1_r)
`ifdef VERILATOR
            dout1 <= #3 same_cycle_write ? ~rd1 : rd1;
`else
            dout1 <= #3 same_cycle_write ? {PW{1'bx}} : rd1;
`endif
    /* verilator lint_on MULTIDRIVENPROC */
endmodule

module sky130_sram_1kbyte_1rw1r_32x256_8 (
`ifdef USE_POWER_PINS
    inout             vccd1,
    inout             vssd1,
`endif
    input             clk0,
    input             csb0,
    input             web0,
    input      [3:0]  wmask0,
    input      [7:0]  addr0,
    input      [31:0] din0,
    output     [31:0] dout0,
    input             clk1,
    input             csb1,
    input      [7:0]  addr1,
    output     [31:0] dout1
);
    wire [31:0] wbits = {{8{wmask0[3]}}, {8{wmask0[2]}}, {8{wmask0[1]}}, {8{wmask0[0]}}};
    triad_sram_core #(.AW(8), .PW(32)) u_core (
        .clk0(clk0), .csb0(csb0), .web0(web0), .wmask0(wbits), .addr0(addr0),
        .din0(din0), .dout0(dout0),
        .clk1(clk1), .csb1(csb1), .addr1(addr1), .dout1(dout1));
endmodule

module sky130_sram_2kbyte_1rw1r_32x512_8 (
`ifdef USE_POWER_PINS
    inout             vccd1,
    inout             vssd1,
`endif
    input             clk0,
    input             csb0,
    input             web0,
    input      [3:0]  wmask0,
    input      [8:0]  addr0,
    input      [31:0] din0,
    output     [31:0] dout0,
    input             clk1,
    input             csb1,
    input      [8:0]  addr1,
    output     [31:0] dout1
);
    wire [31:0] wbits = {{8{wmask0[3]}}, {8{wmask0[2]}}, {8{wmask0[1]}}, {8{wmask0[0]}}};
    triad_sram_core #(.AW(9), .PW(32)) u_core (
        .clk0(clk0), .csb0(csb0), .web0(web0), .wmask0(wbits), .addr0(addr0),
        .din0(din0), .dout0(dout0),
        .clk1(clk1), .csb1(csb1), .addr1(addr1), .dout1(dout1));
endmodule

module triad_mem_generic2 #(
    parameter AW = 8,
    parameter PW = 32
) (
    input             clk,
    input             csb,
    input             web,
    input      [AW-1:0] addr,
    input      [PW-1:0] din,
    output     [PW-1:0] dout,
    input             csb1,
    input      [AW-1:0] addr1,
    output     [PW-1:0] dout1
);
    triad_sram_core #(.AW(AW), .PW(PW)) u_core (
        .clk0(clk), .csb0(csb), .web0(web), .wmask0({PW{1'b1}}), .addr0(addr),
        .din0(din), .dout0(dout),
        .clk1(clk), .csb1(csb1), .addr1(addr1), .dout1(dout1));
endmodule

module triad_mem_generic #(
    parameter AW = 8,
    parameter PW = 32
) (
    input             clk,
    input             csb,
    input             web,
    input      [AW-1:0] addr,
    input      [PW-1:0] din,
    output     [PW-1:0] dout
);
    wire [PW-1:0] dout1_nc;
    triad_sram_core #(.AW(AW), .PW(PW)) u_core (
        .clk0(clk), .csb0(csb), .web0(web), .wmask0({PW{1'b1}}), .addr0(addr),
        .din0(din), .dout0(dout),
        .clk1(1'b0), .csb1(1'b1), .addr1({AW{1'b0}}), .dout1(dout1_nc));
    wire unused = &{1'b0, dout1_nc};
endmodule
/* verilator lint_on DECLFILENAME */
