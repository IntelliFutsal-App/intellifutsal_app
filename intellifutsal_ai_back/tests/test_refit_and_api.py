"""Per-squad refitting and the HTTP boundary of the inference service."""
import importlib.util
import os

import numpy as np
import pytest

from app.domain import PhysicalCondition

from conftest import API_FIELDS, ROOT

_spec = importlib.util.spec_from_file_location("fit_centroids", os.path.join(ROOT, "fitting", "fit_centroids.py"))
fit_centroids = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fit_centroids)


def test_refit_is_invariant_to_row_order(squad_csv, models_dir, tmp_path):
    df = fit_centroids.read_squad(squad_csv)
    ref = fit_centroids.json.load(open(os.path.join(models_dir, "reference_profiles.json")))
    _, _, g1, m1 = fit_centroids.fit(df, ref)
    perm = np.random.default_rng(0).permutation(len(df))
    _, _, g2, m2 = fit_centroids.fit(df.iloc[perm].reset_index(drop=True), ref)
    names1 = [m1[g] for g in g1]
    names2 = np.empty(len(df), dtype=int)
    names2[perm] = [m2[g] for g in g2]
    assert names1 == list(names2)


def test_refit_on_another_squad_names_all_five_conditions(squad_csv, models_dir, tmp_path):
    """A different roster (here: the reference squad shifted and rescaled) still
    receives the five knowledge-layer conditions, one per group."""
    df = fit_centroids.read_squad(squad_csv)
    other = df.copy()
    other["weight"] = other["weight"] * 1.05 + 2.0
    other["thousandMetersTime"] = other["thousandMetersTime"] - 15.0
    out = tmp_path / "models"
    fit_centroids.main([str(squad_csv), "--out", str(out)])
    other_csv = tmp_path / "other.csv"
    other.rename(columns={"position": "POSITION"}).to_csv(other_csv, sep=";", index=False)
    fit_centroids.main([str(other_csv), "--out", str(out),
                        "--reference", os.path.join(models_dir, "reference_profiles.json")])
    art = fit_centroids.json.load(open(out / "condition_centroids.json"))
    assert sorted(art["classes"]) == [c.value for c in PhysicalCondition]
    assert art["metadata"]["synthetic_data"] == "none"


@pytest.fixture(scope="module")
def client():
    from app import create_app
    app = create_app(testing=True)
    return app.test_client()


def payload(squad, athlete):
    row = squad[squad.ATHLETE == athlete].iloc[0]
    return {f: float(row[f]) for f in API_FIELDS}


def test_predict_physical_endpoint(client, squad):
    r = client.post("/api/predict-physical", json=payload(squad, "P11"))
    assert r.status_code == 200
    body = r.get_json()
    assert body["clusterId"] == PhysicalCondition.POWERFUL.value
    assert body["trainingRecommendations"]


def test_predict_position_endpoint(client, squad):
    r = client.post("/api/predict-position", json=payload(squad, "P09"))
    assert r.status_code == 200
    assert "Ala" in r.get_json()["clusterName"]          # light goalkeeper flagged as winger-like


def test_missing_field_is_rejected(client, squad):
    body = payload(squad, "P01")
    body.pop("bmi")
    r = client.post("/api/predict-physical", json=body)
    assert r.status_code == 400


def test_analyze_without_llm_falls_back_to_rules(client, squad):
    """With no API key the narrative layer returns the deterministic rules."""
    from app.domain import PHYSICAL_CONDITION_CHARACTERISTICS
    r = client.post("/api/analyze", json=payload(squad, "P11"))
    assert r.status_code == 200
    body = r.get_json()
    assert body["success"] is True
    assert body["narrativeSource"] == "rules"
    powerful = PHYSICAL_CONDITION_CHARACTERISTICS[PhysicalCondition.POWERFUL.value]
    assert body["strengths"] == powerful["strengths"]
    assert body["weaknesses"] == powerful["development_areas"]
    assert body["trainingRecommendations"]
    assert "traceback" not in body


