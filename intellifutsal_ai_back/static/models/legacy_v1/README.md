# Legacy inference artifacts (platform v1)

These pickled scikit-learn models were served by platform v1 and produced the
results of the originally submitted manuscript. They are kept only for
traceability; the service now loads the nearest-centroid artifacts in the
parent folder (`condition_centroids.json`, `position_centroids.json`).

| File | Content |
|---|---|
| `kmeans_classifier.pkl` / `kmeans_scaler.pkl` | Random Forest (100 trees, scikit-learn defaults, `random_state=42`) trained on 621 rows (60 % split of 12 real + 1024 synthetic records; Gaussian noise, sigma = 0.4 in standardized units) to reproduce a K-Means (k=5) partition of the 2-D PCA projection of the augmented set. On the 12 real athletes it returns exactly the Ward k=5 groups (`tests/test_centroid_models.py`). |
| `hierarchical_classifier.pkl` / `hierarchical_scaler.pkl` | Random Forest (same hyperparameters) trained on 5421 rows (60 % split of 12 real + 9024 synthetic records; Gaussian noise, sigma = 0.5 in raw units, added before standardization) to reproduce a Ward k=4 partition of the augmented set, whose cluster indices were read as roles (0 Winger, 1 Pivot, 2 Goalkeeper, 3 Fixo). Because sigma = 0.5 exceeds the between-player spread of height, jumps and 30-m time, the forest relied almost only on age, body mass, BMI and 1000-m time. |

To serve them again, set the `*_MODEL_PATH` and `*_SCALER_PATH` variables to these files.
