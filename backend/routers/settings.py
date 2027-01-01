"""Single-user workspace settings API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.settings import UserSettings
from backend.schemas.records import SettingsResponse, SettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])

DEFAULT_SETTINGS_ID = 1


def _get_or_create_settings(db: Session) -> UserSettings:
    record = db.get(UserSettings, DEFAULT_SETTINGS_ID)
    if record is None:
        record = UserSettings(
            id=DEFAULT_SETTINGS_ID,
            researcher_name="Lab Researcher",
            researcher_role="Research Lab Workspace",
            dark_mode=False,
            default_volume_unit="mL",
            default_mass_unit="g",
            api_base_url=None,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
    return record


@router.get("", response_model=SettingsResponse)
def get_settings_record(db: Session = Depends(get_db)) -> UserSettings:
    """Fetch single-user workspace settings (row id = 1)."""
    return _get_or_create_settings(db)


@router.put("", response_model=SettingsResponse)
def update_settings_record(
    payload: SettingsUpdate,
    db: Session = Depends(get_db),
) -> UserSettings:
    """Update single-user workspace settings (row id = 1)."""
    record = _get_or_create_settings(db)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str):
            value = value.strip()
            if field == "api_base_url" and value == "":
                value = None
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return record
