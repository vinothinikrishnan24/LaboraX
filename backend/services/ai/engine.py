"""Zero-key deterministic Lab AI engine powering all 6 LaboraX AI features.

Numerical outputs are ALWAYS delegated to backend.services.calculators and
formula_parser so LaboraX never hallucinates molecular weights or masses.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from backend.services.ai.formula_parser import parse_formula
from backend.services.calculators.conversions import (
    calculate_mass_conversion,
    calculate_volume_conversion,
)
from backend.services.calculators.molarity import calculate_molarity
from backend.services.calculators.normality import calculate_normality
from backend.services.seed_loader import load_seed_chemicals

DEMO_MODEL = "laborax-demo-v1"

_SUB_TO_ASCII = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")

_REAGENT_SAFETY: dict[str, dict[str, Any]] = {
    "H2SO4": {
        "n_factor": 2,
        "stoich": "Sulfuric acid (H₂SO₄) is a strong diprotic acid: complete neutralization transfers 2 H⁺ ions per molecule (Eq. Wt. = MW / 2 = 49.04 g/eq). In partial neutralization (to HSO₄⁻), n = 1.",
        "hazards": [
            "Corrosive: wear chemical splash goggles, acid-resistant gloves, and lab coat.",
            "Always add ACID slowly to WATER with stirring and cooling (exothermic dilution).",
            "Work in a fume hood when diluting concentrated stock.",
        ],
    },
    "HCL": {
        "n_factor": 1,
        "stoich": "Hydrochloric acid (HCl) is a strong monoprotic acid: 1 H⁺ ion per molecule (Eq. Wt. = MW = 36.46 g/eq).",
        "hazards": [
            "Corrosive and fuming: prepare inside a certified fume hood.",
            "Always add concentrated acid slowly to water, never water to acid.",
        ],
    },
    "NAOH": {
        "n_factor": 1,
        "stoich": "Sodium hydroxide (NaOH) is a strong monoprotic base: 1 OH⁻ ion per formula unit (Eq. Wt. = MW = 40.00 g/eq).",
        "hazards": [
            "Corrosive caustic solid; dissolution in water is strongly exothermic.",
            "Hygroscopic pellets: weigh quickly and store tightly capped in plastic (not glass-stoppered) bottles.",
        ],
    },
    "KOH": {
        "n_factor": 1,
        "stoich": "Potassium hydroxide (KOH) is a strong monoprotic base: 1 OH⁻ ion per formula unit (Eq. Wt. = MW = 56.11 g/eq).",
        "hazards": [
            "Highly corrosive and hygroscopic; exothermic dissolution — chill water if preparing concentrated stock.",
        ],
    },
    "C6H8O7": {
        "n_factor": 3,
        "stoich": "Citric acid (C₆H₈O₇) is a triprotic weak organic acid with 3 ionizable carboxylic protons (n = 3 for complete neutralization; Eq. Wt. = 64.04 g/eq).",
        "hazards": [
            "Eye irritant: wear safety goggles and avoid dust inhalation.",
        ],
    },
    "NA2CO3": {
        "n_factor": 2,
        "stoich": "Sodium carbonate (Na₂CO₃) is a dibasic primary standard carbonate: neutralizes 2 H⁺ ions in complete titration (CO₃²⁻ + 2 H⁺ → H₂CO₃).",
        "hazards": [
            "Mild alkaline irritant; dry at 110 °C before primary-standard weighing if high accuracy is needed.",
        ],
    },
    "C10H9NO2": {
        "n_factor": None,
        "stoich": "Indole-3-acetic acid (IAA) is a plant growth regulator typically prepared in molarity (mM / µM) or mg/L stocks rather than normality.",
        "hazards": [
            "Light-sensitive auxin: dissolve in a small volume of 1 M NaOH or ethanol before bringing to volume with water.",
            "Store aliquots frozen (-20 °C) in amber tubes and filter-sterilize rather than autoclaving.",
        ],
    },
}


def _norm_key(text: str) -> str:
    return re.sub(r"[\s·•⋅.\-()_]+", "", (text or "").translate(_SUB_TO_ASCII)).lower()


def _match_chemical(query: str, chemicals: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Find best verified reagent match inside a natural-language query."""
    q_low = (query or "").translate(_SUB_TO_ASCII).lower()
    candidates: list[tuple[int, dict[str, Any]]] = []

    for chem in chemicals:
        tokens = [
            chem.get("name") or "",
            chem.get("short_name") or "",
            chem.get("formula") or "",
            chem.get("cas_number") or "",
        ]
        for idx, tok in enumerate(tokens):
            clean = tok.strip().translate(_SUB_TO_ASCII).lower()
            if not clean or len(clean) < 2:
                continue
            # Use word boundaries for short formulas/acronyms to avoid false hits (e.g. 'iaa' inside words).
            if len(clean) <= 5 and not any(ch.isdigit() for ch in clean):
                if re.search(rf"\b{re.escape(clean)}\b", q_low):
                    candidates.append((len(clean) + (20 if idx == 0 else 5), chem))
            else:
                if clean in q_low:
                    candidates.append((len(clean) + (20 if idx == 0 else 10), chem))

    if not candidates:
        return None
    candidates.sort(key=lambda pair: pair[0], reverse=True)
    return candidates[0][1]


