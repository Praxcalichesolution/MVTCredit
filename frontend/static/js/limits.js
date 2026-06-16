/* ============================================================================
   MVT-Credit - limits.js
   Credit limits workspace with cached list/detail loading and utilisation cues
   ============================================================================ */

screenLoaders["limits"] = loadLimits;

const LIMIT_FIELD_STYLE = "";
const LIMIT_LABEL_STYLE = "";
const LIMIT_MODAL_HEADER_STYLE = "display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)";
const LIMIT_MODAL_FOOTER_STYLE = "display:flex;justify-content:flex-end;gap:8px;padding-top:12px;border-top:1px solid var(--border)";
const LIMITS_LIST_CACHE_PREFIX = "limits:list:";
const LIMITS_DETAIL_CACHE_PREFIX = "limits:detail:";
const LIMITS_EXPOSURE_CACHE_PREFIX = "limits:exposure:";
const LIMITS_AI_CACHE_PREFIX = "limits:ai:";
const LIMITS_LIST_TTL_MS = 120000;
const LIMITS_DETAIL_TTL_MS = 300000;
const LIMITS_EXPOSURE_TTL_MS = 180000;
const LIMITS_AI_TTL_MS = 600000;

let limitFilters = { status: "", limit_type: "", limit_kind: "" };
let limitsScreenState = {
  selectedLimitId: null,
  loadingList: false,
  loadingDetail: false,
};

function limitRound(value, decimals = 2) {
  const factor = 10 ** decimals;
  return Math.round(Number(value || 0) * factor) / factor;
}

function limitRowRiskClass(pct) {
  if (pct == null) return "safe";
  if (pct >= 100) return "critical";
  if (pct >= 90) return "breach";
  if (pct >= 75) return "warn";
  return "safe";
}

function limitsListCacheKey(filters = limitFilters) {
  const qs = new URLSearchParams();
  ["status", "limit_type", "limit_kind"].forEach(key => {
    if (filters[key]) qs.set(key, filters[key]);
  });
  qs.set("limit", "200");
  return `${LIMITS_LIST_CACHE_PREFIX}${qs.toString()}`;
}

function limitDetailCacheKey(limitId) {
  return `${LIMITS_DETAIL_CACHE_PREFIX}${limitId}`;
}

function limitExposureCacheKey(counterpartyId) {
  return `${LIMITS_EXPOSURE_CACHE_PREFIX}${counterpartyId}`;
}

function limitAiCacheKey(limitId) {
  return `${LIMITS_AI_CACHE_PREFIX}${limitId}`;
}

function limitUtilisationFromAmounts(limitAmount, usedAmount, currency) {
  const limit = Number(limitAmount || 0);
  const used = Number(usedAmount || 0);
  const available = Math.max(limit - used, 0);
  const pct = limit > 0 ? limitRound((used / limit) * 100, 2) : 0;
  let colourBand = "safe";
  if (pct > 100) colourBand = "exceeded";
  else if (pct > 90) colourBand = "breach";
  else if (pct >= 75) colourBand = "warn";
  return {
    used: limitRound(used, 2),
    available: limitRound(available, 2),
    limit_amount: limitRound(limit, 2),
    pct,
    colour_band: colourBand,
    currency: currency || "USD",
  };
}

function normalizeLimitRecord(limit = {}, fallback = null) {
  limit = limit || {};
  const base = fallback || {};
  const limitAmount = limit.limit_amount ?? base.limit_amount ?? 0;
  const usedAmount = limit.used_amount ?? base.used_amount ?? 0;
  const currency = limit.currency ?? base.currency ?? "USD";
  return {
    ...base,
    ...limit,
    limit_amount: Number(limitAmount || 0),
    used_amount: Number(usedAmount || 0),
    utilisation: limit.utilisation || base.utilisation || limitUtilisationFromAmounts(limitAmount, usedAmount, currency),
  };
}

function setLimitRecordCache(limit) {
  const normalized = normalizeLimitRecord(limit);
  if (!normalized.id) return normalized;
  setResourceCache(limitDetailCacheKey(normalized.id), normalized);
  if (normalized.ai_recommendation) {
    setResourceCache(limitAiCacheKey(normalized.id), normalized.ai_recommendation);
  }
  return normalized;
}

function updateLimitInMemory(limit) {
  const normalized = setLimitRecordCache(limit);
  if (!normalized.id) return normalized;

  if (Array.isArray(window._limitsData)) {
    window._limitsData = window._limitsData.map(item => item.id === normalized.id
      ? { ...item, ...normalized }
      : item);
  }
  if (window._limitDetail?.id === normalized.id) {
    window._limitDetail = { ...window._limitDetail, ...normalized };
  }
  return normalized;
}

function setLimitAiCache(limitId, text) {
  if (!limitId || !text) return;
  setResourceCache(limitAiCacheKey(limitId), text);
  const row = Array.isArray(window._limitsData)
    ? window._limitsData.find(item => item.id === limitId)
    : null;
  if (row) row.ai_recommendation = text;
  const cachedDetail = getResourceCache(limitDetailCacheKey(limitId), LIMITS_DETAIL_TTL_MS)?.value;
  if (cachedDetail) {
    setResourceCache(limitDetailCacheKey(limitId), { ...cachedDetail, ai_recommendation: text });
  }
  if (window._limitDetail?.id === limitId) {
    window._limitDetail.ai_recommendation = text;
  }
}

function invalidateLimitCaches(limitId = null, counterpartyId = null) {
  clearResourceCache(LIMITS_LIST_CACHE_PREFIX);
  if (limitId != null) {
    clearResourceCache(limitDetailCacheKey(limitId));
    clearResourceCache(limitAiCacheKey(limitId));
  } else {
    clearResourceCache(LIMITS_DETAIL_CACHE_PREFIX);
    clearResourceCache(LIMITS_AI_CACHE_PREFIX);
  }
  if (counterpartyId != null) clearResourceCache(limitExposureCacheKey(counterpartyId));
}

function getLimitRecordSnapshot(limitId) {
  const targetId = Number(limitId);
  return normalizeLimitRecord(
    (window._limitsData || []).find(item => Number(item.id) === targetId)
      || (window._limitDetail && Number(window._limitDetail.id) === targetId ? window._limitDetail : null)
      || getResourceCache(limitDetailCacheKey(targetId), LIMITS_DETAIL_TTL_MS)?.value
      || null
  );
}

async function fetchLimitRecord(limitId, options = {}) {
  const targetId = Number(limitId);
  const snapshot = options.forceRefresh ? null : getLimitRecordSnapshot(targetId);
  const hasFullDetail = snapshot?.id
    && Array.isArray(snapshot.reservations)
    && Array.isArray(snapshot.reallocations_from)
    && Array.isArray(snapshot.reallocations_to);

  if (hasFullDetail && !options.forceRefresh) return snapshot;

  const detail = await api("GET", "/limits/" + targetId);
  return updateLimitInMemory(detail);
}

