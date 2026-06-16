/* ============================================================================
   MVT-Credit™ — pre-deal.js
   Phase 3 · Pre-Deal Credit Check screen
   ============================================================================ */

screenLoaders['pre-deal'] = loadPreDeal;
screenLoaders['pre-deal-check'] = loadPreDeal;

let lastPreDealResult = null;
const PREDEAL_COUNTERPARTY_CACHE_KEYS = ['counterparties:list', 'dashboard:counterparties'];

function normalizePreDealCounterparties(payload) {
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.items)) return payload.items;
  if (Array.isArray(payload?.counterparties)) return payload.counterparties;
  return [];
}

function getCachedPreDealCounterparties() {
  for (const key of PREDEAL_COUNTERPARTY_CACHE_KEYS) {
    const cached = typeof getResourceCache === 'function' ? getResourceCache(key, 300000) : null;
    const rows = normalizePreDealCounterparties(cached?.value);
    if (rows.length) return rows;
  }
  return [];
}

function renderPreDealCounterpartyOptions(selectEl, counterparties) {
  if (!selectEl) return;

  const cps = normalizePreDealCounterparties(counterparties);
  if (!cps.length) {
    selectEl.innerHTML = '<option value="">No counterparties available</option>';
    selectEl.disabled = true;
    return false;
  }

  selectEl.disabled = false;
  selectEl.innerHTML = '<option value="">Select counterparty…</option>';
  cps
    .slice()
    .sort((a, b) => (a?.legal_name || '').localeCompare(b?.legal_name || ''))
    .forEach(cp => {
      if (!cp?.id) return;
      const opt = document.createElement('option');
      opt.value = cp.id;
      opt.textContent = `${cp.legal_name || 'Unnamed counterparty'} ${cp.credit_cleared ? '✅' : '❌'}${cp.status && cp.status !== 'Active' ? ` · ${cp.status}` : ''}`;
      if (!cp.credit_cleared || cp.status === 'Inactive') opt.style.color = 'var(--risk-breach)';
      selectEl.appendChild(opt);
    });
  return true;
}

function waitForPreDealRetry(delayMs) {
  return new Promise(resolve => window.setTimeout(resolve, delayMs));
}

