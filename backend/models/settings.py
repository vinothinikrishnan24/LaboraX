"""SQLAlchemy ORM model for the `user_settings` single-user preferences table."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, SmallInteger, String, func
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base

VOLUME_UNITS = ("uL", "mL", "L")
MASS_UNITS = ("ug", "mg", "g", "kg")


class UserSettings(Base):
    """Single-row workspace settings table (id = 1)."""

    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(
        TINYINT().with_variant(SmallInteger, "sqlite"),
        primary_key=True,
        default=1,
    )
    researcher_name: Mapped[str] = mapped_column(
        String(120),
        nullable=False,
        default="Lab Researcher",
        server_default="Lab Researcher",
    )
    researcher_role: Mapped[str] = mapped_column(
        String(180),
        nullable=False,
        default="Research Lab Workspace",
        server_default="Research Lab Workspace",
    )
    dark_mode: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0",
    )
    default_volume_unit: Mapped[str] = mapped_column(
        Enum(*VOLUME_UNITS, name="volume_unit_enum"),
        nullable=False,
        default="mL",
        server_default="mL",
    )
    default_mass_unit: Mapped[str] = mapped_column(
        Enum(*MASS_UNITS, name="mass_unit_enum"),
        nullable=False,
        default="g",
        server_default="g",
    )
    api_base_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )
