/**
 * LaboraX offline ES6+ AI Lab Assistant engine.
 * Exact deterministic mirror of backend/services/ai/* so all 6 AI features
 * work instantaneously offline and inside Capacitor Android APK.
 * All numerical math delegates to math.js / exact IUPAC atomic weights.
 */

import { calcMolarity, calcNormality, calcMass, calcVolume } from './math.js';

export const OFFLINE_MODEL = 'laborax-offline-v1';

export const ATOMIC_WEIGHTS = Object.freeze({
  H: 1.008, B: 10.81, C: 12.011, N: 14.007, O: 15.999, F: 18.998,
  Na: 22.990, Mg: 24.305, Al: 26.982, Si: 28.085, P: 30.974, S: 32.06,
  Cl: 35.45, K: 39.098, Ca: 40.078, Cr: 51.996, Mn: 54.938, Fe: 55.845,
  Co: 58.933, Cu: 63.546, Zn: 65.38, Br: 79.904, Mo: 95.95, Ag: 107.868,
  I: 126.904, Ba: 137.327, Pb: 207.2,
});

const SUB_TO_ASCII = { '₀': '0', '₁': '1', '₂': '2', '₃': '3', '₄': '4', '₅': '5', '₆': '6', '₇': '7', '₈': '8', '₉': '9' };
const ASCII_TO_SUB = { '0': '₀', '1': '₁', '2': '₂', '3': '₃', '4': '₄', '5': '₅', '6': '₆', '7': '₇', '8': '₈', '9': '₉' };

const REAGENT_SAFETY = {
  H2SO4: {
    stoich: 'Sulfuric acid (H₂SO₄) is a strong diprotic acid: complete neutralization transfers 2 H⁺ ions per molecule (Eq. Wt. = MW / 2 = 49.04 g/eq). In partial neutralization (to HSO₄⁻), n = 1.',
    hazards: [
      'Corrosive: wear chemical splash goggles, acid-resistant gloves, and lab coat.',
      'Always add ACID slowly to WATER with stirring and cooling (exothermic dilution).',
      'Work in a fume hood when diluting concentrated stock.',
    ],
  },
  HCL: {
    stoich: 'Hydrochloric acid (HCl) is a strong monoprotic acid: 1 H⁺ ion per molecule (Eq. Wt. = MW = 36.46 g/eq).',
    hazards: [
      'Corrosive and fuming: prepare inside a certified fume hood.',
      'Always add concentrated acid slowly to water, never water to acid.',
    ],
  },
  NAOH: {
    stoich: 'Sodium hydroxide (NaOH) is a strong monoprotic base: 1 OH⁻ ion per formula unit (Eq. Wt. = MW = 40.00 g/eq).',
    hazards: [
      'Corrosive caustic solid; dissolution in water is strongly exothermic.',
      'Hygroscopic pellets: weigh quickly and store tightly capped in plastic bottles.',
    ],
  },
  KOH: {
    stoich: 'Potassium hydroxide (KOH) is a strong monoprotic base: 1 OH⁻ ion per formula unit (Eq. Wt. = MW = 56.11 g/eq).',
    hazards: ['Highly corrosive and hygroscopic; exothermic dissolution — chill water for concentrated stocks.'],
  },
  C6H8O7: {
    stoich: 'Citric acid (C₆H₈O₇) is a triprotic organic acid (3 ionizable protons; Eq. Wt. = 64.04 g/eq).',
    hazards: ['Eye irritant: wear safety goggles and avoid dust inhalation.'],
  },
  NA2CO3: {
    stoich: 'Sodium carbonate (Na₂CO₃) is a dibasic primary standard carbonate: neutralizes 2 H⁺ ions (CO₃²⁻ + 2 H⁺ → H₂CO₃).',
    hazards: ['Mild alkaline irritant; dry at 110 °C before primary-standard weighing if high accuracy is needed.'],
  },
  C10H9NO2: {
    stoich: 'Indole-3-acetic acid (IAA) is a plant growth regulator typically prepared in molarity (mM / µM) or mg/L stocks.',
    hazards: [
      'Light-sensitive auxin: dissolve in a small volume of 1 M NaOH or ethanol before bringing to volume.',
      'Store aliquots frozen (-20 °C) in amber tubes; filter-sterilize rather than autoclaving.',
    ],
  },
};

