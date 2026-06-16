/* ============================================================================
   MVT-Credit - counterparties.js
   Counterparty list and detail workbench
   ============================================================================ */

screenLoaders["counterparties"] = loadCounterparties;
screenLoaders["counterparty-detail"] = (params = {}) => loadCounterpartyDetail(params);

let cpFilters = { search: "", status: "", country: "" };
const FIELD_STYLE = "";
const LABEL_STYLE = "";
const MODAL_HEADER_STYLE = "display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)";
const MODAL_FOOTER_STYLE = "display:flex;justify-content:flex-end;gap:8px;padding-top:12px;border-top:1px solid var(--border)";
const COUNTERPARTY_LIST_CACHE_KEY = "counterparties:list";
const COUNTERPARTY_DETAIL_CACHE_PREFIX = "counterparty:detail:";
const COUNTERPARTY_TAB_CACHE_PREFIX = "counterparty:tab:";
const COUNTERPARTY_LIST_TTL_MS = 120000;
const COUNTERPARTY_DETAIL_TTL_MS = 300000;
const COUNTERPARTY_TAB_TTL_MS = 180000;

function counterpartyDetailCacheKey(id) {
  return `${COUNTERPARTY_DETAIL_CACHE_PREFIX}${id}`;
}

function counterpartyTabCacheKey(id, tab) {
  return `${COUNTERPARTY_TAB_CACHE_PREFIX}${id}:${tab}`;
}

function scoreClass(score) {
  if (score == null) return "safe";
  if (score >= 80) return "safe";
  if (score >= 60) return "warn";
  if (score >= 40) return "breach";
  return "critical";
}

function healthLabel(score) {
  if (score == null) return "Unscored";
  if (score >= 80) return "Healthy";
  if (score >= 60) return "Watch";
  if (score >= 40) return "Concern";
  return "Critical";
}

function formatCounterpartyMetric(value, formatter, deferred = false) {
  if (deferred) return "On demand";
  if (value == null) return "-";
  return formatter(value);
}

function counterpartyDetailCacheRecord(cp) {
  if (!cp || !cp.id) return;
  setResourceCache(counterpartyDetailCacheKey(cp.id), cp);
}

function normalizeCounterpartyDetail(cp = {}, fallback = null) {
  cp = cp || {};
  const base = fallback || {};
  const limitsSummary = cp.limits_summary || base.limits_summary || {
    count: 0,
    total_amount: cp.total_limit_amount ?? base.total_limit_amount ?? null,
    avg_utilisation_pct: cp.avg_utilisation_pct ?? base.avg_utilisation_pct ?? null,
    deferred: false,
  };

  return {
    ...base,
    ...cp,
    limits_summary: {
      count: limitsSummary.count ?? 0,
      total_amount: limitsSummary.total_amount ?? cp.total_limit_amount ?? base.total_limit_amount ?? null,
      avg_utilisation_pct: limitsSummary.avg_utilisation_pct ?? cp.avg_utilisation_pct ?? base.avg_utilisation_pct ?? null,
      deferred: Boolean(limitsSummary.deferred),
    },
    current_ratings: cp.current_ratings || base.current_ratings || [],
    exposure_summary: cp.exposure_summary || base.exposure_summary || { total_gross: 0, total_net: 0 },
    children: cp.children || base.children || [],
    parent: cp.parent || base.parent || null,
  };
}

function invalidateCounterpartyCaches(id = null) {
  clearResourceCache(COUNTERPARTY_LIST_CACHE_KEY);
  clearResourceCache("dashboard:counterparties");
  clearResourceCache("dashboard:workspace");
  clearResourceCache("dashboard:heatmap");
  if (id != null) {
    clearResourceCache(counterpartyDetailCacheKey(id));
    clearResourceCache(`${COUNTERPARTY_TAB_CACHE_PREFIX}${id}:`);
  } else {
    clearResourceCache(COUNTERPARTY_DETAIL_CACHE_PREFIX);
    clearResourceCache(COUNTERPARTY_TAB_CACHE_PREFIX);
  }
}

function openCounterpartyDetailFromList(cpId) {
  const cp = (window._cpData || []).find(item => item.id === cpId);
  if (cp) counterpartyDetailCacheRecord(cp);
  navigateTo("counterparty-detail", { id: cpId });
}

function populateCounterpartyCountryFilter(data = []) {
  const sel = document.getElementById("cp-country");
  if (!sel) return;

  const currentValue = cpFilters.country || "";
  const countries = [...new Set(data.map(c => c.country_domicile).filter(Boolean))].sort();
  sel.innerHTML = '<option value="">All Countries</option>';
  countries.forEach(country => {
    sel.innerHTML += `<option ${country === currentValue ? "selected" : ""}>${escapeHtml(country)}</option>`;
  });
}

function getCounterpartyListSummary(data = []) {
  const total = data.length;
  const active = data.filter(cp => cp.status === "Active").length;
  const watchlist = data.filter(cp => cp.status === "Watchlist").length;
  const overdueReviews = data.filter(cp => cp.review_overdue).length;
  const breaches = data.reduce((sum, cp) => sum + Number(cp.open_excess_count || 0), 0);
  const scores = data.filter(cp => cp.credit_health_score != null).map(cp => Number(cp.credit_health_score));
  const avgHealth = scores.length ? scores.reduce((sum, value) => sum + value, 0) / scores.length : null;
  return { total, active, watchlist, overdueReviews, breaches, avgHealth };
}

function renderCounterpartySummary(data = [], loading = false) {
  const summary = document.getElementById("cp-summary-strip");
  const resultsMeta = document.getElementById("cp-results-meta");
  if (!summary || !resultsMeta) return;

  const metrics = getCounterpartyListSummary(data);
  summary.innerHTML = `
    <div class="cp-summary-card">
      <span class="cp-summary-label">Portfolio</span>
      <strong>${loading && !metrics.total ? "Loading..." : metrics.total}</strong>
      <small>Total names in scope</small>
    </div>
    <div class="cp-summary-card">
      <span class="cp-summary-label">Watchlist</span>
      <strong>${loading && !metrics.watchlist ? "..." : metrics.watchlist}</strong>
      <small>${metrics.active} active names</small>
    </div>
    <div class="cp-summary-card">
      <span class="cp-summary-label">Reviews Due</span>
      <strong class="${metrics.overdueReviews ? "negative" : ""}">${loading && !metrics.overdueReviews ? "..." : metrics.overdueReviews}</strong>
      <small>Overdue credit reviews</small>
    </div>
    <div class="cp-summary-card">
      <span class="cp-summary-label">Open Breaches</span>
      <strong class="${metrics.breaches ? "negative" : ""}">${loading && !metrics.breaches ? "..." : metrics.breaches}</strong>
      <small>Exceptions needing action</small>
    </div>
    <div class="cp-summary-card cp-summary-card-accent">
      <span class="cp-summary-label">Health Pulse</span>
      <strong>${metrics.avgHealth != null ? metrics.avgHealth.toFixed(0) : loading ? "..." : "-"}</strong>
      <small>Average health score</small>
    </div>
  `;

  resultsMeta.textContent = loading && !data.length
    ? "Loading counterparties and portfolio cues..."
    : `${metrics.total} counterparties, ${metrics.watchlist} watchlist, ${metrics.overdueReviews} overdue reviews.`;
}

