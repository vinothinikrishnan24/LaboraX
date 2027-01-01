/**
 * LaboraX offline scientific calculation engine.
 * Mirrors backend/services/calculators/* 1:1 so offline & online results match identically.
 */

import {
  normalizeMassUnit,
  normalizeVolumeUnit,
  massUnitDisplay,
  volumeUnitDisplay,
  toSubscriptFormula,
} from './utils.js';

const VOLUME_TO_LITERS = {
  uL: 1e-6,
  mL: 1e-3,
  L: 1,
};

const MASS_TO_GRAMS = {
  ug: 1e-6,
  mg: 1e-3,
  g: 1,
  kg: 1e3,
};

/**
 * Removes IEEE-754 floating-point noise (e.g. 2.9220000000000006 -> 2.922).
 */
export function cleanNumber(value, sigDigits = 12) {
  const num = Number(value);
  if (!Number.isFinite(num)) return 0;
  if (num === 0) return 0;
  return Number(num.toPrecision(sigDigits));
}

export function formatMassG(value) {
  const num = cleanNumber(value);
  if (num === 0) return '0.0000';
  const abs = Math.abs(num);
  if (abs >= 1000) return num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (abs >= 0.01) return num.toLocaleString('en-US', { minimumFractionDigits: 4, maximumFractionDigits: 4 });
  if (abs >= 0.0001) return num.toFixed(6).replace(/0+$/, '').replace(/\.$/, '.0');
  return num.toExponential(3);
}

export function formatMassMg(value) {
  const num = cleanNumber(value);
  if (num === 0) return '0.0';
  const abs = Math.abs(num);
  if (abs >= 100000) return num.toLocaleString('en-US', { maximumFractionDigits: 0 });
  if (abs >= 100) return num.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  if (abs >= 1) return num.toLocaleString('en-US', { minimumFractionDigits: 3, maximumFractionDigits: 3 }).replace(/(\.\d*[1-9])0+$/, '$1').replace(/\.000$/, '.0');
  if (abs >= 0.001) return num.toFixed(4).replace(/0+$/, '');
  return num.toExponential(3);
}

export function formatMassUg(value) {
  const num = cleanNumber(value);
  if (num === 0) return '0';
  const abs = Math.abs(num);
  if (abs >= 1e5) return num.toExponential(3);
  if (abs >= 10) return num.toLocaleString('en-US', { maximumFractionDigits: 2 });
  return num.toFixed(4).replace(/0+$/, '').replace(/\.$/, '');
}

export function formatVolumeValue(value, unit = 'mL') {
  const num = cleanNumber(value);
  if (num === 0) return '0';
  const abs = Math.abs(num);
  if (abs >= 100000) return num.toLocaleString('en-US', { maximumFractionDigits: 2 });
  if (abs >= 1) {
    const decimals = unit === 'L' ? 4 : 3;
    return Number(num.toFixed(decimals)).toLocaleString('en-US', { maximumFractionDigits: decimals });
  }
  if (abs >= 0.0001) return String(cleanNumber(num, 6));
  return num.toExponential(3);
}

export function formatConversionValue(value) {
  const num = cleanNumber(value);
  if (num === 0) return '0';
  const abs = Math.abs(num);
  if (abs >= 1e9 || (abs > 0 && abs < 1e-6)) {
    return num.toExponential(4);
  }
  if (abs >= 1000) {
    return num.toLocaleString('en-US', { maximumFractionDigits: 4 });
  }
  if (abs >= 1) {
    return String(cleanNumber(num, 8));
  }
  return num.toFixed(8).replace(/0+$/, '').replace(/\.$/, '');
}

export function formatFixedTrim(value, maxDecimals = 6) {
  const num = cleanNumber(value);
  if (num === 0) return '0';
  const abs = Math.abs(num);
  if (abs >= 1e9 || (abs > 0 && abs < 1e-6)) return num.toExponential(4);
  return num.toFixed(maxDecimals).replace(/\.?0+$/, '');
}

