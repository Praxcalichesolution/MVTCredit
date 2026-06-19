/* ============================================================================
   MVT-Credit - market-data.js
   Market data maintenance workbench
   ============================================================================ */

screenLoaders["market-data"] = loadMarketDataWorkbench;

const MARKET_DATA_VERIFICATION_ENDPOINTS = [
  "/market-data/verification-review",
  "/market-data/verification/review",
  "/market-data/review-queue",
];

let marketDataWorkbenchState = {
  verificationItems: [],
  verificationLoaded: false,
  verificationLoading: false,
  verificationError: "",
  verificationPromise: null,
  selectedVerificationId: "",
  verificationFilters: {
    search: "",
    severity: "",
    status: "",
  },
};

async function loadMarketDataWorkbench() {
  resetMarketDataWorkbenchState();

  const content = document.getElementById("main-content");
  content.innerHTML = `
    <div class="page-header">
      <div class="page-header-left">
        <h1>Market Data Maintenance</h1>
        <p>Maintain spot prices, FX rates, and rate inputs used by standalone MTM and exposure workflows.</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary" onclick="refreshMarketDataWorkbench()">Refresh Data</button>
        <button class="btn btn-secondary ai-btn" onclick="runMarketDataAI()">AI Summary</button>
        <button class="btn btn-secondary" onclick="showMarketDataBulkModal()">Bulk Upload</button>
        <button class="btn btn-primary" onclick="showMarketDataModal()">+ New Point</button>
      </div>
    </div>
    <div class="market-data-summary-grid" id="market-data-summary"></div>
    <section class="market-data-review-grid">
      <article class="card market-data-review-card">
        <div class="card-header market-data-review-header">
          <div>
            <h3>Verification & Review Queue</h3>
            <div class="dashboard-widget-subtitle">Price-versus-curve mismatches, stale verification items, and follow-up candidates.</div>
          </div>
          <div class="market-data-toolbar market-data-toolbar-compact">
            <button class="btn btn-sm btn-secondary" onclick="refreshMarketDataVerificationQueue(true)">Refresh Queue</button>
          </div>
        </div>
        <div class="market-data-review-filters">
          <input
            id="md-review-search"
            class="form-control"
            placeholder="Search instrument, product, or note"
            value="${escapeMarketDataHtml(marketDataWorkbenchState.verificationFilters.search)}"
            oninput="marketDataWorkbenchState.verificationFilters.search=this.value;renderMarketDataVerificationSurface()">
          <select
            class="form-control"
            id="md-review-severity"
            onchange="marketDataWorkbenchState.verificationFilters.severity=this.value;renderMarketDataVerificationSurface()">
            <option value="">All Severity</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <select
            class="form-control"
            id="md-review-status"
            onchange="marketDataWorkbenchState.verificationFilters.status=this.value;renderMarketDataVerificationSurface()">
            <option value="">All Status</option>
            <option value="open">Open</option>
            <option value="reviewed">Reviewed</option>
            <option value="dismissed">Dismissed</option>
          </select>
        </div>
        <div class="card-body no-pad">
          <div id="market-data-review-queue"></div>
        </div>
      </article>

      <aside class="card market-data-review-detail-card">
        <div class="card-header">
          <div>
            <h3>Review Detail</h3>
            <div class="dashboard-widget-subtitle">Select a queue item to inspect the valuation gap and review context.</div>
          </div>
        </div>
        <div class="card-body">
          <div id="market-data-review-detail"></div>
        </div>
      </aside>
    </section>

    <div id="market-data-ai-panel" class="card" style="display:none;margin-bottom:16px;border-left:3px solid var(--accent)">
      <div class="card-body"><div id="market-data-ai-text" style="white-space:pre-wrap"></div></div>
    </div>

    <div class="card">
      <div class="card-body">
        <div class="market-data-toolbar">
          <select class="form-control" id="md-type" onchange="refreshMarketDataTable()" style="max-width:220px">
            <option value="">All Types</option>
            <option>Spot</option>
            <option>Forward</option>
            <option>FX</option>
            <option>IR</option>
            <option>Vol</option>
          </select>
          <select class="form-control" id="md-status" onchange="refreshMarketDataTable()" style="max-width:220px">
            <option value="">All Status</option>
            <option>Active</option>
            <option>Stale</option>
            <option>Replaced</option>
          </select>
          <input
            class="form-control market-data-search"
            id="md-search"
            placeholder="Search instrument, source, or tenor"
            oninput="refreshMarketDataTable()">
          <button class="btn btn-sm btn-secondary" onclick="refreshMarketDataTable()">Refresh Table</button>
        </div>
        <div id="market-data-table"></div>
      </div>
    </div>
  `;

  await Promise.all([
    refreshMarketDataSummary(),
    refreshMarketDataTable(),
    refreshMarketDataVerificationQueue(),
  ]);
}

