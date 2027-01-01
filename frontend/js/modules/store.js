/**
 * LaboraX unified state & offline-first persistence layer.
 * - Loads bundled ./assets/data/chemicals.json (works 100% offline inside Capacitor APK).
 * - Syncs seamlessly with FastAPI/MySQL when dbConnected === true.
 * - Falls back honestly to localStorage when offline or DB returns 503.
 * - Session chemical property overrides live strictly in memory and never mutate verified records.
 */

import api from '../api.js';
import { calcMolarity, calcNormality, calcMass, calcVolume, formatMassG, formatMassMg, formatVolumeValue, formatConversionValue } from './math.js';
import {
  parseFormulaMW,
  parseLabProblem,
  explainReagentOffline,
  generateProtocolOffline,
  generateInsightsOffline,
  chatOffline,
} from './ai.js';
import { safeId, toSubscriptFormula, normalizeVolumeUnit, normalizeMassUnit, volumeUnitDisplay, massUnitDisplay } from './utils.js';

const STORAGE_KEYS = {
  chemicalsCustom: 'laborax_chemicals_custom',
  favoriteIds: 'laborax_favorite_ids',
  history: 'laborax_history',
  templates: 'laborax_templates',
  recentCalculators: 'laborax_recent_calculators',
  settings: 'laborax_settings',
  aiChat: 'laborax_ai_chat',
};

const EMERGENCY_CHEMICALS = [
  {
    id: 1,
    name: 'Sodium Chloride',
    short_name: 'NaCl',
    formula: 'NaCl',
    formula_display: 'NaCl',
    cas_number: '7647-14-5',
    category: 'Salts & Electrolytes',
    description: 'Standard ionic salt used in physiological buffers, media preparation, and molarity standards.',
    molecular_weight: 58.44,
    n_factor: 1,
    n_factor_note: 'Monovalent ionic salt (Na⁺ / Cl⁻).',
    eq_weight: 58.44,
    source_name: 'IUPAC',
    source_citation: 'IUPAC Standard Atomic Weights (Na=22.990, Cl=35.45)',
    is_verified: true,
    is_favorite: true,
    is_custom: false,
  },
  {
    id: 2,
    name: 'Indole-3-acetic Acid',
    short_name: 'IAA',
    formula: 'C10H9NO2',
    formula_display: 'C₁₀H₉NO₂',
    cas_number: '87-51-4',
    category: 'Plant Growth Regulators',
    description: 'Primary naturally occurring auxin phytohormone used in plant tissue culture.',
    molecular_weight: 175.18,
    n_factor: null,
    n_factor_note: 'Typically prepared by molarity rather than normality.',
    eq_weight: null,
    source_name: 'PubChem',
    source_citation: 'PubChem CID 802 · Molecular Weight 175.18 g/mol',
    is_verified: true,
    is_favorite: true,
    is_custom: false,
  },
  {
    id: 3,
    name: 'Sulfuric Acid',
    short_name: 'H2SO4',
    formula: 'H2SO4',
    formula_display: 'H₂SO₄',
    cas_number: '7664-93-9',
    category: 'Acids',
    description: 'Strong diprotic mineral acid commonly prepared for acid–base titrations.',
    molecular_weight: 98.08,
    n_factor: 2,
    n_factor_note: 'Diprotic acid: donates 2 H⁺ ions per mole in full neutralization.',
    eq_weight: 49.04,
    source_name: 'IUPAC',
    source_citation: 'IUPAC Standard Atomic Weights (H₂SO₄ = 98.08 g/mol)',
    is_verified: true,
    is_favorite: false,
    is_custom: false,
  },
  {
    id: 4,
    name: 'Tris Base (Tromethamine)',
    short_name: 'Tris',
    formula: 'C4H11NO3',
    formula_display: 'C₄H₁₁NO₃',
    cas_number: '77-86-1',
    category: 'Buffers',
    description: 'Widely used biological buffer component for TAE, TBE, and Tris-HCl solutions.',
    molecular_weight: 121.14,
    n_factor: 1,
    n_factor_note: 'Monoacidic amine base (1 protonatable site per molecule).',
    eq_weight: 121.14,
    source_name: 'PubChem',
    source_citation: 'PubChem CID 6503 · Molecular Weight 121.14 g/mol',
    is_verified: true,
    is_favorite: false,
    is_custom: false,
  },
];

const DEFAULT_SETTINGS = {
  researcherName: 'Lab Researcher',
  researcherRole: 'Research Lab Workspace',
  darkMode: false,
  defaultVolumeUnit: 'mL',
  defaultMassUnit: 'g',
  apiBaseUrl: '',
};

const DEFAULT_RECENT = [
  { id: 'molarity', label: 'Molarity Calculator', subtitle: 'Mass for target M', route: '#/molarity', lastUsedAt: new Date(Date.now() - 1000 * 60 * 15).toISOString() },
  { id: 'normality', label: 'Normality Calculator', subtitle: 'Eq. Wt. & n-factor', route: '#/normality', lastUsedAt: new Date(Date.now() - 1000 * 60 * 60 * 2).toISOString() },
  { id: 'mass', label: 'Mass Conversion', subtitle: 'µg · mg · g · kg', route: '#/mass', lastUsedAt: new Date(Date.now() - 1000 * 60 * 60 * 24).toISOString() },
];

const subscribers = new Set();

function readStorage(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    if (raw === null) return fallback;
    return JSON.parse(raw);
  } catch {
    return fallback;
  }
}

function writeStorage(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage full or unavailable
  }
}

function hasStorageKey(key) {
  try {
    return localStorage.getItem(key) !== null;
  } catch {
    return false;
  }
}