function subToAscii(str) {
  return String(str || '').replace(/[₀-₉]/g, (ch) => SUB_TO_ASCII[ch] || ch);
}

function toSubDisplay(ascii) {
  return ascii
    .split('·')
    .map((part) => part.replace(/([A-Za-z)\]])(\d+)/g, (_, p, d) => p + d.split('').map((c) => ASCII_TO_SUB[c] || c).join('')))
    .join('·');
}

function parseSegment(segment) {
  let seg = segment.trim();
  if (!seg) throw new Error('Empty segment in chemical formula.');

  let coeff = 1;
  const mLead = seg.match(/^(\d+(?:\.\d+)?)\s*(.*)$/);
  if (mLead) {
    coeff = Number(mLead[1]);
    seg = mLead[2].trim();
    if (!seg || !Number.isFinite(coeff) || coeff <= 0) {
      throw new Error(`Invalid coefficient in formula segment: '${segment}'.`);
    }
  }

  const tokens = seg.match(/([A-Z][a-z]?|\d+(?:\.\d+)?|\(|\)|\[|\])/g) || [];
  if (tokens.join('') !== seg) {
    throw new Error(`Unsupported characters in formula '${segment}'. Use standard element symbols, digits, (), and · for hydrates.`);
  }

  const stack = [{}];
  let i = 0;
  while (i < tokens.length) {
    const tok = tokens[i];
    if (tok === '(' || tok === '[') {
      stack.push({});
      i += 1;
    } else if (tok === ')' || tok === ']') {
      if (stack.length === 1) throw new Error(`Unmatched closing bracket '${tok}' in formula '${segment}'.`);
      const group = stack.pop();
      i += 1;
      let mult = 1;
      if (i < tokens.length && /^\d+(?:\.\d+)?$/.test(tokens[i])) {
        mult = Number(tokens[i]);
        i += 1;
      }
      if (mult <= 0) throw new Error('Subscript multiplier must be positive.');
      const top = stack[stack.length - 1];
      Object.entries(group).forEach(([sym, cnt]) => {
        top[sym] = (top[sym] || 0) + cnt * mult;
      });
    } else if (/^[A-Z][a-z]?$/.test(tok)) {
      if (!Object.prototype.hasOwnProperty.call(ATOMIC_WEIGHTS, tok)) {
        throw new Error(`Unknown or unsupported element symbol '${tok}'.`);
      }
      i += 1;
      let cnt = 1;
      if (i < tokens.length && /^\d+(?:\.\d+)?$/.test(tokens[i])) {
        cnt = Number(tokens[i]);
        i += 1;
      }
      if (cnt <= 0) throw new Error(`Invalid count for element '${tok}'.`);
      const top = stack[stack.length - 1];
      top[tok] = (top[tok] || 0) + cnt;
    } else {
      throw new Error(`Unexpected token '${tok}' in formula '${segment}'.`);
    }
  }

  if (stack.length !== 1) throw new Error(`Unclosed bracket in formula '${segment}'.`);
  const result = stack[0];
  if (!Object.keys(result).length) throw new Error(`No elements found in formula '${segment}'.`);
  const out = {};
  Object.entries(result).forEach(([sym, cnt]) => {
    out[sym] = cnt * coeff;
  });
  return out;
}