export function getNFactorHint(chemicalName = '', formula = '', nFactor = null) {
  const key = `${chemicalName} ${formula}`.toLowerCase();
  if (key.includes('h2so4') || key.includes('h₂so₄') || key.includes('sulfuric')) {
    return 'Diprotic acid: 1 mol H₂SO₄ donates 2 mol H⁺ ions in complete acid–base neutralization (n = 2).';
  }
  if (key.includes('h3po4') || key.includes('h₃po₄') || key.includes('phosphoric')) {
    return 'Triprotic acid: n = 3 for complete neutralization to PO₄³⁻ (use n = 1 or 2 for partial titration).';
  }
  if (key.includes('hcl') || key.includes('hydrochloric')) {
    return 'Monoprotic strong acid: 1 mol HCl donates 1 mol H⁺ ion (n = 1).';
  }
  if (key.includes('hno3') || key.includes('hno₃') || key.includes('nitric')) {
    return 'Monoprotic strong acid: 1 mol HNO₃ donates 1 mol H⁺ ion (n = 1).';
  }
  if (key.includes('ch3cooh') || key.includes('acetic')) {
    return 'Monoprotic weak acid: 1 ionizable carboxylic proton (n = 1).';
  }
  if (key.includes('naoh') || key.includes('sodium hydroxide') || key.includes('koh') || key.includes('potassium hydroxide')) {
    return 'Monoacidic strong base: 1 mol yields 1 mol OH⁻ ions (n = 1).';
  }
  if (key.includes('ca(oh)2') || key.includes('ca(oh)₂') || key.includes('calcium hydroxide')) {
    return 'Diacidic base: 1 mol yields 2 mol OH⁻ ions (n = 2).';
  }
  if (key.includes('na2co3') || key.includes('na₂co₃') || key.includes('sodium carbonate')) {
    return 'Dibasic carbonate salt: n = 2 for complete neutralization to H₂CO₃ / CO₂.';
  }
  if (key.includes('nahco3') || key.includes('nahco₃') || key.includes('bicarbonate')) {
    return 'Typically n = 1 in standard monoprotic acid–base titration.';
  }
  if (key.includes('citric')) {
    return 'Triprotic organic acid: n = 3 for complete neutralization of all three carboxyl groups.';
  }
  if (key.includes('oxalic')) {
    return 'Diprotic acid / 2-electron redox reagent: commonly n = 2.';
  }
  if (key.includes('edta')) {
    return 'Chelating agent: verify stoichiometry for metal complexation or acid–base titration.';
  }
  if (key.includes('boric') || key.includes('h3bo3')) {
    return 'Weak monobasic Lewis acid in water: typically n = 1.';
  }
  if (nFactor && Number(nFactor) > 1) {
    return `Reaction valence set to n = ${cleanNumber(nFactor)}. Confirm electron/proton transfer stoichiometry for your exact protocol.`;
  }
  return 'Set n-factor to the number of replaceable H⁺, OH⁻, ionic charge equivalents, or electrons transferred per mole in your reaction.';
}

