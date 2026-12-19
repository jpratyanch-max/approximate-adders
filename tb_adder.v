`timescale 1ns/1ps
// Dumps "a,b,approx_sum" per line to OUTFILE for the Python error analysis.
// EXH=1 -> exhaustive over all 2^(2N) pairs (use for N<=8)
// EXH=0 -> NUM random pairs (use for N=16/32)
module tb_adder;
  parameter TYPE = 1, N = 16, K = 8, R = 4, P = 4;
  parameter EXH = 0, NUM = 1000000;
  parameter OUTFILE = "out.csv";

  localparam integer TOTAL = EXH ? (1 << (2*N)) : NUM;

  reg  [N-1:0] a, b;
  wire [N:0]   s;
  integer fd, i;

  adder_sel #(.TYPE(TYPE), .N(N), .K(K), .R(R), .P(P))
    dut (.a(a), .b(b), .sum(s));

  initial begin
    fd = $fopen(OUTFILE, "w");
    for (i = 0; i < TOTAL; i = i + 1) begin
      if (EXH) begin
        a = i % (1 << N);
        b = i >> N;
      end else begin
        a = $urandom;
        b = $urandom;
      end
      #1;
      $fdisplay(fd, "%0d,%0d,%0d", a, b, s);
    end
    $fclose(fd);
    $finish;
  end
endmodule