function resetMarketDataWorkbenchState() {
  marketDataWorkbenchState.verificationItems = [];
  marketDataWorkbenchState.verificationLoaded = false;
  marketDataWorkbenchState.verificationLoading = false;
  marketDataWorkbenchState.verificationError = "";
  marketDataWorkbenchState.verificationPromise = null;
  marketDataWorkbenchState.selectedVerificationId = "";
  marketDataWorkbenchState.verificationFilters = {
    search: "",
    severity: "",
    status: "",
  };
}

async function refreshMarketDataWorkbench() {
  await Promise.all([
    refreshMarketDataSummary(),
    refreshMarketDataTable(),
    refreshMarketDataVerificationQueue(true),
  ]);
}

async function refreshMarketDataSummary() {
  const host = document.getElementById("market-data-summary");
  if (!host) return;
  try {
    const summary = await api("GET", "/market-data/summary");
    host.innerHTML = [
      ["Points", summary.point_count],
      ["Stale", summary.stale_count],
      ["Overrides", summary.override_count],
      ["Latest As Of", summary.latest_as_of ? fmtDate(summary.latest_as_of) : "-"],
    ].map(([label, value]) => `
      <div class="card"><div class="card-body">
        <div class="kpi-label">${label}</div>
        <div class="kpi-value" style="margin-top:6px">${value}</div>
      </div></div>
    `).join("");
  } catch (err) {
    host.innerHTML = `<div class="empty-state">Could not load market data summary: ${escapeMarketDataHtml(err.message)}</div>`;
  }
}

async function refreshMarketDataTable() {
  const table = document.getElementById("market-data-table");
  if (!table) return;
  showLoading(table);

  const params = new URLSearchParams({ limit: 300 });
  const type = document.getElementById("md-type")?.value;
  const status = document.getElementById("md-status")?.value;
  const search = (document.getElementById("md-search")?.value || "").trim().toLowerCase();
  if (type) params.set("price_type", type);
  if (status) params.set("status", status);

  try {
    const data = await api("GET", "/market-data/?" + params.toString());
    const items = (data.items || []).filter(item => {
      if (!search) return true;
      return [
        item.instrument_key,
        item.tenor_label,
        item.source,
        item.source_reference,
        item.quote_currency,
      ].some(value => String(value || "").toLowerCase().includes(search));
    });

    if (!items.length) {
      table.innerHTML = `<div class="empty-state market-data-inline-empty">No market data points found.</div>`;
      return;
    }

    table.innerHTML = `
      <table class="data-table">
        <thead><tr>
          <th>Type</th><th>Instrument</th><th>As Of</th><th>Tenor</th><th>Strike</th><th>Value</th>
          <th>Currency</th><th>Source</th><th>Status</th><th>Confidence</th><th></th>
        </tr></thead>
        <tbody>
          ${items.map(item => `
            <tr>
              <td>${escapeMarketDataHtml(item.price_type)}</td>
              <td><strong>${escapeMarketDataHtml(item.instrument_key)}</strong></td>
              <td>${fmtDate(item.as_of_datetime)}</td>
              <td>${escapeMarketDataHtml(item.tenor_label || "-")}</td>
              <td>${item.strike ?? "-"}</td>
              <td>${formatMarketDataNumber(item.value)}</td>
              <td>${escapeMarketDataHtml(item.quote_currency || "-")}</td>
              <td>${pill(item.source, item.source === "Override" ? "warn" : "active")}</td>
              <td>${pill(item.status, item.status)}</td>
              <td>${escapeMarketDataHtml(item.confidence_flag || "-")}</td>
              <td><button class="btn btn-sm" onclick='showMarketDataModal(${JSON.stringify(item).replace(/'/g, "&apos;")})'>Edit</button></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  } catch (err) {
    table.innerHTML = `<div class="empty-state market-data-inline-empty">Failed to load market data: ${escapeMarketDataHtml(err.message)}</div>`;
  }
}

