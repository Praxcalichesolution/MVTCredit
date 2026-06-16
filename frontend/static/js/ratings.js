/* ============================================================================
   MVT-Credit - ratings.js
   Credit ratings workspace
   ============================================================================ */

screenLoaders["ratings"] = loadRatings;

const RATINGS_WORKSPACE_CACHE_KEY = "ratings:workspace";
const RATINGS_WORKSPACE_TTL_MS = 180000;

let ratingsWorkspaceFilters = {
  search: "",
  agency: "",
  scope: "current",
  focus: "all",
};

let ratingsWorkspaceState = {
  rows: [],
  alerts: [],
  counterparties: [],
  agencies: [],
  stats: {
    currentCount: 0,
    historyCount: 0,
    flaggedCount: 0,
    counterpartiesCovered: 0,
  },
  loadedAt: null,
};

function getRatingsWorkspaceCache(forceRefresh = false) {
  if (forceRefresh) return null;
  return getResourceCache(RATINGS_WORKSPACE_CACHE_KEY, RATINGS_WORKSPACE_TTL_MS);
}

function isWatchStatus(status) {
  const normalized = String(status || "").trim().toLowerCase();
  return normalized !== "" && normalized !== "stable" && normalized !== "none";
}

function isNegativeWatch(status) {
  return String(status || "").trim().toLowerCase() === "negative";
}

function ratingDateSortValue(value) {
  const parsed = Date.parse(value || "");
  return Number.isFinite(parsed) ? parsed : 0;
}

function formatRatingAlertReason(reason, watchStatus) {
  const normalized = String(reason || "").trim().toLowerCase();
  if (normalized.startsWith("watch:negative")) return "Negative watch";
  if (normalized.startsWith("watch:positive")) return "Positive watch";
  if (normalized.startsWith("watch:")) return `Watch: ${watchStatus || "Review"}`;
  if (normalized === "stale") return "Rating review is stale";
  if (reason) return reason;
  return watchStatus && watchStatus !== "Stable" ? `Watch: ${watchStatus}` : "Review required";
}

function enrichRatingsRow(row, counterpartyMap) {
  const cp = counterpartyMap.get(Number(row.counterparty_id)) || {};
  return {
    ...row,
    counterparty_name: cp.legal_name || `Counterparty ${row.counterparty_id}`,
    counterparty_status: cp.status || "-",
    country_risk: cp.country_risk || cp.country_domicile || "-",
    short_name: cp.short_name || "",
    search_blob: [
      cp.legal_name,
      cp.short_name,
      cp.country_risk,
      cp.country_domicile,
      row.rating,
      row.rating_type,
      row.agency,
      row.watch_status,
    ].join(" ").toLowerCase(),
  };
}

function computeRatingsStats(rows) {
  const currentRows = rows.filter(row => row.is_current);
  return {
    currentCount: currentRows.length,
    historyCount: rows.filter(row => !row.is_current).length,
    flaggedCount: currentRows.filter(row => isWatchStatus(row.watch_status)).length,
    counterpartiesCovered: new Set(rows.map(row => Number(row.counterparty_id))).size,
  };
}

function buildRatingsAlerts(rows, recentDays = 90) {
  const cutoffMs = Date.now() - (recentDays * 24 * 60 * 60 * 1000);
  const grouped = new Map();

  rows.forEach(row => {
    const key = `${Number(row.counterparty_id)}::${row.agency || "-"}`;
    if (!grouped.has(key)) grouped.set(key, []);
    grouped.get(key).push(row);
  });

  const alerts = [];
  grouped.forEach(items => {
    const sorted = [...items].sort((a, b) => ratingDateSortValue(b.rating_date) - ratingDateSortValue(a.rating_date));
    sorted.forEach((row, index) => {
      const rowMs = ratingDateSortValue(row.rating_date);
      if (!rowMs || rowMs < cutoffMs) return;

      const previous = sorted[index + 1] || null;
      let alertReason = "";
      if (isWatchStatus(row.watch_status)) {
        alertReason = `watch:${String(row.watch_status || "").trim().toLowerCase()}`;
      } else if (previous && previous.rating && previous.rating !== row.rating) {
        alertReason = "Rating changed from previous entry";
      }

      if (!alertReason) return;

      alerts.push({
        ...row,
        alert_reason: alertReason,
        alert_reason_label: formatRatingAlertReason(alertReason, row.watch_status),
      });
    });
  });

  return alerts.sort((a, b) => {
    const negativeDiff = Number(isNegativeWatch(b.watch_status)) - Number(isNegativeWatch(a.watch_status));
    if (negativeDiff !== 0) return negativeDiff;
    const watchDiff = Number(isWatchStatus(b.watch_status)) - Number(isWatchStatus(a.watch_status));
    if (watchDiff !== 0) return watchDiff;
    return ratingDateSortValue(b.rating_date) - ratingDateSortValue(a.rating_date);
  });
}