function normalizeChemical(raw) {
  const mw = Number(raw.molecular_weight ?? raw.molecularWeight ?? 0);
  const nFactorRaw = raw.n_factor ?? raw.nFactor;
  const nFactor = nFactorRaw === null || nFactorRaw === undefined || nFactorRaw === '' ? null : Number(nFactorRaw);
  const eqRaw = raw.eq_weight ?? raw.eqWeight;
  const eqWeight =
    eqRaw !== null && eqRaw !== undefined && eqRaw !== ''
      ? Number(eqRaw)
      : nFactor && nFactor > 0 && mw > 0
        ? Number((mw / nFactor).toFixed(2))
        : null;
  const formula = String(raw.formula || '').trim();
  const formulaDisplay = String(raw.formula_display || toSubscriptFormula(formula)).trim();

  return {
    id: raw.id,
    name: String(raw.name || 'Unnamed Reagent').trim(),
    short_name: raw.short_name || null,
    formula,
    formula_display: formulaDisplay || formula,
    cas_number: raw.cas_number || null,
    category: String(raw.category || 'General Reagents').trim(),
    description: raw.description || null,
    molecular_weight: mw,
    n_factor: nFactor,
    n_factor_note: raw.n_factor_note || null,
    eq_weight: eqWeight,
    source_name: raw.source_name || (raw.is_custom ? 'Custom' : 'IUPAC'),
    source_citation: raw.source_citation || null,
    is_verified: raw.is_custom ? false : Boolean(raw.is_verified ?? true),
    is_favorite: Boolean(raw.is_favorite),
    is_custom: Boolean(raw.is_custom),
    created_at: raw.created_at || null,
  };
}

function buildStarterTemplates() {
  const now = new Date().toISOString();
  return [
    {
      id: 'tpl-iaa-1mm',
      name: 'IAA Plant Growth Stock (1.0 mM)',
      calc_type: 'molarity',
      chemical_id: 2,
      summary_text: '17.518 mg in 100 mL · Molarity',
      inputs_json: {
        chemical_name: 'Indole-3-acetic Acid',
        molecular_formula: 'C₁₀H₉NO₂',
        molecular_weight: 175.18,
        molarity: 0.001,
        volume: 100,
        volume_unit: 'mL',
      },
      is_bookmarked: true,
      is_starter: true,
      created_at: now,
    },
    {
      id: 'tpl-tris-1m',
      name: 'Tris-HCl Buffer Base (1.0 M)',
      calc_type: 'molarity',
      chemical_id: 4,
      summary_text: '121.14 g in 1.0 L · Molarity',
      inputs_json: {
        chemical_name: 'Tris Base (Tromethamine)',
        molecular_formula: 'C₄H₁₁NO₃',
        molecular_weight: 121.14,
        molarity: 1.0,
        volume: 1.0,
        volume_unit: 'L',
      },
      is_bookmarked: true,
      is_starter: true,
      created_at: now,
    },
  ];
}

function buildStarterHistory() {
  const naclResult = calcMolarity({
    chemical_name: 'Sodium Chloride',
    molecular_formula: 'NaCl',
    molecular_weight: 58.44,
    molarity: 0.1,
    volume: 500,
    volume_unit: 'mL',
  });
  const h2so4Result = calcNormality({
    chemical_name: 'Sulfuric Acid',
    molecular_formula: 'H₂SO₄',
    molecular_weight: 98.08,
    normality: 0.5,
    n_factor: 2,
    volume: 250,
    volume_unit: 'mL',
  });

  const now = Date.now();
  return [
    {
      id: 'hist-seed-nacl',
      calc_type: 'molarity',
      title: 'Sodium Chloride 0.1 M Solution',
      chemical_id: 1,
      chemical_name: 'Sodium Chloride',
      formula_display: 'NaCl',
      inputs_json: {
        chemical_name: 'Sodium Chloride',
        molecular_formula: 'NaCl',
        molecular_weight: 58.44,
        molarity: 0.1,
        volume: 500,
        volume_unit: 'mL',
      },
      result_value: naclResult.mass_g,
      result_unit: 'g',
      secondary_value: '500 mL',
      result_json: naclResult,
      steps_json: naclResult.steps,
      notes: 'Example lab bench run: dissolve in ~400 mL deionized water, then bring to 500 mL mark.',
      created_at: new Date(now - 1000 * 60 * 35).toISOString(),
    },
    {
      id: 'hist-seed-h2so4',
      calc_type: 'normality',
      title: 'Sulfuric Acid 0.5 N Titration Std',
      chemical_id: 3,
      chemical_name: 'Sulfuric Acid',
      formula_display: 'H₂SO₄',
      inputs_json: {
        chemical_name: 'Sulfuric Acid',
        molecular_formula: 'H₂SO₄',
        molecular_weight: 98.08,
        normality: 0.5,
        n_factor: 2,
        volume: 250,
        volume_unit: 'mL',
      },
      result_value: h2so4Result.mass_g,
      result_unit: 'g',
      secondary_value: '250 mL',
      result_json: h2so4Result,
      steps_json: h2so4Result.steps,
      notes: 'Diprotic acid example (n = 2, Eq. Wt. = 49.04 g/eq). Always add acid to water slowly.',
      created_at: new Date(now - 1000 * 60 * 60 * 4).toISOString(),
    },
  ];
}

function buildDrafts(defaultVolUnit = 'mL', defaultMassUnit = 'mg') {
  return {
    molarity: {
      chemical_id: 1,
      chemical_name: 'Sodium Chloride',
      molecular_formula: 'NaCl',
      molecular_weight: '58.44',
      molarity: '0.1',
      volume: '500',
      volume_unit: defaultVolUnit,
      override_note: '',
    },
    normality: {
      chemical_id: 3,
      chemical_name: 'Sulfuric Acid',
      molecular_formula: 'H₂SO₄',
      molecular_weight: '98.08',
      normality: '0.5',
      n_factor: '2',
      volume: '250',
      volume_unit: defaultVolUnit,
      override_note: '',
    },
    mass: {
      value: '250',
      unit: defaultMassUnit === 'g' ? 'mg' : defaultMassUnit,
    },
    volume: {
      value: '50',
      unit: defaultVolUnit,
    },
  };
}

