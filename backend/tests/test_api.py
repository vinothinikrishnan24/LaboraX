"""API endpoint tests for LaboraX FastAPI backend."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from backend import main as main_module
from backend.database import get_db
from backend.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


def test_health_exact_payload(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "application": "LaboraX"}


def test_health_db_offline_returns_clean_503(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "backend.routers.health.check_db_connection",
        lambda: {
            "connected": False,
            "message": "Database unavailable. Offline mode is active.",
            "version": None,
        },
    )
    resp = client.get("/api/health/db")
    assert resp.status_code == 503
    data = resp.json()
    assert data["application"] == "LaboraX"
    assert data["db_connected"] is False
    assert data["status"] == "unavailable"
    assert "CHANGE_ME_LOCALLY" not in resp.text
    assert "mysql+pymysql" not in resp.text


def test_health_db_online_returns_200(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "backend.routers.health.check_db_connection",
        lambda: {
            "connected": True,
            "message": "Connected to MySQL database successfully.",
            "version": "8.0.40",
        },
    )
    resp = client.get("/api/health/db")
    assert resp.status_code == 200
    assert resp.json()["db_connected"] is True
    assert resp.json()["version"] == "8.0.40"


def test_calculate_molarity_endpoint(client: TestClient) -> None:
    resp = client.post(
        "/api/calculate/molarity",
        json={
            "chemical_name": "Sodium Chloride",
            "molecular_formula": "NaCl",
            "molecular_weight": 58.44,
            "molarity": 0.1,
            "volume": 500,
            "volume_unit": "mL",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["mass_g"] == pytest.approx(2.922, rel=1e-9)
    assert data["mass_mg"] == pytest.approx(2922.0, rel=1e-9)
    assert data["mass_ug"] == pytest.approx(2_922_000.0, rel=1e-9)
    assert len(data["steps"]) == 5


def test_calculate_normality_endpoint(client: TestClient) -> None:
    resp = client.post(
        "/api/calculate/normality",
        json={
            "chemical_name": "Sulfuric Acid",
            "molecular_formula": "H2SO4",
            "molecular_weight": 98.08,
            "normality": 0.5,
            "n_factor": 2,
            "volume": 250,
            "volume_unit": "mL",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["equivalent_weight"] == pytest.approx(49.04, rel=1e-9)
    assert data["mass_g"] == pytest.approx(6.13, rel=1e-9)
    assert data["mass_mg"] == pytest.approx(6130.0, rel=1e-9)
    assert data["mass_ug"] == pytest.approx(6_130_000.0, rel=1e-9)


def test_calculate_mass_and_volume_endpoints(client: TestClient) -> None:
    m_resp = client.post("/api/calculate/mass", json={"value": 250, "unit": "mg"})
    assert m_resp.status_code == 200
    m = m_resp.json()
    assert m["ug"] == pytest.approx(250_000.0, rel=1e-9)
    assert m["mg"] == pytest.approx(250.0, rel=1e-9)
    assert m["g"] == pytest.approx(0.25, rel=1e-9)
    assert m["kg"] == pytest.approx(0.00025, rel=1e-9)

    v_resp = client.post("/api/calculate/volume", json={"value": 50, "unit": "mL"})
    assert v_resp.status_code == 200
    v = v_resp.json()
    assert v["uL"] == pytest.approx(50_000.0, rel=1e-9)
    assert v["mL"] == pytest.approx(50.0, rel=1e-9)
    assert v["L"] == pytest.approx(0.05, rel=1e-9)


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("/api/calculate/molarity", {"molecular_weight": -10, "molarity": 0.1, "volume": 100, "volume_unit": "mL"}),
        ("/api/calculate/molarity", {"molecular_weight": 58.44, "molarity": 0, "volume": 100, "volume_unit": "mL"}),
        ("/api/calculate/molarity", {"molecular_weight": 58.44, "molarity": 0.1, "volume": 100, "volume_unit": "gal"}),
        ("/api/calculate/normality", {"molecular_weight": 98.08, "normality": 0.5, "n_factor": 0, "volume": 250, "volume_unit": "mL"}),
        ("/api/calculate/mass", {"value": -5, "unit": "mg"}),
        ("/api/calculate/mass", {"value": 10, "unit": "lb"}),
        ("/api/calculate/volume", {"value": -1, "unit": "mL"}),
        ("/api/calculate/volume", {"value": 10, "unit": "oz"}),
    ],
)
def test_calculator_validation_422(client: TestClient, path: str, payload: dict) -> None:
    resp = client.post(path, json=payload)
    assert resp.status_code == 422


def test_unknown_api_route_returns_404_json(client: TestClient) -> None:
    resp = client.get("/api/unknown")
    assert resp.status_code == 404
    assert resp.headers["content-type"].startswith("application/json")
    assert "text/html" not in resp.headers["content-type"]


def test_db_routes_offline_return_clean_503() -> None:
    app = create_app()

    class OfflineSession:
        def scalars(self, *_args, **_kwargs):
            raise OperationalError("SELECT 1", {}, Exception("Connection refused"))

        def get(self, *_args, **_kwargs):
            raise OperationalError("SELECT 1", {}, Exception("Connection refused"))

    def override_db():
        yield OfflineSession()

    app.dependency_overrides[get_db] = override_db
    test_client = TestClient(app, raise_server_exceptions=False)

    for path in ("/api/chemicals", "/api/history", "/api/templates", "/api/settings"):
        resp = test_client.get(path)
        assert resp.status_code == 503
        assert resp.json() == {
            "detail": "Database unavailable. Offline mode is active.",
            "db_connected": False,
        }


def test_root_serves_frontend_index(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_index = tmp_path / "index.html"
    fake_index.write_text("<!doctype html><html><title>LaboraX</title></html>", encoding="utf-8")
    monkeypatch.setattr(main_module, "FRONTEND_DIR", tmp_path)

    test_client = TestClient(create_app())
    root_resp = test_client.get("/")
    assert root_resp.status_code == 200
    assert "LaboraX" in root_resp.text

    spa_resp = test_client.get("/calculators")
    assert spa_resp.status_code == 200
    assert "LaboraX" in spa_resp.text

    api_404 = test_client.get("/api/does-not-exist")
    assert api_404.status_code == 404
    assert api_404.headers["content-type"].startswith("application/json")

    traversal = test_client.get("/../backend/config.py")
    assert traversal.status_code in (404, 400)


def test_real_frontend_index_when_present(client: TestClient) -> None:
    index_path = main_module.FRONTEND_DIR / "index.html"
    if not index_path.exists():
        pytest.skip("frontend/index.html not created yet")
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]


@pytest.mark.parametrize(
    ("path", "raw_body"),
    [
        (
            "/api/calculate/molarity",
            '{"molecular_weight": NaN, "molarity": 0.1, "volume": 100, "volume_unit": "mL"}',
        ),
        (
            "/api/calculate/molarity",
            '{"molecular_weight": Infinity, "molarity": 0.1, "volume": 100, "volume_unit": "mL"}',
        ),
        (
            "/api/calculate/molarity",
            '{"molecular_weight": -Infinity, "molarity": 0.1, "volume": 100, "volume_unit": "mL"}',
        ),
        (
            "/api/calculate/normality",
            '{"molecular_weight": 98.08, "normality": Infinity, "n_factor": 2, "volume": 250, "volume_unit": "mL"}',
        ),
        ("/api/calculate/mass", '{"value": NaN, "unit": "mg"}'),
        ("/api/calculate/volume", '{"value": -Infinity, "unit": "mL"}'),
    ],
)
def test_non_finite_json_inputs_return_422(
    client: TestClient, path: str, raw_body: str
) -> None:
    """Regression test for BE-NAN-INF: NaN/Infinity/-Infinity must return 422 JSON, not 500."""
    resp = client.post(path, content=raw_body, headers={"Content-Type": "application/json"})
    assert resp.status_code == 422
    assert resp.headers["content-type"].startswith("application/json")
    body = resp.json()
    assert "detail" in body
    assert isinstance(body["detail"], list)
    assert len(body["detail"]) >= 1


@pytest.mark.parametrize(
    ("origin", "expected_allowed"),
    [
        ("https://laborax-xi.vercel.app", True),
        ("https://laborax-git-main-vinothinikrishnan24.vercel.app", True),
        ("https://laborax-73vbdn5ta-vinothinikrishnan24.vercel.app", True),
        ("https://evil.example.com", False),
        ("https://laborax-evil.vercel.app", False),
        ("http://laborax-xi.vercel.app", False),
    ],
)
def test_cors_allows_only_laborax_vercel_origins(
    client: TestClient, origin: str, expected_allowed: bool
) -> None:
    """Verify strict CORS regex allows LaboraX Vercel HTTPS URLs and blocks others."""
    resp = client.options(
        "/api/calculate/molarity",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    allow_origin = resp.headers.get("access-control-allow-origin")
    if expected_allowed:
        assert resp.status_code == 200
        assert allow_origin == origin
    else:
        assert allow_origin is None
