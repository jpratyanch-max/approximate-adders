"""Software-only area / delay / power-proxy model for approximate adders.

Every adder is built as a gate-level netlist (AND/OR/XOR, ripple-carry based).
Random input vectors are simulated through it and we count how often every
gate output toggles. Estimated dynamic power = sum(toggle_rate * load), the
standard switching-activity model:   P  ~  sum_i  alpha_i * C_i
  gates  : number of gates that actually drive an output (dead logic removed)
  depth  : longest path in gate levels (delay proxy, unit delay per gate)
  power  : relative dynamic power (units are arbitrary; compare to exact)

Usage:  python ppa_model.py [N] [samples]      e.g. python ppa_model.py 16 100000
Outputs: ppa_model.csv and ppa_pareto.png in the current folder.
"""
import sys, csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

N = int(sys.argv[1]) if len(sys.argv) > 1 else 16
T = int(sys.argv[2]) if len(sys.argv) > 2 else 100000

# Relative switching energy per gate type and per fan-out load (edit to taste)
W  = {"AND": 1.0, "OR": 1.0, "XOR": 2.0}
KF = 0.5


class Net:
    """Gate-level netlist, evaluated eagerly on T random input vectors."""
    def __init__(self, N, T, seed=1):
        rng = np.random.default_rng(seed)
        self.vals, self.depth, self.gates = [], [], []
        self.a = [self._new(rng.integers(0, 2, T).astype(bool), 0) for _ in range(N)]
        self.b = [self._new(rng.integers(0, 2, T).astype(bool), 0) for _ in range(N)]

    def _new(self, v, d):
        self.vals.append(v); self.depth.append(d)
        return len(self.vals) - 1

    def gate(self, t, x, y):
        vx, vy = self.vals[x], self.vals[y]
        v = {"AND": vx & vy, "OR": vx | vy, "XOR": vx ^ vy}[t]
        o = self._new(v, 1 + max(self.depth[x], self.depth[y]))
        self.gates.append((t, x, y, o))
        return o


def ha(n, x, y):
    return n.gate("XOR", x, y), n.gate("AND", x, y)

def fa(n, x, y, c):
    p = n.gate("XOR", x, y)
    s = n.gate("XOR", p, c)
    g = n.gate("AND", x, y)
    h = n.gate("AND", p, c)
    return s, n.gate("OR", g, h)

def rca(n, xs, ys, cin=None):
    s, c = [], cin
    for x, y in zip(xs, ys):
        si, c = ha(n, x, y) if c is None else fa(n, x, y, c)
        s.append(si)
    return s, c


# Each builder returns N+1 output signal ids (None = constant 0)
def build_exact(n, N):
    s, c = rca(n, n.a, n.b)
    return s + [c]

def build_loa(n, N, K):
    low = [n.gate("OR", n.a[i], n.b[i]) for i in range(K)]
    cin = n.gate("AND", n.a[K-1], n.b[K-1])
    s, c = rca(n, n.a[K:], n.b[K:], cin)
    return low + s + [c]

def build_trunc(n, N, K):
    s, c = rca(n, n.a[K:], n.b[K:])
    return [None] * K + s + [c]

def build_gear(n, N, R, P):
    L = R + P
    NS = (N - L) // R + 1
    out = [None] * (N + 1)
    for i in range(NS):
        lo = i * R
        s, c = rca(n, n.a[lo:lo+L], n.b[lo:lo+L])
        if i == 0:
            for j in range(L): out[j] = s[j]
        else:
            for j in range(R): out[lo + P + j] = s[P + j]
        if i == NS - 1: out[N] = c
    return out


def analyse(name, builder, **kw):
    n = Net(N, T)
    outs = builder(n, N, **kw)

    # remove dead gates (logic that never reaches an output)
    drivers = {o: (t, x, y) for (t, x, y, o) in n.gates}
    live, stack = set(), [o for o in outs if o is not None]
    while stack:
        s = stack.pop()
        if s in live or s not in drivers: continue
        live.add(s)
        stack += list(drivers[s][1:])
    fan = {s: 0 for s in live}
    for s in live:
        for src in drivers[s][1:]:
            if src in fan: fan[src] += 1
    for o in outs:
        if o in fan: fan[o] += 1            # primary-output load

    power = 0.0
    for s in live:
        v = n.vals[s]
        alpha = np.count_nonzero(v[1:] != v[:-1]) / (T - 1)
        power += alpha * (W[drivers[s][0]] + KF * fan[s])
    depth = max(n.depth[o] for o in outs if o is not None)

    # accuracy (same metrics as error_analysis.py)
    A = sum(n.vals[n.a[i]].astype(np.int64) << i for i in range(N))
    B = sum(n.vals[n.b[i]].astype(np.int64) << i for i in range(N))
    S = sum((n.vals[o].astype(np.int64) << j) for j, o in enumerate(outs) if o is not None)
    ex  = A + B
    ae  = np.abs(S - ex)
    nz  = ex != 0
    return dict(name=name, gates=len(live), depth=depth, power=power,
                ER=float(np.mean(S != ex)), MED=float(ae.mean()),
                NMED=float(ae.mean() / (2 ** (N + 1) - 2)),
                MRED=float((ae[nz] / ex[nz]).mean()))


configs = [
    ("exact",      build_exact, {}),
    ("loa_k4",     build_loa,   dict(K=4)),
    ("loa_k8",     build_loa,   dict(K=8)),
    ("trunc_k4",   build_trunc, dict(K=4)),
    ("trunc_k8",   build_trunc, dict(K=8)),
    ("gear_r4p4",  build_gear,  dict(R=4, P=4)),
    ("gear_r2p6",  build_gear,  dict(R=2, P=6)),
    ("gear_r4p8",  build_gear,  dict(R=4, P=8)),
]
configs = [c for c in configs if all(  # skip configs that don't fit N
    (("K" not in c[2]) or c[2]["K"] < N) and
    (("R" not in c[2]) or ((N - c[2]["R"] - c[2]["P"]) >= 0 and (N - c[2]["R"] - c[2]["P"]) % c[2]["R"] == 0))
    for _ in [0])]

rows = [analyse(nm, b, **kw) for nm, b, kw in configs]
p0 = rows[0]["power"]
for r in rows:
    r["power_rel"] = r["power"] / p0

hdr = f"{'adder':10s} {'gates':>6s} {'depth':>6s} {'power%':>7s} {'ER':>7s} {'MED':>10s} {'MRED':>9s}"
print(f"N={N}, {T} random vectors\n" + hdr)
for r in rows:
    print(f"{r['name']:10s} {r['gates']:6d} {r['depth']:6d} {100*r['power_rel']:6.1f}% "
          f"{r['ER']:7.3f} {r['MED']:10.2f} {r['MRED']:9.5f}")

with open("ppa_model.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)

plt.figure(figsize=(6, 4.5))
for r in rows:
    plt.scatter(100 * r["power_rel"], r["MRED"], s=40)
    plt.annotate(r["name"], (100 * r["power_rel"], r["MRED"]),
                 textcoords="offset points", xytext=(4, 4), fontsize=8)
plt.xlabel("Relative dynamic power (% of exact)")
plt.ylabel("MRED")
plt.yscale("symlog", linthresh=1e-4)
plt.title(f"Accuracy vs power proxy (N={N})")
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig("ppa_pareto.png", dpi=200)
