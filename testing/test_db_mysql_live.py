"""LaboraX live MySQL 8.x integration test (DB-05).

Reads credentials strictly from backend/.env via backend.database (no hardcoded passwords).
Cleanly skips and emits status='SKIP' when MySQL is not installed or unreachable.
When live MySQL 8.x is reachable, verifies version, schema, seed counts, and performs a
round-trip insert/read/update/delete inside a rolled-back transaction so `laborax` stays clean.
"""

from __future__ import annotations

import json
import os
import sys
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TESTING_DIR = Path(__file__).resolve().parent
DEFAULT_REPORT_DIR = TESTING_DIR / "reports"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import check_db_connection, engine  # noqa: E402
from backend.models import CalculationHistory, Chemical, SavedTemplate  # noqa: E402

SKIP_REASON = (
    "MySQL 8.x not installed or unreachable — run after installing MySQL Workbench and importing schema.sql"
)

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


@pytest.fixture(scope="module", autouse=True)
def _report_lifecycle():
    global _SUITE_START
    _CASES.clear()
    _SUITE_START = time.monotonic()
    yield
    _write_layer_report("db_mysql_live", time.monotonic() - _SUITE_START, _CASES)


def test_db_05_mysql_live_connection_and_schema() -> None:
    status = check_db_connection()
    if not status.get("connected"):
        _CASES.append(
            {
                "id": "DB-05",
                "layer": "db_mysql_live",
                "feature": "Live MySQL 8.x Schema, Seeds & Rollback CRUD",
                "input": "backend/.env DB_* connection",
                "expected": "MySQL 8.x connected, 4 tables, seeds intact, rolled-back CRUD passes",
                "actual": "SKIP — MySQL unreachable",
                "status": "SKIP",
                "notes": SKIP_REASON,
            }
        )
        pytest.skip(SKIP_REASON)

    version = str(status.get("version") or "")
    expected_tables = {"chemicals", "calculation_history", "saved_templates", "user_settings"}
    roundtrip_ok = False
    utf8_ok = False
    utf8_issues: list[str] = []
    counts_after: dict[str, int] = {}

    with engine.connect() as conn:
        tables = {row[0] for row in conn.execute(text("SHOW TABLES")).fetchall()}
        counts_before = {
            "chemicals": int(conn.execute(text("SELECT COUNT(*) FROM chemicals")).scalar_one()) if "chemicals" in tables else 0,
            "calculation_history": int(conn.execute(text("SELECT COUNT(*) FROM calculation_history")).scalar_one()) if "calculation_history" in tables else 0,
            "saved_templates": int(conn.execute(text("SELECT COUNT(*) FROM saved_templates")).scalar_one()) if "saved_templates" in tables else 0,
            "user_settings": int(conn.execute(text("SELECT COUNT(*) FROM user_settings WHERE id = 1")).scalar_one()) if "user_settings" in tables else 0,
        }

        if expected_tables.issubset(tables):
            # Verify live UTF-8 / Unicode seed integrity (guards against ANSI/mojibake '?' corruption).
            chem_rows = conn.execute(text("SELECT name, formula_display FROM chemicals")).fetchall()
            chem_map = {row[0]: row[1] for row in chem_rows}
            if chem_map.get("Sulfuric Acid") != "H₂SO₄":
                utf8_issues.append(f"Sulfuric Acid formula_display={chem_map.get('Sulfuric Acid')!r}")
            if chem_map.get("Indole-3-acetic Acid") != "C₁₀H₉NO₂":
                utf8_issues.append(f"Indole-3-acetic Acid formula_display={chem_map.get('Indole-3-acetic Acid')!r}")
            chem_q = [name for name, fd in chem_rows if fd and "?" in fd]
            if chem_q:
                utf8_issues.append(f"chemicals.formula_display contains '?' in {len(chem_q)} rows")

            tpl_rows = conn.execute(text("SELECT name, summary_text FROM saved_templates")).fetchall()
            bad_tpl = [name for name, summary in tpl_rows if not summary or "·" not in summary or "?" in summary]
            if bad_tpl:
                utf8_issues.append(f"saved_templates.summary_text missing '·' or has '?' in {bad_tpl}")

            hist_rows = conn.execute(
                text("SELECT title, formula_display, CAST(result_json AS CHAR), CAST(steps_json AS CHAR) FROM calculation_history")
            ).fetchall()
            bad_hist_fd = [title for title, fd, _rj, _sj in hist_rows if fd and "?" in fd]
            if bad_hist_fd:
                utf8_issues.append(f"calculation_history.formula_display contains '?' in {bad_hist_fd}")
            combined_hist = " ".join(f"{title} {fd or ''} {rj or ''} {sj or ''}" for title, fd, rj, sj in hist_rows)
            if "µg" not in combined_hist:
                utf8_issues.append("calculation_history missing 'µg'")
            if "H₂SO₄" not in combined_hist:
                utf8_issues.append("calculation_history missing 'H₂SO₄'")

            utf8_ok = len(utf8_issues) == 0

            # End autobegin read transaction before starting an explicit outer rollback tx.
            conn.rollback()
            tx = conn.begin()
            session = Session(bind=conn, join_transaction_mode="create_savepoint")
            try:
                temp_chem = Chemical(
                    name="__laborax_live_probe__",
                    formula="H2O",
                    formula_display="H₂O",
                    cas_number=None,
                    category="Probe",
                    molecular_weight=Decimal("18.0150"),
                    source_name="Test Probe",
                    is_verified=False,
                    is_favorite=False,
                    is_custom=True,
                )
                session.add(temp_chem)
                session.flush()

                temp_hist = CalculationHistory(
                    calc_type="molarity",
                    title="__laborax_live_probe_hist__",
                    chemical_id=temp_chem.id,
                    chemical_name=temp_chem.name,
                    formula_display=temp_chem.formula_display,
                    inputs_json={"molarity": 0.1, "volume": 100, "volume_unit": "mL"},
                    result_value=Decimal("0.180150"),
                    result_unit="g",
                    secondary_value="100 mL",
                    result_json={"mass_g": 0.18015},
                    steps_json=[{"step": 1, "title": "Probe", "expression": "ok", "result": "ok"}],
                    notes="temporary rollback probe",
                )
                temp_tpl = SavedTemplate(
                    name="__laborax_live_probe_tpl__",
                    calc_type="molarity",
                    chemical_id=temp_chem.id,
                    summary_text="0.18015 g in 100 mL",
                    inputs_json={"molarity": 0.1, "volume": 100, "volume_unit": "mL"},
                    is_bookmarked=False,
                )
                session.add_all([temp_hist, temp_tpl])
                session.flush()

                fetched_hist = session.get(CalculationHistory, temp_hist.id)
                fetched_tpl = session.get(SavedTemplate, temp_tpl.id)
                assert fetched_hist is not None and fetched_hist.chemical_id == temp_chem.id
                assert fetched_tpl is not None and fetched_tpl.chemical_id == temp_chem.id

                fetched_hist.notes = "updated inside rollback tx"
                session.flush()
                assert session.get(CalculationHistory, temp_hist.id).notes == "updated inside rollback tx"  # type: ignore[union-attr]

                session.delete(fetched_hist)
                session.delete(fetched_tpl)
                session.delete(temp_chem)
                session.flush()
                roundtrip_ok = True
            finally:
                session.close()
                tx.rollback()

            counts_after = {
                "chemicals": int(conn.execute(text("SELECT COUNT(*) FROM chemicals")).scalar_one()),
                "calculation_history": int(conn.execute(text("SELECT COUNT(*) FROM calculation_history")).scalar_one()),
                "saved_templates": int(conn.execute(text("SELECT COUNT(*) FROM saved_templates")).scalar_one()),
                "user_settings": int(conn.execute(text("SELECT COUNT(*) FROM user_settings WHERE id = 1")).scalar_one()),
            }

    ok = (
        version.startswith("8.")
        and expected_tables.issubset(tables)
        and counts_before["chemicals"] >= 36
        and counts_before["user_settings"] == 1
        and counts_before["saved_templates"] >= 2
        and counts_before["calculation_history"] >= 2
        and utf8_ok
        and roundtrip_ok
        and counts_before == counts_after
    )
    _CASES.append(
        {
            "id": "DB-05",
            "layer": "db_mysql_live",
            "feature": "Live MySQL 8.x Schema, Seeds, UTF-8 Integrity & Rollback CRUD",
            "input": "backend/.env DB_* connection (no secrets logged)",
            "expected": "MySQL 8.x, 4 tables, seeds intact, valid UTF-8 (H₂SO₄, C₁₀H₉NO₂, ·, µg; 0 '?'), rolled-back CRUD clean",
            "actual": (
                f"version={version}, tables={sorted(tables)}, "
                f"counts_before={counts_before}, counts_after={counts_after}, "
                f"utf8_ok={utf8_ok}, roundtrip_ok={roundtrip_ok}"
            ),
            "status": "PASS" if ok else "FAIL",
            "notes": (
                "Verified live MySQL 8.x UTF-8 integrity and ORM CRUD inside a rolled-back transaction; database rows left unchanged."
                if utf8_ok
                else f"UTF-8 integrity issues: {'; '.join(utf8_issues)}"
            ),
        }
    )
    assert ok, f"DB-05 failed: utf8_issues={utf8_issues}, counts_before={counts_before}, counts_after={counts_after}"
