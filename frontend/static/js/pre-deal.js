/* ============================================================================
   MVT-Credit - pre-deal.js
   Phase 3 - Pre-Deal Credit Check screen
   ============================================================================ */

screenLoaders["pre-deal"] = loadPreDeal;
screenLoaders["pre-deal-check"] = loadPreDeal;

let lastPreDealResult = null;
let lastPreDealHistoryId = null;
const PREDEAL_COUNTERPARTY_CACHE_KEYS = ["counterparties:list", "dashboard:counterparties"];

function escapePreDealHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function normalizePreDealCounterparties(payload) {
  if (Array.isArray(payload)) return payload;
  if (Array.isArray(payload?.items)) return payload.items;
  if (Array.isArray(payload?.counterparties)) return payload.counterparties;
  return [];
}

function getCachedPreDealCounterparties() {
  for (const key of PREDEAL_COUNTERPARTY_CACHE_KEYS) {
    const cached = typeof getResourceCache === "function" ? getResourceCache(key, 300000) : null;
    const rows = normalizePreDealCounterparties(cached?.value);
    if (rows.length) return rows;
  }
  return [];
}

function renderPreDealCounterpartyOptions(selectEl, counterparties) {
  if (!selectEl) return false;

  const cps = normalizePreDealCounterparties(counterparties);
  if (!cps.length) {
    selectEl.innerHTML = '<option value="">No counterparties available</option>';
    selectEl.disabled = true;
    return false;
  }

  selectEl.disabled = false;
  selectEl.innerHTML = '<option value="">Select counterparty...</option>';
  cps
    .slice()
    .sort((a, b) => (a?.legal_name || "").localeCompare(b?.legal_name || ""))
    .forEach(cp => {
      if (!cp?.id) return;
      const opt = document.createElement("option");
      opt.value = cp.id;
      opt.textContent = `${cp.legal_name || "Unnamed counterparty"} ${cp.credit_cleared ? "OK" : "X"}${cp.status && cp.status !== "Active" ? ` - ${cp.status}` : ""}`;
      if (!cp.credit_cleared || cp.status === "Inactive") opt.style.color = "var(--risk-breach)";
      selectEl.appendChild(opt);
    });
  return true;
}

function waitForPreDealRetry(delayMs) {
  return new Promise(resolve => window.setTimeout(resolve, delayMs));
}