async function loadPreDeal(params = {}) {
  const requestId = params.__requestId;
  const signal = typeof getNavigationSignal === 'function' ? getNavigationSignal(requestId) : null;
  const content = document.getElementById('main-content');
  content.innerHTML = `
    <div class="page-header">
      <h1>Pre-Deal Credit Check</h1>
      <p class="text-muted">Check credit availability before booking a trade</p>
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px;align-items:start">

      <!-- Check Form -->
      <div class="card">
        <div class="card-header"><h3>Trade Parameters</h3></div>
        <div class="card-body">
          <form id="predeal-form" onsubmit="runPreDealCheck(event)">
            <div class="form-group">
              <label class="form-label">Counterparty *</label>
              <select class="form-control" id="pd-counterparty" name="counterparty_id" required disabled>
                <option value="">Loading counterparties…</option>
              </select>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
              <div class="form-group">
                <label class="form-label">Product</label>
                <input class="form-control" name="product" id="pd-product" placeholder="e.g. Crude, Gas, Power">
              </div>
              <div class="form-group">
                <label class="form-label">Trade Type</label>
                <select class="form-control" name="trade_type">
                  <option>Physical</option><option>Financial</option><option>Option</option>
                </select>
              </div>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
              <div class="form-group">
                <label class="form-label">Direction</label>
                <select class="form-control" name="direction">
                  <option>Buy</option><option>Sell</option>
                </select>
              </div>
              <div class="form-group">
                <label class="form-label">Currency</label>
                <select class="form-control" name="currency">
                  <option>USD</option><option>EUR</option><option>GBP</option>
                </select>
              </div>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
              <div class="form-group">
                <label class="form-label">Notional Amount *</label>
                <input class="form-control" type="number" name="notional" required min="0" placeholder="0">
              </div>
              <div class="form-group">
                <label class="form-label">Maturity Date *</label>
                <input class="form-control" type="date" name="maturity_date" required>
              </div>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
              <div class="form-group">
                <label class="form-label">Portfolio</label>
                <input class="form-control" name="portfolio" placeholder="Optional">
              </div>
              <div class="form-group">
                <label class="form-label">Internal Entity</label>
                <input class="form-control" name="internal_entity" placeholder="Optional">
              </div>
            </div>
            <div class="form-group">
              <label class="form-label">Upfront Collateral</label>
              <input class="form-control" type="number" name="upfront_collateral" placeholder="0" min="0">
            </div>
            <button type="submit" class="btn btn-primary w-full" id="pd-submit-btn">Run Credit Check</button>
          </form>
        </div>
      </div>

      <!-- Result Panel -->
      <div id="predeal-result-panel">
        <div class="card" style="border: 2px dashed var(--border)">
          <div class="card-body" style="text-align:center;padding:48px">
            <div class="type-page-title" style="margin-bottom:12px">&#128269;</div>
            <p class="text-muted">Enter trade parameters and run the credit check</p>
          </div>
        </div>
      </div>
    </div>

    <!-- AI Advice Panel (below) -->
    <div id="predeal-ai-panel" style="display:none;margin-top:20px">
      <div class="card" style="border-left:3px solid var(--accent)">
        <div class="card-header">
          <h3>&#10022; AI Credit Advisor</h3>
        </div>
        <div class="card-body" id="predeal-ai-content" style="white-space:pre-wrap;line-height:1.6"></div>
      </div>
    </div>`;

  try {
    const sel = document.getElementById('pd-counterparty');
    const cachedCounterparties = getCachedPreDealCounterparties();
    if (cachedCounterparties.length) {
      renderPreDealCounterpartyOptions(sel, cachedCounterparties);
    }

    const qs = new URLSearchParams({ limit: 200, include_limit_summary: 'false' });
    let cps = [];
    let lastError = null;

    for (let attempt = 1; attempt <= 2; attempt += 1) {
      try {
        const payload = await api('GET', '/counterparties/?' + qs.toString(), null, { signal });
        cps = normalizePreDealCounterparties(payload);
        lastError = null;
        break;
      } catch (error) {
        if (typeof isAbortError === 'function' && isAbortError(error)) throw error;
        lastError = error;
        if (attempt < 2) {
          await waitForPreDealRetry(400);
        }
      }
    }

    if ((typeof isCurrentNavigation === 'function' && !isCurrentNavigation('pre-deal', requestId) && !isCurrentNavigation('pre-deal-check', requestId))) {
      return;
    }

    if (lastError) throw lastError;

    if (!cps.length) {
      sel.innerHTML = '<option value="">No counterparties available</option>';
      sel.disabled = true;
      showToast('No counterparties are available for pre-deal checks.', 'warn');
      return;
    }

    if (typeof setResourceCache === 'function') {
      setResourceCache('dashboard:counterparties', cps);
      setResourceCache('counterparties:list', cps);
    }
    renderPreDealCounterpartyOptions(sel, cps);
  } catch (error) {
    if (typeof isAbortError === 'function' && isAbortError(error)) return;
    const sel = document.getElementById('pd-counterparty');
    const cachedCounterparties = getCachedPreDealCounterparties();
    if (cachedCounterparties.length) {
      renderPreDealCounterpartyOptions(sel, cachedCounterparties);
      showToast(`Could not refresh counterparties: ${error.message}`, 'warn');
      return;
    }
    sel.innerHTML = '<option value="">Failed to load counterparties</option>';
    sel.disabled = true;
    showToast(`Could not load counterparties: ${error.message}`, 'error');
  }
}

