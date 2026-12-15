"""Refit the inference artifacts of IntelliFutsal on a squad's own measurements.

One command turns a squad export into the two JSON artifacts loaded by the
Flask service at start-up:

    python3 fitting/fit_centroids.py squad.csv --out static/models

  * condition_centroids.json -- the squad is standardized with its own mean and
    standard deviation, partitioned by Ward agglomerative clustering (k=5), and
    every new athlete is assigned to the nearest group centroid. The five groups
    receive the names of the knowledge layer (Explosive, Balanced, Resistant,
    Powerful, Agile) by optimal one-to-one matching (Hungarian algorithm) of
    their standardized centroids to the reference profiles stored in
    static/models/reference_profiles.json.
  * position_centroids.json -- if the export carries the coach-assigned role,
    one centroid per role in the same standardized space; the service reports
    the role whose physique the athlete most resembles, i.e., a physique--role
    divergence indicator, never a positional decision.

No synthetic data are generated at any step. The input may use either the
column names of analysis/USBFutsal.csv (AGE;WEIGHT;...;POSITION) or the API
field names (age, weight, height, bmi, highJump, ...).

To rebuild the reference profiles from a squad whose groups have been named
by the coaching staff, use --write-reference with --naming (see --help).
"""
import argparse
import datetime as dt
import importlib.util
import json
import os

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import AgglomerativeClustering

HERE = os.path.dirname(os.path.abspath(__file__))

# Load the knowledge-layer constants straight from the domain module, without
# importing the Flask application package (fitting runs offline, no web stack).
_spec = importlib.util.spec_from_file_location(
    "intellifutsal_constants", os.path.join(os.path.dirname(HERE), "app", "domain", "constants.py"))
_constants = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_constants)
FEATURES, PhysicalCondition, PlayerPosition = (
    _constants.FEATURES, _constants.PhysicalCondition, _constants.PlayerPosition)

CSV_TO_API = {
    "AGE": "age", "WEIGHT": "weight", "HEIGHT": "height", "BMI": "bmi",
    "HIGH_JUMP": "highJump", "RIGHT_UNIPODAL_JUMP": "rightUnipodalJump",
    "LEFT_UNIPODAL_JUMP": "leftUnipodalJump", "BIPODAL_JUMP": "bipodalJump",
    "30_MTS_TIME": "thirtyMetersTime", "1000_MTS_TIME": "thousandMetersTime",
    "POSITION": "position",
}
DEFAULT_REFERENCE = os.path.join(os.path.dirname(HERE), "static", "models", "reference_profiles.json")
K = len(PhysicalCondition)


def read_squad(path: str) -> pd.DataFrame:
    """Read a squad export; tolerates the ';'-separated file with a leading blank row."""
    for header in (0, 1):
        df = pd.read_csv(path, sep=None, engine="python", header=header, encoding="utf-8-sig")
        df = df.rename(columns={c: CSV_TO_API.get(str(c).strip(), str(c).strip()) for c in df.columns})
        if all(f in df.columns for f in FEATURES):
            break
    else:
        raise SystemExit(f"{path}: no se encontraron las 10 variables {FEATURES}")
    df = df.dropna(subset=FEATURES)
    if len(df) < K + 1:
        raise SystemExit(f"Se necesitan al menos {K + 1} atletas con registro completo; hay {len(df)}")
    return df.reset_index(drop=True)


def standardize(X: np.ndarray):
    mean = X.mean(axis=0)
    scale = X.std(axis=0, ddof=0)
    scale[scale == 0] = 1.0
    return mean, scale, (X - mean) / scale


def ward_groups(Z: np.ndarray, k: int = K) -> np.ndarray:
    return AgglomerativeClustering(n_clusters=k, linkage="ward").fit_predict(Z)


def name_groups(centroids: np.ndarray, reference: dict):
    """Hungarian matching of group centroids to the reference condition profiles."""
    ref_ids = [int(c) for c in reference["classes"]]
    ref = np.asarray(reference["centroids"], dtype=float)
    cost = ((centroids[:, None, :] - ref[None, :, :]) ** 2).sum(axis=2)
    rows, cols = linear_sum_assignment(cost)
    mapping = {int(r): ref_ids[int(c)] for r, c in zip(rows, cols)}
    return mapping, float(cost[rows, cols].sum())


def artifact(task, mean, scale, classes, centroids, metadata):
    return {
        "kind": "nearest_centroid",
        "task": task,
        "features": list(FEATURES),
        "scaler": {"mean": [float(v) for v in mean], "scale": [float(v) for v in scale]},
        "classes": [int(c) for c in classes],
        "centroids": [[float(v) for v in row] for row in centroids],
        "metadata": metadata,
    }