function formatPreDealTimestamp(value) {
  if (!value) return "-";
  const dt = new Date(value);
  if (Number.isNaN(dt.getTime())) return value;
  return dt.toLocaleString("en-US", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function setPreDealFormValues(params = {}) {
  const form = document.getElementById("predeal-form");
  if (!form) return;

  const mappings = {
    counterparty_id: params.counterparty_id ?? "",
    product: params.product ?? "",
    trade_type: params.trade_type ?? "Physical",
    direction: params.direction ?? "Buy",
    currency: params.currency ?? "USD",
    notional: params.notional ?? "",
    maturity_date: params.maturity_date ?? "",
    portfolio: params.portfolio ?? "",
    internal_entity: params.internal_entity ?? "",
    upfront_collateral: params.upfront_collateral ?? "",
  };

  Object.entries(mappings).forEach(([key, value]) => {
    const field = form.elements.namedItem(key);
    if (field) field.value = value ?? "";
  });
}

function syncPreDealContext(result) {
  currentRecord = { screen: "pre-deal", check_result: result };
  if (typeof updateCopilotContext === "function") {
    updateCopilotContext(currentScreen);
  }
}

function showStoredPreDealAI(text) {
  const panel = document.getElementById("predeal-ai-panel");
  const content = document.getElementById("predeal-ai-content");
  if (!panel || !content) return;
  panel.style.display = "block";
  content.textContent = text || "";
}

function renderPreDealResult(result) {
  const panel = document.getElementById("predeal-result-panel");
  if (!panel) return;

  const colour = result.result === "PASS"
    ? "var(--risk-safe)"
    : result.result === "WARN"
      ? "var(--risk-warn)"
      : "var(--risk-breach)";
  const icon = result.result === "PASS" ? "OK" : result.result === "WARN" ? "!" : "X";
  const blockingReasons = Array.isArray(result.blocking_reasons) ? result.blocking_reasons : [];
  const warningReasons = Array.isArray(result.warning_reasons) ? result.warning_reasons : [];
  const checks = Array.isArray(result.checks) ? result.checks : [];

  panel.innerHTML = `
    <div class="card" style="border-left:4px solid ${colour}">
      <div class="card-body">
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:16px">
          <span class="type-page-title">${icon}</span>
          <div>
            <div class="type-page-title" style="color:${colour}">${escapePreDealHtml(result.result || "PASS")}</div>
            <div class="text-muted">${escapePreDealHtml(result.counterparty_name || "")}</div>
          </div>
        </div>

        <div style="display:flex;flex-wrap:wrap;gap:10px;margin-bottom:14px">
          <span class="pill pill-${String(result.result || "PASS").toLowerCase()}">${escapePreDealHtml(result.result || "PASS")}</span>
          <span class="text-muted">Checked ${escapePreDealHtml(formatPreDealTimestamp(result.checked_at || result.created_at))}</span>
          ${lastPreDealHistoryId ? `<span class="text-muted">Saved as #${lastPreDealHistoryId}</span>` : ""}
        </div>

        ${blockingReasons.length ? `
          <div style="background:rgba(239,68,68,0.10);border-radius:6px;padding:12px;margin-bottom:12px">
            <strong class="text-breach">Blocking issues:</strong>
            <ul style="margin:4px 0 0 16px">${blockingReasons.map(reason => `<li>${escapePreDealHtml(reason)}</li>`).join("")}</ul>
          </div>` : ""}

        ${warningReasons.length ? `
          <div style="background:rgba(245,158,11,0.10);border-radius:6px;padding:12px;margin-bottom:12px">
            <strong class="text-warn">Warnings:</strong>
            <ul style="margin:4px 0 0 16px">${warningReasons.map(reason => `<li>${escapePreDealHtml(reason)}</li>`).join("")}</ul>
          </div>` : ""}

        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:12px">
          <div>
            <strong>Overall Headroom:</strong><br>${fmtCurrency(result.overall_headroom)}
          </div>
          <div>
            <strong>Counterparty:</strong><br>${escapePreDealHtml(result.counterparty_name || "-")}
          </div>
        </div>

        ${checks.length ? `
          <details>
            <summary class="text-secondary type-detail" style="cursor:pointer">Limit Check Details (${checks.length})</summary>
            <table class="data-table" style="margin-top:8px">
              <thead><tr><th>Limit ID</th><th>Type</th><th>Kind</th><th>Headroom</th><th>Util %</th><th>Outcome</th></tr></thead>
              <tbody>
                ${checks.map(check => `
                  <tr>
                    <td>#${escapePreDealHtml(check.limit_id || "-")}</td>
                    <td>${escapePreDealHtml(check.limit_type || "-")}</td>
                    <td>${escapePreDealHtml(check.limit_kind || "-")}</td>
                    <td>${fmtCurrency(check.headroom)}</td>
                    <td>${utilBar(check.utilisation_pct)}</td>
                    <td><span style="color:${check.outcome === "PASS" ? "var(--risk-safe)" : check.outcome === "WARN" ? "var(--risk-warn)" : "var(--risk-breach)"}">${escapePreDealHtml(check.outcome || "-")}</span></td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </details>` : ""}

        ${result.result !== "PASS" ? `
          <button class="btn btn-secondary ai-btn" style="margin-top:12px" onclick="getPreDealFix()">How do I fix this?</button>` : ""}
      </div>
    </div>`;
}

function renderPreDealHistory(items = [], activeId = null) {
  const panel = document.getElementById("predeal-history-panel");
  if (!panel) return;

  if (!items.length) {
    panel.innerHTML = `
      <div class="empty-state" style="padding:28px">
        <h4>No saved checks yet</h4>
        <p>Your pre-deal results will appear here after you run them.</p>
      </div>
    `;
    return;
  }

  panel.innerHTML = `
    <table class="data-table">
      <thead>
        <tr>
          <th>When</th>
          <th>Counterparty</th>
          <th>Result</th>
          <th>Notional</th>
          <th>Direction</th>
          <th>Maturity</th>
          <th>Headroom</th>
          <th style="text-align:right">Action</th>
        </tr>
      </thead>
      <tbody>
        ${items.map(item => `
          <tr ${Number(item.id) === Number(activeId) ? 'style="background:rgba(6,182,212,0.08)"' : ""}>
            <td>${escapePreDealHtml(formatPreDealTimestamp(item.created_at))}</td>
            <td>
              <div style="display:flex;flex-direction:column;gap:4px">
                <strong>${escapePreDealHtml(item.counterparty_name || `Counterparty ${item.counterparty_id || ""}`)}</strong>
                <span class="type-caption text-secondary">${escapePreDealHtml(item.product || item.trade_type || "Trade check")}</span>
              </div>
            </td>
            <td>${pill(item.result || "PASS", item.result || "PASS")}</td>
            <td>${fmtCurrency(item.notional, item.currency || "USD")}</td>
            <td>${escapePreDealHtml(item.direction || "-")}</td>
            <td>${escapePreDealHtml(item.maturity_date || "-")}</td>
            <td>${fmtCurrency(item.overall_headroom, item.currency || "USD")}</td>
            <td style="text-align:right">
              <button class="btn btn-secondary btn-sm" onclick="openStoredPreDealCheck(${Number(item.id)})">View</button>
            </td>
          </tr>
        `).join("")}
      </tbody>
    </table>
  `;
}

async function loadPreDealHistory(activeId = lastPreDealHistoryId) {
  const panel = document.getElementById("predeal-history-panel");
  if (!panel) return;

  try {
    const payload = await api("GET", "/pre-deal/history?limit=12");
    renderPreDealHistory(payload.items || [], activeId);
  } catch (error) {
    panel.innerHTML = `
      <div class="empty-state" style="padding:28px;color:var(--risk-breach)">
        Could not load stored checks: ${escapePreDealHtml(error.message)}
      </div>
    `;
  }
}

async function openStoredPreDealCheck(checkId) {
  try {
    const payload = await api("GET", `/pre-deal/history/${checkId}`);
    lastPreDealHistoryId = payload.id;
    lastPreDealResult = payload.check_result || null;
    setPreDealFormValues(payload.trade_params || {});
    if (payload.check_result) {
      renderPreDealResult(payload.check_result);
      syncPreDealContext(payload.check_result);
    }
    if (payload.advisor_text) {
      showStoredPreDealAI(payload.advisor_text);
    } else if (payload.check_result) {
      await triggerPreDealAI(payload.check_result, { historyId: payload.id, persist: true });
    }
    await loadPreDealHistory(payload.id);
  } catch (error) {
    showToast(`Could not load saved check: ${error.message}`, "error");
  }
}

async function triggerPreDealAI(result, options = {}) {
  const panel = document.getElementById("predeal-ai-panel");
  const content = document.getElementById("predeal-ai-content");
  if (!panel || !content) return;

  panel.style.display = "block";
  content.textContent = "";
  syncPreDealContext(result);

  let advisorText = "";
  await streamAI("/ai-assist/pre-deal-advice", { check_result: result }, chunk => {
    advisorText += chunk;
    content.textContent += chunk;
  });

  if (options.persist && options.historyId && advisorText.trim()) {
    try {
      await api("POST", `/pre-deal/history/${options.historyId}/advisor`, { advisor_text: advisorText });
    } catch (error) {
      showToast(`Saved result, but could not save AI advice: ${error.message}`, "warn");
    }
  }
}

async function getPreDealFix() {
  if (!lastPreDealResult) {
    showToast("Run or reopen a pre-deal check first.", "warn");
    return;
  }

  const panel = document.getElementById("predeal-ai-panel");
  const content = document.getElementById("predeal-ai-content");
  if (!panel || !content) return;

  panel.style.display = "block";
  content.textContent = "";
  await streamAI(
    "/ai-assist/pre-deal-advice",
    { check_result: lastPreDealResult, ask_for_fix: true },
    chunk => { content.textContent += chunk; }
  );
}

async function runPreDealCheck(event) {
  event.preventDefault();
  const btn = document.getElementById("pd-submit-btn");
  btn.disabled = true;
  btn.textContent = "Checking...";

  const fd = new FormData(event.target);
  const body = Object.fromEntries(fd.entries());
  body.counterparty_id = parseInt(body.counterparty_id, 10);
  body.notional = parseFloat(body.notional);
  body.upfront_collateral = body.upfront_collateral ? parseFloat(body.upfront_collateral) : 0;

  currentRecord = { screen: "pre-deal", trade_params: body };
  if (typeof updateCopilotContext === "function") {
    updateCopilotContext(currentScreen);
  }

  try {
    const result = await api("POST", "/pre-deal/check", body);
    lastPreDealResult = result;
    lastPreDealHistoryId = result.history_id || null;
    renderPreDealResult(result);

    if (!result.history_saved) {
      showToast(`Check ran, but save failed: ${result.history_error || "unknown error"}`, "warn");
    }

    await triggerPreDealAI(result, {
      historyId: lastPreDealHistoryId,
      persist: Boolean(lastPreDealHistoryId),
    });
    await loadPreDealHistory(lastPreDealHistoryId);
  } catch (error) {
    document.getElementById("predeal-result-panel").innerHTML = `
      <div class="card"><div class="card-body">
        <p class="text-breach type-detail">Check failed: ${escapePreDealHtml(error.message)}</p>
      </div></div>`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Credit Check";
  }
}

async function loadPreDeal(params = {}) {
  const requestId = params.__requestId;
  const signal = typeof getNavigationSignal === "function" ? getNavigationSignal(requestId) : null;
  const content = document.getElementById("main-content");
  if (!content) return;

  content.innerHTML = `
    <div class="page-header">
      <h1>Pre-Deal Credit Check</h1>
      <p class="text-muted">Check credit availability before booking a trade, then reopen the saved result whenever you need it.</p>
    </div>

    <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px;align-items:start">
      <div class="card">
        <div class="card-header"><h3>Trade Parameters</h3></div>
        <div class="card-body">
          <form id="predeal-form" onsubmit="runPreDealCheck(event)">
            <div class="form-group">
              <label class="form-label">Counterparty *</label>
              <select class="form-control" id="pd-counterparty" name="counterparty_id" required disabled>
                <option value="">Loading counterparties...</option>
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

      <div id="predeal-result-panel">
        <div class="card" style="border:2px dashed var(--border)">
          <div class="card-body" style="text-align:center;padding:48px">
            <div class="type-page-title" style="margin-bottom:12px">Search</div>
            <p class="text-muted">Enter trade parameters and run the credit check</p>
          </div>
        </div>
      </div>
    </div>

    <div id="predeal-ai-panel" style="display:none;margin-top:20px">
      <div class="card" style="border-left:3px solid var(--accent)">
        <div class="card-header">
          <h3>AI Credit Advisor</h3>
        </div>
        <div class="card-body" id="predeal-ai-content" style="white-space:pre-wrap;line-height:1.6"></div>
      </div>
    </div>

    <div class="card" style="margin-top:20px">
      <div class="card-header" style="display:flex;align-items:center;justify-content:space-between;gap:12px">
        <div>
          <h3 style="margin:0">Stored Check History</h3>
          <p class="text-muted" style="margin:4px 0 0">Recent pre-deal results for your user account.</p>
        </div>
        <button class="btn btn-secondary btn-sm" onclick="loadPreDealHistory()">Refresh</button>
      </div>
      <div class="card-body" id="predeal-history-panel">
        <div class="empty-state" style="padding:28px">Loading stored checks...</div>
      </div>
    </div>
  `;

  try {
    const sel = document.getElementById("pd-counterparty");
    const cachedCounterparties = getCachedPreDealCounterparties();
    if (cachedCounterparties.length) {
      renderPreDealCounterpartyOptions(sel, cachedCounterparties);
    }

    const qs = new URLSearchParams({ limit: 200, include_limit_summary: "false" });
    let counterparties = [];
    let lastError = null;

    for (let attempt = 1; attempt <= 2; attempt += 1) {
      try {
        const payload = await api("GET", "/counterparties/?" + qs.toString(), null, { signal });
        counterparties = normalizePreDealCounterparties(payload);
        lastError = null;
        break;
      } catch (error) {
        if (typeof isAbortError === "function" && isAbortError(error)) throw error;
        lastError = error;
        if (attempt < 2) await waitForPreDealRetry(400);
      }
    }

    if (typeof isCurrentNavigation === "function" && !isCurrentNavigation("pre-deal", requestId) && !isCurrentNavigation("pre-deal-check", requestId)) {
      return;
    }

    if (lastError) throw lastError;

    if (!counterparties.length) {
      sel.innerHTML = '<option value="">No counterparties available</option>';
      sel.disabled = true;
      showToast("No counterparties are available for pre-deal checks.", "warn");
    } else {
      if (typeof setResourceCache === "function") {
        setResourceCache("dashboard:counterparties", counterparties);
        setResourceCache("counterparties:list", counterparties);
      }
      renderPreDealCounterpartyOptions(sel, counterparties);
    }
  } catch (error) {
    if (typeof isAbortError === "function" && isAbortError(error)) return;
    const sel = document.getElementById("pd-counterparty");
    const cachedCounterparties = getCachedPreDealCounterparties();
    if (cachedCounterparties.length) {
      renderPreDealCounterpartyOptions(sel, cachedCounterparties);
      showToast(`Could not refresh counterparties: ${error.message}`, "warn");
    } else {
      sel.innerHTML = '<option value="">Failed to load counterparties</option>';
      sel.disabled = true;
      showToast(`Could not load counterparties: ${error.message}`, "error");
    }
  }

  await loadPreDealHistory();
}
