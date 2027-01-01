"""SQLAlchemy ORM model for the `chemicals` table."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Index,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


class Chemical(Base):
    """Verified or custom laboratory chemical reagent record."""

    __tablename__ = "chemicals"
    __table_args__ = (
        Index("idx_chemicals_name", "name"),
        Index("idx_chemicals_formula", "formula"),
        Index("idx_chemicals_category", "category"),
        Index("idx_chemicals_favorite", "is_favorite"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    short_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    formula: Mapped[str] = mapped_column(String(120), nullable=False)
    formula_display: Mapped[str] = mapped_column(String(120), nullable=False)
    cas_number: Mapped[str | None] = mapped_column(String(40), nullable=True, unique=True)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    molecular_weight: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    n_factor: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    n_factor_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    eq_weight: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    source_name: Mapped[str] = mapped_column(String(120), nullable=False, default="Custom Entry")
    source_citation: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1")
    is_favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    is_custom: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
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