function suggestCategory(formulaAscii, counts) {
  const upper = formulaAscii.toUpperCase();
  if (['H2SO4', 'HCL', 'HNO3', 'H3PO4', 'CH3COOH', 'H3BO3'].includes(upper)) return 'Acids';
  if (formulaAscii.includes('OH') && ['Na', 'K', 'Ca', 'Ba'].some((m) => counts[m])) return 'Bases';
  if (upper.includes('PO4') || upper.includes('TRIS') || upper.includes('HEPES') || upper.includes('HCO3')) return 'Buffers';
  if (['Cu', 'Zn', 'Fe', 'Mn', 'Co', 'Mo', 'B'].some((m) => counts[m])) return 'Micronutrients';
  if (counts.C && counts.H && counts.O && !counts.N && Object.keys(counts).length === 3) return 'Sugars & Nutrients';
  if (counts.C && counts.H && counts.N) return 'Organic / Buffers';
  if (['Na', 'K', 'Mg', 'Ca'].some((m) => counts[m]) && ['Cl', 'S', 'N'].some((x) => counts[x])) return 'Salts & Electrolytes';
  return 'Custom Reagents';
}

export function parseFormulaMW(rawFormula) {
  const text = String(rawFormula || '').trim();
  if (!text) throw new Error('Please enter a chemical formula (e.g., NaCl, MgSO4·7H2O, Ca(OH)2).');
  if (text.length > 120) throw new Error('Formula must be 120 characters or fewer.');

  const normalized = subToAscii(text)
    .replace(/[•⋅.*]/g, '·')
    .replace(/\s+/g, '');

  if (normalized.includes('^') || normalized.includes('+') || normalized.endsWith('-')) {
    throw new Error('Enter a neutral compound formula without ionic charges (e.g., Na2SO4 instead of SO4^2-).');
  }

  const segments = normalized.split('·').filter(Boolean);
  if (!segments.length) throw new Error('Please enter a valid chemical formula.');

  const totalCounts = {};
  segments.forEach((seg) => {
    const segCounts = parseSegment(seg);
    Object.entries(segCounts).forEach(([sym, cnt]) => {
      totalCounts[sym] = (totalCounts[sym] || 0) + cnt;
    });
  });

  let mwTotal = 0;
  const elements = Object.entries(totalCounts).map(([symbol, count]) => {
    const aw = ATOMIC_WEIGHTS[symbol];
    const subtotal = Number((count * aw).toFixed(4));
    mwTotal += count * aw;
    return {
      symbol,
      count: Number.isInteger(count) ? count : Number(count.toFixed(4)),
      atomic_weight: aw,
      subtotal,
    };
  });

  const formulaAscii = segments.join('·');
  return {
    formula_ascii: formulaAscii,
    formula_display: toSubDisplay(formulaAscii),
    molecular_weight: Number(mwTotal.toFixed(4)),
    elements,
    suggested_category: suggestCategory(formulaAscii, totalCounts),
    source_note: 'Calculated from IUPAC standard atomic weights — verify against reagent bottle SDS.',
  };
}

function normKey(text) {
  return subToAscii(text || '').replace(/[\s·•⋅.\-()_]+/g, '').toUpperCase();
}

function matchChemical(query, chemicals = []) {
  const qLow = subToAscii(query || '').toLowerCase();
  const candidates = [];

  chemicals.forEach((chem) => {
    const tokens = [chem.name || '', chem.short_name || '', chem.formula || '', chem.cas_number || ''];
    tokens.forEach((tok, idx) => {
      const clean = subToAscii(tok).trim().toLowerCase();
      if (!clean || clean.length < 2) return;
      if (clean.length <= 5 && !/\d/.test(clean)) {
        const re = new RegExp(`\\b${clean.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`);
        if (re.test(qLow)) candidates.push([clean.length + (idx === 0 ? 20 : 5), chem]);
      } else if (qLow.includes(clean)) {
        candidates.push([clean.length + (idx === 0 ? 20 : 10), chem]);
      }
    });
  });

  candidates.sort((a, b) => b[0] - a[0]);
  return candidates.length ? candidates[0][1] : null;
}

function normVolUnit(u) {
  const low = String(u || '').trim().toLowerCase();
  if (['ul', 'µl', 'μl', 'microliter', 'microliters', 'microlitre', 'microlitres'].includes(low)) return 'uL';
  if (['l', 'liter', 'liters', 'litre', 'litres'].includes(low)) return 'L';
  return 'mL';
}

