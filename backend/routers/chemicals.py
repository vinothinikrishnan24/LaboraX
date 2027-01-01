"""Chemical database CRUD API endpoints."""

from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.chemical import Chemical
from backend.schemas.records import (
    ChemicalCreate,
    ChemicalFavoriteUpdate,
    ChemicalResponse,
)

router = APIRouter(prefix="/chemicals", tags=["chemicals"])


@router.get("", response_model=list[ChemicalResponse])
def list_chemicals(
    q: str | None = Query(default=None, description="Search name, short name, formula, or CAS"),
    category: str | None = Query(default=None, description="Filter by chemical category"),
    favorites: bool | None = Query(default=None, description="Filter favorite chemicals only"),
    db: Session = Depends(get_db),
) -> list[Chemical]:
    """List chemicals with optional search, category, and favorites filters."""
    stmt = select(Chemical)

    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Chemical.name.ilike(pattern),
                Chemical.short_name.ilike(pattern),
                Chemical.formula.ilike(pattern),
                Chemical.formula_display.ilike(pattern),
                Chemical.cas_number.ilike(pattern),
            )
        )

    if category and category.strip() and category.strip().lower() != "all":
        stmt = stmt.where(Chemical.category == category.strip())

    if favorites is True:
        stmt = stmt.where(Chemical.is_favorite.is_(True))

    stmt = stmt.order_by(Chemical.is_favorite.desc(), Chemical.name.asc())
    return list(db.scalars(stmt).all())


@router.get("/{chemical_id}", response_model=ChemicalResponse)
def get_chemical(chemical_id: int, db: Session = Depends(get_db)) -> Chemical:
    """Fetch a single chemical record by ID."""
    chemical = db.get(Chemical, chemical_id)
    if chemical is None:
        raise HTTPException(status_code=404, detail="Chemical not found.")
    return chemical


@router.post("", response_model=ChemicalResponse, status_code=status.HTTP_201_CREATED)
def create_chemical(payload: ChemicalCreate, db: Session = Depends(get_db)) -> Chemical:
    """Create a custom chemical entry."""
    eq_weight = payload.eq_weight
    if eq_weight is None and payload.n_factor is not None:
        eq_weight = round(payload.molecular_weight / payload.n_factor, 4)

    cas_number = payload.cas_number.strip() if payload.cas_number and payload.cas_number.strip() else None

    chemical = Chemical(
        name=payload.name.strip(),
        short_name=payload.short_name.strip() if payload.short_name and payload.short_name.strip() else None,
        formula=payload.formula.strip(),
        formula_display=(payload.formula_display or payload.formula).strip(),
        cas_number=cas_number,
        category=payload.category.strip(),
        description=payload.description.strip() if payload.description else None,
        molecular_weight=Decimal(str(payload.molecular_weight)),
        n_factor=Decimal(str(payload.n_factor)) if payload.n_factor is not None else None,
        n_factor_note=payload.n_factor_note.strip() if payload.n_factor_note else None,
        eq_weight=Decimal(str(eq_weight)) if eq_weight is not None else None,
        source_name=payload.source_name.strip() or "Custom Entry",
        source_citation=payload.source_citation.strip() if payload.source_citation else None,
        is_verified=False,
        is_favorite=payload.is_favorite,
        is_custom=True,
    )
    db.add(chemical)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A chemical with this CAS number already exists.",
        ) from exc
    db.refresh(chemical)
    return chemical


@router.patch("/{chemical_id}/favorite", response_model=ChemicalResponse)
def toggle_chemical_favorite(
    chemical_id: int,
    payload: ChemicalFavoriteUpdate | None = None,
    db: Session = Depends(get_db),
) -> Chemical:
    """Set or toggle a chemical's favorite status."""
    chemical = db.get(Chemical, chemical_id)
    if chemical is None:
        raise HTTPException(status_code=404, detail="Chemical not found.")

    if payload is not None and payload.is_favorite is not None:
        chemical.is_favorite = payload.is_favorite
    else:
        chemical.is_favorite = not chemical.is_favorite

    db.commit()
    db.refresh(chemical)
    return chemical
