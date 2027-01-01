"""Pure scientific molarity mass calculator (zero DB dependency)."""

from __future__ import annotations

from decimal import Decimal, localcontext
from typing import Any

from backend.services.calculators.conversions import (
    VOLUME_LABELS,
    clean_float,
    format_decimal_clean,
    format_mass_sci,
    normalize_volume_unit,
    to_decimal,
    volume_to_liters_and_ml,
)


def calculate_molarity(
    *,
    molecular_weight: float,
    molarity: float,
    volume: float,
    volume_unit: str = "mL",
    chemical_name: str = "",
    molecular_formula: str = "",
) -> dict[str, Any]:
    """Compute solute mass required for a target molarity and volume.

    Formula: mass (g) = M (mol/L) × V (L) × MW (g/mol)
    """
    mw = to_decimal(molecular_weight)
    m = to_decimal(molarity)
    vol = to_decimal(volume)
    norm_unit = normalize_volume_unit(volume_unit)

    if mw <= 0 or m <= 0 or vol <= 0:
        raise ValueError("Molecular weight, molarity, and volume must all be greater than 0.")

    with localcontext() as ctx:
        ctx.prec = 28
        vol_l, vol_ml = volume_to_liters_and_ml(vol, norm_unit)
        moles = m * vol_l
        mass_g = moles * mw
        mass_mg = mass_g * Decimal("1000")
        mass_ug = mass_g * Decimal("1000000")

    unit_label = VOLUME_LABELS[norm_unit]
    reagent_label = chemical_name.strip() or molecular_formula.strip() or "solute"
    if chemical_name.strip() and molecular_formula.strip():
        reagent_label = f"{chemical_name.strip()} ({molecular_formula.strip()})"

    formula_used = "Mass (g) = Molarity (M) × Volume (L) × Molecular Weight (g/mol)"

    steps = [
        {
            "step": 1,
            "title": "Identify given parameters",
            "expression": (
                f"MW = {format_decimal_clean(mw)} g/mol, "
                f"M = {format_decimal_clean(m)} mol/L, "
                f"V = {format_decimal_clean(vol)} {unit_label}"
            ),
            "result": reagent_label,
        },
        {
            "step": 2,
            "title": "Convert target volume to liters",
            "expression": f"V (L) = {format_decimal_clean(vol)} {unit_label} → {format_decimal_clean(vol_l)} L",
            "result": f"{format_decimal_clean(vol_l)} L ({format_decimal_clean(vol_ml)} mL)",
        },
        {
            "step": 3,
            "title": "Calculate required moles of solute",
            "expression": f"n = {format_decimal_clean(m)} mol/L × {format_decimal_clean(vol_l)} L",
            "result": f"{format_decimal_clean(moles)} mol",
        },
        {
            "step": 4,
            "title": "Calculate required mass in grams",
            "expression": f"m = {format_decimal_clean(moles)} mol × {format_decimal_clean(mw)} g/mol",
            "result": f"{mass_g:.4f} g" if mass_g >= Decimal("0.1") else f"{format_decimal_clean(mass_g)} g",
        },
        {
            "step": 5,
            "title": "Convert mass to practical laboratory units",
            "expression": f"{format_decimal_clean(mass_g)} g × 1,000 (mg) | × 1,000,000 (µg)",
            "result": f"{format_decimal_clean(mass_mg)} mg | {format_mass_sci(mass_ug)} µg",
        },
    ]

    mass_g_str = f"{mass_g:.4f}" if mass_g >= Decimal("0.1") else format_decimal_clean(mass_g)
    summary = (
        f"Dissolve {mass_g_str} g ({format_decimal_clean(mass_mg)} mg) of {reagent_label} "
        f"in solvent and bring final volume to {format_decimal_clean(vol)} {unit_label} "
        f"for a {format_decimal_clean(m)} M solution."
    )

    return {
        "chemical_name": chemical_name.strip(),
        "molecular_formula": molecular_formula.strip(),
        "molecular_weight": clean_float(mw),
        "molarity": clean_float(m),
        "volume": clean_float(vol),
        "volume_unit": norm_unit,
        "mass_g": clean_float(mass_g),
        "mass_mg": clean_float(mass_mg),
        "mass_ug": clean_float(mass_ug),
        "volume_ml": clean_float(vol_ml),
        "volume_l": clean_float(vol_l),
        "formula_used": formula_used,
        "steps": steps,
        "summary": summary,
    }