async function loadRatings(params = {}) {
  const requestId = params.__requestId ?? navigationRequestId;
  const content = document.getElementById("main-content");
  if (!content) return;

  const cached = getRatingsWorkspaceCache(Boolean(params.forceRefresh));
  if (cached?.value) {
    ratingsWorkspaceState = { ...cached.value };
    if (isCurrentNavigation("ratings", requestId)) renderRatingsWorkspace();
    if (!cached.isExpired) return;
  }

  if (!cached?.value) {
    content.innerHTML = `
      <div class="dashboard-loading">
        <div class="spinner"></div>
        <div>
          <h2>Loading ratings workspace</h2>
          <p>Pulling current ratings, alert signals, and counterparty context.</p>
        </div>
      </div>`;
  }

  try {
    await ensureRatingsWorkspaceData({
      requestId,
      forceRefresh: Boolean(params.forceRefresh),
    });

    if (!isCurrentNavigation("ratings", requestId)) return;
    renderRatingsWorkspace();
  } catch (error) {
    if (isAbortError(error)) return;
    content.innerHTML = `
      <div class="empty-state">
        <div class="empty-state-icon">!</div>
        <h4>Ratings workspace unavailable</h4>
        <p>${escapeHtml(error.message || "Ratings data could not be loaded.")}</p>
      </div>`;
  }
}

async function ensureRatingsWorkspaceData({ requestId, forceRefresh = false } = {}) {
  const cached = getRatingsWorkspaceCache(forceRefresh);
  if (cached && !cached.isExpired) {
    ratingsWorkspaceState = { ...cached.value };
    return ratingsWorkspaceState;
  }

  const signal = getNavigationSignal(requestId);
  const [ratingsPayload, counterpartiesPayload] = await Promise.all([
    api("GET", "/ratings/?limit=500", null, { signal }),
    api("GET", "/counterparties/?limit=500&include_limit_summary=false", null, { signal }),
  ]);

  const counterparties = Array.isArray(counterpartiesPayload) ? counterpartiesPayload : [];
  const counterpartyMap = new Map(counterparties.map(cp => [Number(cp.id), cp]));
  const rows = (ratingsPayload.ratings || [])
    .map(row => enrichRatingsRow(row, counterpartyMap))
    .sort((a, b) => {
      if (Boolean(a.is_current) !== Boolean(b.is_current)) return a.is_current ? -1 : 1;
      const dateDiff = ratingDateSortValue(b.rating_date) - ratingDateSortValue(a.rating_date);
      if (dateDiff !== 0) return dateDiff;
      return String(a.counterparty_name || "").localeCompare(String(b.counterparty_name || ""));
    });

  const alerts = buildRatingsAlerts(rows);

  const snapshot = {
    rows,
    alerts,
    counterparties: counterparties
      .map(cp => ({
        id: cp.id,
        legal_name: cp.legal_name,
        short_name: cp.short_name,
        status: cp.status,
      }))
      .sort((a, b) => String(a.legal_name || "").localeCompare(String(b.legal_name || ""))),
    agencies: [...new Set(rows.map(row => row.agency).filter(Boolean))].sort((a, b) => a.localeCompare(b)),
    stats: computeRatingsStats(rows),
    loadedAt: new Date().toISOString(),
  };

  ratingsWorkspaceState = snapshot;
  setResourceCache(RATINGS_WORKSPACE_CACHE_KEY, snapshot);
  return snapshot;
}

