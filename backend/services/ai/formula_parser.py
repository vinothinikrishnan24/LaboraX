"""Pure deterministic IUPAC chemical formula parser and molecular weight estimator."""

from __future__ import annotations

import re
from typing import Any

# Standard IUPAC atomic weights (aligned with database/seed_chemicals.json).
ATOMIC_WEIGHTS: dict[str, float] = {
    "H": 1.008,
    "B": 10.81,
    "C": 12.011,
    "N": 14.007,
    "O": 15.999,
    "F": 18.998,
    "Na": 22.990,
    "Mg": 24.305,
    "Al": 26.982,
    "Si": 28.085,
    "P": 30.974,
    "S": 32.06,
    "Cl": 35.45,
    "K": 39.098,
    "Ca": 40.078,
    "Cr": 51.996,
    "Mn": 54.938,
    "Fe": 55.845,
    "Co": 58.933,
    "Cu": 63.546,
    "Zn": 65.38,
    "Br": 79.904,
    "Mo": 95.95,
    "Ag": 107.868,
    "I": 126.904,
    "Ba": 137.327,
    "Pb": 207.2,
}

_SUBSCRIPT_TO_ASCII = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_ASCII_TO_SUBSCRIPT = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")

_TOKEN_RE = re.compile(r"([A-Z][a-z]?|\d+(?:\.\d+)?|\(|\)|\[|\])")


def _to_subscript_display(formula_ascii: str) -> str:
    """Convert ASCII formula digits following element/closing-paren to Unicode subscripts."""
    parts = formula_ascii.split("·")
    rendered: list[str] = []
    for part in parts:
        p = re.sub(
            r"([A-Za-z)\]])(\d+)",
            lambda m: m.group(1) + m.group(2).translate(_ASCII_TO_SUBSCRIPT),
            part,
        )
        rendered.append(p)
    return "·".join(rendered)


def _parse_segment(segment: str) -> dict[str, float]:
    """Parse a single non-hydrate chemical formula segment into element counts."""
    seg = segment.strip()
    if not seg:
        raise ValueError("Empty segment in chemical formula.")

    # Optional leading stoichiometric coefficient (e.g. 7H2O in a hydrate segment).
    coeff = 1.0
    m_lead = re.match(r"^(\d+(?:\.\d+)?)\s*(.*)$", seg)
    if m_lead:
        coeff = float(m_lead.group(1))
        seg = m_lead.group(2).strip()
        if not seg or coeff <= 0:
            raise ValueError(f"Invalid coefficient in formula segment: '{segment}'.")

    # Verify the entire segment consists only of valid tokens.
    tokens = _TOKEN_RE.findall(seg)
    if "".join(tokens) != seg:
        raise ValueError(
            f"Unsupported characters in formula '{segment}'. Use standard element symbols, digits, (), and · for hydrates."
        )

    stack: list[dict[str, float]] = [{}]
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in ("(", "["):
            stack.append({})
            i += 1
        elif tok in (")", "]"):
            if len(stack) == 1:
                raise ValueError(f"Unmatched closing bracket '{tok}' in formula '{segment}'.")
            group = stack.pop()
            i += 1
            mult = 1.0
            if i < len(tokens) and re.fullmatch(r"\d+(?:\.\d+)?", tokens[i]):
                mult = float(tokens[i])
                i += 1
            if mult <= 0:
                raise ValueError("Subscript multiplier must be positive.")
            for sym, cnt in group.items():
                stack[-1][sym] = stack[-1].get(sym, 0.0) + cnt * mult
        elif re.fullmatch(r"[A-Z][a-z]?", tok):
            if tok not in ATOMIC_WEIGHTS:
                raise ValueError(
                    f"Unknown or unsupported element symbol '{tok}'. Supported common lab elements: {', '.join(sorted(ATOMIC_WEIGHTS.keys()))}."
                )
            i += 1
            cnt = 1.0
            if i < len(tokens) and re.fullmatch(r"\d+(?:\.\d+)?", tokens[i]):
                cnt = float(tokens[i])
                i += 1
            if cnt <= 0:
                raise ValueError(f"Invalid count for element '{tok}'.")
            stack[-1][tok] = stack[-1].get(tok, 0.0) + cnt
        else:
            raise ValueError(f"Unexpected token '{tok}' in formula '{segment}'.")

    if len(stack) != 1:
        raise ValueError(f"Unclosed bracket in formula '{segment}'.")

    result = stack[0]
    if not result:
        raise ValueError(f"No elements found in formula '{segment}'.")
    return {sym: cnt * coeff for sym, cnt in result.items()}