export const state = {
  initialized: false,
  settings: { ...DEFAULT_SETTINGS },
  seedChemicals: [],
  customChemicals: [],
  dbChemicals: null, // populated when dbConnected === true
  favoriteIds: [],
  // Session-only overrides keyed by String(chemicalId): { molecular_weight?, n_factor? }
  chemicalOverrides: new Map(),
  history: [],
  templates: [],
  recentCalculators: [],
  drafts: buildDrafts('mL', 'mg'),
  inlineResults: {
    molarity: null,
    normality: null,
    mass: null,
    volume: null,
  },
  activeResult: null,
  filters: {
    databaseSearch: '',
    databaseCategory: 'All',
    historySearch: '',
    historyType: 'all',
    templateSearch: '',
  },
  connection: api.getConnectionState(),
  // AI Lab Assistant state (chat stays strictly in device localStorage, never shared DB!)
  aiStatus: {
    mode: 'offline',
    model: 'laborax-offline-v1',
    gemini_configured: false,
    rate_limit_per_min: 30,
  },
  aiTab: 'chat',
  aiChat: [],
  aiLastParsed: null,
  aiLastFormula: null,
};

function notify() {
  subscribers.forEach((fn) => {
    try {
      fn(state);
    } catch {
      // Ignore subscriber error
    }
  });
}

export function subscribe(fn) {
  subscribers.add(fn);
  return () => subscribers.delete(fn);
}

export function applyTheme(darkMode) {
  if (typeof document === 'undefined') return;
  if (darkMode) {
    document.documentElement.setAttribute('data-theme', 'dark');
  } else {
    document.documentElement.removeAttribute('data-theme');
  }
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) {
    meta.setAttribute('content', darkMode ? '#0C1410' : '#145A32');
  }
}

export function getAllChemicals() {
  const baseList = state.dbChemicals ? state.dbChemicals : [...state.seedChemicals, ...state.customChemicals];
  const favSet = new Set(state.favoriteIds.map((id) => String(id)));
  const useLocalFavs = !state.dbChemicals;

  return baseList.map((chem) => {
    const idKey = String(chem.id);
    const override = state.chemicalOverrides.get(idKey);
    const isFav = useLocalFavs ? favSet.has(idKey) : Boolean(chem.is_favorite);
    if (!override) {
      return { ...chem, is_favorite: isFav, has_override: false };
    }
    const mw = override.molecular_weight ?? chem.molecular_weight;
    const nFactor = override.n_factor !== undefined ? override.n_factor : chem.n_factor;
    const eqWeight = nFactor && nFactor > 0 ? Number((mw / nFactor).toFixed(2)) : chem.eq_weight;
    return {
      ...chem,
      is_favorite: isFav,
      molecular_weight: mw,
      n_factor: nFactor,
      eq_weight: eqWeight,
      original_molecular_weight: chem.molecular_weight,
      original_n_factor: chem.n_factor,
      has_override: true,
    };
  });
}

export function getChemicalById(id) {
  return getAllChemicals().find((c) => String(c.id) === String(id)) || null;
}

export function getChemicalCount() {
  return getAllChemicals().length;
}

export function setChemicalOverride(id, { molecular_weight, n_factor }) {
  const base = (state.dbChemicals || [...state.seedChemicals, ...state.customChemicals]).find(
    (c) => String(c.id) === String(id)
  );
  if (!base) return null;

  const next = {};
  if (molecular_weight !== undefined && molecular_weight !== null && Number.isFinite(Number(molecular_weight)) && Number(molecular_weight) > 0) {
    if (Number(molecular_weight) !== Number(base.molecular_weight)) {
      next.molecular_weight = Number(molecular_weight);
    }
  }
  if (n_factor !== undefined && n_factor !== null && String(n_factor).trim() !== '' && Number.isFinite(Number(n_factor)) && Number(n_factor) > 0) {
    if (Number(n_factor) !== Number(base.n_factor)) {
      next.n_factor = Number(n_factor);
    }
  }

  if (Object.keys(next).length === 0) {
    state.chemicalOverrides.delete(String(id));
  } else {
    state.chemicalOverrides.set(String(id), next);
  }
  notify();
  return getChemicalById(id);
}

export function clearChemicalOverride(id) {
  state.chemicalOverrides.delete(String(id));
  notify();
}

function hydrateSettingsFromApi(raw) {
  return {
    researcherName: raw.researcher_name ?? raw.researcherName ?? DEFAULT_SETTINGS.researcherName,
    researcherRole: raw.researcher_role ?? raw.researcherRole ?? DEFAULT_SETTINGS.researcherRole,
    darkMode: Boolean(raw.dark_mode ?? raw.darkMode ?? false),
    defaultVolumeUnit: normalizeVolumeUnit(raw.default_volume_unit ?? raw.defaultVolumeUnit ?? 'mL'),
    defaultMassUnit: normalizeMassUnit(raw.default_mass_unit ?? raw.defaultMassUnit ?? 'g'),
    apiBaseUrl: raw.api_base_url ?? raw.apiBaseUrl ?? state.settings.apiBaseUrl ?? '',
  };
}

function hydrateHistoryItem(raw) {
  const inputs = raw.inputs_json || {};
  const resultJson = raw.result_json || {};
  return {
    id: raw.id,
    calc_type: raw.calc_type,
    title: raw.title || 'Saved Calculation',
    chemical_id: raw.chemical_id ?? null,
    chemical_name: raw.chemical_name ?? inputs.chemical_name ?? null,
    formula_display: raw.formula_display ?? inputs.molecular_formula ?? null,
    inputs_json: inputs,
    result_value: Number(raw.result_value ?? 0),
    result_unit: raw.result_unit || '',
    secondary_value: raw.secondary_value || '',
    result_json: {
      calc_type: raw.calc_type,
      ...inputs,
      ...resultJson,
      steps: raw.steps_json || resultJson.steps || [],
      notes: raw.notes || resultJson.notes || '',
      created_at: raw.created_at || null,
    },
    steps_json: raw.steps_json || resultJson.steps || [],
    notes: raw.notes || '',
    created_at: raw.created_at || new Date().toISOString(),
    updated_at: raw.updated_at || raw.created_at || null,
  };
}