function normMassUnit(u) {
  const low = String(u || '').trim().toLowerCase();
  if (['ug', 'µg', 'μg', 'microgram', 'micrograms'].includes(low)) return 'ug';
  if (['mg', 'milligram', 'milligrams'].includes(low)) return 'mg';
  if (['kg', 'kilogram', 'kilograms'].includes(low)) return 'kg';
  return 'g';
}

export function parseLabProblem(query, chemicals = []) {
  const text = subToAscii(String(query || '').trim());
  const mConc = text.match(/(\d+(?:\.\d+)?)\s*(µM|μM|uM|mM|M|mol\/L|mN|N|eq\/L)\b/);
  const mVol = text.match(/(\d+(?:\.\d+)?)\s*(µL|μL|uL|mL|L|millilit(?:er|re)s?|microlit(?:er|re)s?|lit(?:er|re)s?)\b/i);
  const mMw = text.match(/\bMW\s*[=:]?\s*(\d+(?:\.\d+)?)/i);
  const mNf = text.match(/\bn[\s-]*(?:factor)?\s*[=:]?\s*(\d+(?:\.\d+)?)/i);

  if (!mConc && /\bconvert\b/i.test(text)) {
    const mMass = text.match(/\b(?:convert\s+)?(\d+(?:\.\d+)?)\s*(µg|μg|ug|mg|kg|g)\b/i);
    if (mMass) {
      const val = Number(mMass[1]);
      const unit = normMassUnit(mMass[2]);
      const res = calcMass({ value: val, unit });
      return {
        parsed: true,
        calc_type: 'mass',
        chemical: null,
        inputs: { value: val, unit },
        result: res,
        explanation: `Converted ${val} ${unit}: ${res.ug} µg | ${res.mg} mg | ${res.g} g | ${res.kg} kg.`,
        open_route: '#/mass',
        mode: 'offline',
        model: OFFLINE_MODEL,
      };
    }
    if (mVol) {
      const val = Number(mVol[1]);
      const unit = normVolUnit(mVol[2]);
      const res = calcVolume({ value: val, unit });
      return {
        parsed: true,
        calc_type: 'volume',
        chemical: null,
        inputs: { value: val, unit },
        result: res,
        explanation: `Converted ${val} ${unit}: ${res.uL} µL | ${res.mL} mL | ${res.L} L.`,
        open_route: '#/volume',
        mode: 'offline',
        model: OFFLINE_MODEL,
      };
    }
  }

  if (mConc && mVol) {
    const rawConc = Number(mConc[1]);
    const cUnit = mConc[2];
    let baseConc = rawConc;
    let calcType = 'molarity';
    if (cUnit === 'mM') baseConc = rawConc / 1000;
    else if (['uM', 'µM', 'μM'].includes(cUnit)) baseConc = rawConc / 1_000_000;
    else if (['N', 'eq/L'].includes(cUnit)) calcType = 'normality';
    else if (cUnit === 'mN') { baseConc = rawConc / 1000; calcType = 'normality'; }

    const volVal = Number(mVol[1]);
    const volUnit = normVolUnit(mVol[2]);
    if (baseConc <= 0 || volVal <= 0) {
      return {
        parsed: false,
        calc_type: calcType,
        chemical: null,
        inputs: {},
        result: null,
        explanation: 'Concentration and volume must both be greater than zero.',
        open_route: `#/${calcType}`,
        mode: 'offline',
        model: OFFLINE_MODEL,
      };
    }

    const chem = matchChemical(text, chemicals);
    if (!chem && !mMw) {
      return {
        parsed: false,
        calc_type: calcType,
        chemical: null,
        inputs: { volume: volVal, volume_unit: volUnit },
        result: null,
        explanation: `Detected ${rawConc} ${cUnit} in ${volVal} ${volUnit}, but no reagent matched LaboraX's catalog. Mention a reagent name/formula (e.g. NaCl, H2SO4, IAA, Tris) or add 'MW 121.14'.`,
        open_route: `#/${calcType}`,
        mode: 'offline',
        model: OFFLINE_MODEL,
      };
    }

    const chemName = chem ? chem.name : 'Custom Solute';
    const formula = chem ? (chem.formula_display || chem.formula || '') : '';
    const mw = mMw ? Number(mMw[1]) : Number(chem.molecular_weight);
    const nf = mNf ? Number(mNf[1]) : Number((chem && chem.n_factor) || 1);
    const chemOut = chem
      ? { id: chem.id, name: chemName, formula_display: formula, molecular_weight: mw, n_factor: chem.n_factor, source_name: chem.source_name || 'IUPAC' }
      : null;

    if (calcType === 'molarity') {
      const inputs = { chemical_id: chem?.id ?? null, chemical_name: chemName, molecular_formula: formula, molecular_weight: mw, molarity: baseConc, volume: volVal, volume_unit: volUnit };
      const res = calcMolarity(inputs);
      return { parsed: true, calc_type: 'molarity', chemical: chemOut, inputs, result: res, explanation: res.summary, open_route: '#/molarity', mode: 'offline', model: OFFLINE_MODEL };
    }

    const inputs = { chemical_id: chem?.id ?? null, chemical_name: chemName, molecular_formula: formula, molecular_weight: mw, normality: baseConc, n_factor: nf, volume: volVal, volume_unit: volUnit };
    const res = calcNormality(inputs);
    return {
      parsed: true,
      calc_type: 'normality',
      chemical: chemOut,
      inputs,
      result: res,
      explanation: `${res.summary} (Verify n=${nf} against your reaction before weighing.)`,
      open_route: '#/normality',
      mode: 'offline',
      model: OFFLINE_MODEL,
    };
  }

  return {
    parsed: false,
    calc_type: null,
    chemical: null,
    inputs: {},
    result: null,
    explanation: 'Try a clear lab prompt such as:\n• "Make 250 mL of 0.1 M NaCl"\n• "Prepare 500 mL 0.5 N H2SO4"\n• "Make 100 mL of 1 mM IAA"\n• "Convert 250 mg to g"',
    open_route: '#/ai',
    mode: 'offline',
    model: OFFLINE_MODEL,
  };
}