async function refreshMarketDataVerificationQueue(force = false) {
  const queueHost = document.getElementById("market-data-review-queue");
  const detailHost = document.getElementById("market-data-review-detail");
  if (!queueHost || !detailHost) return marketDataWorkbenchState.verificationPromise;

  if (force) {
    marketDataWorkbenchState.verificationPromise = null;
    marketDataWorkbenchState.verificationLoaded = false;
  }
  if (!force && marketDataWorkbenchState.verificationPromise) {
    return marketDataWorkbenchState.verificationPromise;
  }

  marketDataWorkbenchState.verificationLoading = true;
  marketDataWorkbenchState.verificationError = "";
  renderMarketDataVerificationSurface();

  marketDataWorkbenchState.verificationPromise = (async () => {
    try {
      const response = await fetchMarketDataVerificationData();
      marketDataWorkbenchState.verificationItems = normalizeMarketDataVerificationItems(response);
      marketDataWorkbenchState.verificationLoaded = true;
      ensureMarketDataVerificationSelection();
    } catch (error) {
      marketDataWorkbenchState.verificationItems = [];
      marketDataWorkbenchState.verificationError = describeMarketDataVerificationError(error);
      marketDataWorkbenchState.verificationLoaded = false;
      marketDataWorkbenchState.selectedVerificationId = "";
    } finally {
      marketDataWorkbenchState.verificationLoading = false;
      renderMarketDataVerificationSurface();
    }
  })();

  return marketDataWorkbenchState.verificationPromise;
}

async function fetchMarketDataVerificationData() {
  let lastError = null;
  for (const path of MARKET_DATA_VERIFICATION_ENDPOINTS) {
    try {
      return await api("GET", path);
    } catch (error) {
      lastError = error;
      if (!isMarketDataEndpointUnavailable(error)) {
        throw error;
      }
    }
  }
  throw lastError || new Error("Verification queue unavailable.");
}

