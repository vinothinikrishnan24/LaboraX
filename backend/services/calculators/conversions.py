"""Pure scientific unit conversion calculators (zero DB dependency)."""

from __future__ import annotations

from decimal import Decimal, localcontext
from typing import Any

MASS_TO_GRAMS: dict[str, Decimal] = {
    "ug": Decimal("0.000001"),
    "mg": Decimal("0.001"),
    "g": Decimal("1"),
    "kg": Decimal("1000"),
}

MASS_LABELS: dict[str, str] = {
    "ug": "µg",
    "mg": "mg",
    "g": "g",
    "kg": "kg",
}

VOLUME_TO_LITERS: dict[str, Decimal] = {
    "uL": Decimal("0.000001"),
    "mL": Decimal("0.001"),
    "L": Decimal("1"),
}

VOLUME_LABELS: dict[str, str] = {
    "uL": "µL",
    "mL": "mL",
    "L": "L",
}


def to_decimal(value: float | int | str | Decimal) -> Decimal:
    """Convert numeric input cleanly without binary float artifacts."""
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def clean_float(value: Decimal, max_decimals: int = 12) -> float:
    """Normalize Decimal precision and return a clean Python float."""
    quant = Decimal(1).scaleb(-max_decimals)
    with localcontext() as ctx:
        ctx.prec = 28
        rounded = value.quantize(quant) if abs(value) >= quant or value == 0 else value
        result = float(rounded.normalize())
    return 0.0 if result == 0.0 else result


def format_decimal_clean(value: Decimal) -> str:
    """Format Decimal cleanly without trailing zeros or scientific notation for normal scales."""
    if value == 0:
        return "0"
    abs_val = abs(value)
    if abs_val >= Decimal("1e9") or abs_val < Decimal("1e-6"):
        return format(float(value), ".3e").replace("e+0", "e+").replace("e-0", "e-")
    text = format(value.normalize(), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def format_mass_sci(value: Decimal) -> str:
    """Format microgram-scale numbers cleanly (e.g. 2.922e+6)."""
    if value == 0:
        return "0"
    if abs(value) >= Decimal("1000000"):
        return format(float(value), ".3e").replace("e+0", "e+").replace("e-0", "e-")
    return format_decimal_clean(value)


def normalize_volume_unit(unit: str) -> str:
    cleaned = unit.strip()
    if cleaned in ("µL", "μL", "ul"):
        return "uL"
    if cleaned in ("ml", "ML"):
        return "mL"
    if cleaned == "l":
        return "L"
    if cleaned not in VOLUME_TO_LITERS:
        raise ValueError(f"Unsupported volume unit: {unit}")
    return cleaned


def normalize_mass_unit(unit: str) -> str:
    cleaned = unit.strip()
    if cleaned in ("µg", "μg", "UG"):
        return "ug"
    if cleaned == "MG":
        return "mg"
    if cleaned == "G":
        return "g"
    if cleaned == "KG":
        return "kg"
    if cleaned not in MASS_TO_GRAMS:
        raise ValueError(f"Unsupported mass unit: {unit}")
    return cleaned


def volume_to_liters_and_ml(volume: Decimal, unit: str) -> tuple[Decimal, Decimal]:
    """Convert any supported volume unit to (liters, milliliters)."""
    norm_unit = normalize_volume_unit(unit)
    with localcontext() as ctx:
        ctx.prec = 28
        liters = volume * VOLUME_TO_LITERS[norm_unit]
        milliliters = liters * Decimal("1000")
    return liters, milliliters


def calculate_mass_conversion(value: float, unit: str) -> dict[str, Any]:
    """Convert a mass value into ug, mg, g, and kg with step-by-step derivations."""
    norm_unit = normalize_mass_unit(unit)
    dec_value = to_decimal(value)
    if dec_value < 0:
        raise ValueError("Mass value must be non-negative.")

    with localcontext() as ctx:
        ctx.prec = 28
        grams = dec_value * MASS_TO_GRAMS[norm_unit]
        ug = grams / MASS_TO_GRAMS["ug"]
        mg = grams / MASS_TO_GRAMS["mg"]
        kg = grams / MASS_TO_GRAMS["kg"]

    src_label = MASS_LABELS[norm_unit]
    base_factor = MASS_TO_GRAMS[norm_unit]

    steps = [
        {
            "step": 1,
            "title": "Normalize input to base unit (g)",
            "expression": f"{format_decimal_clean(dec_value)} {src_label} × {format_decimal_clean(base_factor)} g/{src_label}",
            "result": f"{format_decimal_clean(grams)} g",
        },
        {
            "step": 2,
            "title": "Convert to micrograms (µg)",
            "expression": f"{format_decimal_clean(grams)} g × 1,000,000 µg/g",
            "result": f"{format_decimal_clean(ug)} µg",
        },
        {
            "step": 3,
            "title": "Convert to milligrams (mg)",
            "expression": f"{format_decimal_clean(grams)} g × 1,000 mg/g",
            "result": f"{format_decimal_clean(mg)} mg",
        },
        {
            "step": 4,
            "title": "Convert to kilograms (kg)",
            "expression": f"{format_decimal_clean(grams)} g ÷ 1,000 g/kg",
            "result": f"{format_decimal_clean(kg)} kg",
        },
    ]

    return {
        "value": clean_float(dec_value),
        "unit": norm_unit,
        "ug": clean_float(ug),
        "mg": clean_float(mg),
        "g": clean_float(grams),
        "kg": clean_float(kg),
        "steps": steps,
    }


def calculate_volume_conversion(value: float, unit: str) -> dict[str, Any]:
    """Convert a liquid volume value into uL, mL, and L with step-by-step derivations."""
    norm_unit = normalize_volume_unit(unit)
    dec_value = to_decimal(value)
    if dec_value < 0:
        raise ValueError("Volume value must be non-negative.")

    with localcontext() as ctx:
        ctx.prec = 28
        liters = dec_value * VOLUME_TO_LITERS[norm_unit]
        uL = liters / VOLUME_TO_LITERS["uL"]
        mL = liters / VOLUME_TO_LITERS["mL"]

    src_label = VOLUME_LABELS[norm_unit]
    base_factor = VOLUME_TO_LITERS[norm_unit]

    steps = [
        {
            "step": 1,
            "title": "Normalize input to base unit (L)",
            "expression": f"{format_decimal_clean(dec_value)} {src_label} × {format_decimal_clean(base_factor)} L/{src_label}",
            "result": f"{format_decimal_clean(liters)} L",
        },
        {
            "step": 2,
            "title": "Convert to microliters (µL)",
            "expression": f"{format_decimal_clean(liters)} L × 1,000,000 µL/L",
            "result": f"{format_decimal_clean(uL)} µL",
        },
        {
            "step": 3,
            "title": "Convert to milliliters (mL)",
            "expression": f"{format_decimal_clean(liters)} L × 1,000 mL/L",
            "result": f"{format_decimal_clean(mL)} mL",
        },
    ]

    return {
        "value": clean_float(dec_value),
        "unit": norm_unit,
        "uL": clean_float(uL),
        "mL": clean_float(mL),
        "L": clean_float(liters),
        "steps": steps,
    }