async function refreshCounterpartyLimitTab(counterpartyId) {
  if (!counterpartyId || currentScreen !== "counterparty-detail") return;
  if (Number(window._cpDetail?.id) !== Number(counterpartyId)) return;

  clearResourceCache(counterpartyTabCacheKey(counterpartyId, "limits"));

  const activeTab = document.querySelector("#cp-tabs .counterparty-tab.is-active");
  if (activeTab?.dataset.tab === "limits" && typeof window.switchCPTab === "function") {
    await window.switchCPTab("limits", activeTab);
  }
}

async function refreshLimitViewsAfterAction(limitId, counterpartyId = null) {
  const requestId = navigationRequestId;
  const selectedId = Number(limitId || limitsScreenState.selectedLimitId || 0);

  invalidateLimitCaches(limitId || null, counterpartyId);

  if (currentScreen === "limits") {
    await loadLimitsData({ requestId, preserveSelection: true });
    return;
  }

  if (selectedId && document.getElementById("limits-detail-shell")) {
    await focusLimitWorkbench(selectedId, { requestId });
  }

  await refreshCounterpartyLimitTab(counterpartyId);
}

async function restoreParentLimitModal(limitId) {
  const overlay = document.getElementById("modal-overlay");
  if (overlay?.style.display === "flex") {
    await showLimitDetail(limitId, { stack: false, forceRefresh: true });
  }
}

function readLimitFiltersFromDom() {
  return {
    status: document.getElementById("lim-status")?.value || "",
    limit_type: document.getElementById("lim-type")?.value || "",
    limit_kind: document.getElementById("lim-kind")?.value || "",
  };
}

function buildLimitQueryString(filters = limitFilters) {
  const qs = new URLSearchParams({
    limit: "200",
    status: filters.status || "",
    limit_type: filters.limit_type || "",
    limit_kind: filters.limit_kind || "",
  });
  Array.from(qs.entries()).forEach(([key, value]) => {
    if (!value) qs.delete(key);
  });
  qs.set("limit", "200");
  return qs.toString();
}

function getLimitsSummary(limits = []) {
  const total = limits.length;
  const open = limits.filter(limit => limit.status === "Open").length;
  const highUtil = limits.filter(limit => Number(limit.utilisation?.pct || 0) >= 75).length;
  const breached = limits.filter(limit => Number(limit.utilisation?.pct || 0) > 100).length;
  const totalCapacity = limits.reduce((sum, limit) => sum + Number(limit.limit_amount || 0), 0);
  const totalUsed = limits.reduce((sum, limit) => sum + Number(limit.used_amount || 0), 0);
  const avgUtil = totalCapacity > 0 ? (totalUsed / totalCapacity) * 100 : 0;
  const counterparties = new Set(limits.map(limit => limit.counterparty_id).filter(Boolean)).size;
  return {
    total,
    open,
    highUtil,
    breached,
    totalCapacity,
    totalUsed,
    avgUtil,
    counterparties,
  };
}

function renderLimitsSummary(limits = [], loading = false) {
  const summary = document.getElementById("limits-summary-strip");
  const meta = document.getElementById("limits-results-meta");
  if (!summary || !meta) return;

  const metrics = getLimitsSummary(limits);
  summary.innerHTML = `
    <div class="limits-summary-card">
      <span class="limits-summary-label">Lines</span>
      <strong>${loading && !metrics.total ? "Loading..." : metrics.total}</strong>
      <small>${loading ? "Refreshing register" : `${metrics.open} open lines`}</small>
    </div>
    <div class="limits-summary-card">
      <span class="limits-summary-label">Counterparties</span>
      <strong>${loading && !metrics.counterparties ? "..." : metrics.counterparties}</strong>
      <small>Names covered by these limits</small>
    </div>
    <div class="limits-summary-card">
      <span class="limits-summary-label">Used</span>
      <strong>${loading && !metrics.totalUsed ? "..." : fmtCurrency(metrics.totalUsed)}</strong>
      <small>Of ${loading && !metrics.totalCapacity ? "..." : fmtCurrency(metrics.totalCapacity)} approved</small>
    </div>
    <div class="limits-summary-card">
      <span class="limits-summary-label">Hot Spots</span>
      <strong class="${metrics.highUtil ? "negative" : ""}">${loading && !metrics.highUtil ? "..." : metrics.highUtil}</strong>
      <small>${metrics.breached} over limit</small>
    </div>
    <div class="limits-summary-card limits-summary-card-accent">
      <span class="limits-summary-label">Average Utilisation</span>
      <strong>${loading && !metrics.avgUtil ? "..." : fmtPct(metrics.avgUtil)}</strong>
      <small>Weighted across loaded lines</small>
    </div>
  `;

  meta.textContent = loading && !limits.length
    ? "Loading limits, utilisation, and AI-ready context..."
    : `${metrics.total} limits loaded. ${metrics.highUtil} lines are above 75% utilisation.`;
}

function renderLimitsTableSkeleton() {
  return `
    <div class="limits-loading-shell">
      <div class="limits-loading-row"></div>
      <div class="limits-loading-row"></div>
      <div class="limits-loading-row"></div>
      <div class="limits-loading-row"></div>
      <div class="limits-loading-row"></div>
    </div>`;
}

function renderLimitsEmptySelection() {
  const shell = document.getElementById("limits-detail-shell");
  if (!shell) return;
  shell.innerHTML = `
    <div class="card-body limits-detail-empty">
      <div>
        <div class="dashboard-eyebrow">Selection workbench</div>
        <h3>Pick a limit line</h3>
        <p>Select a row to review current utilisation, tenor mix, headroom by line, and the cached AI recommendation for that counterparty.</p>
      </div>
    </div>`;
}

function renderLimitsTable(limits = []) {
  const container = document.getElementById("limits-table-container");
  if (!container) return;

  if (!limits.length) {
    container.innerHTML = `<div class="empty-state" style="padding:40px">No limits found matching the selected filters.</div>`;
    renderLimitsEmptySelection();
    return;
  }

  function kindPillClass(kind) {
    return kind === "Hard" ? "breach" : kind === "Soft" ? "warn" : "active";
  }

  container.innerHTML = `
    <table class="data-table limits-data-table">
      <thead><tr>
        <th>Counterparty</th><th>Type</th><th>Kind</th><th>Scope</th>
        <th>Currency</th><th>Limit</th><th>Used</th><th>Available</th>
        <th>Utilisation</th><th>Status</th><th>Valid To</th><th>AI</th><th>View</th>
      </tr></thead>
      <tbody>
        ${limits.map(limit => {
          const normalized = normalizeLimitRecord(limit);
          const pct = Number(normalized.utilisation?.pct || 0);
          const available = Number(normalized.utilisation?.available ?? (normalized.limit_amount - normalized.used_amount));
          const selectedClass = limitsScreenState.selectedLimitId === normalized.id ? "is-selected" : "";
          return `
            <tr class="risk-row-${limitRowRiskClass(pct)} limits-table-row ${selectedClass}"
                onclick="focusLimitWorkbench(${normalized.id})">
              <td>
                <div class="counterparty-name-cell">
                  <strong>${escapeHtml(normalized.counterparty_name || "-")}</strong>
                  <span>#${normalized.id}</span>
                </div>
              </td>
              <td>${escapeHtml(normalized.limit_type || "-")}</td>
              <td>${pill(normalized.limit_kind || "-", kindPillClass(normalized.limit_kind))}</td>
              <td>${escapeHtml(normalized.product || normalized.portfolio || normalized.internal_entity || "Global")}</td>
              <td>${escapeHtml(normalized.currency || "-")}</td>
              <td>${fmtCurrency(normalized.limit_amount, normalized.currency)}</td>
              <td>${fmtCurrency(normalized.used_amount, normalized.currency)}</td>
              <td>${fmtCurrency(available, normalized.currency)}</td>
              <td>${utilBar(pct)}</td>
              <td>${pill(normalized.status || "-", normalized.status || "active")}</td>
              <td>${fmtDate(normalized.valid_to)}</td>
              <td>
                <button class="btn btn-sm ai-btn limits-inline-ai-btn"
                        onclick="event.stopPropagation();getLimitAI(${normalized.id},this)"
                        title="Show cached or fresh AI recommendation">AI</button>
              </td>
              <td>
                <button class="btn btn-sm btn-secondary"
                        onclick="event.stopPropagation();showLimitDetail(${normalized.id})">Open</button>
              </td>
            </tr>`;
        }).join("")}
      </tbody>
    </table>`;
}

