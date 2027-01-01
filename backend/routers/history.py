"""Calculation history CRUD API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.history import CalculationHistory
from backend.schemas.records import (
    DeleteResponse,
    HistoryCreate,
    HistoryResponse,
    HistoryUpdate,
)

router = APIRouter(prefix="/history", tags=["history"])


@router.get("", response_model=list[HistoryResponse])
def list_history(
    q: str | None = Query(default=None, description="Search title, chemical name, formula, or notes"),
    calc_type: str | None = Query(
        default=None,
        description="Filter by calc type: molarity, normality, mass, volume, or mass_volume",
    ),
    db: Session = Depends(get_db),
) -> list[CalculationHistory]:
    """Return calculation history ordered newest-first."""
    stmt = select(CalculationHistory)

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                CalculationHistory.title.ilike(pattern),
                CalculationHistory.chemical_name.ilike(pattern),
                CalculationHistory.formula_display.ilike(pattern),
                CalculationHistory.notes.ilike(pattern),
            )
        )

    if calc_type and calc_type.strip() and calc_type.strip().lower() != "all":
        ct = calc_type.strip().lower()
        if ct in ("mass_volume", "mass & volume", "conversions", "conversion"):
            stmt = stmt.where(CalculationHistory.calc_type.in_(("mass", "volume")))
        elif ct in ("molarity", "normality", "mass", "volume"):
            stmt = stmt.where(CalculationHistory.calc_type == ct)
        else:
            raise HTTPException(status_code=422, detail="Invalid calc_type filter.")

    stmt = stmt.order_by(CalculationHistory.created_at.desc(), CalculationHistory.id.desc())
    return list(db.scalars(stmt).all())


@router.post("", response_model=HistoryResponse, status_code=status.HTTP_201_CREATED)
def create_history(payload: HistoryCreate, db: Session = Depends(get_db)) -> CalculationHistory:
    """Save a new calculation record to the lab logbook."""
    record = CalculationHistory(
        calc_type=payload.calc_type,
        title=payload.title.strip(),
        chemical_id=payload.chemical_id,
        chemical_name=payload.chemical_name.strip() if payload.chemical_name else None,
        formula_display=payload.formula_display.strip() if payload.formula_display else None,
        inputs_json=payload.inputs_json,
        result_value=payload.result_value,
        result_unit=payload.result_unit.strip(),
        secondary_value=payload.secondary_value.strip() if payload.secondary_value else None,
        result_json=payload.result_json,
        steps_json=payload.steps_json,
        notes=payload.notes,
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Referenced chemical_id does not exist or payload violates constraints.",
        ) from exc
    db.refresh(record)
    return record


@router.get("/{history_id}", response_model=HistoryResponse)
def get_history_item(history_id: int, db: Session = Depends(get_db)) -> CalculationHistory:
    """Fetch a single saved calculation record."""
    record = db.get(CalculationHistory, history_id)
    if record is None:
        raise HTTPException(status_code=404, detail="History record not found.")
    return record


@router.put("/{history_id}", response_model=HistoryResponse)
def update_history_item(
    history_id: int,
    payload: HistoryUpdate,
    db: Session = Depends(get_db),
) -> CalculationHistory:
    """Update an existing calculation history record."""
    record = db.get(CalculationHistory, history_id)
    if record is None:
        raise HTTPException(status_code=404, detail="History record not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str) and field in ("title", "chemical_name", "formula_display", "result_unit", "secondary_value"):
            value = value.strip()
        setattr(record, field, value)

    db.commit()
    db.refresh(record)
    return record


@router.delete("/{history_id}", response_model=DeleteResponse)
def delete_history_item(history_id: int, db: Session = Depends(get_db)) -> DeleteResponse:
    """Delete a single calculation history record."""
    record = db.get(CalculationHistory, history_id)
    if record is None:
        raise HTTPException(status_code=404, detail="History record not found.")
    db.delete(record)
    db.commit()
    return DeleteResponse(deleted=True, id=history_id)


@router.delete("", response_model=DeleteResponse)
def clear_history(db: Session = Depends(get_db)) -> DeleteResponse:
    """Delete all calculation history records."""
    result = db.execute(delete(CalculationHistory))
    db.commit()
    return DeleteResponse(deleted=True, count=int(result.rowcount or 0))