def _normalize_conc_to_base(value: float, unit: str) -> tuple[float, str]:
    u = unit.strip()
    if u in ("M", "mol/L"):
        return value, "molarity"
    if u == "mM":
        return value / 1000.0, "molarity"
    if u in ("uM", "µM", "μM"):
        return value / 1_000_000.0, "molarity"
    if u in ("N", "eq/L"):
        return value, "normality"
    if u == "mN":
        return value / 1000.0, "normality"
    return value, "molarity"


def _normalize_vol_unit(unit: str) -> str:
    u = unit.strip().lower()
    if u in ("ul", "µl", "μl", "microliter", "microliters", "microlitre", "microlitres"):
        return "uL"
    if u in ("l", "liter", "liters", "litre", "litres"):
        return "L"
    return "mL"


def _normalize_mass_unit(unit: str) -> str:
    u = unit.strip().lower()
    if u in ("ug", "µg", "μg", "microgram", "micrograms"):
        return "ug"
    if u in ("mg", "milligram", "milligrams"):
        return "mg"
    if u in ("kg", "kilogram", "kilograms"):
        return "kg"
    return "g"


def parse_problem(query: str) -> dict[str, Any]:
    """Parse a plain-English lab calculation problem and execute deterministic math."""
    text = (query or "").strip()
    ascii_text = text.translate(_SUB_TO_ASCII)
    chemicals = load_seed_chemicals()

    # 1. Explicit unit conversion intent: "convert 250 mg to g" / "50 mL in L"
    m_conv_mass = re.search(
        r"\b(?:convert\s+)?(\d+(?:\.\d+)?)\s*(µg|μg|ug|mg|kg|g)\b(?:\s+(?:to|into|in)\s+(?:µg|μg|ug|mg|kg|g)\b)?",
        ascii_text,
        re.IGNORECASE,
    )
    m_conv_vol = re.search(
        r"\b(?:convert\s+)?(\d+(?:\.\d+)?)\s*(µl|μl|ul|ml|l|liters?|litres?|milliliters?|millilitres?|microliters?|microlitres?)\b(?:\s+(?:to|into|in)\s+(?:µl|μl|ul|ml|l)\b)?",
        ascii_text,
        re.IGNORECASE,
    )

    m_conc = re.search(
        r"(\d+(?:\.\d+)?)\s*(µM|μM|uM|mM|M|mol/L|mN|N|eq/L)\b",
        ascii_text,
    )
    m_vol = re.search(
        r"(\d+(?:\.\d+)?)\s*(µL|μL|uL|mL|L|millilit(?:er|re)s?|microlit(?:er|re)s?|lit(?:er|re)s?)\b",
        ascii_text,
        re.IGNORECASE,
    )
    m_mw = re.search(r"\bMW\s*[=:]?\s*(\d+(?:\.\d+)?)", ascii_text, re.IGNORECASE)
    m_nf = re.search(r"\bn[\s-]*(?:factor)?\s*[=:]?\s*(\d+(?:\.\d+)?)", ascii_text, re.IGNORECASE)

    # Pure conversion query when no concentration is present.
    if not m_conc and "convert" in ascii_text.lower():
        if m_conv_mass:
            val = float(m_conv_mass.group(1))
            unit = _normalize_mass_unit(m_conv_mass.group(2))
            res = calculate_mass_conversion(val, unit)
            return {
                "parsed": True,
                "calc_type": "mass",
                "chemical": None,
                "inputs": {"value": val, "unit": unit},
                "result": res,
                "explanation": f"Converted {val} {unit}: {res['ug']} µg | {res['mg']} mg | {res['g']} g | {res['kg']} kg.",
                "open_route": "#/mass",
                "mode": "demo",
                "model": DEMO_MODEL,
            }
        if m_conv_vol:
            val = float(m_conv_vol.group(1))
            unit = _normalize_vol_unit(m_conv_vol.group(2))
            res = calculate_volume_conversion(val, unit)
            return {
                "parsed": True,
                "calc_type": "volume",
                "chemical": None,
                "inputs": {"value": val, "unit": unit},
                "result": res,
                "explanation": f"Converted {val} {unit}: {res['uL']} µL | {res['mL']} mL | {res['L']} L.",
                "open_route": "#/volume",
                "mode": "demo",
                "model": DEMO_MODEL,
            }

    # Molarity or Normality preparation problem.
    if m_conc and m_vol:
        chem = _match_chemical(ascii_text, chemicals)
        conc_val = float(m_conc.group(1))
        conc_unit = m_conc.group(2)
        base_conc, calc_type = _normalize_conc_to_base(conc_val, conc_unit)
        vol_val = float(m_vol.group(1))
        vol_unit = _normalize_vol_unit(m_vol.group(2))

        if base_conc <= 0 or vol_val <= 0:
            return {
                "parsed": False,
                "calc_type": calc_type,
                "chemical": None,
                "inputs": {},
                "result": None,
                "explanation": "Concentration and volume must both be greater than zero.",
                "open_route": f"#/{calc_type}",
                "mode": "demo",
                "model": DEMO_MODEL,
            }

        if chem:
            chem_name = chem["name"]
            formula = chem.get("formula_display") or chem.get("formula") or ""
            mw = float(m_mw.group(1)) if m_mw else float(chem["molecular_weight"])
            nf = float(m_nf.group(1)) if m_nf else float(chem.get("n_factor") or 1)
            chem_out = {
                "id": chem["id"],
                "name": chem_name,
                "formula_display": formula,
                "molecular_weight": mw,
                "n_factor": chem.get("n_factor"),
                "source_name": chem.get("source_name", "IUPAC"),
            }
        elif m_mw:
            chem_name = "Custom Solute"
            formula = ""
            mw = float(m_mw.group(1))
            nf = float(m_nf.group(1)) if m_nf else 1.0
            chem_out = None
        else:
            return {
                "parsed": False,
                "calc_type": calc_type,
                "chemical": None,
                "inputs": {"volume": vol_val, "volume_unit": vol_unit},
                "result": None,
                "explanation": (
                    f"I detected {conc_val} {conc_unit} in {vol_val} {vol_unit}, but couldn't match a verified reagent in LaboraX's 36-chemical catalog. "
                    "Mention a catalog name (e.g. NaCl, H2SO4, IAA, Tris) or include MW (e.g. 'MW 121.14')."
                ),
                "open_route": f"#/{calc_type}",
                "mode": "demo",
                "model": DEMO_MODEL,
            }

        if calc_type == "molarity":
            res = calculate_molarity(
                chemical_name=chem_name,
                molecular_formula=formula,
                molecular_weight=mw,
                molarity=base_conc,
                volume=vol_val,
                volume_unit=vol_unit,
            )
            inputs = {
                "chemical_id": chem["id"] if chem else None,
                "chemical_name": chem_name,
                "molecular_formula": formula,
                "molecular_weight": mw,
                "molarity": base_conc,
                "volume": vol_val,
                "volume_unit": vol_unit,
            }
            return {
                "parsed": True,
                "calc_type": "molarity",
                "chemical": chem_out,
                "inputs": inputs,
                "result": res,
                "explanation": res["summary"],
                "open_route": "#/molarity",
                "mode": "demo",
                "model": DEMO_MODEL,
            }

        res = calculate_normality(
            chemical_name=chem_name,
            molecular_formula=formula,
            molecular_weight=mw,
            normality=base_conc,
            n_factor=nf,
            volume=vol_val,
            volume_unit=vol_unit,
        )
        inputs = {
            "chemical_id": chem["id"] if chem else None,
            "chemical_name": chem_name,
            "molecular_formula": formula,
            "molecular_weight": mw,
            "normality": base_conc,
            "n_factor": nf,
            "volume": vol_val,
            "volume_unit": vol_unit,
        }
        return {
            "parsed": True,
            "calc_type": "normality",
            "chemical": chem_out,
            "inputs": inputs,
            "result": res,
            "explanation": f"{res['summary']} (Verify n={nf} against your reaction before weighing.)",
            "open_route": "#/normality",
            "mode": "demo",
            "model": DEMO_MODEL,
        }

    return {
        "parsed": False,
        "calc_type": None,
        "chemical": None,
        "inputs": {},
        "result": None,
        "explanation": (
            "Try a clear lab prompt such as:\n"
            "• \"Make 250 mL of 0.1 M NaCl\"\n"
            "• \"Prepare 500 mL 0.5 N H2SO4\"\n"
            "• \"Make 100 mL of 1 mM IAA\"\n"
            "• \"Convert 250 mg to g\""
        ),
        "open_route": "#/ai",
        "mode": "demo",
        "model": DEMO_MODEL,
    }


