"""
IntelliFutsal -- additional analyses requested in the first review round (ID 11090).

Runs on the 12 REAL, pseudonymized records (analysis/USBFutsal.csv). No augmentation
is used anywhere except in section 6, which audits the deployed classifiers.

  1. PCA stability: Horn parallel analysis, bootstrap CI of PC1 share, Tucker
     congruence of PC1 loadings, leave-one-out (LOO) PC1 share.          [R1]
  2. Cluster stability: bootstrap Jaccard per cluster (Hennig), LOO ARI,
     measurement-error perturbation, linkage / algorithm agreement.      [R1]
  3. Collinearity: correlations, VIF, alternative feature sets.          [R1]
  4. Permutation test of ARI(cluster, coach role) for every k.           [R3]
  5. Nearest-centroid vs. Random Forest: LOO agreement.                  [R1, R3]
  6. Audit of the deployed artifacts on the real squad.                  [R3]

Usage:  python3 robustness_analyses.py  [path/to/USBFutsal.csv]
"""
import os, sys, pickle, warnings
import numpy as np, pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import adjusted_rand_score as ARI, silhouette_score
from scipy.optimize import linear_sum_assignment

warnings.filterwarnings("ignore")
rng = np.random.default_rng(20261215)
HERE = os.path.dirname(os.path.abspath(__file__))
CSV = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "USBFutsal.csv")
MODELS = os.path.join(HERE, "..", "intellifutsal_ai_back", "static", "models", "legacy_v1")  # v1 random forests

df = pd.read_csv(CSV, sep=";", header=1, encoding="utf-8-sig")
pid = df.FULL_NAME.values                       # P01..P12 in the anonymized file
pos = df.POSITION.values
X = df.drop(columns=["PLAYER_ID", "FULL_NAME", "POSITION"]).astype(float)
COLS = ["Age", "Mass", "Height", "BMI", "VJ", "RUJ", "LUJ", "BJ", "T30", "T1000"]
X.columns = COLS
Xv = X.values
n, p = Xv.shape
K = 5
B = 2000


def z(a):
    return StandardScaler().fit_transform(a)


def ward(a, k=K):
    return AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(a)


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else np.nan


Xs = z(Xv)
base = ward(Xs)
print(f"n={n}, p={p}\n")

# =========================================================== 1. PCA stability
print("=" * 70, "\n1. PCA STABILITY\n" + "=" * 70)
pca = PCA().fit(Xs)
ev = pca.explained_variance_
evr = pca.explained_variance_ratio_
v1 = pca.components_[0]

# Horn's parallel analysis (95th percentile of eigenvalues of random normal data)
rand_ev = np.array([PCA().fit(z(rng.standard_normal((n, p)))).explained_variance_
                    for _ in range(5000)])
p95 = np.percentile(rand_ev, 95, axis=0)
print("Parallel analysis (observed eigenvalue vs. 95th pct. random):")
for i in range(4):
    print(f"   PC{i+1}: {ev[i]:6.3f} vs {p95[i]:6.3f}  -> {'retain' if ev[i] > p95[i] else 'drop'}")

# Bootstrap over athletes
share, cong = [], []
for _ in range(B):
    idx = rng.integers(0, n, n)
    if len(np.unique(idx)) < 4:
        continue
    pb = PCA().fit(z(Xv[idx]))
    share.append(pb.explained_variance_ratio_[0])
    w = pb.components_[0]
    cong.append(abs(w @ v1) / (np.linalg.norm(w) * np.linalg.norm(v1)))  # Tucker phi
share, cong = np.array(share), np.array(cong)
print(f"PC1 share: {evr[0]*100:.1f}%  bootstrap 95% CI [{np.percentile(share,2.5)*100:.1f}, "
      f"{np.percentile(share,97.5)*100:.1f}]%")
print(f"Tucker congruence of PC1: median {np.median(cong):.3f}, "
      f"5th pct {np.percentile(cong,5):.3f}, P(phi>=0.95) = {(cong>=0.95).mean():.3f}")