function normalizeMarketDataVerificationItems(response) {
  const rows = Array.isArray(response)
    ? response
    : response?.items || response?.issues || response?.queue || response?.rows || [];

  return rows.map((row, index) => {
    const marketReference = row?.market_data_reference || row?.market_point || row?.market_data_point || {};
    const exposureReference = row?.exposure_reference || {};
    const fixedPrice = firstMarketDataNumber(row, ["fixed_price"], null);
    const marketReferenceValue = firstMarketDataNumberFromValues([marketReference?.value], null);
    const marketValue = firstMarketDataNumber(row, [
      "market_value",
      "price_value",
      "observed_value",
      "point_value",
      "market_price",
    ], marketReferenceValue);
    const curveValue = firstMarketDataNumber(row, [
      "curve_value",
      "reference_value",
      "expected_value",
      "model_value",
      "curve_price",
    ], fixedPrice);
    const rawAbsDiff = firstMarketDataNumber(row, [
      "abs_diff",
      "absolute_diff",
      "value_diff",
      "price_diff",
    ], null);
    const absDiff = rawAbsDiff != null
      ? rawAbsDiff
      : (marketValue != null && curveValue != null ? marketValue - curveValue : null);
    const rawPctDiff = firstMarketDataNumber(row, [
      "pct_diff",
      "diff_pct",
      "relative_diff_pct",
      "variance_pct",
    ], null);
    const pctDiff = rawPctDiff != null
      ? rawPctDiff
      : (curveValue ? ((Number(marketValue || 0) - Number(curveValue || 0)) / Number(curveValue)) * 100 : null);
    const severity = normalizeVerificationSeverity(
      firstMarketDataValue(row, ["severity", "priority", "risk_level"]) || deriveVerificationSeverity(pctDiff, absDiff)
    );
    const status = normalizeVerificationStatus(
      firstMarketDataValue(row, ["review_status", "status", "workflow_status"]) || "Open"
    );
    const issueLabel = firstMarketDataValue(row, ["issue_type", "mismatch_type", "issue", "queue_type"]);
    const primaryFlag = firstMarketDataValue(row, ["primary_flag"]);
    const issueType = issueLabel
      || (primaryFlag ? toTitleCase(String(primaryFlag).replaceAll("_", " ")) : "")
      || "Price / curve mismatch";
    const contractMonthSource = firstMarketDataValue(row, [
      "contract_month",
      "contract_month_label",
      "delivery_month",
      "month",
    ]) || row?.delivery_start || row?.delivery_end;
    const instrumentKey = firstMarketDataValue(row, [
      "instrument_key",
      "curve_name",
      "price_curve",
      "instrument",
      "subject_label",
    ]) || marketReference?.instrument_key || "-";
    const sourcePoint = firstMarketDataValue(row, ["market_data_point", "price_point", "market_point"]) || marketReference || null;

    return {
      rowKey: String(firstMarketDataValue(row, ["review_key", "issue_id", "id", "row_key"]) || `issue-${index}`),
      instrumentKey: String(instrumentKey || "Unknown instrument"),
      product: String(firstMarketDataValue(row, ["product", "product_name", "commodity", "curve_family"]) || "-"),
      contractMonth: formatMarketDataMonthLabel(contractMonthSource),
      issueType: String(issueType),
      severity,
      status,
      marketValue,
      curveValue,
      absDiff,
      pctDiff,
      quoteCurrency: String(firstMarketDataValue(row, ["quote_currency", "currency", "trade_currency"]) || marketReference?.quote_currency || exposureReference?.currency || "USD"),
      asOf: firstMarketDataValue(row, ["as_of_datetime", "as_of", "valuation_date", "curve_as_of"]) || marketReference?.as_of_datetime || exposureReference?.as_of_datetime || "",
      source: String(firstMarketDataValue(row, ["source", "price_source", "market_source", "mtm_source"]) || marketReference?.source || "-"),
      tenorLabel: String(firstMarketDataValue(row, ["tenor_label", "curve_tenor", "tenor"]) || marketReference?.tenor_label || "-"),
      note: String(firstMarketDataValue(row, ["note", "summary", "reason", "description", "comment"]) || ""),
      recommendation: String(firstMarketDataValue(row, ["recommended_action", "review_recommendation", "action"]) || ""),
      sourcePoint,
      raw: row,
    };
  }).sort((a, b) => {
    const severityOrder = { high: 0, medium: 1, low: 2 };
    const severityCompare = (severityOrder[a.severity] ?? 9) - (severityOrder[b.severity] ?? 9);
    if (severityCompare !== 0) return severityCompare;
    return Math.abs(Number(b.pctDiff || 0)) - Math.abs(Number(a.pctDiff || 0));
  });
}

function renderMarketDataVerificationSurface() {
  const queueHost = document.getElementById("market-data-review-queue");
  const detailHost = document.getElementById("market-data-review-detail");
  if (!queueHost || !detailHost) return;

  const items = getFilteredMarketDataVerificationItems();
  ensureMarketDataVerificationSelection(items);
  const selectedItem = items.find(item => item.rowKey === marketDataWorkbenchState.selectedVerificationId) || null;

  queueHost.innerHTML = buildMarketDataVerificationQueueHtml(items);
  detailHost.innerHTML = buildMarketDataVerificationDetailHtml(selectedItem);
}

function getFilteredMarketDataVerificationItems() {
  const { verificationItems, verificationFilters } = marketDataWorkbenchState;
  const query = String(verificationFilters.search || "").trim().toLowerCase();
  const severity = String(verificationFilters.severity || "").toLowerCase();
  const status = String(verificationFilters.status || "").toLowerCase();

  return verificationItems.filter(item => {
    const matchesQuery = !query || [
      item.instrumentKey,
      item.product,
      item.contractMonth,
      item.note,
      item.recommendation,
    ].some(value => String(value || "").toLowerCase().includes(query));
    const matchesSeverity = !severity || item.severity === severity;
    const matchesStatus = !status || item.status === status;
    return matchesQuery && matchesSeverity && matchesStatus;
  });
}

function ensureMarketDataVerificationSelection(items = marketDataWorkbenchState.verificationItems) {
  const current = items.find(item => item.rowKey === marketDataWorkbenchState.selectedVerificationId);
  if (!current) {
    marketDataWorkbenchState.selectedVerificationId = items[0]?.rowKey || "";
  }
}

