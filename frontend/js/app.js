/**
 * LaboraX application controller — hash router, event delegation, modals, toasts, and live search.
 * 100% offline-capable ES6 modules, zero external dependencies.
 */

import {
  state,
  initStore,
  getAllChemicals,
  getChemicalById,
  setChemicalOverride,
  clearChemicalOverride,
  runCalculation,
  saveCalculationToHistory,
  updateHistoryEntry,
  deleteHistoryEntry,
  clearAllHistory,
  saveTemplateFromResult,
  removeTemplate,
  toggleFavorite,
  addCustomChemical,
  saveSettings,
  applyChemicalToCalculator,
  loadInputsIntoCalculator,
  refreshBackendStatus,
  runAiParse,
  runAiChat,
  runAiExplainReagent,
  runAiProtocol,
  runAiEstimateFormula,
  runAiInsights,
  clearAiChat,
} from './modules/store.js';
import {
  renderAppShell,
  renderSearchDropdownHtml,
  renderChemicalCardsHtml,
  renderHistoryListHtml,
  renderTemplatesListHtml,
  renderInlineResultPanel,
  renderStepsBlock,
  renderFormulaResultHtml,
  renderParsedProblemCard,
  filterChemicals,
  filterHistory,
} from './modules/views.js';
import { buildCopyText, getNFactorHint, formatFixedTrim } from './modules/math.js';
import { exportCalculationPdf, exportProtocolPdf } from './modules/pdf.js';
import { icon } from './modules/icons.js';
import {
  escapeHtml,
  copyToClipboard,
  calcTypeRoute,
  normalizeVolumeUnit,
  normalizeMassUnit,
} from './modules/utils.js';

const appEl = document.getElementById('app');
const modalRoot = document.getElementById('modal-root');
const toastRoot = document.getElementById('toast-root');

