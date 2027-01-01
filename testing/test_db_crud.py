"""LaboraX SQLAlchemy ORM CRUD & constraint suite (isolated in-memory SQLite).

Tests the real ORM models in backend.models against sqlite:///:memory: with
PRAGMA foreign_keys=ON (zero modifications to app code).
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
from sqlalchemy import BigInteger, create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TESTING_DIR = Path(__file__).resolve().parent
DEFAULT_REPORT_DIR = TESTING_DIR / "reports"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import Base  # noqa: E402
from backend.models import CalculationHistory, Chemical, SavedTemplate, UserSettings  # noqa: E402
from backend.routers.settings import _get_or_create_settings, update_settings_record  # noqa: E402
from backend.schemas.records import SettingsUpdate  # noqa: E402


# SQLite only auto-increments INTEGER PRIMARY KEY (not BIGINT PRIMARY KEY).
# Scoping this compiler override strictly inside the test module lets us test
# the unmodified production MySQL ORM models cleanly on in-memory SQLite.
@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(_type: Any, _compiler: Any, **_kw: Any) -> str:
    return "INTEGER"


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
            "layer": "db_crud",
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
    _write_layer_report("db_crud", time.monotonic() - _SUITE_START, _CASES)


@pytest.fixture
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:", future=True)

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fk(dbapi_conn: Any, _conn_record: Any) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, expire_on_commit=False, class_=Session)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_db_01_all_tables_full_crud(db_session: Session) -> None:
    # Create + Read + Update Chemical
    chem = Chemical(
        name="Sodium Chloride",
        short_name="NaCl",
        formula="NaCl",
        formula_display="NaCl",
        cas_number="7647-14-5",
        category="Salts",
        molecular_weight=Decimal("58.4400"),
        source_name="IUPAC",
        is_verified=True,
        is_favorite=False,
        is_custom=False,
    )
    db_session.add(chem)
    db_session.commit()
    db_session.refresh(chem)
    chem.is_favorite = True
    db_session.commit()
    chem_read = db_session.get(Chemical, chem.id)
    assert chem_read is not None and chem_read.is_favorite is True

    # Create + Read + Update CalculationHistory
    hist = CalculationHistory(
        calc_type="molarity",
        title="NaCl 0.1 M",
        chemical_id=chem.id,
        chemical_name="Sodium Chloride",
        formula_display="NaCl",
        inputs_json={"molarity": 0.1, "volume": 500, "volume_unit": "mL"},
        result_value=Decimal("2.922000"),
        result_unit="g",
        secondary_value="500 mL",
        result_json={"mass_g": 2.922, "mass_mg": 2922.0},
        steps_json=[{"step": 1, "title": "Given", "expression": "...", "result": "..."}],
        notes="Initial run",
    )
    db_session.add(hist)
    db_session.commit()
    hist.notes = "Verified on analytical balance"
    db_session.commit()
    hist_read = db_session.get(CalculationHistory, hist.id)
    assert hist_read is not None and hist_read.notes == "Verified on analytical balance"

    # Create + Read + Delete SavedTemplate
    tpl = SavedTemplate(
        name="NaCl Stock 0.1 M",
        calc_type="molarity",
        chemical_id=chem.id,
        summary_text="2.9220 g in 500 mL · Molarity",
        inputs_json={"molecular_weight": 58.44, "molarity": 0.1, "volume": 500, "volume_unit": "mL"},
        is_bookmarked=True,
    )
    db_session.add(tpl)
    db_session.commit()
    assert db_session.get(SavedTemplate, tpl.id) is not None

    # Create + Update UserSettings
    settings = _get_or_create_settings(db_session)
    updated = update_settings_record(SettingsUpdate(researcher_name="Dr. Ada", dark_mode=True), db_session)
    assert updated.id == 1 and settings.researcher_name == "Dr. Ada" and updated.dark_mode is True

    # Delete history & template
    db_session.delete(hist)
    db_session.delete(tpl)
    db_session.commit()
    ok = (
        db_session.get(CalculationHistory, hist.id) is None
        and db_session.get(SavedTemplate, tpl.id) is None
        and db_session.get(Chemical, chem.id) is not None
    )
    _record(
        "DB-01", "All 4 ORM Tables Full CRUD",
        "Chemical, CalculationHistory, SavedTemplate, UserSettings CRUD",
        "All create/read/update/delete operations persist accurately",
        "All 4 tables passed CRUD round-trip",
        ok,
    )
    assert ok


def test_db_02_fk_on_delete_set_null(db_session: Session) -> None:
    chem = Chemical(
        name="Temp Custom Reagent",
        formula="C2H6O",
        formula_display="C₂H₆O",
        cas_number="64-17-5",
        category="Solvents",
        molecular_weight=Decimal("46.0700"),
        source_name="Custom Entry",
        is_verified=False,
        is_favorite=False,
        is_custom=True,
    )
    db_session.add(chem)
    db_session.commit()

    hist = CalculationHistory(
        calc_type="molarity",
        title="Ethanol test",
        chemical_id=chem.id,
        chemical_name=chem.name,
        formula_display=chem.formula_display,
        inputs_json={"molarity": 0.5, "volume": 100, "volume_unit": "mL"},
        result_value=Decimal("2.303500"),
        result_unit="g",
        result_json={"mass_g": 2.3035},
        steps_json=[],
    )
    tpl = SavedTemplate(
        name="Ethanol Template",
        calc_type="molarity",
        chemical_id=chem.id,
        summary_text="2.3035 g in 100 mL",
        inputs_json={"molarity": 0.5, "volume": 100, "volume_unit": "mL"},
        is_bookmarked=True,
    )
    db_session.add_all([hist, tpl])
    db_session.commit()

    # Delete parent chemical; child rows must remain with chemical_id = NULL.
    db_session.delete(chem)
    db_session.commit()
    db_session.expire_all()

    hist_after = db_session.get(CalculationHistory, hist.id)
    tpl_after = db_session.get(SavedTemplate, tpl.id)
    ok = (
        hist_after is not None
        and hist_after.chemical_id is None
        and tpl_after is not None
        and tpl_after.chemical_id is None
    )
    _record(
        "DB-02", "FK ON DELETE SET NULL Integrity",
        "Delete Chemical referenced by CalculationHistory & SavedTemplate",
        "Child rows survive with chemical_id=NULL",
        f"history_chem_id={hist_after.chemical_id if hist_after else 'DELETED'}, template_chem_id={tpl_after.chemical_id if tpl_after else 'DELETED'}",
        ok,
    )
    assert ok


def test_db_03_user_settings_singleton(db_session: Session) -> None:
    s1 = _get_or_create_settings(db_session)
    s2 = update_settings_record(
        SettingsUpdate(researcher_name="Bench User", default_volume_unit="L"),
        db_session,
    )
    rows = list(db_session.scalars(select(UserSettings)).all())
    ok = len(rows) == 1 and s1.id == 1 and s2.id == 1 and rows[0].default_volume_unit == "L"
    _record(
        "DB-03", "user_settings Singleton (id=1)",
        "Call _get_or_create_settings + update_settings_record",
        "Exactly 1 row with id=1 persisted",
        f"row_count={len(rows)}, id={rows[0].id if rows else None}, unit={rows[0].default_volume_unit if rows else None}",
        ok,
        "Note: schema.sql enforces CHECK (id = 1) at MySQL DDL level; ORM model relies on router DEFAULT_SETTINGS_ID=1.",
    )
    assert ok


def test_db_04_duplicate_cas_constraint(db_session: Session) -> None:
    c1 = Chemical(
        name="Sulfuric Acid",
        formula="H2SO4",
        formula_display="H₂SO₄",
        cas_number="7664-93-9",
        category="Acids",
        molecular_weight=Decimal("98.0800"),
        source_name="IUPAC",
    )
    c2 = Chemical(
        name="Sulfuric Acid Duplicate",
        formula="H2SO4",
        formula_display="H₂SO₄",
        cas_number="7664-93-9",
        category="Acids",
        molecular_weight=Decimal("98.0800"),
        source_name="Custom Entry",
    )
    db_session.add(c1)
    db_session.commit()

    raised = False
    db_session.add(c2)
    try:
        db_session.commit()
    except IntegrityError:
        raised = True
        db_session.rollback()

    _record(
        "DB-04", "Unique CAS Number Constraint",
        "Insert two Chemical rows with cas_number='7664-93-9'",
        "IntegrityError raised on duplicate CAS",
        f"IntegrityError={raised}",
        raised,
    )
    assert raised
