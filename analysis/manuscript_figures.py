"""
IntelliFutsal -- revised figures for the R1 resubmission (IEEE LATAM 11090).

Regenerates, from the 12 real records only (no synthetic data):
  real-pca.png         Fig. 3  PC1-PC2 plane; group = labelled outline, role = marker
                               shape; readable in greyscale (no colour encoding).
  real-kselection.png  Fig. 4  four single-measure panels (no dual axis): Ward SSE,
                               silhouette, Davies-Bouldin, and ARI against the
                               95th percentile of a label-permutation null.
  real-dendrogram.png  Fig. 5  Ward dendrogram with the k=5 cut.
  hexagon.png          Fig. 2  ports and adapters of the profiling use case.

Usage:  python3 manuscript_figures.py   (writes PNG and EPS into figures/)
"""
import os

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon, RegularPolygon
from scipy.cluster.hierarchy import dendrogram, linkage
from scipy.spatial import ConvexHull
from sklearn.cluster import AgglomerativeClustering
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "USBFutsal.csv")
OUT = os.path.join(HERE, "figures")
K = 5
B = 10_000
rng = np.random.default_rng(20261215)

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8,
                     "axes.edgecolor": "#444444", "axes.linewidth": 0.6,
                     "xtick.color": "#444444", "ytick.color": "#444444",
                     "axes.labelcolor": "#191919", "text.color": "#191919"})
INK, MUTED, GRID = "#191919", "#666666", "#e3e3e3"
SERIES = "#257de0"          # one series per panel: categorical slot 1

df = pd.read_csv(DATA, sep=";", header=1, encoding="utf-8-sig")
pid = [f"P{i:02d}" for i in df.PLAYER_ID]
pos = df.POSITION.str.strip().str.upper().values
X = df.drop(columns=["PLAYER_ID", "FULL_NAME", "POSITION"]).select_dtypes("number")
Xs = StandardScaler().fit_transform(X)

part = {k: AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(Xs) for k in range(2, 7)}
lab = part[K]
groups = {c: sorted(p for p, l in zip(pid, lab) if l == c) for c in range(K)}
assert groups == {0: ["P02", "P05"], 1: ["P03", "P04", "P08", "P09"], 2: ["P10", "P12"],
                  3: ["P11"], 4: ["P01", "P06", "P07"]}, groups
NAMES = {0: "C0 Resistant", 1: "C1 Agile", 2: "C2 Explosive", 3: "C3 Powerful", 4: "C4 Balanced"}
ROLE = {"WINGER": ("o", "Winger"), "PIVOT": ("s", "Pivot"),
        "GOALKEEPER": ("^", "Goalkeeper"), "FIXO": ("D", "Fixo")}
SHORT = {"WINGER": "WG", "PIVOT": "PV", "GOALKEEPER": "GK", "FIXO": "FX"}


def save(fig, name):
    for ext in ("png", "eps"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), dpi=400, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ------------------------------------------------------------------ Fig. 3 PCA
pca = PCA().fit(Xs)
Z = pca.transform(Xs)
evr = pca.explained_variance_ratio_
fig, ax = plt.subplots(figsize=(5.4, 4.3))
DASH = {0: (0, (4, 2)), 1: "solid", 2: (0, (1, 1.5)), 3: (0, (6, 2, 1, 2)), 4: (0, (2, 2))}


def outline(points, pad=0.32):
    """Padded convex outline (a circle for one or two points)."""
    pts = np.asarray(points)
    if len(pts) < 3:
        c = pts.mean(axis=0)
        r = (np.linalg.norm(pts - c, axis=1).max() if len(pts) > 1 else 0) + pad
        t = np.linspace(0, 2 * np.pi, 60)
        return np.c_[c[0] + r * np.cos(t), c[1] + r * np.sin(t)]
    hull = pts[ConvexHull(pts).vertices]
    c = hull.mean(axis=0)
    out = []
    for v in hull:
        d = v - c
        out.append(v + pad * d / np.linalg.norm(d))
    return np.array(out)


LABEL_AT = {0: (-3.85, -1.75), 1: (1.55, -2.35), 2: (3.05, 2.55), 3: (-2.6, 3.0), 4: (-0.15, 1.55)}
for c in range(K):
    m = lab == c
    poly = outline(Z[m, :2])
    ax.add_patch(Polygon(poly, closed=True, fill=False, ec=INK, lw=0.9, ls=DASH[c], zorder=1))
    ax.text(*LABEL_AT[c], NAMES[c], fontsize=7.2, fontweight="bold", ha="center", va="center",
            color=INK, zorder=4, bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.9))