function parseRoute() {
  const raw = window.location.hash || '#/home';
  const cleaned = raw.replace(/^#\/?/, '');
  const parts = cleaned.split('/').filter(Boolean);
  if (!parts.length) return { name: 'home', param: null };
  const name = parts[0].toLowerCase();
  const allowed = new Set([
    'home',
    'calculators',
    'molarity',
    'normality',
    'mass',
    'volume',
    'results',
    'database',
    'chemical',
    'history',
    'templates',
    'ai',
    'profile',
  ]);
  if (!allowed.has(name)) return { name: 'home', param: null };
  return { name, param: parts[1] ? decodeURIComponent(parts[1]) : null };
}

function navigate(hash) {
  if (window.location.hash === hash) {
    render();
  } else {
    window.location.hash = hash;
  }
}

function render() {
  const route = parseRoute();
  appEl.innerHTML = renderAppShell(route.name, state, route.param);
  closeAllDropdowns();
  window.scrollTo({ top: 0, behavior: 'instant' in window ? 'instant' : 'auto' });
}

function showToast(message, type = 'success') {
  const toast = document.createElement('div');
  toast.className = `toast ${type === 'error' ? 'toast-error' : 'toast-success'}`;
  toast.setAttribute('role', 'status');
  toast.innerHTML = `
    ${icon(type === 'error' ? 'warning' : 'check-circle', { size: 16 })}
    <span>${escapeHtml(message)}</span>
  `;
  toastRoot.appendChild(toast);
  window.setTimeout(() => {
    toast.style.opacity = '0';
    window.setTimeout(() => toast.remove(), 220);
  }, 3200);
}

function openModal({ title, bodyHtml, footerHtml = '', size = '' }) {
  modalRoot.innerHTML = `
    <div class="modal-backdrop" data-action="close-modal-backdrop" role="dialog" aria-modal="true" aria-label="${escapeHtml(title)}">
      <div class="modal-card${size ? ` ${escapeHtml(size)}` : ''}">
        <div class="modal-header">
          <h3 class="card-title">${escapeHtml(title)}</h3>
          <button type="button" class="btn-icon" data-action="close-modal" aria-label="Close modal">${icon('close', { size: 18 })}</button>
        </div>
        <div class="modal-body">${bodyHtml}</div>
        ${footerHtml ? `<div class="modal-footer">${footerHtml}</div>` : ''}
      </div>
    </div>
  `;
  const focusable = modalRoot.querySelector('input, select, textarea, button.btn-primary');
  if (focusable) {
    window.setTimeout(() => focusable.focus(), 20);
  }
}

function closeModal() {
  modalRoot.innerHTML = '';
}

function closeAllDropdowns() {
  document.querySelectorAll('.search-dropdown').forEach((el) => {
    el.hidden = true;
    el.innerHTML = '';
  });
}

function getResultForAction(calcKey) {
  if (calcKey === 'active') return state.activeResult || state.inlineResults.molarity;
  return state.inlineResults[calcKey] || state.activeResult;
}

/* ---- Modals ---- */
function openChemicalPickerModal(targetCalc) {
  const list = getAllChemicals();
  const bodyHtml = `
    <div class="form-group">
      <label class="search-pill" style="width:100%; max-width:none;">
        ${icon('search', { size: 16 })}
        <input type="search" id="picker-search-input" placeholder="Search name, formula, or CAS…" autocomplete="off" />
      </label>
    </div>
    <div class="list-stack" id="picker-results" data-target="${escapeHtml(targetCalc)}" style="max-height:340px; overflow-y:auto;">
      ${renderPickerRows(list, targetCalc)}
    </div>
  `;
  openModal({
    title: `Select Chemical for ${targetCalc === 'normality' ? 'Normality' : 'Molarity'}`,
    bodyHtml,
    footerHtml: `<button type="button" class="btn btn-outline" data-action="close-modal">Cancel</button>`,
  });
}

function renderPickerRows(list, targetCalc) {
  if (!list.length) {
    return `<div class="empty-state" style="padding:20px;">No matching reagents found.</div>`;
  }
  return list
    .map(
      (c) => `
    <button type="button" class="list-row" style="width:100%; text-align:left; background:var(--surface); cursor:pointer;" data-action="pick-chemical" data-id="${escapeHtml(c.id)}" data-target="${escapeHtml(targetCalc)}">
      <span style="flex:1; min-width:0;">
        <strong style="display:block; font-size:0.93rem;">${escapeHtml(c.name)}</strong>
        <span class="mono" style="font-size:0.8rem; color:var(--text-secondary);">
          ${escapeHtml(c.formula_display)} · MW ${escapeHtml(formatFixedTrim(c.molecular_weight, 4))}${c.n_factor ? ` · n=${escapeHtml(formatFixedTrim(c.n_factor, 2))}` : ''}${c.cas_number ? ` · CAS ${escapeHtml(c.cas_number)}` : ''}
        </span>
      </span>
      <span class="badge ${c.is_custom ? 'badge-muted' : 'badge-verified'}">${escapeHtml(c.source_name || 'IUPAC')}</span>
    </button>`
    )
    .join('');
}

function openSaveModal(result) {
  if (!result) return;
  const defaultTitle =
    result.calc_type === 'molarity'
      ? `${result.chemical_name} ${result.molarity} M Solution`
      : result.calc_type === 'normality'
        ? `${result.chemical_name} ${result.normality} N (n=${result.n_factor})`
        : result.calc_type === 'mass'
          ? `Mass Convert ${result.input_value} ${result.input_unit}`
          : `Volume Convert ${result.input_value} ${result.input_unit}`;

  openModal({
    title: 'Save Calculation',
    bodyHtml: `
      <form id="save-calc-form" novalidate>
        <div class="form-group">
          <label class="form-label" for="save-title">Calculation Title</label>
          <input class="input" id="save-title" name="title" type="text" value="${escapeHtml(defaultTitle)}" maxlength="200" required />
        </div>
        <div class="form-group">
          <label class="form-label" for="save-notes">Lab Notes (Optional)</label>
          <textarea class="textarea" id="save-notes" name="notes" rows="3" placeholder="Solvent, pH adjustment, lot number, preparation notes…"></textarea>
        </div>
        <label class="settings-row" style="padding:10px 0 0; border:0; cursor:pointer;">
          <span style="font-size:0.88rem; color:var(--text-secondary);">Also save as a reusable template</span>
          <input type="checkbox" id="save-as-template" name="save_template" />
        </label>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-outline" data-action="close-modal">Cancel</button>
      <button type="submit" form="save-calc-form" class="btn btn-primary">${icon('bookmark', { size: 15 })} Save</button>
    `,
  });
  modalRoot.dataset.pendingSaveCalc = result.calc_type === 'active' ? 'active' : result.calc_type;
}

function openAddChemicalModal() {
  openModal({
    title: 'Add Custom Chemical',
    bodyHtml: `
      <form id="add-chem-form" novalidate>
        <div class="form-row-2">
          <div class="form-group">
            <label class="form-label" for="cc-name">Chemical Name *</label>
            <input class="input" id="cc-name" name="name" type="text" placeholder="e.g., HEPES Buffer" required />
          </div>
          <div class="form-group">
            <label class="form-label" for="cc-short">Short Name</label>
            <input class="input" id="cc-short" name="short_name" type="text" placeholder="e.g., HEPES" />
          </div>
        </div>
        <div class="form-row-2">
          <div class="form-group">
            <label class="form-label" for="cc-formula">Molecular Formula *</label>
            <div style="display:flex; gap:6px;">
              <input class="input mono" id="cc-formula" name="formula" type="text" placeholder="e.g., C8H18N2O4S" required />
              <button type="button" class="btn-ai" data-action="cc-estimate-formula" title="Estimate MW from Formula" style="white-space:nowrap;">${icon('sparkles', { size: 14 })} Est. MW</button>
            </div>
          </div>
          <div class="form-group">
            <label class="form-label" for="cc-cas">CAS Number</label>
            <input class="input mono" id="cc-cas" name="cas_number" type="text" placeholder="e.g., 7365-45-9" />
          </div>
        </div>
        <div id="cc-formula-preview" style="display:none; margin-bottom:10px;"></div>
        <div class="form-row-3">
          <div class="form-group">
            <label class="form-label" for="cc-mw">Molecular Weight *</label>
            <input class="input mono" id="cc-mw" name="molecular_weight" type="number" step="any" min="0.0001" placeholder="238.30" required />
          </div>
          <div class="form-group">
            <label class="form-label" for="cc-nf">n-factor (opt.)</label>
            <input class="input input-amber mono" id="cc-nf" name="n_factor" type="number" step="any" min="0.0001" placeholder="1" />
          </div>
          <div class="form-group">
            <label class="form-label" for="cc-cat">Category</label>
            <input class="input" id="cc-cat" name="category" type="text" value="Custom Reagents" />
          </div>
        </div>
        <div class="form-group">
          <label class="form-label" for="cc-desc">Notes / Description</label>
          <input class="input" id="cc-desc" name="description" type="text" placeholder="Storage or preparation note…" />
        </div>
        <div id="add-chem-error" class="callout callout-warning" style="display:none;"></div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-outline" data-action="close-modal">Cancel</button>
      <button type="submit" form="add-chem-form" class="btn btn-primary">${icon('plus', { size: 15 })} Add Reagent</button>
    `,
  });
}

function openEditHistoryModal(entry) {
  if (!entry) return;
  openModal({
    title: 'Edit History Entry',
    bodyHtml: `
      <form id="edit-history-form" data-id="${escapeHtml(entry.id)}" novalidate>
        <div class="form-group">
          <label class="form-label" for="eh-title">Title</label>
          <input class="input" id="eh-title" name="title" type="text" value="${escapeHtml(entry.title)}" maxlength="200" required />
        </div>
        <div class="form-group">
          <label class="form-label" for="eh-notes">Lab Notes</label>
          <textarea class="textarea" id="eh-notes" name="notes" rows="3">${escapeHtml(entry.notes || '')}</textarea>
        </div>
      </form>
    `,
    footerHtml: `
      <button type="button" class="btn btn-danger-soft" data-action="delete-single-history" data-id="${escapeHtml(entry.id)}">${icon('trash', { size: 14 })} Delete</button>
      <button type="button" class="btn btn-outline" data-action="history-reuse" data-id="${escapeHtml(entry.id)}">${icon('reuse', { size: 14 })} Reopen in Calc</button>
      <button type="submit" form="edit-history-form" class="btn btn-primary">Save Changes</button>
    `,
  });
}

function openConfirmClearHistoryModal() {
  openModal({
    title: 'Delete All Calculation History?',
    bodyHtml: `<p style="color:var(--text-secondary); margin:0;">This will permanently remove <strong>${state.history.length}</strong> recorded calculations from your current workspace${state.connection.dbConnected ? ' and connected MySQL database' : ''}. Saved templates will not be affected.</p>`,
    footerHtml: `
      <button type="button" class="btn btn-outline" data-action="close-modal">Cancel</button>
      <button type="button" class="btn btn-danger-soft" data-action="confirm-clear-history-yes">${icon('trash', { size: 15 })} Yes, Delete All</button>
    `,
  });
}

function openConfirmDeleteTemplateModal(id) {
  const tpl = state.templates.find((t) => String(t.id) === String(id));
  if (!tpl) return;
  openModal({
    title: 'Delete Saved Template?',
    bodyHtml: `<p style="color:var(--text-secondary); margin:0;">Remove template <strong>${escapeHtml(tpl.name)}</strong> from your saved library?</p>`,
    footerHtml: `
      <button type="button" class="btn btn-outline" data-action="close-modal">Cancel</button>
      <button type="button" class="btn btn-danger-soft" data-action="delete-template-yes" data-id="${escapeHtml(tpl.id)}">${icon('trash', { size: 15 })} Delete Template</button>
    `,
  });
}

/* ---- Inline error helper ---- */
function showInlineError(elId, message) {
  const el = document.getElementById(elId);
  if (!el) return;
  if (!message) {
    el.style.display = 'none';
    el.innerHTML = '';
    return;
  }
  el.style.display = 'flex';
  el.innerHTML = `${icon('warning', { size: 16 })} <span>${escapeHtml(message)}</span>`;
}

/* ---- Global delegated click handler ---- */
document.addEventListener('click', async (event) => {
  // Close search dropdown when clicking outside search boxes
  if (!event.target.closest('.search-wrap') && !event.target.closest('.home-search-card')) {
    closeAllDropdowns();
  }

  const target = event.target.closest('[data-action]');
  if (!target) {
    if (event.target.closest('.search-result-item')) {
      closeAllDropdowns();
    }
    return;
  }

  const action = target.dataset.action;

  if (action === 'close-modal') {
    closeModal();
    return;
  }
  if (action === 'close-modal-backdrop' && event.target === target) {
    closeModal();
    return;
  }

  if (action === 'open-chem-picker') {
    openChemicalPickerModal(target.dataset.target || 'molarity');
    return;
  }

  if (action === 'pick-chemical') {
    const chem = getChemicalById(target.dataset.id);
    const calcType = target.dataset.target || 'molarity';
    if (chem) {
      applyChemicalToCalculator(chem, calcType);
      closeModal();
      showToast(`Loaded ${chem.name} (${chem.formula_display})`);
      render();
    }
    return;
  }

  if (action === 'use-chem') {
    const chem = getChemicalById(target.dataset.id);
    const calcType = target.dataset.target || 'molarity';
    if (chem) {
      applyChemicalToCalculator(chem, calcType);
      showToast(`Loaded ${chem.name} into ${calcType === 'normality' ? 'Normality' : 'Molarity'} Calculator`);
      navigate(calcType === 'normality' ? '#/normality' : '#/molarity');
    }
    return;
  }

  if (action === 'toggle-favorite') {
    event.preventDefault();
    const isFav = await toggleFavorite(target.dataset.id);
    showToast(isFav ? 'Added to favorites' : 'Removed from favorites');
    render();
    return;
  }

  if (action === 'clear-override') {
    clearChemicalOverride(target.dataset.id);
    showToast('Reset to verified reference values');
    render();
    return;
  }

  if (action === 'reset-calc') {
    const calcType = target.dataset.calc;
    const defVol = state.settings.defaultVolumeUnit || 'mL';
    if (calcType === 'molarity') {
      state.drafts.molarity = {
        chemical_id: 1,
        chemical_name: 'Sodium Chloride',
        molecular_formula: 'NaCl',
        molecular_weight: '58.44',
        molarity: '0.1',
        volume: '500',
        volume_unit: defVol,
        override_note: '',
      };
      state.inlineResults.molarity = await runCalculation('molarity', state.drafts.molarity);
    } else if (calcType === 'normality') {
      state.drafts.normality = {
        chemical_id: 3,
        chemical_name: 'Sulfuric Acid',
        molecular_formula: 'H₂SO₄',
        molecular_weight: '98.08',
        normality: '0.5',
        n_factor: '2',
        volume: '250',
        volume_unit: defVol,
        override_note: '',
      };
      state.inlineResults.normality = await runCalculation('normality', state.drafts.normality);
    } else if (calcType === 'mass') {
      state.drafts.mass = { value: '250', unit: 'mg' };
      state.inlineResults.mass = await runCalculation('mass', state.drafts.mass);
    } else if (calcType === 'volume') {
      state.drafts.volume = { value: '50', unit: defVol };
      state.inlineResults.volume = await runCalculation('volume', state.drafts.volume);
    }
    showToast('Calculator reset to defaults');
    render();
    return;
  }

  if (action === 'copy-result') {
    const result = getResultForAction(target.dataset.calc);
    const ok = await copyToClipboard(buildCopyText(result));
    showToast(ok ? 'Calculation copied to clipboard' : 'Could not copy to clipboard', ok ? 'success' : 'error');
    return;
  }

  if (action === 'save-result') {
    const result = getResultForAction(target.dataset.calc);
    if (result) {
      state.activeResult = result;
      openSaveModal(result);
    }
    return;
  }

  if (action === 'view-full-report') {
    const result = getResultForAction(target.dataset.calc);
    if (result) {
      state.activeResult = result;
      navigate('#/results');
    }
    return;
  }

  if (action === 'export-pdf') {
    const result = getResultForAction(target.dataset.calc);
    if (result) {
      state.activeResult = result;
      if (parseRoute().name !== 'results') {
        navigate('#/results');
        window.setTimeout(() => exportCalculationPdf(result, state.settings), 140);
      } else {
        exportCalculationPdf(result, state.settings);
      }
    }
    return;
  }

  if (action === 'open-add-chemical') {
    openAddChemicalModal();
    return;
  }

  if (action === 'db-category') {
    state.filters.databaseCategory = target.dataset.category || 'All';
    document.querySelectorAll('[data-action="db-category"]').forEach((chip) => {
      chip.classList.toggle('active', chip.dataset.category === state.filters.databaseCategory);
    });
    const filtered = filterChemicals(state);
    const grid = document.getElementById('db-grid');
    const label = document.getElementById('db-count-label');
    if (grid) grid.innerHTML = renderChemicalCardsHtml(filtered);
    if (label) label.textContent = `Showing ${filtered.length} of ${getAllChemicals().length} reagents`;
    return;
  }

  if (action === 'history-filter') {
    state.filters.historyType = target.dataset.type || 'all';
    document.querySelectorAll('[data-action="history-filter"]').forEach((chip) => {
      chip.classList.toggle('active', chip.dataset.type === state.filters.historyType);
    });
    const container = document.getElementById('history-content');
    if (container) container.innerHTML = renderHistoryListHtml(filterHistory(state));
    return;
  }

  if (action === 'history-view') {
    const entry = state.history.find((h) => String(h.id) === String(target.dataset.id));
    if (entry) {
      state.activeResult = {
        ...entry.result_json,
        calc_type: entry.calc_type,
        steps: entry.steps_json?.length ? entry.steps_json : entry.result_json?.steps || [],
        notes: entry.notes,
        created_at: entry.created_at,
      };
      navigate('#/results');
    }
    return;
  }

  if (action === 'history-reuse') {
    const entry = state.history.find((h) => String(h.id) === String(target.dataset.id));
    if (entry) {
      closeModal();
      loadInputsIntoCalculator(entry.calc_type, entry.inputs_json);
      showToast(`Loaded "${entry.title}"`);
      navigate(calcTypeRoute(entry.calc_type));
    }
    return;
  }

  if (action === 'history-edit') {
    const entry = state.history.find((h) => String(h.id) === String(target.dataset.id));
    if (entry) openEditHistoryModal(entry);
    return;
  }

  if (action === 'delete-single-history') {
    await deleteHistoryEntry(target.dataset.id);
    closeModal();
    showToast('History entry deleted');
    render();
    return;
  }

  if (action === 'confirm-clear-history') {
    openConfirmClearHistoryModal();
    return;
  }

  if (action === 'confirm-clear-history-yes') {
    await clearAllHistory();
    closeModal();
    showToast('Calculation history cleared');
    render();
    return;
  }

  if (action === 'load-template') {
    const tpl = state.templates.find((t) => String(t.id) === String(target.dataset.id));
    if (tpl) {
      loadInputsIntoCalculator(tpl.calc_type, tpl.inputs_json);
      showToast(`Template "${tpl.name}" loaded`);
      navigate(calcTypeRoute(tpl.calc_type));
    }
    return;
  }

  if (action === 'confirm-delete-template') {
    openConfirmDeleteTemplateModal(target.dataset.id);
    return;
  }

  if (action === 'delete-template-yes') {
    await removeTemplate(target.dataset.id);
    closeModal();
    showToast('Template removed');
    render();
    return;
  }

  if (action === 'test-connection') {
    target.disabled = true;
    const origHtml = target.innerHTML;
    target.innerHTML = 'Checking…';
    const conn = await refreshBackendStatus({ syncData: true });
    target.disabled = false;
    target.innerHTML = origHtml;
    if (conn.dbConnected) {
      showToast('Connected to FastAPI and MySQL!');
    } else if (conn.apiConnected) {
      showToast('FastAPI online, MySQL offline — using local storage');
    } else {
      showToast('Backend unreachable — offline mode active');
    }
    render();
    return;
  }

  /* ---- AI Lab Assistant Actions ---- */
  if (action === 'ai-tab') {
    state.aiTab = target.dataset.tab || 'chat';
    render();
    return;
  }

  if (action === 'home-ai-chip') {
    const q = target.dataset.query || '';
    state.aiTab = 'chat';
    navigate('#/ai');
    if (q) {
      await runAiChat(q);
      render();
      scrollAiChatBottom();
    }
    return;
  }

  if (action === 'ai-quick-prompt') {
    const q = target.dataset.query || '';
    if (q) {
      await runAiChat(q);
      render();
      scrollAiChatBottom();
    }
    return;
  }

  if (action === 'ai-solver-chip') {
    const q = target.dataset.query || '';
    const input = document.getElementById('ai-solver-input');
    if (input) input.value = q;
    if (q) {
      const parsed = await runAiParse(q);
      const out = document.getElementById('ai-solver-output');
      if (out) {
        out.innerHTML = parsed.parsed
          ? renderParsedProblemCard(parsed)
          : `<div class="callout callout-info" style="margin-top:14px;">${icon('info', { size: 16 })}<span>${escapeHtml(parsed.explanation)}</span></div>`;
      }
    }
    return;
  }

  if (action === 'ai-formula-chip') {
    const f = target.dataset.formula || '';
    const input = document.getElementById('ai-formula-input');
    if (input) input.value = f;
    await handleFormulaEstimate(f, 'ai-formula-output', 'ai-formula-error');
    return;
  }

  if (action === 'ai-open-parsed') {
    const parsed = state.aiLastParsed;
    if (parsed && parsed.parsed && parsed.inputs) {
      loadInputsIntoCalculator(parsed.calc_type, parsed.inputs);
      showToast(`Loaded into ${parsed.calc_type} calculator`);
      navigate(calcTypeRoute(parsed.calc_type));
    }
    return;
  }

  if (action === 'ai-copy-msg') {
    const msg = (state.aiChat || []).find((m) => String(m.id) === String(target.dataset.id));
    if (msg) {
      const ok = await copyToClipboard(msg.content);
      showToast(ok ? 'AI reply copied' : 'Could not copy reply', ok ? 'success' : 'error');
    }
    return;
  }

  if (action === 'ai-clear-chat') {
    openModal({
      title: 'Clear AI Chat History?',
      bodyHtml: `<p style="color:var(--text-secondary); margin:0;">Clear all <strong>${(state.aiChat || []).length}</strong> local AI chat messages from this device?</p>`,
      footerHtml: `
        <button type="button" class="btn btn-outline" data-action="close-modal">Cancel</button>
        <button type="button" class="btn btn-danger-soft" data-action="ai-clear-chat-yes">${icon('trash', { size: 15 })} Clear Chat</button>
      `,
    });
    return;
  }

  if (action === 'ai-clear-chat-yes') {
    clearAiChat();
    closeModal();
    showToast('AI chat cleared');
    render();
    return;
  }

  if (action === 'ai-explain-normality') {
    const d = state.drafts.normality;
    const chem = d.chemical_id ? getChemicalById(d.chemical_id) : null;
    const info = await runAiExplainReagent({
      name: d.chemical_name || 'Reagent',
      formula: d.molecular_formula || '',
      molecular_weight: chem ? Number(chem.original_molecular_weight ?? chem.molecular_weight) : (Number(d.molecular_weight) || null),
      n_factor: chem && chem.original_n_factor != null ? Number(chem.original_n_factor) : (Number(d.n_factor) || null),
      override_mw: Number(d.molecular_weight) || null,
      override_n_factor: Number(d.n_factor) || null,
      calc_type: 'normality',
    });
    openAiExplainModal(info);
    return;
  }

  if (action === 'ai-explain-chemical') {
    const chem = getChemicalById(target.dataset.id);
    if (chem) {
      const info = await runAiExplainReagent({
        name: chem.name,
        formula: chem.formula_display || chem.formula,
        molecular_weight: Number(chem.original_molecular_weight ?? chem.molecular_weight),
        n_factor: chem.original_n_factor != null ? Number(chem.original_n_factor) : (chem.n_factor != null ? Number(chem.n_factor) : null),
        override_mw: chem.has_override ? Number(chem.molecular_weight) : null,
        override_n_factor: chem.has_override && chem.n_factor != null ? Number(chem.n_factor) : null,
        calc_type: 'chemical',
      });
      openAiExplainModal(info);
    }
    return;
  }

  if (action === 'ai-generate-sop') {
    const result = getResultForAction(target.dataset.calc || 'active');
    if (!result) {
      showToast('Run a calculation first to generate an SOP.', 'error');
      return;
    }
    const sop = await runAiProtocol(result);
    state._activeSop = sop;
    openAiSopModal(sop);
    return;
  }

  if (action === 'ai-sop-copy') {
    const sop = state._activeSop;
    if (sop) {
      const txt = [
        sop.title,
        `Objective: ${sop.objective}`,
        `Reagents: ${sop.reagents_summary}`,
        '',
        'Glassware & Equipment:',
        ...(sop.glassware || []).map((g) => `- ${g}`),
        '',
        'Procedure:',
        ...(sop.steps || []).map((s, i) => `${i + 1}. ${s}`),
        '',
        'Safety & SDS Notes:',
        ...(sop.safety_notes || []).map((s) => `- ${s}`),
        '',
        'Storage:',
        ...(sop.storage_notes || []).map((s) => `- ${s}`),
        '',
        sop.disclaimer || '',
      ].join('\n');
      const ok = await copyToClipboard(txt);
      showToast(ok ? 'Bench SOP copied to clipboard' : 'Could not copy SOP', ok ? 'success' : 'error');
    }
    return;
  }

  if (action === 'ai-sop-print') {
    if (state._activeSop) {
      closeModal();
      exportProtocolPdf(state._activeSop, state.settings);
    }
    return;
  }

  if (action === 'ai-history-insights') {
    const insights = await runAiInsights();
    openAiInsightsModal(insights);
    return;
  }

  if (action === 'cc-estimate-formula') {
    const formulaVal = document.getElementById('cc-formula')?.value || '';
    const preview = document.getElementById('cc-formula-preview');
    try {
      showInlineError('add-chem-error', '');
      const data = await runAiEstimateFormula(formulaVal);
      const mwInput = document.getElementById('cc-mw');
      const catInput = document.getElementById('cc-cat');
      if (mwInput) mwInput.value = String(data.molecular_weight);
      if (catInput && data.suggested_category) catInput.value = data.suggested_category;
      if (preview) {
        preview.style.display = 'block';
        preview.innerHTML = renderFormulaResultHtml(data);
      }
      showToast(`Estimated MW: ${data.molecular_weight} g/mol`);
    } catch (err) {
      showInlineError('add-chem-error', err.message || 'Could not parse formula.');
    }
  }
});

/* ---- Global delegated submit handler ---- */
document.addEventListener('submit', async (event) => {
  const form = event.target;

  if (form.id === 'molarity-form') {
    event.preventDefault();
    const fd = new FormData(form);
    const payload = {
      chemical_name: String(fd.get('chemical_name') || '').trim(),
      molecular_formula: String(fd.get('molecular_formula') || '').trim(),
      molecular_weight: String(fd.get('molecular_weight') || ''),
      molarity: String(fd.get('molarity') || ''),
      volume: String(fd.get('volume') || ''),
      volume_unit: normalizeVolumeUnit(fd.get('volume_unit')),
    };
    state.drafts.molarity = { ...state.drafts.molarity, ...payload };

    try {
      showInlineError('molarity-error', '');
      const result = await runCalculation('molarity', payload);
      const panel = document.getElementById('molarity-result-panel');
      const stepsPanel = document.getElementById('molarity-steps-panel');
      if (panel) panel.innerHTML = renderInlineResultPanel(result, 'molarity');
      if (stepsPanel) stepsPanel.innerHTML = renderStepsBlock(result);
      showToast(`Required mass: ${formatFixedTrim(result.mass_g, 4)} g`);
    } catch (err) {
      showInlineError('molarity-error', err.message || 'Check input values.');
    }
    return;
  }

  if (form.id === 'normality-form') {
    event.preventDefault();
    const fd = new FormData(form);
    const payload = {
      chemical_name: String(fd.get('chemical_name') || '').trim(),
      molecular_formula: String(fd.get('molecular_formula') || '').trim(),
      molecular_weight: String(fd.get('molecular_weight') || ''),
      normality: String(fd.get('normality') || ''),
      n_factor: String(fd.get('n_factor') || ''),
      volume: String(fd.get('volume') || ''),
      volume_unit: normalizeVolumeUnit(fd.get('volume_unit')),
    };
    state.drafts.normality = { ...state.drafts.normality, ...payload };

    try {
      showInlineError('normality-error', '');
      const result = await runCalculation('normality', payload);
      const panel = document.getElementById('normality-result-panel');
      const stepsPanel = document.getElementById('normality-steps-panel');
      if (panel) panel.innerHTML = renderInlineResultPanel(result, 'normality');
      if (stepsPanel) stepsPanel.innerHTML = renderStepsBlock(result);
      showToast(`Required mass: ${formatFixedTrim(result.mass_g, 4)} g (Eq. Wt. ${formatFixedTrim(result.equivalent_weight, 2)})`);
    } catch (err) {
      showInlineError('normality-error', err.message || 'Check input values.');
    }
    return;
  }

  if (form.id === 'mass-form') {
    event.preventDefault();
    const fd = new FormData(form);
    const payload = {
      value: String(fd.get('value') || ''),
      unit: normalizeMassUnit(fd.get('unit')),
    };
    state.drafts.mass = { ...payload };
    try {
      showInlineError('mass-error', '');
      const result = await runCalculation('mass', payload);
      const panel = document.getElementById('mass-result-panel');
      const stepsPanel = document.getElementById('mass-steps-panel');
      if (panel) panel.innerHTML = renderInlineResultPanel(result, 'mass');
      if (stepsPanel) stepsPanel.innerHTML = renderStepsBlock(result);
    } catch (err) {
      showInlineError('mass-error', err.message || 'Enter a non-negative mass value.');
    }
    return;
  }

  if (form.id === 'volume-form') {
    event.preventDefault();
    const fd = new FormData(form);
    const payload = {
      value: String(fd.get('value') || ''),
      unit: normalizeVolumeUnit(fd.get('unit')),
    };
    state.drafts.volume = { ...payload };
    try {
      showInlineError('volume-error', '');
      const result = await runCalculation('volume', payload);
      const panel = document.getElementById('volume-result-panel');
      const stepsPanel = document.getElementById('volume-steps-panel');
      if (panel) panel.innerHTML = renderInlineResultPanel(result, 'volume');
      if (stepsPanel) stepsPanel.innerHTML = renderStepsBlock(result);
    } catch (err) {
      showInlineError('volume-error', err.message || 'Enter a non-negative volume value.');
    }
    return;
  }

  if (form.id === 'override-form') {
    event.preventDefault();
    const chemId = form.dataset.chemId;
    const fd = new FormData(form);
    const mw = Number(fd.get('molecular_weight'));
    const nfRaw = String(fd.get('n_factor') || '').trim();
    const nf = nfRaw === '' ? undefined : Number(nfRaw);

    if (!Number.isFinite(mw) || mw <= 0) {
      showToast('Molecular weight must be greater than 0.', 'error');
      return;
    }
    if (nf !== undefined && (!Number.isFinite(nf) || nf <= 0)) {
      showToast('n-factor must be greater than 0.', 'error');
      return;
    }

    setChemicalOverride(chemId, { molecular_weight: mw, n_factor: nf });
    showToast('Session override applied (verified DB record untouched)');
    render();
    return;
  }

  if (form.id === 'save-calc-form') {
    event.preventDefault();
    const fd = new FormData(form);
    const title = String(fd.get('title') || '').trim();
    const notes = String(fd.get('notes') || '').trim();
    const alsoTemplate = form.querySelector('#save-as-template')?.checked;
    const result = state.activeResult;
    if (!result) {
      closeModal();
      return;
    }
    const { synced } = await saveCalculationToHistory(result, { title, notes });
    if (alsoTemplate) {
      await saveTemplateFromResult(result, title || 'Saved Template');
    }
    closeModal();
    showToast(synced ? 'Saved to History & MySQL' : 'Saved locally to History (Offline)');
    return;
  }

  if (form.id === 'add-chem-form') {
    event.preventDefault();
    const fd = new FormData(form);
    const name = String(fd.get('name') || '').trim();
    const formula = String(fd.get('formula') || '').trim();
    const mw = Number(fd.get('molecular_weight'));
    const nfRaw = String(fd.get('n_factor') || '').trim();
    if (!name || !formula || !Number.isFinite(mw) || mw <= 0) {
      showInlineError('add-chem-error', 'Please enter name, molecular formula, and molecular weight (> 0).');
      return;
    }
    const { item, synced } = await addCustomChemical({
      name,
      short_name: fd.get('short_name'),
      formula,
      cas_number: fd.get('cas_number'),
      category: fd.get('category') || 'Custom Reagents',
      description: fd.get('description'),
      molecular_weight: mw,
      n_factor: nfRaw ? Number(nfRaw) : null,
    });
    closeModal();
    showToast(synced ? `Added ${item.name} to MySQL` : `Added ${item.name} locally`);
    render();
    return;
  }

  if (form.id === 'edit-history-form') {
    event.preventDefault();
    const fd = new FormData(form);
    await updateHistoryEntry(form.dataset.id, {
      title: String(fd.get('title') || '').trim(),
      notes: String(fd.get('notes') || '').trim(),
    });
    closeModal();
    showToast('History entry updated');
    render();
    return;
  }

  if (form.id === 'profile-form') {
    event.preventDefault();
    const fd = new FormData(form);
    const researcherName = String(fd.get('researcherName') || '').trim() || 'Lab Researcher';
    const researcherRole = String(fd.get('researcherRole') || '').trim() || 'Research Lab Workspace';
    const defaultVolumeUnit = normalizeVolumeUnit(fd.get('defaultVolumeUnit'));
    const apiBaseUrl = String(fd.get('apiBaseUrl') || '').trim();

    if (apiBaseUrl && !/^https?:\/\//i.test(apiBaseUrl)) {
      showToast('API Server URL must start with http:// or https://', 'error');
      return;
    }

    const { synced } = await saveSettings({
      researcherName,
      researcherRole,
      defaultVolumeUnit,
      apiBaseUrl,
    });
    state.drafts.molarity.volume_unit = defaultVolumeUnit;
    state.drafts.normality.volume_unit = defaultVolumeUnit;
    showToast(synced ? 'Settings saved & synced to MySQL' : 'Settings saved locally');
    render();
    return;
  }

  /* ---- AI Form Submits ---- */
  if (form.id === 'home-ai-form') {
    event.preventDefault();
    const q = String(document.getElementById('home-ai-input')?.value || '').trim();
    if (!q) {
      navigate('#/ai');
      return;
    }
    state.aiTab = 'chat';
    navigate('#/ai');
    await runAiChat(q);
    render();
    scrollAiChatBottom();
    return;
  }

  if (form.id === 'ai-chat-form') {
    event.preventDefault();
    const input = document.getElementById('ai-chat-input');
    const btn = form.querySelector('button[type="submit"]');
    const msg = String(input?.value || '').trim();
    if (!msg) return;
    if (input) input.value = '';
    setBtnLoading(btn, true, 'Thinking…');
    try {
      await runAiChat(msg);
    } finally {
      setBtnLoading(btn, false);
    }
    render();
    scrollAiChatBottom();
    return;
  }

  if (form.id === 'ai-solver-form') {
    event.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    const q = String(document.getElementById('ai-solver-input')?.value || '').trim();
    if (!q) return;
    setBtnLoading(btn, true, 'Solving…');
    let parsed;
    try {
      parsed = await runAiParse(q);
    } finally {
      setBtnLoading(btn, false);
    }
    const out = document.getElementById('ai-solver-output');
    if (out) {
      out.innerHTML = parsed.parsed
        ? renderParsedProblemCard(parsed)
        : `<div class="callout callout-info" style="margin-top:14px;">${icon('info', { size: 16 })}<span>${escapeHtml(parsed.explanation)}</span></div>`;
    }
    return;
  }

  if (form.id === 'ai-formula-form') {
    event.preventDefault();
    const btn = form.querySelector('button[type="submit"]');
    const f = String(document.getElementById('ai-formula-input')?.value || '').trim();
    setBtnLoading(btn, true, 'Parsing…');
    try {
      await handleFormulaEstimate(f, 'ai-formula-output', 'ai-formula-error');
    } finally {
      setBtnLoading(btn, false);
    }
    return;
  }

  if (form.id === 'cmd-palette-form') {
    event.preventDefault();
    const first = document.querySelector('#cmd-palette-results .cmd-item');
    if (first) first.click();
  }
});

function setBtnLoading(btn, loading, label = 'Working…') {
  if (!btn) return;
  if (loading) {
    btn.dataset.origHtml = btn.innerHTML;
    btn.disabled = true;
    btn.classList.add('is-loading');
    btn.textContent = label;
  } else {
    btn.disabled = false;
    btn.classList.remove('is-loading');
    if (btn.dataset.origHtml) {
      btn.innerHTML = btn.dataset.origHtml;
      delete btn.dataset.origHtml;
    }
  }
}

const COMMAND_ROUTES = [
  { label: 'Home Workbench', sub: 'Quick calculators, AI prompt & favorites', href: '#/home', iconName: 'home' },
  { label: 'AI Lab Assistant', sub: 'Lab Chat, Problem Solver & Formula MW', href: '#/ai', iconName: 'sparkles' },
  { label: 'Molarity Calculator', sub: 'Mass = M × V(L) × MW', href: '#/molarity', iconName: 'flask' },
  { label: 'Normality Calculator', sub: 'Equivalent weight & n-factor', href: '#/normality', iconName: 'sigma' },
  { label: 'Mass Conversion', sub: 'µg · mg · g · kg', href: '#/mass', iconName: 'scale' },
  { label: 'Liquid Volume Conversion', sub: 'µL · mL · L', href: '#/volume', iconName: 'droplet' },
  { label: 'Chemical Database', sub: '36+ verified IUPAC / PubChem reagents', href: '#/database', iconName: 'database' },
  { label: 'Calculation History', sub: 'Review, reuse, edit & AI insights', href: '#/history', iconName: 'history' },
  { label: 'Saved Templates', sub: 'Reusable stock & buffer recipes', href: '#/templates', iconName: 'bookmark' },
  { label: 'Profile & Settings', sub: 'Dark mode, units & API server', href: '#/profile', iconName: 'user' },
];

function renderCommandPaletteItems(query = '') {
  const q = String(query || '').trim().toLowerCase();
  const routes = COMMAND_ROUTES.filter(
    (item) => !q || `${item.label} ${item.sub}`.toLowerCase().includes(q)
  ).slice(0, q ? 5 : 6);
  const chems = getAllChemicals()
    .filter(
      (c) =>
        !q ||
        [c.name, c.short_name, c.formula, c.formula_display, c.cas_number]
          .filter(Boolean)
          .join(' ')
          .toLowerCase()
          .includes(q)
    )
    .slice(0, q ? 6 : 4);

  if (!routes.length && !chems.length) {
    return `<div class="empty-state" style="padding:20px;">No matching tools or reagents for &ldquo;${escapeHtml(query)}&rdquo;.</div>`;
  }

  return `
    ${routes.length ? `<div class="cmd-group-label">Navigation &amp; Tools</div>` : ''}
    ${routes
      .map(
        (r) => `
      <a href="${r.href}" class="cmd-item" data-action="close-modal">
        <span class="cmd-icon">${icon(r.iconName, { size: 16 })}</span>
        <span style="flex:1; min-width:0;">
          <strong style="display:block; font-size:0.9rem;">${escapeHtml(r.label)}</strong>
          <span style="font-size:0.78rem; color:var(--text-muted);">${escapeHtml(r.sub)}</span>
        </span>
        ${icon('chevron-right', { size: 14 })}
      </a>`
      )
      .join('')}
    ${chems.length ? `<div class="cmd-group-label" style="margin-top:8px;">Verified Chemicals</div>` : ''}
    ${chems
      .map(
        (c) => `
      <a href="#/chemical/${escapeHtml(c.id)}" class="cmd-item" data-action="close-modal">
        <span class="cmd-icon">${icon('flask', { size: 16 })}</span>
        <span style="flex:1; min-width:0;">
          <strong style="display:block; font-size:0.9rem;">${escapeHtml(c.name)}</strong>
          <span class="mono" style="font-size:0.77rem; color:var(--text-muted);">${escapeHtml(c.formula_display)} · MW ${escapeHtml(formatFixedTrim(c.molecular_weight, 4))}${c.cas_number ? ` · CAS ${escapeHtml(c.cas_number)}` : ''}</span>
        </span>
        <span class="badge ${c.is_custom ? 'badge-muted' : 'badge-verified'}">${escapeHtml(c.source_name || 'IUPAC')}</span>
      </a>`
      )
      .join('')}
  `;
}

function openCommandPalette() {
  openModal({
    title: 'Quick Jump (Ctrl + K)',
    bodyHtml: `
      <form id="cmd-palette-form" novalidate>
        <label class="search-pill" style="width:100%; max-width:none; margin-bottom:12px;">
          ${icon('search', { size: 16 })}
          <input type="search" id="cmd-palette-input" placeholder="Jump to calculator, AI Lab, reagent formula, or CAS…" autocomplete="off" />
        </label>
        <div id="cmd-palette-results" class="cmd-list">${renderCommandPaletteItems('')}</div>
      </form>
    `,
    footerHtml: `<span style="font-size:0.78rem; color:var(--text-muted); margin-right:auto;">Press <strong>Enter</strong> to open top match · <strong>Esc</strong> to close</span><button type="button" class="btn btn-outline btn-sm" data-action="close-modal">Close</button>`,
  });
}

function scrollAiChatBottom() {
  const el = document.getElementById('ai-chat-messages');
  if (el) el.scrollTop = el.scrollHeight;
}

async function handleFormulaEstimate(formula, outId, errId) {
  const out = document.getElementById(outId);
  try {
    showInlineError(errId, '');
    const data = await runAiEstimateFormula(formula);
    if (out) out.innerHTML = renderFormulaResultHtml(data);
  } catch (err) {
    if (out) out.innerHTML = '';
    showInlineError(errId, err.message || 'Invalid chemical formula.');
  }
}

function openAiExplainModal(info) {
  const safetyHtml = (info.safety_notes || [])
    .map((s) => `<li>${escapeHtml(s)}</li>`)
    .join('');
  openModal({
    title: `AI Explanation — ${info.reagent}`,
    bodyHtml: `
      <div class="ai-sop-doc">
        <div class="callout callout-info">
          ${icon('sparkles', { size: 16 })}
          <span>${escapeHtml(info.stoichiometry_explanation)}</span>
        </div>
        ${
          info.override_warning
            ? `<div class="callout callout-warning">${icon('warning', { size: 16 })}<span><strong>Override Warning:</strong> ${escapeHtml(info.override_warning)}</span></div>`
            : ''
        }
        <div class="ai-sop-section">
          <h4>Safety &amp; Handling Notes</h4>
          <ul class="ai-sop-list">${safetyHtml}</ul>
        </div>
        <p class="ai-disclaimer">${escapeHtml(info.disclaimer)}</p>
      </div>
    `,
    footerHtml: `<button type="button" class="btn btn-primary" data-action="close-modal">Got it</button>`,
  });
}

function openAiSopModal(sop) {
  const listHtml = (arr, ordered = false) =>
    (arr || [])
      .map((item, idx) => `<li>${ordered ? `<strong>${idx + 1}.</strong> ` : ''}${escapeHtml(item)}</li>`)
      .join('');
  openModal({
    title: sop.title || 'Bench SOP',
    size: 'modal-lg',
    bodyHtml: `
      <div class="ai-sop-doc">
        <p style="margin:0; font-size:0.9rem;"><strong>Objective:</strong> ${escapeHtml(sop.objective)}</p>
        <p style="margin:0; font-size:0.88rem; color:var(--text-secondary);"><strong>Reagents &amp; Mass:</strong> ${escapeHtml(sop.reagents_summary)}</p>
        <div class="ai-sop-grid">
          <div class="ai-sop-section">
            <h4>Glassware &amp; Equipment</h4>
            <ul class="ai-sop-list">${listHtml(sop.glassware)}</ul>
          </div>
          <div class="ai-sop-section">
            <h4>Storage &amp; Labeling</h4>
            <ul class="ai-sop-list">${listHtml(sop.storage_notes)}</ul>
          </div>
        </div>
        <div class="ai-sop-section">
          <h4>Step-by-Step Procedure</h4>
          <ul class="ai-sop-list" style="list-style:none; padding-left:0;">${listHtml(sop.steps, true)}</ul>
        </div>
        <div class="callout callout-warning">
          ${icon('warning', { size: 16 })}
          <div>
            <strong>Safety &amp; SDS Notes</strong>
            <ul class="ai-sop-list" style="margin-top:4px; color:inherit;">${listHtml(sop.safety_notes)}</ul>
          </div>
        </div>
        <p class="ai-disclaimer">${escapeHtml(sop.disclaimer)}</p>
      </div>
    `,
    footerHtml: `
      <button type="button" class="btn btn-outline" data-action="ai-sop-copy">${icon('copy', { size: 15 })} Copy SOP</button>
      <button type="button" class="btn btn-primary" data-action="ai-sop-print">${icon('pdf', { size: 15 })} Print / Save PDF</button>
    `,
  });
}

function openAiInsightsModal(ins) {
  const byType = ins.by_type || {};
  const flagsHtml = (ins.warnings || []).length
    ? ins.warnings
        .map(
          (w) => `
        <div class="ai-flag-item ${w.level === 'warning' ? 'ai-flag-warning' : 'ai-flag-info'}">
          <strong>${escapeHtml(w.title)}</strong>
          <div style="margin-top:2px;">${escapeHtml(w.detail)}</div>
        </div>`
        )
        .join('')
    : `<div class="ai-flag-item ai-flag-info">No concentration, volume, or micro-weighing anomalies flagged in your recent history.</div>`;
  const suggHtml = (ins.suggested_templates || [])
    .map((s) => `<li>${escapeHtml(s)}</li>`)
    .join('');
  openModal({
    title: 'AI History & Experiment Insights',
    bodyHtml: `
      <div class="ai-sop-doc">
        <p style="margin:0; font-size:0.9rem;">${escapeHtml(ins.summary)}</p>
        <div class="ai-insights-grid">
          <div class="ai-insight-stat"><div class="mono" style="font-size:1.4rem; font-weight:700;">${escapeHtml(ins.total_calculations)}</div><div style="font-size:0.78rem; color:var(--text-muted);">Total Runs</div></div>
          <div class="ai-insight-stat"><div class="mono" style="font-size:1.4rem; font-weight:700;">${escapeHtml(byType.molarity || 0)}</div><div style="font-size:0.78rem; color:var(--text-muted);">Molarity</div></div>
          <div class="ai-insight-stat"><div class="mono" style="font-size:1.4rem; font-weight:700;">${escapeHtml(byType.normality || 0)}</div><div style="font-size:0.78rem; color:var(--text-muted);">Normality</div></div>
        </div>
        <div class="ai-sop-section">
          <h4>Flags &amp; Lab Safety Reminders</h4>
          <div class="ai-flag-list">${flagsHtml}</div>
        </div>
        <div class="ai-sop-section">
          <h4>Suggested Templates</h4>
          <ul class="ai-sop-list">${suggHtml}</ul>
        </div>
      </div>
    `,
    footerHtml: `<button type="button" class="btn btn-primary" data-action="close-modal">Close</button>`,
  });
}

/* ---- Global live input handlers ---- */
document.addEventListener('input', (event) => {
  const target = event.target;

  if (target.id === 'global-search-input' || target.id === 'home-search-input') {
    const dropdownId = target.id === 'home-search-input' ? 'home-search-dropdown' : 'global-search-dropdown';
    const dropdown = document.getElementById(dropdownId);
    if (!dropdown) return;
    const html = renderSearchDropdownHtml(target.value);
    if (html) {
      dropdown.innerHTML = html;
      dropdown.hidden = false;
    } else {
      dropdown.innerHTML = '';
      dropdown.hidden = true;
    }
    return;
  }

  if (target.id === 'picker-search-input') {
    const q = target.value.trim().toLowerCase();
    const container = document.getElementById('picker-results');
    const targetCalc = container?.dataset.target || 'molarity';
    const list = getAllChemicals().filter((c) => {
      if (!q) return true;
      return [c.name, c.short_name, c.formula, c.formula_display, c.cas_number, c.category]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
        .includes(q);
    });
    if (container) container.innerHTML = renderPickerRows(list, targetCalc);
    return;
  }

  if (target.id === 'db-search-input') {
    state.filters.databaseSearch = target.value;
    const filtered = filterChemicals(state);
    const grid = document.getElementById('db-grid');
    const label = document.getElementById('db-count-label');
    if (grid) grid.innerHTML = renderChemicalCardsHtml(filtered);
    if (label) label.textContent = `Showing ${filtered.length} of ${getAllChemicals().length} reagents`;
    return;
  }

  if (target.id === 'history-search-input') {
    state.filters.historySearch = target.value;
    const container = document.getElementById('history-content');
    if (container) container.innerHTML = renderHistoryListHtml(filterHistory(state));
    return;
  }

  if (target.id === 'template-search-input') {
    state.filters.templateSearch = target.value;
    const q = target.value.trim().toLowerCase();
    const filtered = state.templates.filter((t) =>
      !q || [t.name, t.summary_text].join(' ').toLowerCase().includes(q)
    );
    const grid = document.getElementById('templates-grid');
    if (grid) grid.innerHTML = renderTemplatesListHtml(filtered);
    return;
  }

  // Contextual n-factor hint updates live while typing in Normality calculator
  if (target.id === 'norm-name' || target.id === 'norm-formula' || target.id === 'norm-nfactor') {
    const hintEl = document.getElementById('norm-nfactor-hint');
    if (hintEl) {
      const name = document.getElementById('norm-name')?.value || '';
      const formula = document.getElementById('norm-formula')?.value || '';
      const nf = document.getElementById('norm-nfactor')?.value || '';
      hintEl.textContent = getNFactorHint(name, formula, nf);
    }
  }

  if (target.id === 'cmd-palette-input') {
    const box = document.getElementById('cmd-palette-results');
    if (box) box.innerHTML = renderCommandPaletteItems(target.value);
    return;
  }

  // Gentle debounced live auto-calculate on calculator numeric inputs
  const liveForm = target.closest('#molarity-form, #normality-form, #mass-form, #volume-form');
  if (liveForm && target.matches('input, select')) {
    scheduleLiveCalc(liveForm);
  }
});

let liveCalcTimer = null;
function scheduleLiveCalc(form) {
  window.clearTimeout(liveCalcTimer);
  liveCalcTimer = window.setTimeout(async () => {
    const fd = new FormData(form);
    try {
      if (form.id === 'molarity-form') {
        const mw = Number(fd.get('molecular_weight'));
        const m = Number(fd.get('molarity'));
        const vol = Number(fd.get('volume'));
        if (!(mw > 0 && m > 0 && vol > 0)) return;
        const payload = {
          chemical_name: String(fd.get('chemical_name') || '').trim(),
          molecular_formula: String(fd.get('molecular_formula') || '').trim(),
          molecular_weight: String(mw),
          molarity: String(m),
          volume: String(vol),
          volume_unit: normalizeVolumeUnit(fd.get('volume_unit')),
        };
        state.drafts.molarity = { ...state.drafts.molarity, ...payload };
        const result = await runCalculation('molarity', payload);
        const panel = document.getElementById('molarity-result-panel');
        const stepsPanel = document.getElementById('molarity-steps-panel');
        if (panel) panel.innerHTML = renderInlineResultPanel(result, 'molarity');
        if (stepsPanel) stepsPanel.innerHTML = renderStepsBlock(result);
      } else if (form.id === 'normality-form') {
        const mw = Number(fd.get('molecular_weight'));
        const n = Number(fd.get('normality'));
        const nf = Number(fd.get('n_factor'));
        const vol = Number(fd.get('volume'));
        if (!(mw > 0 && n > 0 && nf > 0 && vol > 0)) return;
        const payload = {
          chemical_name: String(fd.get('chemical_name') || '').trim(),
          molecular_formula: String(fd.get('molecular_formula') || '').trim(),
          molecular_weight: String(mw),
          normality: String(n),
          n_factor: String(nf),
          volume: String(vol),
          volume_unit: normalizeVolumeUnit(fd.get('volume_unit')),
        };
        state.drafts.normality = { ...state.drafts.normality, ...payload };
        const result = await runCalculation('normality', payload);
        const panel = document.getElementById('normality-result-panel');
        const stepsPanel = document.getElementById('normality-steps-panel');
        if (panel) panel.innerHTML = renderInlineResultPanel(result, 'normality');
        if (stepsPanel) stepsPanel.innerHTML = renderStepsBlock(result);
      } else if (form.id === 'mass-form') {
        const raw = String(fd.get('value') || '').trim();
        if (raw === '' || Number(raw) < 0 || !Number.isFinite(Number(raw))) return;
        const payload = { value: raw, unit: normalizeMassUnit(fd.get('unit')) };
        state.drafts.mass = { ...payload };
        const result = await runCalculation('mass', payload);
        const panel = document.getElementById('mass-result-panel');
        const stepsPanel = document.getElementById('mass-steps-panel');
        if (panel) panel.innerHTML = renderInlineResultPanel(result, 'mass');
        if (stepsPanel) stepsPanel.innerHTML = renderStepsBlock(result);
      } else if (form.id === 'volume-form') {
        const raw = String(fd.get('value') || '').trim();
        if (raw === '' || Number(raw) < 0 || !Number.isFinite(Number(raw))) return;
        const payload = { value: raw, unit: normalizeVolumeUnit(fd.get('unit')) };
        state.drafts.volume = { ...payload };
        const result = await runCalculation('volume', payload);
        const panel = document.getElementById('volume-result-panel');
        const stepsPanel = document.getElementById('volume-steps-panel');
        if (panel) panel.innerHTML = renderInlineResultPanel(result, 'volume');
        if (stepsPanel) stepsPanel.innerHTML = renderStepsBlock(result);
      }
    } catch {
      // Softly ignore incomplete live drafts; explicit Submit displays inline errors.
    }
  }, 240);
}

/* ---- Instant Dark Mode toggle & live calc select changes ---- */
document.addEventListener('change', async (event) => {
  if (event.target.id === 'dark-mode-toggle') {
    const enabled = Boolean(event.target.checked);
    await saveSettings({ darkMode: enabled });
    showToast(enabled ? 'Dark mode enabled' : 'Light mode enabled');
    return;
  }
  const liveForm = event.target.closest('#molarity-form, #normality-form, #mass-form, #volume-form');
  if (liveForm && event.target.matches('select')) {
    scheduleLiveCalc(liveForm);
  }
});

/* ---- Keyboard accessibility (Ctrl+K Quick Jump, Esc close) ---- */
document.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    openCommandPalette();
    return;
  }
  if (event.key === 'Escape') {
    closeModal();
    closeAllDropdowns();
  }
});

/* ---- Boot ---- */
window.addEventListener('hashchange', render);
window.addEventListener('online', () => {
  refreshBackendStatus({ syncData: true }).then(() => render());
});
window.addEventListener('offline', () => {
  refreshBackendStatus({ syncData: false }).then(() => render());
});

(async function bootstrap() {
  if (!window.location.hash) {
    window.history.replaceState(null, '', '#/home');
  }
  await initStore();
  render();
})();