export function explainReagentOffline({ name, formula = '', molecular_weight = null, n_factor = null, override_mw = null, override_n_factor = null, calc_type = 'normality' }) {
  const key = normKey(formula || name);
  const info = REAGENT_SAFETY[key];
  const label = formula ? `${name} (${formula})` : name;
  const effNf = override_n_factor ?? n_factor;
  const effMw = override_mw ?? molecular_weight;

  let stoich;
  let safety;
  if (info) {
    stoich = info.stoich;
    safety = [...info.hazards];
  } else {
    stoich = effNf
      ? `For ${label} with n = ${effNf}${effMw ? ` (Eq. Wt. = ${(effMw / effNf).toFixed(4)} g/eq)` : ''}: n equals the H⁺, OH⁻, ionic charge equivalents, or electrons transferred per mole in your reaction.`
      : `No fixed n-factor is assumed for ${label}. For molarity, only MW is needed; for normality, confirm n from your balanced equation.`;
    safety = [
      `Consult the official Safety Data Sheet (SDS) for ${label} before weighing or dissolving.`,
      'Wear standard PPE: safety goggles, nitrile gloves, and lab coat.',
      'Label the final container with chemical name, concentration, solvent, date, and hazard pictogram.',
    ];
  }

  const warnings = [];
  if (override_mw != null && molecular_weight != null && Math.abs(override_mw - molecular_weight) > 1e-6) {
    warnings.push(`Session MW override active: ${override_mw} vs reference ${molecular_weight} g/mol. Check hydration state on bottle.`);
  }
  if (override_n_factor != null && n_factor != null && Math.abs(override_n_factor - n_factor) > 1e-6) {
    warnings.push(`Session n-factor override active: n=${override_n_factor} vs reference n=${n_factor}. Verify reaction stoichiometry.`);
  }

  return {
    reagent: label,
    calc_type,
    stoichiometry_explanation: stoich,
    override_warning: warnings.length ? warnings.join(' ') : null,
    safety_notes: safety,
    disclaimer: 'Educational lab guidance only — always verify molecular weight, n-factor, and hazards against your bottle SDS.',
    mode: 'offline',
    model: OFFLINE_MODEL,
  };
}