function hydrateTemplate(raw) {
  return {
    id: raw.id,
    name: raw.name || 'Saved Template',
    calc_type: raw.calc_type || 'molarity',
    chemical_id: raw.chemical_id ?? null,
    summary_text: raw.summary_text || '',
    inputs_json: raw.inputs_json || {},
    is_bookmarked: raw.is_bookmarked !== false,
    is_starter: Boolean(raw.is_starter),
    created_at: raw.created_at || new Date().toISOString(),
  };
}

async function loadBundledSeedChemicals() {
  try {
    const res = await fetch('./assets/data/chemicals.json', { cache: 'no-cache' });
    if (res.ok) {
      const json = await res.json();
      if (Array.isArray(json) && json.length > 0) {
        return json.map(normalizeChemical);
      }
    }
  } catch {
    // Use emergency fallback
  }
  return EMERGENCY_CHEMICALS.map(normalizeChemical);
}

export async function initStore() {
  // 1. Settings
  const savedSettings = readStorage(STORAGE_KEYS.settings, null);
  state.settings = { ...DEFAULT_SETTINGS, ...(savedSettings || {}) };
  state.settings.defaultVolumeUnit = normalizeVolumeUnit(state.settings.defaultVolumeUnit);
  state.settings.defaultMassUnit = normalizeMassUnit(state.settings.defaultMassUnit);
  applyTheme(state.settings.darkMode);
  api.setConfiguredBaseUrl(state.settings.apiBaseUrl);

  // Update drafts with default units
  state.drafts = buildDrafts(state.settings.defaultVolumeUnit, state.settings.defaultMassUnit === 'g' ? 'mg' : state.settings.defaultMassUnit);

  // 2. Seed chemicals bundled locally (always available offline)
  state.seedChemicals = await loadBundledSeedChemicals();

  // 3. Custom chemicals & favorites
  const savedCustom = readStorage(STORAGE_KEYS.chemicalsCustom, []);
  state.customChemicals = Array.isArray(savedCustom) ? savedCustom.map((c) => normalizeChemical({ ...c, is_custom: true })) : [];

  if (hasStorageKey(STORAGE_KEYS.favoriteIds)) {
    const savedFavs = readStorage(STORAGE_KEYS.favoriteIds, []);
    state.favoriteIds = Array.isArray(savedFavs) ? savedFavs : [];
  } else {
    state.favoriteIds = state.seedChemicals.filter((c) => c.is_favorite).map((c) => c.id);
    writeStorage(STORAGE_KEYS.favoriteIds, state.favoriteIds);
  }

  // 4. Recent calculators & device-local AI chat history
  const savedRecent = readStorage(STORAGE_KEYS.recentCalculators, null);
  state.recentCalculators = Array.isArray(savedRecent) && savedRecent.length ? savedRecent : DEFAULT_RECENT;
  const savedAiChat = readStorage(STORAGE_KEYS.aiChat, []);
  state.aiChat = Array.isArray(savedAiChat) ? savedAiChat.slice(-40) : [];

  // 5. History & Templates (seed only on first load when key absent)
  if (hasStorageKey(STORAGE_KEYS.templates)) {
    const savedTemplates = readStorage(STORAGE_KEYS.templates, []);
    state.templates = Array.isArray(savedTemplates) ? savedTemplates.map(hydrateTemplate) : [];
  } else {
    state.templates = buildStarterTemplates();
    writeStorage(STORAGE_KEYS.templates, state.templates);
  }

  if (hasStorageKey(STORAGE_KEYS.history)) {
    const savedHistory = readStorage(STORAGE_KEYS.history, []);
    state.history = Array.isArray(savedHistory) ? savedHistory.map(hydrateHistoryItem) : [];
  } else {
    state.history = buildStarterHistory();
    writeStorage(STORAGE_KEYS.history, state.history);
  }

  // Compute initial inline previews so calculators look rich & immediately informative
  try {
    state.inlineResults.molarity = calcMolarity(state.drafts.molarity);
    state.inlineResults.normality = calcNormality(state.drafts.normality);
    state.inlineResults.mass = calcMass(state.drafts.mass);
    state.inlineResults.volume = calcVolume(state.drafts.volume);
    state.activeResult = state.inlineResults.molarity;
  } catch {
    // Ignore
  }

  state.initialized = true;
  notify();

  // 6. Listen to connection state updates & run non-blocking health probe
  api.onConnectionChange((conn) => {
    state.connection = conn;
    if (!conn.dbConnected) {
      state.dbChemicals = null;
    }
    notify();
  });

  await refreshBackendStatus({ syncData: true });
}

export async function refreshBackendStatus({ syncData = true } = {}) {
  const conn = await api.checkConnection();
  state.connection = conn;
  if (conn.apiConnected) {
    await refreshAiStatus();
  } else {
    state.aiStatus = { mode: 'offline', model: 'laborax-offline-v1', gemini_configured: false, rate_limit_per_min: 30 };
  }
  if (conn.dbConnected && syncData) {
    await syncFromBackend();
  }
  notify();
  return conn;
}

export async function refreshAiStatus() {
  const res = await api.getAiStatus();
  if (res.ok && res.data) {
    state.aiStatus = res.data;
  } else {
    state.aiStatus = { mode: 'offline', model: 'laborax-offline-v1', gemini_configured: false, rate_limit_per_min: 30 };
  }
  notify();
  return state.aiStatus;
}

export function addAiMessage(msg) {
  const entry = {
    id: safeId('aimsg'),
    role: msg.role === 'user' ? 'user' : 'assistant',
    content: String(msg.content || ''),
    mode: msg.mode || state.aiStatus.mode || 'offline',
    model: msg.model || state.aiStatus.model || 'laborax-offline-v1',
    parsed_problem: msg.parsed_problem || null,
    suggestions: Array.isArray(msg.suggestions) ? msg.suggestions : [],
    created_at: new Date().toISOString(),
  };
  state.aiChat = [...state.aiChat, entry].slice(-40);
  writeStorage(STORAGE_KEYS.aiChat, state.aiChat);
  notify();
  return entry;
}