def explain_reagent(
    *,
    name: str,
    formula: str = "",
    molecular_weight: float | None = None,
    n_factor: float | None = None,
    override_mw: float | None = None,
    override_n_factor: float | None = None,
    calc_type: str = "normality",
) -> dict[str, Any]:
    """Explain n-factor stoichiometry, overrides, and SDS safety precautions."""
    key = _norm_key(formula or name).upper()
    info = _REAGENT_SAFETY.get(key)
    label = f"{name.strip()} ({formula.strip()})" if formula.strip() else name.strip()

    effective_nf = override_n_factor if override_n_factor is not None else n_factor
    effective_mw = override_mw if override_mw is not None else molecular_weight

    if info:
        stoich_note = info["stoich"]
        safety_notes = list(info["hazards"])
    else:
        if effective_nf:
            eq_txt = (
                f" (Eq. Wt. = {round(effective_mw / effective_nf, 4)} g/eq)"
                if effective_mw and effective_nf > 0
                else ""
            )
            stoich_note = (
                f"For {label} with n = {effective_nf}{eq_txt}: n represents the number of H⁺ ions, OH⁻ ions, "
                "ionic charge equivalents, or electrons transferred per mole in your specific reaction. Always confirm n against the balanced reaction equation."
            )
        else:
            stoich_note = (
                f"No fixed reaction n-factor is assumed for {label}. For molarity, only molecular weight is needed; "
                "for normality, specify n from the exact acid-base, precipitation, or redox reaction."
            )
        safety_notes = [
            f"Consult the manufacturer Safety Data Sheet (SDS) for {label} before weighing or dissolving.",
            "Wear standard PPE: safety goggles, nitrile gloves, and a buttoned lab coat.",
            "Label the final container with chemical name, concentration, solvent, date, and hazard pictogram.",
        ]

    override_warning = None
    if override_mw is not None and molecular_weight is not None and abs(override_mw - molecular_weight) > 1e-6:
        override_warning = (
            f"Session MW override active: using {override_mw} g/mol instead of reference {molecular_weight} g/mol. "
            "Verify hydration state (anhydrous vs hydrate) on the reagent bottle label."
        )
    if override_n_factor is not None and n_factor is not None and abs(override_n_factor - n_factor) > 1e-6:
        nf_msg = (
            f"Session n-factor override active: using n = {override_n_factor} instead of reference n = {n_factor}. "
            "Ensure this matches your target titration/redox stoichiometry."
        )
        override_warning = f"{override_warning} {nf_msg}".strip() if override_warning else nf_msg

    return {
        "reagent": label,
        "calc_type": calc_type,
        "stoichiometry_explanation": stoich_note,
        "override_warning": override_warning,
        "safety_notes": safety_notes,
        "disclaimer": "Educational lab guidance only — always verify molecular weight, n-factor, and hazards against your bottle's official SDS.",
        "mode": "demo",
        "model": DEMO_MODEL,
    }


