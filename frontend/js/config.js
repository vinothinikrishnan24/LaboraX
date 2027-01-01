/**
 * LaboraX runtime API configuration.
 * - Local development (FastAPI serving frontend on same origin): keep apiBaseUrl empty ('').
 * - Production (Vercel static frontend -> Render HTTPS backend): set your Render origin
 *   with NO trailing slash, e.g. 'https://laborax-api.onrender.com'.
 * - Users can still override the URL inside Profile & Settings (saved locally per device).
 */
window.LABORAX_CONFIG = Object.freeze({
  apiBaseUrl: '',
});