export function calcMolarity(input) {
  const chemicalName = String(input.chemical_name ?? input.chemicalName ?? 'Custom Solution').trim() || 'Custom Solution';
  const rawFormula = String(input.molecular_formula ?? input.molecularFormula ?? '').trim();
  const formulaDisplay = toSubscriptFormula(rawFormula);
  const mw = Number(input.molecular_weight ?? input.molecularWeight);
  const molarity = Number(input.molarity);
  const volume = Number(input.volume);
  const volumeUnit = normalizeVolumeUnit(input.volume_unit ?? input.volumeUnit ?? 'mL');
  const unitLabel = volumeUnitDisplay(volumeUnit);

  if (!Number.isFinite(mw) || mw <= 0) throw new Error('Molecular weight must be greater than 0 g/mol.');
  if (!Number.isFinite(molarity) || molarity <= 0) throw new Error('Molarity must be greater than 0 M.');
  if (!Number.isFinite(volume) || volume <= 0) throw new Error('Volume must be greater than 0.');

  const volumeL = cleanNumber(volume * VOLUME_TO_LITERS[volumeUnit]);
  const volumeMl = cleanNumber(volumeL * 1000);
  const moles = cleanNumber(molarity * volumeL);
  const massG = cleanNumber(moles * mw);
  const massMg = cleanNumber(massG * 1000);
  const massUg = cleanNumber(massG * 1e6);

  const formulaUsed = 'Mass (g) = Molarity (M) × Volume (L) × Molecular Weight (g/mol)';

  const steps = [
    {
      step: 1,
      title: 'Identify Given Parameters',
      expression: `${chemicalName}${formulaDisplay ? ` (${formulaDisplay})` : ''} · MW = ${formatFixedTrim(mw, 4)} g/mol · M = ${formatFixedTrim(molarity, 6)} mol/L · V = ${formatFixedTrim(volume, 6)} ${unitLabel}`,
    },
    {
      step: 2,
      title: 'Convert Volume to Liters',
      expression:
        volumeUnit === 'L'
          ? `V(L) = ${formatFixedTrim(volume, 6)} L`
          : volumeUnit === 'mL'
            ? `V(L) = ${formatFixedTrim(volume, 6)} mL ÷ 1,000 = ${formatFixedTrim(volumeL, 6)} L`
            : `V(L) = ${formatFixedTrim(volume, 6)} µL ÷ 1,000,000 = ${formatFixedTrim(volumeL, 9)} L`,
    },
    {
      step: 3,
      title: 'Calculate Required Moles of Solute',
      expression: `n = M × V(L) = ${formatFixedTrim(molarity, 6)} mol/L × ${formatFixedTrim(volumeL, 9)} L = ${formatFixedTrim(moles, 8)} mol`,
    },
    {
      step: 4,
      title: 'Compute Required Mass in Grams',
      expression: `Mass = n × MW = ${formatFixedTrim(moles, 8)} mol × ${formatFixedTrim(mw, 4)} g/mol = ${formatMassG(massG)} g`,
    },
    {
      step: 5,
      title: 'Convert to Laboratory Weighing Units',
      expression: `${formatMassG(massG)} g = ${formatMassMg(massMg)} mg = ${formatMassUg(massUg)} µg`,
    },
  ];

  const summary = {
    chemical_name: chemicalName,
    molecular_formula: formulaDisplay || rawFormula || '—',
    molecular_weight_g_mol: cleanNumber(mw, 8),
    molarity_M: cleanNumber(molarity, 8),
    volume_input: `${formatFixedTrim(volume, 6)} ${unitLabel}`,
    volume_ml: volumeMl,
    volume_l: volumeL,
    moles_required: moles,
    mass_g: massG,
    mass_mg: massMg,
    mass_ug: massUg,
  };

  return {
    calc_type: 'molarity',
    chemical_name: chemicalName,
    molecular_formula: formulaDisplay || rawFormula,
    molecular_weight: cleanNumber(mw, 8),
    molarity: cleanNumber(molarity, 8),
    volume: cleanNumber(volume, 8),
    volume_unit: volumeUnit,
    mass_g: massG,
    mass_mg: massMg,
    mass_ug: massUg,
    volume_ml: volumeMl,
    volume_l: volumeL,
    moles_required: moles,
    formula_used: formulaUsed,
    steps,
    summary,
  };
}

