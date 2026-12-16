// An empty window enumerates to "no cost, no steering" (run via formal/skip_enum.sby).
// After clear and start, with f_valid always 0, whenever `done` is high the enumeration
// outputs are all zero, and the word-classification outputs report nothing from cycle 4 on:
// this is the state a skipped partition keeps in bisr_ctrl, and what the unskipped flow
// would have written.
// FAULT=1 (negative control): f_valid is free while step <= 2 with free f_idx/f_diff;
// one fault bit before/at start must break the all-zero assertion.
module skip_enum_formal #(
    parameter WBITS = 2,
    parameter R     = 2,
    parameter CW    = 6,
    parameter FAULT = 0
) (
    input wire clk
);
    localparam PW = CW + 2;
    localparam QW = (R < 8) ? 3 : 4;

    reg [7:0] step;
    initial step = 8'd0;
    always @(posedge clk)
        if (step != 8'hFF) step <= step + 8'd1;

    (* anyseq *) wire             fv;
    (* anyseq *) wire [WBITS-1:0] f_idx;
    (* anyseq *) wire [PW-1:0]    f_diff;
    (* anyseq *) wire [QW-1:0]    q_sel;
    (* anyseq *) wire [WBITS-1:0] c_idx;

    wire f_valid = FAULT ? (fv & (step <= 8'd2)) : 1'b0;

    localparam SELW = 1 + $clog2(CW);
    wire             busy, done;
    wire [6*(R+1)-1:0] e_flat;
    wire [SELW-1:0]    b0, b1;
    wire [6:0]         best_nm;
    wire             c_multi, c_single;

    alloc_enum #(.WBITS(WBITS), .R(R), .CW(CW)) dut (
        .clk(clk), .rst_n(step != 8'd0), .clear(step == 8'd1),
        .f_valid(f_valid), .f_idx(f_idx), .f_diff(f_diff),
        .start(step == 8'd2), .q_sel(q_sel),
        .busy(busy), .done(done), .e_flat(e_flat),
        .best0(b0), .best1(b1), .best_nm(best_nm),
        .c_idx(c_idx), .c_multi(c_multi), .c_single(c_single));

    always @* assume(q_sel <= R);

    always @(posedge clk) begin
        if (done) begin
            assert(e_flat == {6*(R+1){1'b0}});
            assert(b0 == {SELW{1'b0}});
            assert(b1 == {SELW{1'b0}});
            assert(best_nm == 7'd0);
        end
        if (step >= 8'd4) begin
            assert(!c_multi);
            assert(!c_single);
        end
        cover(done);
    end
endmodule
