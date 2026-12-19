// ---------------------------------------------------------------
// Approximate adder library (combinational). All outputs are N+1 bits.
// TYPE: 0 = exact, 1 = LOA, 2 = truncation, 3 = GeAr
// ---------------------------------------------------------------

// Exact reference (Vivado maps this onto the CARRY4 chain)
module exact_add #(parameter N = 16)
  (input [N-1:0] a, b, output [N:0] sum);
  assign sum = a + b;
endmodule

// Lower-part OR adder: low K bits are OR'd, carry-in to the exact upper
// part is a[K-1] & b[K-1].  Requires 1 <= K < N.
module loa_add #(parameter N = 16, parameter K = 8)
  (input [N-1:0] a, b, output [N:0] sum);
  wire cin = a[K-1] & b[K-1];
  wire [N-K:0] hi = a[N-1:K] + b[N-1:K] + cin;
  assign sum = {hi, a[K-1:0] | b[K-1:0]};
endmodule

// Truncation adder: low K result bits forced to 0, upper part exact.
module trunc_add #(parameter N = 16, parameter K = 8)
  (input [N-1:0] a, b, output [N:0] sum);
  wire [N-K:0] hi = a[N-1:K] + b[N-1:K];
  assign sum = {hi, {K{1'b0}}};
endmodule

// GeAr(N, R, P): sub-adders of length L = R+P, each producing R result
// bits using P previous bits for carry prediction.
// Requires (N-L) to be a multiple of R.
module gear_add #(parameter N = 16, parameter R = 4, parameter P = 4)
  (input [N-1:0] a, b, output [N:0] sum);
  localparam L = R + P;
  localparam NS = (N - L) / R + 1;          // number of sub-adders
  wire [L:0] s [0:NS-1];
  genvar i;
  generate
    for (i = 0; i < NS; i = i + 1) begin : sub
      assign s[i] = a[i*R +: L] + b[i*R +: L];
    end
    assign sum[L-1:0] = s[0][L-1:0];
    for (i = 1; i < NS; i = i + 1) begin : res
      assign sum[i*R+P +: R] = s[i][P +: R];
    end
  endgenerate
  assign sum[N] = s[NS-1][L];
endmodule

// Selector so the testbench and the FPGA wrapper share one code path
module adder_sel #(parameter TYPE = 0, parameter N = 16, parameter K = 8,
                   parameter R = 4, parameter P = 4)
  (input [N-1:0] a, b, output [N:0] sum);
  generate
    if (TYPE == 0) begin : g_exact
      exact_add #(.N(N)) u (.a(a), .b(b), .sum(sum));
    end else if (TYPE == 1) begin : g_loa
      loa_add #(.N(N), .K(K)) u (.a(a), .b(b), .sum(sum));
    end else if (TYPE == 2) begin : g_trunc
      trunc_add #(.N(N), .K(K)) u (.a(a), .b(b), .sum(sum));
    end else begin : g_gear
      gear_add #(.N(N), .R(R), .P(P)) u (.a(a), .b(b), .sum(sum));
    end
  endgenerate
endmodule