export function calcNormality(input) {
  const chemicalName = String(input.chemical_name ?? input.chemicalName ?? 'Custom Reagent').trim() || 'Custom Reagent';
  const rawFormula = String(input.molecular_formula ?? input.molecularFormula ?? '').trim();
  const formulaDisplay = toSubscriptFormula(rawFormula);
  const mw = Number(input.molecular_weight ?? input.molecularWeight);
  const normality = Number(input.normality);
  const nFactor = Number(input.n_factor ?? input.nFactor);
  const volume = Number(input.volume);
  const volumeUnit = normalizeVolumeUnit(input.volume_unit ?? input.volumeUnit ?? 'mL');
  const unitLabel = volumeUnitDisplay(volumeUnit);

  if (!Number.isFinite(mw) || mw <= 0) throw new Error('Molecular weight must be greater than 0 g/mol.');
  if (!Number.isFinite(normality) || normality <= 0) throw new Error('Normality must be greater than 0 N.');
  if (!Number.isFinite(nFactor) || nFactor <= 0) throw new Error('n-factor must be greater than 0.');
  if (!Number.isFinite(volume) || volume <= 0) throw new Error('Volume must be greater than 0.');

  const eqWeight = cleanNumber(mw / nFactor);
  const volumeL = cleanNumber(volume * VOLUME_TO_LITERS[volumeUnit]);
  const volumeMl = cleanNumber(volumeL * 1000);
  const equivalents = cleanNumber(normality * volumeL);
  const massG = cleanNumber(equivalents * eqWeight);
  const massMg = cleanNumber(massG * 1000);
  const massUg = cleanNumber(massG * 1e6);

  const formulaUsed = 'Eq. Wt. = MW / n-factor  |  Mass (g) = Normality (N) × Volume (L) × Eq. Wt.';

  const steps = [
    {
      step: 1,
      title: 'Calculate Equivalent Weight (Eq. Wt.)',
      expression: `Eq. Wt. = MW ÷ n-factor = ${formatFixedTrim(mw, 4)} ÷ ${formatFixedTrim(nFactor, 4)} = ${formatFixedTrim(eqWeight, 4)} g/eq`,
    },
    {
      step: 2,
      title: 'Convert Volume to Liters',
      expression:
        volumeUnit === 'L'
          ? `V(L) = ${formatFixedTrim(volume, 6)} L`
          : volumeUnit === 'mL'
            ? `V(L) = ${formatFixedTrim(volume, 6)} mL ÷ 1,000 = ${formatFixedTrim(volumeL, 6)} L`
            : `V(L) = ${formatFixedTrim(volume, 6)} µL ÷ 1,000,000 = ${formatFixedTrim(volumeL, 9)} L`,
    },
    {
      step: 3,
      title: 'Calculate Gram Equivalents Required',
      expression: `Equivalents = N × V(L) = ${formatFixedTrim(normality, 6)} eq/L × ${formatFixedTrim(volumeL, 9)} L = ${formatFixedTrim(equivalents, 8)} eq`,
    },
    {
      step: 4,
      title: 'Compute Required Mass in Grams',
      expression: `Mass = Equivalents × Eq. Wt. = ${formatFixedTrim(equivalents, 8)} eq × ${formatFixedTrim(eqWeight, 4)} g/eq = ${formatMassG(massG)} g`,
    },
    {
      step: 5,
      title: 'Convert to Laboratory Weighing Units',
      expression: `${formatMassG(massG)} g = ${formatMassMg(massMg)} mg = ${formatMassUg(massUg)} µg`,
    },
  ];

  const summary = {
    chemical_name: chemicalName,
    molecular_formula: formulaDisplay || rawFormula || '—',
    molecular_weight_g_mol: cleanNumber(mw, 8),
    n_factor: cleanNumber(nFactor, 6),
    equivalent_weight_g_eq: eqWeight,
    normality_N: cleanNumber(normality, 8),
    volume_input: `${formatFixedTrim(volume, 6)} ${unitLabel}`,
    volume_ml: volumeMl,
    volume_l: volumeL,
    mass_g: massG,
    mass_mg: massMg,
    mass_ug: massUg,
  };

  return {
    calc_type: 'normality',
    chemical_name: chemicalName,
    molecular_formula: formulaDisplay || rawFormula,
    molecular_weight: cleanNumber(mw, 8),
    normality: cleanNumber(normality, 8),
    n_factor: cleanNumber(nFactor, 6),
    equivalent_weight: eqWeight,
    volume: cleanNumber(volume, 8),
    volume_unit: volumeUnit,
    mass_g: massG,
    mass_mg: massMg,
    mass_ug: massUg,
    volume_ml: volumeMl,
    volume_l: volumeL,
    formula_used: formulaUsed,
    steps,
    summary,
  };
}