function buildMarketDataVerificationQueueHtml(items) {
  const totalItems = marketDataWorkbenchState.verificationItems.length;

  if (marketDataWorkbenchState.verificationLoading && !totalItems) {
    return `
      <div class="dashboard-loading market-data-inline-loading">
        <div class="spinner"></div>
        <div>
          <h3>Loading verification queue</h3>
          <p>Collecting price-versus-curve exceptions for review.</p>
        </div>
      </div>`;
  }

  if (marketDataWorkbenchState.verificationError && !totalItems) {
    return `
      <div class="empty-state market-data-inline-empty">
        <h4>Verification queue unavailable</h4>
        <p>${escapeMarketDataHtml(marketDataWorkbenchState.verificationError)}</p>
        <button class="btn btn-sm btn-secondary" onclick="refreshMarketDataVerificationQueue(true)">Retry queue</button>
      </div>`;
  }

  if (!totalItems) {
    return `
      <div class="empty-state market-data-inline-empty">
        <h4>No verification items</h4>
        <p>Price and curve mismatches will appear here once the review endpoint returns queue data.</p>
      </div>`;
  }

  if (!items.length) {
    return `
      <div class="empty-state market-data-inline-empty">
        <h4>No matching queue items</h4>
        <p>Try clearing one of the review filters.</p>
      </div>`;
  }

  return `
    <div class="market-data-review-note">
      <span>${items.length} of ${totalItems} issue${totalItems === 1 ? "" : "s"} shown</span>
      ${marketDataWorkbenchState.verificationLoading ? `<small>Refreshing...</small>` : ""}
    </div>
    <table class="data-table market-data-review-table">
      <thead>
        <tr>
          <th>Instrument</th>
          <th>Contract</th>
          <th>Gap</th>
          <th>Severity</th>
          <th>Status</th>
        </tr>
      </thead>
      <tbody>
        ${items.map(item => `
          <tr
            class="market-data-review-row ${item.rowKey === marketDataWorkbenchState.selectedVerificationId ? "is-selected" : ""}"
            onclick='selectMarketDataVerificationItem(${JSON.stringify(item.rowKey)})'>
            <td>
              <strong>${escapeMarketDataHtml(item.instrumentKey)}</strong>
              <br><small class="text-muted">${escapeMarketDataHtml(item.issueType)}</small>
            </td>
            <td>
              ${escapeMarketDataHtml(item.contractMonth || "-")}
              <br><small class="text-muted">${escapeMarketDataHtml(item.tenorLabel || "-")}</small>
            </td>
            <td>
              <strong>${formatMarketDataDelta(item.absDiff, item.quoteCurrency)}</strong>
              <br><small class="text-muted">${formatMarketDataPercent(item.pctDiff)}</small>
            </td>
            <td>${buildMarketDataBadge(item.severity, "severity")}</td>
            <td>${buildMarketDataBadge(item.status, "status")}</td>
          </tr>
        `).join("")}
      </tbody>
    </table>`;
}