function renderCounterpartyTableSkeleton() {
  return `
    <div class="cp-loading-shell">
      <div class="cp-loading-row"></div>
      <div class="cp-loading-row"></div>
      <div class="cp-loading-row"></div>
      <div class="cp-loading-row"></div>
      <div class="cp-loading-row"></div>
    </div>`;
}

async function loadCounterparties(params = {}) {
  const requestId = params.__requestId;
  const signal = typeof getNavigationSignal === "function" ? getNavigationSignal(requestId) : null;
  const content = document.getElementById("main-content");
  if (!content) return;

  content.innerHTML = `
    <section class="counterparty-screen">
      <div class="page-header counterparty-page-header">
        <div class="page-header-left">
          <div class="dashboard-eyebrow">Relationship risk workspace</div>
          <h1 class="page-title">Counterparties</h1>
          <p class="page-subtitle">Review names faster, triage overdue reviews in-line, and let AI draft the first pass instead of blocking you behind modal prompts.</p>
        </div>
        <div class="page-header-actions counterparty-header-actions">
          <button class="btn btn-secondary counterparty-action-btn ai-btn" onclick="runCPRiskScan()"><span>AI</span><span>Priority Queue</span></button>
          <button class="btn btn-secondary counterparty-action-btn" onclick="showCounterpartyBulkModal()"><span>Upload</span><span>Bulk Load</span></button>
          <button class="btn btn-primary counterparty-action-btn" onclick="showCounterpartyModal()"><span>+</span><span>New Counterparty</span></button>
        </div>
      </div>

      <div class="counterparty-summary-strip" id="cp-summary-strip"></div>

      <div class="card counterparty-workspace-card">
        <div class="card-body">
          <div class="counterparty-filter-bar">
            <div class="counterparty-search-wrap">
              <label class="counterparty-filter-label" for="cp-search">Find a name</label>
              <input class="form-control counterparty-search-input" id="cp-search" placeholder="Search legal name, short name, or country"
                     oninput="cpFilters.search=this.value;renderCPTable()">
            </div>
            <div class="counterparty-filter-group">
              <div class="counterparty-filter-field">
                <label class="counterparty-filter-label" for="cp-status">Status</label>
                <select class="form-control" id="cp-status" onchange="cpFilters.status=this.value;renderCPTable()">
                  <option value="">All Status</option>
                  <option>Active</option>
                  <option>Watchlist</option>
                  <option>Inactive</option>
                </select>
              </div>
              <div class="counterparty-filter-field">
                <label class="counterparty-filter-label" for="cp-country">Country</label>
                <select class="form-control" id="cp-country" onchange="cpFilters.country=this.value;renderCPTable()">
                  <option value="">All Countries</option>
                </select>
              </div>
            </div>
          </div>

          <div id="ai-risk-scan-result" class="ai-inline-result cp-ai-banner" style="display:none"></div>

          <div class="counterparty-results-head">
            <div>
              <h3>Portfolio list</h3>
              <p id="cp-results-meta">Preparing counterparty dataset...</p>
            </div>
            <div class="counterparty-results-note">Click any line to open the workbench. Use the AI queue to prioritise overdue reviews and weak names.</div>
          </div>

          <div id="cp-table-container" class="counterparty-table-shell"></div>
        </div>
      </div>
    </section>`;

  cpFilters = { search: "", status: "", country: "" };

  const cachedList = getResourceCache(COUNTERPARTY_LIST_CACHE_KEY, COUNTERPARTY_LIST_TTL_MS);
  if (cachedList?.value) {
    window._cpData = cachedList.value;
    populateCounterpartyCountryFilter(window._cpData);
    renderCounterpartySummary(window._cpData, false);
    renderCPTable();
  } else {
    renderCounterpartySummary([], true);
    document.getElementById("cp-table-container").innerHTML = renderCounterpartyTableSkeleton();
  }

  try {
    const qs = new URLSearchParams({ limit: 200, include_limit_summary: "false" });
    const data = await api("GET", "/counterparties/?" + qs, null, { signal });
    if (!isCurrentNavigation("counterparties", requestId)) return;

    window._cpData = setResourceCache(COUNTERPARTY_LIST_CACHE_KEY, data);
    populateCounterpartyCountryFilter(window._cpData);
    renderCounterpartySummary(window._cpData, false);
    renderCPTable();
  } catch (error) {
    if (typeof isAbortError === "function" && isAbortError(error)) return;
    if (!isCurrentNavigation("counterparties", requestId)) return;
    if (cachedList?.value) {
      renderCounterpartySummary(cachedList.value, false);
      showToast(`Could not refresh counterparties: ${error.message}`, "warn");
      return;
    }
    document.getElementById("cp-table-container").innerHTML =
      `<div class="empty-state" style="padding:40px">Failed to load counterparties: ${escapeHtml(error.message)}</div>`;
  }
}