export function calcMass(input) {
  const value = Number(input.value);
  const unit = normalizeMassUnit(input.unit ?? 'mg');
  const label = massUnitDisplay(unit);

  if (!Number.isFinite(value) || value < 0) {
    throw new Error('Mass value must be a non-negative number.');
  }

  const g = cleanNumber(value * MASS_TO_GRAMS[unit]);
  const ug = cleanNumber(g * 1e6);
  const mg = cleanNumber(g * 1e3);
  const kg = cleanNumber(g / 1e3);

  const formulaUsed = '1 kg = 1,000 g = 1,000,000 mg = 1,000,000,000 µg';

  const steps = [
    {
      step: 1,
      title: 'Normalize Input Mass to Grams (SI Reference)',
      expression:
        unit === 'g'
          ? `m(g) = ${formatConversionValue(value)} g`
          : `m(g) = ${formatConversionValue(value)} ${label} × ${MASS_TO_GRAMS[unit]} = ${formatConversionValue(g)} g`,
    },
    {
      step: 2,
      title: 'Convert to Micrograms (µg) and Milligrams (mg)',
      expression: `${formatConversionValue(g)} g = ${formatConversionValue(mg)} mg = ${formatConversionValue(ug)} µg`,
    },
    {
      step: 3,
      title: 'Convert to Kilograms (kg)',
      expression: `${formatConversionValue(g)} g ÷ 1,000 = ${formatConversionValue(kg)} kg`,
    },
  ];

  return {
    calc_type: 'mass',
    input_value: cleanNumber(value),
    input_unit: unit,
    ug,
    mg,
    g,
    kg,
    formula_used: formulaUsed,
    steps,
    summary: {
      input: `${formatConversionValue(value)} ${label}`,
      micrograms_ug: `${formatConversionValue(ug)} µg`,
      milligrams_mg: `${formatConversionValue(mg)} mg`,
      grams_g: `${formatConversionValue(g)} g`,
      kilograms_kg: `${formatConversionValue(kg)} kg`,
    },
  };
}

export function calcVolume(input) {
  const value = Number(input.value);
  const unit = normalizeVolumeUnit(input.unit ?? 'mL');
  const label = volumeUnitDisplay(unit);

  if (!Number.isFinite(value) || value < 0) {
    throw new Error('Volume value must be a non-negative number.');
  }

  const L = cleanNumber(value * VOLUME_TO_LITERS[unit]);
  const mL = cleanNumber(L * 1e3);
  const uL = cleanNumber(L * 1e6);

  const formulaUsed = '1 L = 1,000 mL = 1,000,000 µL';

  const steps = [
    {
      step: 1,
      title: 'Normalize Input Volume to Liters (SI Reference)',
      expression:
        unit === 'L'
          ? `V(L) = ${formatConversionValue(value)} L`
          : `V(L) = ${formatConversionValue(value)} ${label} × ${VOLUME_TO_LITERS[unit]} = ${formatConversionValue(L)} L`,
    },
    {
      step: 2,
      title: 'Convert to Milliliters (mL)',
      expression: `${formatConversionValue(L)} L × 1,000 = ${formatConversionValue(mL)} mL`,
    },
    {
      step: 3,
      title: 'Convert to Microliters (µL)',
      expression: `${formatConversionValue(L)} L × 1,000,000 = ${formatConversionValue(uL)} µL`,
    },
  ];

  return {
    calc_type: 'volume',
    input_value: cleanNumber(value),
    input_unit: unit,
    uL,
    mL,
    L,
    formula_used: formulaUsed,
    steps,
    summary: {
      input: `${formatConversionValue(value)} ${label}`,
      microliters_uL: `${formatConversionValue(uL)} µL`,
      milliliters_mL: `${formatConversionValue(mL)} mL`,
      liters_L: `${formatConversionValue(L)} L`,
    },
  };
}

