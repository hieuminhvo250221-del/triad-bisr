// Skipping the DP update of a fault-free partition does not change the plan of alloc_dp
// (run via formal/skip_dp.sby).  Two instances see the same cost vectors E and the same
// partition sequence as dp_formal; u_full is updated for every partition, u_skip only for
// partitions that are not CLEAN.  For every E and CLEAN with CLEAN[p] => E_p == 0 it asserts
//   (1) best_total is identical at every step (the value DECIDE compares);
//   (2) walking the recorded choices back with q = 0 for skipped partitions (as bisr_ctrl
//       does: it never reads the row) gives identical q and remaining budget at every step.
// The control sequence is fixed, so the bounded check to its last step covers all behaviours.
module skip_dp_formal #(parameter PBITS = 2, parameter R = 2, parameter FREE = 0) (
    input wire clk
);
    localparam P  = 1 << PBITS;
    localparam EW = 6 * (R + 1);

    (* anyconst *) wire [EW*P-1:0] E;     // cost vectors of the P partitions
    (* anyconst *) wire [P-1:0]    CLEAN; // partitions skipped by the sequencer

    integer p;
    always @* for (p = 0; p < P; p = p + 1)
        if (!FREE) assume(!CLEAN[p] || E[EW*p +: EW] == {EW{1'b0}});

    reg [7:0] step;
    initial step = 8'd0;
    always @(posedge clk)
        if (step != 8'hFF) step <= step + 8'd1;

    wire             init  = (step == 8'd0);
    wire             upd   = (step >= 8'd1) && (step <= P);
    wire [7:0]       upd_i = step - 8'd1;
    wire [PBITS-1:0] part  = upd_i[PBITS-1:0];
    wire             walk  = (step > P) && (step <= 2*P);       // partitions P-1 down to 0
    wire [7:0]       wlk_i = 2*P - step;
    wire [PBITS-1:0] wpart = wlk_i[PBITS-1:0];

    reg  [2:0] r_rem_full;
    reg  [2:0] r_rem_skip;
    wire [5:0] best_full, best_skip;
    wire [2:0] q_full, q_skip_raw;

    alloc_dp #(.PBITS(PBITS), .R(R)) u_full (
        .clk(clk), .rst_n(1'b1), .init(init), .upd(upd), .part(part),
        .e_flat(E[EW*part +: EW]), .best_total(best_full),
        .rd_part(wpart), .rd_r(r_rem_full), .rd_q(q_full));

    alloc_dp #(.PBITS(PBITS), .R(R)) u_skip (
        .clk(clk), .rst_n(1'b1), .init(init), .upd(upd & ~CLEAN[part]), .part(part),
        .e_flat(E[EW*part +: EW]), .best_total(best_skip),
        .rd_part(wpart), .rd_r(r_rem_skip), .rd_q(q_skip_raw));

    // a skipped partition is not read at all and takes no spare word, as in bisr_ctrl
    wire [2:0] q_skip = CLEAN[wpart] ? 3'd0 : q_skip_raw;

    always @(posedge clk) begin
        if (step >= 8'd1 && step <= 2*P + 1)
            assert(best_full == best_skip);                         // (1)
        if (step <= P) begin
            r_rem_full <= R;
            r_rem_skip <= R;
        end else if (walk) begin
            assert(q_full == q_skip);                               // (2)
            assert(r_rem_full == r_rem_skip);
            r_rem_full <= r_rem_full - q_full;
            r_rem_skip <= r_rem_skip - q_skip;
        end
        cover(step == 2*P + 1);
    end
endmodule
