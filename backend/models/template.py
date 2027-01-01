"""SQLAlchemy ORM model for the `saved_templates` table."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base
from backend.models.chemical import Chemical
from backend.models.history import CALC_TYPES


class SavedTemplate(Base):
    """Reusable bookmarked calculation preset/template."""

    __tablename__ = "saved_templates"
    __table_args__ = (
        Index("idx_saved_templates_type", "calc_type"),
        Index("idx_saved_templates_chemical_id", "chemical_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    calc_type: Mapped[str] = mapped_column(
        Enum(*CALC_TYPES, name="template_calc_type_enum"),
        nullable=False,
    )
    chemical_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("chemicals.id", ondelete="SET NULL"),
        nullable=True,
    )
    summary_text: Mapped[str] = mapped_column(String(200), nullable=False)
    inputs_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    is_bookmarked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )

    chemical: Mapped[Chemical | None] = relationship("Chemical", lazy="joined")
