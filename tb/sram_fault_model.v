`timescale 1ns/1ps
// Simulation models of the SRAM with injectable stuck-at faults.
// Same edge behaviour as the PDK model: inputs are sampled on the rising edge, the access
// happens on the falling edge, dout is valid from then until shortly after the next rising edge.
// Fault injection: bit b of word a reads 0 if sa0[a][b] = 1 and reads 1 if sa1[a][b] = 1.
// Further fault models (experiment E4, same semantics as model/triad/faultsim.py), all OFF unless fm_enable = 1:
//   tf_up[a][b] / tf_down[a][b]  cell b of word a cannot rise / fall (decided against the stored bit at the write)
//   coupling table cp_*[k]       kind 0 "in" (invert victim), 1 "id" (set victim to val), 2 "st" (state coupling):
//                                after a port-0 write, in table order, no cascading, when aggressor cell (cp_aw, cp_ab)
//                                changed to cp_dir; "st" acts on reads of ports 0 and 1: while the stored aggressor bit
//                                equals cp_dir the victim bit (cp_vw, cp_vb) reads as cp_val
//   alias table al_*[k]          every port-0 / port-1 access to address al_from goes to row al_to instead
// With fm_enable = 0 the model behaves exactly as before (non-blocking write, plain stuck-at read).  With fm_enable = 1
// the write is blocking, so a port-1 read in the same time step is not defined (E4 runs without scrubbing).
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
    localparam NFM = 8;
    reg              fm_enable;
    reg [PW-1:0]     tf_up   [0:WORDS-1];
    reg [PW-1:0]     tf_down [0:WORDS-1];
    reg              cp_valid [0:NFM-1];
    reg [1:0]        cp_kind  [0:NFM-1];
    reg [AW-1:0]     cp_aw    [0:NFM-1];
    reg [7:0]        cp_ab    [0:NFM-1];
    reg              cp_dir   [0:NFM-1];
    reg [AW-1:0]     cp_vw    [0:NFM-1];
    reg [7:0]        cp_vb    [0:NFM-1];
    reg              cp_val   [0:NFM-1];
    reg              al_valid [0:NFM-1];
    reg [AW-1:0]     al_from  [0:NFM-1];
    reg [AW-1:0]     al_to    [0:NFM-1];

    reg           csb0_r, web0_r, csb1_r;
    reg [PW-1:0]  wmask0_r;
    reg [AW-1:0]  addr0_r, addr1_r;
    reg [PW-1:0]  din0_r;
    integer       i;
    integer       k;
    reg [PW-1:0]  fm_old, fm_val, fm_new;
    reg [AW-1:0]  fm_a;

    initial begin
        for (i = 0; i < WORDS; i = i + 1) begin
            mem[i] = {PW{1'b0}};
            sa0[i] = {PW{1'b0}};
            sa1[i] = {PW{1'b0}};
            tf_up[i]   = {PW{1'b0}};
            tf_down[i] = {PW{1'b0}};
        end
        fm_enable = 1'b0;
        for (i = 0; i < NFM; i = i + 1) begin
            cp_valid[i] = 1'b0; cp_kind[i] = 2'd0; cp_aw[i] = {AW{1'b0}}; cp_ab[i] = 8'd0; cp_dir[i] = 1'b0;
            cp_vw[i] = {AW{1'b0}}; cp_vb[i] = 8'd0; cp_val[i] = 1'b0;
            al_valid[i] = 1'b0; al_from[i] = {AW{1'b0}}; al_to[i] = {AW{1'b0}};
        end
        csb0_r = 1'b1; web0_r = 1'b1; csb1_r = 1'b1;
    end

    function [AW-1:0] fm_alias;
        input [AW-1:0] addr;
        integer j;
        begin
            fm_alias = addr;
            if (fm_enable)
                for (j = NFM - 1; j >= 0; j = j - 1)
                    if (al_valid[j] && al_from[j] == addr) fm_alias = al_to[j];
        end
    endfunction

    // stuck-at and state-coupling view of a word as read through (aliased) address `addr`
    function [PW-1:0] fm_read;
        input [AW-1:0] addr;
        reg [AW-1:0]  a;
        reg [PW-1:0]  v;
        integer j;
        begin
            a = fm_alias(addr);
            v = (mem[a] & ~sa0[a]) | sa1[a];
            if (fm_enable)
                for (j = 0; j < NFM; j = j + 1)
                    if (cp_valid[j] && cp_kind[j] == 2'd2 && cp_vw[j] == a && mem[cp_aw[j]][cp_ab[j]] == cp_dir[j])
                        v[cp_vb[j]] = cp_val[j];
            fm_read = v;
        end
    endfunction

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
        if (!csb0_r && !web0_r) begin
            if (!fm_enable)
                mem[addr0_r] <= (mem[addr0_r] & ~wmask0_r) | (din0_r & wmask0_r);
            else begin
                fm_a   = fm_alias(addr0_r);
                fm_old = mem[fm_a];
                fm_val = (fm_old & ~wmask0_r) | (din0_r & wmask0_r);
                fm_new = (fm_val & ~(tf_up[fm_a] & ~fm_old)) | (fm_old & tf_down[fm_a] & ~fm_val);
                mem[fm_a] = fm_new;
                for (k = 0; k < NFM; k = k + 1)
                    if (cp_valid[k] && cp_kind[k] != 2'd2 && cp_aw[k] == fm_a && (fm_old[cp_ab[k]] ^ fm_new[cp_ab[k]])
                        && fm_new[cp_ab[k]] == cp_dir[k]) begin
                        if (cp_kind[k] == 2'd0) mem[cp_vw[k]][cp_vb[k]] = ~mem[cp_vw[k]][cp_vb[k]];
                        else                    mem[cp_vw[k]][cp_vb[k]] = cp_val[k];
                    end
            end
        end
        if (!csb0_r && web0_r)
            dout0 <= #3 fm_read(addr0_r);
    end

    always @(posedge clk1) begin
        csb1_r  <= csb1;
        addr1_r <= addr1;
        dout1   <= #1 {PW{1'bx}};
    end

    // Port 0 writing the address that port 1 reads in the same cycle: the macro does not define dout1.
    wire same_cycle_write = !csb0_r && !web0_r && (fm_alias(addr0_r) == fm_alias(addr1_r));
    always @(negedge clk1)
        if (!csb1_r)
`ifdef VERILATOR
            dout1 <= #3 same_cycle_write ? ~fm_read(addr1_r) : fm_read(addr1_r);
`else
            dout1 <= #3 same_cycle_write ? {PW{1'bx}} : fm_read(addr1_r);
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