export function clearAiChat() {
  state.aiChat = [];
  state.aiLastParsed = null;
  writeStorage(STORAGE_KEYS.aiChat, []);
  notify();
}

export async function runAiParse(query) {
  if (state.connection.apiConnected) {
    const res = await api.aiParse(query);
    if (res.ok && res.data) {
      state.aiLastParsed = res.data;
      notify();
      return res.data;
    }
  }
  const offline = parseLabProblem(query, getAllChemicals());
  state.aiLastParsed = offline;
  notify();
  return offline;
}

export async function runAiChat(message) {
  addAiMessage({ role: 'user', content: message });
  const historyPayload = state.aiChat.slice(-9, -1).map((m) => ({ role: m.role, content: m.content.slice(0, 1500) }));
  const context = state.activeResult
    ? {
        calc_type: state.activeResult.calc_type,
        chemical_name: state.activeResult.chemical_name,
        mass_g: state.activeResult.mass_g,
        volume_ml: state.activeResult.volume_ml,
      }
    : null;

  let replyData = null;
  if (state.connection.apiConnected) {
    const res = await api.aiChat({ message, history: historyPayload, context });
    if (res.ok && res.data) {
      replyData = res.data;
    }
  }
  if (!replyData) {
    replyData = chatOffline(message, getAllChemicals(), state.activeResult);
  }
  if (replyData.parsed_problem && replyData.parsed_problem.parsed) {
    state.aiLastParsed = replyData.parsed_problem;
  }
  return addAiMessage({
    role: 'assistant',
    content: replyData.reply,
    mode: replyData.mode,
    model: replyData.model,
    parsed_problem: replyData.parsed_problem || null,
    suggestions: replyData.suggestions || [],
  });
}

export async function runAiExplainReagent(payload) {
  if (state.connection.apiConnected) {
    const res = await api.aiExplainReagent(payload);
    if (res.ok && res.data) return res.data;
  }
  return explainReagentOffline(payload);
}

export async function runAiProtocol(result) {
  const payload = {
    calc_type: result.calc_type,
    chemical_name: result.chemical_name || '',
    formula_display: result.molecular_formula || '',
    inputs: result,
    result,
  };
  if (state.connection.apiConnected) {
    const res = await api.aiProtocol(payload);
    if (res.ok && res.data) return res.data;
  }
  return generateProtocolOffline(payload);
}

export async function runAiEstimateFormula(formula) {
  if (state.connection.apiConnected) {
    const res = await api.aiEstimateFormula(formula);
    if (res.ok && res.data) {
      state.aiLastFormula = res.data;
      notify();
      return res.data;
    }
    if (res.status === 422 && res.detail) {
      throw new Error(typeof res.detail === 'string' ? res.detail : 'Invalid chemical formula.');
    }
  }
  const offline = parseFormulaMW(formula);
  state.aiLastFormula = offline;
  notify();
  return offline;
}

export async function runAiInsights() {
  const entries = state.history.slice(0, 100);
  if (state.connection.apiConnected) {
    const res = await api.aiInsights(entries);
    if (res.ok && res.data) return res.data;
  }
  return generateInsightsOffline(entries);
}

export async function syncFromBackend() {
  const [chemRes, histRes, tplRes, setRes] = await Promise.all([
    api.getChemicals(),
    api.getHistory(),
    api.getTemplates(),
    api.getSettings(),
  ]);

  if (chemRes.ok && Array.isArray(chemRes.data)) {
    state.dbChemicals = chemRes.data.map(normalizeChemical);
    state.favoriteIds = state.dbChemicals.filter((c) => c.is_favorite).map((c) => c.id);
    writeStorage(STORAGE_KEYS.favoriteIds, state.favoriteIds);
  }

  if (histRes.ok && Array.isArray(histRes.data)) {
    state.history = histRes.data.map(hydrateHistoryItem);
    writeStorage(STORAGE_KEYS.history, state.history);
  }

  if (tplRes.ok && Array.isArray(tplRes.data)) {
    state.templates = tplRes.data.map(hydrateTemplate);
    writeStorage(STORAGE_KEYS.templates, state.templates);
  }

  if (setRes.ok && setRes.data) {
    const merged = hydrateSettingsFromApi(setRes.data);
    state.settings = { ...state.settings, ...merged };
    writeStorage(STORAGE_KEYS.settings, state.settings);
    applyTheme(state.settings.darkMode);
  }

  notify();
}

export function trackRecentCalculator(id) {
  const meta = {
    molarity: { id: 'molarity', label: 'Molarity Calculator', subtitle: 'Mass for target M', route: '#/molarity' },
    normality: { id: 'normality', label: 'Normality Calculator', subtitle: 'Eq. Wt. & n-factor', route: '#/normality' },
    mass: { id: 'mass', label: 'Mass Conversion', subtitle: 'µg · mg · g · kg', route: '#/mass' },
    volume: { id: 'volume', label: 'Volume Conversion', subtitle: 'µL · mL · L', route: '#/volume' },
  };
  if (!meta[id]) return;
  const entry = { ...meta[id], lastUsedAt: new Date().toISOString() };
  state.recentCalculators = [entry, ...state.recentCalculators.filter((r) => r.id !== id)].slice(0, 4);
  writeStorage(STORAGE_KEYS.recentCalculators, state.recentCalculators);
}

/**
 * Executes a calculation via FastAPI when online, or instantaneously offline via math.js.
 */
