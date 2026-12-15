`timescale 1ns/1ps
// Self-test / self-repair sequencer (docs/05_architecture.md, section 2).
//   pass 1  analyse : per window: raw March -> bitmap -> option enumeration -> dynamic programme
//   pass 2  allocate: per window (last to first): raw March again, pick the best option for the
//                     number of spare words the dynamic programme granted, program the datapath
//   audit           : raw March C- over the whole memory (one background); the words that rely on the ECC are
//                     collected in ecc_audit, a read with two effective faulty bits fails with code 2, more
//                     ECC words than K with code 3
//   pass 3  verify  : March on the whole memory through steering, spare words and ECC; corrected reads are
//                     added to the ECC-word store
module bisr_ctrl #(
    parameter AW    = 8,             // log2(words)
    parameter PBITS = 4,
    parameter R     = 2,
    parameter SKIP_CLEAN = 0,        // 1 = a partition in which pass 1 saw no fault is not
                                     //     enumerated and pass 2 does not visit it
    // width parameters, passed down from the parent (do not override)
    parameter SELW  = 6,             // steering entry {valid, column}
    parameter QW    = (R < 8) ? 3 : 4,  // "number of spare words" width
    parameter WBITS = AW - PBITS     // log2(words per partition)
) (
    input  wire                 clk,
    input  wire                 rst_n,
    input  wire                 start,
    input  wire [4:0]           cfg_k,
    output reg                  busy,
    output reg                  done,
    output reg                  pass,
    output reg  [1:0]           fail_code,   // 0 ok, 1 not repairable within the budget, 2 verification failed, 3 more ECC words than K
    // March engine
    output wire                 m_start,
    output wire [AW-1:0]        m_base,
    output wire [AW:0]          m_len,
    output wire                 m_raw,
    input  wire                 m_done,
    input  wire                 m_fail,
    input  wire                 f_valid,
    // ECC-word store (audit)
    input  wire                 aud_busy,
    input  wire                 aud_over,
    input  wire                 aud_multi,
    output wire                 aud_active,
    output wire                 seed_we,
    // window analyser
    output wire                 en_clear,
    output wire                 en_start,
    output wire [QW-1:0]        en_qsel,
    input  wire                 en_done,
    input  wire [6*(R+1)-1:0]   e_flat,
    input  wire [SELW-1:0]      best0,
    input  wire [SELW-1:0]      best1,
    input  wire [6:0]           best_nm,
    output wire [WBITS-1:0]     c_idx,
    input  wire                 c_multi,
    input  wire                 c_single,
    // dynamic programme
    output wire                 dp_init,
    output wire                 dp_upd,
    output wire [PBITS-1:0]     dp_part,
    input  wire [5:0]           best_total,
    output wire [QW-1:0]        dp_rd_r,
    input  wire [QW-1:0]        dp_rd_q,
    // datapath configuration
    output wire                 cfg_clear,
    output wire                 steer_we,
    output wire [SELW-1:0]      steer_sel0,
    output wire [SELW-1:0]      steer_sel1,
    output wire                 spare_we,
    output wire [AW-1:0]        spare_addr
);
    localparam [QW-1:0] RQ = R[QW-1:0];
    localparam [4:0] IDLE = 5'd0, P1_GO = 5'd1, P1_MARCH = 5'd2, P1_ENS = 5'd3, P1_ENUM = 5'd4, P1_UPD = 5'd5,
                     DECIDE = 5'd6, P2_GO = 5'd7, P2_MARCH = 5'd8, P2_ENS = 5'd9, P2_ENUM = 5'd10,
                     P2_STEER = 5'd11, P2_SCAN_M = 5'd12, P2_SCAN_S = 5'd13, P3_GO = 5'd14, P3_MARCH = 5'd15,
                     AUD_GO = 5'd16, AUD_MARCH = 5'd17, AUD_END = 5'd18, P3_END = 5'd19;

    reg [4:0]        state;
    reg [PBITS-1:0]  part;
    reg [WBITS-1:0]  idx;
    reg              scan_ph;
    reg [QW-1:0]     r_rem, q;
    reg [6:0]        need;
    reg              any_fault;
    reg  [(1<<PBITS)-1:0] pf;        // partitions in which pass 1 reported a fault (SKIP_CLEAN)

    // Skipping a clean partition is safe: (a) the last f_valid of a March coincides with m_done while
    // the state is still P1_MARCH, so pf[part] is final in P1_ENS; (b) for a fault-free window
    // e[q] = 0 for every q and best is non-increasing in r, so the DP update is the identity and the
    // choice is q = 0 — skipping dp_upd changes nothing, and pass 2 never reads that choice row;
    // (c) steering entries and spare words of a skipped partition stay at their cleared values,
    // which is what the unskipped flow writes; (d) a fault that appears in a skipped partition after
    // pass 1 is still seen by the audit and pass 3, which are unchanged (counted against K or
    // rejected, never passed silently).
    wire skip = (SKIP_CLEAN != 0) & ~pf[part];

    wire last_part = &part;
    wire last_idx  = &idx;
    wire [5:0] e_q = e_flat[6*q +: 6];

    assign aud_active = (state == AUD_GO) | (state == AUD_MARCH) | (state == AUD_END);
    wire   m_part   = (state != P3_GO) & (state != P3_MARCH) & ~aud_active;   // per-partition March (passes 1 and 2)
    assign m_start  = (state == P1_GO) | ((state == P2_GO) & ~skip) | (state == AUD_GO) | (state == P3_GO);
    assign m_raw    = (state != P3_GO) & (state != P3_MARCH);
    assign m_base   = m_part ? {part, {WBITS{1'b0}}} : {AW{1'b0}};
    assign m_len    = m_part ? ({{AW{1'b0}}, 1'b1} << WBITS) : ({{AW{1'b0}}, 1'b1} << AW);
    assign en_clear = (state == P1_GO) | (state == P2_GO);
    assign en_start = ((state == P1_ENS) & ~skip) | (state == P2_ENS);
    assign en_qsel  = q;
    assign c_idx    = idx;
    assign dp_init  = (state == IDLE) & start;
    assign dp_upd   = (state == P1_UPD);
    assign dp_part  = part;
    assign dp_rd_r  = r_rem;
    assign cfg_clear  = (state == IDLE) & start;
    assign steer_we   = (state == P2_STEER) & (e_q != 6'd63);
    assign steer_sel0 = best0;
    assign steer_sel1 = best1;
    // scan takes two cycles per word: phase 0 presents c_idx so the registered
    // classification settles; phase 1 applies spare_we / need and advances idx.
    assign spare_we   = ((state == P2_SCAN_M) & scan_ph & c_multi)
                      | ((state == P2_SCAN_S) & scan_ph & c_single & (need != 7'd0));
    assign spare_addr = {part, idx};
    // a single-fault word that the plan leaves to the ECC: seeds the ECC-word store
    assign seed_we    = (state == P2_SCAN_S) & scan_ph & c_single & (need == 7'd0);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= IDLE; part <= {PBITS{1'b0}}; idx <= {WBITS{1'b0}}; scan_ph <= 1'b0;
            r_rem <= {QW{1'b0}}; q <= {QW{1'b0}}; need <= 7'd0; any_fault <= 1'b0;
            busy <= 1'b0; done <= 1'b0; pass <= 1'b0; fail_code <= 2'd0;
            pf <= {(1<<PBITS){1'b0}};
        end else begin
            done <= 1'b0;
            if (f_valid) any_fault <= 1'b1;
            if (f_valid && state == P1_MARCH) pf[part] <= 1'b1;
            case (state)
                IDLE: if (start) begin
                    busy <= 1'b1; pass <= 1'b0; fail_code <= 2'd0; any_fault <= 1'b0;
                    part <= {PBITS{1'b0}}; q <= {QW{1'b0}}; state <= P1_GO;
                    pf <= 0;
                end
                P1_GO:    state <= P1_MARCH;
                P1_MARCH: if (m_done) state <= P1_ENS;
                P1_ENS:   if (skip) begin
                    part <= part + 1'b1;
                    state <= last_part ? DECIDE : P1_GO;
                end else state <= P1_ENUM;
                P1_ENUM:  if (en_done) state <= P1_UPD;
                P1_UPD: begin
                    part <= part + 1'b1;
                    state <= last_part ? DECIDE : P1_GO;
                end
                DECIDE: begin
                    if (!any_fault) state <= AUD_GO;
                    else if (best_total > {1'b0, cfg_k}) begin
                        busy <= 1'b0; done <= 1'b1; fail_code <= 2'd1; state <= IDLE;
                    end else begin
                        part <= {PBITS{1'b1}}; r_rem <= RQ; state <= P2_GO;
                    end
                end
                P2_GO:  if (skip) begin
                    part <= part - 1'b1;
                    state <= (part == {PBITS{1'b0}}) ? AUD_GO : P2_GO;
                end else begin
                    q <= dp_rd_q; state <= P2_MARCH;
                end
                P2_MARCH: if (m_done) state <= P2_ENS;
                P2_ENS:   state <= P2_ENUM;
                P2_ENUM:  if (en_done) state <= P2_STEER;
                P2_STEER: begin
                    if (e_q == 6'd63) begin   // the fault map changed between the passes
                        busy <= 1'b0; done <= 1'b1; fail_code <= 2'd1; state <= IDLE;
                    end else begin
                        r_rem <= r_rem - q;
                        need  <= {{(7-QW){1'b0}}, q} - best_nm;
                        idx   <= {WBITS{1'b0}};
                        scan_ph <= 1'b0;
                        state <= P2_SCAN_M;
                    end
                end
                P2_SCAN_M: begin
                    if (!scan_ph) scan_ph <= 1'b1;
                    else begin
                        scan_ph <= 1'b0;
                        idx <= idx + 1'b1;
                        if (last_idx) state <= P2_SCAN_S;
                    end
                end
                P2_SCAN_S: begin
                    if (!scan_ph) scan_ph <= 1'b1;
                    else begin
                        scan_ph <= 1'b0;
                        idx <= idx + 1'b1;
                        if (c_single && need != 7'd0) need <= need - 7'd1;
                        if (last_idx) begin
                            part  <= part - 1'b1;
                            state <= (part == {PBITS{1'b0}}) ? AUD_GO : P2_GO;
                        end
                    end
                end
                AUD_GO:    state <= AUD_MARCH;
                AUD_MARCH: if (m_done) state <= AUD_END;
                AUD_END: if (!aud_busy) begin
                    if (aud_multi) begin
                        busy <= 1'b0; done <= 1'b1; fail_code <= 2'd2; state <= IDLE;
                    end else if (aud_over) begin
                        busy <= 1'b0; done <= 1'b1; fail_code <= 2'd3; state <= IDLE;
                    end else state <= P3_GO;
                end
                P3_GO:    state <= P3_MARCH;
                P3_MARCH: if (m_done) state <= P3_END;
                default: if (!aud_busy) begin   // P3_END
                    busy <= 1'b0; done <= 1'b1; state <= IDLE;
                    pass <= ~m_fail & ~aud_over;
                    fail_code <= m_fail ? 2'd2 : aud_over ? 2'd3 : 2'd0;
                end
            endcase
        end
    end
endmodule