def _suggest_category(formula_ascii: str, counts: dict[str, float]) -> str:
    """Suggest a sensible LaboraX chemical category based on composition heuristics."""
    upper = formula_ascii.upper()
    if upper in ("H2SO4", "HCL", "HNO3", "H3PO4", "CH3COOH", "H3BO3"):
        return "Acids"
    if "OH" in formula_ascii and any(m in counts for m in ("Na", "K", "Ca", "Ba")):
        return "Bases"
    if "PO4" in upper or "TRIS" in upper or "HEPES" in upper or "HCO3" in upper:
        return "Buffers"
    if any(m in counts for m in ("Cu", "Zn", "Fe", "Mn", "Co", "Mo", "B")):
        return "Micronutrients"
    if "C" in counts and "H" in counts and "O" in counts and "N" not in counts and len(counts) == 3:
        return "Sugars & Nutrients"
    if "C" in counts and "H" in counts and "N" in counts:
        return "Organic / Buffers"
    if any(m in counts for m in ("Na", "K", "Mg", "Ca")) and any(x in counts for x in ("Cl", "S", "N")):
        return "Salts & Electrolytes"
    return "Custom Reagents"


def parse_formula(raw_formula: str) -> dict[str, Any]:
    """Parse a chemical formula and calculate exact IUPAC molecular weight."""
    text = (raw_formula or "").strip()
    if not text:
        raise ValueError("Please enter a chemical formula (e.g., NaCl, MgSO4·7H2O, Ca(OH)2).")
    if len(text) > 120:
        raise ValueError("Formula must be 120 characters or fewer.")

    # Normalize Unicode subscripts, hydrate separators, and strip whitespace.
    normalized = text.translate(_SUBSCRIPT_TO_ASCII)
    normalized = normalized.replace("•", "·").replace("⋅", "·").replace(".", "·").replace("*", "·")
    normalized = re.sub(r"\s+", "", normalized)

    # Reject ionic charges like ^2- or trailing +/- clearly.
    if "^" in normalized or "+" in normalized or normalized.endswith("-"):
        raise ValueError("Enter a neutral compound formula without ionic charges (e.g., Na2SO4 instead of SO4^2-).")

    segments = [seg for seg in normalized.split("·") if seg]
    if not segments:
        raise ValueError("Please enter a valid chemical formula.")

    total_counts: dict[str, float] = {}
    for seg in segments:
        seg_counts = _parse_segment(seg)
        for sym, cnt in seg_counts.items():
            total_counts[sym] = total_counts.get(sym, 0.0) + cnt

    elements: list[dict[str, Any]] = []
    mw_total = 0.0
    for sym, cnt in total_counts.items():
        aw = ATOMIC_WEIGHTS[sym]
        subtotal = round(cnt * aw, 4)
        mw_total += cnt * aw
        elements.append(
            {
                "symbol": sym,
                "count": int(cnt) if cnt == int(cnt) else round(cnt, 4),
                "atomic_weight": aw,
                "subtotal": subtotal,
            }
        )

    formula_ascii = "·".join(segments)
    return {
        "formula_ascii": formula_ascii,
        "formula_display": _to_subscript_display(formula_ascii),
        "molecular_weight": round(mw_total, 4),
        "elements": elements,
        "suggested_category": _suggest_category(formula_ascii, total_counts),
        "source_note": "Calculated from IUPAC standard atomic weights — verify against reagent bottle SDS.",
    }