/**
 * Normalize step objects returned from either local math engine or backend API
 * (supports both {step, title, expression} and plain strings).
 */
export function normalizeSteps(steps = []) {
  if (!Array.isArray(steps)) return [];
  return steps.map((item, idx) => {
    if (typeof item === 'string') {
      return { step: idx + 1, title: `Step ${idx + 1}`, expression: item };
    }
    return {
      step: item.step ?? item.number ?? idx + 1,
      title: item.title ?? item.label ?? `Step ${idx + 1}`,
      expression: item.expression ?? item.detail ?? item.formula ?? item.text ?? '',
    };
  });
}

/**
 * Build a plain-text clipboard report for any calculation result.
 */
export function buildCopyText(result) {
  if (!result) return '';
  const lines = ['LaboraX — Scientific Calculation Report'];
  if (result.calc_type === 'molarity') {
    lines.push(`Type: Molarity Solution Preparation`);
    lines.push(`Chemical: ${result.chemical_name}${result.molecular_formula ? ` (${result.molecular_formula})` : ''}`);
    lines.push(`Required Mass: ${formatMassG(result.mass_g)} g (${formatMassMg(result.mass_mg)} mg / ${formatMassUg(result.mass_ug)} µg)`);
    lines.push(`Target: ${formatFixedTrim(result.molarity, 6)} M in ${formatVolumeValue(result.volume_ml, 'mL')} mL (${formatVolumeValue(result.volume_l, 'L')} L)`);
    lines.push(`MW: ${formatFixedTrim(result.molecular_weight, 4)} g/mol`);
  } else if (result.calc_type === 'normality') {
    lines.push(`Type: Normality Solution Preparation`);
    lines.push(`Chemical: ${result.chemical_name}${result.molecular_formula ? ` (${result.molecular_formula})` : ''}`);
    lines.push(`Required Mass: ${formatMassG(result.mass_g)} g (${formatMassMg(result.mass_mg)} mg / ${formatMassUg(result.mass_ug)} µg)`);
    lines.push(`Target: ${formatFixedTrim(result.normality, 6)} N (n = ${formatFixedTrim(result.n_factor, 4)}, Eq. Wt. = ${formatFixedTrim(result.equivalent_weight, 4)} g/eq) in ${formatVolumeValue(result.volume_ml, 'mL')} mL`);
    lines.push(`MW: ${formatFixedTrim(result.molecular_weight, 4)} g/mol`);
  } else if (result.calc_type === 'mass') {
    lines.push(`Type: Mass Conversion`);
    lines.push(`Input: ${formatConversionValue(result.input_value)} ${massUnitDisplay(result.input_unit)}`);
    lines.push(`µg: ${formatConversionValue(result.ug)} µg | mg: ${formatConversionValue(result.mg)} mg | g: ${formatConversionValue(result.g)} g | kg: ${formatConversionValue(result.kg)} kg`);
  } else if (result.calc_type === 'volume') {
    lines.push(`Type: Liquid Volume Conversion`);
    lines.push(`Input: ${formatConversionValue(result.input_value)} ${volumeUnitDisplay(result.input_unit)}`);
    lines.push(`µL: ${formatConversionValue(result.uL)} µL | mL: ${formatConversionValue(result.mL)} mL | L: ${formatConversionValue(result.L)} L`);
  }
  if (result.formula_used) {
    lines.push(`Formula: ${result.formula_used}`);
  }
  const steps = normalizeSteps(result.steps);
  if (steps.length) {
    lines.push('', 'Steps:');
    steps.forEach((s) => lines.push(`${s.step}. ${s.title}: ${s.expression}`));
  }
  return lines.join('\n');
}