def generate_protocol(
    *,
    calc_type: str,
    chemical_name: str = "",
    formula_display: str = "",
    inputs: dict[str, Any],
    result: dict[str, Any],
) -> dict[str, Any]:
    """Generate a structured, printable bench SOP directly from verified calculation output."""
    reagent = chemical_name.strip() or str(inputs.get("chemical_name") or "Solute")
    formula = formula_display.strip() or str(inputs.get("molecular_formula") or "")
    label = f"{reagent} ({formula})" if formula else reagent

    mass_g = result.get("mass_g")
    mass_mg = result.get("mass_mg")
    vol_ml = result.get("volume_ml")
    vol_l = result.get("volume_l")

    if calc_type in ("molarity", "normality"):
        conc_label = (
            f"{result.get('molarity')} M"
            if calc_type == "molarity"
            else f"{result.get('normality')} N (n={result.get('n_factor')})"
        )
        vol_label = f"{vol_ml} mL ({vol_l} L)" if vol_ml is not None else "target volume"
        weigh_label = (
            f"{mass_mg} mg ({mass_g} g)"
            if (mass_g is not None and float(mass_g) < 0.1)
            else f"{mass_g} g ({mass_mg} mg)"
        )
        glassware_vol = f"{int(vol_ml) if vol_ml and float(vol_ml).is_integer() else vol_ml} mL" if vol_ml else "Target-size"
        balance = "Analytical balance (0.1 mg readability)" if (mass_g is not None and float(mass_g) < 0.5) else "Top-loading or analytical lab balance"
        title = f"Bench SOP: {reagent} {conc_label} Solution ({glassware_vol})"
        objective = f"Prepare {vol_label} of {conc_label} {label} using verified gravimetric stoichiometry."
        reagents_summary = f"{label}: weigh exactly {weigh_label}; solvent: deionized/distilled water (or protocol-specified solvent) q.s. to {vol_label}."
        glassware = [
            f"{glassware_vol} Class A volumetric flask (with stopper)",
            f"{balance} + weigh boat / weighing paper",
            "Beaker (~80% of target volume) & magnetic stir bar / glass rod",
            "Wash bottle with deionized water & transfer funnel",
            "Clean reagent storage bottle + waterproof lab label",
        ]
        partial_vol = f"~{round(float(vol_ml) * 0.75, 1)} mL" if vol_ml else "~75% of final volume"
        steps = [
            f"Don PPE (safety goggles, nitrile gloves, lab coat) and review the SDS for {label}.",
            f"Tare a clean weigh boat and accurately weigh {weigh_label} of {label}.",
            f"Add {partial_vol} of deionized water to a clean beaker (for strong acids/bases, add reagent SLOWLY to water with stirring and cooling).",
            f"Transfer the weighed {label} into the beaker; rinse the weigh boat 2–3× into the beaker and stir until completely dissolved.",
            f"Equilibrate to room temperature (20–25 °C) and adjust pH if required by your assay.",
            f"Quantitatively transfer to the {glassware_vol} volumetric flask; rinse beaker and bring meniscus to the mark with deionized water.",
            "Stopper securely and invert gently 15–20 times to ensure homogeneity.",
            f"Transfer to a clean labeled bottle: '{reagent} {conc_label}', solvent, date, initials, and hazard warnings.",
        ]
    else:
        title = f"Bench SOP: {calc_type.title()} Verification Worksheet"
        objective = f"Record verified metric unit conversion ({calc_type})."
        reagents_summary = str(result.get("summary") or f"Inputs: {inputs}")
        glassware = ["Calibrated lab balance or volumetric pipette/flask appropriate for target scale"]
        steps = [
            f"Confirm source reading matches instrument display: {inputs}.",
            "Double-check unit prefix (µ vs m vs base vs k) before setting pipette or recording mass.",
            "Verify final output matches the step-by-step LaboraX conversion worksheet.",
        ]

    exp = explain_reagent(
        name=reagent,
        formula=formula,
        molecular_weight=result.get("molecular_weight"),
        n_factor=result.get("n_factor"),
        calc_type=calc_type,
    )

    storage_notes = [
        "Store tightly sealed away from moisture and incompatible chemicals.",
        "Record preparation date and recommended expiry per lab SOP (check for turbidity/precipitate before reuse).",
    ]
    if "iaa" in reagent.lower() or "ga3" in reagent.lower() or "naa" in reagent.lower():
        storage_notes.insert(0, "Protect from light (amber bottle/foil wrap) and store aliquots at 4 °C or -20 °C.")

    return {
        "title": title,
        "objective": objective,
        "reagents_summary": reagents_summary,
        "glassware": glassware,
        "steps": steps,
        "safety_notes": exp["safety_notes"],
        "storage_notes": storage_notes,
        "disclaimer": exp["disclaimer"],
        "mode": "demo",
        "model": DEMO_MODEL,
    }