function buildMarketDataVerificationDetailHtml(item) {
  if (!item) {
    return `
      <div class="empty-state market-data-inline-empty">
        <h4>Select a queue item</h4>
        <p>The issue summary, gap metrics, and review recommendation will appear here.</p>
      </div>`;
  }

  return `
    <div class="market-data-detail-shell">
      <div class="market-data-detail-head">
        <div>
          <div class="dashboard-eyebrow">Verification issue</div>
          <h3>${escapeMarketDataHtml(item.instrumentKey)}</h3>
          <p class="market-data-detail-copy">${escapeMarketDataHtml(item.note || item.issueType)}</p>
        </div>
        <div class="market-data-detail-badges">
          ${buildMarketDataBadge(item.severity, "severity")}
          ${buildMarketDataBadge(item.status, "status")}
        </div>
      </div>

      <div class="market-data-detail-metrics">
        ${buildMarketDataDetailMetric("Market value", formatMarketDataNumber(item.marketValue), item.quoteCurrency)}
        ${buildMarketDataDetailMetric("Curve value", formatMarketDataNumber(item.curveValue), item.quoteCurrency)}
        ${buildMarketDataDetailMetric("Absolute gap", formatMarketDataDelta(item.absDiff, item.quoteCurrency), "Market minus curve")}
        ${buildMarketDataDetailMetric("Relative gap", formatMarketDataPercent(item.pctDiff), "Percent difference")}
      </div>

      <div class="market-data-detail-grid">
        <div class="market-data-detail-panel">
          <strong>Queue context</strong>
          <div class="market-data-detail-list">
            ${buildMarketDataDetailRow("Product", item.product)}
            ${buildMarketDataDetailRow("Contract month", item.contractMonth || "-")}
            ${buildMarketDataDetailRow("Tenor", item.tenorLabel || "-")}
            ${buildMarketDataDetailRow("Source", item.source || "-")}
            ${buildMarketDataDetailRow("As of", item.asOf ? fmtDate(item.asOf) : "-")}
          </div>
        </div>

        <div class="market-data-detail-panel">
          <strong>Review guidance</strong>
          <p class="market-data-detail-guidance">${escapeMarketDataHtml(item.recommendation || defaultMarketDataRecommendation(item))}</p>
          ${item.sourcePoint && typeof item.sourcePoint === "object"
            ? `<button class="btn btn-sm btn-secondary" onclick='showMarketDataModal(${JSON.stringify(item.sourcePoint).replace(/'/g, "&apos;")})'>Open Linked Point</button>`
            : ""}
        </div>
      </div>
    </div>`;
}

function buildMarketDataDetailMetric(label, value, note) {
  return `
    <div class="market-data-detail-metric">
      <span>${escapeMarketDataHtml(label)}</span>
      <strong>${escapeMarketDataHtml(value)}</strong>
      <small>${escapeMarketDataHtml(note || "")}</small>
    </div>`;
}

function buildMarketDataDetailRow(label, value) {
  return `
    <div class="market-data-detail-row">
      <span>${escapeMarketDataHtml(label)}</span>
      <strong>${escapeMarketDataHtml(value || "-")}</strong>
    </div>`;
}

function buildMarketDataBadge(value, type) {
  const normalized = String(value || "unknown").toLowerCase();
  return `<span class="market-data-badge ${type}-${normalized}">${escapeMarketDataHtml(toTitleCase(normalized))}</span>`;
}

function selectMarketDataVerificationItem(rowKey) {
  marketDataWorkbenchState.selectedVerificationId = rowKey;
  renderMarketDataVerificationSurface();
}

function normalizeVerificationSeverity(value) {
  const text = String(value || "").toLowerCase();
  if (text.includes("high") || text.includes("critical") || text.includes("severe")) return "high";
  if (text.includes("med") || text.includes("warn")) return "medium";
  return "low";
}

function normalizeVerificationStatus(value) {
  const text = String(value || "").toLowerCase();
  if (text.includes("review")) return "reviewed";
  if (text.includes("dismiss") || text.includes("close")) return "dismissed";
  return "open";
}

function deriveVerificationSeverity(pctDiff, absDiff) {
  const pct = Math.abs(Number(pctDiff || 0));
  const abs = Math.abs(Number(absDiff || 0));
  if (pct >= 5 || abs >= 5) return "high";
  if (pct >= 2 || abs >= 1) return "medium";
  return "low";
}

function defaultMarketDataRecommendation(item) {
  if (item.severity === "high") {
    return "Validate the source print against the curve build, then confirm whether a manual override or curve recalibration is required.";
  }
  if (item.severity === "medium") {
    return "Check the latest market print, tenor alignment, and interpolation assumptions before accepting the current point.";
  }
  return "Review when convenient to confirm the latest print still aligns with the active curve and source feed.";
}

function firstMarketDataValue(row, keys = []) {
  for (const key of keys) {
    if (row?.[key] != null && row[key] !== "") {
      return row[key];
    }
  }
  return null;
}

function firstMarketDataNumber(row, keys = [], fallback = 0) {
  for (const key of keys) {
    const value = row?.[key];
    if (value == null || value === "") continue;
    const parsed = Number(value);
    if (!Number.isNaN(parsed)) return parsed;
  }
  return fallback;
}

function firstMarketDataNumberFromValues(values = [], fallback = 0) {
  for (const value of values) {
    if (value == null || value === "") continue;
    const parsed = Number(value);
    if (!Number.isNaN(parsed)) return parsed;
  }
  return fallback;
}

function isMarketDataEndpointUnavailable(error) {
  const message = String(error?.message || "").toLowerCase();
  return message.includes("not found")
    || message.includes("404")
    || message.includes("no route")
    || message.includes("not implemented");
}

function describeMarketDataVerificationError(error) {
  if (isMarketDataEndpointUnavailable(error)) {
    return "The verification/review endpoint is not available in this environment yet.";
  }
  return error?.message || "The verification queue could not be loaded.";
}

function formatMarketDataMonthLabel(value) {
  if (!value) return "";
  const text = String(value).trim().replace(/\//g, "-");
  const yyyymm = text.match(/^(\d{4})[-]?(\d{2})$/);
  const iso = text.match(/^(\d{4})-(\d{2})-\d{2}/);
  const match = yyyymm || iso;
  if (!match) return text;
  const [, year, month] = match;
  const date = new Date(`${year}-${month}-01T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return text;
  return date.toLocaleString("en-US", { month: "short", year: "numeric", timeZone: "UTC" });
}

