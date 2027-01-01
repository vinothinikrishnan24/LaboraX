/**
 * LaboraX Frontend Unit & Contract Suite (Node built-in node:test + assert/strict).
 * Zero external npm dependencies. Reads testing/test_vectors.json and writes layer_frontend.json.
 *
 * Run: node --test testing/test_frontend.mjs
 */

import test, { after } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  calcMolarity,
  calcNormality,
  calcMass,
  calcVolume,
  formatMassG,
  formatMassMg,
} from '../frontend/js/modules/math.js';
import {
  escapeHtml,
  toSubscriptFormula,
  volumeUnitDisplay,
  massUnitDisplay,
  normalizeVolumeUnit,
  normalizeMassUnit,
} from '../frontend/js/modules/utils.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT = path.resolve(__dirname, '..');
const FRONTEND = path.join(ROOT, 'frontend');
const VECTORS_PATH = path.join(__dirname, 'test_vectors.json');
const REPORT_DIR = process.env.LABORAX_REPORT_DIR || path.join(__dirname, 'reports');
const REPORT_PATH = path.join(REPORT_DIR, 'layer_frontend.json');

const startedAt = performance.now();
const cases = [];

function recordCase({ id, feature, input, expected, actual, status, notes = '' }) {
  cases.push({
    id,
    layer: 'frontend',
    feature,
    input: typeof input === 'string' ? input : JSON.stringify(input),
    expected: typeof expected === 'string' ? expected : JSON.stringify(expected),
    actual: typeof actual === 'string' ? actual : JSON.stringify(actual),
    status,
    notes,
  });
}

function approxEqual(actual, expected, relTol = 1e-6, absTol = 1e-9) {
  return Math.abs(actual - expected) <= Math.max(absTol, relTol * Math.abs(expected));
}

function loadVectors() {
  return JSON.parse(fs.readFileSync(VECTORS_PATH, 'utf8'));
}

function getInvalidSubcases(vec) {
  if (Array.isArray(vec.input?.invalid_cases)) return vec.input.invalid_cases;
  if (Array.isArray(vec.input?.cases)) return vec.input.cases;
  if (Array.isArray(vec.input)) return vec.input;
  if (Array.isArray(vec.invalid_cases)) return vec.invalid_cases;
  return [vec.input];
}

function listJsFiles(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...listJsFiles(full));
    else if (entry.name.endsWith('.js')) out.push(full);
  }
  return out;
}

const vectors = loadVectors();

after(() => {
  fs.mkdirSync(REPORT_DIR, { recursive: true });
  const durationS = Number(((performance.now() - startedAt) / 1000).toFixed(3));
  const payload = {
    layer: 'frontend',
    duration_s: durationS,
    cases,
  };
  fs.writeFileSync(REPORT_PATH, JSON.stringify(payload, null, 2), 'utf8');
});

/* ---- MOLARITY (MOL-01..MOL-05) ---- */
for (const vec of vectors.molarity || []) {
  test(`Frontend ${vec.id}: ${vec.feature}`, () => {
    if (vec.valid === false) {
      const subcases = getInvalidSubcases(vec);
      const failures = [];
      const actuals = [];
      for (const sc of subcases) {
        const merged = {
          chemical_name: 'Sodium Chloride',
          molecular_formula: 'NaCl',
          molecular_weight: 58.44,
          molarity: 0.1,
          volume: 500,
          volume_unit: 'mL',
          ...sc,
        };
        try {
          const res = calcMolarity(merged);
          failures.push(`${JSON.stringify(sc)} unexpectedly succeeded -> ${res.mass_g}`);
          actuals.push(`ACCEPTED(${JSON.stringify(sc)})`);
        } catch (err) {
          actuals.push(`REJECTED(${err.message})`);
        }
      }
      const status = failures.length === 0 ? 'PASS' : 'FAIL';
      recordCase({
        id: vec.id,
        feature: vec.feature,
        input: subcases,
        expected: 'All invalid inputs throw validation error',
        actual: actuals.join(' | '),
        status,
        notes: failures.join('; '),
      });
      assert.equal(failures.length, 0, failures.join('; '));
      return;
    }

    const res = calcMolarity(vec.input);
    const exp = vec.expected;
    const checks = [];
    const checkNum = (key) => {
      if (exp[key] !== undefined) {
        const ok = approxEqual(res[key], Number(exp[key]));
        if (!ok) checks.push(`${key}: expected ${exp[key]}, got ${res[key]}`);
      }
    };
    ['mass_g', 'mass_mg', 'mass_ug', 'volume_ml', 'volume_l'].forEach(checkNum);
    if (exp.step_count !== undefined && res.steps.length !== Number(exp.step_count)) {
      checks.push(`step_count: expected ${exp.step_count}, got ${res.steps.length}`);
    }
    if (exp.display_mass_g && `${formatMassG(res.mass_g)} g` !== exp.display_mass_g) {
      checks.push(`display_mass_g: expected "${exp.display_mass_g}", got "${formatMassG(res.mass_g)} g"`);
    }
    if (exp.display_mass_mg && `${formatMassMg(res.mass_mg)} mg` !== exp.display_mass_mg) {
      checks.push(`display_mass_mg: expected "${exp.display_mass_mg}", got "${formatMassMg(res.mass_mg)} mg"`);
    }
    const status = checks.length === 0 ? 'PASS' : 'FAIL';
    recordCase({
      id: vec.id,
      feature: vec.feature,
      input: vec.input,
      expected: exp,
      actual: {
        mass_g: res.mass_g,
        mass_mg: res.mass_mg,
        mass_ug: res.mass_ug,
        volume_ml: res.volume_ml,
        volume_l: res.volume_l,
        step_count: res.steps.length,
        display_mass_g: `${formatMassG(res.mass_g)} g`,
        display_mass_mg: `${formatMassMg(res.mass_mg)} mg`,
      },
      status,
      notes: checks.join('; '),
    });
    assert.equal(checks.length, 0, checks.join('; '));
  });
}