def test_analyze_llm_failure_does_not_leak_internals(client, squad, monkeypatch):
    """An LLM error degrades to rules and never exposes a stack trace."""
    import openai
    from app.core import Config

    def boom(*args, **kwargs):
        raise RuntimeError("Incorrect API key provided: sk-secret")

    monkeypatch.setattr(Config, "OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(openai.ChatCompletion, "create", boom)
    r = client.post("/api/analyze", json=payload(squad, "P02"))
    assert r.status_code == 200
    body = r.get_json()
    assert body["success"] is True and body["narrativeSource"] == "rules"
    assert body["reason"] == "llm_unavailable"
    text = r.get_data(as_text=True)
    assert "traceback" not in body and "sk-secret" not in text and "sk-test" not in text


def test_team_prompt_never_contains_athlete_names(monkeypatch):
    """The team narrative sends aliases to the LLM and restores names locally."""
    import openai
    from app.core import Config
    from app.services.openai_service import OpenAIService

    sent = {}

    class Msg:
        content = ("ANÁLISIS GENERAL:\nJugador 01 lidera la presión.\n\nPUNTOS FUERTES:\n- Jugador 02 en duelos\n\n"
                   "ÁREAS DE MEJORA:\n- Resistencia\n\nRECOMENDACIONES TÁCTICAS:\n- Presión alta\n\n"
                   "SUGERENCIAS DE ENTRENAMIENTOS:\n- Intervalos\n\nAJUSTES EN LA ALINEACIÓN:\n- Jugador 01 como cierre\n")

    class Choice:
        message = Msg()

    class Resp:
        choices = [Choice()]

    def fake_create(**kwargs):
        sent["prompt"] = kwargs["messages"][1]["content"]
        return Resp()

    monkeypatch.setattr(Config, "OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(openai.ChatCompletion, "create", fake_create)
    team = {"teamName": "Equipo", "playerCount": 2, "positions": ["Ala", "Pívot"],
            "physicalConditions": ["Ágil", "Poderoso"],
            "playerProfiles": [{"name": "Nombre Real Uno", "position": "Ala", "physical": "Ágil"},
                               {"name": "Nombre Real Dos", "position": "Pívot", "physical": "Poderoso"}]}
    out = OpenAIService().analyze_team(team)
    assert "Nombre Real" not in sent["prompt"] and "Jugador 01" in sent["prompt"]
    assert out["narrativeSource"] == "llm"
    assert "Nombre Real Uno lidera" in out["generalAnalysis"]
    assert out["teamStrengths"] == ["Nombre Real Dos en duelos"]


def test_prescriptions_follow_the_coach_assigned_role(client, squad):
    """P09 is a goalkeeper whose physique resembles the wingers: the estimate
    flags the divergence, but the position-specific prescriptions remain those
    of a goalkeeper because the coach's role is supplied."""
    from app.domain import POSITION_PHYSICAL_RECOMMENDATIONS, PlayerPosition
    body = dict(payload(squad, "P09"), position="GOALKEEPER")
    r = client.post("/api/full-recommendations", json=body)
    assert r.status_code == 200
    out = r.get_json()
    assert out["position"]["clusterId"] == PlayerPosition.WINGER.value          # estimate
    assert out["prescriptionRole"]["source"] == "coach"
    assert out["prescriptionRole"]["clusterId"] == PlayerPosition.GOALKEEPER.value
    assert out["roleDivergence"] is True
    gk = POSITION_PHYSICAL_RECOMMENDATIONS[PlayerPosition.GOALKEEPER.value]
    assert out["specificRecommendations"] == gk[out["physicalCondition"]["clusterId"]]

    r = client.post("/api/analyze", json=body)
    assert r.status_code == 200
    out = r.get_json()
    assert out["prescriptionRole"]["source"] == "coach" and out["roleDivergence"] is True
    assert out["positionCategory"] == PlayerPosition.WINGER.value


def test_without_a_role_the_estimate_is_used_and_labelled(client, squad):
    r = client.post("/api/full-recommendations", json=payload(squad, "P11"))
    assert r.status_code == 200
    out = r.get_json()
    assert out["prescriptionRole"]["source"] == "estimate"
    assert out["roleDivergence"] is False


def test_unknown_role_is_rejected(client, squad):
    r = client.post("/api/full-recommendations", json=dict(payload(squad, "P01"), position="LIBERO"))
    assert r.status_code == 400