function renderLimitTenorVisuals(detail = {}) {
  const rows = detail.tenor_breakdown || [];
  if (!rows.length) {
    return `<div class="empty-state" style="padding:24px">No tenor exposure rows are available for this counterparty yet.</div>`;
  }

  return `
    <div class="limit-tenor-list">
      ${rows.map(row => {
        const pct = Math.max(0, Math.min(Number(row.utilisation_pct || 0), 140));
        return `
          <div class="limit-tenor-row">
            <div class="limit-tenor-head">
              <strong>${escapeHtml(row.time_bucket || "Unknown")}</strong>
              <span>${fmtCurrency(row.net_mtm)}</span>
            </div>
            <div class="limit-tenor-bar-track">
              <div class="limit-tenor-bar-fill ${riskClass(pct) || "risk-safe"}" style="width:${Math.max(8, Math.min(pct, 100))}%"></div>
            </div>
            <div class="limit-tenor-meta">
              <span>${fmtPct(pct)} of approved line</span>
              <span>Limit basis ${fmtCurrency(row.limit_amount)}</span>
            </div>
          </div>`;
      }).join("")}
    </div>`;
}

function renderLimitHeadroomTable(limit, detail = {}) {
  const rows = detail.limit_headroom || [];
  if (!rows.length) {
    return `<div class="empty-state" style="padding:24px">Headroom by limit will appear once exposure detail is available.</div>`;
  }

  return `
    <table class="data-table limits-headroom-table">
      <thead><tr><th>Line</th><th>Status</th><th>Limit</th><th>Used</th><th>Headroom</th><th>Utilisation</th></tr></thead>
      <tbody>
        ${rows.map(row => {
          const activeClass = row.limit_id === limit.id ? "is-selected" : "";
          return `
            <tr class="${activeClass}">
              <td>
                <div class="counterparty-name-cell">
                  <strong>${escapeHtml(row.limit_type || "-")}</strong>
                  <span>${escapeHtml(row.limit_kind || "-")} / #${row.limit_id}</span>
                </div>
              </td>
              <td>${pill(row.status || "-", row.status || "active")}</td>
              <td>${fmtCurrency(row.limit_amount, row.currency)}</td>
              <td>${fmtCurrency(row.used_amount, row.currency)}</td>
              <td>${fmtCurrency(row.headroom, row.currency)}</td>
              <td>${utilBar(row.utilisation_pct)}</td>
            </tr>`;
        }).join("")}
      </tbody>
    </table>`;
}

function renderLimitWorkbench(limit, detail = null, loading = false) {
  const shell = document.getElementById("limits-detail-shell");
  if (!shell) return;
  if (!limit?.id) {
    renderLimitsEmptySelection();
    return;
  }

  const normalized = normalizeLimitRecord(limit);
  const aiText = getResourceCache(limitAiCacheKey(normalized.id), LIMITS_AI_TTL_MS)?.value
    || normalized.ai_recommendation
    || "";
  const available = Number(normalized.utilisation?.available ?? (normalized.limit_amount - normalized.used_amount));
  const totalNetExposure = Number(detail?.total_net_exposure || detail?.net_exposure || 0);
  const totalGrossExposure = Number(detail?.total_gross_exposure || detail?.gross_exposure || 0);
  const headroomRow = (detail?.limit_headroom || []).find(row => row.limit_id === normalized.id) || null;
  const focusHeadroom = Number(headroomRow?.headroom ?? available);

  shell.innerHTML = `
    <div class="card-body limits-detail-body">
      <div class="limits-detail-header">
        <div>
          <div class="dashboard-eyebrow">Selection workbench</div>
          <h3>${escapeHtml(normalized.counterparty_name || "Counterparty")} - ${escapeHtml(normalized.limit_type || "Limit")} ${escapeHtml(normalized.limit_kind || "")}</h3>
          <p class="text-muted type-caption">Limit #${normalized.id} | ${escapeHtml(normalized.product || normalized.portfolio || normalized.internal_entity || "Global scope")}</p>
        </div>
        <div class="limits-detail-actions">
          <button class="btn btn-secondary btn-sm" onclick="showLimitDetail(${normalized.id})">Open modal</button>
          <button class="btn btn-secondary btn-sm" onclick="showReserveModal(${normalized.id})">Reserve</button>
          <button class="btn btn-secondary btn-sm" onclick="showReallocModal(${normalized.id})">Reallocate</button>
          <button class="btn btn-primary btn-sm ai-btn" onclick="streamLimitAI(${normalized.id})">${aiText ? "Refresh AI" : "Load AI"}</button>
        </div>
      </div>

      <div class="limits-hero-strip">
        <div class="limits-hero-card">
          <span>Approved</span>
          <strong>${fmtCurrency(normalized.limit_amount, normalized.currency)}</strong>
          <small>${pill(normalized.status || "-", normalized.status || "active")}</small>
        </div>
        <div class="limits-hero-card">
          <span>Used now</span>
          <strong>${fmtCurrency(normalized.used_amount, normalized.currency)}</strong>
          <small>${fmtPct(normalized.utilisation?.pct || 0)} utilised</small>
        </div>
        <div class="limits-hero-card">
          <span>Headroom</span>
          <strong class="${focusHeadroom < 0 ? "negative" : ""}">${fmtCurrency(focusHeadroom, normalized.currency)}</strong>
          <small>${headroomRow ? "Current line headroom" : "Based on approved less used"}</small>
        </div>
        <div class="limits-hero-card">
          <span>Exposure now</span>
          <strong>${fmtCurrency(totalNetExposure, normalized.currency)}</strong>
          <small>Gross ${fmtCurrency(totalGrossExposure, normalized.currency)}</small>
        </div>
      </div>

      <div class="limits-util-band">
        <div>
          <div class="dashboard-eyebrow">Utilisation signal</div>
          <h4>Where the usage sits today</h4>
        </div>
        <div class="limits-util-band-bar">${utilBar(normalized.utilisation?.pct)}</div>
      </div>

      <div class="limits-detail-grid">
        <section class="limits-detail-panel">
          <div class="limits-panel-head">
            <div>
              <h4>Exposure by tenor bucket</h4>
              <p>Shows where the current exposure is sitting across time buckets for this counterparty.</p>
            </div>
            ${loading && !detail ? '<span class="pill pill-pending">Loading live exposure</span>' : ""}
          </div>
          ${loading && !detail
            ? renderLimitsTableSkeleton()
            : renderLimitTenorVisuals(detail || {})}
        </section>

        <section class="limits-detail-panel">
          <div class="limits-panel-head">
            <div>
              <h4>Headroom by line</h4>
              <p>Keeps the selected line in context so the screen is not just a static table.</p>
            </div>
          </div>
          ${renderLimitHeadroomTable(normalized, detail || {})}
        </section>
      </div>

      <section class="limits-detail-panel">
        <div class="limits-panel-head">
          <div>
            <h4>AI recommendation</h4>
            <p>${aiText ? "Cached recommendation is ready below. Refresh only when you want a new answer." : "No cached recommendation yet. Use the AI button to generate one once, then reuse it."}</p>
          </div>
          <div class="limits-ai-actions">
            <button class="btn btn-secondary btn-sm" onclick="streamLimitAI(${normalized.id}, false)">Show cached</button>
            <button class="btn btn-secondary btn-sm ai-btn" onclick="streamLimitAI(${normalized.id}, true)">Refresh</button>
          </div>
        </div>
        <div id="limit-ai-panel-inline" class="counterparty-review-ai-output" style="display:${aiText ? "block" : "none"}">${escapeHtml(aiText)}</div>
      </section>
    </div>`;
}