loo_share, loo_cong = [], []
for i in range(n):
    m = np.arange(n) != i
    pl = PCA().fit(z(Xv[m]))
    loo_share.append(pl.explained_variance_ratio_[0])
    w = pl.components_[0]
    loo_cong.append(abs(w @ v1))
print(f"LOO PC1 share: min {min(loo_share)*100:.1f}% (without {pid[int(np.argmin(loo_share))]}), "
      f"max {max(loo_share)*100:.1f}%; LOO congruence min {min(loo_cong):.3f}")

# Bootstrap CI of loadings (sign aligned)
L = []
for _ in range(B):
    idx = rng.integers(0, n, n)
    if len(np.unique(idx)) < 4:
        continue
    w = PCA().fit(z(Xv[idx])).components_[0]
    L.append(w * np.sign(w @ v1))
L = np.array(L)
print("PC1 loadings with bootstrap 95% CI:")
for j, c in enumerate(COLS):
    lo, hi = np.percentile(L[:, j], [2.5, 97.5])
    print(f"   {c:6s} {v1[j]*np.sign(v1[4]):+.3f}  [{lo*np.sign(v1[4]):+.3f}, {hi*np.sign(v1[4]):+.3f}]")

# ======================================================= 2. Cluster stability
print("\n" + "=" * 70, "\n2. CLUSTER STABILITY (Ward, k=5)\n" + "=" * 70)
members = {c: set(np.where(base == c)[0]) for c in range(K)}
print("Base partition:", {f"C{c}": [pid[i] for i in sorted(m)] for c, m in members.items()})

# Hennig (2007) clusterboot: for each bootstrap resample, re-cluster, and for each
# original cluster take the max Jaccard with any bootstrap cluster (on the shared points).
jac = {c: [] for c in range(K)}
ari_boot = []
for _ in range(B):
    idx = rng.integers(0, n, n)
    u = np.unique(idx)
    if len(u) < K + 1:
        continue
    lb = ward(z(Xv[u]))
    for c in range(K):
        orig = members[c] & set(u)
        if not orig:
            continue
        best = max(jaccard(orig, set(u[lb == d])) for d in range(K))
        jac[c].append(best)
    ari_boot.append(ARI(base[u], lb))
print("Bootstrap mean Jaccard per cluster (>=0.75 stable, 0.6-0.75 pattern, <0.5 dissolved):")
for c in range(K):
    print(f"   C{c} (n={len(members[c])}): {np.mean(jac[c]):.3f}")
print(f"Bootstrap ARI with base partition: median {np.median(ari_boot):.3f}, "
      f"IQR [{np.percentile(ari_boot,25):.3f}, {np.percentile(ari_boot,75):.3f}]")

loo = []
for i in range(n):
    m = np.arange(n) != i
    loo.append(ARI(base[m], ward(z(Xv[m]))))
print(f"LOO ARI with base partition: mean {np.mean(loo):.3f}, min {min(loo):.3f} "
      f"(without {pid[int(np.argmin(loo))]}); identical partition in {sum(np.isclose(loo,1))}/12")

# Measurement-error perturbation (typical technical error of field tests, SI units)
TEM = {"Age": 0.0, "Mass": 0.5, "Height": 0.01, "BMI": None, "VJ": 0.02, "RUJ": 0.05,
       "LUJ": 0.05, "BJ": 0.05, "T30": 0.10, "T1000": 3.0}
for scale in (0.5, 1.0, 2.0):
    a = []
    for _ in range(B):
        Xp = Xv.copy()
        for j, c in enumerate(COLS):
            if TEM[c]:
                Xp[:, j] += rng.normal(0, scale * TEM[c], n)
        Xp[:, 3] = Xp[:, 1] / Xp[:, 2] ** 2           # BMI recomputed from noisy mass/height
        a.append(ARI(base, ward(z(Xp))))
    a = np.array(a)
    print(f"Measurement noise x{scale}: ARI median {np.median(a):.3f}, "
          f"P(ARI=1) {np.mean(np.isclose(a,1)):.2f}, P(ARI>=0.8) {np.mean(a>=0.8):.2f}")
    if scale == 1.0:
        noise_ari = a

