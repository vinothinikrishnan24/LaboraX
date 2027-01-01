"""Standalone LaboraX smoke test runner (SMK-01..SMK-05 + happy paths + parity).

Usage:
    D:\\Lab app\\LaboraX\\.venv\\Scripts\\python.exe testing\\smoke_test.py
    D:\\Lab app\\LaboraX\\.venv\\Scripts\\python.exe testing\\smoke_test.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TESTING_DIR = Path(__file__).resolve().parent
VECTORS_PATH = TESTING_DIR / "test_vectors.json"
DEFAULT_REPORT_DIR = TESTING_DIR / "reports"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _has_secret_leak(text: str, check_password: bool = False) -> bool:
    """Check HTTP response text for DSN, traceback, or configured DB password (never prints secret)."""
    markers = ["CHANGE_ME_LOCALLY", "DB_PASSWORD", "mysql+pymysql", "Traceback"]
    if check_password:
        try:
            from backend.config import get_settings

            pwd = get_settings().db_password
            if pwd and len(pwd) >= 4:
                markers.append(pwd)
        except Exception:  # noqa: BLE001
            pass
    return any(m in text for m in markers)

CHEMICALS_PATHS = [
    PROJECT_ROOT / "database" / "seed_chemicals.json",
    PROJECT_ROOT / "frontend" / "assets" / "data" / "chemicals.json",
    PROJECT_ROOT / "android" / "app" / "src" / "main" / "assets" / "public" / "assets" / "data" / "chemicals.json",
]

REQUIRED_STATIC_ASSETS = [
    ("/", "text/html"),
    ("/css/style.css", "text/css"),
    ("/css/responsive.css", "text/css"),
    ("/js/app.js", "javascript"),
    ("/assets/data/chemicals.json", "application/json"),
]


def _report_dir() -> Path:
    env_dir = os.getenv("LABORAX_REPORT_DIR")
    target = Path(env_dir) if env_dir else DEFAULT_REPORT_DIR
    target.mkdir(parents=True, exist_ok=True)
    return target


def write_layer_report(layer: str, duration_s: float, cases: list[dict[str, Any]]) -> Path:
    out_path = _report_dir() / f"layer_{layer}.json"
    payload = {
        "layer": layer,
        "duration_s": round(duration_s, 3),
        "cases": cases,
    }
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return out_path


def _load_vectors() -> dict[str, Any]:
    if not VECTORS_PATH.exists():
        raise FileNotFoundError(f"Missing shared test vectors file: {VECTORS_PATH}")
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))


def _by_id(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in items if isinstance(item, dict) and "id" in item}


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for_server(base_url: str, timeout_s: float = 15.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_err: str | None = None
    while time.monotonic() < deadline:
        try:
            resp = httpx.get(f"{base_url}/api/health", timeout=1.5)
            if resp.status_code == 200:
                return
        except Exception as exc:  # noqa: BLE001
            last_err = str(exc)
        time.sleep(0.25)
    raise RuntimeError(f"Timed out waiting for uvicorn at {base_url}: {last_err}")


def _spawn_uvicorn() -> tuple[subprocess.Popen[str], str]:
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        cwd=str(PROJECT_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        _wait_for_server(base_url)
    except Exception:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        raise
    return proc, base_url


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _record(
    cases: list[dict[str, Any]],
    case_id: str,
    feature: str,
    inp: Any,
    expected: Any,
    actual: Any,
    passed: bool,
    notes: str = "",
) -> None:
    cases.append(
        {
            "id": case_id,
            "layer": "smoke",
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


def run_smoke(base_url: str) -> tuple[list[dict[str, Any]], float]:
    vectors = _load_vectors()
    cases: list[dict[str, Any]] = []
    start = time.monotonic()

    molarity_map = _by_id(vectors.get("molarity", []))
    normality_map = _by_id(vectors.get("normality", []))
    mass_map = _by_id(vectors.get("mass", []))
    volume_map = _by_id(vectors.get("volume", []))

    with httpx.Client(base_url=base_url, timeout=8.0) as client:
        # SMK-01: GET /api/health
        try:
            r = client.get("/api/health")
            expected = {"status": "ok", "application": "LaboraX"}
            body = r.json()
            ok = r.status_code == 200 and body == expected
            _record(
                cases, "SMK-01", "Health Endpoint", "GET /api/health",
                f"200 {json.dumps(expected)}", f"{r.status_code} {r.text}", ok,
            )
        except Exception as exc:  # noqa: BLE001
            _record(cases, "SMK-01", "Health Endpoint", "GET /api/health", "200 ok", str(exc), False)

        # SMK-02: GET /api/health/db (live 200 MySQL 8.x or offline clean 503; zero secret leak)
        try:
            r = client.get("/api/health/db")
            body = r.json()
            leaked = _has_secret_leak(r.text, check_password=True)
            if r.status_code == 200:
                version = str(body.get("version") or "")
                ok = (
                    body.get("db_connected") is True
                    and body.get("application") == "LaboraX"
                    and version.startswith("8.")
                    and not leaked
                )
                notes = f"MySQL live (version={version})" if not leaked else "Secret/DSN leaked in response"
            else:
                ok = r.status_code == 503 and body.get("db_connected") is False and not leaked
                notes = "Offline 503 JSON verified" if not leaked else "Secret/DSN leaked in response"
            _record(
                cases, "SMK-02", "DB Health Endpoint", "GET /api/health/db",
                "200 db_connected=true (MySQL 8.x) or 503 db_connected=false (no secrets)",
                f"{r.status_code} {r.text}", ok, notes,
            )
        except Exception as exc:  # noqa: BLE001
            _record(cases, "SMK-02", "DB Health Endpoint", "GET /api/health/db", "200 MySQL 8.x or 503 JSON", str(exc), False)

        # SMK-03: Unknown API route -> 404 JSON (not HTML)
        try:
            r = client.get("/api/unknown-route")
            ct = r.headers.get("content-type", "")
            ok = r.status_code == 404 and "application/json" in ct and "text/html" not in ct
            _record(
                cases, "SMK-03", "Unknown API 404 Guard", "GET /api/unknown-route",
                "404 application/json (not HTML)", f"{r.status_code} {ct}", ok,
            )
        except Exception as exc:  # noqa: BLE001
            _record(cases, "SMK-03", "Unknown API 404 Guard", "GET /api/unknown-route", "404 JSON", str(exc), False)

        # SMK-04: Core static assets + MIME types + 0 LabMate
        asset_errors: list[str] = []
        asset_actual: list[str] = []
        for path, mime_part in REQUIRED_STATIC_ASSETS:
            try:
                r = client.get(path)
                ct = r.headers.get("content-type", "")
                has_labmate = "labmate" in r.text.lower()
                ok_item = r.status_code == 200 and mime_part in ct.lower() and not has_labmate
                asset_actual.append(f"{path}:{r.status_code}({ct.split(';')[0]})")
                if not ok_item:
                    asset_errors.append(
                        f"{path} status={r.status_code} ct={ct} labmate={has_labmate}"
                    )
            except Exception as exc:  # noqa: BLE001
                asset_errors.append(f"{path} error={exc}")
        _record(
            cases, "SMK-04", "Static Assets & Branding",
            ", ".join(p for p, _ in REQUIRED_STATIC_ASSETS),
            "All 200 with correct MIME types and 0 'LabMate' strings",
            "; ".join(asset_actual), len(asset_errors) == 0, "; ".join(asset_errors),
        )

        # SMK-05: DB-backed route (live 200 with 36 chemicals, or clean 503 JSON offline — never 500)
        try:
            r = client.get("/api/chemicals")
            ct = r.headers.get("content-type", "")
            leaked = _has_secret_leak(r.text, check_password=(r.status_code != 200))
            if r.status_code == 200:
                body = r.json() if "application/json" in ct else []
                count = len(body) if isinstance(body, list) else -1
                ok = isinstance(body, list) and count == 36 and not leaked and "application/json" in ct
                notes = f"MySQL live; /api/chemicals returned {count} reagents"
                actual_str = f"200 count={count}"
            else:
                body = r.json() if "application/json" in ct else {}
                ok = r.status_code == 503 and body.get("db_connected") is False and not leaked
                notes = "Offline 503 JSON verified" if ok else f"Unexpected status/body: {r.status_code}"
                actual_str = f"{r.status_code} {r.text[:160]}"
            _record(
                cases, "SMK-05", "DB Route Live/Offline Contract", "GET /api/chemicals",
                "200 with 36 reagents (MySQL live) or 503 clean JSON (offline, never 500)",
                actual_str, ok, notes,
            )
        except Exception as exc:  # noqa: BLE001
            _record(cases, "SMK-05", "DB Route Live/Offline Contract", "GET /api/chemicals", "200 (36) or 503 JSON", str(exc), False)

        # Happy-path calculator smoke checks: MOL-01, NRM-01, MAS-01, VOL-01
        if "MOL-01" in molarity_map:
            vec = molarity_map["MOL-01"]
            inp, exp = vec["input"], vec["expected"]
            r = client.post("/api/calculate/molarity", json=inp)
            data = r.json() if r.status_code == 200 else {}
            ok = (
                r.status_code == 200
                and _approx(data.get("mass_g", -1), exp["mass_g"])
                and _approx(data.get("mass_mg", -1), exp["mass_mg"])
                and len(data.get("steps", [])) == exp.get("step_count", 5)
            )
            _record(
                cases, "MOL-01", "Molarity Happy Path (Smoke)", inp,
                {"mass_g": exp["mass_g"], "mass_mg": exp["mass_mg"], "steps": exp.get("step_count", 5)},
                {"status": r.status_code, "mass_g": data.get("mass_g"), "mass_mg": data.get("mass_mg"), "steps": len(data.get("steps", []))},
                ok,
            )

        if "NRM-01" in normality_map:
            vec = normality_map["NRM-01"]
            inp, exp = vec["input"], vec["expected"]
            r = client.post("/api/calculate/normality", json=inp)
            data = r.json() if r.status_code == 200 else {}
            ok = (
                r.status_code == 200
                and _approx(data.get("equivalent_weight", -1), exp["equivalent_weight"])
                and _approx(data.get("mass_g", -1), exp["mass_g"])
                and _approx(data.get("mass_mg", -1), exp["mass_mg"])
                and len(data.get("steps", [])) == exp.get("step_count", 5)
            )
            _record(
                cases, "NRM-01", "Normality Happy Path (Smoke)", inp,
                {"eq_wt": exp["equivalent_weight"], "mass_g": exp["mass_g"], "mass_mg": exp["mass_mg"]},
                {"status": r.status_code, "eq_wt": data.get("equivalent_weight"), "mass_g": data.get("mass_g"), "mass_mg": data.get("mass_mg")},
                ok,
            )

        if "MAS-01" in mass_map:
            vec = mass_map["MAS-01"]
            inp, exp = vec["input"], vec["expected"]
            r = client.post("/api/calculate/mass", json=inp)
            data = r.json() if r.status_code == 200 else {}
            ok = (
                r.status_code == 200
                and all(_approx(data.get(k, -1), exp[k]) for k in ("ug", "mg", "g", "kg"))
            )
            _record(
                cases, "MAS-01", "Mass Conversion Happy Path (Smoke)", inp,
                {k: exp[k] for k in ("ug", "mg", "g", "kg")},
                {"status": r.status_code, **{k: data.get(k) for k in ("ug", "mg", "g", "kg")}},
                ok,
            )

        if "VOL-01" in volume_map:
            vec = volume_map["VOL-01"]
            inp, exp = vec["input"], vec["expected"]
            r = client.post("/api/calculate/volume", json=inp)
            data = r.json() if r.status_code == 200 else {}
            ok = (
                r.status_code == 200
                and all(_approx(data.get(k, -1), exp[k]) for k in ("uL", "mL", "L"))
            )
            _record(
                cases, "VOL-01", "Volume Conversion Happy Path (Smoke)", inp,
                {k: exp[k] for k in ("uL", "mL", "L")},
                {"status": r.status_code, **{k: data.get(k) for k in ("uL", "mL", "L")}},
                ok,
            )

    # 3-way SHA-256 parity check on chemicals.json
    hashes: dict[str, str] = {}
    missing: list[str] = []
    for p in CHEMICALS_PATHS:
        rel = str(p.relative_to(PROJECT_ROOT))
        if not p.exists():
            missing.append(rel)
        else:
            hashes[rel] = _sha256(p)
    unique_hashes = set(hashes.values())
    ok_parity = len(missing) == 0 and len(unique_hashes) == 1
    _record(
        cases,
        "SMK-PARITY",
        "chemicals.json 3-Way SHA-256 Parity",
        [str(p.relative_to(PROJECT_ROOT)) for p in CHEMICALS_PATHS],
        "All 3 copies exist with identical SHA-256",
        f"missing={missing}, unique_hashes={len(unique_hashes)}",
        ok_parity,
        "; ".join(f"{k}={v[:12]}..." for k, v in hashes.items()),
    )

    duration_s = time.monotonic() - start
    return cases, duration_s


def main() -> int:
    parser = argparse.ArgumentParser(description="Run LaboraX smoke tests.")
    parser.add_argument("--base-url", default=None, help="Existing server base URL (spawns ephemeral uvicorn if omitted).")
    args = parser.parse_args()

    proc: subprocess.Popen[str] | None = None
    try:
        if args.base_url:
            base_url = args.base_url.rstrip("/")
        else:
            proc, base_url = _spawn_uvicorn()

        cases, duration_s = run_smoke(base_url)
        report_path = write_layer_report("smoke", duration_s, cases)

        passed = sum(1 for c in cases if c["status"] == "PASS")
        failed = sum(1 for c in cases if c["status"] == "FAIL")
        skipped = sum(1 for c in cases if c["status"] == "SKIP")
        print(f"LaboraX Smoke Test ({base_url}) — PASS: {passed}, FAIL: {failed}, SKIP: {skipped} ({duration_s:.2f}s)")
        for c in cases:
            print(f"  [{c['status']}] {c['id']}: {c['feature']} {('- ' + c['notes']) if c['notes'] and c['status'] != 'PASS' else ''}")
        print(f"Report written: {report_path}")
        return 0 if failed == 0 else 1
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
