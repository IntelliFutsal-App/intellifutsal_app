"""Nearest-centroid adapter for the ModelInterface port.

A centroid artifact is a small JSON document produced offline by
``fitting/fit_centroids.py`` from the measurements of one squad:

    {
      "kind": "nearest_centroid",
      "task": "physical_condition" | "position",
      "features": [... the 10 FEATURES, in order ...],
      "scaler": {"mean": [...], "scale": [...]},
      "classes": [int, ...],            # PhysicalCondition / PlayerPosition ids
      "centroids": [[...], ...],        # one row per class, standardized space
      "metadata": {...}                 # provenance, never used for prediction
    }

Prediction standardizes the incoming measurements with the squad's own mean
and standard deviation and returns the class whose centroid is closest in
Euclidean distance. The adapter depends only on NumPy and the standard
library: no fitted estimator is unpickled at start-up, and the artifact can
be read, diffed and audited as plain text.
"""
import json
from typing import Any, Dict, List

import numpy as np

from app.domain import FEATURES, ModelInterface
from app.exceptions import ModelLoadError

ARTIFACT_KIND = "nearest_centroid"


class NearestCentroidModelAdapter(ModelInterface):
    """Deterministic nearest-centroid classifier over standardized features."""

    def __init__(self, mean: List[float], scale: List[float],
                 centroids: List[List[float]], classes: List[int],
                 features: List[str] = None, task: str = "",
                 metadata: Dict[str, Any] = None):
        self.features = list(features) if features is not None else list(FEATURES)
        self.mean = np.asarray(mean, dtype=float)
        self.scale = np.asarray(scale, dtype=float)
        self.centroids = np.asarray(centroids, dtype=float)
        self.classes = [int(c) for c in classes]
        self.task = task
        self.metadata = dict(metadata or {})
        self._check()

    # ------------------------------------------------------------------ setup
    def _check(self) -> None:
        p = len(self.features)
        if self.features != list(FEATURES):
            raise ModelLoadError(
                f"El artefacto usa variables {self.features}; se esperaban {list(FEATURES)}")
        if self.mean.shape != (p,) or self.scale.shape != (p,):
            raise ModelLoadError("Dimensiones del escalador inconsistentes con las variables")
        if np.any(self.scale <= 0):
            raise ModelLoadError("El escalador contiene desviaciones no positivas")
        if self.centroids.ndim != 2 or self.centroids.shape[1] != p:
            raise ModelLoadError("Los centroides no tienen la dimensión de las variables")
        if self.centroids.shape[0] != len(self.classes) or len(self.classes) == 0:
            raise ModelLoadError("Número de centroides distinto del número de clases")
        if len(set(self.classes)) != len(self.classes):
            raise ModelLoadError("Clases duplicadas en el artefacto")

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NearestCentroidModelAdapter":
        if data.get("kind") != ARTIFACT_KIND:
            raise ModelLoadError(f"Artefacto de tipo desconocido: {data.get('kind')!r}")
        try:
            return cls(mean=data["scaler"]["mean"], scale=data["scaler"]["scale"],
                       centroids=data["centroids"], classes=data["classes"],
                       features=data.get("features"), task=data.get("task", ""),
                       metadata=data.get("metadata"))
        except KeyError as e:
            raise ModelLoadError(f"Campo requerido ausente en el artefacto: {e}")

    @classmethod
    def from_json(cls, path: str) -> "NearestCentroidModelAdapter":
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return cls.from_dict(json.load(fh))
        except FileNotFoundError:
            raise ModelLoadError(f"Archivo de modelo no encontrado en: {path}")
        except json.JSONDecodeError as e:
            raise ModelLoadError(f"Artefacto JSON inválido en {path}: {e}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": ARTIFACT_KIND,
            "task": self.task,
            "features": self.features,
            "scaler": {"mean": self.mean.tolist(), "scale": self.scale.tolist()},
            "classes": self.classes,
            "centroids": self.centroids.tolist(),
            "metadata": self.metadata,
        }

    # -------------------------------------------------------------- inference
    def standardize(self, features: List[float]) -> np.ndarray:
        return (np.asarray(features, dtype=float) - self.mean) / self.scale

    def distances(self, features: List[float]) -> Dict[int, float]:
        """Euclidean distance, in standardized units, from the input to every centroid."""
        z = self.standardize(features)
        d = np.sqrt(((self.centroids - z) ** 2).sum(axis=1))
        return {c: float(v) for c, v in zip(self.classes, d)}

    def predict(self, features: List[float]) -> int:
        errors = self.validate_features(features)
        if errors:
            raise RuntimeError(f"Error de predicción: {errors}")
        d = self.distances(features)
        return min(d, key=d.get)

    def validate_features(self, features: List[float]) -> Dict[str, str]:
        errors = {}
        if len(features) != len(self.features):
            errors["general"] = (
                f"Se esperaban {len(self.features)} características, "
                f"pero se recibieron {len(features)}")
        elif not np.all(np.isfinite(np.asarray(features, dtype=float))):
            errors["general"] = "Las características deben ser valores numéricos finitos"
        return errors