/* ---- NORMALITY (NRM-01..NRM-04) ---- */
for (const vec of vectors.normality || []) {
  test(`Frontend ${vec.id}: ${vec.feature}`, () => {
    if (vec.valid === false) {
      const subcases = getInvalidSubcases(vec);
      const failures = [];
      const actuals = [];
      for (const sc of subcases) {
        const merged = {
          chemical_name: 'Sulfuric Acid',
          molecular_formula: 'H2SO4',
          molecular_weight: 98.08,
          normality: 0.5,
          n_factor: 2,
          volume: 250,
          volume_unit: 'mL',
          ...sc,
        };
        try {
          const res = calcNormality(merged);
          failures.push(`${JSON.stringify(sc)} unexpectedly succeeded -> ${res.mass_g}`);
          actuals.push(`ACCEPTED(${JSON.stringify(sc)})`);
        } catch (err) {
          actuals.push(`REJECTED(${err.message})`);
        }
      }
      const status = failures.length === 0 ? 'PASS' : 'FAIL';
      recordCase({
        id: vec.id,
        feature: vec.feature,
        input: subcases,
        expected: 'All invalid normality inputs rejected',
        actual: actuals.join(' | '),
        status,
        notes: failures.join('; '),
      });
      assert.equal(failures.length, 0, failures.join('; '));
      return;
    }

    const res = calcNormality(vec.input);
    const exp = vec.expected;
    const checks = [];
    const checkNum = (key) => {
      if (exp[key] !== undefined) {
        const ok = approxEqual(res[key], Number(exp[key]));
        if (!ok) checks.push(`${key}: expected ${exp[key]}, got ${res[key]}`);
      }
    };
    ['equivalent_weight', 'mass_g', 'mass_mg', 'mass_ug', 'volume_ml', 'volume_l'].forEach(checkNum);
    if (exp.step_count !== undefined && res.steps.length !== Number(exp.step_count)) {
      checks.push(`step_count: expected ${exp.step_count}, got ${res.steps.length}`);
    }
    const notes = [];
    if (vec.id === 'NRM-03') {
      notes.push('Exact math verified against MW/n; check seed_chemicals.json eq_weight (52.99 vs 52.995 rounding note).');
    }
    if (checks.length) notes.push(...checks);

    recordCase({
      id: vec.id,
      feature: vec.feature,
      input: vec.input,
      expected: exp,
      actual: {
        equivalent_weight: res.equivalent_weight,
        mass_g: res.mass_g,
        mass_mg: res.mass_mg,
        mass_ug: res.mass_ug,
        volume_ml: res.volume_ml,
        volume_l: res.volume_l,
        step_count: res.steps.length,
      },
      status: checks.length === 0 ? 'PASS' : 'FAIL',
      notes: notes.join(' | '),
    });
    assert.equal(checks.length, 0, checks.join('; '));
  });
}

