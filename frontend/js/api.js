/**
 * LaboraX API client.
 * - Auto-detects FastAPI base URL (user override -> Capacitor emulator -> window origin -> localhost fallback).
 * - Uses short timeouts (2500ms) so offline mode stays instant and never hangs.
 * - Tracks online / API / DB connection status honestly without faking sync.
 */

import { normalizeUrl } from './modules/utils.js';

const LOCAL_TIMEOUT_MS = 2500;
const REMOTE_TIMEOUT_MS = 10000;

let configuredBaseUrl = '';

const connectionState = {
  navigatorOnline: typeof navigator !== 'undefined' ? navigator.onLine !== false : true,
  apiConnected: false,
  dbConnected: false,
  dbMessage: 'Offline mode active',
  dbVersion: null,
  lastChecked: null,
  baseUrl: '',
};

const listeners = new Set();

function isRemoteHttpsUrl(url) {
  try {
    const parsed = new URL(url);
    const host = parsed.hostname.toLowerCase();
    const isLocalHost =
      host === 'localhost' ||
      host === '127.0.0.1' ||
      host === '10.0.2.2' ||
      host === '::1' ||
      host.endsWith('.local');
    return parsed.protocol === 'https:' && !isLocalHost;
  } catch {
    return false;
  }
}

function getDefaultTimeoutMs(baseUrl, localCap = LOCAL_TIMEOUT_MS) {
  return isRemoteHttpsUrl(baseUrl) ? REMOTE_TIMEOUT_MS : localCap;
}

export function detectDefaultBaseUrl() {
  try {
    const runtimeUrl =
      typeof window !== 'undefined' && window.LABORAX_CONFIG
        ? normalizeUrl(window.LABORAX_CONFIG.apiBaseUrl)
        : '';
    if (runtimeUrl) return runtimeUrl;
  } catch {
    // Ignore runtime config lookup errors
  }

  try {
    if (
      typeof window !== 'undefined' &&
      window.Capacitor &&
      typeof window.Capacitor.isNativePlatform === 'function' &&
      window.Capacitor.isNativePlatform()
    ) {
      return 'http://10.0.2.2:8000';
    }
  } catch {
    // Ignore Capacitor detection issues
  }

  if (typeof window !== 'undefined' && window.location) {
    const { protocol, origin } = window.location;
    if (protocol === 'http:' || protocol === 'https:') {
      return origin.replace(/\/+$/, '');
    }
  }

  return 'http://127.0.0.1:8000';
}

export function getApiBaseUrl() {
  return configuredBaseUrl || detectDefaultBaseUrl();
}

export function setConfiguredBaseUrl(url) {
  configuredBaseUrl = normalizeUrl(url);
  connectionState.baseUrl = getApiBaseUrl();
  notifyListeners();
}

export function getConnectionState() {
  return {
    ...connectionState,
    navigatorOnline: typeof navigator !== 'undefined' ? navigator.onLine !== false : true,
    baseUrl: getApiBaseUrl(),
  };
}

export function onConnectionChange(callback) {
  listeners.add(callback);
  return () => listeners.delete(callback);
}

function notifyListeners() {
  const snapshot = getConnectionState();
  listeners.forEach((cb) => {
    try {
      cb(snapshot);
    } catch {
      // Ignore subscriber error
    }
  });
}

function buildQuery(params = {}) {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && String(value).trim() !== '') {
      sp.set(key, String(value));
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : '';
}

