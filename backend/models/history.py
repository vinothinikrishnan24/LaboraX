"""SQLAlchemy ORM model for the `calculation_history` table."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base
from backend.models.chemical import Chemical

CALC_TYPES = ("molarity", "normality", "mass", "volume")


class CalculationHistory(Base):
    """Saved calculation logbook entry."""

    __tablename__ = "calculation_history"
    __table_args__ = (
        Index("idx_calc_history_type", "calc_type"),
        Index("idx_calc_history_created", "created_at"),
        Index("idx_calc_history_chemical_id", "chemical_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    calc_type: Mapped[str] = mapped_column(
        Enum(*CALC_TYPES, name="calc_type_enum"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    chemical_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("chemicals.id", ondelete="SET NULL"),
        nullable=True,
    )
    chemical_name: Mapped[str | None] = mapped_column(String(180), nullable=True)
    formula_display: Mapped[str | None] = mapped_column(String(120), nullable=True)
    inputs_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    result_value: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    result_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    secondary_value: Mapped[str | None] = mapped_column(String(80), nullable=True)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    steps_json: Mapped[list[Any]] = mapped_column(JSON, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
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