/* ---- MASS CONVERSION (MAS-01..MAS-04) ---- */
for (const vec of vectors.mass || []) {
  test(`Frontend ${vec.id}: ${vec.feature}`, () => {
    if (vec.valid === false) {
      let threw = false;
      let msg = '';
      try {
        calcMass(vec.input);
      } catch (err) {
        threw = true;
        msg = err.message;
      }
      recordCase({
        id: vec.id,
        feature: vec.feature,
        input: vec.input,
        expected: 'Throws validation error for negative mass',
        actual: threw ? `REJECTED(${msg})` : 'ACCEPTED',
        status: threw ? 'PASS' : 'FAIL',
      });
      assert.equal(threw, true, 'Expected negative mass to throw');
      return;
    }

    const res = calcMass(vec.input);
    const exp = vec.expected;
    const checks = [];
    ['ug', 'mg', 'g', 'kg'].forEach((k) => {
      if (exp[k] !== undefined && !approxEqual(res[k], Number(exp[k]))) {
        checks.push(`${k}: expected ${exp[k]}, got ${res[k]}`);
      }
    });
    recordCase({
      id: vec.id,
      feature: vec.feature,
      input: vec.input,
      expected: exp,
      actual: { ug: res.ug, mg: res.mg, g: res.g, kg: res.kg },
      status: checks.length === 0 ? 'PASS' : 'FAIL',
      notes: checks.join('; '),
    });
    assert.equal(checks.length, 0, checks.join('; '));
  });
}

/* ---- VOLUME CONVERSION (VOL-01..VOL-04) ---- */
for (const vec of vectors.volume || []) {
  test(`Frontend ${vec.id}: ${vec.feature}`, () => {
    if (vec.valid === false) {
      let threw = false;
      let msg = '';
      try {
        calcVolume(vec.input);
      } catch (err) {
        threw = true;
        msg = err.message;
      }
      recordCase({
        id: vec.id,
        feature: vec.feature,
        input: vec.input,
        expected: 'Throws validation error for negative volume',
        actual: threw ? `REJECTED(${msg})` : 'ACCEPTED',
        status: threw ? 'PASS' : 'FAIL',
      });
      assert.equal(threw, true, 'Expected negative volume to throw');
      return;
    }

    const res = calcVolume(vec.input);
    const exp = vec.expected;
    const checks = [];
    ['uL', 'mL', 'L'].forEach((k) => {
      if (exp[k] !== undefined && !approxEqual(res[k], Number(exp[k]))) {
        checks.push(`${k}: expected ${exp[k]}, got ${res[k]}`);
      }
    });
    recordCase({
      id: vec.id,
      feature: vec.feature,
      input: vec.input,
      expected: exp,
      actual: { uL: res.uL, mL: res.mL, L: res.L },
      status: checks.length === 0 ? 'PASS' : 'FAIL',
      notes: checks.join('; '),
    });
    assert.equal(checks.length, 0, checks.join('; '));
  });
}

/* ---- UTILITIES, ESCAPING, SUBSCRIPTS & UNIT HELPERS ---- */
test('Frontend FE-UTIL-01: escapeHtml neutralizes XSS payload', () => {
  const payload = `<script>alert(1)</script><img src=x onerror="x">`;
  const escaped = escapeHtml(payload);
  const ok =
    !escaped.includes('<script>') &&
    !escaped.includes('</script>') &&
    !escaped.includes('<img') &&
    escaped.includes('&lt;script&gt;') &&
    escaped.includes('&quot;');
  recordCase({
    id: 'FE-UTIL-01',
    feature: 'escapeHtml XSS sanitization',
    input: payload,
    expected: 'Angle brackets, quotes, and script tags HTML-entity escaped',
    actual: escaped,
    status: ok ? 'PASS' : 'FAIL',
  });
  assert.equal(ok, true, `Unsafe escaped output: ${escaped}`);
});

