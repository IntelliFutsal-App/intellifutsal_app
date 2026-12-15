import os
import sys

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = os.path.join(ROOT, "static", "models")
SQUAD_CSV = os.path.join(os.path.dirname(ROOT), "analysis", "USBFutsal.csv")

# Config reads the environment when the package is imported: point it at the
# nearest-centroid artifacts before anything from `app` is loaded.
os.environ["POSITIONS_MODEL_PATH"] = os.path.join(MODELS, "position_centroids.json")
os.environ["PHYSICAL_CONDITIONS_MODEL_PATH"] = os.path.join(MODELS, "condition_centroids.json")
os.environ["POSITIONS_SCALER_PATH"] = ""
os.environ["PHYSICAL_CONDITIONS_SCALER_PATH"] = ""
os.environ.pop("OPENAI_API_KEY", None)
sys.path.insert(0, ROOT)

API_FIELDS = ["age", "weight", "height", "bmi", "highJump", "rightUnipodalJump",
              "leftUnipodalJump", "bipodalJump", "thirtyMetersTime", "thousandMetersTime"]


@pytest.fixture(scope="session")
def squad():
    """The 12 pseudonymized athletes of the reference squad (P01..P12)."""
    df = pd.read_csv(SQUAD_CSV, sep=";", header=1, encoding="utf-8-sig")
    df.columns = ["PLAYER_ID", "ATHLETE"] + API_FIELDS + ["POSITION"]
    return df


@pytest.fixture(scope="session")
def models_dir():
    return MODELS


@pytest.fixture(scope="session")
def squad_csv():
    return SQUAD_CSV