def generate_insights(entries: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize recent calculation history, flag outliers, and suggest templates."""
    total = len(entries)
    if total == 0:
        return {
            "total_calculations": 0,
            "by_type": {},
            "top_reagents": [],
            "warnings": [],
            "suggested_templates": ["Save a frequently prepared buffer (e.g., 1.0 M Tris or 0.1 M NaCl) as a template for 1-click reuse."],
            "summary": "No saved calculations yet. Run a molarity, normality, or conversion calculation and save it to unlock experiment insights.",
            "mode": "demo",
            "model": DEMO_MODEL,
        }

    type_counts = Counter(str(e.get("calc_type") or "other") for e in entries)
    reagent_counts = Counter(
        str(e.get("chemical_name") or "").strip()
        for e in entries
        if str(e.get("chemical_name") or "").strip()
        and str(e.get("chemical_name") or "").strip() not in ("Mass Conversion", "Volume Conversion")
    )

    warnings: list[dict[str, str]] = []
    seen_warnings: set[str] = set()

    for entry in entries:
        title = str(entry.get("title") or "Calculation")
        ct = str(entry.get("calc_type") or "")
        inputs = entry.get("inputs_json") or {}
        res_val = entry.get("result_value")
        res_unit = str(entry.get("result_unit") or "")

        if ct == "molarity":
            m = float(inputs.get("molarity") or 0)
            if m >= 5.0:
                key = f"high-m-{title}"
                if key not in seen_warnings:
                    seen_warnings.add(key)
                    warnings.append({"level": "warning", "title": f"High concentration stock: {title}", "detail": f"{m} M may approach solubility limits — warm/stir carefully and verify saturation before cooling."})
        elif ct == "normality":
            n = float(inputs.get("normality") or 0)
            if n >= 5.0:
                key = f"high-n-{title}"
                if key not in seen_warnings:
                    seen_warnings.add(key)
                    warnings.append({"level": "warning", "title": f"Concentrated normality prep: {title}", "detail": f"{n} N corrosive stock requires fume hood, cooling, and acid-to-water addition."})

        vol = float(inputs.get("volume") or 0)
        vol_unit = str(inputs.get("volume_unit") or "mL")
        vol_l = vol if vol_unit == "L" else (vol / 1000.0 if vol_unit == "mL" else vol / 1_000_000.0)
        if vol_l >= 5.0:
            key = f"large-v-{title}"
            if key not in seen_warnings:
                seen_warnings.add(key)
                warnings.append({"level": "info", "title": f"Large batch volume: {title}", "detail": f"{vol_l:g} L requires a carboy or large mixing vessel and extended homogenization."})

        if ct in ("molarity", "normality") and res_val is not None and res_unit == "g":
            val_g = float(res_val)
            if 0 < val_g < 0.001:
                key = f"micro-{title}"
                if key not in seen_warnings:
                    seen_warnings.add(key)
                    warnings.append({"level": "warning", "title": f"Micro-weigh alert: {title}", "detail": f"{val_g * 1000:g} mg is below typical balance accuracy. Prepare a 10×–100× concentrated stock and dilute instead."})

    top_reagents = [{"name": name, "count": cnt} for name, cnt in reagent_counts.most_common(4)]
    suggested = [
        f"Create a reusable template for {name} (used {cnt}× in recent history)."
        for name, cnt in reagent_counts.most_common(2)
        if cnt >= 2
    ]
    if not suggested and top_reagents:
        suggested.append(f"Bookmark your {top_reagents[0]['name']} calculation as a template if prepared repeatedly.")

    most_common_type = type_counts.most_common(1)[0][0]
    summary = (
        f"Analyzed {total} calculation{'s' if total != 1 else ''}: most frequent module is {most_common_type.title()} "
        f"({type_counts[most_common_type]} run{'s' if type_counts[most_common_type] != 1 else ''})"
        + (f", top reagent is {top_reagents[0]['name']} ({top_reagents[0]['count']}×)." if top_reagents else ".")
    )

    return {
        "total_calculations": total,
        "by_type": dict(type_counts),
        "top_reagents": top_reagents,
        "warnings": warnings[:8],
        "suggested_templates": suggested,
        "summary": summary,
        "mode": "demo",
        "model": DEMO_MODEL,
    }


def chat_reply(
    *,
    message: str,
    history: list[dict[str, str]] | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Answer common laboratory chemistry questions deterministically without inventing MWs."""
    text = (message or "").strip()
    low = text.lower()

    # Check if the user typed a direct solution-prep or conversion problem first.
    parsed = parse_problem(text)
    if parsed["parsed"]:
        return {
            "reply": f"I parsed your request and calculated the exact result deterministically:\n\n{parsed['explanation']}",
            "parsed_problem": parsed,
            "suggestions": [
                "Generate a bench SOP for this solution",
                "Explain safety & n-factor notes",
                "What glassware should I use?",
            ],
            "mode": "demo",
            "model": DEMO_MODEL,
        }

    if "molarity" in low and "normality" in low:
        reply = (
            "Molarity (M) measures moles of solute per liter of solution: M = moles / L, so mass (g) = M × V(L) × MW.\n\n"
            "Normality (N) measures gram-equivalents per liter: N = M × n-factor, where n-factor depends on the specific reaction "
            "(e.g., H₂SO₄ has n = 2 for complete neutralization, so 0.5 M H₂SO₄ = 1.0 N H₂SO₄; NaCl/HCl/NaOH have n = 1)."
        )
    elif "dilut" in low or "c1v1" in low or "c₁v₁" in low:
        reply = (
            "Use the dilution law: C₁ × V₁ = C₂ × V₂ (keep concentration units identical and volume units identical).\n\n"
            "Example: To make 100 mL of 0.1 M NaCl from a 1.0 M stock:\n"
            "V₁ = (0.1 × 100) ÷ 1.0 = 10 mL of stock + 90 mL deionized water (bring meniscus to 100 mL)."
        )
    elif "buffer" in low or "tris" in low or "pbs" in low or "ph" in low:
        reply = (
            "Tips for preparing aqueous biological buffers (e.g., Tris-HCl, phosphate buffer):\n"
            "1. Dissolve solid reagent in ~75–80% of the final volume of deionized water.\n"
            "2. Equilibrate to working temperature (Tris pKa shifts ~−0.028 pH/°C!).\n"
            "3. Adjust pH slowly with dilute HCl or NaOH while stirring.\n"
            "4. Bring to the final volume mark in a volumetric flask and mix well."
        )
    elif "n-factor" in low or "n factor" in low or "equivalent" in low:
        reply = (
            "Equivalent Weight = Molecular Weight ÷ n-factor.\n"
            "• Acids: replaceable H⁺ ions donated (HCl → 1, H₂SO₄ → 2, Citric acid → 3).\n"
            "• Bases: OH⁻ ions released or H⁺ accepted (NaOH → 1, KOH → 1, Na₂CO₃ → 2).\n"
            "• Redox / salts: electrons transferred or total valence change.\n\n"
            "Always confirm n against your exact balanced reaction and reagent bottle SDS."
        )
    elif "formula" in low or "molecular weight" in low or "mw" in low:
        reply = (
            "Switch to the 'Formula MW' tab (or click 'Estimate MW from Formula' inside Add Custom Chemical) to calculate "
            "exact IUPAC molecular weight — including parentheses like Ca(OH)₂ or (NH₄)₂SO₄ and hydrates like MgSO₄·7H₂O."
        )
    elif "weigh" in low or "micro" in low or "pipet" in low or "balance" in low:
        reply = (
            "Weighing & accuracy tip: if required mass is under ~1 mg, weighing directly causes large error on standard balances. "
            "Instead, prepare a 10× or 100× concentrated stock (e.g. 10–100 mg) and dilute volumetrically to your final target."
        )
    elif "safety" in low or "sds" in low or "acid" in low:
        reply = (
            "Core bench safety rule: always add concentrated ACID slowly to WATER with stirring and cooling (never water to acid). "
            "Wear splash goggles, nitrile gloves, and a lab coat, work in a fume hood for fuming reagents, and verify every hazard on the official SDS."
        )
    else:
        ctx_line = ""
        if context and context.get("chemical_name"):
            ctx_line = f"\n\nActive workspace calculation: {context.get('chemical_name')} ({context.get('calc_type', 'solution')})."
        reply = (
            "I'm running in LaboraX's built-in zero-key Demo/Offline AI mode! I can:\n"
            "• Parse preparation prompts (e.g. \"Make 250 mL of 0.1 M NaCl\") and run exact Decimal calculations\n"
            "• Explain molarity vs normality, n-factor, serial dilutions (C₁V₁ = C₂V₂), buffers, and weighing accuracy\n"
            "• Estimate IUPAC molecular weight from any formula (parentheses & hydrates supported)\n"
            "• Generate printable bench SOPs and safety/SDS notes"
            + ctx_line
            + "\n\n(Add GEMINI_API_KEY in Render Dashboard anytime to upgrade to Gemini 2.5 Flash.)"
        )

    return {
        "reply": reply,
        "parsed_problem": None,
        "suggestions": [
            "Make 250 mL of 0.1 M NaCl",
            "Prepare 500 mL 0.5 N H2SO4",
            "Difference between molarity and normality?",
            "How does C1V1 = C2V2 dilution work?",
        ],
        "mode": "demo",
        "model": DEMO_MODEL,
    }