async function loadLimits(params = {}) {
  const requestId = params.__requestId;
  const content = document.getElementById("main-content");
  if (!content) return;

  limitFilters = { status: "", limit_type: "", limit_kind: "" };
  limitsScreenState = { selectedLimitId: null, loadingList: false, loadingDetail: false };

  content.innerHTML = `
    <section class="limits-screen">
      <div class="page-header counterparty-page-header">
        <div class="page-header-left">
          <div class="dashboard-eyebrow">Capacity and headroom workspace</div>
          <h1 class="page-title">Credit Limits</h1>
          <p class="page-subtitle">Review line usage faster, inspect where exposure is sitting now, and reuse AI recommendations instead of waiting for the same answer every time.</p>
        </div>
        <div class="page-header-actions counterparty-header-actions">
          <button class="btn btn-secondary counterparty-action-btn" onclick="showLimitBulkModal()"><span>Upload</span><span>Bulk Load</span></button>
          <button class="btn btn-primary counterparty-action-btn" onclick="showLimitModal()"><span>+</span><span>New Limit</span></button>
        </div>
      </div>

      <div class="limits-summary-strip" id="limits-summary-strip"></div>

      <div class="card limits-workspace-card">
        <div class="card-body">
          <div class="counterparty-filter-bar limits-filter-bar">
            <div class="counterparty-filter-group">
              <div class="counterparty-filter-field">
                <label class="counterparty-filter-label" for="lim-status">Status</label>
                <select class="form-control" id="lim-status" onchange="loadLimitsData({ requestId: navigationRequestId })">
                  <option value="">All Status</option>
                  <option>Open</option>
                  <option>Closed</option>
                  <option>Pending</option>
                  <option>Watchlist</option>
                </select>
              </div>
              <div class="counterparty-filter-field">
                <label class="counterparty-filter-label" for="lim-type">Type</label>
                <select class="form-control" id="lim-type" onchange="loadLimitsData({ requestId: navigationRequestId })">
                  <option value="">All Types</option>
                  <option>MAR</option>
                  <option>DeliveryVolume</option>
                  <option>PFE</option>
                </select>
              </div>
              <div class="counterparty-filter-field">
                <label class="counterparty-filter-label" for="lim-kind">Kind</label>
                <select class="form-control" id="lim-kind" onchange="loadLimitsData({ requestId: navigationRequestId })">
                  <option value="">All Kinds</option>
                  <option>Hard</option>
                  <option>Soft</option>
                  <option>Reserve</option>
                  <option>Ratchet</option>
                </select>
              </div>
            </div>
          </div>

          <div class="limits-results-head">
            <div>
              <h3>Limit register</h3>
              <p id="limits-results-meta">Preparing limit dataset...</p>
            </div>
            <div class="limits-results-note">Select a row to inspect live utilisation by tenor bucket, headroom by line, and the cached AI view.</div>
          </div>

          <div id="limits-table-container" class="limits-table-shell"></div>
        </div>
      </div>

      <div id="limits-detail-shell" class="card limits-detail-card"></div>
    </section>`;

  const cachedList = getResourceCache(limitsListCacheKey(limitFilters), LIMITS_LIST_TTL_MS);
  if (cachedList?.value) {
    window._limitsData = cachedList.value.map(item => normalizeLimitRecord(item));
    renderLimitsSummary(window._limitsData, false);
    renderLimitsTable(window._limitsData);
    if (window._limitsData[0]?.id) {
      focusLimitWorkbench(window._limitsData[0].id, { requestId, preferCacheOnly: true });
    } else {
      renderLimitsEmptySelection();
    }
  } else {
    renderLimitsSummary([], true);
    document.getElementById("limits-table-container").innerHTML = renderLimitsTableSkeleton();
    renderLimitsEmptySelection();
  }

  await loadLimitsData({ requestId, preserveSelection: false });
}

async function loadLimitsData(options = {}) {
  const requestId = options.requestId;
  const container = document.getElementById("limits-table-container");
  if (!container) return;

  limitFilters = readLimitFiltersFromDom();
  const cacheKey = limitsListCacheKey(limitFilters);
  const cachedList = getResourceCache(cacheKey, LIMITS_LIST_TTL_MS);

  if (cachedList?.value) {
    window._limitsData = cachedList.value.map(item => normalizeLimitRecord(item));
    renderLimitsSummary(window._limitsData, false);
    renderLimitsTable(window._limitsData);
  } else {
    renderLimitsSummary([], true);
    container.innerHTML = renderLimitsTableSkeleton();
  }

  try {
    const data = await api("GET", "/limits/?" + buildLimitQueryString(limitFilters));
    if (!isCurrentNavigation("limits", requestId)) return;

    const limits = (data.limits || data || []).map(item => normalizeLimitRecord(item));
    window._limitsData = setResourceCache(cacheKey, limits);
    renderLimitsSummary(window._limitsData, false);
    renderLimitsTable(window._limitsData);

    if (!window._limitsData.length) {
      limitsScreenState.selectedLimitId = null;
      renderLimitsEmptySelection();
      return;
    }

    const stillVisible = window._limitsData.some(item => item.id === limitsScreenState.selectedLimitId);
    const nextLimitId = options.preserveSelection && stillVisible
      ? limitsScreenState.selectedLimitId
      : window._limitsData[0].id;
    if (nextLimitId) {
      await focusLimitWorkbench(nextLimitId, { requestId });
    }
  } catch (error) {
    if (!isCurrentNavigation("limits", requestId)) return;
    if (cachedList?.value) {
      renderLimitsSummary(cachedList.value, false);
      showToast(`Could not refresh limits: ${error.message}`, "warn");
      return;
    }
    container.innerHTML = `<div class="empty-state" style="padding:40px;color:var(--risk-breach)">Error loading limits: ${escapeHtml(error.message)}</div>`;
    renderLimitsEmptySelection();
  }
}

