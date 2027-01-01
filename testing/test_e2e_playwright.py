"""
LaboraX End-to-End Playwright Suite (uses installed Google Chrome via channel='chrome').
Zero Playwright browser downloads required. Reads testing/test_vectors.json, writes
testing/reports/layer_e2e.json and screenshots under testing/reports/screenshots/.

Run:
  .venv\\Scripts\\python.exe testing\\test_e2e_playwright.py
  .venv\\Scripts\\python.exe testing\\test_e2e_playwright.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import json
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
VECTORS_PATH = Path(__file__).resolve().parent / "test_vectors.json"
DEFAULT_REPORT_DIR = Path(__file__).resolve().parent / "reports"


def probe_db_live(base_url: str) -> bool:
    """Return True when FastAPI reports a live MySQL connection on /api/health/db."""
    try:
        with urllib.request.urlopen(f"{base_url.rstrip('/')}/api/health/db", timeout=2.5) as resp:
            if resp.status == 200:
                payload = json.loads(resp.read().decode("utf-8"))
                return bool(payload.get("db_connected") is True)
    except Exception:
        pass
    return False


def snapshot_mysql_state() -> dict[str, Any]:
    """Capture exact snapshot of laborax tables via SQLAlchemy (never prints credentials)."""
    from backend.database import SessionLocal
    from backend.models.chemical import Chemical
    from backend.models.history import CalculationHistory
    from backend.models.settings import UserSettings
    from backend.models.template import SavedTemplate

    with SessionLocal() as db:
        chems = {
            c.id: bool(c.is_favorite)
            for c in db.query(Chemical).all()
        }
        history = [
            {
                "id": h.id,
                "calc_type": h.calc_type,
                "title": h.title,
                "chemical_id": h.chemical_id,
                "chemical_name": h.chemical_name,
                "formula_display": h.formula_display,
                "inputs_json": h.inputs_json,
                "result_value": h.result_value,
                "result_unit": h.result_unit,
                "secondary_value": h.secondary_value,
                "result_json": h.result_json,
                "steps_json": h.steps_json,
                "notes": h.notes,
                "created_at": h.created_at,
                "updated_at": h.updated_at,
            }
            for h in db.query(CalculationHistory).all()
        ]
        templates = [
            {
                "id": t.id,
                "name": t.name,
                "calc_type": t.calc_type,
                "chemical_id": t.chemical_id,
                "summary_text": t.summary_text,
                "inputs_json": t.inputs_json,
                "is_bookmarked": bool(t.is_bookmarked),
                "created_at": t.created_at,
                "updated_at": t.updated_at,
            }
            for t in db.query(SavedTemplate).all()
        ]
        s = db.get(UserSettings, 1)
        settings = (
            {
                "id": s.id,
                "researcher_name": s.researcher_name,
                "researcher_role": s.researcher_role,
                "dark_mode": bool(s.dark_mode),
                "default_volume_unit": s.default_volume_unit,
                "default_mass_unit": s.default_mass_unit,
                "api_base_url": s.api_base_url,
            }
            if s is not None
            else None
        )
    return {"chemicals": chems, "history": history, "templates": templates, "settings": settings}


def restore_mysql_state(snap: dict[str, Any]) -> dict[str, int]:
    """Restore laborax MySQL tables to exact pre-test state (idempotent, never prints secrets)."""
    from backend.database import SessionLocal
    from backend.models.chemical import Chemical
    from backend.models.history import CalculationHistory
    from backend.models.settings import UserSettings
    from backend.models.template import SavedTemplate

    with SessionLocal() as db:
        # 1. Remove any temporary history rows and restore deleted starter rows
        orig_hist_ids = {row["id"] for row in snap["history"]}
        db.query(CalculationHistory).delete(synchronize_session=False)
        db.flush()
        for row in snap["history"]:
            db.add(CalculationHistory(**row))

        # 2. Remove any temporary templates and restore deleted starter rows
        orig_tpl_ids = {row["id"] for row in snap["templates"]}
        existing_tpl_ids = {t.id for t in db.query(SavedTemplate.id).all()}
        extra_tpl_ids = existing_tpl_ids - orig_tpl_ids
        if extra_tpl_ids:
            db.query(SavedTemplate).filter(SavedTemplate.id.in_(extra_tpl_ids)).delete(synchronize_session=False)
        missing_tpl_ids = orig_tpl_ids - existing_tpl_ids
        for row in snap["templates"]:
            if row["id"] in missing_tpl_ids:
                db.add(SavedTemplate(**row))

        # 3. Remove any custom chemicals created during E2E and restore favorite flags
        orig_chem_map = snap["chemicals"]
        existing_chems = db.query(Chemical).all()
        for chem in existing_chems:
            if chem.id not in orig_chem_map:
                db.delete(chem)
            else:
                chem.is_favorite = orig_chem_map[chem.id]

        # 4. Restore user_settings row id = 1
        if snap["settings"] is not None:
            s = db.get(UserSettings, 1)
            if s is None:
                db.add(UserSettings(**snap["settings"]))
            else:
                for k, v in snap["settings"].items():
                    if k != "id":
                        setattr(s, k, v)

        db.commit()
        return {
            "calculation_history": db.query(CalculationHistory).count(),
            "chemicals": db.query(Chemical).count(),
            "saved_templates": db.query(SavedTemplate).count(),
            "user_settings": db.query(UserSettings).count(),
        }


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def wait_for_server(base_url: str, timeout_s: float = 15.0) -> None:
    deadline = time.monotonic() + timeout_s
    health_url = f"{base_url}/api/health"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.2)
    raise RuntimeError(f"Timed out waiting for FastAPI server at {health_url}")


def start_ephemeral_server(port: int) -> subprocess.Popen[str]:
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--log-level",
        "warning",
    ]
    return subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def parse_first_float(text: str) -> float:
    cleaned = text.replace(",", "")
    m = re.search(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", cleaned)
    if not m:
        raise ValueError(f"Could not parse float from: {text!r}")
    return float(m.group(0))


def approx_equal(actual: float, expected: float, rel_tol: float = 1e-3, abs_tol: float = 1e-4) -> bool:
    return abs(actual - expected) <= max(abs_tol, rel_tol * abs(expected))


def normalize_unit_for_select(unit: str) -> str:
    if unit in ("µL", "uL"):
        return "uL"
    if unit in ("µg", "ug"):
        return "ug"
    return unit


def get_invalid_subcases(vec: dict[str, Any]) -> list[dict[str, Any]]:
    inp = vec.get("input")
    if isinstance(inp, dict) and isinstance(inp.get("invalid_cases"), list):
        return inp["invalid_cases"]
    if isinstance(inp, dict) and isinstance(inp.get("cases"), list):
        return inp["cases"]
    if isinstance(inp, list):
        return inp
    if isinstance(vec.get("invalid_cases"), list):
        return vec["invalid_cases"]
    return [inp] if isinstance(inp, dict) else []


class E2ERunner:
    def __init__(
        self,
        browser: Browser,
        base_url: str,
        vectors: dict[str, Any],
        screenshots_dir: Path,
        db_live: bool = False,
    ):
        self.browser = browser
        self.base_url = base_url.rstrip("/")
        self.vectors = vectors
        self.screenshots_dir = screenshots_dir
        self.db_live = db_live
        self.cases: list[dict[str, Any]] = []
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        case_id: str,
        feature: str,
        inp: Any,
        expected: Any,
        actual: Any,
        status: str,
        notes: str = "",
    ) -> None:
        self.cases.append(
            {
                "id": case_id,
                "layer": "e2e",
                "feature": feature,
                "input": inp if isinstance(inp, str) else json.dumps(inp, ensure_ascii=False),
                "expected": expected if isinstance(expected, str) else json.dumps(expected, ensure_ascii=False),
                "actual": actual if isinstance(actual, str) else json.dumps(actual, ensure_ascii=False),
                "status": status,
                "notes": notes,
            }
        )

    def new_context(self, width: int = 1280, height: int = 800) -> tuple[BrowserContext, Page, dict[str, list[str]]]:
        ctx = self.browser.new_context(viewport={"width": width, "height": height})
        page = ctx.new_page()
        errors: dict[str, list[str]] = {"console": [], "pageerror": [], "http": [], "dialogs": []}

        def on_console(msg) -> None:
            if msg.type == "error":
                txt = msg.text
                loc_url = ""
                try:
                    loc_url = (msg.location or {}).get("url", "") or ""
                except Exception:
                    loc_url = ""
                is_expected_503 = "status of 503" in txt and any(
                    seg in loc_url
                    for seg in ("/api/health/db", "/api/chemicals", "/api/history", "/api/templates", "/api/settings")
                )
                if is_expected_503:
                    return
                errors["console"].append(f"{txt} ({loc_url})" if loc_url else txt)

        def on_pageerror(err) -> None:
            errors["pageerror"].append(str(err))

        def on_response(resp) -> None:
            if resp.status >= 400:
                url = resp.url
                is_expected_db_503 = resp.status == 503 and any(
                    seg in url for seg in ("/api/health/db", "/api/chemicals", "/api/history", "/api/templates", "/api/settings")
                )
                if not is_expected_db_503:
                    errors["http"].append(f"{resp.status} {url}")

        def on_dialog(dialog) -> None:
            errors["dialogs"].append(f"{dialog.type}: {dialog.message}")
            dialog.dismiss()

        page.on("console", on_console)
        page.on("pageerror", on_pageerror)
        page.on("response", on_response)
        page.on("dialog", on_dialog)
        return ctx, page, errors

    def goto_hash(self, page: Page, hash_route: str) -> None:
        target = f"{self.base_url}/#/{hash_route.lstrip('#/')}"
        page.goto(target, wait_until="networkidle")
        page.wait_for_selector("#page-content", timeout=10000)
        page.wait_for_function("() => !document.body.innerText.includes('Loading LaboraX workspace')", timeout=10000)
        page.wait_for_timeout(150)

    def _error_notes(self, errors: dict[str, list[str]]) -> list[str]:
        issues: list[str] = []
        if errors["console"]:
            issues.append(f"console.error={errors['console']}")
        if errors["pageerror"]:
            issues.append(f"pageerror={errors['pageerror']}")
        if errors["http"]:
            issues.append(f"HTTP>=400={errors['http']}")
        if errors["dialogs"]:
            issues.append(f"dialogs={errors['dialogs']}")
        return issues

    def _safe_run(self, fn) -> None:
        try:
            fn()
        except Exception as exc:
            self.record(
                case_id=fn.__name__.upper(),
                feature=f"Unhandled error in {fn.__name__}",
                inp="flow execution",
                expected="No uncaught Playwright/assertion exception",
                actual=str(exc),
                status="FAIL",
            )

    def run_all(self) -> None:
        for fn in (
            self.flow_smoke,
            self.flow_molarity,
            self.flow_normality,
            self.flow_mass_and_volume,
            self.flow_chemicals,
            self.flow_history,
            self.flow_templates,
            self.flow_settings,
            self.flow_ui_responsive_pdf_xss,
        ):
            self._safe_run(fn)

    # ------------------------------------------------------------------
    # SMK-01..SMK-04 UI Smoke
    # ------------------------------------------------------------------
    def flow_smoke(self) -> None:
        ctx, page, errors = self.new_context(1280, 800)
        try:
            self.goto_hash(page, "/home")
            body_text = page.locator("body").inner_text()
            has_brand = "LaboraX" in body_text
            no_labmate = "labmate" not in body_text.lower()
            has_welcome = "Welcome to your Research Lab." in body_text
            err_issues = self._error_notes(errors)

            page.screenshot(path=str(self.screenshots_dir / "desktop_home.png"), full_page=True)

            # SMK-01: app boots & renders brand/welcome cleanly
            self.record(
                "SMK-01",
                "UI boots at /#/home with LaboraX brand & welcome header",
                "GET /#/home (1280x800)",
                "LaboraX rendered, welcome text visible, 0 console/page errors",
                f"brand={has_brand}, welcome={has_welcome}, errors={len(err_issues)}",
                "PASS" if (has_brand and has_welcome and not err_issues) else "FAIL",
                "; ".join(err_issues),
            )
            # SMK-02: honest DB status badge (DB Connected when live MySQL, Offline Ready / API Online otherwise)
            if self.db_live:
                badge_ok = "DB Connected" in body_text
                self.record(
                    "SMK-02",
                    "Live MySQL DB status badge shown when connected",
                    "Inspect Home status badge (MySQL live)",
                    "Shows 'DB Connected'",
                    "DB Connected visible" if badge_ok else "Missing 'DB Connected' badge",
                    "PASS" if badge_ok else "FAIL",
                )
            else:
                offline_visible = ("Offline Ready" in body_text) or ("API Online · Local DB" in body_text)
                self.record(
                    "SMK-02",
                    "Honest offline DB badge shown when MySQL unavailable",
                    "Inspect Home status badge (MySQL offline)",
                    "Shows 'Offline Ready' or 'API Online · Local DB' (never fake DB Connected)",
                    "Offline indicator visible" if offline_visible else "Missing honest offline indicator",
                    "PASS" if offline_visible else "FAIL",
                )
            # SMK-03: unknown hash route safely falls back to Home (no crash)
            self.goto_hash(page, "/does-not-exist-xyz")
            fallback_ok = "Welcome to your Research Lab." in page.locator("body").inner_text()
            self.record(
                "SMK-03",
                "Unknown hash route safely falls back to Home",
                "#/does-not-exist-xyz",
                "Falls back cleanly to Home without JS error",
                "Fell back to Home" if fallback_ok else "Unexpected screen",
                "PASS" if (fallback_ok and not errors["pageerror"]) else "FAIL",
            )
            # SMK-04: zero LabMate brand strings & zero unexpected 404s
            self.record(
                "SMK-04",
                "Zero LabMate strings & zero unexpected 404/asset errors",
                "Full DOM scan + HTTP response watcher",
                "0 LabMate occurrences, 0 unexpected HTTP>=400",
                f"no_labmate={no_labmate}, http_errors={errors['http']}",
                "PASS" if (no_labmate and not errors["http"]) else "FAIL",
            )
        finally:
            ctx.close()

    # ------------------------------------------------------------------
    # MOL-01..MOL-05 Molarity E2E
    # ------------------------------------------------------------------
    def flow_molarity(self) -> None:
        ctx, page, errors = self.new_context(1280, 800)
        try:
            self.goto_hash(page, "/molarity")

            # Visual single-caret check on <select>
            select_meta = page.evaluate(
                """() => {
                    const el = document.querySelector('#mol-unit');
                    if (!el) return null;
                    const cs = getComputedStyle(el);
                    return {
                        appearance: cs.appearance,
                        webkitAppearance: cs.webkitAppearance,
                        bgImage: cs.backgroundImage.slice(0, 80),
                        paddingRight: cs.paddingRight
                    };
                }"""
            )
            page.screenshot(path=str(self.screenshots_dir / "desktop_molarity.png"), full_page=True)

            for vec in self.vectors.get("molarity", []):
                vid = vec["id"]
                if vec.get("valid") is False:
                    subcases = get_invalid_subcases(vec)
                    failed_sub = []
                    for sc in subcases:
                        page.fill("#mol-mw", str(sc.get("molecular_weight", 58.44)))
                        page.fill("#mol-conc", str(sc.get("molarity", 0.1)))
                        page.fill("#mol-vol", str(sc.get("volume", 500)))
                        page.click("#molarity-form button[type='submit']")
                        page.wait_for_timeout(120)
                        err_visible = page.locator("#molarity-error").is_visible()
                        if not err_visible:
                            failed_sub.append(f"No inline error for {sc}")
                    self.record(
                        vid,
                        vec["feature"],
                        subcases,
                        "Inline validation error shown for every invalid input",
                        "All rejected with inline warning" if not failed_sub else "; ".join(failed_sub),
                        "PASS" if not failed_sub else "FAIL",
                    )
                    continue

                inp = vec["input"]
                exp = vec["expected"]
                page.fill("#mol-name", str(inp["chemical_name"]))
                page.fill("#mol-formula", str(inp.get("molecular_formula", "")))
                page.fill("#mol-mw", str(inp["molecular_weight"]))
                page.fill("#mol-conc", str(inp["molarity"]))
                page.fill("#mol-vol", str(inp["volume"]))
                page.select_option("#mol-unit", normalize_unit_for_select(str(inp["volume_unit"])))
                page.click("#molarity-form button[type='submit']")
                page.wait_for_timeout(200)

                hero_text = page.locator("#molarity-result-panel .result-hero .result-value").inner_text()
                actual_g = parse_first_float(hero_text)
                tile_vals = page.locator("#molarity-result-panel .result-tile .result-value").all_inner_texts()
                actual_mg = parse_first_float(tile_vals[0]) if tile_vals else -1.0
                steps_count = page.locator("#molarity-steps-panel .step-item").count()

                mismatches = []
                if not approx_equal(actual_g, float(exp["mass_g"])):
                    mismatches.append(f"mass_g expected {exp['mass_g']}, got {hero_text}")
                if "mass_mg" in exp and not approx_equal(actual_mg, float(exp["mass_mg"]), rel_tol=2e-3, abs_tol=1e-2):
                    mismatches.append(f"mass_mg expected {exp['mass_mg']}, got {tile_vals[0]}")
                if "step_count" in exp and steps_count != int(exp["step_count"]):
                    mismatches.append(f"steps expected {exp['step_count']}, got {steps_count}")
                if exp.get("display_mass_g") and hero_text.strip() != exp["display_mass_g"]:
                    mismatches.append(f"display_mass_g expected '{exp['display_mass_g']}', got '{hero_text.strip()}'")

                notes_list = list(mismatches)
                if vid == "MOL-01":
                    # Also verify Full Report navigation (#/results)
                    page.click("#molarity-result-panel [data-action='view-full-report']")
                    page.wait_for_timeout(180)
                    report_ok = "#/results" in page.url and "Calculation Summary" in page.locator("body").inner_text()
                    if not report_ok:
                        mismatches.append("Full Report (#/results) failed to open")
                    notes_list.append(f"FullReport={report_ok}; select={select_meta}")
                    page.click("a.back-btn")
                    page.wait_for_timeout(120)

                self.record(
                    vid,
                    vec["feature"],
                    inp,
                    exp,
                    {"hero": hero_text.strip(), "mg_tile": tile_vals[0] if tile_vals else "", "steps": steps_count},
                    "PASS" if not mismatches else "FAIL",
                    "; ".join(notes_list),
                )

            if self._error_notes(errors):
                self.record("MOL-ERR", "No console/HTTP errors in Molarity flow", "Molarity flow", "0 errors", self._error_notes(errors), "FAIL")
        finally:
            ctx.close()

    # ------------------------------------------------------------------
    # NRM-01..NRM-04 Normality E2E
    # ------------------------------------------------------------------
    def flow_normality(self) -> None:
        ctx, page, errors = self.new_context(1280, 800)
        try:
            self.goto_hash(page, "/normality")
            warning_visible = page.locator(".callout-warning").first.is_visible()
            page.screenshot(path=str(self.screenshots_dir / "desktop_normality.png"), full_page=True)

            for vec in self.vectors.get("normality", []):
                vid = vec["id"]
                if vec.get("valid") is False:
                    subcases = get_invalid_subcases(vec)
                    failed_sub = []
                    for sc in subcases:
                        page.fill("#norm-mw", str(sc.get("molecular_weight", 98.08)))
                        page.fill("#norm-conc", str(sc.get("normality", 0.5)))
                        page.fill("#norm-nfactor", str(sc.get("n_factor", 0)))
                        page.fill("#norm-vol", str(sc.get("volume", 250)))
                        page.click("#normality-form button[type='submit']")
                        page.wait_for_timeout(120)
                        if not page.locator("#normality-error").is_visible():
                            failed_sub.append(f"No inline error for {sc}")
                    self.record(
                        vid,
                        vec["feature"],
                        subcases,
                        "Inline validation error shown for invalid n-factor",
                        "All rejected with inline warning" if not failed_sub else "; ".join(failed_sub),
                        "PASS" if not failed_sub else "FAIL",
                    )
                    continue

                inp = vec["input"]
                exp = vec["expected"]
                page.fill("#norm-name", str(inp["chemical_name"]))
                page.fill("#norm-formula", str(inp.get("molecular_formula", "")))
                page.fill("#norm-mw", str(inp["molecular_weight"]))
                page.fill("#norm-conc", str(inp["normality"]))
                page.fill("#norm-nfactor", str(inp["n_factor"]))
                page.fill("#norm-vol", str(inp["volume"]))
                page.select_option("#norm-unit", normalize_unit_for_select(str(inp["volume_unit"])))
                page.click("#normality-form button[type='submit']")
                page.wait_for_timeout(200)

                panel_text = page.locator("#normality-result-panel").inner_text()
                hero_text = page.locator("#normality-result-panel .result-hero .result-value").inner_text()
                actual_g = parse_first_float(hero_text)
                eq_badge = page.locator("#normality-result-panel .badge-accent").inner_text()
                actual_eq = parse_first_float(eq_badge)
                steps_count = page.locator("#normality-steps-panel .step-item").count()

                mismatches = []
                if not warning_visible:
                    mismatches.append("Amber n-factor warning callout not visible")
                if not approx_equal(actual_g, float(exp["mass_g"]), rel_tol=1e-3, abs_tol=1e-3):
                    mismatches.append(f"mass_g expected {exp['mass_g']}, got {hero_text}")
                if not approx_equal(actual_eq, float(exp["equivalent_weight"]), rel_tol=1e-3, abs_tol=0.01):
                    mismatches.append(f"eq_wt expected {exp['equivalent_weight']}, got {eq_badge}")
                if "step_count" in exp and steps_count != int(exp["step_count"]):
                    mismatches.append(f"steps expected {exp['step_count']}, got {steps_count}")

                notes = f"amber_callout={warning_visible}; eq_badge='{eq_badge.strip()}'"
                if vid == "NRM-03":
                    notes += " (UI displays mass to 4 decimals & Eq.Wt to 2 decimals; check exact precision vs rounding)"
                if mismatches:
                    notes += " | " + "; ".join(mismatches)

                self.record(
                    vid,
                    vec["feature"],
                    inp,
                    exp,
                    {"hero": hero_text.strip(), "eq_badge": eq_badge.strip(), "steps": steps_count},
                    "PASS" if not mismatches else "FAIL",
                    notes,
                )

            if self._error_notes(errors):
                self.record("NRM-ERR", "No console/HTTP errors in Normality flow", "Normality flow", "0 errors", self._error_notes(errors), "FAIL")
        finally:
            ctx.close()

    # ------------------------------------------------------------------
    # MAS-01..04 & VOL-01..04 Conversions
    # ------------------------------------------------------------------
    def flow_mass_and_volume(self) -> None:
        ctx, page, errors = self.new_context(1280, 800)
        try:
            # Mass
            self.goto_hash(page, "/mass")
            for vec in self.vectors.get("mass", []):
                vid = vec["id"]
                inp = vec["input"]
                page.fill("#mass-value", str(inp["value"]))
                page.select_option("#mass-unit", normalize_unit_for_select(str(inp["unit"])))
                page.click("#mass-form button[type='submit']")
                page.wait_for_timeout(120)

                if vec.get("valid") is False:
                    ok = page.locator("#mass-error").is_visible()
                    self.record(vid, vec["feature"], inp, "Inline error for negative mass", "Shown" if ok else "Not shown", "PASS" if ok else "FAIL")
                    continue

                vals = page.locator("#mass-result-panel .result-tile .result-value").all_inner_texts()
                exp = vec["expected"]
                actual_map = {
                    "ug": parse_first_float(vals[0]),
                    "mg": parse_first_float(vals[1]),
                    "g": parse_first_float(vals[2]),
                    "kg": parse_first_float(vals[3]),
                }
                mismatches = [
                    f"{k}: exp {exp[k]}, got {actual_map[k]}"
                    for k in ("ug", "mg", "g", "kg")
                    if k in exp and not approx_equal(actual_map[k], float(exp[k]), rel_tol=1e-3, abs_tol=1e-6)
                ]
                self.record(vid, vec["feature"], inp, exp, actual_map, "PASS" if not mismatches else "FAIL", "; ".join(mismatches))

            # Volume
            self.goto_hash(page, "/volume")
            for vec in self.vectors.get("volume", []):
                vid = vec["id"]
                inp = vec["input"]
                page.fill("#vol-value", str(inp["value"]))
                page.select_option("#vol-unit", normalize_unit_for_select(str(inp["unit"])))
                page.click("#volume-form button[type='submit']")
                page.wait_for_timeout(120)

                if vec.get("valid") is False:
                    ok = page.locator("#volume-error").is_visible()
                    self.record(vid, vec["feature"], inp, "Inline error for negative volume", "Shown" if ok else "Not shown", "PASS" if ok else "FAIL")
                    continue

                vals = page.locator("#volume-result-panel .result-tile .result-value").all_inner_texts()
                exp = vec["expected"]
                actual_map = {
                    "uL": parse_first_float(vals[0]),
                    "mL": parse_first_float(vals[1]),
                    "L": parse_first_float(vals[2]),
                }
                mismatches = [
                    f"{k}: exp {exp[k]}, got {actual_map[k]}"
                    for k in ("uL", "mL", "L")
                    if k in exp and not approx_equal(actual_map[k], float(exp[k]), rel_tol=1e-3, abs_tol=1e-6)
                ]
                self.record(vid, vec["feature"], inp, exp, actual_map, "PASS" if not mismatches else "FAIL", "; ".join(mismatches))

            if self._error_notes(errors):
                self.record("CONV-ERR", "No console/HTTP errors in conversions", "Mass & Volume", "0 errors", self._error_notes(errors), "FAIL")
        finally:
            ctx.close()

    # ------------------------------------------------------------------
    # CHM-01..CHM-05 Chemical Database & Session Override
    # ------------------------------------------------------------------
    def flow_chemicals(self) -> None:
        ctx, page, errors = self.new_context(1280, 800)
        try:
            self.goto_hash(page, "/database")
            # CHM-01: 36 reagents loaded offline
            card_count = page.locator("#db-grid article.card").count()
            self.record("CHM-01", "Offline Chemical Library Load", "Open #/database", "36 reagent cards", f"{card_count} cards", "PASS" if card_count == 36 else "FAIL")

            # CHM-02: search 'NaCl' -> 1 AND category 'Acids' -> 5
            page.fill("#db-search-input", "NaCl")
            page.wait_for_timeout(120)
            nacl_count = page.locator("#db-grid article.card").count()
            nacl_visible = "Sodium Chloride" in page.locator("#db-grid").inner_text()
            page.fill("#db-search-input", "")
            page.wait_for_timeout(100)
            page.click("[data-action='db-category'][data-category='Acids']")
            page.wait_for_timeout(120)
            acids_count = page.locator("#db-grid article.card").count()
            chm02_ok = nacl_count == 1 and nacl_visible and acids_count == 5
            self.record(
                "CHM-02",
                "Chemical Search & Category Filter",
                "Search 'NaCl', filter 'Acids'",
                "NaCl=1 (Sodium Chloride), Acids=5",
                f"NaCl={nacl_count} (visible={nacl_visible}), Acids={acids_count}",
                "PASS" if chm02_ok else "FAIL",
            )
            page.click("[data-action='db-category'][data-category='All']")
            page.wait_for_timeout(100)

            # CHM-03: Favorite star toggle on Tris Base persists after reload
            tris_card = page.locator("#db-grid article.card", has_text="Tris Base")
            tris_card.locator("a", has_text="View Details").click()
            page.wait_for_selector("[data-action='toggle-favorite']", timeout=5000)
            page.click("[data-action='toggle-favorite']")
            page.wait_for_timeout(150)
            fav_text = page.locator("[data-action='toggle-favorite']").inner_text()
            page.reload(wait_until="networkidle")
            page.wait_for_selector("[data-action='toggle-favorite']", timeout=10000)
            fav_after_reload = page.locator("[data-action='toggle-favorite']").inner_text()
            chm03_ok = "Favorited" in fav_text and "Favorited" in fav_after_reload
            self.record(
                "CHM-03",
                "Favorite Star Toggle",
                "Toggle favorite on Tris Base, reload",
                "Favorited immediately & persisted after reload",
                f"before='{fav_text.strip()}', after_reload='{fav_after_reload.strip()}'",
                "PASS" if chm03_ok else "FAIL",
            )

            # CHM-04: Session-only MW override on NaCl (58.44 -> 60.0) restores verified 58.44 on reload
            self.goto_hash(page, "/database")
            nacl_card = page.locator("#db-grid article.card", has_text="Sodium Chloride").first
            nacl_card.locator("a", has_text="View Details").click()
            page.wait_for_selector("#ov-mw", timeout=5000)
            nacl_url = page.url
            page.fill("#ov-mw", "60.0")
            page.click("#override-form button[type='submit']")
            page.wait_for_timeout(150)
            override_badge = "Session Override Active" in page.locator("body").inner_text()
            page.click("[data-action='use-chem'][data-target='molarity']")
            page.wait_for_selector("#mol-mw", timeout=5000)
            mw_in_calc = page.locator("#mol-mw").input_value()
            page.goto(nacl_url, wait_until="networkidle")
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#ov-mw", timeout=10000)
            mw_after_reload = page.locator("#ov-mw").input_value()
            chm04_ok = override_badge and approx_equal(float(mw_in_calc), 60.0) and approx_equal(float(mw_after_reload), 58.44)
            self.record(
                "CHM-04",
                "Session-Only MW Override",
                "Override NaCl MW 58.44 -> 60.0, use in calc, reload",
                "Amber badge, calc gets 60.0, reload restores 58.44",
                f"badge={override_badge}, calc_mw={mw_in_calc}, after_reload={mw_after_reload}",
                "PASS" if chm04_ok else "FAIL",
            )

            # CHM-05: Add Custom Chemical (Sodium Acetate, C2H3NaO2, 82.03)
            self.goto_hash(page, "/database")
            page.click("[data-action='open-add-chemical']")
            page.wait_for_selector("#add-chem-form", timeout=5000)
            page.fill("#cc-name", "Sodium Acetate")
            page.fill("#cc-formula", "C2H3NaO2")
            page.fill("#cc-cas", "127-09-3")
            page.fill("#cc-mw", "82.03")
            page.fill("#cc-cat", "Buffers")
            page.click("button[form='add-chem-form'][type='submit']")
            page.wait_for_timeout(200)
            new_count = page.locator("#db-grid article.card").count()
            sa_card_text = page.locator("#db-grid article.card", has_text="Sodium Acetate").inner_text()
            chm05_ok = new_count == 37 and "Custom" in sa_card_text
            self.record(
                "CHM-05",
                "Add Custom Chemical",
                "Add Sodium Acetate (C2H3NaO2, 82.03 g/mol)",
                "37 cards & Custom badge visible",
                f"count={new_count}, has_custom_badge={'Custom' in sa_card_text}",
                "PASS" if chm05_ok else "FAIL",
            )

            if self._error_notes(errors):
                self.record("CHM-ERR", "No console/HTTP errors in Chemicals flow", "Chemicals", "0 errors", self._error_notes(errors), "FAIL")
        finally:
            ctx.close()

    # ------------------------------------------------------------------
    # HIS-01..HIS-05 History CRUD + In-App Delete Modal
    # ------------------------------------------------------------------
    def flow_history(self) -> None:
        ctx, page, errors = self.new_context(1280, 800)
        try:
            self.goto_hash(page, "/history")
            initial_rows = page.locator(".data-table tbody tr").count()
            self.record("HIS-01", "Starter 2 history runs present", "Open #/history", "2 history rows", f"{initial_rows} rows", "PASS" if initial_rows == 2 else "FAIL")

            # HIS-02: Save a new calculation from Molarity
            self.goto_hash(page, "/molarity")
            page.click("#molarity-form button[type='submit']")
            page.wait_for_timeout(150)
            page.click("#molarity-result-panel [data-action='save-result']")
            page.wait_for_selector("#save-calc-form", timeout=5000)
            page.fill("#save-title", "QA Bench NaCl Run")
            page.fill("#save-notes", "Verified by Playwright")
            page.click("button[form='save-calc-form'][type='submit']")
            page.wait_for_timeout(200)

            self.goto_hash(page, "/history")
            after_save = page.locator(".data-table tbody tr").count()
            saved_present = "QA Bench NaCl Run" in page.locator(".data-table").inner_text()
            self.record("HIS-02", "Save calculation adds entry to History", "Save 'QA Bench NaCl Run'", "3 rows & saved title visible", f"{after_save} rows, present={saved_present}", "PASS" if (after_save == 3 and saved_present) else "FAIL")

            # HIS-03: Filter chips (Molarity / Normality / Mass & Volume / All)
            page.click("[data-action='history-filter'][data-type='normality']")
            page.wait_for_timeout(100)
            norm_rows = page.locator(".data-table tbody tr").count()
            page.click("[data-action='history-filter'][data-type='molarity']")
            page.wait_for_timeout(100)
            mol_rows = page.locator(".data-table tbody tr").count()
            page.click("[data-action='history-filter'][data-type='all']")
            page.wait_for_timeout(100)
            all_rows = page.locator(".data-table tbody tr").count()
            self.record("HIS-03", "History filter chips work accurately", "Click Normality, Molarity, All", "norm=1, mol=2, all=3", f"norm={norm_rows}, mol={mol_rows}, all={all_rows}", "PASS" if (norm_rows == 1 and mol_rows == 2 and all_rows == 3) else "FAIL")

            # HIS-04: Edit title & notes, then View & Reuse
            page.locator(".data-table tbody tr").first.locator("[data-action='history-edit']").click()
            page.wait_for_selector("#edit-history-form", timeout=5000)
            page.fill("#eh-title", "QA Bench NaCl Edited")
            page.fill("#eh-notes", "Updated QA note")
            page.click("button[form='edit-history-form'][type='submit']")
            page.wait_for_timeout(200)
            edited_ok = "QA Bench NaCl Edited" in page.locator(".data-table").inner_text()
            page.locator(".data-table tbody tr").first.locator("[data-action='history-view']").click()
            page.wait_for_timeout(150)
            view_ok = "#/results" in page.url
            self.goto_hash(page, "/history")
            page.locator(".data-table tbody tr").first.locator("[data-action='history-reuse']").click()
            page.wait_for_timeout(150)
            reuse_ok = "#/molarity" in page.url
            self.record("HIS-04", "Edit, View, and Reuse history actions", "Edit -> View -> Reuse", "Edited text saved, View->#/results, Reuse->#/molarity", f"edited={edited_ok}, view={view_ok}, reuse={reuse_ok}", "PASS" if (edited_ok and view_ok and reuse_ok) else "FAIL")

            # HIS-05: Delete History in-app modal Cancel preserves, Confirm clears
            self.goto_hash(page, "/history")
            page.click("[data-action='confirm-clear-history']")
            page.wait_for_selector(".modal-backdrop", timeout=5000)
            page.click(".modal-footer [data-action='close-modal']")
            page.wait_for_timeout(120)
            after_cancel = page.locator(".data-table tbody tr").count()
            page.click("[data-action='confirm-clear-history']")
            page.wait_for_selector("[data-action='confirm-clear-history-yes']", timeout=5000)
            page.click("[data-action='confirm-clear-history-yes']")
            page.wait_for_timeout(200)
            after_confirm = page.locator(".data-table tbody tr").count()
            no_native_dialogs = len(errors["dialogs"]) == 0
            self.record("HIS-05", "Delete History uses in-app modal (Cancel vs Confirm)", "Cancel then Confirm Delete History", "Cancel keeps 3, Confirm leaves 0, 0 native dialogs", f"after_cancel={after_cancel}, after_confirm={after_confirm}, no_native_dialogs={no_native_dialogs}", "PASS" if (after_cancel == 3 and after_confirm == 0 and no_native_dialogs) else "FAIL")
        finally:
            ctx.close()

    # ------------------------------------------------------------------
    # TPL-01..TPL-03 Templates
    # ------------------------------------------------------------------
    def flow_templates(self) -> None:
        ctx, page, errors = self.new_context(1280, 800)
        try:
            self.goto_hash(page, "/templates")
            initial = page.locator("#templates-grid article.card").count()
            self.record("TPL-01", "Starter 2 templates present", "Open #/templates", "2 starter templates", f"{initial} templates", "PASS" if initial == 2 else "FAIL")

            # TPL-02: Load Template IAA 1.0 mM -> pre-fills Molarity -> 17.518 mg
            iaa_card = page.locator("#templates-grid article.card", has_text="IAA Plant Growth Stock")
            iaa_card.locator("[data-action='load-template']").click()
            page.wait_for_timeout(200)
            on_molarity = "#/molarity" in page.url
            mg_val = page.locator("#molarity-result-panel .result-tile .result-value").first.inner_text()
            self.record("TPL-02", "Load IAA template pre-fills Molarity -> 17.518 mg", "Click Load Template on IAA", "Routes to #/molarity with 17.518 mg", f"on_molarity={on_molarity}, mg={mg_val.strip()}", "PASS" if (on_molarity and "17.518" in mg_val) else "FAIL")

            # TPL-03: Save & delete custom template
            page.click("#molarity-result-panel [data-action='save-result']")
            page.wait_for_selector("#save-calc-form", timeout=5000)
            page.fill("#save-title", "QA Temp Template")
            page.check("#save-as-template")
            page.click("button[form='save-calc-form'][type='submit']")
            page.wait_for_timeout(200)
            self.goto_hash(page, "/templates")
            after_add = page.locator("#templates-grid article.card").count()
            custom_card = page.locator("#templates-grid article.card", has_text="QA Temp Template")
            custom_card.locator("[data-action='confirm-delete-template']").click()
            page.wait_for_selector("[data-action='delete-template-yes']", timeout=5000)
            page.click("[data-action='delete-template-yes']")
            page.wait_for_timeout(200)
            after_del = page.locator("#templates-grid article.card").count()
            self.record("TPL-03", "Save & delete custom template", "Save with checkbox, then delete", "Count 3 after add, 2 after delete", f"after_add={after_add}, after_del={after_del}", "PASS" if (after_add == 3 and after_del == 2) else "FAIL")
        finally:
            ctx.close()

    # ------------------------------------------------------------------
    # SET-01..SET-04 Profile & Settings
    # ------------------------------------------------------------------
    def flow_settings(self) -> None:
        ctx, page, errors = self.new_context(1280, 800)
        try:
            self.goto_hash(page, "/profile")
            # SET-01: edit researcher name & role persists in header
            page.fill("#set-name", "Dr. QA Researcher")
            page.fill("#set-role", "Molecular Bench")
            page.click("#profile-form button[type='submit']")
            page.wait_for_timeout(200)
            header_name = page.locator(".profile-name").inner_text()
            page.reload(wait_until="networkidle")
            page.wait_for_selector(".profile-name", timeout=10000)
            persisted_name = page.locator(".profile-name").inner_text()
            self.record("SET-01", "Researcher name & role persist across reload", "Update name='Dr. QA Researcher', reload", "Persisted in header", f"before={header_name}, after_reload={persisted_name}", "PASS" if "Dr. QA Researcher" in persisted_name else "FAIL")

            # SET-02: Dark mode ON -> screenshot -> reload stays dark -> OFF
            page.locator("label.switch").click()
            page.wait_for_timeout(200)
            dark_on = page.evaluate("() => document.documentElement.getAttribute('data-theme')") == "dark"
            page.screenshot(path=str(self.screenshots_dir / "desktop_dark_profile.png"), full_page=True)
            page.reload(wait_until="networkidle")
            page.wait_for_selector("#dark-mode-toggle", timeout=10000)
            dark_persisted = page.evaluate("() => document.documentElement.getAttribute('data-theme')") == "dark"
            page.locator("label.switch").click()
            page.wait_for_timeout(150)
            dark_off = page.evaluate("() => document.documentElement.getAttribute('data-theme')") != "dark"
            self.record("SET-02", "Dark mode toggle persists across reload", "ON -> reload -> OFF", "ON=dark, reloaded=dark, OFF=light", f"on={dark_on}, persisted={dark_persisted}, off={dark_off}", "PASS" if (dark_on and dark_persisted and dark_off) else "FAIL")

            # SET-03: Default Volume Unit 'L' reflected in Molarity
            page.select_option("#set-vol-unit", "L")
            page.click("#profile-form button[type='submit']")
            page.wait_for_timeout(180)
            self.goto_hash(page, "/molarity")
            mol_unit = page.locator("#mol-unit").input_value()
            self.record("SET-03", "Default Volume Unit 'L' applies to Molarity", "Change default volume unit to L", "Molarity unit selector = 'L'", f"mol_unit={mol_unit}", "PASS" if mol_unit == "L" else "FAIL")

            # SET-04: Test Backend Connection shows honest live or offline API/MySQL status
            self.goto_hash(page, "/profile")
            page.click("[data-action='test-connection']")
            page.wait_for_timeout(600)
            status_text = page.locator("#connection-status-table").inner_text()
            if self.db_live:
                honest = "Online" in status_text and "Connected" in status_text and "Not Connected" not in status_text
                self.record(
                    "SET-04",
                    "Test Backend Connection reports live API & MySQL 8.x state",
                    "Click Test Backend Connection (MySQL live)",
                    "FastAPI Online, MySQL Connected (8.x)",
                    status_text.replace("\n", " | "),
                    "PASS" if honest else "FAIL",
                )
            else:
                honest = "Not Connected" in status_text and "Online" in status_text
                self.record(
                    "SET-04",
                    "Test Backend Connection reports honest API/MySQL state",
                    "Click Test Backend Connection (MySQL offline)",
                    "FastAPI Online, MySQL Not Connected",
                    status_text.replace("\n", " | "),
                    "PASS" if honest else "FAIL",
                )
        finally:
            ctx.close()

    # ------------------------------------------------------------------
    # UI-01..UI-04 Responsive, PDF Export & XSS Safety
    # ------------------------------------------------------------------
    def flow_ui_responsive_pdf_xss(self) -> None:
        # UI-01: Desktop 1280x800 & Tablet 900x800
        ctx_tab, page_tab, err_tab = self.new_context(900, 800)
        try:
            self.goto_hash(page_tab, "/home")
            overflow_tab = page_tab.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 1")
            sidebar_w_tab = page_tab.evaluate("() => document.querySelector('.sidebar')?.getBoundingClientRect().width || 0")
            page_tab.screenshot(path=str(self.screenshots_dir / "tablet_home.png"), full_page=True)
            self.record("UI-01", "Tablet 900x800 compact rail & no horizontal overflow", "Viewport 900x800", "No overflow, compact sidebar", f"overflow={overflow_tab}, sidebar_w={sidebar_w_tab:.0f}px", "PASS" if (not overflow_tab and 60 <= sidebar_w_tab <= 100) else "FAIL")
        finally:
            ctx_tab.close()

        # UI-02: Mobile 390x844 bottom nav & zero horizontal overflow
        ctx_mob, page_mob, err_mob = self.new_context(390, 844)
        try:
            self.goto_hash(page_mob, "/home")
            overflow_mob = page_mob.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 1")
            bottom_nav_vis = page_mob.locator(".bottom-nav").is_visible()
            page_mob.screenshot(path=str(self.screenshots_dir / "mobile_home.png"), full_page=True)
            self.record("UI-02", "Mobile 390x844 bottom nav & zero overflow", "Viewport 390x844", "Bottom nav visible, no horizontal overflow", f"overflow={overflow_mob}, bottom_nav={bottom_nav_vis}", "PASS" if (not overflow_mob and bottom_nav_vis) else "FAIL")
        finally:
            ctx_mob.close()

        # UI-03: Export PDF populates #print-report letterhead & renders print media preview
        ctx_pdf, page_pdf, err_pdf = self.new_context(1280, 800)
        try:
            page_pdf.add_init_script("window.__printCalled = 0; window.print = () => { window.__printCalled += 1; };")
            self.goto_hash(page_pdf, "/results")
            page_pdf.click("[data-action='export-pdf']")
            page_pdf.wait_for_timeout(300)
            print_calls = page_pdf.evaluate("() => window.__printCalled")
            print_html = page_pdf.locator("#print-report").inner_html()
            has_letterhead = "LaboraX" in print_html and "Scientific Laboratory Calculation Report" in print_html
            page_pdf.emulate_media(media="print")
            page_pdf.wait_for_timeout(120)
            page_pdf.screenshot(path=str(self.screenshots_dir / "print_report_preview.png"), full_page=True)
            self.record("UI-03", "Export PDF populates #print-report & calls window.print()", "Click Export as PDF on #/results", "Letterhead rendered & window.print invoked", f"print_calls={print_calls}, has_letterhead={has_letterhead}", "PASS" if (print_calls == 1 and has_letterhead) else "FAIL")
        finally:
            ctx_pdf.close()

        # UI-04: XSS payload neutralized in custom chemical & history notes
        ctx_xss, page_xss, err_xss = self.new_context(1280, 800)
        try:
            payload = "<script>window.__xss=1;alert(1)</script>"
            self.goto_hash(page_xss, "/database")
            page_xss.click("[data-action='open-add-chemical']")
            page_xss.wait_for_selector("#add-chem-form", timeout=5000)
            page_xss.fill("#cc-name", payload)
            page_xss.fill("#cc-formula", "CH4")
            page_xss.fill("#cc-mw", "16.04")
            page_xss.click("button[form='add-chem-form'][type='submit']")
            page_xss.wait_for_timeout(200)
            xss_fired = page_xss.evaluate("() => Boolean(window.__xss)")
            raw_text_shown = payload in page_xss.locator("#db-grid").inner_text()
            dialogs_zero = len(err_xss["dialogs"]) == 0
            self.record(
                "UI-04",
                "XSS payload escaped as harmless text",
                payload,
                "0 script execution, 0 alert dialogs, literal text visible",
                f"xss_fired={xss_fired}, raw_text_shown={raw_text_shown}, dialogs={err_xss['dialogs']}",
                "PASS" if (not xss_fired and raw_text_shown and dialogs_zero) else "FAIL",
            )
        finally:
            ctx_xss.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="LaboraX Playwright E2E suite")
    parser.add_argument("--base-url", default=None, help="Existing server base URL (spawns ephemeral uvicorn if omitted)")
    args = parser.parse_args()

    report_dir = Path(os.environ.get("LABORAX_REPORT_DIR") or str(DEFAULT_REPORT_DIR))
    report_dir.mkdir(parents=True, exist_ok=True)
    screenshots_dir = report_dir / "screenshots"

    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))

    server_proc: subprocess.Popen[str] | None = None
    base_url = args.base_url
    started = time.monotonic()
    cases: list[dict[str, Any]] = []
    db_live = False
    mysql_snapshot: dict[str, Any] | None = None

    try:
        if not base_url:
            port = find_free_port()
            base_url = f"http://127.0.0.1:{port}"
            server_proc = start_ephemeral_server(port)
            wait_for_server(base_url, timeout_s=15.0)
        else:
            base_url = base_url.rstrip("/")

        db_live = probe_db_live(base_url)
        if db_live:
            mysql_snapshot = snapshot_mysql_state()
            print(
                "Live MySQL detected — snapshot saved "
                f"(history={len(mysql_snapshot['history'])}, chemicals={len(mysql_snapshot['chemicals'])}, "
                f"templates={len(mysql_snapshot['templates'])}, settings={1 if mysql_snapshot['settings'] else 0})"
            )

        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            try:
                runner = E2ERunner(browser, base_url, vectors, screenshots_dir, db_live=db_live)
                runner.run_all()
                cases = runner.cases
            finally:
                browser.close()
    finally:
        if mysql_snapshot is not None:
            try:
                counts = restore_mysql_state(mysql_snapshot)
                print(
                    "MySQL restored cleanly: "
                    f"calculation_history={counts['calculation_history']}, "
                    f"chemicals={counts['chemicals']}, "
                    f"saved_templates={counts['saved_templates']}, "
                    f"user_settings={counts['user_settings']}"
                )
            except Exception as exc:
                print(f"WARNING: failed to restore MySQL snapshot: {type(exc).__name__}")
        if server_proc is not None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server_proc.kill()
        duration_s = round(time.monotonic() - started, 3)
        report_path = report_dir / "layer_e2e.json"
        report_path.write_text(
            json.dumps({"layer": "e2e", "duration_s": duration_s, "cases": cases}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    passed = sum(1 for c in cases if c["status"] == "PASS")
    failed = sum(1 for c in cases if c["status"] == "FAIL")
    skipped = sum(1 for c in cases if c["status"] == "SKIP")
    print(f"E2E Playwright complete: {passed} PASS, {failed} FAIL, {skipped} SKIP in {duration_s:.2f}s")
    for c in cases:
        if c["status"] != "PASS":
            print(f"  [{c['status']}] {c['id']}: {c['feature']} -> actual={c['actual']} notes={c['notes']}")
    return 0 if failed == 0 and passed > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
