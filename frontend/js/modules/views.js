/**
 * LaboraX view templates — 12 offline-first laboratory screens using the shared CSS contract.
 * All dynamic text is escaped through escapeHtml() to prevent XSS.
 */

import { icon, brandLogoSvg } from './icons.js';
import {
  escapeHtml,
  formatRelativeTime,
  formatShortDate,
  formatDateTime,
  volumeUnitDisplay,
  massUnitDisplay,
  calcTypeLabel,
  calcTypeRoute,
} from './utils.js';
import {
  formatMassG,
  formatMassMg,
  formatMassUg,
  formatVolumeValue,
  formatConversionValue,
  formatFixedTrim,
  getNFactorHint,
  normalizeSteps,
} from './math.js';
import { getAllChemicals, getChemicalById, getChemicalCount } from './store.js';

const NAV_ITEMS = [
  { key: 'home', label: 'Home', mobileLabel: 'Home', route: '#/home', icon: 'home' },
  { key: 'calculators', label: 'Calculators', mobileLabel: 'Calculators', route: '#/calculators', icon: 'calculator' },
  { key: 'database', label: 'Chemical Database', mobileLabel: 'Database', route: '#/database', icon: 'database' },
  { key: 'history', label: 'History', mobileLabel: 'History', route: '#/history', icon: 'history' },
  { key: 'templates', label: 'Saved Templates', mobileLabel: 'Templates', route: '#/templates', icon: 'bookmark', desktopOnly: true },
  { key: 'ai', label: 'AI Assistant', mobileLabel: 'AI Lab', route: '#/ai', icon: 'sparkles', desktopOnly: true },
  { key: 'profile', label: 'Profile & Settings', mobileLabel: 'Profile', route: '#/profile', icon: 'user', mobileOnly: true },
];

export function getPageMeta(routeName, state, param) {
  const name = state.settings.researcherName || 'Lab Researcher';
  switch (routeName) {
    case 'home':
      return {
        title: `Welcome to your Research Lab.`,
        subtitle: `Hello, ${name} · Scientific workspace ready offline`,
        activeNav: 'home',
        backRoute: null,
      };
    case 'calculators':
      return {
        title: 'Calculators',
        subtitle: 'Precision solution preparation and SI unit conversions',
        activeNav: 'calculators',
        backRoute: null,
      };
    case 'molarity':
      return {
        title: 'Molarity Calculator',
        subtitle: 'Compute exact solute mass for target molarity (M)',
        activeNav: 'calculators',
        backRoute: '#/calculators',
      };
    case 'normality':
      return {
        title: 'Normality Calculator',
        subtitle: 'Equivalent weight and valence-aware titration prep',
        activeNav: 'calculators',
        backRoute: '#/calculators',
      };
    case 'mass':
      return {
        title: 'Mass Conversion',
        subtitle: 'Instant SI mass scaling across µg, mg, g, and kg',
        activeNav: 'calculators',
        backRoute: '#/calculators',
      };
    case 'volume':
      return {
        title: 'Liquid Volume Conversion',
        subtitle: 'Aqueous & solvent volume conversion across µL, mL, and L',
        activeNav: 'calculators',
        backRoute: '#/calculators',
      };
    case 'results':
      return {
        title: 'Calculation Results',
        subtitle: 'Verified step-by-step report and export options',
        activeNav: 'calculators',
        backRoute: state.activeResult ? calcTypeRoute(state.activeResult.calc_type) : '#/calculators',
      };
    case 'database':
      return {
        title: 'Chemical Database',
        subtitle: `${getChemicalCount()} reagents indexed with verified reference constants`,
        activeNav: 'database',
        backRoute: null,
      };
    case 'chemical': {
      const chem = getChemicalById(param);
      return {
        title: chem ? chem.name : 'Chemical Details',
        subtitle: chem ? `${chem.formula_display} · ${chem.category}` : 'Reagent reference sheet',
        activeNav: 'database',
        backRoute: '#/database',
      };
    }
    case 'history':
      return {
        title: 'Calculation History',
        subtitle: 'Review, reuse, edit notes, or clear past laboratory runs',
        activeNav: 'history',
        backRoute: null,
      };
    case 'templates':
      return {
        title: 'Saved Templates',
        subtitle: 'Reusable stock recipes and quick scientific reference scales',
        activeNav: 'templates',
        backRoute: null,
      };
    case 'ai':
      return {
        title: 'AI Lab Assistant',
        subtitle: 'Natural-language solver, n-factor safety, bench SOPs & formula MW estimator',
        activeNav: 'ai',
        backRoute: null,
      };
    case 'profile':
      return {
        title: 'Profile & Settings',
        subtitle: 'Workspace preferences, dark mode, offline status & API server',
        activeNav: 'profile',
        backRoute: null,
      };
    default:
      return {
        title: 'Welcome to your Research Lab.',
        subtitle: `Hello, ${name}`,
        activeNav: 'home',
        backRoute: null,
      };
  }
}

export function renderStatusBadge(connection) {
  if (connection && connection.dbConnected) {
    return `<span class="badge badge-verified">${icon('check-circle', { size: 13 })} DB Connected</span>`;
  }
  if (connection && connection.apiConnected) {
    return `<span class="badge badge-offline">${icon('wifi-off', { size: 13 })} API Online · Local DB</span>`;
  }
  return `<span class="badge badge-offline">${icon('wifi-off', { size: 13 })} Offline Ready</span>`;
}

export function renderAppShell(routeName, state, param) {
  const meta = getPageMeta(routeName, state, param);
  const initials = getInitials(state.settings.researcherName || 'LR');

  const desktopNavHtml = NAV_ITEMS.filter((i) => !i.mobileOnly)
    .map(
      (item) => `
      <a href="${item.route}" class="nav-item${meta.activeNav === item.key ? ' active' : ''}" data-nav="${item.key}" title="${escapeHtml(item.label)}">
        ${icon(item.icon, { size: 18 })}
        <span class="nav-item-label">${escapeHtml(item.label)}</span>
      </a>`
    )
    .join('');

  const mobileNavHtml = NAV_ITEMS.filter((i) => !i.desktopOnly)
    .map(
      (item) => `
      <a href="${item.route}" class="bottom-nav-item${meta.activeNav === item.key ? ' active' : ''}" data-nav="${item.key}">
        ${icon(item.icon, { size: 19 })}
        <span>${escapeHtml(item.mobileLabel)}</span>
      </a>`
    )
    .join('');

  const pageBody = renderPageContent(routeName, state, param);

  return `
    <aside class="sidebar" aria-label="Primary Navigation">
      <a href="#/home" class="sidebar-brand">
        <span class="brand-mark">${brandLogoSvg(22)}</span>
        <span class="brand-text">
          <span class="brand-title">LaboraX</span>
          <span class="brand-subtitle">Scientific Web Suite</span>
        </span>
      </a>

      <nav class="sidebar-nav">
        ${desktopNavHtml}
      </nav>

      <div class="sidebar-offline-card">
        <div class="card-header" style="margin-bottom: 6px;">
          <strong style="font-size: 0.86rem;">Offline Support</strong>
          <span class="badge badge-verified">Active</span>
        </div>
        <p style="font-size: 0.78rem; color: var(--text-secondary); margin: 0 0 8px;">
          ${getChemicalCount()} reagents &amp; all calculators available locally.
        </p>
        <p style="font-size: 0.74rem; color: var(--text-muted); margin: 0; font-style: italic;">
          Accurate Calculations. Smarter Research.
        </p>
      </div>
    </aside>

    <div class="main-area">
      <header class="topbar">
        <div class="topbar-left">
          ${
            meta.backRoute
              ? `<a href="${meta.backRoute}" class="back-btn" aria-label="Go back" title="Back">${icon('back', { size: 18 })}</a>`
              : `<a href="#/home" class="brand-mark mobile-only" aria-label="LaboraX Home" style="width:36px; height:36px;">${brandLogoSvg(18)}</a>`
          }
          <div class="topbar-title-group">
            <h1 class="page-title">${escapeHtml(meta.title)}</h1>
            <p class="page-subtitle">${escapeHtml(meta.subtitle)}</p>
          </div>
        </div>

        <div class="topbar-right">
          <div class="search-wrap" style="position: relative;">
            <label class="search-pill" aria-label="Search calculator or chemical">
              ${icon('search', { size: 16 })}
              <input
                type="search"
                id="global-search-input"
                placeholder="Search calculator or chemical…"
                autocomplete="off"
                aria-keyshortcuts="Control+k Meta+k"
              />
              <kbd class="kbd-hint" aria-hidden="true">Ctrl K</kbd>
            </label>
            <div id="global-search-dropdown" class="search-dropdown" hidden></div>
          </div>

          <a href="#/ai" class="btn-icon is-bordered mobile-only" aria-label="Open AI Lab Assistant" title="AI Lab Assistant">
            ${icon('sparkles', { size: 17 })}
          </a>

          <a href="#/profile" class="profile-chip" aria-label="Open Profile & Settings">
            <span class="profile-avatar" aria-hidden="true">${escapeHtml(initials)}</span>
            <span class="profile-info">
              <span class="profile-name">${escapeHtml(state.settings.researcherName || 'Lab Researcher')}</span>
              <span class="profile-role">${escapeHtml(state.settings.researcherRole || 'Research Lab Workspace')}</span>
            </span>
          </a>
        </div>
      </header>

      <main class="content-container view-enter" id="page-content" tabindex="-1">
        ${pageBody}
      </main>
    </div>

    <nav class="bottom-nav" aria-label="Mobile Navigation">
      ${mobileNavHtml}
    </nav>
  `;
}