export function generateProtocolOffline({ calc_type, chemical_name = '', formula_display = '', inputs = {}, result = {} }) {
  const reagent = chemical_name || inputs.chemical_name || 'Solute';
  const formula = formula_display || inputs.molecular_formula || '';
  const label = formula ? `${reagent} (${formula})` : reagent;

  let title;
  let objective;
  let reagents_summary;
  let glassware;
  let steps;

  if (calc_type === 'molarity' || calc_type === 'normality') {
    const concLabel = calc_type === 'molarity' ? `${result.molarity} M` : `${result.normality} N (n=${result.n_factor})`;
    const volMl = result.volume_ml;
    const volLabel = volMl != null ? `${volMl} mL (${result.volume_l} L)` : 'target volume';
    const weighLabel = result.mass_g != null && result.mass_g < 0.1
      ? `${result.mass_mg} mg (${result.mass_g} g)`
      : `${result.mass_g} g (${result.mass_mg} mg)`;
    const gVol = volMl != null ? `${Number.isInteger(volMl) ? volMl : volMl} mL` : 'Target-size';
    title = `Bench SOP: ${reagent} ${concLabel} Solution (${gVol})`;
    objective = `Prepare ${volLabel} of ${concLabel} ${label} using verified gravimetric stoichiometry.`;
    reagents_summary = `${label}: weigh exactly ${weighLabel}; solvent: deionized water q.s. to ${volLabel}.`;
    glassware = [
      `${gVol} Class A volumetric flask (with stopper)`,
      result.mass_g < 0.5 ? 'Analytical balance (0.1 mg readability) + weigh boat' : 'Top-loading or analytical balance + weigh boat',
      'Beaker (~80% target volume) & magnetic stir bar',
      'Deionized water wash bottle & transfer funnel',
      'Clean reagent storage bottle + waterproof lab label',
    ];
    steps = [
      `Don PPE (goggles, nitrile gloves, lab coat) and review SDS for ${label}.`,
      `Tare weigh boat and accurately weigh ${weighLabel} of ${label}.`,
      `Add ~${volMl ? (volMl * 0.75).toFixed(1) + ' mL' : '75% volume'} deionized water to a beaker (add strong acids/bases SLOWLY to water with cooling).`,
      `Transfer ${label}, rinse weigh boat 2–3× into the beaker, and stir until completely dissolved.`,
      'Equilibrate to room temperature (20–25 °C) and adjust pH if required.',
      `Transfer quantitatively to the ${gVol} volumetric flask and bring meniscus to the mark with deionized water.`,
      'Stopper and invert 15–20 times to mix thoroughly.',
      `Label bottle: "${reagent} ${concLabel}", solvent, date, initials, and hazard notes.`,
    ];
  } else {
    title = `Bench SOP: ${calc_type} Verification Worksheet`;
    objective = `Record verified metric unit conversion (${calc_type}).`;
    reagents_summary = result.summary || JSON.stringify(inputs);
    glassware = ['Calibrated lab balance or volumetric pipette/flask appropriate for target scale'];
    steps = [
      `Confirm source reading matches instrument display.`,
      'Double-check unit prefix (µ vs m vs base vs k) before measuring.',
      'Verify final output matches the step-by-step LaboraX conversion worksheet.',
    ];
  }

  const exp = explainReagentOffline({ name: reagent, formula, molecular_weight: result.molecular_weight, n_factor: result.n_factor, calc_type });
  const storage_notes = [
    'Store tightly sealed away from moisture and incompatible reagents.',
    'Record prep date and expiry per lab SOP; inspect for precipitate/turbidity before reuse.',
  ];
  if (/iaa|ga3|naa/i.test(reagent)) {
    storage_notes.unshift('Protect from light (amber tube/foil) and store aliquots at 4 °C or -20 °C.');
  }

  return {
    title,
    objective,
    reagents_summary,
    glassware,
    steps,
    safety_notes: exp.safety_notes,
    storage_notes,
    disclaimer: exp.disclaimer,
    mode: 'offline',
    model: OFFLINE_MODEL,
  };
}