function getFilteredRatingsRows() {
  const search = ratingsWorkspaceFilters.search.trim().toLowerCase();

  return (ratingsWorkspaceState.rows || []).filter(row => {
    if (search && !row.search_blob.includes(search)) return false;
    if (ratingsWorkspaceFilters.agency && row.agency !== ratingsWorkspaceFilters.agency) return false;

    if (ratingsWorkspaceFilters.scope === "current" && !row.is_current) return false;
    if (ratingsWorkspaceFilters.scope === "history" && row.is_current) return false;

    if (ratingsWorkspaceFilters.focus === "watch" && !isWatchStatus(row.watch_status)) return false;
    if (ratingsWorkspaceFilters.focus === "negative" && !isNegativeWatch(row.watch_status)) return false;

    return true;
  });
}

function updateRatingsFilter(key, value) {
  ratingsWorkspaceFilters[key] = value;
  renderRatingsWorkspace();
}

function refreshRatingsWorkspace() {
  return loadRatings({
    __requestId: navigationRequestId,
    forceRefresh: true,
  });
}

function renderRatingsWorkspace() {
  if (currentScreen !== "ratings") return;

  const content = document.getElementById("main-content");
  if (!content) return;

  const filteredRows = getFilteredRatingsRows();
  const stats = ratingsWorkspaceState.stats || {};
  const loadedLabel = ratingsWorkspaceState.loadedAt ? fmtDate(ratingsWorkspaceState.loadedAt) : "just now";

  content.innerHTML = `
    <div class="page-header">
      <div class="page-header-left">
        <div class="dashboard-eyebrow">Risk monitoring</div>
        <h1>Credit Ratings</h1>
        <p>Review rating changes across the portfolio, focus the watch queue, and jump into counterparty detail for full history.</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary" onclick="refreshRatingsWorkspace()">Refresh</button>
        <button class="btn btn-primary" onclick="showRatingsWorkspaceModal()">Add Rating</button>
      </div>
    </div>

    <div class="ratings-summary-strip">
      ${renderRatingsSummaryCard("Current ratings", stats.currentCount || 0, "Live agency or internal ratings marked current")}
      ${renderRatingsSummaryCard("History rows", stats.historyCount || 0, "Historical entries available for review and trend checks")}
      ${renderRatingsSummaryCard("Watch items", stats.flaggedCount || 0, "Current ratings with a non-stable watch status")}
      ${renderRatingsSummaryCard("Counterparties covered", stats.counterpartiesCovered || 0, `Last refreshed ${loadedLabel}`)}
    </div>

    <div class="ratings-workspace-grid">
      <section class="card ratings-panel ratings-panel-queue">
        <div class="card-header">
          <div>
            <div class="dashboard-eyebrow">Attention queue</div>
            <h3>Ratings needing review</h3>
          </div>
          <div class="ratings-inline-kpi">${(ratingsWorkspaceState.alerts || []).length}</div>
        </div>
        <div class="card-body ratings-panel-body">
          ${renderRatingsAlertList()}
        </div>
      </section>

      <section class="card ratings-panel ratings-panel-register">
        <div class="card-header">
          <div>
            <div class="dashboard-eyebrow">Ratings register</div>
            <h3>Cross-counterparty view</h3>
          </div>
          <div class="card-header-actions">
            <span class="text-muted">${filteredRows.length} rows</span>
          </div>
        </div>
        <div class="card-body no-pad ratings-panel-body">
          <div class="ratings-filter-bar">
            <div class="ratings-toolbar-fields">
              <input
                id="ratings-search"
                class="form-control"
                placeholder="Search counterparty, agency, rating, country..."
                value="${escapeHtml(ratingsWorkspaceFilters.search)}"
                oninput="updateRatingsFilter('search', this.value)">
              <select class="form-control" onchange="updateRatingsFilter('agency', this.value)">
                <option value="">All agencies</option>
                ${(ratingsWorkspaceState.agencies || []).map(agency => `
                  <option value="${escapeHtml(agency)}" ${agency === ratingsWorkspaceFilters.agency ? "selected" : ""}>${escapeHtml(agency)}</option>
                `).join("")}
              </select>
              <select class="form-control" onchange="updateRatingsFilter('scope', this.value)">
                <option value="current" ${ratingsWorkspaceFilters.scope === "current" ? "selected" : ""}>Current only</option>
                <option value="all" ${ratingsWorkspaceFilters.scope === "all" ? "selected" : ""}>Current + history</option>
                <option value="history" ${ratingsWorkspaceFilters.scope === "history" ? "selected" : ""}>History only</option>
              </select>
              <select class="form-control" onchange="updateRatingsFilter('focus', this.value)">
                <option value="all" ${ratingsWorkspaceFilters.focus === "all" ? "selected" : ""}>All watch states</option>
                <option value="watch" ${ratingsWorkspaceFilters.focus === "watch" ? "selected" : ""}>Watch items only</option>
                <option value="negative" ${ratingsWorkspaceFilters.focus === "negative" ? "selected" : ""}>Negative watch only</option>
              </select>
            </div>
            <div class="ratings-table-note">Row click opens the counterparty workspace.</div>
          </div>
          ${renderRatingsTable(filteredRows)}
        </div>
      </section>
    </div>`;
}