function renderCPTable() {
  const data = (window._cpData || []).filter(cp => {
    const searchBlob = `${cp.legal_name || ""} ${cp.short_name || ""} ${cp.country_domicile || ""}`.toLowerCase();
    if (cpFilters.search && !searchBlob.includes(cpFilters.search.toLowerCase())) return false;
    if (cpFilters.status && cp.status !== cpFilters.status) return false;
    if (cpFilters.country && cp.country_domicile !== cpFilters.country) return false;
    return true;
  });

  const container = document.getElementById("cp-table-container");
  if (!container) return;

  if (!data.length) {
    container.innerHTML = `<div class="empty-state" style="padding:40px">No counterparties matched the current filters.</div>`;
    return;
  }

  container.innerHTML = `
    <table class="data-table counterparty-table">
      <thead>
        <tr>
          <th>Name</th>
          <th>Country</th>
          <th>Status</th>
          <th>Cleared</th>
          <th>Health</th>
          <th>Avg Util</th>
          <th>Breaches</th>
          <th>Review Due</th>
          <th>AI</th>
        </tr>
      </thead>
      <tbody>
        ${data.map(cp => {
          const sc = cp.credit_health_score;
          const cls = scoreClass(sc);
          return `
            <tr class="risk-row-${cls}" style="cursor:pointer" onclick="openCounterpartyDetailFromList(${cp.id})">
              <td>
                <div class="counterparty-name-cell">
                  <strong>${escapeHtml(cp.legal_name || "Unknown")}</strong>
                  <span>${escapeHtml(cp.short_name || "Primary legal entity")}</span>
                </div>
              </td>
              <td>${escapeHtml(cp.country_domicile || "-")}</td>
              <td>${pill(cp.status || "Active", cp.status)}</td>
              <td style="text-align:center">${cp.credit_cleared ? "Yes" : "No"}</td>
              <td>${sc != null ? `<span class="badge-${cls} counterparty-health-badge">${sc.toFixed(0)}</span>` : "-"}</td>
              <td>${utilBar(cp.avg_utilisation_pct)}</td>
              <td>${cp.open_excess_count > 0 ? `<span class="badge-breach">${cp.open_excess_count}</span>` : (cp.open_excess_count ?? "-")}</td>
              <td>${cp.review_overdue ? '<span class="badge-warn">Overdue</span>' : fmtDate(cp.next_review_date)}</td>
              <td>
                <button class="btn btn-sm ai-btn counterparty-inline-ai-btn"
                        onclick="event.stopPropagation();runCPInlineAI(${cp.id},this)"
                        title="AI Brief">AI Brief</button>
              </td>
            </tr>`;
        }).join("")}
      </tbody>
    </table>`;
}

async function runCPInlineAI(cpId, btn) {
  const row = btn.closest("tr");
  let resultRow = row?.nextElementSibling;
  if (!row) return;

  if (resultRow && resultRow.classList.contains("ai-inline-row")) {
    resultRow.remove();
    return;
  }

  resultRow = document.createElement("tr");
  resultRow.className = "ai-inline-row";
  resultRow.innerHTML =
    `<td colspan="9"><div class="ai-inline-result type-caption text-secondary" id="ai-inline-${cpId}" style="padding:14px 16px">AI is drafting the brief...</div></td>`;
  row.after(resultRow);

  const el = document.getElementById("ai-inline-" + cpId);
  if (!el) return;
  el.textContent = "";
  await streamAI(`/ai-assist/counterparty-brief/${cpId}`, {}, chunk => {
    el.textContent += chunk;
  });
}

async function runCPRiskScan() {
  const el = document.getElementById("ai-risk-scan-result");
  if (!el) return;
  el.style.display = "block";
  el.textContent = "AI is prioritising the counterparty queue...";
  await streamAI("/ai-assist/risk-scan", {}, chunk => {
    el.textContent += chunk;
  });
}

async function loadCounterpartyDetail(params = {}) {
  const id = typeof params === "object" ? params.id : params;
  const requestId = typeof params === "object" ? params.__requestId : undefined;
  const signal = typeof getNavigationSignal === "function" ? getNavigationSignal(requestId) : null;
  if (!id) {
    navigateTo("counterparties");
    return;
  }

  const content = document.getElementById("main-content");
  if (!content) return;

  const cachedDetail = getResourceCache(counterpartyDetailCacheKey(id), COUNTERPARTY_DETAIL_TTL_MS);
  const initialRecord = normalizeCounterpartyDetail(
    (typeof params === "object" ? params.record : null) || cachedDetail?.value || null
  );

  if (initialRecord?.id) {
    renderCounterpartyDetail(initialRecord, requestId);
  } else {
    showLoading(content);
  }

  try {
    const cp = await api("GET", `/counterparties/${id}?light=true`, null, { signal });
    if (!isCurrentNavigation("counterparty-detail", requestId)) return;
    const mergedRecord = normalizeCounterpartyDetail(cp, initialRecord?.id ? initialRecord : null);
    counterpartyDetailCacheRecord(mergedRecord);
    renderCounterpartyDetail(mergedRecord, requestId);
  } catch (error) {
    if (typeof isAbortError === "function" && isAbortError(error)) return;
    if (!isCurrentNavigation("counterparty-detail", requestId)) return;
    if (initialRecord?.id) {
      showToast(`Could not refresh counterparty: ${error.message}`, "warn");
      return;
    }
    content.innerHTML = `<div class="empty-state" style="padding:40px">Failed to load: ${escapeHtml(error.message)}</div>`;
  }
}