print("Agreement of alternative algorithms with Ward k=5 (ARI):")
for name, lab in [
        ("Average linkage", AgglomerativeClustering(n_clusters=K, linkage="average").fit_predict(Xs)),
        ("Complete linkage", AgglomerativeClustering(n_clusters=K, linkage="complete").fit_predict(Xs)),
        ("K-Means (n_init=50)", KMeans(K, n_init=50, random_state=42).fit_predict(Xs))]:
    print(f"   {name:22s} {ARI(base, lab):.3f}")

# ============================================================ 3. Collinearity
print("\n" + "=" * 70, "\n3. COLLINEARITY\n" + "=" * 70)
R = np.corrcoef(Xs.T)
print("Correlations |r| >= 0.8:")
for i in range(p):
    for j in range(i + 1, p):
        if abs(R[i, j]) >= 0.8:
            print(f"   {COLS[i]}-{COLS[j]}: {R[i,j]:+.2f}")
Rinv = np.linalg.pinv(R)
print("VIF:", {c: round(Rinv[j, j], 1) for j, c in enumerate(COLS)})
print(f"Condition number of correlation matrix: {np.linalg.cond(R):.0f}")

jump_comp = z(Xv[:, 4:8]).mean(axis=1, keepdims=True)
alts = {
    "F1 all 10 (baseline)": Xs,
    "F2 drop BMI": z(np.delete(Xv, 3, 1)),
    "F3 drop BMI and Height": z(np.delete(Xv, [2, 3], 1)),
    "F4 jumps -> 1 composite": np.hstack([z(Xv[:, [0, 1, 2, 3]]), z(jump_comp), z(Xv[:, [8, 9]])]),
    "F5 drop BMI, jumps->comp.": np.hstack([z(Xv[:, [0, 1, 2]]), z(jump_comp), z(Xv[:, [8, 9]])]),
    "F6 drop Age": z(np.delete(Xv, 0, 1)),
    "F7 PCA scores (Kaiser, whitened)": None,
}
kaiser = int((ev > 1).sum())
alts["F7 PCA scores (Kaiser, whitened)"] = PCA(n_components=kaiser, whiten=True).fit_transform(Xs)
print(f"(Kaiser criterion retains {kaiser} components)")
print(f"{'feature set':34s} {'ARI vs base':>11s} {'ARI vs role':>11s} {'max ARI role k2-6':>18s}")
alt_rows = []
for name, A in alts.items():
    lab = ward(A)
    mx = max(ARI(pos, ward(A, k)) for k in range(2, 7))
    alt_rows.append((name, ARI(base, lab), ARI(pos, lab), mx))
    print(f"{name:34s} {ARI(base,lab):11.3f} {ARI(pos,lab):11.3f} {mx:18.3f}")

# ===================================================== 4. ARI permutation test
print("\n" + "=" * 70, "\n4. PERMUTATION TEST: ARI(cluster, coach role)\n" + "=" * 70)
P = 10000
for k in range(2, 7):
    lab = ward(Xs, k)
    obs = ARI(pos, lab)
    null = np.array([ARI(rng.permutation(pos), lab) for _ in range(P)])
    pval = (1 + np.sum(null >= obs)) / (P + 1)
    print(f"   k={k}: ARI={obs:.4f}  null 95th pct {np.percentile(null,95):.4f}  p={pval:.3f}")

# ================================================ 5. Nearest centroid vs. RF
print("\n" + "=" * 70, "\n5. NEAREST CENTROID vs RANDOM FOREST (LOO)\n" + "=" * 70)


def nc_fit(A, y):
    labs = np.unique(y)
    return labs, np.array([A[y == c].mean(0) for c in labs])


def nc_predict(model, a):
    labs, C = model
    return labs[np.argmin(((C - a) ** 2).sum(1))]


