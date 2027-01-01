"""LaboraX Capacitor Android config, security & asset parity tests (AND-01..AND-04)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TESTING_DIR = Path(__file__).resolve().parent
DEFAULT_REPORT_DIR = TESTING_DIR / "reports"

CAP_CONFIG = PROJECT_ROOT / "capacitor.config.json"
VARIABLES_GRADLE = PROJECT_ROOT / "android" / "variables.gradle"
MANIFEST_XML = PROJECT_ROOT / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
NET_SEC_XML = PROJECT_ROOT / "android" / "app" / "src" / "main" / "res" / "xml" / "network_security_config.xml"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
ANDROID_PUBLIC_DIR = PROJECT_ROOT / "android" / "app" / "src" / "main" / "assets" / "public"
DB_SEED_JSON = PROJECT_ROOT / "database" / "seed_chemicals.json"

ANDROID_NS = "{http://schemas.android.com/apk/res/android}"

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


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
            "layer": "android",
            "feature": feature,
            "input": inp if isinstance(inp, str) else json.dumps(inp, ensure_ascii=False),
            "expected": expected if isinstance(expected, str) else json.dumps(expected, ensure_ascii=False),
            "actual": actual if isinstance(actual, str) else json.dumps(actual, ensure_ascii=False),
            "status": "PASS" if passed else "FAIL",
            "notes": notes,
        }
    )


@pytest.fixture(scope="module", autouse=True)
def _report_lifecycle():
    global _SUITE_START
    _CASES.clear()
    _SUITE_START = time.monotonic()
    yield
    _write_layer_report("android", time.monotonic() - _SUITE_START, _CASES)


def test_and_01_capacitor_config() -> None:
    assert CAP_CONFIG.exists(), "capacitor.config.json missing"
    cfg = json.loads(CAP_CONFIG.read_text(encoding="utf-8"))
    ok = (
        cfg.get("appId") == "com.laborax.app"
        and cfg.get("appName") == "LaboraX"
        and cfg.get("webDir") == "frontend"
    )
    _record(
        "AND-01",
        "Capacitor Configuration",
        "capacitor.config.json",
        {"appId": "com.laborax.app", "appName": "LaboraX", "webDir": "frontend"},
        {k: cfg.get(k) for k in ("appId", "appName", "webDir", "server")},
        ok,
    )
    assert ok


def test_and_02_min_sdk_version() -> None:
    assert VARIABLES_GRADLE.exists(), "android/variables.gradle missing"
    text = VARIABLES_GRADLE.read_text(encoding="utf-8")
    match = re.search(r"minSdkVersion\s*=\s*(\d+)", text)
    min_sdk = int(match.group(1)) if match else -1
    ok = min_sdk >= 24
    _record(
        "AND-02",
        "Android minSdkVersion >= 24",
        "android/variables.gradle",
        "minSdkVersion >= 24",
        f"minSdkVersion = {min_sdk}",
        ok,
    )
    assert ok


def test_and_03_manifest_and_network_security() -> None:
    assert MANIFEST_XML.exists(), "AndroidManifest.xml missing"
    assert NET_SEC_XML.exists(), "network_security_config.xml missing"

    manifest_root = ET.parse(MANIFEST_XML).getroot()
    app_el = manifest_root.find("application")
    net_cfg_attr = app_el.attrib.get(f"{ANDROID_NS}networkSecurityConfig") if app_el is not None else None
    permissions = [
        el.attrib.get(f"{ANDROID_NS}name")
        for el in manifest_root.findall("uses-permission")
    ]
    has_internet = "android.permission.INTERNET" in permissions
    has_net_ref = net_cfg_attr == "@xml/network_security_config"

    net_root = ET.parse(NET_SEC_XML).getroot()
    base_cfg = net_root.find("base-config")
    base_cleartext = base_cfg.attrib.get("cleartextTrafficPermitted") if base_cfg is not None else None
    domain_cfg = net_root.find("domain-config")
    domain_cleartext = domain_cfg.attrib.get("cleartextTrafficPermitted") if domain_cfg is not None else None
    domains = {el.text.strip() for el in domain_cfg.findall("domain") if el.text} if domain_cfg is not None else set()

    expected_domains = {"10.0.2.2", "127.0.0.1", "localhost"}
    ok = (
        has_internet
        and has_net_ref
        and base_cleartext == "false"
        and domain_cleartext == "true"
        and expected_domains.issubset(domains)
    )
    _record(
        "AND-03",
        "AndroidManifest & Network Security Config",
        "AndroidManifest.xml + res/xml/network_security_config.xml",
        "INTERNET permission, @xml/network_security_config, base cleartext=false, dev allowlist {10.0.2.2, 127.0.0.1, localhost}",
        f"INTERNET={has_internet}, netCfg={net_cfg_attr}, baseCleartext={base_cleartext}, domains={sorted(domains)}",
        ok,
    )
    assert ok


def test_and_04_synced_web_assets_parity() -> None:
    chem_copies = [
        DB_SEED_JSON,
        FRONTEND_DIR / "assets" / "data" / "chemicals.json",
        ANDROID_PUBLIC_DIR / "assets" / "data" / "chemicals.json",
    ]
    chem_hashes = {str(p.relative_to(PROJECT_ROOT)): _sha256(p) for p in chem_copies if p.exists()}
    chem_ok = len(chem_hashes) == 3 and len(set(chem_hashes.values())) == 1

    mismatches: list[str] = []
    checked = 0
    for src_file in sorted(FRONTEND_DIR.rglob("*")):
        if not src_file.is_file():
            continue
        rel = src_file.relative_to(FRONTEND_DIR)
        dst_file = ANDROID_PUBLIC_DIR / rel
        checked += 1
        if not dst_file.exists():
            mismatches.append(f"MISSING:{rel}")
        elif _sha256(src_file) != _sha256(dst_file):
            mismatches.append(f"HASH_DIFF:{rel}")

    ok = chem_ok and len(mismatches) == 0 and checked > 0
    _record(
        "AND-04",
        "3-Way chemicals.json & Frontend-to-Android Sync Parity",
        f"Compare {checked} files in frontend/ vs android/.../assets/public/ + database/seed_chemicals.json",
        "All files synced with identical SHA-256 hashes",
        f"checked={checked}, chem_3way_ok={chem_ok}, mismatches={mismatches}",
        ok,
    )
    assert ok, f"Android sync mismatch: chem_ok={chem_ok}, mismatches={mismatches}"
