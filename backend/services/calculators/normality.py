"""Pure scientific normality mass calculator (zero DB dependency)."""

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


def calculate_normality(
    *,
    molecular_weight: float,
    normality: float,
    n_factor: float,
    volume: float,
    volume_unit: str = "mL",
    chemical_name: str = "",
    molecular_formula: str = "",
) -> dict[str, Any]:
    """Compute solute mass required for a target normality, n-factor, and volume.

    Formulas:
      Equivalent Weight (g/eq) = Molecular Weight (g/mol) / n-factor
      Mass (g) = Normality (N) × Volume (L) × Equivalent Weight (g/eq)
    """
    mw = to_decimal(molecular_weight)
    n = to_decimal(normality)
    nf = to_decimal(n_factor)
    vol = to_decimal(volume)
    norm_unit = normalize_volume_unit(volume_unit)

    if mw <= 0 or n <= 0 or nf <= 0 or vol <= 0:
        raise ValueError(
            "Molecular weight, normality, n-factor, and volume must all be greater than 0."
        )

    with localcontext() as ctx:
        ctx.prec = 28
        eq_weight = mw / nf
        vol_l, vol_ml = volume_to_liters_and_ml(vol, norm_unit)
        equivalents = n * vol_l
        mass_g = equivalents * eq_weight
        mass_mg = mass_g * Decimal("1000")
        mass_ug = mass_g * Decimal("1000000")

    unit_label = VOLUME_LABELS[norm_unit]
    reagent_label = chemical_name.strip() or molecular_formula.strip() or "solute"
    if chemical_name.strip() and molecular_formula.strip():
        reagent_label = f"{chemical_name.strip()} ({molecular_formula.strip()})"

    formula_used = (
        "Eq. Wt. = MW / n-factor;  "
        "Mass (g) = Normality (N) × Volume (L) × Eq. Wt. (g/eq)"
    )

    steps = [
        {
            "step": 1,
            "title": "Calculate equivalent weight",
            "expression": f"Eq. Wt. = {format_decimal_clean(mw)} g/mol ÷ {format_decimal_clean(nf)}",
            "result": f"{format_decimal_clean(eq_weight)} g/eq",
        },
        {
            "step": 2,
            "title": "Convert target volume to liters",
            "expression": f"V (L) = {format_decimal_clean(vol)} {unit_label} → {format_decimal_clean(vol_l)} L",
            "result": f"{format_decimal_clean(vol_l)} L ({format_decimal_clean(vol_ml)} mL)",
        },
        {
            "step": 3,
            "title": "Calculate required equivalents of solute",
            "expression": f"eq = {format_decimal_clean(n)} eq/L × {format_decimal_clean(vol_l)} L",
            "result": f"{format_decimal_clean(equivalents)} eq",
        },
        {
            "step": 4,
            "title": "Calculate required mass in grams",
            "expression": f"m = {format_decimal_clean(equivalents)} eq × {format_decimal_clean(eq_weight)} g/eq",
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
        f"(Eq. Wt. {format_decimal_clean(eq_weight)} g/eq, n={format_decimal_clean(nf)}) "
        f"and bring final volume to {format_decimal_clean(vol)} {unit_label} "
        f"for a {format_decimal_clean(n)} N solution."
    )

    return {
        "chemical_name": chemical_name.strip(),
        "molecular_formula": molecular_formula.strip(),
        "molecular_weight": clean_float(mw),
        "normality": clean_float(n),
        "n_factor": clean_float(nf),
        "volume": clean_float(vol),
        "volume_unit": norm_unit,
        "equivalent_weight": clean_float(eq_weight),
        "mass_g": clean_float(mass_g),
        "mass_mg": clean_float(mass_mg),
        "mass_ug": clean_float(mass_ug),
        "volume_ml": clean_float(vol_ml),
        "volume_l": clean_float(vol_l),
        "formula_used": formula_used,
        "steps": steps,
        "summary": summary,
    }