for role, (mk, name) in ROLE.items():
    m = pos == role
    ax.scatter(Z[m, 0], Z[m, 1], marker=mk, s=58, facecolor="white", edgecolor=INK, linewidth=1.0,
               zorder=3, label=f"{name} (n={m.sum()})")
for i, p in enumerate(pid):
    ax.annotate(p, (Z[i, 0], Z[i, 1]), fontsize=6.3, color=MUTED, xytext=(5, 3),
                textcoords="offset points", zorder=4)
ax.set_xlabel(f"PC$_1$, power-to-mass axis ({evr[0] * 100:.1f}% of variance)")
ax.set_ylabel(f"PC$_2$ ({evr[1] * 100:.1f}% of variance)")
ax.grid(color=GRID, lw=0.5)
ax.set_axisbelow(True)
ax.set_xlim(-4.9, 4.3)
ax.set_ylim(-2.75, 3.4)
leg = ax.legend(title="Marker shape: coach-assigned role", fontsize=6.5, title_fontsize=6.8,
                loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=4, frameon=False)
save(fig, "real-pca")

# --------------------------------------------------------- Fig. 4 k selection
ks = list(range(2, 7))


def ward_sse(labels):
    return sum(((Xs[labels == c] - Xs[labels == c].mean(axis=0)) ** 2).sum() for c in np.unique(labels))


sse = [ward_sse(part[k]) for k in ks]
sil = [silhouette_score(Xs, part[k]) for k in ks]
dbi = [davies_bouldin_score(Xs, part[k]) for k in ks]
ari = [adjusted_rand_score(pos, part[k]) for k in ks]
null95, pval = [], []
for k in ks:
    null = np.array([adjusted_rand_score(rng.permutation(pos), part[k]) for _ in range(B)])
    null95.append(np.quantile(null, 0.95))
    pval.append(((null >= adjusted_rand_score(pos, part[k]) - 1e-12).sum() + 1) / (B + 1))

fig, axs = plt.subplots(1, 4, figsize=(10.2, 2.55))
panels = [(sse, "Within-group SSE (Ward)", "(a) Within-group dispersion"),
          (sil, "Mean silhouette $\\bar{s}$", "(b) Silhouette (higher is better)"),
          (dbi, "Davies–Bouldin index", "(c) Davies–Bouldin (lower is better)"),
          (ari, "ARI vs. coach-assigned role", "(d) Agreement with role")]
for a, (vals, ylab, title) in zip(axs, panels):
    a.plot(ks, vals, "-o", color=SERIES, lw=2, ms=5, mec="white", mew=1.2, zorder=3)
    a.set_title(title, fontsize=8)
    a.set_ylabel(ylab)
    a.set_xlabel("Number of groups $k$")
    a.set_xticks(ks)
    a.grid(color=GRID, lw=0.5)
    a.set_axisbelow(True)
    a.axvline(K, ls="--", lw=0.8, color=MUTED, zorder=1)
axs[1].set_ylim(0.25, 0.37)
axs[2].set_ylim(0.45, 1.1)
a = axs[3]
a.fill_between(ks, 0, null95, color="#d9d9d9", lw=0, zorder=0)
a.plot(ks, null95, color="#9a9a9a", lw=1, ls=":", zorder=1)
a.set_ylim(-0.03, 0.32)
fig.tight_layout(w_pad=1.6)
save(fig, "real-kselection")

# --------------------------------------------------------- Fig. 5 dendrogram
L = linkage(Xs, method="ward")
cut = (L[-(K - 1), 2] + L[-K, 2]) / 2
fig, ax = plt.subplots(figsize=(6.6, 3.5))
plt.rcParams["lines.linewidth"] = 1.1
dendrogram(L, labels=[f"{p} {SHORT[r]}" for p, r in zip(pid, pos)], leaf_rotation=90,
           color_threshold=0, above_threshold_color=INK, ax=ax)
ax.axhline(cut, ls="--", lw=0.9, color=MUTED)
ax.text(ax.get_xlim()[1], cut, f"  cut for $k={K}$", va="center", ha="left", fontsize=7, color=MUTED, clip_on=False)
ax.set_ylabel("Ward linkage distance")
ax.tick_params(axis="x", labelsize=7)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.grid(axis="y", color=GRID, lw=0.5)
ax.set_axisbelow(True)
save(fig, "real-dendrogram")