def fit(df: pd.DataFrame, reference: dict = None, naming: dict = None, source: str = ""):
    X = df[FEATURES].to_numpy(dtype=float)
    mean, scale, Z = standardize(X)
    groups = ward_groups(Z)
    centroids = np.vstack([Z[groups == g].mean(axis=0) for g in range(K)])

    if naming is not None:
        mapping, cost = {int(g): int(c) for g, c in naming.items()}, 0.0
    else:
        mapping, cost = name_groups(centroids, reference)

    order = sorted(range(K), key=lambda g: mapping[g])
    stamp = {
        "fitted_on": dt.date.today().isoformat(),
        "source": os.path.basename(source),
        "n_athletes": int(len(df)),
        "standardization": "z-score with the squad mean and population standard deviation",
        "synthetic_data": "none",
    }
    profiles = {}
    for g in order:
        m = groups == g
        profiles[PhysicalCondition(mapping[g]).name] = {
            "n": int(m.sum()),
            "mean_raw": {f: round(float(v), 3) for f, v in zip(FEATURES, X[m].mean(axis=0))},
        }
    cond = artifact(
        "physical_condition", mean, scale, [mapping[g] for g in order], centroids[order],
        dict(stamp, grouping="Ward agglomerative clustering, Euclidean distance, k=5",
             naming="Hungarian matching to reference_profiles.json" if naming is None
             else "explicit naming supplied with --naming",
             naming_cost=round(cost, 4), group_profiles=profiles))

    pos = None
    if "position" in df.columns and df["position"].notna().all():
        roles = df["position"].str.strip().str.upper().map(lambda r: PlayerPosition[r].value).to_numpy()
        present = sorted(set(int(r) for r in roles))
        rc = np.vstack([Z[roles == r].mean(axis=0) for r in present])
        pos = artifact(
            "position", mean, scale, present, rc,
            dict(stamp, grouping="centroid of the athletes assigned to each role by the coaching staff",
                 roles={PlayerPosition(r).name: int((roles == r).sum()) for r in present},
                 use="physique-role divergence indicator; not a positional decision"))
    return cond, pos, groups, mapping


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", help="squad export (10 variables, optional POSITION column)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "static", "models"))
    ap.add_argument("--reference", default=DEFAULT_REFERENCE)
    ap.add_argument("--write-reference", action="store_true",
                    help="also store this squad's condition centroids as the reference profiles")
    ap.add_argument("--naming", default=None,
                    help="explicit naming of the Ward groups, e.g. '0:RESISTANT,1:AGILE,...'")
    a = ap.parse_args(argv)

    df = read_squad(a.csv)
    naming = None
    if a.naming:
        naming = {int(g): PhysicalCondition[n.strip().upper()].value
                  for g, n in (item.split(":") for item in a.naming.split(","))}
        if sorted(naming) != list(range(K)) or len(set(naming.values())) != K:
            raise SystemExit("--naming debe asignar las 5 condiciones a los grupos 0..4")
    reference = None
    if naming is None:
        with open(a.reference, encoding="utf-8") as fh:
            reference = json.load(fh)

    cond, pos, groups, mapping = fit(df, reference, naming, a.csv)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "condition_centroids.json"), "w", encoding="utf-8") as fh:
        json.dump(cond, fh, indent=2, ensure_ascii=False)
    if pos is not None:
        with open(os.path.join(a.out, "position_centroids.json"), "w", encoding="utf-8") as fh:
            json.dump(pos, fh, indent=2, ensure_ascii=False)
    if a.write_reference:
        ref = {k: cond[k] for k in ("kind", "features", "classes", "centroids")}
        ref["task"] = "reference_profiles"
        ref["metadata"] = {"description": "standardized centroids that define the five knowledge-layer "
                                          "conditions; new squads inherit the names by optimal matching",
                           "source": cond["metadata"]["source"], "n_athletes": cond["metadata"]["n_athletes"]}
        with open(a.reference, "w", encoding="utf-8") as fh:
            json.dump(ref, fh, indent=2, ensure_ascii=False)

    ids = df.get("FULL_NAME", df.get("PLAYER_ID", pd.Series(range(1, len(df) + 1)))).astype(str)
    print(f"{len(df)} athletes, {K} groups (naming cost {cond['metadata']['naming_cost']}):")
    for g in sorted(mapping, key=mapping.get):
        print(f"  {PhysicalCondition(mapping[g]).name:10s} <- " + ", ".join(ids[groups == g]))
    print(f"wrote {a.out}/condition_centroids.json" + (" and position_centroids.json" if pos else ""))


if __name__ == "__main__":
    main()
