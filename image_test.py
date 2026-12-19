"""Data-aware test of the approximate adders on real images (idea from the DAEM paper).

Application: 3x3 box filter. The 9 neighbouring pixels of every pixel are summed with a 16-bit
approximate adder (8 chained additions), divided by 9, and compared with the exactly filtered
image (PSNR). We also measure the error of the additions themselves on this real data and
compare it with the usual uniform-random-input error of the same adder.

Usage:  python image_test.py [folder_with_png_images]      (default: test_images)
Needs:  numpy, matplotlib      Output: image_test.csv, image_test.png, image_examples.png
"""
import sys, csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import image as mpimg
import adders_py as ap

N = 16
folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "test_images"

def load_gray(path):
    im = mpimg.imread(path).astype(np.float64)
    if im.ndim == 3:
        im = im[..., :3] @ np.array([0.299, 0.587, 0.114])
    return np.clip(np.rint(im * 255), 0, 255).astype(np.int64)

images = {p.stem: load_gray(p) for p in sorted(folder.glob("*.png"))}
print("images:", {k: v.shape for k, v in images.items()})

def neighbours(img):
    p = np.pad(img, 1, mode="edge")
    H, W = img.shape
    return [p[dy:dy+H, dx:dx+W].ravel() for dy in range(3) for dx in range(3)]

def filt(img, add):
    """returns (filtered image, list of (approx, exact) pairs for every addition)"""
    nb = neighbours(img)
    acc, stats = nb[0].copy(), []
    for x in nb[1:]:
        out = add(acc, x)
        stats.append((out, acc + x))
        acc = out
    return np.clip(acc // 9, 0, 255).reshape(img.shape), stats

def psnr(a, b):
    mse = np.mean((a.astype(np.float64) - b) ** 2)
    return np.inf if mse == 0 else 10 * np.log10(255 ** 2 / mse)

def err_stats(approx, exact):
    ed = np.abs(approx - exact)
    nz = exact != 0
    return float(np.mean(ed != 0)), float(ed.mean()), float(np.mean(ed[nz] / exact[nz]))

rng = np.random.default_rng(1)
ua, ub = rng.integers(0, 1 << N, 200000), rng.integers(0, 1 << N, 200000)

configs = [("exact", lambda a, b: a + b)]
for fam, (fn, _) in ap.K_FAMILIES.items():
    for K in (4, 8):
        configs.append((f"{fam}_k{K}", (lambda f, k: (lambda a, b: f(a, b, N, k)))(fn, K)))
for R, P in ((4, 4), (4, 8), (2, 6)):
    configs.append((f"gear_r{R}p{P}", (lambda r, p: (lambda a, b: ap.gear(a, b, N, r, p)))(R, P)))

exact_imgs = {k: filt(v, lambda a, b: a + b)[0] for k, v in images.items()}
rows = []
for name, add in configs:
    ps, e_er, e_med, e_mred = [], [], [], []
    for k, img in images.items():
        out, stats = filt(img, add)
        ps.append(psnr(out, exact_imgs[k]))
        ap_all = np.concatenate([s[0] for s in stats]); ex_all = np.concatenate([s[1] for s in stats])
        er, med, mred = err_stats(ap_all, ex_all)
        e_er.append(er); e_med.append(med); e_mred.append(mred)
    uer, umed, umred = err_stats(add(ua, ub), ua + ub)
    finite = [p for p in ps if np.isfinite(p)]
    rows.append(dict(adder=name, psnr_db=(np.mean(finite) if finite else np.inf),
                     ER_data=np.mean(e_er), MED_data=np.mean(e_med), MRED_data=np.mean(e_mred),
                     ER_uniform=uer, MED_uniform=umed, MRED_uniform=umred))

with open("image_test.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

def ranks(x):  # 1 = best (smallest)
    return np.argsort(np.argsort(x)) + 1
approx_rows = [r for r in rows if r["adder"] != "exact"]
r_med_u = ranks([r["MED_uniform"] for r in approx_rows])
r_psnr = ranks([-r["psnr_db"] for r in approx_rows])
spearman = np.corrcoef(r_med_u, r_psnr)[0, 1]

print(f"\n{'adder':11s} {'PSNR(dB)':>8s} | {'ER':>6s} {'MED':>8s} {'MRED':>8s} (real data) | {'ER':>6s} {'MED':>8s} (uniform)")
for r in sorted(approx_rows, key=lambda r: -r["psnr_db"]):
    print(f"{r['adder']:11s} {r['psnr_db']:8.1f} | {r['ER_data']:6.3f} {r['MED_data']:8.2f} {r['MRED_data']:8.4f}            | {r['ER_uniform']:6.3f} {r['MED_uniform']:8.2f}")
print(f"\nRank correlation (Spearman) between uniform-input MED and application PSNR: {spearman:.2f}")

# figure: PSNR ranking + uniform-vs-real-data MED
fig, axs = plt.subplots(1, 2, figsize=(13, 5.2))
srt = sorted(approx_rows, key=lambda r: r["psnr_db"])
axs[0].barh([r["adder"] for r in srt], [min(r["psnr_db"], 80) for r in srt],
            color=["tab:orange" if r["adder"].endswith("k8") else "tab:blue" if r["adder"].endswith("k4") else "tab:green" for r in srt])
axs[0].set_xlabel("PSNR vs exact 3x3 box filter (dB, mean of images)"); axs[0].grid(alpha=0.3, axis="x")
axs[0].set_title("Application quality  (blue K=4, orange K=8, green GeAr)")
for r in approx_rows:
    axs[1].scatter(r["MED_uniform"], r["MED_data"], s=28)
    axs[1].annotate(r["adder"], (r["MED_uniform"], r["MED_data"]), fontsize=6, xytext=(3, 3), textcoords="offset points")
lim = [min(r["MED_uniform"] for r in approx_rows) * 0.5, max(r["MED_uniform"] for r in approx_rows) * 2]
axs[1].plot(lim, lim, "k--", lw=0.8)
axs[1].set_xscale("log"); axs[1].set_yscale("log")
axs[1].set_xlabel("MED with uniform random 16-bit inputs"); axs[1].set_ylabel("MED on real image data")
axs[1].set_title("Same adder, different input data"); axs[1].grid(alpha=0.3)
plt.tight_layout(); plt.savefig("image_test.png", dpi=200)

# visual example on the first image
first = next(iter(images))
show = ["exact", "approx5_k8", "hoeraa_k8", "herloa_k8", "trunc_k8", "eta1_k8"]
fig, axs = plt.subplots(1, len(show), figsize=(3 * len(show), 3.3))
cfg = dict(configs)
for ax, nm in zip(axs, show):
    out, _ = filt(images[first], cfg[nm])
    ax.imshow(out, cmap="gray", vmin=0, vmax=255); ax.axis("off")
    ax.set_title(nm if nm == "exact" else f"{nm}\n{psnr(out, exact_imgs[first]):.1f} dB", fontsize=9)
plt.tight_layout(); plt.savefig("image_examples.png", dpi=170)
