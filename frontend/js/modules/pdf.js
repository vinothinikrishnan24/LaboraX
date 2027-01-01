/**
 * LaboraX offline PDF Lab Report generator using native window.print()
 * Zero external libraries — populates the print-only letterhead (#print-report)
 * and relies on responsive.css @media print rules to render the full verified
 * Calculation Results view cleanly as a printable scientific report.
 */

import { escapeHtml, formatDateTime, calcTypeLabel } from './utils.js';
import { brandLogoSvg } from './icons.js';

export function exportCalculationPdf(result, settings = {}) {
  const container = document.getElementById('print-report');
  if (!result) return false;

  const timestamp = formatDateTime(result.created_at || new Date().toISOString());
  const researcher = settings.researcherName || 'Lab Researcher';
  const role = settings.researcherRole || 'Research Lab Workspace';

  if (container) {
    container.innerHTML = `
      <div class="print-report-header" style="display:flex; width:100%; align-items:center; justify-content:space-between; gap:16px;">
        <div style="display:flex; align-items:center; gap:10px;">
          <span style="display:inline-flex; align-items:center; justify-content:center; width:36px; height:36px; border-radius:9px; background:#145A32; color:#FFFFFF;">
            ${brandLogoSvg(20)}
          </span>
          <div>
            <div style="font-size:15pt; font-weight:700; color:#145A32; line-height:1.15;">LaboraX</div>
            <div style="font-size:8.5pt; color:#33473C;">Scientific Laboratory Calculation Report · ${escapeHtml(calcTypeLabel(result.calc_type))}</div>
          </div>
        </div>
        <div style="text-align:right; font-size:8.5pt; color:#33473C; line-height:1.4;">
          <div><strong>Researcher:</strong> ${escapeHtml(researcher)}</div>
          <div><strong>Workspace:</strong> ${escapeHtml(role)}</div>
          <div><strong>Generated:</strong> ${escapeHtml(timestamp)}</div>
        </div>
      </div>
    `;
  }

  window.setTimeout(() => {
    window.print();
  }, 120);

  return true;
}