function renderCounterpartyDetail(cp, requestId) {
  const id = cp?.id;
  const content = document.getElementById("main-content");
  if (!id || !content) return;

  currentRecord = cp;
  if (typeof updateCopilotContext === "function") {
    updateCopilotContext(currentScreen);
  }

  const healthClass = scoreClass(cp.credit_health_score);
  const reviewStatus = cp.review_overdue ? "Review overdue" : `Next review ${fmtDate(cp.next_review_date)}`;

  content.innerHTML = `
    <section class="counterparty-detail-screen">
      <div class="page-header counterparty-page-header">
        <div class="page-header-left">
          <div class="breadcrumb type-caption text-secondary">
            <a href="#" onclick="navigateTo('counterparties');return false">Counterparties</a>
            ${cp.parent ? ` / <a href="#" onclick="navigateTo('counterparty-detail',{id:${cp.parent.id}});return false">${escapeHtml(cp.parent.legal_name)}</a>` : ""}
            / <strong>${escapeHtml(cp.legal_name || "Counterparty")}</strong>
          </div>
          <h1 class="page-title">${escapeHtml(cp.legal_name || "Counterparty")}</h1>
          <p class="page-subtitle">${escapeHtml(cp.short_name || "Relationship detail workbench")} / ${escapeHtml(reviewStatus)}</p>
        </div>
        <div class="page-header-actions counterparty-header-actions">
          <button class="btn btn-secondary counterparty-action-btn" onclick="navigateTo('counterparties')"><span>Back</span><span>Portfolio</span></button>
          <button class="btn btn-secondary counterparty-action-btn" onclick="showCounterpartyModal(window._cpDetail)"><span>Edit</span><span>Profile</span></button>
          <button class="btn btn-secondary counterparty-action-btn ai-btn" onclick="generateCPBrief(${id})"><span>AI</span><span>Credit Brief</span></button>
        </div>
      </div>

      <section class="card counterparty-hero-card">
        <div class="card-body counterparty-hero-body">
          <div class="counterparty-hero-main">
            <div class="counterparty-status-row">
              ${pill(cp.status || "Active", cp.status)}
              <span class="pill ${cp.credit_cleared ? "pill-active" : "pill-inactive"}">${cp.credit_cleared ? "Credit Cleared" : "Not Cleared"}</span>
              <span class="pill ${cp.isda_signed ? "pill-active" : "pill-inactive"}">${cp.isda_signed ? "ISDA Signed" : "No ISDA"}</span>
              <span class="badge-${healthClass} counterparty-health-pill">${healthLabel(cp.credit_health_score)}${cp.credit_health_score != null ? ` ${cp.credit_health_score.toFixed(0)}` : ""}</span>
            </div>
            <div class="counterparty-signal-strip">
              <div class="counterparty-signal-card">
                <span>Total limits</span>
                <strong>${formatCounterpartyMetric(cp.limits_summary?.total_amount ?? cp.total_limit_amount, value => fmtCurrency(value), cp.limits_summary?.deferred)}</strong>
              </div>
              <div class="counterparty-signal-card">
                <span>Average utilisation</span>
                <strong>${formatCounterpartyMetric(cp.limits_summary?.avg_utilisation_pct, value => fmtPct(value), cp.limits_summary?.deferred)}</strong>
              </div>
              <div class="counterparty-signal-card">
                <span>Net exposure</span>
                <strong>${fmtCurrency(cp.exposure_summary?.total_net)}</strong>
              </div>
              <div class="counterparty-signal-card">
                <span>Open breaches</span>
                <strong class="${cp.open_excess_count > 0 ? "negative" : ""}">${cp.open_excess_count ?? 0}</strong>
              </div>
            </div>
          </div>
          <div class="counterparty-hero-side">
            <div class="counterparty-hero-note">
              <span>Relationship owner</span>
              <strong>${escapeHtml(cp.relationship_owner_name || "Unassigned")}</strong>
            </div>
            <div class="counterparty-hero-note">
              <span>Review rhythm</span>
              <strong>${escapeHtml(cp.review_frequency || "-")}</strong>
            </div>
            <div class="counterparty-hero-note">
              <span>Country risk</span>
              <strong>${escapeHtml(cp.country_risk || cp.country_domicile || "-")}</strong>
            </div>
          </div>
        </div>
      </section>

      <div id="cp-ai-brief" class="card counterparty-ai-card" style="display:${cp.ai_credit_brief ? "block" : "none"}">
        <div class="card-body">
          <div class="counterparty-ai-head">
            <div>
              <div class="dashboard-eyebrow">AI credit brief</div>
              <h3>Credit narrative</h3>
            </div>
            <button class="btn btn-secondary btn-sm" onclick="suggestReviewAction(${id})">Draft review notes</button>
          </div>
          <div id="cp-brief-text" class="type-detail counterparty-ai-copy" style="white-space:pre-wrap">${escapeHtml(cp.ai_credit_brief || "")}</div>
        </div>
      </div>

      <div class="counterparty-detail-grid">
        <section class="card counterparty-tab-card">
          <div class="card-body">
            <div class="counterparty-tab-strip" id="cp-tabs">
              ${["overview", "limits", "credit-notes", "ratings", "exposure", "breaches", "documents", "audit"].map((tab, index) => `
                <button class="counterparty-tab ${index === 0 ? "is-active" : ""}" data-tab="${tab}" onclick="switchCPTab('${tab}',this)">
                  ${titleCase(tab)}
                </button>
              `).join("")}
            </div>
            <div id="cp-tab-body" class="counterparty-tab-body"></div>
          </div>
        </section>
      </div>
    </section>`;

  window._cpDetail = cp;
  const firstTab = document.querySelector("#cp-tabs .counterparty-tab");
  switchCPTab("overview", firstTab);

  async function switchCPTab(tab, el) {
    document.querySelectorAll("#cp-tabs .counterparty-tab").forEach(node => {
      node.classList.remove("is-active");
    });
    if (el) el.classList.add("is-active");

    const body = document.getElementById("cp-tab-body");
    if (!body) return;
    const cachedTab = getResourceCache(counterpartyTabCacheKey(id, tab), COUNTERPARTY_TAB_TTL_MS);

    if (tab === "overview") {
      body.innerHTML = renderCounterpartyOverviewTab(cp);
      return;
    }

    if (cachedTab?.value) {
      if (tab === "limits") {
        body.innerHTML = cachedTab.value.length ? renderCounterpartyLimitsTab(cachedTab.value) : emptyCounterpartyTab("No limits set for this counterparty yet.");
      } else if (tab === "credit-notes") {
        if (typeof window.renderCounterpartyCreditNotesTab === "function") {
          body.innerHTML = window.renderCounterpartyCreditNotesTab(id, cachedTab.value);
        } else {
          body.innerHTML = emptyCounterpartyTab("Credit note workspace is still loading.");
        }
      } else if (tab === "ratings") {
        body.innerHTML = renderCounterpartyRatingsTab(id, cachedTab.value);
      } else if (tab === "exposure") {
        body.innerHTML = renderCounterpartyExposureTab(cachedTab.value);
      } else if (tab === "breaches") {
        body.innerHTML = renderCounterpartyBreachesTab(cachedTab.value);
      } else if (tab === "documents") {
        body.innerHTML = renderCounterpartyDocumentsTab(id, cachedTab.value);
      } else if (tab === "audit") {
        body.innerHTML = renderCounterpartyAuditTab(cachedTab.value);
      }
      return;
    }

    if (tab === "ratings" && (cp.current_ratings || []).length) {
      body.innerHTML = renderCounterpartyRatingsTab(id, cp.current_ratings || []);
    } else if (tab === "exposure" && cp.exposure_summary) {
      body.innerHTML = renderCounterpartyExposureTab({
        gross_exposure: cp.exposure_summary.total_gross,
        net_exposure: cp.exposure_summary.total_net,
        total_gross_exposure: cp.exposure_summary.total_gross,
        total_net_exposure: cp.exposure_summary.total_net,
        tenor_breakdown: [],
        limit_headroom_deferred: true,
        netting_type: cp.netting_type,
      });
    } else if (tab === "breaches" && cp.open_excess_count === 0) {
      body.innerHTML = renderCounterpartyBreachesTab([]);
      return;
    } else {
      showLoading(body);
    }

    try {
      if (tab === "limits") {
        const limits = await api("GET", `/limits/by-counterparty/${id}`);
        if (!isCurrentNavigation("counterparty-detail", requestId)) return;
        const rows = Object.values(limits.by_type || {}).flat();
        setResourceCache(counterpartyTabCacheKey(id, tab), rows);
        body.innerHTML = rows.length ? renderCounterpartyLimitsTab(rows) : emptyCounterpartyTab("No limits set for this counterparty yet.");
      } else if (tab === "credit-notes") {
        await loadScreenScript("credit-notes");
        const notes = await api("GET", `/credit-notes/?counterparty_id=${id}&limit=100`);
        if (!isCurrentNavigation("counterparty-detail", requestId)) return;
        const rows = notes.items || [];
        setResourceCache(counterpartyTabCacheKey(id, tab), rows);
        body.innerHTML = typeof window.renderCounterpartyCreditNotesTab === "function"
          ? window.renderCounterpartyCreditNotesTab(id, rows)
          : emptyCounterpartyTab("Credit note workspace is still loading.");
      } else if (tab === "ratings") {
        const ratings = await api("GET", `/ratings/counterparty/${id}`);
        if (!isCurrentNavigation("counterparty-detail", requestId)) return;
        const rows = [...(ratings.current_ratings || []), ...(ratings.history || [])];
        setResourceCache(counterpartyTabCacheKey(id, tab), rows);
        body.innerHTML = renderCounterpartyRatingsTab(id, rows);
      } else if (tab === "exposure") {
        const exposure = await api("GET", `/exposures/counterparty/${id}?include_limit_headroom=false`);
        if (!isCurrentNavigation("counterparty-detail", requestId)) return;
        setResourceCache(counterpartyTabCacheKey(id, tab), exposure);
        body.innerHTML = renderCounterpartyExposureTab(exposure);
      } else if (tab === "breaches") {
        const breaches = await api("GET", `/exceeds/?counterparty_id=${id}&limit=100&include_total=false`);
        if (!isCurrentNavigation("counterparty-detail", requestId)) return;
        const rows = breaches.items || [];
        setResourceCache(counterpartyTabCacheKey(id, tab), rows);
        body.innerHTML = renderCounterpartyBreachesTab(rows);
      } else if (tab === "documents") {
        const docs = await api("GET", `/counterparties/${id}/documents`);
        if (!isCurrentNavigation("counterparty-detail", requestId)) return;
        const rows = docs.documents || [];
        setResourceCache(counterpartyTabCacheKey(id, tab), rows);
        body.innerHTML = renderCounterpartyDocumentsTab(id, rows);
      } else if (tab === "audit") {
        const audit = await api("GET", `/counterparties/${id}/audit`);
        if (!isCurrentNavigation("counterparty-detail", requestId)) return;
        const rows = audit.audit_log || [];
        setResourceCache(counterpartyTabCacheKey(id, tab), rows);
        body.innerHTML = renderCounterpartyAuditTab(rows);
      } else {
        body.innerHTML = emptyCounterpartyTab(`${titleCase(tab)} detail will be added here. The new workbench keeps the same screen so users do not bounce through alert boxes and blank pages.`);
      }
    } catch (error) {
      body.innerHTML = `<div class="empty-state" style="padding:40px;color:var(--risk-breach)">Error loading ${escapeHtml(tab)}: ${escapeHtml(error.message)}</div>`;
    }
  }

  window.switchCPTab = switchCPTab;
}

