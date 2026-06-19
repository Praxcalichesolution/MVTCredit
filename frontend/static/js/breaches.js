/* ============================================================================
   MVT-Credit™ — breaches.js
   Phase 4 · Breach Inbox + Detail screen
   ============================================================================ */

screenLoaders['breaches']      = loadBreaches;
screenLoaders['breach-detail'] = (params) => loadBreachDetail(params.id);

function breachesReadOnly() {
  return currentUser?.role === 'executive';
}

async function loadBreaches(params = {}) {
  const content = document.getElementById('main-content');
  const readOnly = breachesReadOnly();
  content.innerHTML = `
    <div class="page-header">
      <h1>🚨 Breach Inbox</h1>
      <div class="page-actions">
        <button class="btn btn-secondary ai-btn" onclick="triageAllBreaches()">✦ Triage All</button>
      </div>
    </div>
    <div class="card">
      <div class="card-body">
        <div style="display:flex;gap:12px;margin-bottom:16px">
          <select class="form-control" id="exc-status" onchange="loadBreachesData()" style="flex:1">
            <option value="">All Status</option>
            <option>Open</option>
            <option>Acknowledged</option>
            <option>Approved</option>
            <option>Rejected</option>
            <option>Escalated</option>
          </select>
          <select class="form-control" id="exc-type" onchange="loadBreachesData()" style="flex:1">
            <option value="">All Types</option>
            <option>LimitBreached</option>
            <option>ClosedLine</option>
            <option>NoLine</option>
            <option>TenorExceeded</option>
            <option>ProductNotCovered</option>
          </select>
        </div>
        <div id="breaches-triage-panel" style="display:none" class="ai-inline-result" style="margin-bottom:12px"></div>
        <div id="breaches-table"></div>
      </div>
    </div>`;
  loadBreachesData();
}

async function loadBreachesData() {
  const status = document.getElementById('exc-status')?.value || '';
  const type   = document.getElementById('exc-type')?.value   || '';
  const params = new URLSearchParams({ limit: 100 });
  if (status) params.set('status', status);
  if (type)   params.set('excess_type', type);

  const tableEl = document.getElementById('breaches-table');
  showLoading(tableEl);

  try {
    const data  = await api('GET', '/exceeds/?' + params);
    const items = data.items || (Array.isArray(data) ? data : []);

    if (!items.length) {
      tableEl.innerHTML = '<div class="empty-state">No breaches found.</div>';
      return;
    }

    const typeColour = {
      LimitBreached:     'var(--risk-breach)',
      ClosedLine:        'var(--risk-critical)',
      NoLine:            'var(--risk-critical)',
      TenorExceeded:     'var(--risk-warn)',
      ProductNotCovered: 'var(--risk-warn)',
    };

    tableEl.innerHTML = `
      <table class="data-table">
        <thead><tr>
          <th>ID</th><th>Counterparty</th><th>Type</th><th>Amount</th>
          <th>Status</th><th>Detected</th><th>Assigned To</th><th>AI Triage</th><th></th>
        </tr></thead>
        <tbody>
          ${items.map(ex => `<tr onclick="navigateTo('breach-detail',{id:${ex.id}})" style="cursor:pointer">
            <td>#${ex.id}</td>
            <td><strong>${ex.counterparty_name || '-'}</strong></td>
            <td><span style="color:${typeColour[ex.excess_type] || 'var(--text-primary)'};font-weight:600">${ex.excess_type}</span></td>
            <td>${fmtCurrency(ex.excess_amount)}</td>
            <td>${pill(ex.status, ex.status)}</td>
            <td class="type-label">${fmtDate(ex.excess_at_datetime)}</td>
            <td class="type-caption">${ex.assigned_to_name || '-'}</td>
            <td class="type-label" style="max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${ex.ai_triage_note ? '✦ ' + ex.ai_triage_note.slice(0, 60) + '…' : '-'}</td>
            <td><button class="btn btn-sm ai-btn" onclick="event.stopPropagation();getBreachAI(${ex.id},this)">✦</button></td>
          </tr>`).join('')}
        </tbody>
      </table>`;
  } catch (e) {
    tableEl.innerHTML = `<div class="empty-state">Error: ${e.message}</div>`;
  }
}

async function triageAllBreaches() {
  const panel = document.getElementById('breaches-triage-panel');
  panel.style.display = 'block';
  panel.textContent   = '';
  await streamAI('/ai-assist/risk-scan', { focus: 'breaches' }, chunk => { panel.textContent += chunk; });
}