async function focusLimitWorkbench(limitId, options = {}) {
  const requestId = options.requestId;
  const targetLimitId = Number(limitId);
  limitsScreenState.selectedLimitId = targetLimitId;

  const baseLimit = normalizeLimitRecord(
    (window._limitsData || []).find(item => Number(item.id) === targetLimitId)
      || getResourceCache(limitDetailCacheKey(targetLimitId), LIMITS_DETAIL_TTL_MS)?.value
      || null
  );
  renderLimitsTable(window._limitsData || []);

  const counterpartyId = baseLimit?.counterparty_id;
  const cachedExposure = counterpartyId
    ? getResourceCache(limitExposureCacheKey(counterpartyId), LIMITS_EXPOSURE_TTL_MS)?.value
    : null;

  renderLimitWorkbench(baseLimit, cachedExposure || null, true);
  if (options.preferCacheOnly && baseLimit?.id) return;

  try {
    let detailPromise = api("GET", "/limits/" + targetLimitId);
    let exposurePromise = counterpartyId
      ? api("GET", `/exposures/counterparty/${counterpartyId}?include_limit_headroom=true`)
      : null;

    let detail = updateLimitInMemory(await detailPromise);
    if (!isCurrentNavigation("limits", requestId) || limitsScreenState.selectedLimitId !== targetLimitId) return;

    if (!exposurePromise && detail?.counterparty_id) {
      exposurePromise = api("GET", `/exposures/counterparty/${detail.counterparty_id}?include_limit_headroom=true`);
    }

    const exposure = exposurePromise ? await exposurePromise : null;
    if (!isCurrentNavigation("limits", requestId) || limitsScreenState.selectedLimitId !== targetLimitId) return;

    if (exposure && detail?.counterparty_id) {
      setResourceCache(limitExposureCacheKey(detail.counterparty_id), exposure);
    }
    window._limitDetail = detail;
    renderLimitWorkbench(detail, exposure || cachedExposure || null, false);
    renderLimitsTable(window._limitsData || []);
  } catch (error) {
    if (!isCurrentNavigation("limits", requestId) || limitsScreenState.selectedLimitId !== targetLimitId) return;
    if (baseLimit?.id) {
      renderLimitWorkbench(baseLimit, cachedExposure || null, false);
      showToast(`Could not refresh limit detail: ${error.message}`, "warn");
      return;
    }
    const shell = document.getElementById("limits-detail-shell");
    if (shell) {
      shell.innerHTML = `<div class="card-body empty-state" style="padding:32px;color:var(--risk-breach)">Failed to load limit detail: ${escapeHtml(error.message)}</div>`;
    }
  }
}

async function getLimitAI(limitId, btn) {
  const row = btn.closest("tr");
  let resultRow = row?.nextElementSibling;
  const cachedText = getResourceCache(limitAiCacheKey(limitId), LIMITS_AI_TTL_MS)?.value
    || (window._limitsData || []).find(item => item.id === limitId)?.ai_recommendation
    || getResourceCache(limitDetailCacheKey(limitId), LIMITS_DETAIL_TTL_MS)?.value?.ai_recommendation
    || "";

  if (resultRow && resultRow.classList.contains("ai-inline-row")) {
    resultRow.remove();
    return;
  }

  resultRow = document.createElement("tr");
  resultRow.className = "ai-inline-row";
  resultRow.innerHTML = `<td colspan="13"><div class="ai-inline-result" id="lim-ai-${limitId}" style="padding:12px 16px"></div></td>`;
  row.after(resultRow);

  const el = document.getElementById(`lim-ai-${limitId}`);
  if (!el) return;

  if (cachedText) {
    el.textContent = cachedText;
    return;
  }

  el.textContent = "AI is drafting the recommendation...";
  await requestLimitAi(limitId, el, false);
}

async function requestLimitAi(limitId, targetEl, forceRefresh = false) {
  let text = "";
  await streamAI(
    "/ai-assist/limit-recommendation",
    { limit_id: limitId, force_refresh: forceRefresh },
    chunk => {
      text += chunk;
      targetEl.textContent = text;
    },
    () => {
      if (text.trim()) setLimitAiCache(limitId, text.trim());
    }
  );
}

function renderLimitReservationSection(limit) {
  const reservations = limit.reservations || [];
  if (!reservations.length) {
    return `<p class="text-muted type-caption" style="margin:0">No active reservations on this line.</p>`;
  }

  return `
    <div style="display:grid;gap:8px">
      ${reservations.map(reservation => `
        <div style="padding:10px 12px;border:1px solid var(--border);border-radius:10px;background:rgba(6,182,212,0.06)">
          <div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap">
            <strong>${escapeHtml(reservation.reservation_ref || `Reservation #${reservation.id}`)}</strong>
            <span>${fmtCurrency(reservation.amount, limit.currency)}</span>
          </div>
          <div class="type-caption text-secondary" style="margin-top:4px">
            Deal ${escapeHtml(reservation.deal_ref || "-")} | Expires ${fmtDate(reservation.expires_at)}
          </div>
        </div>
      `).join("")}
    </div>`;
}

function renderLimitReallocationSection(limit) {
  const outgoing = limit.reallocations_from || [];
  const incoming = limit.reallocations_to || [];

  if (!outgoing.length && !incoming.length) {
    return `<p class="text-muted type-caption" style="margin:0">No reallocations logged for this line yet.</p>`;
  }

  return `
    <div style="display:grid;gap:8px">
      ${outgoing.map(item => `
        <div style="padding:10px 12px;border:1px solid var(--border);border-radius:10px;background:rgba(249,115,22,0.08)">
          <div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap">
            <strong>Out to #${item.to_limit_id}</strong>
            <span>${fmtCurrency(item.amount, limit.currency)}</span>
          </div>
          <div class="type-caption text-secondary" style="margin-top:4px">
            ${escapeHtml(item.reallocation_type || "Reallocation")} | ${fmtDate(item.start_date)} - ${fmtDate(item.end_date)}
          </div>
        </div>
      `).join("")}
      ${incoming.map(item => `
        <div style="padding:10px 12px;border:1px solid var(--border);border-radius:10px;background:rgba(34,197,94,0.08)">
          <div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap">
            <strong>In from #${item.from_limit_id}</strong>
            <span>${fmtCurrency(item.amount, limit.currency)}</span>
          </div>
          <div class="type-caption text-secondary" style="margin-top:4px">
            ${escapeHtml(item.reallocation_type || "Reallocation")} | ${fmtDate(item.start_date)} - ${fmtDate(item.end_date)}
          </div>
        </div>
      `).join("")}
    </div>`;
}