async function runPreDealCheck(e) {
  e.preventDefault();
  const btn = document.getElementById('pd-submit-btn');
  btn.disabled = true;
  btn.textContent = 'Checking…';

  const fd = new FormData(e.target);
  const body = Object.fromEntries(fd.entries());
  body.counterparty_id = parseInt(body.counterparty_id);
  body.notional = parseFloat(body.notional);
  if (body.upfront_collateral) body.upfront_collateral = parseFloat(body.upfront_collateral);

  // Update AI context with trade params
  currentRecord = { screen: 'pre-deal', trade_params: body };
  if (typeof updateCopilotContext === 'function') {
    updateCopilotContext(currentScreen);
  }

  try {
    const result = await api('POST', '/pre-deal/check', body);
    lastPreDealResult = result;
    renderPreDealResult(result);

    // Auto-trigger AI advice
    triggerPreDealAI(result);
  } catch (err) {
    document.getElementById('predeal-result-panel').innerHTML = `
      <div class="card"><div class="card-body">
        <p class="text-breach type-detail">Check failed: ${err.message}</p>
      </div></div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = 'Run Credit Check';
  }
}

function renderPreDealResult(result) {
  const panel = document.getElementById('predeal-result-panel');
  const colour = result.result === 'PASS' ? 'var(--risk-safe)' :
                 result.result === 'WARN' ? 'var(--risk-warn)' : 'var(--risk-breach)';
  const icon = result.result === 'PASS' ? '✅' : result.result === 'WARN' ? '⚠️' : '🚫';

  panel.innerHTML = `
    <div class="card" style="border-left:4px solid ${colour}">
      <div class="card-body">
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:16px">
          <span class="type-page-title">${icon}</span>
          <div>
            <div class="type-page-title" style="color:${colour}">${result.result}</div>
            <div class="text-muted">${result.counterparty_name || ''}</div>
          </div>
        </div>

        ${result.blocking_reasons?.length ? `
          <div style="background:rgba(239,68,68,0.1);border-radius:6px;padding:12px;margin-bottom:12px">
            <strong class="text-breach">Blocking Issues:</strong>
            <ul style="margin:4px 0 0 16px">${result.blocking_reasons.map(r => `<li>${r}</li>`).join('')}</ul>
          </div>` : ''}

        ${result.warning_reasons?.length ? `
          <div style="background:rgba(245,158,11,0.1);border-radius:6px;padding:12px;margin-bottom:12px">
            <strong class="text-warn">Warnings:</strong>
            <ul style="margin:4px 0 0 16px">${result.warning_reasons.map(r => `<li>${r}</li>`).join('')}</ul>
          </div>` : ''}

        <div style="margin-bottom:12px">
          <strong>Overall Headroom:</strong> ${fmtCurrency(result.overall_headroom)}
        </div>

        ${result.checks?.length ? `
          <details>
            <summary class="text-secondary type-detail" style="cursor:pointer">Limit Check Details (${result.checks.length})</summary>
            <table class="data-table" style="margin-top:8px">
              <thead><tr><th>Limit ID</th><th>Type</th><th>Kind</th><th>Headroom</th><th>Util %</th><th>Outcome</th></tr></thead>
              <tbody>
                ${result.checks.map(c => `<tr>
                  <td>#${c.limit_id || '-'}</td>
                  <td>${c.limit_type || '-'}</td>
                  <td>${c.limit_kind || '-'}</td>
                  <td>${fmtCurrency(c.headroom)}</td>
                  <td>${utilBar(c.utilisation_pct)}</td>
                  <td><span style="color:${c.outcome === 'PASS' ? 'var(--risk-safe)' : c.outcome === 'WARN' ? 'var(--risk-warn)' : 'var(--risk-breach)'}">${c.outcome}</span></td>
                </tr>`).join('')}
              </tbody>
            </table>
          </details>` : ''}

        ${result.result !== 'PASS' ? `
          <button class="btn btn-secondary ai-btn" style="margin-top:12px" onclick="getPreDealFix()">&#10022; How do I fix this?</button>` : ''}
      </div>
    </div>`;
}

async function triggerPreDealAI(result) {
  const panel = document.getElementById('predeal-ai-panel');
  const content = document.getElementById('predeal-ai-content');
  panel.style.display = 'block';
  content.textContent = '';
  // Update context record for chat
  currentRecord = { screen: 'pre-deal', check_result: result };
  if (typeof updateCopilotContext === 'function') {
    updateCopilotContext(currentScreen);
  }
  await streamAI('/ai-assist/pre-deal-advice', { check_result: result }, chunk => { content.textContent += chunk; });
}

async function getPreDealFix() {
  const panel = document.getElementById('predeal-ai-panel');
  const content = document.getElementById('predeal-ai-content');
  panel.style.display = 'block';
  content.textContent = '';
  await streamAI('/ai-assist/pre-deal-advice', { check_result: lastPreDealResult, ask_for_fix: true }, chunk => { content.textContent += chunk; });
}
