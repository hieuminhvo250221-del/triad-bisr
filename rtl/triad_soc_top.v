`timescale 1ns/1ps
// TRIAD-SoC: an unmodified PicoRV32 controls the self-test, repair and scrubbing of the TRIAD-L wrapper through
// CSRs, loads a program into the self-repaired memory and executes it from there (demonstration, docs/11_soc.md).
//   0x0000_0000  boot memory 16 kB          0x2000_0000  UART (write = send, read [0] = busy)
//   0x1000_0000  TRIAD memory 1 kB          0x3000_0000  CSRs (rtl/soc_csr.v)
//                                           0x4000_0000  GPIO (read gpio_in, write gpio_out + gpio_stb)
module triad_soc_top #(
    parameter CLKS_PER_BIT = 8
) (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] gpio_in,
    output reg  [7:0] gpio_out,
    output reg        gpio_stb,
    output wire       uart_tx,
    output wire       trap
);
    wire        mem_valid, mem_instr;
    wire [31:0] mem_addr, mem_wdata;
    wire [3:0]  mem_wstrb;
    reg         mem_ready;
    reg  [31:0] mem_rdata;
    wire        la_read, la_write, pcpi_valid, trace_valid;
    wire [31:0] eoi;
    wire [31:0] la_addr, la_wdata, pcpi_insn, pcpi_rs1, pcpi_rs2;
    wire [3:0]  la_wstrb;
    wire [35:0] trace_data;

    picorv32 #(
        .ENABLE_COUNTERS(0), .ENABLE_COUNTERS64(0), .ENABLE_MUL(0), .ENABLE_DIV(0), .COMPRESSED_ISA(0),
        .ENABLE_IRQ(0), .BARREL_SHIFTER(1), .PROGADDR_RESET(32'h0000_0000), .STACKADDR(32'h0000_4000)
    ) u_cpu (
        .clk(clk), .resetn(rst_n), .trap(trap),
        .mem_valid(mem_valid), .mem_instr(mem_instr), .mem_ready(mem_ready),
        .mem_addr(mem_addr), .mem_wdata(mem_wdata), .mem_wstrb(mem_wstrb), .mem_rdata(mem_rdata),
        .mem_la_read(la_read), .mem_la_write(la_write), .mem_la_addr(la_addr), .mem_la_wdata(la_wdata),
        .mem_la_wstrb(la_wstrb),
        .pcpi_valid(pcpi_valid), .pcpi_insn(pcpi_insn), .pcpi_rs1(pcpi_rs1), .pcpi_rs2(pcpi_rs2),
        .pcpi_wr(1'b0), .pcpi_rd(32'd0), .pcpi_wait(1'b0), .pcpi_ready(1'b0),
        .irq(32'd0), .eoi(eoi), .trace_valid(trace_valid), .trace_data(trace_data));

    wire sel_boot  = (mem_addr[31:14] == 18'd0);
    wire sel_triad = (mem_addr[31:10] == 22'h04_0000);   // 0x1000_0000 .. 0x1000_03FF
    wire sel_uart  = (mem_addr[31:4] == 28'h200_0000);
    wire sel_csr   = (mem_addr[31:8] == 24'h30_0000);
    wire sel_gpio  = (mem_addr[31:4] == 28'h400_0000);

    // boot memory
    wire        boot_ready;
    wire [31:0] boot_rdata;
    soc_bootmem u_boot (.clk(clk), .valid(mem_valid && sel_boot), .addr(mem_addr[13:2]), .wdata(mem_wdata),
                        .wstrb(mem_wstrb), .ready(boot_ready), .rdata(boot_rdata));

    // TRIAD wrapper behind the bridge
    wire        t_req_en, t_req_we, t_rvalid, t_rd_ce, t_rd_ue;
    wire [7:0]  t_req_addr;
    wire [31:0] t_req_wdata, t_rdata;
    wire        br_ready, cpu_ce, cpu_ue;
    wire [31:0] br_rdata;
    wire [7:0]  cpu_ev_addr;
    wire        bist_busy, bist_done, bist_pass, scrub_busy, scrub_done, ev_valid, budget_alarm, scrub_ue;
    wire [1:0]  fail_code, ev_kind;
    wire [5:0]  stat_ecc_words;
    wire [2:0]  stat_spare_words, stat_promoted;
    wire [7:0]  ev_addr, stat_soft, scrub_ue_addr;
    wire [8:0]  stat_ecc_field;
    wire        bist_start, scrub_start, cfg_promote, sig_shift, sig_out;
    wire [4:0]  cfg_k;

    soc_bridge u_bridge (
        .clk(clk), .rst_n(rst_n), .valid(mem_valid && sel_triad), .addr(mem_addr[9:2]), .wdata(mem_wdata),
        .wstrb(mem_wstrb), .ready(br_ready), .rdata(br_rdata),
        .req_en(t_req_en), .req_we(t_req_we), .req_addr(t_req_addr), .req_wdata(t_req_wdata),
        .t_rdata(t_rdata), .t_rvalid(t_rvalid), .t_rd_ce(t_rd_ce), .t_rd_ue(t_rd_ue), .bist_busy(bist_busy),
        .cpu_ce(cpu_ce), .cpu_ue(cpu_ue), .cpu_ev_addr(cpu_ev_addr));

    triad_life_top #(.AW(8), .DW(32), .PBITS(4), .R(2), .NBG(6)) u_triad (
        .clk(clk), .rst_n(rst_n), .bist_start(bist_start), .cfg_k(cfg_k),
        .bist_busy(bist_busy), .bist_done(bist_done), .bist_pass(bist_pass), .stat_fail_code(fail_code),
        .stat_ecc_words(stat_ecc_words), .stat_spare_words(stat_spare_words),
        .req_en(t_req_en), .req_we(t_req_we), .req_addr(t_req_addr), .req_wdata(t_req_wdata),
        .rdata(t_rdata), .rvalid(t_rvalid), .rd_ce(t_rd_ce), .rd_ue(t_rd_ue),
        .sig_shift(sig_shift), .sig_in(sig_out), .sig_out(sig_out),
        .scrub_start(scrub_start), .cfg_promote(cfg_promote), .scrub_busy(scrub_busy), .scrub_done(scrub_done),
        .ev_valid(ev_valid), .ev_kind(ev_kind), .ev_addr(ev_addr), .stat_soft(stat_soft),
        .stat_promoted(stat_promoted), .stat_ecc_field(stat_ecc_field), .budget_alarm(budget_alarm),
        .scrub_ue(scrub_ue), .scrub_ue_addr(scrub_ue_addr));

    // CSRs
    wire        csr_ready;
    wire [31:0] csr_rdata;
    soc_csr u_csr (
        .clk(clk), .rst_n(rst_n), .valid(mem_valid && sel_csr), .reg_idx(mem_addr[5:2]), .wdata(mem_wdata),
        .wstrb(mem_wstrb), .ready(csr_ready), .rdata(csr_rdata),
        .bist_start(bist_start), .scrub_start(scrub_start), .cfg_promote(cfg_promote), .cfg_k(cfg_k),
        .sig_shift(sig_shift),
        .bist_busy(bist_busy), .bist_done(bist_done), .bist_pass(bist_pass), .fail_code(fail_code),
        .stat_ecc_words(stat_ecc_words), .stat_spare_words(stat_spare_words), .scrub_busy(scrub_busy),
        .scrub_done(scrub_done), .ev_valid(ev_valid), .ev_kind(ev_kind), .ev_addr(ev_addr),
        .stat_soft(stat_soft), .stat_promoted(stat_promoted), .stat_ecc_field(stat_ecc_field),
        .budget_alarm(budget_alarm), .scrub_ue(scrub_ue), .scrub_ue_addr(scrub_ue_addr), .sig_out(sig_out),
        .cpu_ce(cpu_ce), .cpu_ue(cpu_ue), .cpu_ev_addr(cpu_ev_addr));

    // UART, GPIO and unmapped addresses: ready one cycle after the request
    wire       uart_busy;
    reg        misc_ready;
    reg [31:0] misc_rdata;
    wire       uart_go = mem_valid && sel_uart && !misc_ready && (mem_wstrb != 4'b0000) && !uart_busy;
    soc_uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) u_uart (
        .clk(clk), .rst_n(rst_n), .start(uart_go), .data(mem_wdata[7:0]), .tx(uart_tx), .busy(uart_busy));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            misc_ready <= 1'b0; misc_rdata <= 32'd0; gpio_out <= 8'd0; gpio_stb <= 1'b0;
        end else begin
            misc_ready <= 1'b0;
            gpio_stb   <= 1'b0;
            if (mem_valid && !misc_ready && !sel_boot && !sel_triad && !sel_csr) begin
                misc_ready <= 1'b1;
                misc_rdata <= 32'd0;
                if (sel_uart) misc_rdata <= {31'd0, uart_busy};
                if (sel_gpio) begin
                    misc_rdata <= {24'd0, gpio_in};
                    if (mem_wstrb != 4'b0000) begin gpio_out <= mem_wdata[7:0]; gpio_stb <= 1'b1; end
                end
            end
        end
    end

    always @* begin
        mem_ready = 1'b0;
        mem_rdata = 32'd0;
        if (sel_boot)       begin mem_ready = boot_ready; mem_rdata = boot_rdata; end
        else if (sel_triad) begin mem_ready = br_ready;   mem_rdata = br_rdata; end
        else if (sel_csr)   begin mem_ready = csr_ready;  mem_rdata = csr_rdata; end
        else                begin mem_ready = misc_ready; mem_rdata = misc_rdata; end
    end

    wire unused = &{1'b0, mem_instr, mem_addr[1:0], la_read, la_write, la_addr, la_wdata, la_wstrb, pcpi_valid,
                    pcpi_insn, pcpi_rs1, pcpi_rs2, eoi, trace_valid, trace_data};
endmodule