function renderCounterpartyOverviewTab(cp) {
  return `
    <div class="counterparty-overview-grid">
      <section class="counterparty-info-card">
        <div class="counterparty-section-head">
          <div>
            <div class="dashboard-eyebrow">Core profile</div>
            <h3>Relationship snapshot</h3>
          </div>
        </div>
        <div class="counterparty-info-grid">
          <div class="counterparty-info-row"><span>Legal name</span><strong>${escapeHtml(cp.legal_name || "-")}</strong></div>
          <div class="counterparty-info-row"><span>Short name</span><strong>${escapeHtml(cp.short_name || "-")}</strong></div>
          <div class="counterparty-info-row"><span>Country domicile</span><strong>${escapeHtml(cp.country_domicile || "-")}</strong></div>
          <div class="counterparty-info-row"><span>Country risk</span><strong>${escapeHtml(cp.country_risk || "-")}</strong></div>
          <div class="counterparty-info-row"><span>Industry</span><strong>${escapeHtml(cp.industry || "-")}</strong></div>
          <div class="counterparty-info-row"><span>ISDA / netting</span><strong>${cp.isda_signed ? `Signed / ${escapeHtml(cp.netting_type || "N/A")}` : "Not signed"}</strong></div>
          <div class="counterparty-info-row"><span>Last review</span><strong>${fmtDate(cp.last_review_date)}</strong></div>
          <div class="counterparty-info-row"><span>Next review</span><strong>${fmtDate(cp.next_review_date)}</strong></div>
        </div>

        <div class="counterparty-hierarchy-block">
          <h4>Hierarchy</h4>
          <div class="counterparty-hierarchy-list">
            ${cp.parent ? `<button class="counterparty-hierarchy-chip" onclick="navigateTo('counterparty-detail',{id:${cp.parent.id}})">${escapeHtml(cp.parent.legal_name)}</button>` : '<span class="text-muted">Top-level entity</span>'}
            ${(cp.children || []).map(child => `
              <button class="counterparty-hierarchy-chip" onclick="navigateTo('counterparty-detail',{id:${child.id}})">${escapeHtml(child.legal_name)}</button>
            `).join("")}
          </div>
        </div>
      </section>

      <section class="counterparty-review-card">
        <div class="counterparty-section-head">
          <div>
            <div class="dashboard-eyebrow">Review center</div>
            <h3>Process review in place</h3>
          </div>
          <button class="btn btn-secondary btn-sm ai-btn" onclick="draftCounterpartyReviewNotes(${cp.id})">AI draft notes</button>
        </div>

        <div class="counterparty-review-grid">
          <label class="form-group">
            <span class="counterparty-filter-label">Outcome</span>
            <select id="cp-review-outcome" class="form-control">
              <option>Approved</option>
              <option>Watch</option>
              <option>Declined</option>
            </select>
          </label>
          <label class="form-group">
            <span class="counterparty-filter-label">Next action</span>
            <input id="cp-review-next-step" class="form-control" placeholder="Optional follow-up or escalation note">
          </label>
        </div>

        <label class="form-group">
          <span class="counterparty-filter-label">Review notes</span>
          <textarea id="cp-review-notes" class="form-control counterparty-review-notes" placeholder="Capture the analyst view, approval rationale, conditions, and follow-up actions."></textarea>
        </label>

        <div id="cp-review-ai-output" class="counterparty-review-ai-output" style="display:none"></div>

        <div class="counterparty-review-actions">
          <button class="btn btn-secondary" onclick="generateCPBrief(${cp.id})">Refresh AI brief</button>
          <button class="btn btn-primary" onclick="submitCounterpartyReview(${cp.id})">Process review</button>
        </div>
      </section>
    </div>`;
}

