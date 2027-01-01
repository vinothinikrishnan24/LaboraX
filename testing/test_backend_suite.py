"""LaboraX comprehensive backend API & hygiene pytest suite.

Reads shared vectors from testing/test_vectors.json and writes layer_backend.json.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TESTING_DIR = Path(__file__).resolve().parent
VECTORS_PATH = TESTING_DIR / "test_vectors.json"
DEFAULT_REPORT_DIR = TESTING_DIR / "reports"
SEED_CHEMICALS_PATH = PROJECT_ROOT / "database" / "seed_chemicals.json"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.exc import OperationalError

from backend.config import get_settings  # noqa: E402
from backend.database import get_db  # noqa: E402
from backend.main import create_app  # noqa: E402


def _has_secret_leak(text: str, check_password: bool = False) -> bool:
    markers = ["CHANGE_ME_LOCALLY", "DB_PASSWORD", "mysql+pymysql", "Traceback"]
    if check_password:
        pwd = get_settings().db_password
        if pwd and len(pwd) >= 4:
            markers.append(pwd)
    return any(m in text for m in markers)

_CASES: list[dict[str, Any]] = []
_SUITE_START = 0.0


def _report_dir() -> Path:
    env_dir = os.getenv("LABORAX_REPORT_DIR")
    target = Path(env_dir) if env_dir else DEFAULT_REPORT_DIR
    target.mkdir(parents=True, exist_ok=True)
    return target


def _write_layer_report(layer: str, duration_s: float, cases: list[dict[str, Any]]) -> Path:
    out_path = _report_dir() / f"layer_{layer}.json"
    out_path.write_text(
        json.dumps({"layer": layer, "duration_s": round(duration_s, 3), "cases": cases}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return out_path


def _load_vectors() -> dict[str, Any]:
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


def _record(
    case_id: str,
    feature: str,
    inp: Any,
    expected: Any,
    actual: Any,
    passed: bool,
    notes: str = "",
) -> None:
    _CASES.append(
        {
            "id": case_id,
            "layer": "backend",
            "feature": feature,
            "input": inp if isinstance(inp, str) else json.dumps(inp, ensure_ascii=False),
            "expected": expected if isinstance(expected, str) else json.dumps(expected, ensure_ascii=False),
            "actual": actual if isinstance(actual, str) else json.dumps(actual, ensure_ascii=False),
            "status": "PASS" if passed else "FAIL",
            "notes": notes,
        }
    )


def _approx(actual: float, expected: float, rel_tol: float = 1e-6, abs_tol: float = 1e-9) -> bool:
    return math.isclose(float(actual), float(expected), rel_tol=rel_tol, abs_tol=abs_tol)


@pytest.fixture(scope="module", autouse=True)
def _report_lifecycle():
    global _SUITE_START
    _CASES.clear()
    _SUITE_START = time.monotonic()
    yield
    _write_layer_report("backend", time.monotonic() - _SUITE_START, _CASES)


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(create_app(), raise_server_exceptions=False)


def test_smoke_vectors(client: TestClient) -> None:
    # SMK-01
    r1 = client.get("/api/health")
    exp1 = {"status": "ok", "application": "LaboraX"}
    ok1 = r1.status_code == 200 and r1.json() == exp1
    _record("SMK-01", "Health Endpoint", "GET /api/health", f"200 {exp1}", f"{r1.status_code} {r1.json()}", ok1)
    assert ok1

    # SMK-02
    r2 = client.get("/api/health/db")
    b2 = r2.json()
    leaked2 = _has_secret_leak(r2.text, check_password=True)
    if r2.status_code == 200:
        ver2 = str(b2.get("version") or "")
        ok2 = (
            b2.get("db_connected") is True
            and b2.get("application") == "LaboraX"
            and ver2.startswith("8.")
            and not leaked2
        )
        notes2 = f"MySQL live (version={ver2})" if not leaked2 else "Secret/DSN leaked"
    else:
        ok2 = r2.status_code == 503 and b2.get("db_connected") is False and not leaked2
        notes2 = "Offline 503 JSON verified" if not leaked2 else "Secret/DSN leaked"
    _record(
        "SMK-02", "DB Health Check", "GET /api/health/db",
        "200 db_connected=true (MySQL 8.x) or 503 db_connected=false (no secrets)",
        f"{r2.status_code} {b2}", ok2, notes2,
    )
    assert ok2

    # SMK-03
    r3 = client.get("/api/unknown-route")
    ct3 = r3.headers.get("content-type", "")
    ok3 = r3.status_code == 404 and "application/json" in ct3 and "text/html" not in ct3
    _record("SMK-03", "Unknown API 404 Guard", "GET /api/unknown-route", "404 application/json", f"{r3.status_code} {ct3}", ok3)
    assert ok3

    # SMK-04: Static MIME types + zero LabMate
    checks = [
        ("/", "text/html"),
        ("/css/style.css", "text/css"),
        ("/css/responsive.css", "text/css"),
        ("/js/app.js", "javascript"),
        ("/assets/data/chemicals.json", "application/json"),
    ]
    bad: list[str] = []
    seen: list[str] = []
    for path, mime_sub in checks:
        resp = client.get(path)
        ct = resp.headers.get("content-type", "")
        seen.append(f"{path}:{resp.status_code}:{ct.split(';')[0]}")
        if resp.status_code != 200 or mime_sub not in ct.lower() or "labmate" in resp.text.lower():
            bad.append(f"{path}({resp.status_code},{ct})")
    ok4 = len(bad) == 0
    _record("SMK-04", "Static Assets & MIME Types", [p for p, _ in checks], "200 + expected MIME + 0 LabMate", seen, ok4, "; ".join(bad))
    assert ok4

    # SMK-05: Live DB routes return 200 (36 chemicals) OR clean 503 JSON offline, never 500 or secret leaks
    db_routes = ["/api/chemicals", "/api/history", "/api/templates", "/api/settings"]
    bad5: list[str] = []
    actual5: dict[str, Any] = {}
    for path in db_routes:
        resp = client.get(path)
        ct = resp.headers.get("content-type", "")
        leaked = _has_secret_leak(resp.text, check_password=(resp.status_code != 200))
        if resp.status_code == 200:
            body = resp.json() if "application/json" in ct else None
            if path == "/api/chemicals":
                count = len(body) if isinstance(body, list) else -1
                actual5[path] = f"200(count={count})"
                if count != 36:
                    bad5.append(f"{path}: expected 36 chemicals, got {count}")
            elif isinstance(body, list):
                actual5[path] = f"200(count={len(body)})"
            else:
                actual5[path] = "200(obj)"
            if leaked or "application/json" not in ct:
                bad5.append(f"{path}: bad 200")
        elif resp.status_code == 503:
            actual5[path] = 503
            body = resp.json() if "application/json" in ct else {}
            if body.get("db_connected") is not False or leaked:
                bad5.append(f"{path}: bad 503")
        else:
            actual5[path] = resp.status_code
            bad5.append(f"{path}: unexpected HTTP {resp.status_code}")
    ok5 = len(bad5) == 0
    _record("SMK-05", "DB Routes Live/Offline Contract", db_routes, "200 (36 chemicals when live) or 503 JSON (no secrets/500)", actual5, ok5, "; ".join(bad5))
    assert ok5


def test_offline_503_fallback_mocked() -> None:
    """Keep offline 503 fallback verified even when live MySQL is running."""
    offline_app = create_app()

    class OfflineSession:
        def scalars(self, *_args: Any, **_kwargs: Any) -> Any:
            raise OperationalError("SELECT 1", {}, Exception("Connection refused"))

        def get(self, *_args: Any, **_kwargs: Any) -> Any:
            raise OperationalError("SELECT 1", {}, Exception("Connection refused"))

    def override_db():
        yield OfflineSession()

    offline_app.dependency_overrides[get_db] = override_db
    offline_client = TestClient(offline_app, raise_server_exceptions=False)

    expected = {"detail": "Database unavailable. Offline mode is active.", "db_connected": False}
    routes = ["/api/chemicals", "/api/history", "/api/templates", "/api/settings"]
    results: dict[str, Any] = {}
    bad: list[str] = []
    for path in routes:
        resp = offline_client.get(path)
        body = resp.json() if "application/json" in resp.headers.get("content-type", "") else {}
        results[path] = resp.status_code
        if resp.status_code != 503 or body != expected or _has_secret_leak(resp.text, check_password=True):
            bad.append(f"{path}:{resp.status_code}")
    ok = len(bad) == 0
    _record(
        "BE-OFFLINE-503",
        "Mocked Offline 503 Fallback",
        routes,
        "All return HTTP 503 with exact offline JSON (zero secrets)",
        results,
        ok,
        "Verified via mocked OperationalError so offline fallback stays tested while MySQL is live." if ok else "; ".join(bad),
    )
    assert ok, f"Offline 503 fallback check failed: {bad}"


def test_molarity_vectors(client: TestClient) -> None:
    vectors = _load_vectors()["molarity"]
    for vec in vectors:
        cid = vec["id"]
        feature = vec.get("feature", "Molarity Calculator")
        if vec.get("valid", True):
            inp, exp = vec["input"], vec["expected"]
            resp = client.post("/api/calculate/molarity", json=inp)
            data = resp.json() if resp.status_code == 200 else {}
            checks = {
                "status": resp.status_code == 200,
                "mass_g": _approx(data.get("mass_g", -1), exp["mass_g"]),
                "mass_mg": _approx(data.get("mass_mg", -1), exp["mass_mg"]),
                "volume_ml": _approx(data.get("volume_ml", -1), exp["volume_ml"]),
                "volume_l": _approx(data.get("volume_l", -1), exp["volume_l"]),
                "step_count": len(data.get("steps", [])) == exp.get("step_count", 5),
            }
            if "mass_ug" in exp:
                checks["mass_ug"] = _approx(data.get("mass_ug", -1), exp["mass_ug"])
            ok = all(checks.values())
            _record(
                cid, feature, inp, exp,
                {
                    "status": resp.status_code,
                    "mass_g": data.get("mass_g"),
                    "mass_mg": data.get("mass_mg"),
                    "mass_ug": data.get("mass_ug"),
                    "volume_ml": data.get("volume_ml"),
                    "volume_l": data.get("volume_l"),
                    "step_count": len(data.get("steps", [])),
                },
                ok,
                f"failed={ [k for k, v in checks.items() if not v] }" if not ok else "",
            )
            assert ok, f"{cid} failed: {checks} actual={data}"
        else:
            invalid_cases = vec.get("input", {}).get("invalid_cases", vec.get("input", {}).get("cases", []))
            if not invalid_cases and isinstance(vec.get("input"), list):
                invalid_cases = vec["input"]
            results = []
            for case_item in invalid_cases:
                payload = {k: v for k, v in case_item.items() if k != "label"}
                resp = client.post("/api/calculate/molarity", json=payload)
                results.append((case_item.get("label", payload), resp.status_code))
            ok = len(results) > 0 and all(code == 422 for _, code in results)
            _record(cid, feature, invalid_cases, "All return HTTP 422", [{"case": lbl, "status": c} for lbl, c in results], ok)
            assert ok, f"{cid} failed: {results}"


def test_normality_vectors(client: TestClient) -> None:
    seed_chemicals = json.loads(SEED_CHEMICALS_PATH.read_text(encoding="utf-8")) if SEED_CHEMICALS_PATH.exists() else []
    seed_by_formula = {c.get("formula"): c for c in seed_chemicals}

    vectors = _load_vectors()["normality"]
    for vec in vectors:
        cid = vec["id"]
        feature = vec.get("feature", "Normality Calculator")
        if vec.get("valid", True):
            inp, exp = vec["input"], vec["expected"]
            resp = client.post("/api/calculate/normality", json=inp)
            data = resp.json() if resp.status_code == 200 else {}
            checks = {
                "status": resp.status_code == 200,
                "equivalent_weight": _approx(data.get("equivalent_weight", -1), exp["equivalent_weight"]),
                "mass_g": _approx(data.get("mass_g", -1), exp["mass_g"]),
                "mass_mg": _approx(data.get("mass_mg", -1), exp["mass_mg"]),
                "volume_ml": _approx(data.get("volume_ml", -1), exp["volume_ml"]),
                "volume_l": _approx(data.get("volume_l", -1), exp["volume_l"]),
                "step_count": len(data.get("steps", [])) == exp.get("step_count", 5),
            }
            if "mass_ug" in exp:
                checks["mass_ug"] = _approx(data.get("mass_ug", -1), exp["mass_ug"])
            notes = ""
            formula = inp.get("molecular_formula")
            if formula in seed_by_formula and seed_by_formula[formula].get("eq_weight") is not None:
                seed_eq = seed_by_formula[formula]["eq_weight"]
                if not _approx(seed_eq, exp["equivalent_weight"], rel_tol=1e-9, abs_tol=1e-6):
                    notes = (
                        f"Rounding note: seed_chemicals.json eq_weight={seed_eq} vs exact mathematical "
                        f"MW/n_factor={exp['equivalent_weight']} (API returned {data.get('equivalent_weight')})"
                    )
            ok = all(checks.values())
            _record(
                cid, feature, inp, exp,
                {
                    "status": resp.status_code,
                    "equivalent_weight": data.get("equivalent_weight"),
                    "mass_g": data.get("mass_g"),
                    "mass_mg": data.get("mass_mg"),
                    "mass_ug": data.get("mass_ug"),
                    "volume_ml": data.get("volume_ml"),
                    "volume_l": data.get("volume_l"),
                    "step_count": len(data.get("steps", [])),
                },
                ok,
                notes or (f"failed={ [k for k, v in checks.items() if not v] }" if not ok else ""),
            )
            assert ok, f"{cid} failed: {checks} actual={data}"
        else:
            invalid_cases = vec.get("input", {}).get("invalid_cases", vec.get("input", {}).get("cases", []))
            if not invalid_cases and isinstance(vec.get("input"), list):
                invalid_cases = vec["input"]
            results = []
            for case_item in invalid_cases:
                payload = {k: v for k, v in case_item.items() if k != "label"}
                resp = client.post("/api/calculate/normality", json=payload)
                results.append((case_item.get("label", payload), resp.status_code))
            ok = len(results) > 0 and all(code == 422 for _, code in results)
            _record(cid, feature, invalid_cases, "All return HTTP 422", [{"case": lbl, "status": c} for lbl, c in results], ok)
            assert ok, f"{cid} failed: {results}"


def test_mass_vectors(client: TestClient) -> None:
    for vec in _load_vectors()["mass"]:
        cid = vec["id"]
        feature = vec.get("feature", "Mass Conversion")
        inp, exp = vec["input"], vec["expected"]
        if vec.get("valid", True):
            resp = client.post("/api/calculate/mass", json=inp)
            data = resp.json() if resp.status_code == 200 else {}
            ok = resp.status_code == 200 and all(_approx(data.get(k, -1), exp[k]) for k in ("ug", "mg", "g", "kg"))
            _record(
                cid, feature, inp, exp,
                {"status": resp.status_code, **{k: data.get(k) for k in ("ug", "mg", "g", "kg")}},
                ok,
            )
            assert ok, f"{cid} failed: actual={data}"
        else:
            resp = client.post("/api/calculate/mass", json=inp)
            ok = resp.status_code == 422
            _record(cid, feature, inp, "HTTP 422", f"HTTP {resp.status_code} {resp.text[:120]}", ok)
            assert ok


def test_volume_vectors(client: TestClient) -> None:
    for vec in _load_vectors()["volume"]:
        cid = vec["id"]
        feature = vec.get("feature", "Volume Conversion")
        inp, exp = vec["input"], vec["expected"]
        if vec.get("valid", True):
            resp = client.post("/api/calculate/volume", json=inp)
            data = resp.json() if resp.status_code == 200 else {}
            ok = resp.status_code == 200 and all(_approx(data.get(k, -1), exp[k]) for k in ("uL", "mL", "L"))
            _record(
                cid, feature, inp, exp,
                {"status": resp.status_code, **{k: data.get(k) for k in ("uL", "mL", "L")}},
                ok,
            )
            assert ok, f"{cid} failed: actual={data}"
        else:
            resp = client.post("/api/calculate/volume", json=inp)
            ok = resp.status_code == 422
            _record(cid, feature, inp, "HTTP 422", f"HTTP {resp.status_code} {resp.text[:120]}", ok)
            assert ok


def test_non_finite_inputs_rejected(client: TestClient) -> None:
    raw_cases = [
        ("/api/calculate/molarity", '{"molecular_weight": NaN, "molarity": 0.1, "volume": 100, "volume_unit": "mL"}'),
        ("/api/calculate/molarity", '{"molecular_weight": Infinity, "molarity": 0.1, "volume": 100, "volume_unit": "mL"}'),
        ("/api/calculate/normality", '{"molecular_weight": 98.08, "normality": Infinity, "n_factor": 2, "volume": 250, "volume_unit": "mL"}'),
        ("/api/calculate/mass", '{"value": NaN, "unit": "mg"}'),
        ("/api/calculate/volume", '{"value": -Infinity, "unit": "mL"}'),
    ]
    results = []
    for path, raw_body in raw_cases:
        resp = client.post(path, content=raw_body, headers={"Content-Type": "application/json"})
        results.append({"path": path, "body": raw_body, "status": resp.status_code})
    ok = all(item["status"] == 422 for item in results)
    notes = (
        ""
        if ok
        else "Real defect: FastAPI's default RequestValidationError handler serializes exc.errors() with Starlette JSONResponse(allow_nan=False), crashing with ValueError on 'input': nan/inf and turning 422 into HTTP 500."
    )
    _record(
        "BE-NAN-INF",
        "Non-Finite JSON Input Rejection",
        raw_cases,
        "All NaN/Infinity/-Infinity payloads return HTTP 422",
        results,
        ok,
        notes,
    )
    assert ok, f"Non-finite check failed: {results}"


def test_path_traversal_guard(client: TestClient) -> None:
    probes = [
        "/../../backend/.env",
        "/..%2f..%2fbackend%2f.env",
        "/%2e%2e/%2e%2e/backend/.env",
        "/../backend/config.py",
    ]
    results = []
    leaked = False
    for probe in probes:
        resp = client.get(probe)
        hit_secret = "DB_PASSWORD" in resp.text or "CHANGE_ME_LOCALLY" in resp.text or "def get_settings" in resp.text
        if hit_secret:
            leaked = True
        results.append({"path": probe, "status": resp.status_code, "leaked": hit_secret})
    ok = (not leaked) and all(item["status"] in (400, 404) for item in results)
    _record(
        "BE-TRAVERSAL",
        "Static File Path Traversal Guard",
        probes,
        "All blocked with 400/404 and zero secret/source leak",
        results,
        ok,
    )
    assert ok, f"Path traversal check failed: {results}"


def test_backend_hygiene_no_labmate() -> None:
    backend_dir = PROJECT_ROOT / "backend"
    hits: list[str] = []
    for py_file in backend_dir.rglob("*.py"):
        if "__pycache__" in py_file.parts:
            continue
        text = py_file.read_text(encoding="utf-8").lower()
        if "labmate" in text:
            hits.append(str(py_file.relative_to(PROJECT_ROOT)))
    ok = len(hits) == 0
    _record(
        "BE-BRAND",
        "Backend Hygiene (Zero LabMate Strings)",
        "Scan backend/**/*.py",
        "0 occurrences of 'LabMate'",
        f"hits={hits}",
        ok,
    )
    assert ok, f"Found LabMate in: {hits}"
