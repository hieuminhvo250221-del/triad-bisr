`timescale 1ns/1ps
// In-field scrub controller (integration of known techniques, nothing here is claimed as new).
// One pass reads every address through the second memory port.  A correctable word is written
// back (when the user port is idle) and read again: a clean second read is a soft error, a
// repeated error is a hard fault, which is moved to the next free spare word (cfg_promote) or left
// to ECC and counted.  `dirty` is set by any user write to the address under inspection from the
// read cycle until the result is used; a dirty result is discarded and the word is read again.
module scrub_ctrl #(
    parameter AW = 8,
    parameter DW = 24,
    parameter R  = 2,
    parameter QW = (R < 8) ? 3 : 4
) (
    input  wire            clk,
    input  wire            rst_n,
    input  wire            scrub_start,
    input  wire            cfg_promote,
    input  wire [4:0]      cfg_k,
    input  wire            bist_abort,    // BIST busy or starting: drop the pass
    input  wire            cfg_clear,     // new repair configuration: clear the statistics
    // user port (to detect conflicts and idle cycles)
    input  wire            req_en,
    input  wire            req_we,
    input  wire [AW-1:0]   req_addr,
    // scrub read port of the datapath
    output wire            s_en,
    output wire [AW-1:0]   s_addr,
    input  wire            s_valid,
    input  wire [DW-1:0]   s_data,
    input  wire            s_ce,
    input  wire            s_ue,
    input  wire            s_hit,
    input  wire [QW-1:0]   spare_count,
    // write-back through port 0, migration to a spare word
    output wire            wb_en,
    output wire [AW-1:0]   wb_addr,
    output wire [DW-1:0]   wb_data,
    output wire            mig_we,
    output wire [AW-1:0]   mig_addr,
    output wire [DW-1:0]   mig_data,
    // status
    output wire            scrub_busy,
    output reg             scrub_done,
    output reg             ev_valid,
    output reg  [1:0]      ev_kind,
    output reg  [AW-1:0]   ev_addr,
    output reg  [7:0]      stat_soft,
    output reg  [QW-1:0]   stat_promoted,
    output reg  [AW:0]     stat_ecc_field,
    output reg             budget_alarm,
    output reg             scrub_ue,
    output reg  [AW-1:0]   scrub_ue_addr
);
    localparam [2:0] S_IDLE = 3'd0, S_RD = 3'd1, S_WAIT = 3'd2, S_EVAL = 3'd3, S_WB = 3'd4, S_MIG = 3'd5;
    localparam [1:0] K_SOFT = 2'd0, K_PROM = 2'd1, K_HARD = 2'd2, K_UE = 2'd3;
    localparam [QW-1:0] RQ = R[QW-1:0];
    localparam [AW-1:0] LAST = {AW{1'b1}};

    reg [2:0]      state;
    reg [AW-1:0]   a;
    reg            second;      // the pending read follows a write-back
    reg            dirty;
    reg            ce_q, ue_q, hit_q;
    reg [DW-1:0]   data_q;
    reg [AW:0]     pass_ecc;

    wire user_wr_a = req_en && req_we && (req_addr == a);
    wire dirty_now = dirty | user_wr_a;

    assign s_en       = (state == S_RD);
    assign s_addr     = a;
    assign wb_en      = (state == S_WB) && !dirty && !req_en;
    assign wb_addr    = a;
    assign wb_data    = data_q;
    assign mig_we     = (state == S_MIG) && !dirty_now;
    assign mig_addr   = a;
    assign mig_data   = data_q;
    assign scrub_busy = (state != S_IDLE);

    wire [AW:0] cfg_k_ext = {{(AW-4){1'b0}}, cfg_k};

    reg [2:0]    nstate;
    reg          ev, ev_hard, advance;
    reg [1:0]    evk;
    always @* begin
        nstate  = state;
        ev      = 1'b0;
        evk     = K_SOFT;
        ev_hard = 1'b0;
        advance = 1'b0;
        case (state)
        S_IDLE: if (scrub_start) nstate = S_RD;
        S_RD:   nstate = S_WAIT;
        S_WAIT: if (s_valid) nstate = S_EVAL;
        S_EVAL: begin
            if (dirty_now) nstate = S_RD;
            else if (ue_q) begin ev = 1'b1; evk = K_UE; advance = 1'b1; end
            else if (!ce_q) begin
                if (second) begin ev = 1'b1; evk = K_SOFT; end
                advance = 1'b1;
            end else if (!second) nstate = S_WB;
            else if (cfg_promote && spare_count < RQ && !hit_q) nstate = S_MIG;
            else begin ev = 1'b1; evk = K_HARD; ev_hard = 1'b1; advance = 1'b1; end
        end
        S_WB: begin
            if (dirty_now) nstate = S_RD;
            else if (wb_en) nstate = S_RD;
        end
        S_MIG: begin
            if (dirty_now) nstate = S_RD;
            else begin ev = 1'b1; evk = K_PROM; advance = 1'b1; end
        end
        default: nstate = S_IDLE;
        endcase
    end

    wire last_word = (a == LAST);
    wire [AW:0] pass_ecc_n = pass_ecc + {{AW{1'b0}}, ev_hard};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S_IDLE; a <= {AW{1'b0}}; second <= 1'b0; dirty <= 1'b0;
            ce_q <= 1'b0; ue_q <= 1'b0; hit_q <= 1'b0; data_q <= {DW{1'b0}}; pass_ecc <= {(AW+1){1'b0}};
            scrub_done <= 1'b0; ev_valid <= 1'b0; ev_kind <= 2'd0; ev_addr <= {AW{1'b0}};
            stat_soft <= 8'd0; stat_promoted <= {QW{1'b0}}; stat_ecc_field <= {(AW+1){1'b0}};
            budget_alarm <= 1'b0; scrub_ue <= 1'b0; scrub_ue_addr <= {AW{1'b0}};
        end else begin
            scrub_done <= 1'b0;
            ev_valid   <= 1'b0;
            if (cfg_clear) begin
                stat_soft <= 8'd0; stat_promoted <= {QW{1'b0}}; stat_ecc_field <= {(AW+1){1'b0}};
                budget_alarm <= 1'b0; scrub_ue <= 1'b0; scrub_ue_addr <= {AW{1'b0}};
            end
            if (bist_abort) begin
                state <= S_IDLE; a <= {AW{1'b0}}; second <= 1'b0; dirty <= 1'b0; pass_ecc <= {(AW+1){1'b0}};
            end else begin
                state <= nstate;
                if (state == S_IDLE && scrub_start) begin
                    a <= {AW{1'b0}}; pass_ecc <= {(AW+1){1'b0}}; second <= 1'b0;
                end
                if (state == S_WAIT && s_valid) begin
                    ce_q <= s_ce; ue_q <= s_ue; hit_q <= s_hit; data_q <= s_data;
                end
                if (state != S_RD && (nstate == S_RD || (advance && !last_word))) dirty <= 1'b0;
                if (user_wr_a && (state == S_RD || state == S_WAIT)) dirty <= 1'b1;
                if (state == S_WB && !dirty_now && wb_en) second <= 1'b1;
                if (dirty_now && (state == S_EVAL || state == S_WB || state == S_MIG)) second <= 1'b0;
                if (ev) begin
                    ev_valid <= 1'b1; ev_kind <= evk; ev_addr <= a;
                    if (evk == K_SOFT && stat_soft != 8'hFF) stat_soft <= stat_soft + 8'd1;
                    if (evk == K_PROM) stat_promoted <= stat_promoted + {{(QW-1){1'b0}}, 1'b1};
                    if (evk == K_UE && !scrub_ue) begin scrub_ue <= 1'b1; scrub_ue_addr <= a; end
                end
                if (ev_hard) pass_ecc <= pass_ecc_n;
                if (advance) begin
                    second <= 1'b0;
                    if (last_word) begin
                        stat_ecc_field <= pass_ecc_n;
                        budget_alarm   <= (pass_ecc_n > cfg_k_ext);
                        scrub_done     <= 1'b1;
                        state          <= S_IDLE;
                        a              <= {AW{1'b0}};
                    end else begin
                        a     <= a + {{(AW-1){1'b0}}, 1'b1};
                        state <= S_RD;
                    end
                end
            end
        end
    end

    wire unused = &{1'b0, cfg_clear};
endmodule