# 5a. conditioning group: does a held-out athlete land in its own group when the
#     scaler, centroids / forest are rebuilt WITHOUT it? (labels = base partition)
nc_ok = rf_ok = 0
for sigma in (0.4,):
    for i in range(n):
        m = np.arange(n) != i
        sc = StandardScaler().fit(Xv[m])
        A, a = sc.transform(Xv[m]), sc.transform(Xv[[i]])[0]
        y = base[m]
        if (y == base[i]).sum() == 0:      # singleton cluster removed -> cannot be recovered
            continue
        nc_ok += nc_predict(nc_fit(A, y), a) == base[i]
        idx = rng.integers(0, len(A), 1024)
        Aa = np.vstack([A, A[idx] + rng.normal(0, sigma, (1024, p))])
        ya = np.concatenate([y, y[idx]])
        rf = RandomForestClassifier(random_state=42).fit(Aa, ya)
        rf_ok += rf.predict(a[None])[0] == base[i]
n_eval = n - sum((base == c).sum() == 1 for c in range(K))
print(f"Conditioning group, LOO (n={n_eval}, singleton excluded): "
      f"nearest centroid {nc_ok}/{n_eval}, RF+augmentation(sigma=0.4) {rf_ok}/{n_eval}")
nc_full = np.array([nc_predict(nc_fit(Xs, base), Xs[i]) for i in range(n)])
print(f"Conditioning group, resubstitution: nearest centroid reproduces Ward k=5 on "
      f"{(nc_full==base).sum()}/12 athletes (ARI {ARI(base,nc_full):.3f})")

# 5b. role estimate from physique: nearest role centroid
roles = np.unique(pos)
res_ok = sum(nc_predict(nc_fit(Xs, pos), Xs[i]) == pos[i] for i in range(n))
loo_ok = 0
loo_pred = []
for i in range(n):
    m = np.arange(n) != i
    sc = StandardScaler().fit(Xv[m])
    pr = nc_predict(nc_fit(sc.transform(Xv[m]), pos[m]), sc.transform(Xv[[i]])[0])
    loo_pred.append(pr)
    loo_ok += pr == pos[i]
maj = pd.Series(pos).value_counts().iloc[0]
print(f"Role from physique: majority-class baseline {maj}/12; nearest role centroid "
      f"resubstitution {res_ok}/12, LOO {loo_ok}/12")

# ========================================== 6. Audit of the deployed artifacts
print("\n" + "=" * 70, "\n6. DEPLOYED ARTIFACTS ON THE REAL SQUAD\n" + "=" * 70)
try:
    ld = lambda f: pickle.load(open(os.path.join(MODELS, f), "rb"))
    rp, sp = ld("hierarchical_classifier.pkl"), ld("hierarchical_scaler.pkl")
    rk, sk = ld("kmeans_classifier.pkl"), ld("kmeans_scaler.pkl")
    ROLE = {0: "WINGER", 1: "PIVOT", 2: "GOALKEEPER", 3: "FIXO"}
    COND = {0: "Explosive", 1: "Balanced", 2: "Resistant", 3: "Powerful", 4: "Agile"}
    pr = np.array([ROLE[i] for i in rp.predict(sp.transform(Xv))])
    pc = rk.predict(sk.transform(Xv))
    for name, m, s in [("position", rp, sp), ("condition", rk, sk)]:
        q = m.get_params()
        print(f"{name}: RF n_estimators={q['n_estimators']}, max_depth={q['max_depth']}, "
              f"max_features={q['max_features']}, min_samples_leaf={q['min_samples_leaf']}, "
              f"classes={list(m.classes_)}, training rows={int(m.estimators_[0].tree_.weighted_n_node_samples[0])}, "
              f"scaler fitted on {s.n_samples_seen_} rows")
        print("   importances:", dict(zip(COLS, m.feature_importances_.round(3))))
    print(f"Condition model vs Ward k=5: ARI = {ARI(base, pc):.3f}; mapping:",
          {f"C{c}": COND[int(pd.Series(pc[base == c]).mode()[0])] for c in range(K)})
    print(f"Position model vs coach: {(pr == pos).sum()}/12;",
          "disagreements:", [(pid[i], pos[i], pr[i]) for i in range(n) if pr[i] != pos[i]])
except FileNotFoundError as e:
    print("deployed artifacts not found:", e)