export async function runCalculation(calcType, payload) {
  // Always validate & compute locally first so UI feels instantaneous and identical offline.
  let localResult;
  if (calcType === 'molarity') {
    localResult = calcMolarity(payload);
  } else if (calcType === 'normality') {
    localResult = calcNormality(payload);
  } else if (calcType === 'mass') {
    localResult = calcMass(payload);
  } else if (calcType === 'volume') {
    localResult = calcVolume(payload);
  } else {
    throw new Error(`Unsupported calculation type: ${calcType}`);
  }

  let finalResult = { ...localResult, source: 'offline' };

  if (state.connection.apiConnected) {
    let apiRes;
    if (calcType === 'molarity') {
      apiRes = await api.calcMolarity({
        chemical_name: localResult.chemical_name,
        molecular_formula: localResult.molecular_formula || payload.molecular_formula || '',
        molecular_weight: localResult.molecular_weight,
        molarity: localResult.molarity,
        volume: localResult.volume,
        volume_unit: localResult.volume_unit,
      });
    } else if (calcType === 'normality') {
      apiRes = await api.calcNormality({
        chemical_name: localResult.chemical_name,
        molecular_formula: localResult.molecular_formula || payload.molecular_formula || '',
        molecular_weight: localResult.molecular_weight,
        normality: localResult.normality,
        n_factor: localResult.n_factor,
        volume: localResult.volume,
        volume_unit: localResult.volume_unit,
      });
    } else if (calcType === 'mass') {
      apiRes = await api.calcMass({
        value: localResult.input_value,
        unit: localResult.input_unit,
      });
    } else {
      apiRes = await api.calcVolume({
        value: localResult.input_value,
        unit: localResult.input_unit,
      });
    }

    if (apiRes && apiRes.ok && apiRes.data) {
      finalResult = {
        ...localResult,
        ...apiRes.data,
        calc_type: calcType,
        source: 'api',
      };
    }
  }

  state.inlineResults[calcType] = finalResult;
  state.activeResult = finalResult;
  trackRecentCalculator(calcType);
  notify();
  return finalResult;
}

function buildHistoryRecordFromResult(result, customTitle = null, notes = '') {
  const calcType = result.calc_type;
  let title = customTitle;
  let resultValue = 0;
  let resultUnit = '';
  let secondaryValue = '';
  let inputsJson = {};
  let chemicalName = result.chemical_name || null;
  let formulaDisplay = result.molecular_formula || null;

  if (calcType === 'molarity') {
    title = title || `${result.chemical_name} ${result.molarity} M Solution`;
    resultValue = result.mass_g;
    resultUnit = 'g';
    secondaryValue = `${formatVolumeValue(result.volume_ml, 'mL')} mL`;
    inputsJson = {
      chemical_name: result.chemical_name,
      molecular_formula: result.molecular_formula,
      molecular_weight: result.molecular_weight,
      molarity: result.molarity,
      volume: result.volume,
      volume_unit: result.volume_unit,
    };
  } else if (calcType === 'normality') {
    title = title || `${result.chemical_name} ${result.normality} N (n=${result.n_factor})`;
    resultValue = result.mass_g;
    resultUnit = 'g';
    secondaryValue = `${formatVolumeValue(result.volume_ml, 'mL')} mL`;
    inputsJson = {
      chemical_name: result.chemical_name,
      molecular_formula: result.molecular_formula,
      molecular_weight: result.molecular_weight,
      normality: result.normality,
      n_factor: result.n_factor,
      volume: result.volume,
      volume_unit: result.volume_unit,
    };
  } else if (calcType === 'mass') {
    const uLabel = massUnitDisplay(result.input_unit);
    title = title || `Mass Convert ${formatConversionValue(result.input_value)} ${uLabel}`;
    resultValue = result.g;
    resultUnit = 'g';
    secondaryValue = `${formatConversionValue(result.mg)} mg`;
    chemicalName = 'Mass Conversion';
    formulaDisplay = `${formatConversionValue(result.input_value)} ${uLabel}`;
    inputsJson = {
      value: result.input_value,
      unit: result.input_unit,
    };
  } else {
    const uLabel = volumeUnitDisplay(result.input_unit);
    title = title || `Volume Convert ${formatConversionValue(result.input_value)} ${uLabel}`;
    resultValue = result.mL;
    resultUnit = 'mL';
    secondaryValue = `${formatConversionValue(result.L)} L`;
    chemicalName = 'Volume Conversion';
    formulaDisplay = `${formatConversionValue(result.input_value)} ${uLabel}`;
    inputsJson = {
      value: result.input_value,
      unit: result.input_unit,
    };
  }

  return {
    calc_type: calcType,
    title,
    chemical_id: result.chemical_id ?? null,
    chemical_name: chemicalName,
    formula_display: formulaDisplay,
    inputs_json: inputsJson,
    result_value: Number(resultValue),
    result_unit: resultUnit,
    secondary_value: secondaryValue,
    result_json: result,
    steps_json: result.steps || [],
    notes: notes || '',
  };
}

export async function saveCalculationToHistory(result, options = {}) {
  const payload = buildHistoryRecordFromResult(result, options.title, options.notes);

  if (state.connection.dbConnected) {
    const apiRes = await api.createHistory(payload);
    if (apiRes.ok && apiRes.data) {
      const saved = hydrateHistoryItem(apiRes.data);
      state.history = [saved, ...state.history.filter((h) => String(h.id) !== String(saved.id))];
      writeStorage(STORAGE_KEYS.history, state.history);
      notify();
      return { item: saved, synced: true };
    }
  }

  const localItem = hydrateHistoryItem({
    id: safeId('hist'),
    ...payload,
    created_at: new Date().toISOString(),
  });
  state.history = [localItem, ...state.history];
  writeStorage(STORAGE_KEYS.history, state.history);
  notify();
  return { item: localItem, synced: false };
}