function renderCounterpartyLimitsTab(rows) {
  return `
    <table class="data-table counterparty-table">
      <thead>
        <tr>
          <th>Type</th>
          <th>Kind</th>
          <th>Scope</th>
          <th>Currency</th>
          <th>Limit</th>
          <th>Used</th>
          <th>Utilisation</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        ${rows.map(limit => `
          <tr class="${riskClass(limit.utilisation?.pct)}" style="cursor:pointer" onclick="showLimitDetail(${limit.id})">
            <td>${escapeHtml(limit.limit_type || "-")}</td>
            <td>${escapeHtml(limit.limit_kind || "-")}</td>
            <td>${escapeHtml(limit.product || limit.portfolio || limit.internal_entity || "Global")}</td>
            <td>${escapeHtml(limit.currency || "-")}</td>
            <td>${fmtCurrency(limit.limit_amount, limit.currency)}</td>
            <td>${fmtCurrency(limit.used_amount, limit.currency)}</td>
            <td>${utilBar(limit.utilisation?.pct)}</td>
            <td>${pill(limit.status || "Open", limit.status)}</td>
          </tr>
        `).join("")}
      </tbody>
    </table>`;
}

function renderCounterpartyRatingsTab(cpId, rows) {
  return `
    <div class="counterparty-tab-actions">
      <button class="btn btn-primary btn-sm" onclick="showRatingModal(${cpId})">Add Rating</button>
    </div>
    <table class="data-table counterparty-table">
      <thead>
        <tr>
          <th>Type</th>
          <th>Agency</th>
          <th>Rating</th>
          <th>Date</th>
          <th>Watch</th>
          <th>Current</th>
        </tr>
      </thead>
      <tbody>
        ${rows.map(rating => `
          <tr>
            <td>${escapeHtml(rating.rating_type || "-")}</td>
            <td>${escapeHtml(rating.agency || "-")}</td>
            <td><strong>${escapeHtml(rating.rating || "-")}</strong></td>
            <td>${fmtDate(rating.rating_date)}</td>
            <td>${escapeHtml(rating.watch_status || "-")}</td>
            <td style="text-align:center">${rating.is_current ? "Yes" : ""}</td>
          </tr>
        `).join("")}
      </tbody>
    </table>`;
}

function renderCounterpartyDocumentsTab(cpId, rows) {
  return `
    <form onsubmit="uploadDoc(event,${cpId})" class="counterparty-doc-upload">
      <input type="file" id="doc-file-${cpId}" accept=".pdf,.docx,.xlsx,.doc,.xls" class="form-control">
      <button type="submit" class="btn btn-primary">Upload document</button>
    </form>
    <table class="data-table counterparty-table">
      <thead>
        <tr>
          <th>Filename</th>
          <th>Type</th>
          <th>Size</th>
          <th>Uploaded</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        ${rows.map(doc => `
          <tr>
            <td>${escapeHtml(doc.original_filename || doc.filename || "-")}</td>
            <td>${escapeHtml(doc.content_type || "-")}</td>
            <td>${doc.file_size ? `${(doc.file_size / 1024).toFixed(0)} KB` : "-"}</td>
            <td>${fmtDate(doc.uploaded_at)}</td>
            <td><a href="/api/counterparties/${cpId}/documents/${doc.id}/download" class="btn btn-sm btn-secondary">Download</a></td>
          </tr>
        `).join("")}
      </tbody>
    </table>`;
}

function renderCounterpartyAuditTab(rows) {
  return `
    <table class="data-table counterparty-table">
      <thead>
        <tr>
          <th>Action</th>
          <th>Changed By</th>
          <th>When</th>
          <th>Changes</th>
        </tr>
      </thead>
      <tbody>
        ${rows.map(item => `
          <tr>
            <td>${pill(item.action, item.action === "Create" ? "active" : item.action === "Delete" ? "breach" : "warn")}</td>
            <td>${escapeHtml(item.changed_by_name || item.changed_by_user_id || "-")}</td>
            <td>${fmtDate(item.changed_at)}</td>
            <td class="type-label" style="max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escapeHtml(item.new_values ? JSON.stringify(item.new_values).slice(0, 160) : "-")}</td>
          </tr>
        `).join("")}
      </tbody>
    </table>`;
}

function emptyCounterpartyTab(message) {
  return `<div class="empty-state" style="padding:40px">${escapeHtml(message)}</div>`;
}

