"""Pydantic v2 CRUD schemas for chemicals, history, templates, and settings."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CalcType = Literal["molarity", "normality", "mass", "volume"]
VolumeUnit = Literal["uL", "mL", "L"]
MassUnit = Literal["ug", "mg", "g", "kg"]


# --- Chemicals ---

class ChemicalBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=180)
    short_name: str | None = Field(default=None, max_length=80)
    formula: str = Field(..., min_length=1, max_length=120)
    formula_display: str | None = Field(default=None, max_length=120)
    cas_number: str | None = Field(default=None, max_length=40)
    category: str = Field(default="Custom Reagent", min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=255)
    molecular_weight: float = Field(..., gt=0)
    n_factor: float | None = Field(default=None, gt=0)
    n_factor_note: str | None = Field(default=None, max_length=255)
    eq_weight: float | None = Field(default=None, gt=0)
    source_name: str = Field(default="Custom Entry", max_length=120)
    source_citation: str | None = Field(default=None, max_length=255)


class ChemicalCreate(ChemicalBase):
    is_favorite: bool = False


class ChemicalFavoriteUpdate(BaseModel):
    is_favorite: bool | None = None


class ChemicalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_name: str | None = None
    formula: str
    formula_display: str
    cas_number: str | None = None
    category: str
    description: str | None = None
    molecular_weight: float
    n_factor: float | None = None
    n_factor_note: str | None = None
    eq_weight: float | None = None
    source_name: str
    source_citation: str | None = None
    is_verified: bool
    is_favorite: bool
    is_custom: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None


# --- Calculation History ---

class HistoryCreate(BaseModel):
    calc_type: CalcType
    title: str = Field(..., min_length=1, max_length=200)
    chemical_id: int | None = None
    chemical_name: str | None = Field(default=None, max_length=180)
    formula_display: str | None = Field(default=None, max_length=120)
    inputs_json: dict[str, Any]
    result_value: Decimal = Field(...)
    result_unit: str = Field(..., min_length=1, max_length=32)
    secondary_value: str | None = Field(default=None, max_length=80)
    result_json: dict[str, Any]
    steps_json: list[Any]
    notes: str | None = None


class HistoryUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    chemical_name: str | None = Field(default=None, max_length=180)
    formula_display: str | None = Field(default=None, max_length=120)
    inputs_json: dict[str, Any] | None = None
    result_value: Decimal | None = None
    result_unit: str | None = Field(default=None, min_length=1, max_length=32)
    secondary_value: str | None = Field(default=None, max_length=80)
    result_json: dict[str, Any] | None = None
    steps_json: list[Any] | None = None
    notes: str | None = None


class HistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    calc_type: CalcType
    title: str
    chemical_id: int | None = None
    chemical_name: str | None = None
    formula_display: str | None = None
    inputs_json: dict[str, Any]
    result_value: float
    result_unit: str
    secondary_value: str | None = None
    result_json: dict[str, Any]
    steps_json: list[Any]
    notes: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


# --- Saved Templates ---

class TemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    calc_type: CalcType
    chemical_id: int | None = None
    summary_text: str = Field(..., min_length=1, max_length=200)
    inputs_json: dict[str, Any]
    is_bookmarked: bool = True


class TemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    calc_type: CalcType
    chemical_id: int | None = None
    summary_text: str
    inputs_json: dict[str, Any]
    is_bookmarked: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None


# --- User Settings ---

class SettingsUpdate(BaseModel):
    researcher_name: str | None = Field(default=None, min_length=1, max_length=120)
    researcher_role: str | None = Field(default=None, min_length=1, max_length=180)
    dark_mode: bool | None = None
    default_volume_unit: VolumeUnit | None = None
    default_mass_unit: MassUnit | None = None
    api_base_url: str | None = Field(default=None, max_length=255)


class SettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    researcher_name: str
    researcher_role: str
    dark_mode: bool
    default_volume_unit: VolumeUnit
    default_mass_unit: MassUnit
    api_base_url: str | None = None
    updated_at: datetime | None = None


class DeleteResponse(BaseModel):
    deleted: bool
    id: int | None = None
    count: int | None = None
