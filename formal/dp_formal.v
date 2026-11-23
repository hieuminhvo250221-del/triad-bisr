// Complete check of the dynamic programme alloc_dp for a given (PBITS, R) (run via formal/dp.sby).
// The harness feeds P = 2**PBITS arbitrary cost vectors E_p (e[q] for q = 0..R spare words, 6 bits each),
// then walks the recorded choices back from the last partition to the first, exactly as bisr_ctrl does.
// For EVERY choice of the cost vectors it asserts
//   (1) the walk never asks for more spare words than are left;
//   (2) the saturating sum of the costs of the recorded choices equals best_total (the optimum is attained);
//   (3) best_total is not larger than the cost of ANY other allocation of at most R spare words (ALT).
// The control sequence is fixed, so a bounded check to its last step covers all behaviours.
module dp_formal #(parameter PBITS = 2, parameter R = 2) (
    input wire clk
);
    localparam P  = 1 << PBITS;
    localparam EW = 6 * (R + 1);

    (* anyconst *) wire [EW*P-1:0] E;     // cost vectors of the P partitions
    (* anyconst *) wire [3*P-1:0]  ALT;   // an arbitrary competing allocation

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

    reg  [2:0] r_rem;
    reg  [5:0] acc;
    wire [5:0] best_total;
    wire [2:0] rd_q;

    alloc_dp #(.PBITS(PBITS), .R(R)) dut (
        .clk(clk), .rst_n(1'b1), .init(init), .upd(upd), .part(part),
        .e_flat(E[EW*part +: EW]), .best_total(best_total),
        .rd_part(wpart), .rd_r(r_rem), .rd_q(rd_q));

    wire [EW-1:0] e_walk = E[EW*wpart +: EW];
    wire [5:0]    c_walk = e_walk[6*rd_q +: 6];
    wire [6:0]    acc_n  = {1'b0, acc} + {1'b0, c_walk};

    // cost of the competing allocation, saturating at 63 like the hardware
    reg [5:0]  alt_sum;
    reg [6:0]  alt_t;
    reg [7:0]  alt_words;
    reg [EW-1:0] e_p;
    reg [2:0]  q_p;
    integer    p;
    always @* begin
        alt_sum = 6'd0;
        alt_words = 8'd0;
        for (p = 0; p < P; p = p + 1) begin
            q_p = ALT[3*p +: 3];
            e_p = E[EW*p +: EW];
            assume(q_p <= R);
            alt_t = {1'b0, alt_sum} + {1'b0, e_p[6*q_p +: 6]};
            alt_sum = (alt_t > 7'd63) ? 6'd63 : alt_t[5:0];
            alt_words = alt_words + {5'd0, q_p};
        end
        assume(alt_words <= R);
    end

    always @(posedge clk) begin
        if (step <= P) begin
            r_rem <= R;
            acc   <= 6'd0;
        end else if (walk) begin
            assert(rd_q <= r_rem);                                   // (1)
            r_rem <= r_rem - rd_q;
            acc   <= (acc_n > 7'd63) ? 6'd63 : acc_n[5:0];
        end
        if (step == 2*P + 1) begin
            assert(acc == best_total);                               // (2)
            assert(best_total <= alt_sum);                           // (3)
        end
        cover(step == 2*P + 1);
    end
endmodule