async function getBreachAI(exId, btn) {
  const row = btn.closest('tr');
  let resultRow = row.nextElementSibling;
  if (resultRow && resultRow.classList.contains('ai-inline-row')) {
    resultRow.remove();
    return;
  }
  resultRow = document.createElement('tr');
  resultRow.className = 'ai-inline-row';
  resultRow.innerHTML = `<td colspan="9"><div class="ai-inline-result" id="breach-ai-${exId}"></div></td>`;
  row.after(resultRow);
  await streamAI('/ai-assist/breach-triage/' + exId, {}, chunk => {
    document.getElementById('breach-ai-' + exId).textContent += chunk;
  });
}

async function loadBreachDetail(id) {
  if (!id) return;
  currentRecord = { screen: 'breach-detail', id: Number(id) };
  if (typeof updateCopilotContext === 'function') {
    updateCopilotContext(currentScreen);
  }
  const content = document.getElementById('main-content');
  showLoading(content);
  try {
    const ex = await api('GET', '/exceeds/' + id);
    currentRecord = ex;
    const readOnly = breachesReadOnly();
    if (typeof updateCopilotContext === 'function') {
      updateCopilotContext(currentScreen);
    }
    content.innerHTML = `
      <div class="page-header">
        <div>
          <div class="breadcrumb"><a href="#" onclick="navigateTo('breaches')">Breaches</a> › #${ex.id}</div>
          <h1>Breach #${ex.id} — ${ex.excess_type}</h1>
        </div>
        <div class="page-actions">
          ${!readOnly && ex.status === 'Open' ? `<button class="btn btn-secondary" onclick="breachAction(${ex.id},'acknowledge')">Acknowledge</button>` : ''}
          ${!readOnly && ex.status !== 'Approved' && ex.status !== 'Rejected' ? `
            <button class="btn btn-primary" onclick="breachAction(${ex.id},'approve')">Approve</button>
            <button class="btn btn-danger" onclick="breachAction(${ex.id},'reject')">Reject</button>
            <button class="btn btn-secondary" onclick="breachAction(${ex.id},'escalate')">Escalate</button>` : ''}
          <button class="btn btn-secondary ai-btn" onclick="getBreachDetailAI(${ex.id})">✦ AI Recommendation</button>
        </div>
      </div>

      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px">
        <div class="card"><div class="card-body">
          <h3>Breach Details</h3>
          <table class="data-table"><tbody>
            <tr><td>Type</td><td><strong style="color:var(--risk-breach)">${ex.excess_type}</strong></td></tr>
            <tr><td>Status</td><td>${pill(ex.status, ex.status)}</td></tr>
            <tr><td>Excess Amount</td><td><strong>${fmtCurrency(ex.excess_amount)}</strong></td></tr>
            <tr><td>Counterparty</td><td>${ex.counterparty_name || ex.counterparty_id}</td></tr>
            <tr><td>Trade Ref</td><td>${ex.trade_ref || '-'}</td></tr>
            <tr><td>Detected At</td><td>${fmtDate(ex.excess_at_datetime)}</td></tr>
            <tr><td>Assigned To</td><td>${ex.assigned_to_name || '-'}</td></tr>
            <tr><td>Resolved At</td><td>${fmtDate(ex.resolved_at)}</td></tr>
          </tbody></table>
        </div></div>

        <div class="card"><div class="card-body">
          <h3>AI Triage Note</h3>
          <div id="breach-detail-ai" class="ai-inline-result" style="min-height:80px">${ex.ai_triage_note || '✦ No triage note yet — click AI Recommendation above.'}</div>
        </div></div>
      </div>

      ${ex.notes ? `<div class="card"><div class="card-body"><h3>Notes</h3><p>${ex.notes}</p></div></div>` : ''}`;
  } catch (e) {
    content.innerHTML = `<div class="empty-state">Error loading breach: ${e.message}</div>`;
  }
}

async function getBreachDetailAI(id) {
  const el = document.getElementById('breach-detail-ai');
  if (!el) return;
  el.textContent = '';
  currentRecord  = { screen: 'breach-detail', id };
  if (typeof updateCopilotContext === 'function') {
    updateCopilotContext(currentScreen);
  }
  await streamAI('/ai-assist/breach-triage/' + id, {}, chunk => { el.textContent += chunk; });
}

async function breachAction(id, action) {
  if (breachesReadOnly()) {
    showToast('Executive breach access is read-only.', 'info');
    return;
  }
  const notes = action !== 'acknowledge' ? prompt(`${action} notes (optional):`) : '';
  if (notes === null) return;  // user cancelled
  try {
    await api('POST', `/exceeds/${id}/${action}`, { notes: notes || '' });
    showToast(`Breach ${action}d`, 'success');
    loadBreachDetail(id);
  } catch (e) {
    showToast('Error: ' + e.message, 'error');
  }
}