function formatMarketDataNumber(value) {
  if (value == null || value === "") return "-";
  const numeric = Number(value);
  if (Number.isNaN(numeric)) return String(value);
  if (Math.abs(numeric) >= 1000) return numeric.toLocaleString(undefined, { maximumFractionDigits: 2 });
  return numeric.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 4 });
}

function formatMarketDataDelta(value, currency = "USD") {
  if (value == null || Number.isNaN(Number(value))) return "-";
  return fmtCurrency(Number(value), currency || "USD");
}

function formatMarketDataPercent(value) {
  if (value == null || Number.isNaN(Number(value))) return "-";
  return `${Number(value).toFixed(2)}%`;
}

function toTitleCase(value) {
  return String(value || "")
    .split(/[\s_-]+/)
    .filter(Boolean)
    .map(part => part[0].toUpperCase() + part.slice(1))
    .join(" ");
}

function escapeMarketDataHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function showMarketDataModal(existing = null) {
  const ex = existing || {};
  openModal(`
    <div class="modal" style="padding:0;max-width:680px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">${ex.id ? "Edit" : "New"} Market Data Point</h2>
        <button class="btn btn-sm" onclick="closeModal()">x</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveMarketDataPoint(event, ${ex.id || "null"})">
          <div class="config-form-grid config-form-grid-2">
            <div class="form-group"><label class="form-label">Type *</label><select class="form-control" name="price_type"><option ${ex.price_type === "Spot" ? "selected" : ""}>Spot</option><option ${ex.price_type === "Forward" ? "selected" : ""}>Forward</option><option ${ex.price_type === "FX" ? "selected" : ""}>FX</option><option ${ex.price_type === "IR" ? "selected" : ""}>IR</option><option ${ex.price_type === "Vol" ? "selected" : ""}>Vol</option></select></div>
            <div class="form-group"><label class="form-label">Instrument Key *</label><input class="form-control" name="instrument_key" required value="${safeAttr(ex.instrument_key || "")}" placeholder="Brent, USD/EUR, SOFR"></div>
            <div class="form-group"><label class="form-label">As Of *</label><input class="form-control" type="datetime-local" name="as_of_datetime" required value="${safeAttr((ex.as_of_datetime || "").replace(" ", "T").slice(0,16))}"></div>
            <div class="form-group"><label class="form-label">Tenor</label><input class="form-control" name="tenor_label" value="${safeAttr(ex.tenor_label || "")}" placeholder="1M, Q3, 6M"></div>
            <div class="form-group"><label class="form-label">Strike</label><input class="form-control" type="number" step="0.0001" name="strike" value="${safeAttr(String(ex.strike || ""))}"></div>
            <div class="form-group"><label class="form-label">Value *</label><input class="form-control" type="number" step="0.0001" name="value" required value="${safeAttr(String(ex.value || ""))}"></div>
            <div class="form-group"><label class="form-label">Currency</label><input class="form-control" name="quote_currency" value="${safeAttr(ex.quote_currency || "USD")}"></div>
            <div class="form-group"><label class="form-label">Unit</label><input class="form-control" name="unit" value="${safeAttr(ex.unit || "")}"></div>
            <div class="form-group"><label class="form-label">Source</label><select class="form-control" name="source"><option ${ex.source === "Manual" ? "selected" : ""}>Manual</option><option ${ex.source === "Feed" ? "selected" : ""}>Feed</option><option ${ex.source === "Override" ? "selected" : ""}>Override</option><option ${ex.source === "Interpolated" ? "selected" : ""}>Interpolated</option></select></div>
            <div class="form-group"><label class="form-label">Source Reference</label><input class="form-control" name="source_reference" value="${safeAttr(ex.source_reference || "")}"></div>
            <div class="form-group"><label class="form-label">Override Reason</label><input class="form-control" name="override_reason" value="${safeAttr(ex.override_reason || "")}"></div>
            <div class="form-group"><label class="form-label">Status</label><select class="form-control" name="status"><option ${ex.status === "Active" ? "selected" : ""}>Active</option><option ${ex.status === "Stale" ? "selected" : ""}>Stale</option><option ${ex.status === "Replaced" ? "selected" : ""}>Replaced</option></select></div>
            <div class="form-group"><label class="form-label">Confidence</label><select class="form-control" name="confidence_flag"><option value=""></option><option ${ex.confidence_flag === "High" ? "selected" : ""}>High</option><option ${ex.confidence_flag === "Medium" ? "selected" : ""}>Medium</option><option ${ex.confidence_flag === "Low" ? "selected" : ""}>Low</option></select></div>
          </div>
          <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:18px">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Point</button>
          </div>
        </form>
      </div>
    </div>
  `);
}

