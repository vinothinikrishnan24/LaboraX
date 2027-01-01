/**
 * LaboraX shared formatting, escaping, and DOM helpers.
 * Zero external dependencies. Safe for offline Chrome & Capacitor Android.
 */

const SUBSCRIPT_MAP = {
  '0': '₀',
  '1': '₁',
  '2': '₂',
  '3': '₃',
  '4': '₄',
  '5': '₅',
  '6': '₆',
  '7': '₇',
  '8': '₈',
  '9': '₉',
};

export function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

export function normalizeUrl(url) {
  if (!url || typeof url !== 'string') return '';
  const trimmed = url.trim().replace(/\/+$/, '');
  if (!trimmed) return '';
  if (!/^https?:\/\//i.test(trimmed)) return '';
  return trimmed;
}

export function toSubscriptFormula(formula) {
  if (!formula) return '';
  const str = String(formula).trim();
  // Convert digits following chemical element symbols, closing parens, or brackets.
  // Keep hydration coefficients after middle dot (e.g. ·7H2O -> ·7H₂O).
  return str.replace(/([A-Za-z)\]])(\d+)/g, (_, prefix, digits) => {
    const subs = digits
      .split('')
      .map((d) => SUBSCRIPT_MAP[d] || d)
      .join('');
    return prefix + subs;
  });
}

export function volumeUnitDisplay(unit) {
  if (unit === 'uL' || unit === 'µL') return 'µL';
  if (unit === 'L') return 'L';
  return 'mL';
}

export function massUnitDisplay(unit) {
  if (unit === 'ug' || unit === 'µg') return 'µg';
  if (unit === 'mg') return 'mg';
  if (unit === 'kg') return 'kg';
  return 'g';
}

export function normalizeVolumeUnit(unit) {
  if (unit === 'µL' || unit === 'uL' || unit === 'ul') return 'uL';
  if (unit === 'L' || unit === 'l') return 'L';
  return 'mL';
}

export function normalizeMassUnit(unit) {
  if (unit === 'µg' || unit === 'ug') return 'ug';
  if (unit === 'mg') return 'mg';
  if (unit === 'kg') return 'kg';
  return 'g';
}

export function formatDateTime(isoString) {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return String(isoString);
  try {
    return date.toLocaleString(undefined, {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return date.toISOString().slice(0, 16).replace('T', ' ');
  }
}

export function formatShortDate(isoString) {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return String(isoString);
  try {
    return date.toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  } catch {
    return date.toISOString().slice(0, 10);
  }
}

export function formatRelativeTime(isoString) {
  if (!isoString) return 'Recently';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return 'Recently';
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return 'Just now';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  if (diffSec < 604800) return `${Math.floor(diffSec / 86400)}d ago`;
  return formatShortDate(isoString);
}

export function debounce(fn, delayMs = 180) {
  let timer = null;
  return (...args) => {
    window.clearTimeout(timer);
    timer = window.setTimeout(() => fn(...args), delayMs);
  };
}

export async function copyToClipboard(text) {
  const value = String(text ?? '');
  if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
    try {
      await navigator.clipboard.writeText(value);
      return true;
    } catch {
      // Fall through to legacy copy
    }
  }
  const textarea = document.createElement('textarea');
  textarea.value = value;
  textarea.setAttribute('readonly', '');
  textarea.style.position = 'fixed';
  textarea.style.opacity = '0';
  textarea.style.left = '-9999px';
  document.body.appendChild(textarea);
  textarea.select();
  let ok = false;
  try {
    ok = document.execCommand('copy');
  } catch {
    ok = false;
  }
  document.body.removeChild(textarea);
  return ok;
}

export function safeId(prefix = 'lx') {
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;
}

export function parsePositiveNumber(raw) {
  if (raw === null || raw === undefined || String(raw).trim() === '') return null;
  const num = Number(raw);
  if (!Number.isFinite(num) || num <= 0) return null;
  return num;
}

export function parseNonNegativeNumber(raw) {
  if (raw === null || raw === undefined || String(raw).trim() === '') return null;
  const num = Number(raw);
  if (!Number.isFinite(num) || num < 0) return null;
  return num;
}

export function calcTypeLabel(calcType) {
  switch (calcType) {
    case 'molarity':
      return 'Molarity';
    case 'normality':
      return 'Normality';
    case 'mass':
      return 'Mass Conversion';
    case 'volume':
      return 'Volume Conversion';
    default:
      return 'Calculation';
  }
}

export function calcTypeRoute(calcType) {
  switch (calcType) {
    case 'molarity':
      return '#/molarity';
    case 'normality':
      return '#/normality';
    case 'mass':
      return '#/mass';
    case 'volume':
      return '#/volume';
    default:
      return '#/calculators';
  }
}
