/**
 * LaboraX runtime API configuration.
 * - Local development (localhost / 127.0.0.1 / Capacitor WebView): keeps apiBaseUrl empty ('')
 *   so local FastAPI (same origin) or the Android emulator URL (http://10.0.2.2:8000) is used.
 * - Production (Vercel static frontend & custom domains): uses the live Render HTTPS backend
 *   with NO trailing slash.
 * - Users can still override the URL inside Profile & Settings (saved locally per device).
 */
const _lxHost = typeof window !== 'undefined' && window.location ? window.location.hostname : '';
const _lxIsLocal =
  _lxHost === '' ||
  _lxHost === 'localhost' ||
  _lxHost === '127.0.0.1' ||
  _lxHost === '[::1]';

window.LABORAX_CONFIG = Object.freeze({
  apiBaseUrl: _lxIsLocal ? '' : 'https://laborax-api.onrender.com',
});