export async function updateHistoryEntry(id, { title, notes }) {
  const existing = state.history.find((h) => String(h.id) === String(id));
  if (!existing) return null;

  if (state.connection.dbConnected && /^\d+$/.test(String(id))) {
    const apiRes = await api.updateHistory(id, { title, notes });
    if (apiRes.ok && apiRes.data) {
      const updated = hydrateHistoryItem(apiRes.data);
      state.history = state.history.map((h) => (String(h.id) === String(id) ? updated : h));
      writeStorage(STORAGE_KEYS.history, state.history);
      notify();
      return { item: updated, synced: true };
    }
  }

  const updatedLocal = {
    ...existing,
    title: title ?? existing.title,
    notes: notes ?? existing.notes,
    updated_at: new Date().toISOString(),
  };
  state.history = state.history.map((h) => (String(h.id) === String(id) ? updatedLocal : h));
  writeStorage(STORAGE_KEYS.history, state.history);
  notify();
  return { item: updatedLocal, synced: false };
}

export async function deleteHistoryEntry(id) {
  if (state.connection.dbConnected && /^\d+$/.test(String(id))) {
    await api.deleteHistoryItem(id);
  }
  state.history = state.history.filter((h) => String(h.id) !== String(id));
  writeStorage(STORAGE_KEYS.history, state.history);
  notify();
}

export async function clearAllHistory() {
  if (state.connection.dbConnected) {
    await api.clearHistory();
  }
  state.history = [];
  writeStorage(STORAGE_KEYS.history, state.history);
  notify();
}

export async function saveTemplateFromResult(result, name) {
  let summaryText = '';
  let inputsJson = {};
  if (result.calc_type === 'molarity') {
    const massLabel = result.mass_g < 1 ? `${formatMassMg(result.mass_mg)} mg` : `${formatMassG(result.mass_g)} g`;
    summaryText = `${massLabel} in ${formatVolumeValue(result.volume, result.volume_unit)} ${volumeUnitDisplay(result.volume_unit)} · Molarity`;
    inputsJson = {
      chemical_name: result.chemical_name,
      molecular_formula: result.molecular_formula,
      molecular_weight: result.molecular_weight,
      molarity: result.molarity,
      volume: result.volume,
      volume_unit: result.volume_unit,
    };
  } else if (result.calc_type === 'normality') {
    const massLabel = result.mass_g < 1 ? `${formatMassMg(result.mass_mg)} mg` : `${formatMassG(result.mass_g)} g`;
    summaryText = `${massLabel} in ${formatVolumeValue(result.volume, result.volume_unit)} ${volumeUnitDisplay(result.volume_unit)} · Normality`;
    inputsJson = {
      chemical_name: result.chemical_name,
      molecular_formula: result.molecular_formula,
      molecular_weight: result.molecular_weight,
      normality: result.normality,
      n_factor: result.n_factor,
      volume: result.volume,
      volume_unit: result.volume_unit,
    };
  } else if (result.calc_type === 'mass') {
    summaryText = `${formatConversionValue(result.input_value)} ${massUnitDisplay(result.input_unit)} = ${formatConversionValue(result.g)} g · Mass`;
    inputsJson = { value: result.input_value, unit: result.input_unit };
  } else {
    summaryText = `${formatConversionValue(result.input_value)} ${volumeUnitDisplay(result.input_unit)} = ${formatConversionValue(result.mL)} mL · Volume`;
    inputsJson = { value: result.input_value, unit: result.input_unit };
  }

  const payload = {
    name: name.trim(),
    calc_type: result.calc_type,
    chemical_id: result.chemical_id ?? null,
    summary_text: summaryText,
    inputs_json: inputsJson,
    is_bookmarked: true,
  };

  if (state.connection.dbConnected) {
    const apiRes = await api.createTemplate(payload);
    if (apiRes.ok && apiRes.data) {
      const saved = hydrateTemplate(apiRes.data);
      state.templates = [saved, ...state.templates];
      writeStorage(STORAGE_KEYS.templates, state.templates);
      notify();
      return { item: saved, synced: true };
    }
  }

  const localTpl = hydrateTemplate({ id: safeId('tpl'), ...payload, created_at: new Date().toISOString() });
  state.templates = [localTpl, ...state.templates];
  writeStorage(STORAGE_KEYS.templates, state.templates);
  notify();
  return { item: localTpl, synced: false };
}

export async function removeTemplate(id) {
  if (state.connection.dbConnected && /^\d+$/.test(String(id))) {
    await api.deleteTemplate(id);
  }
  state.templates = state.templates.filter((t) => String(t.id) !== String(id));
  writeStorage(STORAGE_KEYS.templates, state.templates);
  notify();
}

export async function toggleFavorite(id) {
  const chem = getChemicalById(id);
  if (!chem) return false;
  const nextFav = !chem.is_favorite;

  if (state.dbChemicals && /^\d+$/.test(String(id))) {
    const apiRes = await api.toggleFavoriteChemical(id, nextFav);
    if (apiRes.ok) {
      state.dbChemicals = state.dbChemicals.map((c) =>
        String(c.id) === String(id) ? { ...c, is_favorite: nextFav } : c
      );
    }
  }

  const idKey = String(id);
  const existingSet = new Set(state.favoriteIds.map((x) => String(x)));
  if (nextFav) {
    existingSet.add(idKey);
  } else {
    existingSet.delete(idKey);
  }
  state.favoriteIds = Array.from(existingSet).map((x) => (/^\d+$/.test(x) ? Number(x) : x));
  writeStorage(STORAGE_KEYS.favoriteIds, state.favoriteIds);
  notify();
  return nextFav;
}