async function saveMarketDataPoint(e, id) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const body = Object.fromEntries(fd.entries());
  body.value = parseFloat(body.value);
  if (body.strike) body.strike = parseFloat(body.strike);
  try {
    if (id) {
      await api("PUT", `/market-data/${id}`, body);
      showToast("Market data updated", "success");
    } else {
      await api("POST", "/market-data/", body);
      showToast("Market data point created", "success");
    }
    closeModal();
    await refreshMarketDataWorkbench();
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

async function runMarketDataAI() {
  const panel = document.getElementById("market-data-ai-panel");
  const text = document.getElementById("market-data-ai-text");
  panel.style.display = "block";
  text.textContent = "";
  await streamAI("/ai-assist/market-data-summary", {}, chunk => { text.textContent += chunk; });
}

function showMarketDataBulkModal() {
  openModal(`
    <div class="modal" style="padding:0;max-width:680px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">Bulk Upload Market Data</h2>
        <button class="btn btn-sm" onclick="closeModal()">x</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <p class="text-muted" style="margin-bottom:12px">Upload CSV with columns like <code>price_type,instrument_key,as_of_datetime,tenor_label,strike,value,quote_currency,unit,source,source_reference,override_reason,status,confidence_flag</code>.</p>
        <input id="market-data-bulk-file" type="file" accept=".csv" class="form-control">
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px">
          <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
          <button class="btn btn-primary" onclick="submitMarketDataBulk()">Validate & Import</button>
        </div>
        <div id="market-data-bulk-result" style="display:none;margin-top:12px;white-space:pre-wrap"></div>
      </div>
    </div>
  `);
}

async function submitMarketDataBulk() {
  const file = document.getElementById("market-data-bulk-file")?.files?.[0];
  const result = document.getElementById("market-data-bulk-result");
  if (!file || !result) {
    showToast("Choose a CSV file first", "warn");
    return;
  }
  const text = await file.text();
  const rows = parseCsvText(text).map(row => ({
    ...row,
    value: row.value ? parseFloat(row.value) : undefined,
    strike: row.strike ? parseFloat(row.strike) : undefined,
  }));
  result.style.display = "block";
  result.textContent = "Validating...";
  const preview = await api("POST", "/market-data/bulk-upsert", { rows, dry_run: true });
  if (preview.errors?.length) {
    result.textContent = `Validation errors:\n${preview.errors.map(err => `Row ${err.row}: ${err.message}`).join("\n")}`;
    return;
  }
  const commit = await api("POST", "/market-data/bulk-upsert", { rows, dry_run: false });
  result.textContent = `Imported successfully. Created: ${commit.created || 0}, Updated: ${commit.updated || 0}`;
  await refreshMarketDataWorkbench();
}
