"""Saved calculation templates CRUD API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.template import SavedTemplate
from backend.schemas.records import DeleteResponse, TemplateCreate, TemplateResponse

router = APIRouter(prefix="/templates", tags=["templates"])


@router.get("", response_model=list[TemplateResponse])
def list_templates(
    q: str | None = Query(default=None, description="Optional search by name or summary"),
    db: Session = Depends(get_db),
) -> list[SavedTemplate]:
    """List saved calculation templates ordered newest-first."""
    stmt = select(SavedTemplate)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                SavedTemplate.name.ilike(pattern),
                SavedTemplate.summary_text.ilike(pattern),
            )
        )
    stmt = stmt.order_by(SavedTemplate.is_bookmarked.desc(), SavedTemplate.created_at.desc(), SavedTemplate.id.desc())
    return list(db.scalars(stmt).all())


@router.post("", response_model=TemplateResponse, status_code=status.HTTP_201_CREATED)
def create_template(payload: TemplateCreate, db: Session = Depends(get_db)) -> SavedTemplate:
    """Create a reusable bookmarked calculation template."""
    template = SavedTemplate(
        name=payload.name.strip(),
        calc_type=payload.calc_type,
        chemical_id=payload.chemical_id,
        summary_text=payload.summary_text.strip(),
        inputs_json=payload.inputs_json,
        is_bookmarked=payload.is_bookmarked,
    )
    db.add(template)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Referenced chemical_id does not exist or payload violates constraints.",
        ) from exc
    db.refresh(template)
    return template


@router.delete("/{template_id}", response_model=DeleteResponse)
def delete_template(template_id: int, db: Session = Depends(get_db)) -> DeleteResponse:
    """Delete a saved template by ID."""
    template = db.get(SavedTemplate, template_id)
    if template is None:
        raise HTTPException(status_code=404, detail="Template not found.")
    db.delete(template)
    db.commit()
    return DeleteResponse(deleted=True, id=template_id)
