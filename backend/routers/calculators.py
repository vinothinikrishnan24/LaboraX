"""Pure scientific calculator API endpoints (no DB required)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from backend.schemas.calculators import (
    MassConversionRequest,
    MassConversionResponse,
    MolarityRequest,
    MolarityResponse,
    NormalityRequest,
    NormalityResponse,
    VolumeConversionRequest,
    VolumeConversionResponse,
)
from backend.services.calculators import (
    calculate_mass_conversion,
    calculate_molarity,
    calculate_normality,
    calculate_volume_conversion,
)

router = APIRouter(prefix="/calculate", tags=["calculators"])


@router.post("/molarity", response_model=MolarityResponse)
def molarity_endpoint(payload: MolarityRequest) -> MolarityResponse:
    """Calculate solute mass required for target molarity and solution volume."""
    try:
        result = calculate_molarity(
            chemical_name=payload.chemical_name,
            molecular_formula=payload.molecular_formula,
            molecular_weight=payload.molecular_weight,
            molarity=payload.molarity,
            volume=payload.volume,
            volume_unit=payload.volume_unit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return MolarityResponse(**result)


@router.post("/normality", response_model=NormalityResponse)
def normality_endpoint(payload: NormalityRequest) -> NormalityResponse:
    """Calculate solute mass required for target normality, n-factor, and volume."""
    try:
        result = calculate_normality(
            chemical_name=payload.chemical_name,
            molecular_formula=payload.molecular_formula,
            molecular_weight=payload.molecular_weight,
            normality=payload.normality,
            n_factor=payload.n_factor,
            volume=payload.volume,
            volume_unit=payload.volume_unit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return NormalityResponse(**result)


@router.post("/mass", response_model=MassConversionResponse)
def mass_conversion_endpoint(payload: MassConversionRequest) -> MassConversionResponse:
    """Convert mass between micrograms, milligrams, grams, and kilograms."""
    try:
        result = calculate_mass_conversion(value=payload.value, unit=payload.unit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return MassConversionResponse(**result)


@router.post("/volume", response_model=VolumeConversionResponse)
def volume_conversion_endpoint(payload: VolumeConversionRequest) -> VolumeConversionResponse:
    """Convert liquid volume between microliters, milliliters, and liters."""
    try:
        result = calculate_volume_conversion(value=payload.value, unit=payload.unit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return VolumeConversionResponse(**result)