# ---------------------------------------------------- Fig. 2 hexagon diagram
fig, ax = plt.subplots(figsize=(7.2, 4.4))
ax.set_xlim(0, 100)
ax.set_ylim(0, 58)
ax.axis("off")
cx, cy, R = 49, 31, 21
ax.add_patch(RegularPolygon((cx, cy), 6, radius=R, orientation=np.pi / 6, fc="#e8eef7", ec="#5b6b82", lw=1.2))
ax.text(cx - 1, 44.6, "Application core", ha="center", fontsize=7.2, fontweight="bold")
ax.text(cx - 1, 40.6, "ProfilingUseCase", ha="center", fontsize=6.6, family="monospace")
ax.text(cx - 1, 37.6, "required measurements,\nprofile completion,\nerror policy", ha="center", va="top", fontsize=5.6, color="#333333")
ax.text(cx - 1, 28.6, "imports no framework,\nORM, HTTP or driver", ha="center", va="top", fontsize=5.4, color=MUTED, style="italic")


def tab(x, y, name, kind):
    w = 0.74 * len(name) + 2.4
    ax.add_patch(FancyBboxPatch((x - w / 2, y - 1.8), w, 3.6, boxstyle="round,pad=0.2,rounding_size=0.8",
                                fc="#ffffff", ec="#257de0", lw=1.1, zorder=3))
    ax.text(x, y, name, ha="center", va="center", fontsize=5.6, family="monospace", color="#1a4f8f", zorder=4)
    ax.text(x, y - 2.5, kind, ha="center", va="top", fontsize=5.0, color="#1a4f8f", zorder=4,
            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none"))
    return x - w / 2, x + w / 2


def box(x, y, w, h, title, body):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.0", fc="#ffffff", ec="#5b6b82", lw=0.8))
    ax.text(x + w / 2, y + h - 1.4, title, ha="center", va="top", fontsize=5.5, fontweight="bold")
    ax.text(x + w / 2, y + h - 4.4, body, ha="center", va="top", fontsize=5.3, color="#333333")


def arrow(x0, y0, x1, y1, ls="-", color=INK):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0), zorder=2,
                arrowprops=dict(arrowstyle="-|>", lw=0.9, color=color, ls=ls, shrinkA=0, shrinkB=0))


lft, _ = tab(30.5, cy, "IAiApiService", "driving port")
_, r1 = tab(64.5, 41.8, "InferencePort", "driven port")
_, r2 = tab(68.0, cy, "AthleteDirectoryPort", "driven port")
_, r3 = tab(64.5, 20.2, "ProfileStorePort", "driven port")

box(0.8, 24.5, 17.2, 13, "Driving adapters", "AiApiController,\nTrainingPlanController\n(Express)")
box(0.8, 4.5, 17.2, 13, "Composition root", "buildProfilingService()\nbuilds the adapters and\ninjects them")
box(80.5, 41, 18.7, 12.5, "HttpInferenceAdapter", "axios client of the\nFlask service\n(/api/predict-*, /api/analyze)")
box(80.5, 24.5, 18.7, 12.5, "AthleteDirectoryAdapter", "PlayerService, TeamService\n(TypeORM, PostgreSQL)")
box(80.5, 8, 18.7, 12.5, "ProfileStoreAdapter", "ClusterService,\nPlayerClusterService\n(TypeORM, PostgreSQL)")

arrow(18.4, cy, lft - 0.3, cy)
arrow(80.1, 47.2, r1 + 0.3, 41.8, color="#257de0")
arrow(80.1, 30.8, r2 + 0.3, cy, color="#257de0")
arrow(80.1, 14.2, r3 + 0.3, 20.2, color="#257de0")
arrow(18.4, 11.0, 36.5, 17.5, ls=(0, (3, 2)), color=MUTED)

ax.add_patch(FancyBboxPatch((22, 0.6), 54, 8.6, boxstyle="round,pad=0.3,rounding_size=1.0", fc="#f5f5f5", ec="#bbbbbb", lw=0.6))
ax.text(49, 8.4, "Tests: in-memory fakes implement the three driven ports, so the seven\n"
        "use-case tests run without database, network or inference service.\n"
        "Three architecture tests in CI fail the build if the core imports\n"
        "infrastructure, interface, axios, TypeORM, Express or pg.",
        ha="center", va="top", fontsize=5.3, color="#333333")
ax.text(50, 57.5, "Arrows follow source-code dependencies: adapters depend on ports owned by the core, never the reverse.",
        ha="center", va="top", fontsize=5.8, color=MUTED)
save(fig, "hexagon")

print("ARI per k:", dict(zip(ks, np.round(ari, 4))))
print("95th pct null:", dict(zip(ks, np.round(null95, 4))))
print("p:", dict(zip(ks, np.round(pval, 3))))
print("silhouette:", dict(zip(ks, np.round(sil, 4))), "DBI:", dict(zip(ks, np.round(dbi, 4))))
print("Ward SSE:", dict(zip(ks, np.round(sse, 2))), "cut:", round(cut, 3), "top split:", round(L[-1, 2], 3))
print("figures written to", os.path.abspath(OUT))