export async function addCustomChemical(input) {
  const mw = Number(input.molecular_weight);
  const nFactor = input.n_factor ? Number(input.n_factor) : null;
  const eqWeight = nFactor && nFactor > 0 ? Number((mw / nFactor).toFixed(2)) : null;
  const formula = String(input.formula || '').trim();
  const payload = {
    name: String(input.name || '').trim(),
    short_name: String(input.short_name || '').trim() || null,
    formula,
    formula_display: toSubscriptFormula(formula),
    cas_number: String(input.cas_number || '').trim() || null,
    category: String(input.category || 'Custom Reagents').trim(),
    description: String(input.description || '').trim() || 'User-defined laboratory reagent.',
    molecular_weight: mw,
    n_factor: nFactor,
    n_factor_note: String(input.n_factor_note || '').trim() || null,
    eq_weight: eqWeight,
    source_name: 'Custom',
    source_citation: 'Added locally in LaboraX workspace',
    is_verified: false,
    is_favorite: false,
    is_custom: true,
  };

  if (state.connection.dbConnected) {
    const apiRes = await api.createChemical(payload);
    if (apiRes.ok && apiRes.data) {
      const saved = normalizeChemical(apiRes.data);
      if (state.dbChemicals) {
        state.dbChemicals = [...state.dbChemicals, saved];
      }
      notify();
      return { item: saved, synced: true };
    }
  }

  const localChem = normalizeChemical({ ...payload, id: safeId('cust'), created_at: new Date().toISOString() });
  state.customChemicals = [...state.customChemicals, localChem];
  writeStorage(STORAGE_KEYS.chemicalsCustom, state.customChemicals);
  notify();
  return { item: localChem, synced: false };
}

export async function saveSettings(patch) {
  state.settings = {
    ...state.settings,
    ...patch,
  };
  state.settings.defaultVolumeUnit = normalizeVolumeUnit(state.settings.defaultVolumeUnit);
  state.settings.defaultMassUnit = normalizeMassUnit(state.settings.defaultMassUnit);
  writeStorage(STORAGE_KEYS.settings, state.settings);
  applyTheme(state.settings.darkMode);

  if (Object.prototype.hasOwnProperty.call(patch, 'apiBaseUrl')) {
    api.setConfiguredBaseUrl(state.settings.apiBaseUrl);
  }

  let synced = false;
  if (state.connection.dbConnected) {
    const apiRes = await api.updateSettings({
      researcher_name: state.settings.researcherName,
      researcher_role: state.settings.researcherRole,
      dark_mode: state.settings.darkMode,
      default_volume_unit: state.settings.defaultVolumeUnit,
      default_mass_unit: state.settings.defaultMassUnit,
      api_base_url: state.settings.apiBaseUrl || null,
    });
    synced = Boolean(apiRes.ok);
  }

  notify();
  return { settings: state.settings, synced };
}

export function applyChemicalToCalculator(chem, calcType = 'molarity') {
  if (!chem) return;
  const volUnit = state.settings.defaultVolumeUnit || 'mL';
  if (calcType === 'normality') {
    state.drafts.normality = {
      ...state.drafts.normality,
      chemical_id: chem.id,
      chemical_name: chem.name,
      molecular_formula: chem.formula_display || chem.formula,
      molecular_weight: String(chem.molecular_weight),
      n_factor: String(chem.n_factor ?? 1),
      volume_unit: state.drafts.normality.volume_unit || volUnit,
      override_note: chem.has_override ? 'Using session override value (verified record unchanged).' : '',
    };
    try {
      state.inlineResults.normality = calcNormality(state.drafts.normality);
    } catch {
      // Leave previous result untouched
    }
  } else {
    state.drafts.molarity = {
      ...state.drafts.molarity,
      chemical_id: chem.id,
      chemical_name: chem.name,
      molecular_formula: chem.formula_display || chem.formula,
      molecular_weight: String(chem.molecular_weight),
      volume_unit: state.drafts.molarity.volume_unit || volUnit,
      override_note: chem.has_override ? 'Using session override value (verified record unchanged).' : '',
    };
    try {
      state.inlineResults.molarity = calcMolarity(state.drafts.molarity);
    } catch {
      // Leave previous result untouched
    }
  }
  notify();
}

export function loadInputsIntoCalculator(calcType, inputs = {}) {
  if (calcType === 'molarity') {
    state.drafts.molarity = {
      ...state.drafts.molarity,
      chemical_id: inputs.chemical_id ?? state.drafts.molarity.chemical_id,
      chemical_name: inputs.chemical_name ?? state.drafts.molarity.chemical_name,
      molecular_formula: inputs.molecular_formula ?? inputs.formula_display ?? '',
      molecular_weight: String(inputs.molecular_weight ?? ''),
      molarity: String(inputs.molarity ?? ''),
      volume: String(inputs.volume ?? ''),
      volume_unit: normalizeVolumeUnit(inputs.volume_unit ?? state.settings.defaultVolumeUnit),
      override_note: '',
    };
    try {
      state.inlineResults.molarity = calcMolarity(state.drafts.molarity);
    } catch {
      // Ignore
    }
  } else if (calcType === 'normality') {
    state.drafts.normality = {
      ...state.drafts.normality,
      chemical_id: inputs.chemical_id ?? state.drafts.normality.chemical_id,
      chemical_name: inputs.chemical_name ?? state.drafts.normality.chemical_name,
      molecular_formula: inputs.molecular_formula ?? inputs.formula_display ?? '',
      molecular_weight: String(inputs.molecular_weight ?? ''),
      normality: String(inputs.normality ?? ''),
      n_factor: String(inputs.n_factor ?? 1),
      volume: String(inputs.volume ?? ''),
      volume_unit: normalizeVolumeUnit(inputs.volume_unit ?? state.settings.defaultVolumeUnit),
      override_note: '',
    };
    try {
      state.inlineResults.normality = calcNormality(state.drafts.normality);
    } catch {
      // Ignore
    }
  } else if (calcType === 'mass') {
    state.drafts.mass = {
      value: String(inputs.value ?? inputs.input_value ?? ''),
      unit: normalizeMassUnit(inputs.unit ?? inputs.input_unit ?? 'mg'),
    };
    try {
      state.inlineResults.mass = calcMass(state.drafts.mass);
    } catch {
      // Ignore
    }
  } else if (calcType === 'volume') {
    state.drafts.volume = {
      value: String(inputs.value ?? inputs.input_value ?? ''),
      unit: normalizeVolumeUnit(inputs.unit ?? inputs.input_unit ?? 'mL'),
    };
    try {
      state.inlineResults.volume = calcVolume(state.drafts.volume);
    } catch {
      // Ignore
    }
  }
  notify();
}