export function generateInsightsOffline(entries = []) {
  const total = entries.length;
  if (!total) {
    return {
      total_calculations: 0,
      by_type: {},
      top_reagents: [],
      warnings: [],
      suggested_templates: ['Save a frequently prepared buffer (e.g., 1.0 M Tris or 0.1 M NaCl) as a template for 1-click reuse.'],
      summary: 'No saved calculations yet. Save a calculation to unlock experiment insights.',
      mode: 'offline',
      model: OFFLINE_MODEL,
    };
  }

  const byType = {};
  const reagentMap = {};
  const warnings = [];
  const seen = new Set();

  entries.forEach((e) => {
    const ct = e.calc_type || 'other';
    byType[ct] = (byType[ct] || 0) + 1;
    const rn = (e.chemical_name || '').trim();
    if (rn && rn !== 'Mass Conversion' && rn !== 'Volume Conversion') {
      reagentMap[rn] = (reagentMap[rn] || 0) + 1;
    }

    const inputs = e.inputs_json || {};
    const title = e.title || 'Calculation';
    if (ct === 'molarity' && Number(inputs.molarity || 0) >= 5 && !seen.has(`hm-${title}`)) {
      seen.add(`hm-${title}`);
      warnings.push({ level: 'warning', title: `High concentration stock: ${title}`, detail: `${inputs.molarity} M may approach solubility limits — warm/stir carefully.` });
    }
    if (ct === 'normality' && Number(inputs.normality || 0) >= 5 && !seen.has(`hn-${title}`)) {
      seen.add(`hn-${title}`);
      warnings.push({ level: 'warning', title: `Concentrated normality prep: ${title}`, detail: `${inputs.normality} N corrosive stock requires fume hood, cooling, and acid-to-water addition.` });
    }
    const vol = Number(inputs.volume || 0);
    const vu = inputs.volume_unit || 'mL';
    const volL = vu === 'L' ? vol : vu === 'mL' ? vol / 1000 : vol / 1_000_000;
    if (volL >= 5 && !seen.has(`lv-${title}`)) {
      seen.add(`lv-${title}`);
      warnings.push({ level: 'info', title: `Large batch volume: ${title}`, detail: `${volL} L requires a carboy or large mixing vessel.` });
    }
    if ((ct === 'molarity' || ct === 'normality') && e.result_unit === 'g' && Number(e.result_value) > 0 && Number(e.result_value) < 0.001 && !seen.has(`mw-${title}`)) {
      seen.add(`mw-${title}`);
      warnings.push({ level: 'warning', title: `Micro-weigh alert: ${title}`, detail: `${Number(e.result_value) * 1000} mg is below typical balance accuracy — make a 10×–100× stock instead.` });
    }
  });

  const topReagents = Object.entries(reagentMap).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([name, count]) => ({ name, count }));
  const topType = Object.entries(byType).sort((a, b) => b[1] - a[1])[0][0];
  const suggested = topReagents.filter((r) => r.count >= 2).slice(0, 2).map((r) => `Create a reusable template for ${r.name} (used ${r.count}× recently).`);
  if (!suggested.length && topReagents.length) {
    suggested.push(`Bookmark your ${topReagents[0].name} calculation as a template if prepared repeatedly.`);
  }

  return {
    total_calculations: total,
    by_type: byType,
    top_reagents: topReagents,
    warnings: warnings.slice(0, 8),
    suggested_templates: suggested,
    summary: `Analyzed ${total} calculation${total !== 1 ? 's' : ''}: most frequent module is ${topType} (${byType[topType]} run${byType[topType] !== 1 ? 's' : ''})${topReagents.length ? `, top reagent is ${topReagents[0].name} (${topReagents[0].count}×).` : '.'}`,
    mode: 'offline',
    model: OFFLINE_MODEL,
  };
}