function renderCounterpartyExposureTab(data = {}) {
  const tenorRows = data.tenor_breakdown || [];
  return `
    <div class="counterparty-overview-grid">
      <section class="counterparty-info-card">
        <div class="counterparty-section-head">
          <div>
            <div class="dashboard-eyebrow">Exposure snapshot</div>
            <h3>Current exposure profile</h3>
          </div>
        </div>
        <div class="counterparty-info-grid">
          <div class="counterparty-info-row"><span>Gross MTM</span><strong>${fmtCurrency(data.gross_exposure)}</strong></div>
          <div class="counterparty-info-row"><span>Net MTM</span><strong>${fmtCurrency(data.net_exposure)}</strong></div>
          <div class="counterparty-info-row"><span>Total gross exposure</span><strong>${fmtCurrency(data.total_gross_exposure)}</strong></div>
          <div class="counterparty-info-row"><span>Total net exposure</span><strong>${fmtCurrency(data.total_net_exposure)}</strong></div>
          <div class="counterparty-info-row"><span>Netting</span><strong>${escapeHtml(data.netting_type || "None")}</strong></div>
          <div class="counterparty-info-row"><span>Headroom detail</span><strong>${data.limit_headroom_deferred ? "Loaded on demand in Limits" : "Included"}</strong></div>
        </div>
      </section>
      <section class="counterparty-review-card">
        <div class="counterparty-section-head">
          <div>
            <div class="dashboard-eyebrow">Tenor ladder</div>
            <h3>Exposure by bucket</h3>
          </div>
        </div>
        ${tenorRows.length ? `
          <table class="data-table counterparty-table">
            <thead>
              <tr>
                <th>Bucket</th>
                <th>Gross MTM</th>
                <th>Net MTM</th>
                <th>Open Limit</th>
                <th>Utilisation</th>
              </tr>
            </thead>
            <tbody>
              ${tenorRows.map(row => `
                <tr>
                  <td>${escapeHtml(row.time_bucket || "-")}</td>
                  <td>${fmtCurrency(row.gross_mtm)}</td>
                  <td>${fmtCurrency(row.net_mtm)}</td>
                  <td>${fmtCurrency(row.limit_amount)}</td>
                  <td>${utilBar(row.utilisation_pct)}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        ` : '<div class="empty-state" style="padding:32px">No exposure rows are available for this counterparty.</div>'}
      </section>
    </div>`;
}

function renderCounterpartyBreachesTab(rows = []) {
  return rows.length ? `
    <table class="data-table counterparty-table">
      <thead>
        <tr>
          <th>Type</th>
          <th>Amount</th>
          <th>Status</th>
          <th>Trade Ref</th>
          <th>When</th>
          <th>Assigned To</th>
        </tr>
      </thead>
      <tbody>
        ${rows.map(item => `
          <tr>
            <td>${escapeHtml(item.excess_type || "-")}</td>
            <td>${fmtCurrency(item.excess_amount, item.currency || "USD")}</td>
            <td>${pill(item.status || "Open", item.status)}</td>
            <td>${escapeHtml(item.trade_ref || "-")}</td>
            <td>${fmtDate(item.excess_at_datetime)}</td>
            <td>${escapeHtml(item.assigned_to_name || "-")}</td>
          </tr>
        `).join("")}
      </tbody>
    </table>
  ` : '<div class="empty-state" style="padding:40px">No breaches are currently open for this counterparty.</div>';
}

async function generateCPBrief(id) {
  const area = document.getElementById("cp-ai-brief");
  const el = document.getElementById("cp-brief-text");
  if (!area || !el) return;
  area.style.display = "block";
  el.textContent = "";
  await streamAI(`/ai-assist/counterparty-brief/${id}`, {}, chunk => {
    el.textContent += chunk;
  });
}

async function suggestReviewAction(id) {
  const area = document.getElementById("cp-ai-brief");
  const el = document.getElementById("cp-brief-text");
  const reviewPanel = document.getElementById("cp-review-ai-output");
  const notes = document.getElementById("cp-review-notes");
  if (!area || !el) return;

  area.style.display = "block";
  el.textContent = "";
  if (reviewPanel) {
    reviewPanel.style.display = "block";
    reviewPanel.textContent = "";
  }

  await streamAI(`/ai-assist/review-advice/${id}`, {}, chunk => {
    el.textContent += chunk;
    if (reviewPanel) reviewPanel.textContent += chunk;
    if (notes) notes.value = (notes.value ? notes.value + "" : "") || "";
  });

  if (notes && !notes.value.trim()) {
    notes.value = el.textContent.trim();
  }
}

async function draftCounterpartyReviewNotes(id) {
  const reviewPanel = document.getElementById("cp-review-ai-output");
  const notes = document.getElementById("cp-review-notes");
  if (reviewPanel) {
    reviewPanel.style.display = "block";
    reviewPanel.textContent = "AI is drafting review notes...";
  }
  if (notes) notes.value = "";

  let drafted = "";
  await streamAI(`/ai-assist/review-advice/${id}`, {}, chunk => {
    drafted += chunk;
    if (reviewPanel) reviewPanel.textContent = drafted;
    if (notes) notes.value = drafted;
  });
}

async function uploadDoc(e, cpId) {
  e.preventDefault();
  const fileInput = document.getElementById("doc-file-" + cpId);
  const file = fileInput?.files?.[0];
  if (!file) {
    showToast("Please select a file first", "warn");
    return;
  }

  const fd = new FormData();
  fd.append("file", file);
  try {
    await fetch(`/api/counterparties/${cpId}/documents`, {
      method: "POST",
      headers: { Authorization: "Bearer " + authToken },
      body: fd,
    });
    invalidateCounterpartyCaches(cpId);
    showToast("Document uploaded", "success");
    navigateTo("counterparty-detail", { id: cpId });
  } catch (error) {
    showToast("Upload failed: " + error.message, "error");
  }
}

async function submitCounterpartyReview(id) {
  const notes = document.getElementById("cp-review-notes")?.value?.trim() || "";
  const nextStep = document.getElementById("cp-review-next-step")?.value?.trim() || "";
  const outcome = document.getElementById("cp-review-outcome")?.value || "Approved";

  if (!notes) {
    showToast("Add review notes before processing the review.", "warn");
    return;
  }

  try {
    await api("POST", `/counterparties/${id}/review`, {
      outcome,
      notes: nextStep ? `${notes}\n\nNext action: ${nextStep}` : notes,
    });
    invalidateCounterpartyCaches(id);
    showToast("Review processed", "success");
    loadCounterpartyDetail({ id, __requestId: navigationRequestId });
  } catch (error) {
    showToast("Error: " + error.message, "error");
  }
}

function showCounterpartyModal(existing = null) {
  const ex = existing || {};
  openModal(`
    <div class="modal" style="padding:0">
      <div class="modal-header" style="${MODAL_HEADER_STYLE}">
        <h2 style="margin:0">${ex.id ? "Edit" : "New"} Counterparty</h2>
        <button onclick="closeModal()" class="btn btn-sm" style="line-height:1;padding:4px 8px">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form id="cp-form" onsubmit="saveCounterparty(event,${ex.id || "null"})">
          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label" style="${LABEL_STYLE}">Legal Name *</label>
            <input class="form-control" name="legal_name" required value="${escapeHtml(ex.legal_name || "")}" style="${FIELD_STYLE}">
          </div>
          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label" style="${LABEL_STYLE}">Short Name</label>
            <input class="form-control" name="short_name" value="${escapeHtml(ex.short_name || "")}" style="${FIELD_STYLE}">
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LABEL_STYLE}">Country (Domicile)</label>
              <input class="form-control" name="country_domicile" value="${escapeHtml(ex.country_domicile || "")}" style="${FIELD_STYLE}">
            </div>
            <div class="form-group">
              <label class="form-label" style="${LABEL_STYLE}">Country (Risk)</label>
              <input class="form-control" name="country_risk" value="${escapeHtml(ex.country_risk || "")}" style="${FIELD_STYLE}">
            </div>
          </div>
          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label" style="${LABEL_STYLE}">Industry</label>
            <input class="form-control" name="industry" value="${escapeHtml(ex.industry || "")}" style="${FIELD_STYLE}">
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LABEL_STYLE}">Status</label>
              <select class="form-control" name="status" style="${FIELD_STYLE}">
                ${["Active", "Watchlist", "Inactive"].map(status => `<option ${ex.status === status ? "selected" : ""}>${status}</option>`).join("")}
              </select>
            </div>
            <div class="form-group">
              <label class="form-label" style="${LABEL_STYLE}">Review Frequency</label>
              <select class="form-control" name="review_frequency" style="${FIELD_STYLE}">
                ${["Monthly", "Quarterly", "Annually", "Bi-annually"].map(freq => `<option ${ex.review_frequency === freq ? "selected" : ""}>${freq}</option>`).join("")}
              </select>
            </div>
          </div>
          <div style="display:flex;gap:20px;margin-bottom:8px">
            <label class="form-check"><input type="checkbox" name="credit_cleared" ${ex.credit_cleared ? "checked" : ""}> Credit Cleared</label>
            <label class="form-check"><input type="checkbox" name="isda_signed" ${ex.isda_signed ? "checked" : ""}> ISDA Signed</label>
          </div>
          <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px;${MODAL_FOOTER_STYLE}">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Save</button>
          </div>
        </form>
      </div>
    </div>`);
}

async function saveCounterparty(e, id) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const body = Object.fromEntries(fd.entries());
  body.credit_cleared = fd.get("credit_cleared") === "on";
  body.isda_signed = fd.get("isda_signed") === "on";

  try {
    if (id) {
      await api("PUT", `/counterparties/${id}`, body);
      invalidateCounterpartyCaches(id);
      showToast("Counterparty updated", "success");
    } else {
      await api("POST", "/counterparties/", body);
      invalidateCounterpartyCaches();
      showToast("Counterparty created", "success");
    }
    closeModal();
    loadCounterparties({ __requestId: navigationRequestId });
  } catch (error) {
    showToast("Error: " + error.message, "error");
  }
}

function showCounterpartyBulkModal() {
  openModal(`
    <div class="modal" style="padding:0;max-width:680px">
      <div class="modal-header" style="${MODAL_HEADER_STYLE}">
        <h2 style="margin:0">Bulk Upload Counterparties</h2>
        <button onclick="closeModal()" class="btn btn-sm" style="line-height:1;padding:4px 8px">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <p class="text-muted" style="margin-bottom:12px">Upload CSV columns like <code>legal_name,short_name,country_domicile,country_risk,industry,status,credit_cleared,review_frequency,isda_signed,netting_type</code>.</p>
        <input id="cp-bulk-file" type="file" accept=".csv" class="form-control">
        <div style="${MODAL_FOOTER_STYLE};margin-top:16px">
          <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
          <button type="button" class="btn btn-primary" onclick="submitCounterpartyBulk()">Validate and Import</button>
        </div>
        <div id="cp-bulk-result" style="display:none;margin-top:12px;white-space:pre-wrap"></div>
      </div>
    </div>
  `);
}

async function submitCounterpartyBulk() {
  const file = document.getElementById("cp-bulk-file")?.files?.[0];
  const result = document.getElementById("cp-bulk-result");
  if (!file || !result) {
    showToast("Choose a CSV file first", "warn");
    return;
  }

  const rows = parseCsvText(await file.text()).map(row => ({
    ...row,
    credit_cleared: String(row.credit_cleared).toLowerCase() === "true",
    isda_signed: String(row.isda_signed).toLowerCase() === "true",
  }));

  result.style.display = "block";
  result.textContent = "Validating...";
  const preview = await api("POST", "/counterparties/bulk-upsert", { rows, dry_run: true });
  if (preview.errors?.length) {
    result.textContent = `Validation errors:\n${preview.errors.map(err => `Row ${err.row}: ${err.message}`).join("\n")}`;
    return;
  }

  const commit = await api("POST", "/counterparties/bulk-upsert", { rows, dry_run: false });
  invalidateCounterpartyCaches();
  result.textContent = `Imported successfully. Created: ${commit.created || 0}, Updated: ${commit.updated || 0}`;
  await loadCounterparties({ __requestId: navigationRequestId });
}

function showRatingModal(cpId) {
  const today = new Date().toISOString().split("T")[0];
  openModal(`
    <div class="modal" style="padding:0">
      <div class="modal-header" style="${MODAL_HEADER_STYLE}">
        <h2 style="margin:0">Add Credit Rating</h2>
        <button onclick="closeModal()" class="btn btn-sm" style="padding:4px 8px">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveRating(event,${cpId})">
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LABEL_STYLE}">Type</label>
              <select class="form-control" name="rating_type" style="${FIELD_STYLE}">
                <option>External</option>
                <option>Internal</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label" style="${LABEL_STYLE}">Agency</label>
              <select class="form-control" name="agency" style="${FIELD_STYLE}">
                <option>S&amp;P</option>
                <option>Moody's</option>
                <option>Fitch</option>
                <option>Internal</option>
              </select>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label" style="${LABEL_STYLE}">Rating *</label>
              <input class="form-control" name="rating" required placeholder="A2, BBB+" style="${FIELD_STYLE}">
            </div>
            <div class="form-group">
              <label class="form-label" style="${LABEL_STYLE}">Date</label>
              <input class="form-control" type="date" name="rating_date" value="${today}" style="${FIELD_STYLE}">
            </div>
          </div>
          <div class="form-group" style="margin-bottom:16px">
            <label class="form-label" style="${LABEL_STYLE}">Watch Status</label>
            <select class="form-control" name="watch_status" style="${FIELD_STYLE}">
              <option>Stable</option>
              <option>Positive</option>
              <option>Negative</option>
            </select>
          </div>
          <div style="${MODAL_FOOTER_STYLE}">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Rating</button>
          </div>
        </form>
      </div>
    </div>`);
}

async function saveRating(e, cpId) {
  e.preventDefault();
  const fd = new FormData(e.target);
  try {
    await api("POST", `/ratings/counterparty/${cpId}`, Object.fromEntries(fd.entries()));
    invalidateCounterpartyCaches(cpId);
    showToast("Rating added", "success");
    closeModal();
    loadCounterpartyDetail({ id: cpId, __requestId: navigationRequestId });
  } catch (error) {
    showToast("Error: " + error.message, "error");
  }
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