async function showLimitDetail(limitId, options = {}) {
  let detail;
  try {
    detail = await fetchLimitRecord(limitId, { forceRefresh: Boolean(options.forceRefresh) });
  } catch (error) {
    showToast("Could not load limit: " + error.message, "error");
    return;
  }

  const l = normalizeLimitRecord(detail);
  const available = Number(l.utilisation?.available ?? (l.limit_amount - l.used_amount));

  openModal(`
    <div class="modal" style="padding:0;max-width:700px">
      <div class="modal-header" style="display:flex;align-items:flex-start;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <div>
          <h2 style="margin:0">Limit #${l.id} - ${escapeHtml(l.limit_type || "")} (${escapeHtml(l.limit_kind || "")})</h2>
          <p class="text-muted type-caption" style="margin:4px 0 0">${escapeHtml(l.counterparty_name || "")} | ${fmtCurrency(l.limit_amount, l.currency)}</p>
        </div>
        <button onclick="closeModal()" class="btn btn-sm" style="padding:4px 8px;flex-shrink:0">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <div style="margin-bottom:16px">${utilBar(l.utilisation?.pct)}</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px">
          <div>
            <p style="margin-bottom:6px"><strong>Used:</strong> ${fmtCurrency(l.used_amount, l.currency)}</p>
            <p style="margin-bottom:6px"><strong>Available:</strong> ${fmtCurrency(available, l.currency)}</p>
            <p style="margin-bottom:6px"><strong>Status:</strong> ${pill(l.status, l.status)}</p>
            <p style="margin-bottom:6px"><strong>Currency:</strong> ${escapeHtml(l.currency || "-")}</p>
            <p style="margin-bottom:6px"><strong>Valid:</strong> ${fmtDate(l.valid_from)} - ${fmtDate(l.valid_to)}</p>
          </div>
          <div>
            <p style="margin-bottom:6px"><strong>Scope:</strong> ${escapeHtml(l.product || l.portfolio || l.internal_entity || "Global")}</p>
            <p style="margin-bottom:6px"><strong>Max Buy Tenor:</strong> ${l.max_tenor_buy_days ? `${l.max_tenor_buy_days} days` : "-"}</p>
            <p style="margin-bottom:6px"><strong>Max Sell Tenor:</strong> ${l.max_tenor_sell_days ? `${l.max_tenor_sell_days} days` : "-"}</p>
            <p style="margin-bottom:6px">
              <strong>Ratchet:</strong> ${l.ratchet_active ? "Yes" : "No"}
              &nbsp;|&nbsp;
              <strong>Covenants:</strong> ${l.has_covenants ? "Yes" : "No"}
            </p>
          </div>
        </div>
        ${l.parent
          ? `<p style="margin-bottom:8px"><strong>Parent Limit:</strong> #${l.parent.id} - ${fmtCurrency(l.parent.limit_amount, l.currency)}</p>`
          : ""}
        ${l.children?.length
          ? `<p style="margin-bottom:12px"><strong>Child Limits:</strong> ${l.children.map(child => `#${child.id}`).join(", ")}</p>`
          : ""}
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
          <button class="btn btn-secondary" onclick="closeModal();showLimitModal(window._limitDetail)">Edit</button>
          <button class="btn btn-secondary" onclick="showReserveModal(${l.id})">Reserve</button>
          <button class="btn btn-secondary" onclick="showReallocModal(${l.id})">Reallocate</button>
          <button class="btn btn-secondary ai-btn"
                  onclick="document.getElementById('limit-ai-panel').style.display='block';streamLimitAI(${l.id})">AI Recommendation</button>
        </div>
        <div id="limit-ai-panel" class="type-caption text-secondary"
             style="display:${l.ai_recommendation ? "block" : "none"};padding:12px;border-radius:6px;background:rgba(6,182,212,0.08);border:1px solid rgba(6,182,212,0.3);white-space:pre-wrap">${escapeHtml(l.ai_recommendation || "")}</div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:16px">
          <div>
            <h4 style="margin:0 0 10px">Reservations</h4>
            ${renderLimitReservationSection(l)}
          </div>
          <div>
            <h4 style="margin:0 0 10px">Reallocations</h4>
            ${renderLimitReallocationSection(l)}
          </div>
        </div>
      </div>
    </div>`, { stack: options.stack });

  window._limitDetail = l;
}

async function streamLimitAI(limitId, forceRefresh = false) {
  const el = document.getElementById("limit-ai-panel-inline") || document.getElementById("limit-ai-panel");
  if (!el) return;

  const cachedText = getResourceCache(limitAiCacheKey(limitId), LIMITS_AI_TTL_MS)?.value
    || window._limitDetail?.ai_recommendation
    || "";

  if (cachedText && !forceRefresh) {
    el.style.display = "block";
    el.textContent = cachedText;
    return;
  }

  el.style.display = "block";
  el.textContent = "AI is drafting the recommendation...";
  await requestLimitAi(limitId, el, forceRefresh);

  if (limitsScreenState.selectedLimitId === limitId) {
    const detail = getResourceCache(limitDetailCacheKey(limitId), LIMITS_DETAIL_TTL_MS)?.value || window._limitDetail;
    const exposure = detail?.counterparty_id
      ? getResourceCache(limitExposureCacheKey(detail.counterparty_id), LIMITS_EXPOSURE_TTL_MS)?.value
      : null;
    renderLimitWorkbench(detail, exposure || null, false);
  }
}

async function showReallocModal(limitId) {
  let source;
  try {
    source = await fetchLimitRecord(limitId);
  } catch (error) {
    showToast("Could not load source limit: " + error.message, "error");
    return;
  }

  let rows = [];
  try {
    const data = await api("GET", "/limits/?status=Open&limit=200");
    rows = (data.limits || []).map(item => normalizeLimitRecord(item));
  } catch (error) {
    showToast("Could not load destination limits: " + error.message, "error");
    return;
  }

  const sourceCurrency = source.currency || "USD";
  const available = Number(source.utilisation?.available ?? (source.limit_amount - source.used_amount));
  const candidateLimits = rows
    .filter(item => Number(item.id) !== Number(source.id))
    .filter(item => (item.currency || "USD") === sourceCurrency)
    .sort((a, b) => {
      const sameCounterpartyA = Number(a.counterparty_id) === Number(source.counterparty_id) ? 0 : 1;
      const sameCounterpartyB = Number(b.counterparty_id) === Number(source.counterparty_id) ? 0 : 1;
      if (sameCounterpartyA !== sameCounterpartyB) return sameCounterpartyA - sameCounterpartyB;
      return Number(b.utilisation?.available || 0) - Number(a.utilisation?.available || 0);
    });

  if (!candidateLimits.length) {
    showToast(`No open ${sourceCurrency} destination limits are available for reallocation.`, "warn");
    return;
  }

  openModal(`
    <div class="modal" style="padding:0;max-width:720px">
      <div class="modal-header" style="${LIMIT_MODAL_HEADER_STYLE}">
        <div>
          <h2 style="margin:0">Reallocate Limit Capacity</h2>
          <p class="text-muted type-caption" style="margin:4px 0 0">From limit #${source.id} | ${escapeHtml(source.counterparty_name || "-")} | Available ${fmtCurrency(available, sourceCurrency)}</p>
        </div>
        <button onclick="closeModal()" class="btn btn-sm" style="padding:4px 8px">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveReallocation(event,${source.id})">
          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label" style="${LIMIT_LABEL_STYLE}">Destination Limit *</label>
            <select class="form-control" name="to_limit_id" required style="${LIMIT_FIELD_STYLE}">
              <option value="">Select destination</option>
              ${candidateLimits.map(item => {
                const itemAvailable = Number(item.utilisation?.available ?? (item.limit_amount - item.used_amount));
                const scope = item.product || item.portfolio || item.internal_entity || "Global";
                return `<option value="${item.id}">#${item.id} | ${escapeHtml(item.counterparty_name || "-")} | ${escapeHtml(item.limit_type || "-")} ${escapeHtml(item.limit_kind || "-")} | ${escapeHtml(scope)} | Available ${fmtCurrency(itemAvailable, item.currency)}</option>`;
              }).join("")}
            </select>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Amount *</label>
              <input class="form-control" type="number" name="amount" required min="0.01" max="${available}" step="0.01"
                     placeholder="Max ${available.toFixed(2)}" style="${LIMIT_FIELD_STYLE}">
            </div>
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Type</label>
              <select class="form-control" name="reallocation_type" style="${LIMIT_FIELD_STYLE}">
                <option>Temporary</option>
                <option>Permanent</option>
              </select>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Start Date</label>
              <input class="form-control" type="date" name="start_date" style="${LIMIT_FIELD_STYLE}">
            </div>
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">End Date</label>
              <input class="form-control" type="date" name="end_date" style="${LIMIT_FIELD_STYLE}">
            </div>
          </div>
          <div class="form-group" style="margin-bottom:16px">
            <label class="form-label" style="${LIMIT_LABEL_STYLE}">Notes</label>
            <textarea class="form-control" name="notes" rows="3" placeholder="Optional rationale or approval note" style="${LIMIT_FIELD_STYLE}"></textarea>
          </div>
          <div style="${LIMIT_MODAL_FOOTER_STYLE}">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Reallocate</button>
          </div>
        </form>
      </div>
    </div>`);
}

function showLimitModal(existing = null) {
  const ex = existing || {};
  openModal(`
    <div class="modal" style="padding:0;max-width:650px">
      <div class="modal-header" style="${LIMIT_MODAL_HEADER_STYLE}">
        <h2 style="margin:0">${ex.id ? "Edit" : "New"} Credit Limit</h2>
        <button onclick="closeModal()" class="btn btn-sm" style="padding:4px 8px">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveLimit(event,${ex.id || "null"})">
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Limit Type</label>
              <select class="form-control" name="limit_type" style="${LIMIT_FIELD_STYLE}">
                ${["MAR", "DeliveryVolume", "PFE"].map(type => `<option ${ex.limit_type === type ? "selected" : ""}>${type}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Limit Kind</label>
              <select class="form-control" name="limit_kind" style="${LIMIT_FIELD_STYLE}">
                ${["Hard", "Soft", "Reserve", "Ratchet"].map(type => `<option ${ex.limit_kind === type ? "selected" : ""}>${type}</option>`).join("")}
              </select>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Currency</label>
              <select class="form-control" name="currency" style="${LIMIT_FIELD_STYLE}">
                ${["USD", "EUR", "GBP", "JPY"].map(currency => `<option ${ex.currency === currency ? "selected" : ""}>${currency}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Limit Amount *</label>
              <input class="form-control" type="number" name="limit_amount" required min="0"
                     value="${ex.limit_amount || ""}" style="${LIMIT_FIELD_STYLE}">
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Status</label>
              <select class="form-control" name="status" style="${LIMIT_FIELD_STYLE}">
                ${["Open", "Closed", "Pending", "Watchlist"].map(status => `<option ${ex.status === status ? "selected" : ""}>${status}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Product / Scope</label>
              <input class="form-control" name="product" value="${ex.product || ""}" placeholder="e.g. Crude, Power"
                     style="${LIMIT_FIELD_STYLE}">
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Max Buy Tenor (days)</label>
              <input class="form-control" type="number" name="max_tenor_buy_days"
                     value="${ex.max_tenor_buy_days || ""}" style="${LIMIT_FIELD_STYLE}">
            </div>
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Max Sell Tenor (days)</label>
              <input class="form-control" type="number" name="max_tenor_sell_days"
                     value="${ex.max_tenor_sell_days || ""}" style="${LIMIT_FIELD_STYLE}">
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Valid From</label>
              <input class="form-control" type="date" name="valid_from"
                     value="${ex.valid_from?.split("T")[0] || ""}" style="${LIMIT_FIELD_STYLE}">
            </div>
            <div class="form-group">
              <label class="form-label" style="${LIMIT_LABEL_STYLE}">Valid To</label>
              <input class="form-control" type="date" name="valid_to"
                     value="${ex.valid_to?.split("T")[0] || ""}" style="${LIMIT_FIELD_STYLE}">
            </div>
          </div>
          <div style="display:flex;gap:20px;margin-bottom:8px">
            <label class="form-check">
              <input type="checkbox" name="has_covenants" ${ex.has_covenants ? "checked" : ""}> Has Covenants
            </label>
            <label class="form-check">
              <input type="checkbox" name="ratchet_active" ${ex.ratchet_active ? "checked" : ""}> Ratchet Active
            </label>
          </div>
          <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px;${LIMIT_MODAL_FOOTER_STYLE}">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Limit</button>
          </div>
        </form>
      </div>
    </div>`);
}

async function saveLimit(event, id) {
  event.preventDefault();
  const fd = new FormData(event.target);
  const body = Object.fromEntries(fd.entries());

  body.limit_amount = parseFloat(body.limit_amount);
  body.has_covenants = fd.get("has_covenants") === "on";
  body.ratchet_active = fd.get("ratchet_active") === "on";
  if (body.max_tenor_buy_days) body.max_tenor_buy_days = parseInt(body.max_tenor_buy_days, 10);
  if (body.max_tenor_sell_days) body.max_tenor_sell_days = parseInt(body.max_tenor_sell_days, 10);

  ["product", "portfolio", "internal_entity", "valid_from", "valid_to"].forEach(key => {
    if (body[key] === "") delete body[key];
  });

  try {
    let response;
    if (id) {
      response = await api("PUT", "/limits/" + id, body);
      showToast("Limit updated", "success");
    } else {
      response = await api("POST", "/limits/", body);
      showToast("Limit created", "success");
    }
    invalidateLimitCaches(response?.id || id, response?.counterparty_id || window._limitDetail?.counterparty_id || null);
    closeModal();
    await loadLimitsData({ requestId: navigationRequestId, preserveSelection: Boolean(id) });
  } catch (error) {
    showToast("Error: " + error.message, "error");
  }
}

async function showReserveModal(limitId) {
  let detail = getLimitRecordSnapshot(limitId);
  if (!detail?.id) {
    try {
      detail = await fetchLimitRecord(limitId);
    } catch (error) {
      showToast("Could not load limit: " + error.message, "error");
      return;
    }
  }

  const available = Number(detail.utilisation?.available ?? (detail.limit_amount - detail.used_amount));

  openModal(`
    <div class="modal" style="padding:0">
      <div class="modal-header" style="${LIMIT_MODAL_HEADER_STYLE}">
        <div>
          <h2 style="margin:0">Reserve Limit Capacity</h2>
          <p class="text-muted type-caption" style="margin:4px 0 0">Limit #${detail.id} | Available ${fmtCurrency(available, detail.currency)}</p>
        </div>
        <button onclick="closeModal()" class="btn btn-sm" style="padding:4px 8px">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveReservation(event,${limitId})">
          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label" style="${LIMIT_LABEL_STYLE}">Amount *</label>
            <input class="form-control" type="number" name="amount" required min="0.01" max="${available}" step="0.01"
                   placeholder="Max ${available.toFixed(2)}" style="${LIMIT_FIELD_STYLE}">
          </div>
          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label" style="${LIMIT_LABEL_STYLE}">Deal Reference</label>
            <input class="form-control" name="deal_ref" placeholder="e.g. DEAL-2026-001" style="${LIMIT_FIELD_STYLE}">
          </div>
          <div class="form-group" style="margin-bottom:16px">
            <label class="form-label" style="${LIMIT_LABEL_STYLE}">Expires In (minutes)</label>
            <input class="form-control" type="number" name="expires_in_minutes" value="30" min="5" style="${LIMIT_FIELD_STYLE}">
          </div>
          <div style="${LIMIT_MODAL_FOOTER_STYLE}">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Reserve</button>
          </div>
        </form>
      </div>
    </div>`);
}

async function saveReservation(event, limitId) {
  event.preventDefault();
  const fd = new FormData(event.target);
  const source = getLimitRecordSnapshot(limitId);
  const body = {
    amount: parseFloat(fd.get("amount")),
    deal_ref: fd.get("deal_ref") || undefined,
    expires_in_minutes: parseInt(fd.get("expires_in_minutes"), 10),
  };

  if (!(body.amount > 0)) {
    showToast("Reservation amount must be greater than zero.", "warn");
    return;
  }

  try {
    await api("POST", "/limits/" + limitId + "/reserve", body);
    showToast("Reservation created", "success");
    closeModal();
    await refreshLimitViewsAfterAction(limitId, source?.counterparty_id || window._limitDetail?.counterparty_id || null);
    await restoreParentLimitModal(limitId);
  } catch (error) {
    showToast("Error: " + error.message, "error");
  }
}

async function saveReallocation(event, limitId) {
  event.preventDefault();
  const fd = new FormData(event.target);
  const source = getLimitRecordSnapshot(limitId);
  const toLimitId = parseInt(fd.get("to_limit_id"), 10);
  const amount = parseFloat(fd.get("amount"));
  const startDate = fd.get("start_date") || undefined;
  const endDate = fd.get("end_date") || undefined;
  const body = {
    to_limit_id: toLimitId,
    amount,
    reallocation_type: fd.get("reallocation_type") || "Temporary",
    start_date: startDate,
    end_date: endDate,
    notes: fd.get("notes") || undefined,
  };

  if (!Number.isFinite(toLimitId)) {
    showToast("Choose a destination limit.", "warn");
    return;
  }
  if (!(amount > 0)) {
    showToast("Reallocation amount must be greater than zero.", "warn");
    return;
  }
  if (startDate && endDate && new Date(endDate) < new Date(startDate)) {
    showToast("End date cannot be before start date.", "warn");
    return;
  }

  try {
    await api("POST", `/limits/${limitId}/reallocate`, body);
    showToast(`Reallocation created to limit #${toLimitId}`, "success");
    closeModal();
    await refreshLimitViewsAfterAction(limitId, source?.counterparty_id || window._limitDetail?.counterparty_id || null);
    await restoreParentLimitModal(limitId);
  } catch (error) {
    showToast("Error: " + error.message, "error");
  }
}

function showLimitBulkModal() {
  openModal(`
    <div class="modal" style="padding:0;max-width:680px">
      <div class="modal-header" style="${LIMIT_MODAL_HEADER_STYLE}">
        <h2 style="margin:0">Bulk Upload Credit Limits</h2>
        <button onclick="closeModal()" class="btn btn-sm" style="padding:4px 8px">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <p class="text-muted" style="margin-bottom:12px">Upload CSV with columns like <code>counterparty_id,limit_type,limit_kind,currency,limit_amount,status,product,max_tenor_buy_days,max_tenor_sell_days,ratchet_active,has_covenants</code>.</p>
        <input id="limit-bulk-file" type="file" accept=".csv" class="form-control">
        <div style="${LIMIT_MODAL_FOOTER_STYLE};margin-top:16px">
          <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
          <button type="button" class="btn btn-primary" onclick="submitLimitBulk()">Validate and Import</button>
        </div>
        <div id="limit-bulk-result" style="display:none;margin-top:12px;white-space:pre-wrap"></div>
      </div>
    </div>`);
}

async function submitLimitBulk() {
  const file = document.getElementById("limit-bulk-file")?.files?.[0];
  const result = document.getElementById("limit-bulk-result");
  if (!file || !result) {
    showToast("Choose a CSV file first", "warn");
    return;
  }

  const rows = parseCsvText(await file.text()).map(row => ({
    ...row,
    counterparty_id: row.counterparty_id ? parseInt(row.counterparty_id, 10) : undefined,
    limit_amount: row.limit_amount ? parseFloat(row.limit_amount) : undefined,
    max_tenor_buy_days: row.max_tenor_buy_days ? parseInt(row.max_tenor_buy_days, 10) : undefined,
    max_tenor_sell_days: row.max_tenor_sell_days ? parseInt(row.max_tenor_sell_days, 10) : undefined,
    ratchet_active: String(row.ratchet_active).toLowerCase() === "true",
    has_covenants: String(row.has_covenants).toLowerCase() === "true",
  }));

  result.style.display = "block";
  result.textContent = "Validating...";

  const preview = await api("POST", "/limits/bulk-upsert", { rows, dry_run: true });
  if (preview.errors?.length) {
    result.textContent = `Validation errors:\n${preview.errors.map(error => `Row ${error.row}: ${error.message}`).join("\n")}`;
    return;
  }

  const commit = await api("POST", "/limits/bulk-upsert", { rows, dry_run: false });
  invalidateLimitCaches();
  result.textContent = `Imported successfully. Created: ${commit.created || 0}, Updated: ${commit.updated || 0}`;
  await loadLimitsData({ requestId: navigationRequestId, preserveSelection: false });
}