export function chatOffline(message, chemicals = [], activeResult = null) {
  const text = String(message || '').trim();
  const low = text.toLowerCase();

  const parsed = parseLabProblem(text, chemicals);
  if (parsed.parsed) {
    return {
      reply: `I parsed your request and calculated the exact result offline:\n\n${parsed.explanation}`,
      parsed_problem: parsed,
      suggestions: ['Generate a bench SOP for this solution', 'Explain safety & n-factor notes'],
      mode: 'offline',
      model: OFFLINE_MODEL,
    };
  }

  let reply;
  if (low.includes('molarity') && low.includes('normality')) {
    reply = 'Molarity (M) = moles of solute / L (mass = M × V(L) × MW). Normality (N) = M × n-factor, where n depends on the reaction (e.g., H₂SO₄ n=2 for full neutralization; NaCl/HCl/NaOH n=1).';
  } else if (low.includes('dilut') || low.includes('c1v1')) {
    reply = 'Use C₁ × V₁ = C₂ × V₂ (matching units on both sides). Example: 100 mL of 0.1 M NaCl from 1.0 M stock needs (0.1 × 100) ÷ 1.0 = 10 mL stock + 90 mL DI water.';
  } else if (low.includes('buffer') || low.includes('tris') || low.includes('pbs') || low.includes('ph')) {
    reply = 'Dissolve buffer solids in ~75–80% final water volume, equilibrate to working temperature (Tris pKa shifts ~−0.028 pH/°C), adjust pH slowly with HCl/NaOH, then bring to volume in a volumetric flask.';
  } else if (low.includes('n-factor') || low.includes('equivalent')) {
    reply = 'Equivalent Weight = MW ÷ n-factor. Acids: replaceable H⁺ (HCl=1, H₂SO₄=2, Citric=3). Bases: OH⁻/H⁺ equivalents (NaOH=1, Na₂CO₃=2). Always confirm against your balanced reaction and SDS.';
  } else if (low.includes('formula') || low.includes('molecular weight') || low.includes('mw')) {
    reply = 'Open the "Formula MW" tab (or click "Estimate MW from Formula" in Add Custom Chemical) for exact IUPAC molecular weights including parentheses and hydrates like MgSO₄·7H₂O.';
  } else if (low.includes('weigh') || low.includes('micro') || low.includes('balance')) {
    reply = 'If required mass is under ~1 mg, prepare a 10× or 100× concentrated stock and dilute volumetrically to avoid balance weighing error.';
  } else if (low.includes('safety') || low.includes('sds') || low.includes('acid')) {
    reply = 'Always add concentrated ACID slowly to WATER with stirring and cooling. Wear goggles, nitrile gloves, and lab coat, and verify hazards on the official SDS.';
  } else {
    const ctx = activeResult?.chemical_name ? `\n\nActive workspace calculation: ${activeResult.chemical_name} (${activeResult.calc_type || 'solution'}).` : '';
    reply = 'Running in LaboraX offline AI mode! Try asking:\n• "Make 250 mL of 0.1 M NaCl"\n• "Prepare 500 mL 0.5 N H2SO4"\n• "Difference between molarity and normality?"\n• "How does C1V1 = C2V2 dilution work?"' + ctx;
  }

  return {
    reply,
    parsed_problem: null,
    suggestions: ['Make 250 mL of 0.1 M NaCl', 'Prepare 500 mL 0.5 N H2SO4', 'Difference between molarity and normality?'],
    mode: 'offline',
    model: OFFLINE_MODEL,
  };
}
