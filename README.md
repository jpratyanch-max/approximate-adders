# Approximate Adders on FPGA

Comparison of 11 approximate adders (LOA, GeAr, HERLOA, APPROX5, HOERAA, ETA-I, etc.)
on Artix-7 FPGA: LUTs, delay, power and accuracy (ER, MED, MRED),
with image-filtering and neural-network accumulation tests.

**Tools:** Verilog, Vivado 2025.1 (xc7a35tcpg236-1), Python

## Structure
- `rtl/` – adder designs (`adders.v`)
- `scripts/` – Vivado Tcl flow, Python error/power analysis, image test
- `results/` – CSVs and plots

## Sample results (16-bit, K=8)
| Adder | LUTs | Delay (ns) |
|-------|------|-----------|
| Exact | 16 | 2.556 |
| APPROX5 | 8 | 2.322 |
| HOERAA | 9 | 2.457 |
| OLOCA | 10 | 2.363 |

Full results: `results/vivado_results.csv`