async function request(path, options = {}) {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}${path}`;
  const controller = new AbortController();
  const timeoutMs = options.timeoutMs ?? getDefaultTimeoutMs(baseUrl);
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  const headers = {
    Accept: 'application/json',
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    ...(options.headers || {}),
  };

  try {
    const response = await fetch(url, {
      method: options.method || 'GET',
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });

    let data = null;
    const contentType = response.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      try {
        data = await response.json();
      } catch {
        data = null;
      }
    } else if (response.status !== 204) {
      try {
        const text = await response.text();
        data = text ? { detail: text } : null;
      } catch {
        data = null;
      }
    }

    if (response.ok) {
      return {
        ok: true,
        status: response.status,
        data,
        detail: null,
        isNetworkError: false,
        isDbOffline: false,
      };
    }

    const isDbOffline =
      response.status === 503 &&
      (data?.db_connected === false || /database unavailable/i.test(String(data?.detail || '')));

    if (isDbOffline) {
      connectionState.apiConnected = true;
      connectionState.dbConnected = false;
      connectionState.dbMessage = data?.message || data?.detail || 'Database unavailable. Offline mode is active.';
      notifyListeners();
    }

    return {
      ok: false,
      status: response.status,
      data,
      detail: data?.detail || data?.message || `HTTP ${response.status}`,
      isNetworkError: false,
      isDbOffline,
    };
  } catch (error) {
    const isTimeout = error && error.name === 'AbortError';
    return {
      ok: false,
      status: 0,
      data: null,
      detail: isTimeout ? 'Backend request timed out.' : 'Backend server unreachable.',
      isNetworkError: true,
      isDbOffline: false,
    };
  } finally {
    window.clearTimeout(timer);
  }
}

export async function checkHealth() {
  return request('/api/health', { timeoutMs: getDefaultTimeoutMs(getApiBaseUrl(), 2200) });
}

export async function checkDbHealth() {
  return request('/api/health/db', { timeoutMs: getDefaultTimeoutMs(getApiBaseUrl(), 2500) });
}

export async function checkConnection() {
  const baseUrl = getApiBaseUrl();
  connectionState.baseUrl = baseUrl;
  connectionState.navigatorOnline = typeof navigator !== 'undefined' ? navigator.onLine !== false : true;

  const healthRes = await checkHealth();
  if (!healthRes.ok || healthRes.data?.application !== 'LaboraX') {
    connectionState.apiConnected = false;
    connectionState.dbConnected = false;
    connectionState.dbVersion = null;
    connectionState.dbMessage = healthRes.isNetworkError
      ? 'Local server unreachable — running fully offline.'
      : 'API check failed — running offline.';
    connectionState.lastChecked = new Date().toISOString();
    notifyListeners();
    return getConnectionState();
  }

  connectionState.apiConnected = true;
  const dbRes = await checkDbHealth();
  if (dbRes.ok && dbRes.data?.db_connected !== false) {
    connectionState.dbConnected = true;
    connectionState.dbVersion = dbRes.data?.version || null;
    connectionState.dbMessage = dbRes.data?.message || 'MySQL connected and syncing.';
  } else {
    connectionState.dbConnected = false;
    connectionState.dbVersion = null;
    connectionState.dbMessage =
      dbRes.data?.message ||
      dbRes.data?.detail ||
      'FastAPI online, MySQL not connected. Offline storage active.';
  }

  connectionState.lastChecked = new Date().toISOString();
  notifyListeners();
  return getConnectionState();
}

/* ---- Calculator endpoints ---- */
export function calcMolarity(payload) {
  return request('/api/calculate/molarity', { method: 'POST', body: payload });
}

export function calcNormality(payload) {
  return request('/api/calculate/normality', { method: 'POST', body: payload });
}

export function calcMass(payload) {
  return request('/api/calculate/mass', { method: 'POST', body: payload });
}

export function calcVolume(payload) {
  return request('/api/calculate/volume', { method: 'POST', body: payload });
}

/* ---- Chemicals ---- */
export function getChemicals(params = {}) {
  return request(`/api/chemicals${buildQuery(params)}`);
}

export function getChemical(id) {
  return request(`/api/chemicals/${encodeURIComponent(id)}`);
}

export function createChemical(payload) {
  return request('/api/chemicals', { method: 'POST', body: payload });
}

export function toggleFavoriteChemical(id, isFavorite) {
  return request(`/api/chemicals/${encodeURIComponent(id)}/favorite`, {
    method: 'PATCH',
    body: { is_favorite: Boolean(isFavorite) },
  });
}

/* ---- History ---- */
export function getHistory(params = {}) {
  return request(`/api/history${buildQuery(params)}`);
}

export function getHistoryItem(id) {
  return request(`/api/history/${encodeURIComponent(id)}`);
}

export function createHistory(payload) {
  return request('/api/history', { method: 'POST', body: payload });
}

export function updateHistory(id, payload) {
  return request(`/api/history/${encodeURIComponent(id)}`, { method: 'PUT', body: payload });
}

export function deleteHistoryItem(id) {
  return request(`/api/history/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export function clearHistory() {
  return request('/api/history', { method: 'DELETE' });
}

/* ---- Templates ---- */
export function getTemplates() {
  return request('/api/templates');
}

export function createTemplate(payload) {
  return request('/api/templates', { method: 'POST', body: payload });
}

export function deleteTemplate(id) {
  return request(`/api/templates/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

/* ---- Settings ---- */
export function getSettings() {
  return request('/api/settings');
}

export function updateSettings(payload) {
  return request('/api/settings', { method: 'PUT', body: payload });
}

/* ---- AI Lab Assistant (/api/ai/*) ---- */
export function getAiStatus() {
  return request('/api/ai/status', { timeoutMs: getDefaultTimeoutMs(getApiBaseUrl(), 2500) });
}

export function aiParse(query) {
  return request('/api/ai/parse', { method: 'POST', body: { query }, timeoutMs: getDefaultTimeoutMs(getApiBaseUrl(), 6000) });
}

export function aiChat(payload) {
  return request('/api/ai/chat', { method: 'POST', body: payload, timeoutMs: 16000 });
}

export function aiExplainReagent(payload) {
  return request('/api/ai/explain-reagent', { method: 'POST', body: payload, timeoutMs: getDefaultTimeoutMs(getApiBaseUrl(), 6000) });
}

export function aiProtocol(payload) {
  return request('/api/ai/protocol', { method: 'POST', body: payload, timeoutMs: getDefaultTimeoutMs(getApiBaseUrl(), 6000) });
}

export function aiEstimateFormula(formula) {
  return request('/api/ai/estimate-formula', { method: 'POST', body: { formula }, timeoutMs: getDefaultTimeoutMs(getApiBaseUrl(), 6000) });
}

export function aiInsights(entries) {
  return request('/api/ai/insights', { method: 'POST', body: { entries }, timeoutMs: getDefaultTimeoutMs(getApiBaseUrl(), 6000) });
}

export const api = {
  detectDefaultBaseUrl,
  getApiBaseUrl,
  setConfiguredBaseUrl,
  getConnectionState,
  onConnectionChange,
  checkHealth,
  checkDbHealth,
  checkConnection,
  calcMolarity,
  calcNormality,
  calcMass,
  calcVolume,
  getChemicals,
  getChemical,
  createChemical,
  toggleFavoriteChemical,
  getHistory,
  getHistoryItem,
  createHistory,
  updateHistory,
  deleteHistoryItem,
  clearHistory,
  getTemplates,
  createTemplate,
  deleteTemplate,
  getSettings,
  updateSettings,
  getAiStatus,
  aiParse,
  aiChat,
  aiExplainReagent,
  aiProtocol,
  aiEstimateFormula,
  aiInsights,
};

export default api;