function renderRatingsSummaryCard(label, value, note) {
  return `
    <div class="kpi-tile">
      <div class="kpi-label">${escapeHtml(label)}</div>
      <div class="kpi-value">${escapeHtml(value)}</div>
      <div class="kpi-sub">${escapeHtml(note)}</div>
    </div>`;
}

function renderRatingsAlertList() {
  const alerts = ratingsWorkspaceState.alerts || [];
  if (!alerts.length) {
    return `
      <div class="empty-state ratings-empty-copy">
        <div class="empty-state-icon">OK</div>
        <h4>No rating alerts</h4>
        <p>No current watch or recent rating-change signals need immediate review.</p>
      </div>`;
  }

  return `
    <div class="ratings-alert-scroll">
      <div class="ratings-alert-list">
      ${alerts.map(alert => `
        <button class="ratings-alert-item" onclick="navigateTo('counterparty-detail',{id:${Number(alert.counterparty_id)}})">
          <div class="ratings-alert-main">
            <div class="ratings-alert-title">${escapeHtml(alert.counterparty_name || "Counterparty")}</div>
            <div class="ratings-alert-meta">
              ${escapeHtml(alert.agency || "Agency")} | ${escapeHtml(alert.rating || "-")} | ${escapeHtml(alert.alert_reason_label || "Review required")}
            </div>
          </div>
          ${renderRatingWatchBadge(alert.watch_status)}
        </button>
      `).join("")}
      </div>
    </div>`;
}