test('Frontend FE-UTIL-02: Formula subscripts & SI unit normalization', () => {
  const checks = [];
  if (toSubscriptFormula('H2SO4') !== 'H₂SO₄') checks.push(`H2SO4 -> ${toSubscriptFormula('H2SO4')}`);
  if (toSubscriptFormula('C10H9NO2') !== 'C₁₀H₉NO₂') checks.push(`C10H9NO2 -> ${toSubscriptFormula('C10H9NO2')}`);
  if (toSubscriptFormula('CuSO4·5H2O') !== 'CuSO₄·5H₂O') checks.push(`CuSO4·5H2O -> ${toSubscriptFormula('CuSO4·5H2O')}`);
  if (volumeUnitDisplay(normalizeVolumeUnit('µL')) !== 'µL') checks.push('uL display mismatch');
  if (massUnitDisplay(normalizeMassUnit('µg')) !== 'µg') checks.push('ug display mismatch');
  recordCase({
    id: 'FE-UTIL-02',
    feature: 'Formula subscripts & unit normalization',
    input: 'H2SO4, C10H9NO2, CuSO4·5H2O, µL, µg',
    expected: 'H₂SO₄, C₁₀H₉NO₂, CuSO₄·5H₂O, µL, µg',
    actual: `${toSubscriptFormula('H2SO4')}, ${toSubscriptFormula('C10H9NO2')}, ${toSubscriptFormula('CuSO4·5H2O')}, ${volumeUnitDisplay(normalizeVolumeUnit('µL'))}, ${massUnitDisplay(normalizeMassUnit('µg'))}`,
    status: checks.length === 0 ? 'PASS' : 'FAIL',
    notes: checks.join('; '),
  });
  assert.equal(checks.length, 0, checks.join('; '));
});

/* ---- ESM RELATIVE IMPORT GRAPH (exact case) ---- */
test('Frontend FE-GRAPH-01: All relative JS imports resolve with exact case', () => {
  const jsFiles = listJsFiles(path.join(FRONTEND, 'js'));
  const importRe = /(?:import|export)\s+(?:[\s\S]*?\s+from\s+)?['"](\.[^'"]+)['"]/g;
  const broken = [];
  let count = 0;

  for (const file of jsFiles) {
    const content = fs.readFileSync(file, 'utf8');
    let m;
    while ((m = importRe.exec(content)) !== null) {
      count += 1;
      const spec = m[1];
      const resolved = path.resolve(path.dirname(file), spec);
      if (!fs.existsSync(resolved)) {
        broken.push(`MISSING: ${path.relative(ROOT, file)} -> ${spec}`);
      } else if (!fs.readdirSync(path.dirname(resolved)).includes(path.basename(resolved))) {
        broken.push(`CASE: ${path.relative(ROOT, file)} -> ${spec}`);
      }
    }
  }

  recordCase({
    id: 'FE-GRAPH-01',
    feature: 'Relative ESM import graph (case-exact)',
    input: `${jsFiles.length} JS files under frontend/js`,
    expected: '0 missing or case-mismatched imports',
    actual: `${count} imports checked, ${broken.length} broken`,
    status: broken.length === 0 ? 'PASS' : 'FAIL',
    notes: broken.join('; '),
  });
  assert.equal(broken.length, 0, broken.join('; '));
});

/* ---- HYGIENE & FORBIDDEN STACK CHECK ---- */
test('Frontend FE-HYGIENE-01: Zero forbidden libraries, CDNs, LabMate, or native dialogs', () => {
  const targets = [
    path.join(FRONTEND, 'index.html'),
    path.join(FRONTEND, 'css', 'style.css'),
    path.join(FRONTEND, 'css', 'responsive.css'),
    ...listJsFiles(path.join(FRONTEND, 'js')),
  ];
  const forbidden = [
    { label: 'LabMate brand', re: /labmate/i },
    { label: 'React import', re: /from\s+['"]react['"]|react-dom/i },
    { label: 'Tailwind CSS', re: /tailwindcss/i },
    { label: 'Django/MongoDB ref', re: /\b(django|mongodb|mongoose)\b/i },
    { label: 'External CDN URL', re: /https?:\/\/(?:cdn\.|fonts\.googleapis|unpkg\.com|jsdelivr\.net|cdnjs\.cloudflare)/i },
    { label: 'window.confirm/alert', re: /\bwindow\.(?:confirm|alert)\s*\(/ },
    { label: 'document.write', re: /\bdocument\.write\s*\(/ },
  ];

  const violations = [];
  for (const file of targets) {
    const content = fs.readFileSync(file, 'utf8');
    for (const rule of forbidden) {
      if (rule.re.test(content)) {
        violations.push(`${path.relative(ROOT, file)}: ${rule.label}`);
      }
    }
  }

  recordCase({
    id: 'FE-HYGIENE-01',
    feature: 'Frontend hygiene & offline independence',
    input: `${targets.length} frontend source files`,
    expected: '0 forbidden packages, CDN links, LabMate strings, or native alerts',
    actual: `${violations.length} violations`,
    status: violations.length === 0 ? 'PASS' : 'FAIL',
    notes: violations.join('; '),
  });
  assert.equal(violations.length, 0, violations.join('; '));
});
