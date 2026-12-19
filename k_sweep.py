"""K sweep for all adder families (Python model only, no Vivado needed).
Shows how error and power-proxy change as more low bits are approximated, and checks
HERLOA's analytical error-rate formula (Seo et al. 2020, Eq. 2): ER = 1 - 7/8 * (3/4)^(K-2).
Usage: python k_sweep.py [N] [samples]      -> k_sweep.csv, k_sweep.png
"""
import sys, csv
N = int(sys.argv[1]) if len(sys.argv) > 1 else 16
T = int(sys.argv[2]) if len(sys.argv) > 2 else 50000
sys.argv = ["ppa_model.py", str(N), str(T)]          # ppa_model reads N, T from argv
import ppa_model as pm
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

fams = [("exact", None), ("loa", pm.build_loa), ("loawa", pm.build_loawa),
        ("oloca", pm.build_oloca), ("herloa", pm.build_herloa), ("heaa", pm.build_heaa),
        ("hoeraa", pm.build_hoeraa), ("approx5", pm.build_approx5),
        ("trunc", pm.build_trunc), ("eta1", pm.build_eta1)]
Ks = list(range(3, N - 3))
exact_power = pm.analyse("exact", pm.build_exact)["power"]

rows = []
for name, bld in fams:
    if bld is None: continue
    for K in Ks:
        r = pm.analyse(f"{name}_k{K}", bld, K=K)
        rows.append(dict(family=name, K=K, ER=r["ER"], MED=r["MED"], MRED=r["MRED"],
                         NMED=r["NMED"], gates=r["gates"], depth=r["depth"],
                         power_pct=100 * r["power"] / exact_power))
with open("k_sweep.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

fig, axs = plt.subplots(1, 3, figsize=(16, 4.6))
for name, _ in fams[1:]:
    rr = [r for r in rows if r["family"] == name]
    axs[0].plot([r["K"] for r in rr], [r["ER"] for r in rr], marker="o", ms=3, label=name)
    axs[1].plot([r["K"] for r in rr], [r["MRED"] for r in rr], marker="o", ms=3, label=name)
    axs[2].plot([r["K"] for r in rr], [r["power_pct"] for r in rr], marker="o", ms=3, label=name)
axs[0].plot(Ks, [1 - 7/8 * (3/4) ** (K - 2) for K in Ks], "k--", label="HERLOA Eq.(2)")
axs[0].set_ylabel("Error rate"); axs[1].set_ylabel("MRED"); axs[1].set_yscale("log")
axs[2].set_ylabel("Relative power (% of exact)")
for a in axs: a.set_xlabel("K (approximated low bits)"); a.grid(alpha=0.3)
axs[0].legend(fontsize=7, ncol=2)
plt.tight_layout(); plt.savefig("k_sweep.png", dpi=200)

# check of HERLOA Eq. (2) against the gate-level simulation
print("HERLOA error rate: simulation vs paper's Eq.(2)")
for r in [r for r in rows if r["family"] == "herloa"]:
    eq = 1 - 7/8 * (3/4) ** (r["K"] - 2)
    print(f"  K={r['K']:2d}  sim={r['ER']:.4f}  Eq2={eq:.4f}  diff={abs(r['ER']-eq):.4f}")
