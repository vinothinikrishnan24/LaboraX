"""Unit tests for pure scientific calculators and seed loader."""

from __future__ import annotations

import pytest

from backend.services.calculators import (
    calculate_mass_conversion,
    calculate_molarity,
    calculate_normality,
    calculate_volume_conversion,
)


def test_molarity_nacl_canonical() -> None:
    res = calculate_molarity(
        chemical_name="Sodium Chloride",
        molecular_formula="NaCl",
        molecular_weight=58.44,
        molarity=0.1,
        volume=500,
        volume_unit="mL",
    )
    assert res["mass_g"] == pytest.approx(2.922, rel=1e-9)
    assert res["mass_mg"] == pytest.approx(2922.0, rel=1e-9)
    assert res["mass_ug"] == pytest.approx(2_922_000.0, rel=1e-9)
    assert res["volume_ml"] == pytest.approx(500.0, rel=1e-9)
    assert res["volume_l"] == pytest.approx(0.5, rel=1e-9)
    assert len(res["steps"]) == 5
    assert "2.9220 g" in res["summary"]
    assert "2.922e+6 µg" in res["steps"][4]["result"]


def test_molarity_iaa_plant_growth_stock() -> None:
    res = calculate_molarity(
        chemical_name="Indole-3-acetic Acid",
        molecular_formula="C10H9NO2",
        molecular_weight=175.18,
        molarity=0.001,
        volume=100,
        volume_unit="mL",
    )
    assert res["mass_g"] == pytest.approx(0.017518, rel=1e-9)
    assert res["mass_mg"] == pytest.approx(17.518, rel=1e-9)
    assert res["mass_ug"] == pytest.approx(17518.0, rel=1e-9)
    assert res["volume_l"] == pytest.approx(0.1, rel=1e-9)
    assert len(res["steps"]) == 5


def test_molarity_tris_buffer_base_liters() -> None:
    res = calculate_molarity(
        chemical_name="Tris Base",
        molecular_formula="C4H11NO3",
        molecular_weight=121.14,
        molarity=1.0,
        volume=1.0,
        volume_unit="L",
    )
    assert res["mass_g"] == pytest.approx(121.14, rel=1e-9)
    assert res["mass_mg"] == pytest.approx(121140.0, rel=1e-9)
    assert res["volume_ml"] == pytest.approx(1000.0, rel=1e-9)
    assert res["volume_l"] == pytest.approx(1.0, rel=1e-9)
    assert "121.1400 g" in res["summary"]


def test_molarity_microliter_unit_unicode() -> None:
    res = calculate_molarity(
        molecular_weight=58.44,
        molarity=1.0,
        volume=500,
        volume_unit="µL",
    )
    assert res["volume_unit"] == "uL"
    assert res["volume_ml"] == pytest.approx(0.5, rel=1e-9)
    assert res["volume_l"] == pytest.approx(0.0005, rel=1e-9)
    assert res["mass_mg"] == pytest.approx(29.22, rel=1e-9)


def test_normality_h2so4_canonical() -> None:
    res = calculate_normality(
        chemical_name="Sulfuric Acid",
        molecular_formula="H2SO4",
        molecular_weight=98.08,
        normality=0.5,
        n_factor=2,
        volume=250,
        volume_unit="mL",
    )
    assert res["equivalent_weight"] == pytest.approx(49.04, rel=1e-9)
    assert res["mass_g"] == pytest.approx(6.13, rel=1e-9)
    assert res["mass_mg"] == pytest.approx(6130.0, rel=1e-9)
    assert res["mass_ug"] == pytest.approx(6_130_000.0, rel=1e-9)
    assert res["volume_ml"] == pytest.approx(250.0, rel=1e-9)
    assert res["volume_l"] == pytest.approx(0.25, rel=1e-9)
    assert len(res["steps"]) == 5
    assert "6.1300 g" in res["summary"]
    assert "6.130e+6 µg" in res["steps"][4]["result"]


def test_mass_conversion_250_mg() -> None:
    res = calculate_mass_conversion(250, "mg")
    assert res["ug"] == pytest.approx(250_000.0, rel=1e-9)
    assert res["mg"] == pytest.approx(250.0, rel=1e-9)
    assert res["g"] == pytest.approx(0.25, rel=1e-9)
    assert res["kg"] == pytest.approx(0.00025, rel=1e-9)
    assert len(res["steps"]) == 4


def test_mass_conversion_zero_allowed() -> None:
    res = calculate_mass_conversion(0, "µg")
    assert res["unit"] == "ug"
    assert res["ug"] == 0.0
    assert res["mg"] == 0.0
    assert res["g"] == 0.0
    assert res["kg"] == 0.0


def test_volume_conversion_50_ml() -> None:
    res = calculate_volume_conversion(50, "mL")
    assert res["uL"] == pytest.approx(50_000.0, rel=1e-9)
    assert res["mL"] == pytest.approx(50.0, rel=1e-9)
    assert res["L"] == pytest.approx(0.05, rel=1e-9)
    assert len(res["steps"]) == 3


def test_negative_or_zero_validation() -> None:
    with pytest.raises(ValueError):
        calculate_molarity(molecular_weight=0, molarity=0.1, volume=100, volume_unit="mL")
    with pytest.raises(ValueError):
        calculate_normality(
            molecular_weight=98.08, normality=0.5, n_factor=0, volume=250, volume_unit="mL"
        )
    with pytest.raises(ValueError):
        calculate_mass_conversion(-1, "mg")
    with pytest.raises(ValueError):
        calculate_volume_conversion(-5, "mL")