function renderRatingsTable(rows) {
  if (!rows.length) {
    return `
      <div class="empty-state ratings-empty-copy">
        <div class="empty-state-icon">0</div>
        <h4>No ratings match these filters</h4>
        <p>Try widening the scope, clearing the search, or switching to all history.</p>
      </div>`;
  }

  return `
    <div class="ratings-register-scroll">
      <div class="ratings-table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Counterparty</th>
              <th>Type</th>
              <th>Agency</th>
              <th>Rating</th>
              <th>Date</th>
              <th>Watch</th>
              <th>State</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${rows.map(row => `
              <tr class="clickable" onclick="navigateTo('counterparty-detail',{id:${Number(row.counterparty_id)}})">
                <td>
                  <div class="ratings-counterparty-cell">
                    <span class="ratings-counterparty-name">${escapeHtml(row.counterparty_name || "-")}</span>
                    <span class="ratings-counterparty-meta">${escapeHtml(row.counterparty_status || "-")} | ${escapeHtml(row.country_risk || "-")}</span>
                  </div>
                </td>
                <td>${escapeHtml(row.rating_type || "-")}</td>
                <td>${escapeHtml(row.agency || "-")}</td>
                <td><strong>${escapeHtml(row.rating || "-")}</strong></td>
                <td>${fmtDate(row.rating_date)}</td>
                <td>${renderRatingWatchBadge(row.watch_status)}</td>
                <td>${row.is_current ? '<span class="ratings-state-flag is-current">Current</span>' : '<span class="ratings-state-flag">History</span>'}</td>
                <td style="text-align:right">
                  <button class="btn btn-secondary btn-sm" onclick="event.stopPropagation(); navigateTo('counterparty-detail',{id:${Number(row.counterparty_id)}})">Open</button>
                </td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

function renderRatingWatchBadge(status) {
  const text = status || "Stable";
  const normalized = String(text).trim().toLowerCase();
  let tone = "stable";
  if (normalized === "negative") tone = "negative";
  else if (normalized === "positive") tone = "positive";
  else if (normalized !== "" && normalized !== "stable" && normalized !== "none") tone = "watch";

  return `<span class="ratings-watch-badge tone-${tone}">${escapeHtml(text || "Stable")}</span>`;
}

function showRatingsWorkspaceModal() {
  const counterparties = ratingsWorkspaceState.counterparties || [];
  if (!counterparties.length) {
    showToast("Load counterparties before adding a rating.", "warn");
    return;
  }

  const today = new Date().toISOString().split("T")[0];
  openModal(`
    <div class="modal" style="padding:0">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">Add Credit Rating</h2>
        <button onclick="closeModal()" class="btn btn-sm" style="padding:4px 8px">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveRatingsWorkspaceModal(event)">
          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label">Counterparty</label>
            <select class="form-control" name="counterparty_id" required>
              <option value="">Select counterparty</option>
              ${counterparties.map(cp => `
                <option value="${Number(cp.id)}">${escapeHtml(cp.legal_name || `Counterparty ${cp.id}`)}${cp.status ? ` | ${escapeHtml(cp.status)}` : ""}</option>
              `).join("")}
            </select>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label">Type</label>
              <select class="form-control" name="rating_type">
                <option>External</option>
                <option>Internal</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Agency</label>
              <select class="form-control" name="agency">
                <option>S&amp;P</option>
                <option>Moody's</option>
                <option>Fitch</option>
                <option>Internal</option>
              </select>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label">Rating *</label>
              <input class="form-control" name="rating" required placeholder="A2, BBB+" />
            </div>
            <div class="form-group">
              <label class="form-label">Date</label>
              <input class="form-control" type="date" name="rating_date" value="${today}" />
            </div>
          </div>
          <div class="form-group" style="margin-bottom:16px">
            <label class="form-label">Watch Status</label>
            <select class="form-control" name="watch_status">
              <option>Stable</option>
              <option>Positive</option>
              <option>Negative</option>
            </select>
          </div>
          <div style="display:flex;justify-content:flex-end;gap:8px;padding-top:12px;border-top:1px solid var(--border)">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Rating</button>
          </div>
        </form>
      </div>
    </div>`);
}

async function saveRatingsWorkspaceModal(event) {
  event.preventDefault();
  const formData = new FormData(event.target);
  const payload = Object.fromEntries(formData.entries());
  const counterpartyId = Number(payload.counterparty_id);
  delete payload.counterparty_id;

  if (!counterpartyId) {
    showToast("Select a counterparty first.", "warn");
    return;
  }

  try {
    await api("POST", `/ratings/counterparty/${counterpartyId}`, payload);
    clearResourceCache(RATINGS_WORKSPACE_CACHE_KEY);
    invalidateCounterpartyCaches(counterpartyId);
    closeModal();
    showToast("Rating added", "success");
    await refreshTopbarKPIs();
    if (currentScreen === "ratings") {
      await loadRatings({ __requestId: navigationRequestId, forceRefresh: true });
    }
  } catch (error) {
    showToast("Error: " + error.message, "error");
  }
}
