"""Tests of the nearest-centroid inference path (no database, no network)."""
import json
import os
import pickle

import numpy as np
import pytest
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import adjusted_rand_score
from sklearn.preprocessing import StandardScaler

from app.domain import FEATURES, ModelInterface, PhysicalCondition, PlayerPosition
from app.exceptions import ModelLoadError
from app.infrastructure import NearestCentroidModelAdapter, load_model_adapter

from conftest import API_FIELDS


def X_of(squad):
    return squad[API_FIELDS].to_numpy(dtype=float)


@pytest.fixture(scope="module")
def condition(models_dir):
    return load_model_adapter(os.path.join(models_dir, "condition_centroids.json"))


@pytest.fixture(scope="module")
def position(models_dir):
    return load_model_adapter(os.path.join(models_dir, "position_centroids.json"))


def test_adapters_implement_the_port(condition, position):
    assert isinstance(condition, ModelInterface)
    assert isinstance(position, ModelInterface)
    assert condition.features == FEATURES == API_FIELDS


def test_condition_model_reproduces_ward_partition(condition, squad):
    X = X_of(squad)
    ward = AgglomerativeClustering(n_clusters=5, linkage="ward").fit_predict(
        StandardScaler().fit_transform(X))
    pred = np.array([condition.predict(list(x)) for x in X])
    assert adjusted_rand_score(ward, pred) == pytest.approx(1.0)


def test_condition_names_on_reference_squad(condition, squad):
    expected = {
        "P10": "EXPLOSIVE", "P12": "EXPLOSIVE",
        "P01": "BALANCED", "P06": "BALANCED", "P07": "BALANCED",
        "P02": "RESISTANT", "P05": "RESISTANT",
        "P11": "POWERFUL",
        "P03": "AGILE", "P04": "AGILE", "P08": "AGILE", "P09": "AGILE",
    }
    got = {a: PhysicalCondition(condition.predict(list(x))).name
           for a, x in zip(squad.ATHLETE, X_of(squad))}
    assert got == expected


def test_condition_model_agrees_with_legacy_random_forest(condition, squad, models_dir):
    """The centroid adapter returns exactly what platform v1 (RF + augmentation) returned."""
    with open(os.path.join(models_dir, "legacy_v1", "kmeans_classifier.pkl"), "rb") as fh:
        rf = pickle.load(fh)
    with open(os.path.join(models_dir, "legacy_v1", "kmeans_scaler.pkl"), "rb") as fh:
        scaler = pickle.load(fh)
    X = X_of(squad)
    legacy = rf.predict(scaler.transform(X))
    new = np.array([condition.predict(list(x)) for x in X])
    assert (legacy == new).all()


def test_position_indicator_on_reference_squad(position, squad):
    pred = [PlayerPosition(position.predict(list(x))).name for x in X_of(squad)]
    disagreements = {a: (c, p) for a, c, p in zip(squad.ATHLETE, squad.POSITION, pred) if c != p}
    assert disagreements == {"P07": ("WINGER", "PIVOT"), "P09": ("GOALKEEPER", "WINGER")}


def test_prediction_is_deterministic_and_matches_distances(condition, squad):
    x = list(X_of(squad)[10])
    d = condition.distances(x)
    assert condition.predict(x) == min(d, key=d.get)
    assert condition.predict(x) == condition.predict(x)


def test_round_trip(condition):
    clone = NearestCentroidModelAdapter.from_dict(json.loads(json.dumps(condition.to_dict())))
    assert clone.classes == condition.classes
    np.testing.assert_allclose(clone.centroids, condition.centroids)


@pytest.mark.parametrize("bad", [
    {"kind": "random_forest"},
    {"kind": "nearest_centroid", "scaler": {"mean": [0] * 10, "scale": [1] * 10}},
])
def test_malformed_artifacts_are_rejected(bad):
    with pytest.raises(ModelLoadError):
        NearestCentroidModelAdapter.from_dict(bad)


def test_non_positive_scale_is_rejected(condition):
    data = condition.to_dict()
    data["scaler"]["scale"][3] = 0.0
    with pytest.raises(ModelLoadError):
        NearestCentroidModelAdapter.from_dict(data)


def test_wrong_number_of_features(condition):
    assert condition.validate_features([1.0] * 9)
    with pytest.raises(RuntimeError):
        condition.predict([1.0] * 9)
