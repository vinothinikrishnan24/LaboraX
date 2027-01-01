"""Pydantic v2 request and response schemas for scientific calculators."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field, field_validator

VolumeUnit = Literal["uL", "mL", "L"]
MassUnit = Literal["ug", "mg", "g", "kg"]


def _normalize_volume_unit(value: object) -> object:
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned in ("µL", "μL", "ul"):
            return "uL"
        if cleaned in ("ml", "ML"):
            return "mL"
        if cleaned == "l":
            return "L"
        return cleaned
    return value


def _normalize_mass_unit(value: object) -> object:
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned in ("µg", "μg", "UG"):
            return "ug"
        if cleaned == "MG":
            return "mg"
        if cleaned == "G":
            return "g"
        if cleaned == "KG":
            return "kg"
        return cleaned
    return value


def _ensure_finite(value: float) -> float:
    if not math.isfinite(value):
        raise ValueError("Value must be a finite number.")
    return value


class CalculationStep(BaseModel):
    step: int
    title: str
    expression: str
    result: str


class MolarityRequest(BaseModel):
    chemical_name: str = Field(default="", max_length=180)
    molecular_formula: str = Field(default="", max_length=120)
    molecular_weight: float = Field(..., gt=0, description="Molecular weight in g/mol")
    molarity: float = Field(..., gt=0, description="Target molarity in mol/L (M)")
    volume: float = Field(..., gt=0, description="Target solution volume")
    volume_unit: VolumeUnit = Field(default="mL")

    @field_validator("volume_unit", mode="before")
    @classmethod
    def normalize_vol_unit(cls, v: object) -> object:
        return _normalize_volume_unit(v)

    @field_validator("molecular_weight", "molarity", "volume")
    @classmethod
    def check_finite(cls, v: float) -> float:
        return _ensure_finite(v)


class MolarityResponse(BaseModel):
    chemical_name: str
    molecular_formula: str
    molecular_weight: float
    molarity: float
    volume: float
    volume_unit: VolumeUnit
    mass_g: float
    mass_mg: float
    mass_ug: float
    volume_ml: float
    volume_l: float
    formula_used: str
    steps: list[CalculationStep]
    summary: str


class NormalityRequest(BaseModel):
    chemical_name: str = Field(default="", max_length=180)
    molecular_formula: str = Field(default="", max_length=120)
    molecular_weight: float = Field(..., gt=0, description="Molecular weight in g/mol")
    normality: float = Field(..., gt=0, description="Target normality in eq/L (N)")
    n_factor: float = Field(..., gt=0, description="Equivalents per mole (n-factor)")
    volume: float = Field(..., gt=0, description="Target solution volume")
    volume_unit: VolumeUnit = Field(default="mL")

    @field_validator("volume_unit", mode="before")
    @classmethod
    def normalize_vol_unit(cls, v: object) -> object:
        return _normalize_volume_unit(v)

    @field_validator("molecular_weight", "normality", "n_factor", "volume")
    @classmethod
    def check_finite(cls, v: float) -> float:
        return _ensure_finite(v)


class NormalityResponse(BaseModel):
    chemical_name: str
    molecular_formula: str
    molecular_weight: float
    normality: float
    n_factor: float
    volume: float
    volume_unit: VolumeUnit
    equivalent_weight: float
    mass_g: float
    mass_mg: float
    mass_ug: float
    volume_ml: float
    volume_l: float
    formula_used: str
    steps: list[CalculationStep]
    summary: str


class MassConversionRequest(BaseModel):
    value: float = Field(..., ge=0, description="Mass value to convert")
    unit: MassUnit = Field(default="mg")

    @field_validator("unit", mode="before")
    @classmethod
    def normalize_unit(cls, v: object) -> object:
        return _normalize_mass_unit(v)

    @field_validator("value")
    @classmethod
    def check_finite(cls, v: float) -> float:
        return _ensure_finite(v)


class MassConversionResponse(BaseModel):
    value: float
    unit: MassUnit
    ug: float
    mg: float
    g: float
    kg: float
    steps: list[CalculationStep]


class VolumeConversionRequest(BaseModel):
    value: float = Field(..., ge=0, description="Volume value to convert")
    unit: VolumeUnit = Field(default="mL")

    @field_validator("unit", mode="before")
    @classmethod
    def normalize_unit(cls, v: object) -> object:
        return _normalize_volume_unit(v)

    @field_validator("value")
    @classmethod
    def check_finite(cls, v: float) -> float:
        return _ensure_finite(v)


class VolumeConversionResponse(BaseModel):
    value: float
    unit: VolumeUnit
    uL: float
    mL: float
    L: float
    steps: list[CalculationStep]
