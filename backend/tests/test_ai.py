"""Tests for LaboraX dual-mode AI Lab Assistant endpoints (/api/ai/*)."""

from __future__ import annotations

import io
import json
import urllib.error

import pytest
from fastapi.testclient import TestClient

from backend.config import get_settings
from backend.main import create_app
from backend.services.ai.rate_limit import reset_rate_limits


@pytest.fixture(autouse=True)
def _clean_limits() -> None:
    reset_rate_limits()
    get_settings.cache_clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_ai_status_never_leaks_key(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-test-key-xyz")
    monkeypatch.setenv("AI_PROVIDER", "auto")
    get_settings.cache_clear()

    resp = client.get("/api/ai/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["mode"] == "gemini"
    assert body["gemini_configured"] is True
    assert "super-secret-test-key-xyz" not in resp.text


def test_ai_parse_molarity_and_normality(client: TestClient) -> None:
    r1 = client.post("/api/ai/parse", json={"query": "Make 250 mL of 0.1 M NaCl"})
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["parsed"] is True
    assert d1["calc_type"] == "molarity"
    assert d1["result"]["mass_g"] == pytest.approx(1.461, rel=1e-6)

    r2 = client.post("/api/ai/parse", json={"query": "Prepare 500 mL 0.5 N H2SO4"})
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["parsed"] is True
    assert d2["calc_type"] == "normality"
    assert d2["result"]["equivalent_weight"] == pytest.approx(49.04, rel=1e-6)
    assert d2["result"]["mass_g"] == pytest.approx(12.26, rel=1e-6)


@pytest.mark.parametrize(
    ("formula", "expected_mw"),
    [
        ("MgSO4·7H2O", 246.47),
        ("(NH4)2SO4", 132.14),
        ("Ca(OH)2", 74.09),
        ("H₂SO₄", 98.08),
    ],
)
def test_ai_estimate_formula(client: TestClient, formula: str, expected_mw: float) -> None:
    resp = client.post("/api/ai/estimate-formula", json={"formula": formula})
    assert resp.status_code == 200
    data = resp.json()
    assert data["molecular_weight"] == pytest.approx(expected_mw, abs=0.06)
    assert len(data["elements"]) >= 2


def test_ai_estimate_invalid_formula_422(client: TestClient) -> None:
    resp = client.post("/api/ai/estimate-formula", json={"formula": "Zz99"})
    assert resp.status_code == 422


def test_ai_explain_protocol_and_insights(client: TestClient) -> None:
    exp = client.post(
        "/api/ai/explain-reagent",
        json={
            "name": "Sulfuric Acid",
            "formula": "H₂SO₄",
            "molecular_weight": 98.08,
            "n_factor": 2,
            "override_n_factor": 1,
        },
    )
    assert exp.status_code == 200
    ej = exp.json()
    assert "diprotic" in ej["stoichiometry_explanation"].lower()
    assert ej["override_warning"] is not None
    assert any("acid" in s.lower() and "water" in s.lower() for s in ej["safety_notes"])

    sop = client.post(
        "/api/ai/protocol",
        json={
            "calc_type": "molarity",
            "chemical_name": "Sodium Chloride",
            "formula_display": "NaCl",
            "inputs": {"volume": 500, "volume_unit": "mL"},
            "result": {"molarity": 0.1, "mass_g": 2.922, "mass_mg": 2922.0, "volume_ml": 500, "volume_l": 0.5},
        },
    )
    assert sop.status_code == 200
    sj = sop.json()
    assert len(sj["glassware"]) >= 3
    assert len(sj["steps"]) >= 5
    assert "2.922 g" in sj["reagents_summary"]

    ins = client.post(
        "/api/ai/insights",
        json={
            "entries": [
                {"calc_type": "molarity", "title": "Strong NaCl", "chemical_name": "NaCl", "inputs_json": {"molarity": 6.0, "volume": 500, "volume_unit": "mL"}, "result_value": 175.32, "result_unit": "g"},
                {"calc_type": "molarity", "title": "Tiny IAA", "chemical_name": "IAA", "inputs_json": {"molarity": 0.0001, "volume": 10, "volume_unit": "mL"}, "result_value": 0.0002, "result_unit": "g"},
            ]
        },
    )
    assert ins.status_code == 200
    ij = ins.json()
    assert ij["total_calculations"] == 2
    assert len(ij["warnings"]) >= 2


def test_ai_rate_limit_429(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_RATE_LIMIT_PER_MIN", "2")
    get_settings.cache_clear()
    assert client.post("/api/ai/estimate-formula", json={"formula": "NaCl"}).status_code == 200
    assert client.post("/api/ai/estimate-formula", json={"formula": "NaCl"}).status_code == 200
    r3 = client.post("/api/ai/estimate-formula", json={"formula": "NaCl"})
    assert r3.status_code == 429
    assert "Retry-After" in r3.headers


def test_ai_chat_gemini_success_and_fallback(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-mock-key")
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    get_settings.cache_clear()

    class _FakeResp:
        def __enter__(self):
            return self
        def __exit__(self, *_a):
            return False
        def read(self):
            return json.dumps({"candidates": [{"content": {"parts": [{"text": "Use C1V1=C2V2."}]}}]}).encode("utf-8")

    monkeypatch.setattr("urllib.request.urlopen", lambda *_a, **_kw: _FakeResp())
    ok = client.post("/api/ai/chat", json={"message": "Explain dilutions please"})
    assert ok.status_code == 200
    assert ok.json()["mode"] == "gemini"
    assert "C1V1" in ok.json()["reply"]

    def _fail(*_a, **_kw):
        raise urllib.error.URLError("timeout")

    monkeypatch.setattr("urllib.request.urlopen", _fail)
    fb = client.post("/api/ai/chat", json={"message": "Explain dilutions please"})
    assert fb.status_code == 200
    assert fb.json()["mode"] == "demo"
    assert fb.json()["fallback_used"] is True