function getInitials(name) {
  const parts = String(name || 'LR')
    .trim()
    .split(/\s+/)
    .filter(Boolean);
  if (!parts.length) return 'LR';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export function renderPageContent(routeName, state, param) {
  switch (routeName) {
    case 'home':
      return renderHomeView(state);
    case 'calculators':
      return renderCalculatorsView(state);
    case 'molarity':
      return renderMolarityView(state);
    case 'normality':
      return renderNormalityView(state);
    case 'mass':
      return renderMassView(state);
    case 'volume':
      return renderVolumeView(state);
    case 'results':
      return renderResultsView(state);
    case 'database':
      return renderDatabaseView(state);
    case 'chemical':
      return renderChemicalDetailView(state, param);
    case 'history':
      return renderHistoryView(state);
    case 'templates':
      return renderTemplatesView(state);
    case 'ai':
      return renderAiView(state);
    case 'profile':
      return renderProfileView(state);
    default:
      return renderHomeView(state);
  }
}

/* =========================================================================
   1. HOME
   ========================================================================= */
function renderHomeView(state) {
  const chemicals = getAllChemicals();
  const favorites = chemicals.filter((c) => c.is_favorite).slice(0, 4);
  const displayFavs = favorites.length ? favorites : chemicals.slice(0, 2);
  const recentCalcs = state.recentCalculators.slice(0, 3);
  const savedTemplates = state.templates.slice(0, 2);

  return `
    <section class="card card-soft home-search-card" style="margin-bottom: 18px;">
      <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; margin-bottom:10px;">
        <div>
          <strong style="font-size:1rem; display:block;">Quick Bench Search</strong>
          <span style="font-size:0.86rem; color:var(--text-secondary);">Jump straight to any calculator, reagent formula, or CAS number.</span>
        </div>
        ${renderStatusBadge(state.connection)}
      </div>
      <div style="position:relative;">
        <label class="search-pill" style="width:100%; max-width:none;">
          ${icon('search', { size: 17 })}
          <input type="search" id="home-search-input" placeholder="Try &quot;NaCl&quot;, &quot;87-51-4&quot;, &quot;Molarity&quot;, or &quot;H2SO4&quot;…" autocomplete="off" />
        </label>
        <div id="home-search-dropdown" class="search-dropdown" hidden></div>
      </div>
    </section>

    <section class="ai-prompt-card" aria-label="LaboraX AI Lab Assistant">
      <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px;">
        <strong style="display:inline-flex; align-items:center; gap:7px; font-size:0.98rem;">
          ${icon('sparkles', { size: 17 })} Ask LaboraX AI
        </strong>
        ${renderAiStatusBadge(state.aiStatus)}
      </div>
      <form id="home-ai-form" class="ai-prompt-form" novalidate>
        <input class="input ai-prompt-input" id="home-ai-input" type="text" maxlength="1000" placeholder="e.g., Make 250 mL of 0.1 M NaCl or Prepare 500 mL 0.5 N H2SO4" />
        <div class="ai-prompt-actions">
          <button type="submit" class="btn btn-primary">${icon('sparkles', { size: 15 })} Solve</button>
          <a href="#/ai" class="btn btn-outline">Open AI Lab</a>
        </div>
      </form>
      <div class="ai-chip-row">
        <button type="button" class="ai-chip" data-action="home-ai-chip" data-query="Make 250 mL of 0.1 M NaCl">Make 250 mL of 0.1 M NaCl</button>
        <button type="button" class="ai-chip" data-action="home-ai-chip" data-query="Prepare 500 mL 0.5 N H2SO4">Prepare 500 mL 0.5 N H₂SO₄</button>
        <button type="button" class="ai-chip" data-action="home-ai-chip" data-query="Difference between molarity and normality?">Molarity vs Normality?</button>
      </div>
    </section>

    <div class="section-header">
      <h2 class="section-title">Quick Calculators</h2>
      <a href="#/calculators" class="section-link">All tools ${icon('chevron-right', { size: 14 })}</a>
    </div>

    <div class="grid-4" style="margin-bottom: 24px;">
      <div class="calc-card">
        <div class="calc-icon-tile">${icon('scale', { size: 22 })}</div>
        <h3>Mass Conversion</h3>
        <p>Convert between µg, mg, g, and kg instantaneously offline.</p>
        <a href="#/mass" class="btn btn-soft btn-block">Start Calculator ${icon('arrow-right', { size: 15 })}</a>
      </div>

      <div class="calc-card">
        <div class="calc-icon-tile">${icon('droplet', { size: 22 })}</div>
        <h3>Volume Conversion</h3>
        <p>Accurate aqueous &amp; solvent conversion for µL, mL, and L.</p>
        <a href="#/volume" class="btn btn-soft btn-block">Start Calculator ${icon('arrow-right', { size: 15 })}</a>
      </div>

      <div class="calc-card">
        <div class="calc-icon-tile">${icon('flask', { size: 22 })}</div>
        <h3>Molarity Calculator</h3>
        <p>Weigh exact solute mass for target molar concentration (M).</p>
        <a href="#/molarity" class="btn btn-primary btn-block">Start Calculator ${icon('arrow-right', { size: 15 })}</a>
      </div>

      <div class="calc-card">
        <div class="calc-icon-tile">${icon('sigma', { size: 22 })}</div>
        <h3>Normality Calculator</h3>
        <p>Calculate Eq. Wt. and mass with reaction-specific n-factor.</p>
        <a href="#/normality" class="btn btn-primary btn-block">Start Calculator ${icon('arrow-right', { size: 15 })}</a>
      </div>
    </div>

    <div class="grid-2" style="margin-bottom: 24px;">
      <section class="card">
        <div class="section-header" style="margin-bottom: 12px;">
          <h2 class="section-title">Recently Used Calculators</h2>
          <a href="#/history" class="section-link">History ${icon('chevron-right', { size: 14 })}</a>
        </div>
        <div class="recent-grid">
          ${recentCalcs
            .map(
              (item) => `
            <a href="${escapeHtml(item.route)}" class="list-row">
              <span class="calc-icon-tile" style="width:38px; height:38px; border-radius:10px; flex-shrink:0;">
                ${icon(item.id === 'mass' ? 'scale' : item.id === 'volume' ? 'droplet' : item.id === 'normality' ? 'sigma' : 'flask', { size: 18 })}
              </span>
              <span style="flex:1; min-width:0;">
                <strong style="display:block; font-size:0.92rem;">${escapeHtml(item.label)}</strong>
                <span style="font-size:0.8rem; color:var(--text-muted);">${escapeHtml(item.subtitle)} · ${escapeHtml(formatRelativeTime(item.lastUsedAt))}</span>
              </span>
              ${icon('chevron-right', { size: 16 })}
            </a>`
            )
            .join('')}
        </div>
      </section>

      <section class="card">
        <div class="section-header" style="margin-bottom: 12px;">
          <h2 class="section-title">Saved Calculations</h2>
          <a href="#/templates" class="section-link">See saved ${icon('chevron-right', { size: 14 })}</a>
        </div>
        ${
          savedTemplates.length
            ? `<div class="list-stack">
                ${savedTemplates
                  .map(
                    (tpl) => `
                  <div class="list-row">
                    <span class="calc-icon-tile" style="width:38px; height:38px; border-radius:10px; flex-shrink:0;">
                      ${icon('bookmark', { size: 17 })}
                    </span>
                    <div style="flex:1; min-width:0;">
                      <strong style="display:block; font-size:0.92rem;">${escapeHtml(tpl.name)}</strong>
                      <span style="font-size:0.8rem; color:var(--text-muted);">${escapeHtml(tpl.summary_text)}</span>
                    </div>
                    <button type="button" class="btn btn-soft btn-sm" data-action="load-template" data-id="${escapeHtml(tpl.id)}">Load</button>
                  </div>`
                  )
                  .join('')}
              </div>`
            : `<div class="empty-state" style="padding:18px 8px;">No saved templates yet. Save any calculation to reuse it with one tap.</div>`
        }
        <div style="margin-top: 12px;">
          <a href="#/templates" class="btn btn-outline btn-sm btn-block">View all saved templates (${state.templates.length})</a>
        </div>
      </section>
    </div>

    <div class="grid-2">
      <section class="card">
        <div class="section-header" style="margin-bottom: 12px;">
          <h2 class="section-title">Frequently Used Chemicals</h2>
          <a href="#/database" class="section-link">Browse all (${chemicals.length}) ${icon('chevron-right', { size: 14 })}</a>
        </div>
        <div class="list-stack">
          ${displayFavs
            .map(
              (chem) => `
            <a href="#/chemical/${escapeHtml(chem.id)}" class="list-row">
              <div style="flex:1; min-width:0;">
                <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                  <strong style="font-size:0.94rem;">${escapeHtml(chem.name)}</strong>
                  ${chem.is_verified ? `<span class="badge badge-verified">Verified</span>` : `<span class="badge badge-muted">Custom</span>`}
                </div>
                <span class="mono" style="font-size:0.82rem; color:var(--text-secondary);">
                  ${escapeHtml(chem.formula_display)} · MW ${escapeHtml(formatFixedTrim(chem.molecular_weight, 2))} g/mol${chem.cas_number ? ` · CAS ${escapeHtml(chem.cas_number)}` : ''}
                </span>
              </div>
              ${icon('chevron-right', { size: 16 })}
            </a>`
            )
            .join('')}
        </div>
      </section>

      <section class="card">
        <div class="section-header" style="margin-bottom: 12px;">
          <h2 class="section-title">Quick Access to Research Tools</h2>
        </div>
        <div class="list-stack">
          <a href="#/templates" class="list-row">
            <span class="calc-icon-tile" style="width:40px; height:40px; border-radius:10px;">${icon('book', { size: 18 })}</span>
            <span style="flex:1;">
              <strong style="display:block; font-size:0.94rem;">Unit Reference</strong>
              <span style="font-size:0.82rem; color:var(--text-muted);">Mass, Volume &amp; Molarity conversion scales</span>
            </span>
            ${icon('chevron-right', { size: 16 })}
          </a>
          <a href="#/history" class="list-row">
            <span class="calc-icon-tile" style="width:40px; height:40px; border-radius:10px;">${icon('history', { size: 18 })}</span>
            <span style="flex:1;">
              <strong style="display:block; font-size:0.94rem;">Lab Logbook</strong>
              <span style="font-size:0.82rem; color:var(--text-muted);">${state.history.length} recorded calculations ready to review or reuse</span>
            </span>
            ${icon('chevron-right', { size: 16 })}
          </a>
        </div>
      </section>
    </div>
  `;
}

/* =========================================================================
   2. CALCULATORS HUB
   ========================================================================= */
function renderCalculatorsView(state) {
  return `
    <div class="section-header">
      <h2 class="section-title">Solution Preparation</h2>
      <span class="badge badge-muted">Stoichiometry</span>
    </div>
    <div class="grid-2" style="margin-bottom: 24px;">
      <div class="calc-card">
        <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:10px;">
          <div class="calc-icon-tile">${icon('flask', { size: 22 })}</div>
          <span class="badge badge-accent">${icon('star-filled', { size: 12 })} Favorite</span>
        </div>
        <h3>Molarity Calculator</h3>
        <p>Determine exact solute mass in g, mg, and µg from molecular weight, desired molarity (M), and final solution volume.</p>
        <div class="formula-box" style="margin: 8px 0 12px;">m (g) = M × V (L) × MW</div>
        <a href="#/molarity" class="btn btn-primary btn-block">Open Molarity Calculator ${icon('arrow-right', { size: 15 })}</a>
      </div>

      <div class="calc-card">
        <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:10px;">
          <div class="calc-icon-tile">${icon('sigma', { size: 22 })}</div>
          <span class="badge badge-muted">n-factor aware</span>
        </div>
        <h3>Normality Calculator</h3>
        <p>Prepare acid, base, and redox titration standards with explicit reaction valence (n-factor) and equivalent weight derivation.</p>
        <div class="formula-box" style="margin: 8px 0 12px;">Eq. Wt. = MW / n · m = N × V (L) × Eq. Wt.</div>
        <a href="#/normality" class="btn btn-primary btn-block">Open Normality Calculator ${icon('arrow-right', { size: 15 })}</a>
      </div>
    </div>

    <div class="section-header">
      <h2 class="section-title">Unit Conversions</h2>
      <span class="badge badge-offline">100% Offline</span>
    </div>
    <div class="grid-2" style="margin-bottom: 24px;">
      <div class="calc-card">
        <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:10px;">
          <div class="calc-icon-tile">${icon('scale', { size: 22 })}</div>
          <span class="badge badge-offline">Offline</span>
        </div>
        <h3>Mass Conversion</h3>
        <p>Convert laboratory balance readings simultaneously across micrograms (µg), milligrams (mg), grams (g), and kilograms (kg).</p>
        <a href="#/mass" class="btn btn-soft btn-block">Convert Mass ${icon('arrow-right', { size: 15 })}</a>
      </div>

      <div class="calc-card">
        <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:10px;">
          <div class="calc-icon-tile">${icon('droplet', { size: 22 })}</div>
          <span class="badge badge-liquid">Liquid</span>
        </div>
        <h3>Liquid Volume Conversion</h3>
        <p>Convert micropipette and volumetric flask volumes accurately across microliters (µL), milliliters (mL), and liters (L).</p>
        <a href="#/volume" class="btn btn-soft btn-block">Convert Volume ${icon('arrow-right', { size: 15 })}</a>
      </div>
    </div>

    <section class="card card-soft">
      <div class="card-header">
        <div>
          <h2 class="card-title">Scientific Formula Reference</h2>
          <p style="font-size:0.86rem; color:var(--text-secondary); margin:4px 0 0;">Quick bench equations verified against SI &amp; IUPAC conventions.</p>
        </div>
        <a href="#/templates" class="btn btn-outline btn-sm">${icon('bookmark', { size: 15 })} Open Saved Templates (${state.templates.length})</a>
      </div>
      <div class="grid-3" style="margin-top: 12px;">
        <div class="formula-box"><strong>Molarity</strong><br />M = moles / V (L)<br />m (g) = M × V (L) × MW</div>
        <div class="formula-box"><strong>Normality</strong><br />Eq. Wt. = MW / n-factor<br />m (g) = N × V (L) × Eq. Wt.</div>
        <div class="formula-box"><strong>SI Prefixes</strong><br />1 g = 1,000 mg = 10⁶ µg<br />1 L = 1,000 mL = 10⁶ µL</div>
      </div>
    </section>
  `;
}

/* =========================================================================
   3. MOLARITY CALCULATOR
   ========================================================================= */
function renderMolarityView(state) {
  const d = state.drafts.molarity;
  const r = state.inlineResults.molarity;

  return `
    <div class="split-layout">
      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Chemical Input</h2>
            <p style="font-size:0.84rem; color:var(--text-secondary); margin:2px 0 0;">Pick a verified reagent or enter custom molecular constants.</p>
          </div>
          <button type="button" class="btn btn-soft btn-sm" data-action="open-chem-picker" data-target="molarity">
            ${icon('database', { size: 15 })} Search Chemical Database
          </button>
        </div>

        ${
          d.override_note
            ? `<div class="callout callout-warning" style="margin-bottom:14px;">${icon('warning', { size: 16 })} <span>${escapeHtml(d.override_note)}</span></div>`
            : ''
        }

        <form id="molarity-form" novalidate>
          <div class="form-row-2">
            <div class="form-group">
              <label class="form-label" for="mol-name">Chemical Name</label>
              <input class="input" id="mol-name" name="chemical_name" type="text" value="${escapeHtml(d.chemical_name)}" placeholder="e.g., Sodium Chloride" required />
            </div>
            <div class="form-group">
              <label class="form-label" for="mol-formula">Molecular Formula</label>
              <input class="input mono" id="mol-formula" name="molecular_formula" type="text" value="${escapeHtml(d.molecular_formula)}" placeholder="e.g., NaCl" />
            </div>
          </div>

          <div class="form-group">
            <label class="form-label" for="mol-mw">Molecular Weight (g/mol)</label>
            <input class="input mono" id="mol-mw" name="molecular_weight" type="number" step="any" min="0.0001" value="${escapeHtml(d.molecular_weight)}" placeholder="58.44" required />
            <span class="input-hint">Verify anhydrous vs. hydrated salt weight before weighing.</span>
          </div>

          <div class="section-header" style="margin: 18px 0 10px;">
            <h3 class="card-title" style="font-size:0.98rem;">Solution Preparation</h3>
          </div>

          <div class="form-row-3">
            <div class="form-group">
              <label class="form-label" for="mol-conc">Molarity (M)</label>
              <input class="input mono" id="mol-conc" name="molarity" type="number" step="any" min="0.000001" value="${escapeHtml(d.molarity)}" placeholder="0.1" required />
            </div>
            <div class="form-group">
              <label class="form-label" for="mol-vol">Final Volume</label>
              <input class="input mono" id="mol-vol" name="volume" type="number" step="any" min="0.000001" value="${escapeHtml(d.volume)}" placeholder="500" required />
            </div>
            <div class="form-group">
              <label class="form-label" for="mol-unit">Volume Unit</label>
              <select class="select" id="mol-unit" name="volume_unit">
                <option value="uL"${d.volume_unit === 'uL' ? ' selected' : ''}>µL (microliters)</option>
                <option value="mL"${d.volume_unit === 'mL' ? ' selected' : ''}>mL (milliliters)</option>
                <option value="L"${d.volume_unit === 'L' ? ' selected' : ''}>L (liters)</option>
              </select>
            </div>
          </div>

          <div class="formula-box" style="margin: 6px 0 16px;">
            Mass (g) = Molarity (M) × Volume (L) × Molecular Weight (g/mol)
          </div>

          <div id="molarity-error" class="callout callout-warning" style="margin-bottom:14px; display:none;"></div>

          <div class="btn-row">
            <button type="submit" class="btn btn-primary">${icon('calculator', { size: 16 })} Calculate Mass</button>
            <button type="button" class="btn btn-outline" data-action="reset-calc" data-calc="molarity">${icon('refresh', { size: 15 })} Reset</button>
          </div>
        </form>
      </section>

      <aside id="molarity-result-panel">
        ${r ? renderInlineSolutionResult(r, 'molarity') : renderResultPlaceholder('Enter solute parameters and select Calculate Mass.')}
      </aside>
    </div>

    <section class="card" style="margin-top: 20px;" id="molarity-steps-panel">
      ${r ? renderStepsBlock(r) : `<div class="empty-state">Step-by-step derivation will appear here after calculation.</div>`}
    </section>
  `;
}

/* =========================================================================
   4. NORMALITY CALCULATOR
   ========================================================================= */
function renderNormalityView(state) {
  const d = state.drafts.normality;
  const r = state.inlineResults.normality;
  const hint = getNFactorHint(d.chemical_name, d.molecular_formula, d.n_factor);

  return `
    <div class="callout callout-warning" style="margin-bottom: 18px;">
      ${icon('warning', { size: 18 })}
      <div>
        <strong>Verify n-factor stoichiometry carefully.</strong>
        The same reagent can have different n-factors across acid–base neutralization, precipitation, or redox reactions. Always confirm for your specific protocol.
      </div>
    </div>

    <div class="split-layout">
      <section class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">Reagent &amp; Equivalence Parameters</h2>
            <p style="font-size:0.84rem; color:var(--text-secondary); margin:2px 0 0;">Specify molecular weight and reaction valence (n-factor).</p>
          </div>
          <button type="button" class="btn btn-soft btn-sm" data-action="open-chem-picker" data-target="normality">
            ${icon('database', { size: 15 })} Pick Reagent
          </button>
        </div>

        ${
          d.override_note
            ? `<div class="callout callout-warning" style="margin-bottom:14px;">${icon('warning', { size: 16 })} <span>${escapeHtml(d.override_note)}</span></div>`
            : ''
        }

        <form id="normality-form" novalidate>
          <div class="form-row-2">
            <div class="form-group">
              <label class="form-label" for="norm-name">Chemical Name</label>
              <input class="input" id="norm-name" name="chemical_name" type="text" value="${escapeHtml(d.chemical_name)}" placeholder="e.g., Sulfuric Acid" required />
            </div>
            <div class="form-group">
              <label class="form-label" for="norm-formula">Molecular Formula</label>
              <input class="input mono" id="norm-formula" name="molecular_formula" type="text" value="${escapeHtml(d.molecular_formula)}" placeholder="e.g., H₂SO₄" />
            </div>
          </div>

          <div class="form-row-2">
            <div class="form-group">
              <label class="form-label" for="norm-mw">Molecular Weight (g/mol)</label>
              <input class="input mono" id="norm-mw" name="molecular_weight" type="number" step="any" min="0.0001" value="${escapeHtml(d.molecular_weight)}" required />
            </div>
            <div class="form-group">
              <label class="form-label" for="norm-conc">Target Normality (N)</label>
              <input class="input mono" id="norm-conc" name="normality" type="number" step="any" min="0.000001" value="${escapeHtml(d.normality)}" required />
            </div>
          </div>

          <div class="form-group">
            <label class="form-label" for="norm-nfactor">Reaction n-factor (equivalents / mole)</label>
            <input class="input input-amber mono" id="norm-nfactor" name="n_factor" type="number" step="any" min="0.0001" value="${escapeHtml(d.n_factor)}" required />
            <span class="input-hint" id="norm-nfactor-hint">${escapeHtml(hint)}</span>
          </div>

          <div class="form-row-2">
            <div class="form-group">
              <label class="form-label" for="norm-vol">Final Volume</label>
              <input class="input mono" id="norm-vol" name="volume" type="number" step="any" min="0.000001" value="${escapeHtml(d.volume)}" required />
            </div>
            <div class="form-group">
              <label class="form-label" for="norm-unit">Volume Unit</label>
              <select class="select" id="norm-unit" name="volume_unit">
                <option value="uL"${d.volume_unit === 'uL' ? ' selected' : ''}>µL (microliters)</option>
                <option value="mL"${d.volume_unit === 'mL' ? ' selected' : ''}>mL (milliliters)</option>
                <option value="L"${d.volume_unit === 'L' ? ' selected' : ''}>L (liters)</option>
              </select>
            </div>
          </div>

          <div class="formula-box" style="margin: 6px 0 16px;">
            Eq. Wt. = MW / n-factor &nbsp;|&nbsp; Mass (g) = Normality (N) × Volume (L) × Eq. Wt.
          </div>

          <div id="normality-error" class="callout callout-warning" style="margin-bottom:14px; display:none;"></div>

          <div class="btn-row">
            <button type="submit" class="btn btn-primary">${icon('sigma', { size: 16 })} Calculate Normality Mass</button>
            <button type="button" class="btn btn-outline" data-action="reset-calc" data-calc="normality">${icon('refresh', { size: 15 })} Reset</button>
          </div>
          <div class="ai-inline-bar">
            <button type="button" class="btn-ai" data-action="ai-explain-normality">
              ${icon('sparkles', { size: 15 })} AI Explain n-Factor &amp; Safety
            </button>
          </div>
        </form>
      </section>

      <aside id="normality-result-panel">
        ${r ? renderInlineSolutionResult(r, 'normality') : renderResultPlaceholder('Enter reagent parameters and n-factor to compute equivalent mass.')}
      </aside>
    </div>

    <section class="card" style="margin-top: 20px;" id="normality-steps-panel">
      ${r ? renderStepsBlock(r) : `<div class="empty-state">Formulas applied and step-by-step derivation will appear here.</div>`}
    </section>
  `;
}

function renderInlineSolutionResult(r, calcType) {
  const isNorm = calcType === 'normality';
  return `
    <div class="result-panel">
      <div class="card-header" style="margin-bottom: 12px;">
        <div>
          <span class="badge badge-verified" style="margin-bottom:6px;">${icon('check-circle', { size: 12 })} ${r.source === 'api' ? 'Verified · API' : 'Verified · Offline'}</span>
          <h3 class="card-title">Required Chemical Mass</h3>
        </div>
        ${isNorm ? `<span class="badge badge-accent mono">Eq. Wt. ${escapeHtml(formatFixedTrim(r.equivalent_weight, 2))} g/eq</span>` : ''}
      </div>

      <div class="result-hero" style="margin-bottom: 14px;">
        <div style="font-size:0.82rem; opacity:0.88;">${escapeHtml(r.chemical_name)}${r.molecular_formula ? ` (${escapeHtml(r.molecular_formula)})` : ''}</div>
        <div class="result-value mono" style="font-size:2.1rem; font-weight:700; margin:6px 0 4px;">${escapeHtml(formatMassG(r.mass_g))} g</div>
        <div style="font-size:0.86rem; opacity:0.9;">
          ${
            isNorm
              ? `${escapeHtml(formatFixedTrim(r.normality, 6))} N (n=${escapeHtml(formatFixedTrim(r.n_factor, 4))}) · ${escapeHtml(formatVolumeValue(r.volume_ml, 'mL'))} mL`
              : `${escapeHtml(formatFixedTrim(r.molarity, 6))} M · ${escapeHtml(formatVolumeValue(r.volume_ml, 'mL'))} mL`
          }
        </div>
      </div>

      <div class="grid-2" style="gap: 10px; margin-bottom: 14px;">
        <div class="result-tile">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="font-size:0.78rem; color:var(--text-muted);">Milligrams</span>
            <span class="result-unit-pill">mg</span>
          </div>
          <div class="result-value mono" style="font-size:1.15rem; margin-top:4px;">${escapeHtml(formatMassMg(r.mass_mg))}</div>
        </div>
        <div class="result-tile">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="font-size:0.78rem; color:var(--text-muted);">Micrograms</span>
            <span class="result-unit-pill">µg</span>
          </div>
          <div class="result-value mono" style="font-size:1.15rem; margin-top:4px;">${escapeHtml(formatMassUg(r.mass_ug))}</div>
        </div>
        <div class="result-tile">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="font-size:0.78rem; color:var(--text-muted);">Volume (mL)</span>
            <span class="result-unit-pill">mL</span>
          </div>
          <div class="result-value mono" style="font-size:1.15rem; margin-top:4px;">${escapeHtml(formatVolumeValue(r.volume_ml, 'mL'))}</div>
        </div>
        <div class="result-tile">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <span style="font-size:0.78rem; color:var(--text-muted);">Volume (L)</span>
            <span class="result-unit-pill">L</span>
          </div>
          <div class="result-value mono" style="font-size:1.15rem; margin-top:4px;">${escapeHtml(formatVolumeValue(r.volume_l, 'L'))}</div>
        </div>
      </div>

      <div class="btn-row" style="flex-wrap:wrap;">
        <button type="button" class="btn btn-primary btn-sm" data-action="view-full-report" data-calc="${calcType}">${icon('eye', { size: 15 })} Full Report</button>
        <button type="button" class="btn btn-soft btn-sm" data-action="copy-result" data-calc="${calcType}">${icon('copy', { size: 15 })} Copy Result</button>
        <button type="button" class="btn btn-outline btn-sm" data-action="save-result" data-calc="${calcType}">${icon('bookmark', { size: 15 })} Save Calculation</button>
        <button type="button" class="btn btn-outline btn-sm" data-action="export-pdf" data-calc="${calcType}">${icon('pdf', { size: 15 })} Export PDF</button>
      </div>
    </div>
  `;
}

function renderStepsBlock(result) {
  const steps = normalizeSteps(result.steps);
  return `
    <div class="card-header" style="margin-bottom: 12px;">
      <h2 class="card-title">${result.calc_type === 'normality' ? 'Formulas Applied & Step-by-Step Calculation' : 'Step-by-Step Scientific Calculation'}</h2>
      <span class="badge badge-muted">${steps.length} steps</span>
    </div>
    ${result.formula_used ? `<div class="formula-box" style="margin-bottom: 14px;">${escapeHtml(result.formula_used)}</div>` : ''}
    <ol class="steps-list">
      ${steps
        .map(
          (s) => `
        <li class="step-item">
          <span class="step-num">${escapeHtml(s.step)}</span>
          <div class="step-body">
            <div class="step-title">${escapeHtml(s.title)}</div>
            <div class="step-formula">${escapeHtml(s.expression)}</div>
          </div>
        </li>`
        )
        .join('')}
    </ol>
  `;
}

function renderResultPlaceholder(message) {
  return `
    <div class="card empty-state">
      ${icon('calculator', { size: 28 })}
      <p style="margin-top:8px;">${escapeHtml(message)}</p>
    </div>
  `;
}

/* =========================================================================
   5. MASS CONVERSION
   ========================================================================= */
function renderMassView(state) {
  const d = state.drafts.mass;
  const r = state.inlineResults.mass;

  const tiles = r
    ? [
        { unit: 'ug', label: 'Micrograms', pill: 'µg', value: formatConversionValue(r.ug) },
        { unit: 'mg', label: 'Milligrams', pill: 'mg', value: formatConversionValue(r.mg) },
        { unit: 'g', label: 'Grams (SI)', pill: 'g', value: formatConversionValue(r.g) },
        { unit: 'kg', label: 'Kilograms', pill: 'kg', value: formatConversionValue(r.kg) },
      ]
    : [];

  return `
    <section class="card" style="margin-bottom: 20px;">
      <div class="card-header">
        <div>
          <h2 class="card-title">Mass Unit Converter</h2>
          <p style="font-size:0.86rem; color:var(--text-secondary); margin:2px 0 0;">Enter any non-negative balance value to convert across all four SI scales simultaneously.</p>
        </div>
        <span class="badge badge-offline">${icon('wifi-off', { size: 13 })} Offline</span>
      </div>

      <form id="mass-form" novalidate style="margin-top:12px;">
        <div class="form-row-2">
          <div class="form-group">
            <label class="form-label" for="mass-value">Numeric Value</label>
            <input class="input mono" id="mass-value" name="value" type="number" step="any" min="0" value="${escapeHtml(d.value)}" placeholder="250" required />
          </div>
          <div class="form-group">
            <label class="form-label" for="mass-unit">Input Unit</label>
            <select class="select" id="mass-unit" name="unit">
              <option value="ug"${d.unit === 'ug' ? ' selected' : ''}>Micrograms (µg)</option>
              <option value="mg"${d.unit === 'mg' ? ' selected' : ''}>Milligrams (mg)</option>
              <option value="g"${d.unit === 'g' ? ' selected' : ''}>Grams (g)</option>
              <option value="kg"${d.unit === 'kg' ? ' selected' : ''}>Kilograms (kg)</option>
            </select>
          </div>
        </div>

        <div id="mass-error" class="callout callout-warning" style="margin-bottom:14px; display:none;"></div>

        <div class="btn-row">
          <button type="submit" class="btn btn-primary">${icon('scale', { size: 16 })} Convert Mass</button>
          <button type="button" class="btn btn-outline" data-action="reset-calc" data-calc="mass">${icon('refresh', { size: 15 })} Reset</button>
        </div>
      </form>
    </section>

    <section class="card" id="mass-result-panel" style="margin-bottom: 20px;">
      ${
        r
          ? `<div class="card-header" style="margin-bottom:12px;">
               <h3 class="card-title">Converted Equivalents</h3>
               <span class="badge badge-verified">Input: ${escapeHtml(formatConversionValue(r.input_value))} ${escapeHtml(massUnitDisplay(r.input_unit))}</span>
             </div>
             <div class="grid-4" style="margin-bottom: 16px;">
               ${tiles
                 .map(
                   (t) => `
                 <div class="result-tile${r.input_unit === t.unit ? ' active' : ''}">
                   <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                     <span style="font-size:0.82rem; color:var(--text-secondary);">${escapeHtml(t.label)}</span>
                     <span class="result-unit-pill">${escapeHtml(t.pill)}</span>
                   </div>
                   <div class="result-value mono" style="font-size:1.35rem; font-weight:700;">${escapeHtml(t.value)}</div>
                 </div>`
                 )
                 .join('')}
             </div>
             <div class="btn-row">
               <button type="button" class="btn btn-soft btn-sm" data-action="copy-result" data-calc="mass">${icon('copy', { size: 15 })} Copy Results</button>
               <button type="button" class="btn btn-outline btn-sm" data-action="save-result" data-calc="mass">${icon('bookmark', { size: 15 })} Save Calculation</button>
               <button type="button" class="btn btn-outline btn-sm" data-action="view-full-report" data-calc="mass">${icon('eye', { size: 15 })} Full Report</button>
             </div>`
          : renderResultPlaceholder('Enter a mass value and select Convert Mass.')
      }
    </section>

    <section class="card" id="mass-steps-panel">
      ${r ? renderStepsBlock(r) : ''}
    </section>
  `;
}

/* =========================================================================
   6. LIQUID VOLUME CONVERSION
   ========================================================================= */
function renderVolumeView(state) {
  const d = state.drafts.volume;
  const r = state.inlineResults.volume;

  const tiles = r
    ? [
        { unit: 'uL', label: 'Microliters', pill: 'µL', value: formatConversionValue(r.uL) },
        { unit: 'mL', label: 'Milliliters', pill: 'mL', value: formatConversionValue(r.mL) },
        { unit: 'L', label: 'Liters (SI)', pill: 'L', value: formatConversionValue(r.L) },
      ]
    : [];

  return `
    <div class="callout callout-info" style="margin-bottom: 18px;">
      ${icon('info', { size: 18 })}
      <div>
        <strong>Aqueous &amp; Solvent Volume Note:</strong>
        Exact metric volume conversions apply strictly to liquid volume units (1 L = 1,000 mL = 1,000,000 µL). Do not convert volume to mass without multiplying by solution density at operating temperature.
      </div>
    </div>

    <section class="card" style="margin-bottom: 20px;">
      <div class="card-header">
        <div>
          <h2 class="card-title">Liquid Volume Converter</h2>
          <p style="font-size:0.86rem; color:var(--text-secondary); margin:2px 0 0;">Precision pipette &amp; volumetric flask unit scaling.</p>
        </div>
        <span class="badge badge-liquid">${icon('droplet', { size: 13 })} Liquid</span>
      </div>

      <form id="volume-form" novalidate style="margin-top:12px;">
        <div class="form-row-2">
          <div class="form-group">
            <label class="form-label" for="vol-value">Numeric Value</label>
            <input class="input mono" id="vol-value" name="value" type="number" step="any" min="0" value="${escapeHtml(d.value)}" placeholder="50" required />
          </div>
          <div class="form-group">
            <label class="form-label" for="vol-unit">Input Unit</label>
            <select class="select" id="vol-unit" name="unit">
              <option value="uL"${d.unit === 'uL' ? ' selected' : ''}>Microliters (µL)</option>
              <option value="mL"${d.unit === 'mL' ? ' selected' : ''}>Milliliters (mL)</option>
              <option value="L"${d.unit === 'L' ? ' selected' : ''}>Liters (L)</option>
            </select>
          </div>
        </div>

        <div id="volume-error" class="callout callout-warning" style="margin-bottom:14px; display:none;"></div>

        <div class="btn-row">
          <button type="submit" class="btn btn-primary">${icon('droplet', { size: 16 })} Convert Volume</button>
          <button type="button" class="btn btn-outline" data-action="reset-calc" data-calc="volume">${icon('refresh', { size: 15 })} Reset</button>
        </div>
      </form>
    </section>

    <section class="card" id="volume-result-panel" style="margin-bottom: 20px;">
      ${
        r
          ? `<div class="card-header" style="margin-bottom:12px;">
               <h3 class="card-title">Converted Equivalents</h3>
               <span class="badge badge-verified">Input: ${escapeHtml(formatConversionValue(r.input_value))} ${escapeHtml(volumeUnitDisplay(r.input_unit))}</span>
             </div>
             <div class="grid-3" style="margin-bottom: 16px;">
               ${tiles
                 .map(
                   (t) => `
                 <div class="result-tile${r.input_unit === t.unit ? ' active' : ''}">
                   <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                     <span style="font-size:0.82rem; color:var(--text-secondary);">${escapeHtml(t.label)}</span>
                     <span class="result-unit-pill">${escapeHtml(t.pill)}</span>
                   </div>
                   <div class="result-value mono" style="font-size:1.45rem; font-weight:700;">${escapeHtml(t.value)}</div>
                 </div>`
                 )
                 .join('')}
             </div>
             <div class="btn-row">
               <button type="button" class="btn btn-soft btn-sm" data-action="copy-result" data-calc="volume">${icon('copy', { size: 15 })} Copy Result</button>
               <button type="button" class="btn btn-outline btn-sm" data-action="save-result" data-calc="volume">${icon('bookmark', { size: 15 })} Save Calculation</button>
               <button type="button" class="btn btn-outline btn-sm" data-action="view-full-report" data-calc="volume">${icon('eye', { size: 15 })} Full Report</button>
             </div>`
          : renderResultPlaceholder('Enter a volume value and select Convert Volume.')
      }
    </section>

    <section class="card" id="volume-steps-panel">
      ${r ? renderStepsBlock(r) : ''}
    </section>
  `;
}

/* =========================================================================
   7. CALCULATION RESULTS (Full Report)
   ========================================================================= */
function renderResultsView(state) {
  const r = state.activeResult || state.inlineResults.molarity;
  if (!r) {
    return `
      <div class="card empty-state">
        ${icon('calculator', { size: 32 })}
        <h2 style="margin:10px 0 6px;">No Active Calculation</h2>
        <p style="margin-bottom:16px;">Run any molarity, normality, mass, or volume calculation to inspect a verified scientific report.</p>
        <a href="#/calculators" class="btn btn-primary">Open Calculators</a>
      </div>
    `;
  }

  let heroLabel = 'Calculated Mass Required';
  let heroMain = '';
  let heroStats = [];
  let summaryRows = [];

  if (r.calc_type === 'molarity') {
    heroMain = `${formatMassG(r.mass_g)} g`;
    heroStats = [
      ['Milligrams', `${formatMassMg(r.mass_mg)} mg`],
      ['Micrograms', `${formatMassUg(r.mass_ug)} µg`],
      ['Volume (mL)', `${formatVolumeValue(r.volume_ml, 'mL')} mL`],
      ['Volume (L)', `${formatVolumeValue(r.volume_l, 'L')} L`],
    ];
    summaryRows = [
      ['Calculation Type', 'Molarity Solution Preparation'],
      ['Chemical', `${r.chemical_name}${r.molecular_formula ? ` (${r.molecular_formula})` : ''}`],
      ['Molecular Weight', `${formatFixedTrim(r.molecular_weight, 4)} g/mol`],
      ['Target Molarity', `${formatFixedTrim(r.molarity, 6)} M`],
      ['Final Volume', `${formatVolumeValue(r.volume_ml, 'mL')} mL (${formatVolumeValue(r.volume_l, 'L')} L)`],
      ['Required Moles', `${formatFixedTrim(r.moles_required ?? r.molarity * r.volume_l, 8)} mol`],
    ];
  } else if (r.calc_type === 'normality') {
    heroMain = `${formatMassG(r.mass_g)} g`;
    heroStats = [
      ['Milligrams', `${formatMassMg(r.mass_mg)} mg`],
      ['Micrograms', `${formatMassUg(r.mass_ug)} µg`],
      ['Volume (mL)', `${formatVolumeValue(r.volume_ml, 'mL')} mL`],
      ['Eq. Weight', `${formatFixedTrim(r.equivalent_weight, 4)} g/eq`],
    ];
    summaryRows = [
      ['Calculation Type', 'Normality Solution Preparation'],
      ['Chemical', `${r.chemical_name}${r.molecular_formula ? ` (${r.molecular_formula})` : ''}`],
      ['Molecular Weight', `${formatFixedTrim(r.molecular_weight, 4)} g/mol`],
      ['Reaction n-factor', `${formatFixedTrim(r.n_factor, 4)}`],
      ['Equivalent Weight', `${formatFixedTrim(r.equivalent_weight, 4)} g/eq`],
      ['Target Normality', `${formatFixedTrim(r.normality, 6)} N`],
      ['Final Volume', `${formatVolumeValue(r.volume_ml, 'mL')} mL (${formatVolumeValue(r.volume_l, 'L')} L)`],
    ];
  } else if (r.calc_type === 'mass') {
    heroLabel = 'Converted Mass Result';
    heroMain = `${formatConversionValue(r.g)} g`;
    heroStats = [
      ['Micrograms', `${formatConversionValue(r.ug)} µg`],
      ['Milligrams', `${formatConversionValue(r.mg)} mg`],
      ['Grams', `${formatConversionValue(r.g)} g`],
      ['Kilograms', `${formatConversionValue(r.kg)} kg`],
    ];
    summaryRows = [
      ['Calculation Type', 'Mass Unit Conversion'],
      ['Input Value', `${formatConversionValue(r.input_value)} ${massUnitDisplay(r.input_unit)}`],
      ['Micrograms (µg)', `${formatConversionValue(r.ug)} µg`],
      ['Milligrams (mg)', `${formatConversionValue(r.mg)} mg`],
      ['Grams (g)', `${formatConversionValue(r.g)} g`],
      ['Kilograms (kg)', `${formatConversionValue(r.kg)} kg`],
    ];
  } else {
    heroLabel = 'Converted Liquid Volume';
    heroMain = `${formatConversionValue(r.mL)} mL`;
    heroStats = [
      ['Microliters', `${formatConversionValue(r.uL)} µL`],
      ['Milliliters', `${formatConversionValue(r.mL)} mL`],
      ['Liters', `${formatConversionValue(r.L)} L`],
      ['Density Note', 'Metric Vol.'],
    ];
    summaryRows = [
      ['Calculation Type', 'Liquid Volume Conversion'],
      ['Input Value', `${formatConversionValue(r.input_value)} ${volumeUnitDisplay(r.input_unit)}`],
      ['Microliters (µL)', `${formatConversionValue(r.uL)} µL`],
      ['Milliliters (mL)', `${formatConversionValue(r.mL)} mL`],
      ['Liters (L)', `${formatConversionValue(r.L)} L`],
    ];
  }

  return `
    <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
      <div style="display:flex; align-items:center; gap:8px;">
        <span class="badge badge-verified">${icon('check-circle', { size: 13 })} Verified</span>
        <span class="badge badge-muted">${escapeHtml(calcTypeLabel(r.calc_type))}</span>
      </div>
      <span style="font-size:0.82rem; color:var(--text-muted);">${escapeHtml(formatDateTime(r.created_at || new Date().toISOString()))}</span>
    </div>

    <section class="result-hero" style="margin-bottom: 20px;">
      <div style="font-size:0.86rem; opacity:0.88; letter-spacing:0.02em;">${escapeHtml(heroLabel)}</div>
      <div class="mono" style="font-size:2.6rem; font-weight:700; line-height:1.15; margin:6px 0 14px;">${escapeHtml(heroMain)}</div>
      <div class="grid-4" style="border-top: 1px solid rgba(255,255,255,0.22); padding-top: 14px; gap: 12px;">
        ${heroStats
          .map(
            ([label, val]) => `
          <div>
            <div style="font-size:0.76rem; opacity:0.78;">${escapeHtml(label)}</div>
            <div class="mono" style="font-size:1.05rem; font-weight:600; margin-top:2px;">${escapeHtml(val)}</div>
          </div>`
          )
          .join('')}
      </div>
    </section>

    <div class="grid-2" style="margin-bottom: 20px;">
      <section class="card">
        <h2 class="card-title" style="margin-bottom: 12px;">Calculation Summary</h2>
        <div class="summary-table">
          ${summaryRows
            .map(
              ([k, v]) => `
            <div class="summary-row">
              <span style="color:var(--text-secondary);">${escapeHtml(k)}</span>
              <strong class="mono">${escapeHtml(v)}</strong>
            </div>`
            )
            .join('')}
        </div>
      </section>

      <section class="card">
        <h2 class="card-title" style="margin-bottom: 12px;">Formula Used</h2>
        <div class="formula-box" style="margin-bottom: 16px;">${escapeHtml(r.formula_used || 'Standard SI stoichiometry')}</div>
        ${
          r.notes
            ? `<div class="callout callout-info" style="margin-bottom: 14px;">${icon('info', { size: 16 })}<span><strong>Notes:</strong> ${escapeHtml(r.notes)}</span></div>`
            : ''
        }
        <div class="btn-row" style="flex-wrap:wrap;">
          <button type="button" class="btn btn-soft" data-action="copy-result" data-calc="active">${icon('copy', { size: 16 })} Copy Results</button>
          <button type="button" class="btn btn-outline" data-action="save-result" data-calc="active">${icon('bookmark', { size: 16 })} Save Calculation</button>
          <button type="button" class="btn btn-primary" data-action="export-pdf" data-calc="active">${icon('pdf', { size: 16 })} Export as PDF</button>
          <button type="button" class="btn-ai" data-action="ai-generate-sop" data-calc="active">${icon('clipboard-list', { size: 15 })} Generate Bench SOP</button>
          <a href="${calcTypeRoute(r.calc_type)}" class="btn btn-outline">${icon('refresh', { size: 15 })} Calculate Again</a>
        </div>
      </section>
    </div>

    <section class="card">
      ${renderStepsBlock(r)}
    </section>
  `;
}

/* =========================================================================
   8. CHEMICAL DATABASE
   ========================================================================= */
export function filterChemicals(state) {
  const all = getAllChemicals();
  const q = state.filters.databaseSearch.trim().toLowerCase();
  const cat = state.filters.databaseCategory || 'All';

  return all.filter((c) => {
    if (cat === 'Favorites' && !c.is_favorite) return false;
    if (cat !== 'All' && cat !== 'Favorites' && c.category !== cat) return false;
    if (!q) return true;
    const haystack = [c.name, c.short_name, c.formula, c.formula_display, c.cas_number, c.category]
      .filter(Boolean)
      .join(' ')
      .toLowerCase();
    return haystack.includes(q);
  });
}

function renderDatabaseView(state) {
  const all = getAllChemicals();
  const categories = ['All', 'Favorites', ...Array.from(new Set(all.map((c) => c.category))).sort()];
  const filtered = filterChemicals(state);

  return `
    <div class="callout callout-warning" style="margin-bottom: 18px;">
      ${icon('warning', { size: 18 })}
      <div>
        <strong>SDS &amp; Verification Notice:</strong>
        Reference molecular weights and n-factors are verified against standard IUPAC / PubChem data. Always inspect bottle labels for hydration state, assay purity, and current Safety Data Sheet (SDS) before handling.
      </div>
    </div>

    <section class="card" style="margin-bottom: 18px;">
      <div style="display:flex; flex-wrap:wrap; gap:12px; align-items:center; justify-content:space-between; margin-bottom:14px;">
        <label class="search-pill" style="flex:1; min-width:220px; max-width:none;">
          ${icon('search', { size: 16 })}
          <input
            type="search"
            id="db-search-input"
            value="${escapeHtml(state.filters.databaseSearch)}"
            placeholder="Search by name, formula, or CAS number…"
          />
        </label>
        <button type="button" class="btn btn-primary" data-action="open-add-chemical">
          ${icon('plus', { size: 16 })} Add Custom Chemical
        </button>
      </div>

      <div class="filter-chips" role="tablist" aria-label="Chemical categories">
        ${categories
          .map(
            (cat) => `
          <button type="button" class="chip${state.filters.databaseCategory === cat ? ' active' : ''}" data-action="db-category" data-category="${escapeHtml(cat)}">
            ${escapeHtml(cat)}
          </button>`
          )
          .join('')}
      </div>
    </section>

    <div class="section-header">
      <h2 class="section-title" id="db-count-label">Showing ${filtered.length} of ${all.length} reagents</h2>
    </div>

    <div id="db-grid" class="grid-3">
      ${renderChemicalCardsHtml(filtered)}
    </div>
  `;
}

export function renderChemicalCardsHtml(list) {
  if (!list.length) {
    return `<div class="card empty-state" style="grid-column: 1 / -1;">${icon('database', { size: 28 })}<p style="margin-top:8px;">No chemicals matched your filter. Try clearing your search or add a custom reagent.</p></div>`;
  }
  return list
    .map(
      (c) => `
    <article class="card" style="display:flex; flex-direction:column; gap:10px;">
      <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:8px;">
        <div style="min-width:0;">
          <h3 style="font-size:1rem; margin:0 0 3px;">${escapeHtml(c.name)}</h3>
          <span class="mono" style="font-size:0.86rem; color:var(--text-secondary);">
            ${escapeHtml(c.formula_display)}${c.cas_number ? ` · CAS ${escapeHtml(c.cas_number)}` : ''}
          </span>
        </div>
        <button
          type="button"
          class="btn-icon"
          data-action="toggle-favorite"
          data-id="${escapeHtml(c.id)}"
          aria-label="${c.is_favorite ? 'Remove from favorites' : 'Add to favorites'}"
          title="${c.is_favorite ? 'Unfavorite' : 'Favorite'}"
        >
          ${icon(c.is_favorite ? 'star-filled' : 'star', { size: 17 })}
        </button>
      </div>

      <div style="display:flex; flex-wrap:wrap; gap:6px;">
        <span class="badge ${c.is_custom ? 'badge-muted' : 'badge-verified'}">${escapeHtml(c.source_name || (c.is_custom ? 'Custom' : 'IUPAC'))}</span>
        <span class="badge badge-muted">${escapeHtml(c.category)}</span>
        ${c.has_override ? `<span class="badge badge-accent">Session Override</span>` : ''}
      </div>

      <div class="summary-table" style="font-size:0.84rem;">
        <div class="summary-row">
          <span style="color:var(--text-muted);">Molecular Weight</span>
          <strong class="mono">${escapeHtml(formatFixedTrim(c.molecular_weight, 4))} g/mol</strong>
        </div>
        <div class="summary-row">
          <span style="color:var(--text-muted);">n-factor / Eq. Wt.</span>
          <strong class="mono">${c.n_factor ? `n=${escapeHtml(formatFixedTrim(c.n_factor, 2))} · ${escapeHtml(formatFixedTrim(c.eq_weight, 2))}` : 'N/A'}</strong>
        </div>
      </div>

      <div class="btn-row" style="margin-top:auto;">
        <a href="#/chemical/${escapeHtml(c.id)}" class="btn btn-outline btn-sm" style="flex:1;">View Details</a>
        <button type="button" class="btn btn-soft btn-sm" style="flex:1;" data-action="use-chem" data-id="${escapeHtml(c.id)}" data-target="molarity">Use in Calc</button>
      </div>
    </article>`
    )
    .join('');
}

/* =========================================================================
   9. CHEMICAL DETAILS & SESSION OVERRIDES
   ========================================================================= */
function renderChemicalDetailView(state, id) {
  const chem = getChemicalById(id);
  if (!chem) {
    return `
      <div class="card empty-state">
        ${icon('database', { size: 32 })}
        <h2 style="margin:10px 0 6px;">Chemical Not Found</h2>
        <p style="margin-bottom:14px;">This reagent ID is unavailable in your local catalog.</p>
        <a href="#/database" class="btn btn-primary">Return to Chemical Database</a>
      </div>
    `;
  }

  return `
    <div class="split-layout">
      <section class="card">
        <div class="card-header" style="align-items:flex-start;">
          <div>
            <div style="display:flex; flex-wrap:wrap; gap:6px; margin-bottom:8px;">
              <span class="badge ${chem.is_custom ? 'badge-muted' : 'badge-verified'}">${escapeHtml(chem.source_name || (chem.is_custom ? 'Custom' : 'IUPAC'))}</span>
              <span class="badge badge-muted">${escapeHtml(chem.category)}</span>
              ${chem.has_override ? `<span class="badge badge-accent">Session Override Active</span>` : ''}
            </div>
            <h2 style="font-size:1.45rem; margin:0 0 4px;">${escapeHtml(chem.name)}</h2>
            <p class="mono" style="margin:0; font-size:0.98rem; color:var(--text-secondary);">
              ${escapeHtml(chem.formula_display)}${chem.short_name ? ` · ${escapeHtml(chem.short_name)}` : ''}
            </p>
          </div>
          <button
            type="button"
            class="btn ${chem.is_favorite ? 'btn-soft' : 'btn-outline'} btn-sm"
            data-action="toggle-favorite"
            data-id="${escapeHtml(chem.id)}"
          >
            ${icon(chem.is_favorite ? 'star-filled' : 'star', { size: 16 })}
            ${chem.is_favorite ? 'Favorited' : 'Favorite'}
          </button>
        </div>

        <p style="color:var(--text-secondary); line-height:1.55; margin: 12px 0 18px;">
          ${escapeHtml(chem.description || 'Verified laboratory reagent for aqueous solution preparation.')}
        </p>

        <div class="summary-table" style="margin-bottom: 18px;">
          <div class="summary-row">
            <span style="color:var(--text-secondary);">CAS Registry Number</span>
            <strong class="mono">${escapeHtml(chem.cas_number || 'Not specified')}</strong>
          </div>
          <div class="summary-row">
            <span style="color:var(--text-secondary);">Reference Molecular Weight</span>
            <strong class="mono">${escapeHtml(formatFixedTrim(chem.original_molecular_weight ?? chem.molecular_weight, 4))} g/mol</strong>
          </div>
          <div class="summary-row">
            <span style="color:var(--text-secondary);">Reference n-factor</span>
            <strong class="mono">${chem.original_n_factor ?? chem.n_factor ? escapeHtml(formatFixedTrim(chem.original_n_factor ?? chem.n_factor, 4)) : 'Not fixed (context-dependent)'}</strong>
          </div>
          <div class="summary-row">
            <span style="color:var(--text-secondary);">Equivalent Weight (MW ÷ n)</span>
            <strong class="mono">${chem.eq_weight ? `${escapeHtml(formatFixedTrim(chem.eq_weight, 4))} g/eq` : '—'}</strong>
          </div>
          <div class="summary-row">
            <span style="color:var(--text-secondary);">Source Citation</span>
            <span>${escapeHtml(chem.source_citation || chem.source_name || 'Standard reference')}</span>
          </div>
        </div>

        ${
          chem.n_factor_note
            ? `<div class="callout callout-info" style="margin-bottom:18px;">${icon('info', { size: 16 })}<span><strong>n-factor note:</strong> ${escapeHtml(chem.n_factor_note)}</span></div>`
            : ''
        }

        <div class="btn-row" style="flex-wrap:wrap;">
          <button type="button" class="btn btn-primary" data-action="use-chem" data-id="${escapeHtml(chem.id)}" data-target="molarity">
            ${icon('flask', { size: 16 })} Use in Molarity Calculator
          </button>
          <button type="button" class="btn btn-soft" data-action="use-chem" data-id="${escapeHtml(chem.id)}" data-target="normality">
            ${icon('sigma', { size: 16 })} Use in Normality Calculator
          </button>
          <button type="button" class="btn-ai" data-action="ai-explain-chemical" data-id="${escapeHtml(chem.id)}">
            ${icon('sparkles', { size: 15 })} AI Safety &amp; n-Factor
          </button>
        </div>
      </section>

      <aside class="card">
        <h3 class="card-title" style="margin-bottom: 10px;">Verified Properties &amp; Overrides</h3>
        <div class="callout callout-warning" style="margin-bottom: 14px;">
          ${icon('warning', { size: 17 })}
          <div>
            <strong>Session-Only Override:</strong>
            Adjusting molecular weight or n-factor here only applies to this browser session (e.g., for hydrated salts or alternate redox states). The verified reference record is never overwritten.
          </div>
        </div>

        <form id="override-form" data-chem-id="${escapeHtml(chem.id)}" novalidate>
          <div class="form-group">
            <label class="form-label" for="ov-mw">Effective Molecular Weight (g/mol)</label>
            <input class="input mono" id="ov-mw" name="molecular_weight" type="number" step="any" min="0.0001" value="${escapeHtml(chem.molecular_weight)}" required />
          </div>
          <div class="form-group">
            <label class="form-label" for="ov-nf">Effective n-factor</label>
            <input class="input input-amber mono" id="ov-nf" name="n_factor" type="number" step="any" min="0.0001" value="${escapeHtml(chem.n_factor ?? '')}" placeholder="Optional (e.g., 1, 2, 3)" />
          </div>
          <div class="btn-row">
            <button type="submit" class="btn btn-primary btn-sm">${icon('check', { size: 15 })} Apply Session Override</button>
            ${
              chem.has_override
                ? `<button type="button" class="btn btn-outline btn-sm" data-action="clear-override" data-id="${escapeHtml(chem.id)}">Reset to Verified</button>`
                : ''
            }
          </div>
        </form>
      </aside>
    </div>
  `;
}

/* =========================================================================
   10. CALCULATION HISTORY
   ========================================================================= */
export function filterHistory(state) {
  const q = state.filters.historySearch.trim().toLowerCase();
  const type = state.filters.historyType || 'all';

  return state.history.filter((h) => {
    if (type === 'molarity' && h.calc_type !== 'molarity') return false;
    if (type === 'normality' && h.calc_type !== 'normality') return false;
    if (type === 'conversions' && h.calc_type !== 'mass' && h.calc_type !== 'volume') return false;
    if (!q) return true;
    const hay = [h.title, h.chemical_name, h.formula_display, h.notes, calcTypeLabel(h.calc_type)]
      .filter(Boolean)
      .join(' ')
      .toLowerCase();
    return hay.includes(q);
  });
}

function formatHistoryPrimaryResult(h) {
  if (h.calc_type === 'molarity' || h.calc_type === 'normality') {
    return `${formatMassG(h.result_value)} ${h.result_unit || 'g'}`;
  }
  return `${formatConversionValue(h.result_value)} ${h.result_unit || ''}`;
}

function renderHistoryView(state) {
  const filtered = filterHistory(state);

  return `
    <section class="card" style="margin-bottom: 18px;">
      <div style="display:flex; flex-wrap:wrap; gap:12px; align-items:center; justify-content:space-between; margin-bottom:14px;">
        <label class="search-pill" style="flex:1; min-width:220px; max-width:none;">
          ${icon('search', { size: 16 })}
          <input type="search" id="history-search-input" value="${escapeHtml(state.filters.historySearch)}" placeholder="Filter history by chemical, title, or notes…" />
        </label>
        <button type="button" class="btn-ai" data-action="ai-history-insights">
          ${icon('sparkles', { size: 15 })} AI Insights
        </button>
        <button type="button" class="btn btn-danger-soft" data-action="confirm-clear-history"${state.history.length ? '' : ' disabled'}>
          ${icon('trash', { size: 16 })} Delete History
        </button>
      </div>

      <div class="filter-chips">
        ${[
          ['all', 'All'],
          ['molarity', 'Molarity'],
          ['normality', 'Normality'],
          ['conversions', 'Mass & Volume'],
        ]
          .map(
            ([k, label]) => `
          <button type="button" class="chip${state.filters.historyType === k ? ' active' : ''}" data-action="history-filter" data-type="${k}">
            ${label}
          </button>`
          )
          .join('')}
      </div>
    </section>

    <div id="history-content">
      ${renderHistoryListHtml(filtered)}
    </div>
  `;
}

export function renderHistoryListHtml(list) {
  if (!list.length) {
    return `<div class="card empty-state">${icon('history', { size: 30 })}<p style="margin-top:8px;">No calculation history entries match this view.</p></div>`;
  }

  const desktopTable = `
    <div class="data-table-wrap card" style="padding:0; overflow-x:auto;">
      <table class="data-table">
        <thead>
          <tr>
            <th>Title / Chemical</th>
            <th>Type</th>
            <th>Primary Result</th>
            <th>Volume / Alt.</th>
            <th>Date</th>
            <th style="text-align:right;">Actions</th>
          </tr>
        </thead>
        <tbody>
          ${list
            .map(
              (h) => `
            <tr>
              <td>
                <strong>${escapeHtml(h.title)}</strong>
                ${h.formula_display ? `<div class="mono" style="font-size:0.8rem; color:var(--text-muted);">${escapeHtml(h.formula_display)}</div>` : ''}
                ${h.notes ? `<div style="font-size:0.78rem; color:var(--text-secondary); margin-top:2px;">${escapeHtml(h.notes)}</div>` : ''}
              </td>
              <td><span class="badge badge-muted">${escapeHtml(calcTypeLabel(h.calc_type))}</span></td>
              <td class="mono"><strong>${escapeHtml(formatHistoryPrimaryResult(h))}</strong></td>
              <td class="mono">${escapeHtml(h.secondary_value || '—')}</td>
              <td style="white-space:nowrap; font-size:0.84rem; color:var(--text-muted);">${escapeHtml(formatShortDate(h.created_at))}</td>
              <td style="text-align:right; white-space:nowrap;">
                <button type="button" class="btn btn-soft btn-sm" data-action="history-view" data-id="${escapeHtml(h.id)}">${icon('eye', { size: 14 })} View</button>
                <button type="button" class="btn btn-outline btn-sm" data-action="history-reuse" data-id="${escapeHtml(h.id)}">${icon('reuse', { size: 14 })} Reuse</button>
                <button type="button" class="btn btn-outline btn-sm" data-action="history-edit" data-id="${escapeHtml(h.id)}">${icon('edit', { size: 14 })} Edit</button>
              </td>
            </tr>`
            )
            .join('')}
        </tbody>
      </table>
    </div>
  `;

  const mobileCards = `
    <div class="mobile-history-list">
      ${list
        .map(
          (h) => `
        <article class="history-card">
          <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:8px;">
            <div>
              <strong style="display:block; font-size:0.95rem;">${escapeHtml(h.title)}</strong>
              <span style="font-size:0.8rem; color:var(--text-muted);">${escapeHtml(formatShortDate(h.created_at))}</span>
            </div>
            <span class="badge badge-muted">${escapeHtml(calcTypeLabel(h.calc_type))}</span>
          </div>
          <div class="history-metrics">
            <span class="mono"><strong>${escapeHtml(formatHistoryPrimaryResult(h))}</strong></span>
            <span class="mono" style="color:var(--text-secondary);">${escapeHtml(h.secondary_value || '—')}</span>
          </div>
          ${h.notes ? `<p style="font-size:0.82rem; color:var(--text-secondary); margin:0;">${escapeHtml(h.notes)}</p>` : ''}
          <div class="btn-row">
            <button type="button" class="btn btn-soft btn-sm" data-action="history-view" data-id="${escapeHtml(h.id)}">View</button>
            <button type="button" class="btn btn-outline btn-sm" data-action="history-reuse" data-id="${escapeHtml(h.id)}">Reuse</button>
            <button type="button" class="btn btn-outline btn-sm" data-action="history-edit" data-id="${escapeHtml(h.id)}">Edit</button>
          </div>
        </article>`
        )
        .join('')}
    </div>
  `;

  return desktopTable + mobileCards;
}

/* =========================================================================
   11. SAVED TEMPLATES & UNIT REFERENCE
   ========================================================================= */
function renderTemplatesView(state) {
  const q = state.filters.templateSearch.trim().toLowerCase();
  const filtered = state.templates.filter((t) => {
    if (!q) return true;
    return [t.name, t.summary_text, calcTypeLabel(t.calc_type)].join(' ').toLowerCase().includes(q);
  });

  return `
    <section class="card" style="margin-bottom: 18px;">
      <label class="search-pill" style="width:100%; max-width:none;">
        ${icon('search', { size: 16 })}
        <input type="search" id="template-search-input" value="${escapeHtml(state.filters.templateSearch)}" placeholder="Search saved templates…" />
      </label>
    </section>

    <div class="section-header">
      <h2 class="section-title">Saved Solution Templates (${filtered.length})</h2>
    </div>

    <div class="grid-2" id="templates-grid" style="margin-bottom: 24px;">
      ${renderTemplatesListHtml(filtered)}
    </div>

    <div class="section-header">
      <h2 class="section-title">Scientific Unit Conversion Reference</h2>
      <span class="badge badge-verified">SI Standards</span>
    </div>

    <div class="grid-3">
      <section class="card">
        <h3 class="card-title" style="margin-bottom:10px;">${icon('scale', { size: 16 })} Mass Scale</h3>
        <div class="summary-table mono" style="font-size:0.84rem;">
          <div class="summary-row"><span>1 kg</span><strong>1,000 g</strong></div>
          <div class="summary-row"><span>1 g</span><strong>1,000 mg</strong></div>
          <div class="summary-row"><span>1 mg</span><strong>1,000 µg</strong></div>
          <div class="summary-row"><span>1 g</span><strong>10⁶ µg</strong></div>
        </div>
      </section>

      <section class="card">
        <h3 class="card-title" style="margin-bottom:10px;">${icon('droplet', { size: 16 })} Volume Scale</h3>
        <div class="summary-table mono" style="font-size:0.84rem;">
          <div class="summary-row"><span>1 L</span><strong>1,000 mL</strong></div>
          <div class="summary-row"><span>1 mL</span><strong>1,000 µL</strong></div>
          <div class="summary-row"><span>1 L</span><strong>10⁶ µL</strong></div>
          <div class="summary-row"><span>1 mL</span><strong>1 cm³ (cc)</strong></div>
        </div>
      </section>

      <section class="card">
        <h3 class="card-title" style="margin-bottom:10px;">${icon('flask', { size: 16 })} Molarity Scale</h3>
        <div class="summary-table mono" style="font-size:0.84rem;">
          <div class="summary-row"><span>1 M</span><strong>1,000 mM</strong></div>
          <div class="summary-row"><span>1 mM</span><strong>1,000 µM</strong></div>
          <div class="summary-row"><span>1 µM</span><strong>1,000 nM</strong></div>
          <div class="summary-row"><span>1 M</span><strong>1 mol / L</strong></div>
        </div>
      </section>
    </div>
  `;
}

export function renderTemplatesListHtml(list) {
  if (!list.length) {
    return `<div class="card empty-state" style="grid-column:1 / -1;">${icon('bookmark', { size: 28 })}<p style="margin-top:8px;">No saved templates found. Save a calculation to pin a reusable template here.</p></div>`;
  }
  return list
    .map(
      (tpl) => `
    <article class="card" style="display:flex; flex-direction:column; gap:12px;">
      <div style="display:flex; align-items:flex-start; justify-content:space-between; gap:10px;">
        <div style="display:flex; align-items:flex-start; gap:10px; min-width:0;">
          <span class="calc-icon-tile" style="width:40px; height:40px; border-radius:10px; flex-shrink:0;">
            ${icon('bookmark', { size: 18 })}
          </span>
          <div style="min-width:0;">
            <h3 style="font-size:1rem; margin:0 0 3px;">${escapeHtml(tpl.name)}</h3>
            <p class="mono" style="margin:0; font-size:0.82rem; color:var(--text-secondary);">${escapeHtml(tpl.summary_text)}</p>
          </div>
        </div>
        <button type="button" class="btn-icon" data-action="confirm-delete-template" data-id="${escapeHtml(tpl.id)}" aria-label="Delete template" title="Delete template">
          ${icon('trash', { size: 16 })}
        </button>
      </div>
      <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; margin-top:auto;">
        <span class="badge badge-muted">${escapeHtml(calcTypeLabel(tpl.calc_type))}</span>
        <button type="button" class="btn btn-primary btn-sm" data-action="load-template" data-id="${escapeHtml(tpl.id)}">
          ${icon('arrow-right', { size: 14 })} Load Template
        </button>
      </div>
    </article>`
    )
    .join('');
}

/* =========================================================================
   12. PROFILE & SETTINGS
   ========================================================================= */
function renderProfileView(state) {
  const s = state.settings;
  const conn = state.connection;
  const chemCount = getChemicalCount();

  return `
    <div class="split-layout">
      <section class="card">
        <div class="card-header" style="margin-bottom: 14px;">
          <div>
            <h2 class="card-title">Researcher Profile</h2>
            <p style="font-size:0.84rem; color:var(--text-secondary); margin:2px 0 0;">Single-user local workspace — no login required.</p>
          </div>
          ${renderStatusBadge(conn)}
        </div>

        <form id="profile-form" novalidate>
          <div class="form-group">
            <label class="form-label" for="set-name">Researcher Name</label>
            <input class="input" id="set-name" name="researcherName" type="text" value="${escapeHtml(s.researcherName)}" maxlength="120" required />
          </div>
          <div class="form-group">
            <label class="form-label" for="set-role">Lab / Workspace Role</label>
            <input class="input" id="set-role" name="researcherRole" type="text" value="${escapeHtml(s.researcherRole)}" maxlength="180" />
          </div>
          <div class="form-group">
            <label class="form-label" for="set-vol-unit">Default Volume Unit</label>
            <select class="select" id="set-vol-unit" name="defaultVolumeUnit">
              <option value="uL"${s.defaultVolumeUnit === 'uL' ? ' selected' : ''}>Microliters (µL)</option>
              <option value="mL"${s.defaultVolumeUnit === 'mL' ? ' selected' : ''}>Milliliters (mL)</option>
              <option value="L"${s.defaultVolumeUnit === 'L' ? ' selected' : ''}>Liters (L)</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label" for="set-api-url">API Server URL (Optional)</label>
            <input class="input mono" id="set-api-url" name="apiBaseUrl" type="url" value="${escapeHtml(s.apiBaseUrl)}" placeholder="Auto-detect (e.g. http://192.168.1.25:8000 for phone)" />
            <span class="input-hint">Active endpoint: <span class="mono">${escapeHtml(conn.baseUrl || 'auto')}</span></span>
          </div>
          <div class="btn-row">
            <button type="submit" class="btn btn-primary">${icon('check', { size: 16 })} Save Settings</button>
            <a href="#/templates" class="btn btn-outline">${icon('bookmark', { size: 15 })} Saved Calculations &amp; Templates</a>
          </div>
        </form>
      </section>

      <aside class="list-stack" style="gap: 16px;">
        <section class="card">
          <h3 class="card-title" style="margin-bottom: 12px;">Appearance &amp; Workspace</h3>
          <div class="settings-row">
            <div>
              <strong style="display:block; font-size:0.94rem;">Dark Mode</strong>
              <span style="font-size:0.82rem; color:var(--text-secondary);">Low-light bench &amp; microscopy room theme</span>
            </div>
            <label class="switch" aria-label="Toggle dark mode">
              <input type="checkbox" id="dark-mode-toggle"${s.darkMode ? ' checked' : ''} />
              <span class="switch-track" aria-hidden="true"></span>
            </label>
          </div>
          <div class="settings-row">
            <div>
              <strong style="display:block; font-size:0.94rem;">Offline Calculator Support</strong>
              <span style="font-size:0.82rem; color:var(--text-secondary);">All formulas &amp; ${chemCount} chemicals cached locally</span>
            </div>
            <span class="badge badge-verified">Ready</span>
          </div>
        </section>

        <section class="card">
          <div class="card-header" style="margin-bottom: 10px;">
            <h3 class="card-title">Backend &amp; MySQL Status</h3>
            <button type="button" class="btn btn-soft btn-sm" data-action="test-connection">
              ${icon('refresh', { size: 14 })} Test Backend Connection
            </button>
          </div>

          <div class="summary-table" id="connection-status-table">
            <div class="summary-row">
              <span style="color:var(--text-secondary);">FastAPI Server</span>
              <strong class="mono">${conn.apiConnected ? 'Online' : 'Unreachable (Offline)'}</strong>
            </div>
            <div class="summary-row">
              <span style="color:var(--text-secondary);">MySQL Database</span>
              <strong class="mono">${conn.dbConnected ? 'Connected' : 'Not Connected'}</strong>
            </div>
            ${
              conn.dbVersion
                ? `<div class="summary-row">
                     <span style="color:var(--text-secondary);">Server Version</span>
                     <strong class="mono">${escapeHtml(conn.dbVersion)}</strong>
                   </div>`
                : ''
            }
            <div class="summary-row">
              <span style="color:var(--text-secondary);">Status Detail</span>
              <span style="font-size:0.84rem; text-align:right;">${escapeHtml(conn.dbMessage || 'Offline mode active')}</span>
            </div>
          </div>
        </section>
      </aside>
    </div>
  `;
}

/* =========================================================================
   SEARCH DROPDOWN RENDERER
   ========================================================================= */
export function renderSearchDropdownHtml(query) {
  const q = String(query || '').trim().toLowerCase();
  if (!q) return '';

  const calculators = [
    { label: 'Molarity Calculator', desc: 'Target M → solute mass', route: '#/molarity', icon: 'flask' },
    { label: 'Normality Calculator', desc: 'Target N & n-factor → mass', route: '#/normality', icon: 'sigma' },
    { label: 'Mass Conversion', desc: 'µg · mg · g · kg', route: '#/mass', icon: 'scale' },
    { label: 'Liquid Volume Conversion', desc: 'µL · mL · L', route: '#/volume', icon: 'droplet' },
  ].filter((c) => `${c.label} ${c.desc}`.toLowerCase().includes(q));

  const chems = getAllChemicals()
    .filter((c) =>
      [c.name, c.short_name, c.formula, c.formula_display, c.cas_number, c.category]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
        .includes(q)
    )
    .slice(0, 5);

  if (!calculators.length && !chems.length) {
    return `<div class="search-empty">No calculators or reagents match &ldquo;${escapeHtml(query)}&rdquo;.</div>`;
  }

  return `
    ${
      calculators.length
        ? `<div class="search-group-label">Calculators</div>
           ${calculators
             .map(
               (c) => `
             <a href="${c.route}" class="search-result-item">
               <span class="flex-center">${icon(c.icon, { size: 15 })} <span class="search-result-title">${escapeHtml(c.label)}</span></span>
               <span class="search-result-meta">${escapeHtml(c.desc)}</span>
             </a>`
             )
             .join('')}`
        : ''
    }
    ${
      chems.length
        ? `<div class="search-group-label">Chemicals</div>
           ${chems
             .map(
               (c) => `
             <a href="#/chemical/${escapeHtml(c.id)}" class="search-result-item">
               <span class="flex-center">${icon('database', { size: 15 })} <span class="search-result-title">${escapeHtml(c.name)}</span></span>
               <span class="search-result-meta">${escapeHtml(c.formula_display)} · MW ${escapeHtml(formatFixedTrim(c.molecular_weight, 2))}</span>
             </a>`
             )
             .join('')}`
        : ''
    }
  `;
}

export function renderAiStatusBadge(aiStatus) {
  const mode = aiStatus?.mode || 'offline';
  if (mode === 'gemini') {
    return `<span class="ai-badge ai-badge-gemini">${icon('sparkles', { size: 13 })} AI: Gemini 2.5 Flash</span>`;
  }
  if (mode === 'demo') {
    return `<span class="ai-badge ai-badge-demo">${icon('sparkles', { size: 13 })} AI: Built-in Demo</span>`;
  }
  return `<span class="ai-badge ai-badge-offline">${icon('wifi-off', { size: 13 })} AI: Offline</span>`;
}

export function renderParsedProblemCard(parsed) {
  if (!parsed || !parsed.parsed || !parsed.result) return '';
  const r = parsed.result;
  let mainValue = '';
  if (parsed.calc_type === 'molarity' || parsed.calc_type === 'normality') {
    mainValue = `${formatMassG(r.mass_g)} g (${formatMassMg(r.mass_mg)} mg)`;
  } else if (parsed.calc_type === 'mass') {
    mainValue = `${formatConversionValue(r.g)} g · ${formatConversionValue(r.mg)} mg`;
  } else {
    mainValue = `${formatConversionValue(r.mL)} mL · ${formatConversionValue(r.L)} L`;
  }
  return `
    <div class="ai-parsed-card">
      <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px; margin-bottom:6px;">
        <span class="badge badge-verified">${icon('check-circle', { size: 12 })} Exact Deterministic Result</span>
        <span class="badge badge-muted">${escapeHtml(calcTypeLabel(parsed.calc_type))}</span>
      </div>
      <div class="mono" style="font-size:1.18rem; font-weight:700; color:var(--primary-soft-text); margin-bottom:6px;">${escapeHtml(mainValue)}</div>
      <p style="font-size:0.84rem; color:var(--text-secondary); margin:0 0 10px;">${escapeHtml(parsed.explanation)}</p>
      <button type="button" class="btn btn-primary btn-sm" data-action="ai-open-parsed">
        ${icon('arrow-right', { size: 14 })} Open in Calculator
      </button>
    </div>
  `;
}

export function renderFormulaResultHtml(data) {
  if (!data) return '';
  const chips = (data.elements || [])
    .map(
      (el) =>
        `<span class="ai-element-chip">${escapeHtml(el.symbol)} × ${escapeHtml(el.count)} = ${escapeHtml(formatFixedTrim(el.subtotal, 4))}</span>`
    )
    .join('');
  return `
    <div class="ai-formula-result">
      <div style="display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px;">
        <div>
          <span style="font-size:0.78rem; color:var(--text-muted); display:block;">Estimated IUPAC Molecular Weight</span>
          <strong class="mono" style="font-size:1.45rem; color:var(--primary-soft-text);">${escapeHtml(formatFixedTrim(data.molecular_weight, 4))} g/mol</strong>
        </div>
        <div style="text-align:right;">
          <span class="mono" style="font-size:1.05rem; font-weight:700; display:block;">${escapeHtml(data.formula_display)}</span>
          <span class="badge badge-muted">${escapeHtml(data.suggested_category)}</span>
        </div>
      </div>
      <div class="ai-element-chips">${chips}</div>
      <p class="ai-disclaimer" style="margin-top:10px;">${escapeHtml(data.source_note)}</p>
    </div>
  `;
}

function renderAiView(state) {
  const tab = state.aiTab || 'chat';
  const msgs = state.aiChat || [];
  const messagesHtml = msgs.length
    ? msgs
        .map(
          (m) => `
        <div class="ai-msg ${m.role === 'user' ? 'ai-msg-user' : 'ai-msg-assistant'}">
          <div class="ai-msg-meta">
            <strong>${m.role === 'user' ? 'You' : 'LaboraX AI'}</strong>
            ${m.role === 'assistant' ? `<span>· ${escapeHtml(m.mode || 'offline')}</span>` : ''}
          </div>
          <div class="ai-msg-body">${escapeHtml(m.content)}</div>
          ${m.parsed_problem && m.parsed_problem.parsed ? renderParsedProblemCard(m.parsed_problem) : ''}
          ${
            m.role === 'assistant'
              ? `<div class="ai-msg-actions">
                  <button type="button" class="btn btn-outline btn-sm" data-action="ai-copy-msg" data-id="${escapeHtml(m.id)}">${icon('copy', { size: 13 })} Copy</button>
                </div>`
              : ''
          }
        </div>`
        )
        .join('')
    : `<div class="empty-state" style="padding:26px 14px;">
        ${icon('sparkles', { size: 28 })}
        <p style="margin:8px 0 4px;"><strong>Ask LaboraX AI anything about lab calculations.</strong></p>
        <p style="font-size:0.84rem; color:var(--text-muted); margin:0;">Try a preparation problem like <em>"Make 250 mL of 0.1 M NaCl"</em> — math always runs through verified Decimal calculators.</p>
      </div>`;

  const chatTabHtml = `
    <div class="card ai-chat-card">
      <div style="display:flex; align-items:center; justify-content:space-between; gap:8px;">
        <strong style="font-size:0.96rem;">Context-Aware Lab Chat</strong>
        <button type="button" class="btn btn-danger-soft btn-sm" data-action="ai-clear-chat"${msgs.length ? '' : ' disabled'}>${icon('trash', { size: 14 })} Clear Chat</button>
      </div>
      <div class="ai-chat-messages" id="ai-chat-messages">${messagesHtml}</div>
      <div class="ai-chip-row">
        <button type="button" class="ai-chip" data-action="ai-quick-prompt" data-query="Make 250 mL of 0.1 M NaCl">Make 250 mL of 0.1 M NaCl</button>
        <button type="button" class="ai-chip" data-action="ai-quick-prompt" data-query="Prepare 500 mL 0.5 N H2SO4">500 mL 0.5 N H₂SO₄</button>
        <button type="button" class="ai-chip" data-action="ai-quick-prompt" data-query="Difference between molarity and normality?">Molarity vs Normality</button>
        <button type="button" class="ai-chip" data-action="ai-quick-prompt" data-query="How does C1V1 = C2V2 dilution work?">Dilution C₁V₁ = C₂V₂</button>
      </div>
      <form id="ai-chat-form" class="ai-composer" novalidate>
        <textarea class="textarea ai-composer-input" id="ai-chat-input" name="message" rows="2" maxlength="2000" placeholder="Ask a chemistry question or describe a solution to prepare…"></textarea>
        <button type="submit" class="btn btn-primary">${icon('send', { size: 15 })} Send</button>
      </form>
    </div>
  `;

  const solverTabHtml = `
    <div class="card">
      <h2 class="card-title" style="margin-bottom:6px;">Natural-Language Problem Solver</h2>
      <p style="font-size:0.86rem; color:var(--text-secondary); margin-bottom:14px;">Describe a solution or unit conversion in plain English. LaboraX extracts the reagent &amp; values and runs the exact Decimal calculator.</p>
      <form id="ai-solver-form" class="ai-prompt-form" novalidate>
        <input class="input ai-prompt-input" id="ai-solver-input" name="query" type="text" maxlength="1000" placeholder="e.g., Make 250 mL of 0.1 M NaCl" />
        <button type="submit" class="btn btn-primary">${icon('sparkles', { size: 15 })} Parse &amp; Calculate</button>
      </form>
      <div class="ai-chip-row">
        <button type="button" class="ai-chip" data-action="ai-solver-chip" data-query="Make 250 mL of 0.1 M NaCl">250 mL 0.1 M NaCl</button>
        <button type="button" class="ai-chip" data-action="ai-solver-chip" data-query="Prepare 500 mL 0.5 N H2SO4">500 mL 0.5 N H₂SO₄</button>
        <button type="button" class="ai-chip" data-action="ai-solver-chip" data-query="Make 100 mL of 1 mM IAA">100 mL 1 mM IAA</button>
        <button type="button" class="ai-chip" data-action="ai-solver-chip" data-query="Convert 250 mg to g">Convert 250 mg</button>
      </div>
      <div id="ai-solver-output">
        ${
          state.aiLastParsed
            ? state.aiLastParsed.parsed
              ? renderParsedProblemCard(state.aiLastParsed)
              : `<div class="callout callout-info" style="margin-top:14px;">${icon('info', { size: 16 })}<span>${escapeHtml(state.aiLastParsed.explanation)}</span></div>`
            : ''
        }
      </div>
    </div>
  `;

  const formulaTabHtml = `
    <div class="card">
      <h2 class="card-title" style="margin-bottom:6px;">Smart Formula MW Estimator</h2>
      <p style="font-size:0.86rem; color:var(--text-secondary); margin-bottom:14px;">Enter any chemical formula — parentheses like <span class="mono">(NH4)2SO4</span> or <span class="mono">Ca(OH)2</span> and hydrates like <span class="mono">MgSO4·7H2O</span> are supported.</p>
      <form id="ai-formula-form" class="ai-prompt-form" novalidate>
        <input class="input mono ai-prompt-input" id="ai-formula-input" name="formula" type="text" maxlength="120" placeholder="e.g., MgSO4·7H2O" />
        <button type="submit" class="btn btn-primary">${icon('calculator', { size: 15 })} Estimate MW</button>
      </form>
      <div class="ai-chip-row">
        <button type="button" class="ai-chip" data-action="ai-formula-chip" data-formula="MgSO4·7H2O">MgSO₄·7H₂O</button>
        <button type="button" class="ai-chip" data-action="ai-formula-chip" data-formula="(NH4)2SO4">(NH₄)₂SO₄</button>
        <button type="button" class="ai-chip" data-action="ai-formula-chip" data-formula="Ca(OH)2">Ca(OH)₂</button>
        <button type="button" class="ai-chip" data-action="ai-formula-chip" data-formula="C6H12O6">C₆H₁₂O₆</button>
      </div>
      <div id="ai-formula-error" class="callout callout-warning" style="display:none; margin-top:12px;"></div>
      <div id="ai-formula-output">${state.aiLastFormula ? renderFormulaResultHtml(state.aiLastFormula) : ''}</div>
    </div>
  `;

  return `
    <div class="ai-status-bar">
      <div style="display:flex; flex-wrap:wrap; align-items:center; gap:8px;">
        ${renderAiStatusBadge(state.aiStatus)}
        <span class="badge badge-muted">${icon('shield', { size: 12 })} Chat stored locally on this device only</span>
      </div>
      <span class="ai-disclaimer">Always verify molecular weights, n-factors &amp; hazards against your reagent bottle SDS.</span>
    </div>

    <div class="ai-tabs" role="tablist" aria-label="AI Lab tools">
      <button type="button" class="ai-tab${tab === 'chat' ? ' active' : ''}" data-action="ai-tab" data-tab="chat">${icon('sparkles', { size: 15 })} Lab Chat</button>
      <button type="button" class="ai-tab${tab === 'solver' ? ' active' : ''}" data-action="ai-tab" data-tab="solver">${icon('calculator', { size: 15 })} Problem Solver</button>
      <button type="button" class="ai-tab${tab === 'formula' ? ' active' : ''}" data-action="ai-tab" data-tab="formula">${icon('flask', { size: 15 })} Formula MW</button>
    </div>

    <div class="ai-layout">
      <div>${tab === 'solver' ? solverTabHtml : tab === 'formula' ? formulaTabHtml : chatTabHtml}</div>

      <aside class="card" style="display:flex; flex-direction:column; gap:10px;">
        <h3 class="card-title">Quick AI Actions</h3>
        <p style="font-size:0.82rem; color:var(--text-secondary); margin:0;">One-click helpers powered by your active workspace calculation and saved history.</p>
        <button type="button" class="btn-ai btn-block" data-action="ai-generate-sop" data-calc="active">
          ${icon('clipboard-list', { size: 15 })} Generate Bench SOP
        </button>
        <button type="button" class="btn-ai btn-block" data-action="ai-explain-normality">
          ${icon('shield', { size: 15 })} Explain n-Factor &amp; Safety
        </button>
        <button type="button" class="btn-ai btn-block" data-action="ai-history-insights">
          ${icon('history', { size: 15 })} Analyze History Insights
        </button>
        <div class="callout callout-info" style="margin-top:6px;">
          ${icon('info', { size: 15 })}
          <span style="font-size:0.79rem;">Zero hallucinated math: LaboraX runs all masses &amp; MWs through deterministic Decimal / IUPAC engines. Add <code>GEMINI_API_KEY</code> in Render to enable Gemini 2.5 Flash prose replies.</span>
        </div>
      </aside>
    </div>
  `;
}

export function renderInlineResultPanel(result, calcType) {
  if (calcType === 'molarity' || calcType === 'normality') {
    return renderInlineSolutionResult(result, calcType);
  }
  if (calcType === 'mass') {
    const tiles = [
      { unit: 'ug', label: 'Micrograms', pill: 'µg', value: formatConversionValue(result.ug) },
      { unit: 'mg', label: 'Milligrams', pill: 'mg', value: formatConversionValue(result.mg) },
      { unit: 'g', label: 'Grams (SI)', pill: 'g', value: formatConversionValue(result.g) },
      { unit: 'kg', label: 'Kilograms', pill: 'kg', value: formatConversionValue(result.kg) },
    ];
    return `
      <div class="card-header" style="margin-bottom:12px;">
        <h3 class="card-title">Converted Equivalents</h3>
        <span class="badge badge-verified">Input: ${escapeHtml(formatConversionValue(result.input_value))} ${escapeHtml(massUnitDisplay(result.input_unit))}</span>
      </div>
      <div class="grid-4" style="margin-bottom: 16px;">
        ${tiles
          .map(
            (t) => `
          <div class="result-tile${result.input_unit === t.unit ? ' active' : ''}">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
              <span style="font-size:0.82rem; color:var(--text-secondary);">${escapeHtml(t.label)}</span>
              <span class="result-unit-pill">${escapeHtml(t.pill)}</span>
            </div>
            <div class="result-value mono" style="font-size:1.35rem; font-weight:700;">${escapeHtml(t.value)}</div>
          </div>`
          )
          .join('')}
      </div>
      <div class="btn-row">
        <button type="button" class="btn btn-soft btn-sm" data-action="copy-result" data-calc="mass">${icon('copy', { size: 15 })} Copy Results</button>
        <button type="button" class="btn btn-outline btn-sm" data-action="save-result" data-calc="mass">${icon('bookmark', { size: 15 })} Save Calculation</button>
        <button type="button" class="btn btn-outline btn-sm" data-action="view-full-report" data-calc="mass">${icon('eye', { size: 15 })} Full Report</button>
      </div>
    `;
  }
  const tiles = [
    { unit: 'uL', label: 'Microliters', pill: 'µL', value: formatConversionValue(result.uL) },
    { unit: 'mL', label: 'Milliliters', pill: 'mL', value: formatConversionValue(result.mL) },
    { unit: 'L', label: 'Liters (SI)', pill: 'L', value: formatConversionValue(result.L) },
  ];
  return `
    <div class="card-header" style="margin-bottom:12px;">
      <h3 class="card-title">Converted Equivalents</h3>
      <span class="badge badge-verified">Input: ${escapeHtml(formatConversionValue(result.input_value))} ${escapeHtml(volumeUnitDisplay(result.input_unit))}</span>
    </div>
    <div class="grid-3" style="margin-bottom: 16px;">
      ${tiles
        .map(
          (t) => `
        <div class="result-tile${result.input_unit === t.unit ? ' active' : ''}">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
            <span style="font-size:0.82rem; color:var(--text-secondary);">${escapeHtml(t.label)}</span>
            <span class="result-unit-pill">${escapeHtml(t.pill)}</span>
          </div>
          <div class="result-value mono" style="font-size:1.45rem; font-weight:700;">${escapeHtml(t.value)}</div>
        </div>`
        )
        .join('')}
    </div>
    <div class="btn-row">
      <button type="button" class="btn btn-soft btn-sm" data-action="copy-result" data-calc="volume">${icon('copy', { size: 15 })} Copy Result</button>
      <button type="button" class="btn btn-outline btn-sm" data-action="save-result" data-calc="volume">${icon('bookmark', { size: 15 })} Save Calculation</button>
      <button type="button" class="btn btn-outline btn-sm" data-action="view-full-report" data-calc="volume">${icon('eye', { size: 15 })} Full Report</button>
    </div>
  `;
}

export { renderStepsBlock };
