/* ============================================================================
   MVT-Credit - exposures.js
   Exposure workspace command center
   ============================================================================ */

screenLoaders["exposures"] = loadExposures;

const EXPOSURE_LAYOUT_KEY = "mvt_credit.exposures.view_mode.v1";

let exposureChart = null;
let countryChart = null;
let concentrationChart = null;
let shareChart = null;
let exposureFilters = { search: "", productMonthSearch: "" };
let organizationExposureState = {
  selectedNodeKey: "",
  expandedKeys: new Set(),
  selectedCountry: "",
};
let exposureScreenState = {
  activeTab: "overview",
  viewMode: loadExposureViewMode(),
  overviewLoaded: false,
  overviewLoading: false,
  overviewError: "",
  productMonthLoaded: false,
  productMonthLoading: false,
  productMonthError: "",
  organizationsLoaded: false,
  organizationsLoading: false,
  organizationsError: "",
  overviewPromise: null,
  productMonthPromise: null,
  organizationPromise: null,
  narrativeRequested: false,
  narrativeLoading: false,
  narrativeText: "",
  narrativeError: "",
  countryDetailCache: {},
  countryDetailPromises: {},
  selectedCountryCode: "",
  plotlyReady: false,
  plotlyLoading: false,
  plotlyPromise: null,
  plotlyError: "",
  selectedCounterpartyNodeKey: "",
  selectedCounterpartyId: null,
};

const WORLD_MAP_WIDTH = 900;
const WORLD_MAP_HEIGHT = 420;
const COUNTRY_COORDS = {
  US: { lat: 39.5, lon: -98.35, label: "United States" },
  CA: { lat: 56.13, lon: -106.35, label: "Canada" },
  MX: { lat: 23.63, lon: -102.55, label: "Mexico" },
  BR: { lat: -14.24, lon: -51.93, label: "Brazil" },
  AR: { lat: -38.42, lon: -63.62, label: "Argentina" },
  GB: { lat: 55.38, lon: -3.44, label: "United Kingdom" },
  IE: { lat: 53.14, lon: -8.24, label: "Ireland" },
  FR: { lat: 46.23, lon: 2.21, label: "France" },
  DE: { lat: 51.17, lon: 10.45, label: "Germany" },
  NL: { lat: 52.13, lon: 5.29, label: "Netherlands" },
  BE: { lat: 50.5, lon: 4.47, label: "Belgium" },
  CH: { lat: 46.82, lon: 8.23, label: "Switzerland" },
  IT: { lat: 41.87, lon: 12.57, label: "Italy" },
  ES: { lat: 40.46, lon: -3.75, label: "Spain" },
  NO: { lat: 60.47, lon: 8.47, label: "Norway" },
  SE: { lat: 60.13, lon: 18.64, label: "Sweden" },
  DK: { lat: 56.26, lon: 9.5, label: "Denmark" },
  PL: { lat: 51.92, lon: 19.15, label: "Poland" },
  AE: { lat: 23.42, lon: 53.85, label: "United Arab Emirates" },
  SA: { lat: 23.89, lon: 45.08, label: "Saudi Arabia" },
  QA: { lat: 25.35, lon: 51.18, label: "Qatar" },
  OM: { lat: 21.47, lon: 55.98, label: "Oman" },
  SG: { lat: 1.35, lon: 103.82, label: "Singapore" },
  CN: { lat: 35.86, lon: 104.19, label: "China" },
  JP: { lat: 36.2, lon: 138.25, label: "Japan" },
  IN: { lat: 20.59, lon: 78.96, label: "India" },
  AU: { lat: -25.27, lon: 133.77, label: "Australia" },
};

async function loadExposures() {
  const content = document.getElementById("main-content");
  if (!content) return;

  content.innerHTML = `
    <div class="dashboard-loading">
      <div class="spinner"></div>
      <div>
        <h2>Loading exposure command center</h2>
        <p>Pulling portfolio totals, concentration signals, and drill-down priorities.</p>
      </div>
    </div>`;

  destroyExposureCharts();
  resetExposureWorkspaceState();

  try {
    const exposureResponse = await api("GET", "/exposures/");

    const exposures = exposureResponse.exposures || [];
    const initialCountryRows = buildExposureCountryRows(exposures);
    const topExposure = exposures[0] || null;
    const topThreeShare = exposures
      .slice(0, 3)
      .reduce((sum, item) => sum + Number(item.pct_of_total || 0), 0);
    const totalGross = exposures.reduce((sum, item) => sum + Number(item.total_gross_exposure || 0), 0);
    const totalNet = exposures.reduce((sum, item) => sum + Number(item.total_net_exposure || 0), 0);
    const averageNet = exposures.length
      ? exposures.reduce((sum, item) => sum + Number(item.total_net_exposure || 0), 0) / exposures.length
      : 0;
    const overview = {
      total_gross: totalGross,
      total_net: totalNet,
      by_country: initialCountryRows,
      avg_utilisation: null,
    };
    const topCountry = initialCountryRows[0] || null;
    const topCountryShare = totalNet && topCountry
      ? (Number(topCountry.net_exposure || 0) / Number(totalNet || 0)) * 100
      : 0;

    window._exposureScreenData = {
      overview,
      exposures,
      productMonthExposure: [],
      organizations: [],
      topExposure,
      topThreeShare,
      averageNet,
      topCountry,
      topCountryShare,
      attentionItems: buildAttentionItems({
        overview,
        exposures,
        topExposure,
        topThreeShare,
        averageNet,
        topCountry,
        topCountryShare,
      }),
    };

    renderExposureWorkspace();
    ensureExposureNarrative();
    loadExposureOverviewData();
    loadExposureProductMonthData();
    loadOrganizationExposureData();
    ensurePlotlyGeo();
  } catch (error) {
    content.innerHTML = `
      <div class="empty-state">
        <div class="empty-state-icon">!</div>
        <h4>Exposure workspace unavailable</h4>
        <p>${error.message || "Exposure data could not be loaded."}</p>
      </div>`;
  }
}

function resetExposureWorkspaceState() {
  exposureScreenState.viewMode = loadExposureViewMode();
  exposureScreenState.overviewLoaded = false;
  exposureScreenState.overviewLoading = false;
  exposureScreenState.overviewError = "";
  exposureScreenState.productMonthLoaded = false;
  exposureScreenState.productMonthLoading = false;
  exposureScreenState.productMonthError = "";
  exposureScreenState.organizationsLoaded = false;
  exposureScreenState.organizationsLoading = false;
  exposureScreenState.organizationsError = "";
  exposureScreenState.narrativeRequested = false;
  exposureScreenState.narrativeLoading = false;
  exposureScreenState.narrativeText = "";
  exposureScreenState.narrativeError = "";
  organizationExposureState = {
    selectedNodeKey: "",
    expandedKeys: new Set(),
    selectedCountry: "",
  };
  exposureScreenState.overviewPromise = null;
  exposureScreenState.productMonthPromise = null;
  exposureScreenState.organizationPromise = null;
  exposureScreenState.countryDetailCache = {};
  exposureScreenState.countryDetailPromises = {};
  exposureScreenState.selectedCountryCode = "";
  exposureScreenState.selectedCounterpartyNodeKey = "";
  exposureScreenState.selectedCounterpartyId = null;
  exposureFilters.productMonthSearch = "";
}

function loadExposureViewMode() {
  try {
    return localStorage.getItem(EXPOSURE_LAYOUT_KEY) === "long" ? "long" : "tabs";
  } catch (_) {
    return "tabs";
  }
}

function persistExposureViewMode() {
  try {
    localStorage.setItem(EXPOSURE_LAYOUT_KEY, exposureScreenState.viewMode === "long" ? "long" : "tabs");
  } catch (_) {
    /* ignore storage errors */
  }
}

function setExposureViewMode(mode) {
  const nextMode = mode === "long" ? "long" : "tabs";
  if (exposureScreenState.viewMode === nextMode) return;
  exposureScreenState.viewMode = nextMode;
  persistExposureViewMode();
  renderExposureWorkspace();
}

function refreshVisibleExposureSurface() {
  if (currentScreen !== "exposures") return;

  syncExposureAttentionDom();

  if ([
    "overview",
    "concentration",
    "organizations",
    "counterparties",
  ].includes(exposureScreenState.activeTab)) {
    renderActiveExposureTab();
  }
}

function destroyExposureCharts() {
  [exposureChart, countryChart, concentrationChart, shareChart].forEach(chart => {
    if (!chart) return;
    try { chart.destroy(); } catch (_) {}
  });
  exposureChart = null;
  countryChart = null;
  concentrationChart = null;
  shareChart = null;
}

async function ensurePlotlyGeo() {
  if (window.Plotly) {
    exposureScreenState.plotlyReady = true;
    return window.Plotly;
  }
  if (exposureScreenState.plotlyPromise) {
    return exposureScreenState.plotlyPromise;
  }

  exposureScreenState.plotlyLoading = true;
  exposureScreenState.plotlyError = "";

  exposureScreenState.plotlyPromise = new Promise((resolve, reject) => {
    const existing = document.querySelector('script[data-mvt-plotly="true"]');
    if (existing) {
      existing.addEventListener("load", () => resolve(window.Plotly));
      existing.addEventListener("error", () => reject(new Error("World map library failed to load.")));
      return;
    }

    const script = document.createElement("script");
    script.src = "https://cdn.plot.ly/plotly-2.35.2.min.js";
    script.async = true;
    script.dataset.mvtPlotly = "true";
    script.onload = () => resolve(window.Plotly);
    script.onerror = () => reject(new Error("World map library failed to load."));
    document.head.appendChild(script);
  }).then(plotly => {
    exposureScreenState.plotlyReady = Boolean(plotly);
    exposureScreenState.plotlyLoading = false;
    if (currentScreen === "exposures" && (exposureScreenState.activeTab === "concentration" || exposureScreenState.activeTab === "organizations")) {
      renderActiveExposureTab();
    }
    return plotly;
  }).catch(error => {
    exposureScreenState.plotlyReady = false;
    exposureScreenState.plotlyLoading = false;
    exposureScreenState.plotlyError = error.message || "World map library failed to load.";
    if (currentScreen === "exposures" && (exposureScreenState.activeTab === "concentration" || exposureScreenState.activeTab === "organizations")) {
      renderActiveExposureTab();
    }
    return null;
  });

  return exposureScreenState.plotlyPromise;
}

async function loadExposureOverviewData(force = false) {
  const data = window._exposureScreenData;
  if (!data) return exposureScreenState.overviewPromise;
  const hasExistingOverview = Boolean((data.overview?.by_country || []).length || data.overview?.avg_utilisation != null);
  if (force) {
    exposureScreenState.overviewPromise = null;
    if (!hasExistingOverview) {
      exposureScreenState.overviewLoaded = false;
    }
  }
  if (!force && exposureScreenState.overviewLoaded) return exposureScreenState.overviewPromise;
  if (!force && exposureScreenState.overviewPromise) return exposureScreenState.overviewPromise;

  exposureScreenState.overviewLoading = true;
  exposureScreenState.overviewError = "";
  refreshVisibleExposureSurface();

  exposureScreenState.overviewPromise = (async () => {
    try {
      const overview = await api("GET", "/exposures/real-time-overview");
      data.overview = {
        ...data.overview,
        ...(overview || {}),
      };
      data.topCountry = (data.overview.by_country || [])[0] || null;
      data.topCountryShare = data.overview.total_net && data.topCountry
        ? (Number(data.topCountry.net_exposure || 0) / Number(data.overview.total_net || 0)) * 100
        : 0;
      data.attentionItems = buildAttentionItems(data);
      exposureScreenState.overviewLoaded = true;
      preloadCountryDetails();
    } catch (error) {
      if (!hasExistingOverview) {
        exposureScreenState.overviewError = error.message || "Overview metrics are still loading.";
      }
    } finally {
      exposureScreenState.overviewLoading = false;
      refreshVisibleExposureSurface();
    }
  })();

  return exposureScreenState.overviewPromise;
}

async function loadExposureProductMonthData(force = false) {
  const data = window._exposureScreenData;
  if (!data) return exposureScreenState.productMonthPromise;
  const hasExistingRows = Boolean((data.productMonthExposure || []).length);
  if (force) {
    exposureScreenState.productMonthPromise = null;
    if (!hasExistingRows) {
      exposureScreenState.productMonthLoaded = false;
    }
  }
  if (!force && exposureScreenState.productMonthLoaded) return exposureScreenState.productMonthPromise;
  if (!force && exposureScreenState.productMonthPromise) return exposureScreenState.productMonthPromise;

  exposureScreenState.productMonthLoading = true;
  exposureScreenState.productMonthError = "";
  refreshVisibleExposureSurface();

  exposureScreenState.productMonthPromise = (async () => {
    try {
      const response = await fetchExposureProductMonthData();
      data.productMonthExposure = normalizeExposureProductMonthRows(response);
      exposureScreenState.productMonthLoaded = true;
      exposureScreenState.productMonthError = "";
    } catch (error) {
      if (!hasExistingRows) {
        exposureScreenState.productMonthError = describeExposureProductMonthError(error);
      }
    } finally {
      exposureScreenState.productMonthLoading = false;
      refreshVisibleExposureSurface();
    }
  })();

  return exposureScreenState.productMonthPromise;
}

async function fetchExposureProductMonthData() {
  const candidatePaths = [
    "/exposures/by-contract-month",
    "/exposures/by-product-contract-month",
    "/exposures/product-contract-month",
    "/exposures/product-month",
  ];
  let lastError = null;

  for (const path of candidatePaths) {
    try {
      return await api("GET", path);
    } catch (error) {
      lastError = error;
      if (!isUnavailableEndpointError(error)) {
        throw error;
      }
    }
  }

  throw lastError || new Error("Grouped product exposure is unavailable.");
}

function normalizeExposureProductMonthRows(response) {
  const rows = Array.isArray(response)
    ? response
    : response?.items || response?.rows || response?.exposures || response?.groups || [];

  return rows.map((row, index) => {
    const product = firstDefined(row, [
      "product",
      "product_name",
      "product_code",
      "commodity",
      "instrument_family",
      "instrument_type",
    ]) || "Unspecified";
    const contractMonthRaw = firstDefined(row, [
      "contract_month",
      "contract_month_label",
      "delivery_month",
      "month",
      "tenor_label",
    ]);
    const totalGrossExposure = firstNumber(row, [
      "total_gross_exposure",
      "gross_exposure",
      "gross_value",
      "gross_mtm",
    ]);
    const totalNetExposure = firstNumber(row, [
      "total_net_exposure",
      "net_exposure",
      "net_value",
      "net_mtm",
    ]);
    const grossMtm = firstNumber(row, ["gross_mtm", "gross_mark_to_market", "gross_mtm_value"]);
    const netMtm = firstNumber(row, ["net_mtm", "net_mark_to_market", "net_mtm_value"]);
    const tradeCount = firstNumber(row, ["trade_count", "position_count", "contract_count", "deal_count"]);

    return {
      raw: row,
      rowKey: String(firstDefined(row, ["row_key", "id"]) || `${product}|${contractMonthRaw || "-"}|${index}`),
      product: String(product),
      contractMonth: formatContractMonthLabel(contractMonthRaw),
      contractMonthSort: normalizeContractMonthSortValue(contractMonthRaw),
      totalGrossExposure,
      totalNetExposure,
      grossMtm,
      netMtm,
      tradeCount,
      currency: firstDefined(row, ["currency", "quote_currency"]) || "USD",
    };
  }).sort((a, b) => {
    const monthCompare = String(a.contractMonthSort).localeCompare(String(b.contractMonthSort));
    if (monthCompare !== 0) return monthCompare;
    return Number(b.totalNetExposure || 0) - Number(a.totalNetExposure || 0);
  });
}

function describeExposureProductMonthError(error) {
  if (isUnavailableEndpointError(error)) {
    return "Grouped product and contract-month exposure is not available in this environment yet.";
  }
  return error?.message || "Grouped product and contract-month exposure could not be loaded.";
}

function isUnavailableEndpointError(error) {
  const message = String(error?.message || "").toLowerCase();
  return message.includes("not found")
    || message.includes("404")
    || message.includes("no route")
    || message.includes("not implemented");
}

function firstDefined(row, keys = []) {
  for (const key of keys) {
    if (row?.[key] != null && row[key] !== "") {
      return row[key];
    }
  }
  return null;
}

function firstNumber(row, keys = []) {
  for (const key of keys) {
    const value = row?.[key];
    if (value == null || value === "") continue;
    const parsed = Number(value);
    if (!Number.isNaN(parsed)) return parsed;
  }
  return 0;
}

function normalizeContractMonthSortValue(value) {
  if (!value) return "9999-99";
  const text = String(value).trim();
  const compact = text.replace(/\//g, "-");
  const yyyymm = compact.match(/^(\d{4})[-]?(\d{2})$/);
  if (yyyymm) return `${yyyymm[1]}-${yyyymm[2]}`;
  const iso = compact.match(/^(\d{4})-(\d{2})-\d{2}/);
  if (iso) return `${iso[1]}-${iso[2]}`;
  return text.toUpperCase();
}

function formatContractMonthLabel(value) {
  if (!value) return "-";
  const sortValue = normalizeContractMonthSortValue(value);
  const match = sortValue.match(/^(\d{4})-(\d{2})$/);
  if (!match) return String(value);
  const [, year, month] = match;
  const date = new Date(`${year}-${month}-01T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return `${month}/${year}`;
  return date.toLocaleString("en-US", { month: "short", year: "numeric", timeZone: "UTC" });
}

function renderExposureWorkspace() {
  const content = document.getElementById("main-content");
  const data = window._exposureScreenData;
  if (!content || !data) return;

  const { overview, exposures, topExposure, topThreeShare, averageNet, topCountry } = data;
  const averageUtilisation = overview.avg_utilisation == null ? "Refreshing..." : fmtPct(overview.avg_utilisation);
  const topCountryLabel = topCountry?.country || (exposureScreenState.overviewLoading ? "Refreshing..." : "-");
  const topCountryValue = topCountry
    ? moneyShort(topCountry.net_exposure)
    : (exposureScreenState.overviewLoading ? "Loading country mix" : "No data");

  content.innerHTML = `
    <section class="dashboard-shell exposure-shell">
      <div class="page-header dashboard-page-header">
        <div class="page-header-left">
          <div class="dashboard-eyebrow">Risk and concentration</div>
          <h1 class="page-title">Credit Exposures</h1>
          <p class="page-subtitle">${buildExposureSubtitle(exposures, topExposure)}</p>
        </div>
        <div class="page-header-actions dashboard-toolbar dashboard-toolbar-wrap">
          <div class="dashboard-mode-switch dashboard-mode-switch-compact">
            <button class="dashboard-mode-pill ${exposureScreenState.viewMode === "long" ? "is-active" : ""}" onclick="setExposureViewMode('long')">Long Screen</button>
            <button class="dashboard-mode-pill ${exposureScreenState.viewMode === "tabs" ? "is-active" : ""}" onclick="setExposureViewMode('tabs')">Tabbed</button>
          </div>
          <button class="btn btn-secondary" onclick="refreshExposureNarrative()">Refresh Summary</button>
          <button class="btn btn-secondary" onclick="loadExposures()">Refresh Data</button>
        </div>
      </div>

      <section class="card exposure-hero">
        <div class="exposure-hero-copy">
          <div class="exposure-hero-title">Open on the signal, then drill where it matters.</div>
          <p class="exposure-hero-text">
            This workspace now lands on the highest-value view first: biggest names, concentration posture, and the next places that need credit attention.
          </p>
          <div class="dashboard-signal-row">
            ${buildSignalPill("Largest name", topExposure ? truncate(topExposure.legal_name, 26) : "-")}
            ${buildSignalPill("Top 3 share", `${topThreeShare.toFixed(1)}% of net`)}
            ${buildSignalPill("Top country", topCountry ? truncate(topCountry.country || "Unknown", 18) : (exposureScreenState.overviewLoading ? "Refreshing..." : "-"))}
          </div>
        </div>
        <div class="exposure-hero-stack">
          ${buildExposureHighlight("Total gross", moneyShort(overview.total_gross), "Current gross exposure across the book")}
          ${buildExposureHighlight("Total net", moneyShort(overview.total_net), "After netting and settlement effects")}
          ${buildExposureHighlight("Average net / counterparty", moneyShort(averageNet), "Concentration benchmark for drill-down")}
        </div>
      </section>

      <section class="exposure-kpi-grid">
        ${buildExposureMetric("Average utilisation", averageUtilisation, "Across open limits")}
        ${buildExposureMetric("Top counterparty", topExposure ? truncate(topExposure.legal_name, 30) : "-", topExposure ? `${Number(topExposure.pct_of_total || 0).toFixed(1)}% of net exposure` : "No data")}
        ${buildExposureMetric("Top country", topCountryLabel, topCountryValue)}
        ${buildExposureMetric("Active names", String(exposures.length), exposures.length ? "Names carrying current exposure" : "No exposure rows")}
      </section>

      <section class="card exposure-tab-shell">
        <div class="exposure-tab-strip">
          ${buildExposureTabs()}
        </div>
        <div class="exposure-workbench">
          <div id="exposure-tab-panel" class="exposure-tab-panel"></div>

          <aside class="exposure-summary-column">
            <div class="exposure-summary-main">
              <div class="card-header exposure-summary-header">
                <div>
                  <h3>AI Summary</h3>
                  <div class="dashboard-widget-subtitle">Generated from the current exposure dataset</div>
                </div>
                <button class="btn btn-sm btn-secondary" onclick="refreshExposureNarrative()">Refresh</button>
              </div>
              <div id="exp-ai-summary-text" class="exposure-summary-text">${buildExposureNarrativeHtml()}</div>
            </div>
            <div class="exposure-summary-side">
              <div class="exposure-summary-side-head">
                <h3>Needs Attention</h3>
                <div class="dashboard-widget-subtitle">Live highlights from current portfolio signals</div>
              </div>
              <div class="exposure-attention-list">
                ${(data.attentionItems || []).map(buildAttentionCard).join("")}
              </div>
            </div>
          </aside>
        </div>
      </section>
    </section>`;

  renderActiveExposureTab();
}

function buildExposureTabs() {
  const tabs = [
    ["overview", "Command Center"],
    ["concentration", "Concentration"],
    ["organizations", "Organization"],
    ["counterparties", "Counterparties"],
  ];

  return tabs.map(([key, label]) => `
    <button
      class="exposure-tab ${exposureScreenState.activeTab === key ? "active" : ""}"
      onclick="setExposureTab('${key}')"
      type="button">
      ${label}
    </button>`).join("");
}

function renderActiveExposureTab() {
  const host = document.getElementById("exposure-tab-panel");
  const data = window._exposureScreenData;
  if (!host || !data) return;

  destroyExposureCharts();

  if (exposureScreenState.viewMode === "long") {
    host.innerHTML = buildExposureLongModeHtml(data);
    renderOverviewCharts();
    renderConcentrationCharts();
    const countryRows = getExposureCountryRows(data);
    const defaultCountry = getSelectedCountryCode(countryRows);
    if (defaultCountry) {
      exposureScreenState.selectedCountryCode = defaultCountry;
      fetchCountryDetail(defaultCountry);
      syncCountryDetailPanel();
    }
    renderExposureGeoMap(countryRows, {
      containerId: "country-world-map",
      selectedCountryCode: exposureScreenState.selectedCountryCode,
      clickHandler: showExposureCountryDetail,
      labelMode: "code",
    });
    renderOrganizationUmbrellaSection();
    if (!exposureScreenState.organizationsLoaded && !exposureScreenState.organizationsLoading) {
      loadOrganizationExposureData();
    }
    renderExposureTable();
    return;
  }

  if (exposureScreenState.activeTab === "overview") {
    host.innerHTML = buildOverviewTabHtml(data);
    renderOverviewCharts();
    return;
  }

  if (exposureScreenState.activeTab === "concentration") {
    host.innerHTML = buildConcentrationTabHtml(data);
    renderConcentrationCharts();
    const defaultCountry = getSelectedCountryCode(getExposureCountryRows(data));
    if (defaultCountry) {
      exposureScreenState.selectedCountryCode = defaultCountry;
      fetchCountryDetail(defaultCountry);
      syncCountryDetailPanel();
    }
    renderExposureGeoMap(getExposureCountryRows(data), {
      containerId: "country-world-map",
      selectedCountryCode: exposureScreenState.selectedCountryCode,
      clickHandler: showExposureCountryDetail,
      labelMode: "code",
    });
    return;
  }

  if (exposureScreenState.activeTab === "organizations") {
    host.innerHTML = buildOrganizationsTabHtml();
    renderOrganizationUmbrellaSection();
    if (!exposureScreenState.organizationsLoaded && !exposureScreenState.organizationsLoading) {
      loadOrganizationExposureData();
    }
    return;
  }

  host.innerHTML = buildCounterpartiesTabHtml();
  if (!exposureScreenState.organizationsLoaded && !exposureScreenState.organizationsLoading) {
    loadOrganizationExposureData();
  }
  renderExposureTable();
}

function buildExposureLongModeHtml(data) {
  return `
    <section class="dashboard-tab-section">
      <div class="dashboard-tab-section-head">
        <div class="dashboard-tab-section-copy">
          <span class="dashboard-tab-section-dot"></span>
          <div>
            <h3>Command Center</h3>
            <p>Top names, quick posture, and watchlist review.</p>
          </div>
        </div>
      </div>
      <div id="exposure-section-overview">${buildOverviewTabHtml(data)}</div>
    </section>

    <section class="dashboard-tab-section">
      <div class="dashboard-tab-section-head">
        <div class="dashboard-tab-section-copy">
          <span class="dashboard-tab-section-dot"></span>
          <div>
            <h3>Concentration</h3>
            <p>Connected geography and name concentration analysis.</p>
          </div>
        </div>
      </div>
      <div id="exposure-section-concentration">${buildConcentrationTabHtml(data)}</div>
    </section>

    <section class="dashboard-tab-section">
      <div class="dashboard-tab-section-head">
        <div class="dashboard-tab-section-copy">
          <span class="dashboard-tab-section-dot"></span>
          <div>
            <h3>Organization</h3>
            <p>Umbrella exposure and subsidiary drill-down.</p>
          </div>
        </div>
      </div>
      <div id="exposure-section-organizations">${buildOrganizationsTabHtml()}</div>
    </section>

    <section class="dashboard-tab-section">
      <div class="dashboard-tab-section-head">
        <div class="dashboard-tab-section-copy">
          <span class="dashboard-tab-section-dot"></span>
          <div>
            <h3>Counterparties</h3>
            <p>Hierarchy-driven detail and exposure table.</p>
          </div>
        </div>
      </div>
      <div id="exposure-section-counterparties">${buildCounterpartiesTabHtml()}</div>
    </section>`;
}

function buildOverviewTabHtml(data) {
  const { overview, exposures, topExposure, topThreeShare } = data;
  const watchRows = exposures.slice(0, 8);
  const countryBreadth = exposureScreenState.overviewLoading && !(overview.by_country || []).length
    ? "Refreshing..."
    : `${(overview.by_country || []).length} countries`;
  const averageUtilisation = overview.avg_utilisation == null ? "Refreshing..." : fmtPct(overview.avg_utilisation);

  return `
    <section class="exposure-overview-grid">
      <article class="card exposure-chart-card exposure-chart-main">
        <div class="card-header">
          <div>
            <h3>Top Net Exposures</h3>
            <div class="dashboard-widget-subtitle">Gross versus net by counterparty</div>
          </div>
        </div>
        <div class="card-body">
          <canvas id="exposure-bar-chart" class="dashboard-chart-canvas exposure-tall-chart"></canvas>
        </div>
      </article>

      <article class="card">
        <div class="card-header">
          <div>
            <h3>Portfolio Posture</h3>
            <div class="dashboard-widget-subtitle">Quick read before deeper review</div>
          </div>
        </div>
        <div class="card-body exposure-posture-list">
          ${buildPostureRow("Largest name share", topExposure ? `${Number(topExposure.pct_of_total || 0).toFixed(1)}%` : "-", "A single name above 25% starts to dominate the book.")}
          ${buildPostureRow("Top 3 concentration", `${topThreeShare.toFixed(1)}%`, "Useful for deciding whether diversification is slipping.")}
          ${buildPostureRow("Country breadth", countryBreadth, "Shows whether the book is pooled in one region or distributed.")}
          ${buildPostureRow("Average utilisation", averageUtilisation, "Tells you how close the book is running to existing facilities.")}
        </div>
      </article>
    </section>

    <section class="card">
      <div class="card-header exposure-table-header">
        <div>
          <h3>Priority Watchlist</h3>
          <div class="dashboard-widget-subtitle">Open a name, inspect the exposure stack, or ask AI for a quick brief</div>
        </div>
      </div>
      <div class="card-body no-pad">
        ${buildExposureTableHtml(watchRows, { emptyMessage: "No exposure rows available." })}
      </div>
    </section>

    <section class="card exposure-product-month-card">
      <div class="card-header exposure-table-header">
        <div>
          <h3>Exposure by Product & Contract Month</h3>
          <div class="dashboard-widget-subtitle">Grouped buckets for ATA follow-up review. Search by product, month, or currency.</div>
        </div>
        <div class="exposure-table-tools exposure-table-tools-wrap">
          <input
            id="exposure-product-month-search"
            class="form-control exposure-search"
            placeholder="Search product or month"
            value="${escapeHtml(exposureFilters.productMonthSearch || "")}"
            oninput="exposureFilters.productMonthSearch=this.value;renderExposureProductMonthTable()">
          <button class="btn btn-sm btn-secondary" onclick="loadExposureProductMonthData(true)">Refresh</button>
        </div>
      </div>
      <div class="card-body no-pad">
        <div id="exposure-product-month-body">${buildExposureProductMonthTableHtml(data)}</div>
      </div>
    </section>`;
}

function buildConcentrationTabHtml(data) {
  const countryRows = getExposureCountryRows(data).slice(0, 8);
  const selectedCountryCode = getSelectedCountryCode(countryRows);
  const selectedRows = getSelectedExposureRows(data);
  const detailCountryCode = selectedCountryCode || countryRows[0]?.country || "";
  const selectionSubtitle = selectedCountryCode
    ? `Cross-filtered to ${selectedCountryCode}. Click another visual to change the selection.`
    : "Click a country or a name to connect the rest of the visuals.";

  return `
    <section class="exposure-concentration-grid">
      <div class="exposure-concentration-top">
        <article class="card exposure-chart-card exposure-concentration-map-card">
          <div class="card-header">
            <div>
              <h3>Exposure World Map</h3>
              <div class="dashboard-widget-subtitle">Click a country marker to inspect underlying counterparties</div>
            </div>
          </div>
          <div class="card-body exposure-map-body">
            ${countryRows.length ? `
              <div class="exposure-map-shell">
                ${buildGeoMapHostHtml("country-world-map", "Loading live world map...")}
              </div>`
              : `<div class="empty-state exposure-compact-empty">
                  <h4>${exposureScreenState.overviewLoading ? "Country mix is loading" : "Country view unavailable"}</h4>
                  <p>${exposureScreenState.overviewLoading ? "The command view is already available while country aggregation finishes in the background." : escapeHtml(exposureScreenState.overviewError || "Country concentration is not available yet.")}</p>
                </div>`}
          </div>
        </article>

        <article class="card exposure-chart-card exposure-concentration-country-card">
          <div class="card-header">
            <div>
              <h3>Country Mix</h3>
              <div class="dashboard-widget-subtitle">Exposure share by risk country. Selecting a slice cross-filters the connected charts.</div>
            </div>
          </div>
          <div class="card-body exposure-country-body">
            ${countryRows.length ? `
              <canvas id="country-doughnut-chart" class="dashboard-chart-canvas exposure-country-chart"></canvas>
              <div class="dashboard-health-legend">
                ${countryRows.map(country => `
                  <button class="dashboard-health-row exposure-legend-button ${selectedCountryCode === (country.country || "") ? "active" : ""}" onclick="showExposureCountryDetail('${escapeHtml(country.country || "")}')">
                    <span>${escapeHtml(country.country || "Unknown")}</span>
                    <strong>${moneyShort(country.net_exposure)}</strong>
                  </button>`).join("")}
              </div>`
              : `<div class="empty-state exposure-compact-empty"><h4>Country mix pending</h4><p>Country concentration will appear here as soon as the background aggregation finishes.</p></div>`}
          </div>
        </article>

        <article class="card exposure-chart-card exposure-concentration-curve-card">
          <div class="card-header">
            <div>
              <h3>Concentration Curve</h3>
              <div class="dashboard-widget-subtitle">${selectedCountryCode ? `Cumulative name concentration inside ${selectedCountryCode}` : "How quickly exposure accumulates by rank"}</div>
            </div>
          </div>
          <div class="card-body">
            <canvas id="concentration-line-chart" class="dashboard-chart-canvas exposure-mid-chart"></canvas>
          </div>
        </article>
      </div>

      <article class="card exposure-chart-card exposure-chart-span">
        <div class="card-header">
          <div>
            <h3>${selectedCountryCode ? `${selectedCountryCode} Counterparties` : "Counterparty Share Ranking"}</h3>
            <div class="dashboard-widget-subtitle">${selectionSubtitle}</div>
          </div>
          ${selectedCountryCode ? `<button class="btn btn-sm btn-secondary" onclick="clearExposureCountrySelection()">Clear Filter</button>` : ""}
        </div>
        <div class="card-body exposure-counterparty-body">
          ${detailCountryCode ? `
            <div id="country-detail-panel" class="exposure-map-detail exposure-map-detail-inline">
              ${buildCountryDetailPanelHtml(detailCountryCode)}
            </div>` : ""}
          <canvas id="share-bar-chart" class="dashboard-chart-canvas exposure-mid-chart"></canvas>
          ${selectedRows.length ? `<div class="exposure-selection-footnote">${getSelectedExposureContextLabel()}</div>` : ""}
        </div>
      </article>
    </section>`;
}

function buildOrganizationsTabHtml() {
  if (exposureScreenState.organizationsLoading && !exposureScreenState.organizationsLoaded) {
    return `
      <section class="card">
        <div class="card-body">
          <div class="dashboard-loading exposure-inline-loading">
            <div class="spinner"></div>
            <div>
              <h3>Loading organization structure</h3>
              <p>Pulling rolled-up group exposure and entity drill-down.</p>
            </div>
          </div>
        </div>
      </section>
      <section id="organization-umbrella-section"></section>`;
  }

  if (exposureScreenState.organizationsError) {
    return `
      <section class="card">
        <div class="card-body">
          <div class="empty-state">
            <h4>Organization view unavailable</h4>
            <p>${escapeHtml(exposureScreenState.organizationsError)}</p>
            <button class="btn btn-sm btn-secondary" onclick="loadOrganizationExposureData(true)">Retry organization data</button>
          </div>
        </div>
      </section>
      <section id="organization-umbrella-section"></section>`;
  }

  return `<section id="organization-umbrella-section"></section>`;
}

function buildExposureCountryRows(exposures = []) {
  const countryMap = exposures.reduce((acc, item) => {
    const country = String(item.country_risk || item.country_domicile || item.country_ppob || "").toUpperCase();
    if (!country) return acc;
    if (!acc[country]) {
      acc[country] = { country, net_exposure: 0, rows: [] };
    }
    acc[country].net_exposure += Number(item.total_net_exposure || 0);
    acc[country].rows.push(item);
    return acc;
  }, {});

  return Object.values(countryMap)
    .map(item => ({
      country: item.country,
      net_exposure: roundNumber(item.net_exposure),
      counterparties: item.rows.length,
      rows: item.rows,
    }))
    .sort((a, b) => Number(b.net_exposure || 0) - Number(a.net_exposure || 0));
}

function getExposureCountryRows(data = window._exposureScreenData) {
  const derivedRows = buildExposureCountryRows(data?.exposures || []);
  if (derivedRows.length) {
    return derivedRows;
  }
  const backendRows = data?.overview?.by_country || [];
  return backendRows.map(item => ({
    ...item,
    country: String(item.country || "").toUpperCase(),
  }));
}

function getExposureRowsForCountry(countryCode, data = window._exposureScreenData) {
  if (!countryCode || !data) return data?.exposures || [];
  const target = String(countryCode || "").toUpperCase();
  return (data.exposures || []).filter(item => String(item.country_risk || item.country_domicile || item.country_ppob || "").toUpperCase() === target);
}

function getSelectedExposureRows(data = window._exposureScreenData) {
  const countryCode = exposureScreenState.selectedCountryCode;
  const rows = countryCode ? getExposureRowsForCountry(countryCode, data) : (data?.exposures || []);
  return rows.slice().sort((a, b) => Number(b.total_net_exposure || 0) - Number(a.total_net_exposure || 0));
}

function getSelectedExposureContextLabel() {
  return exposureScreenState.selectedCountryCode
    ? `${escapeHtml(exposureScreenState.selectedCountryCode)} selection`
    : "Portfolio view";
}

function getSelectedCountryCode(countryRows = []) {
  const selected = exposureScreenState.selectedCountryCode;
  if (selected && countryRows.some(item => (item.country || "") === selected)) {
    return selected;
  }
  return countryRows[0]?.country || "";
}

function preloadCountryDetails() {
  const countries = getExposureCountryRows(window._exposureScreenData)
    .map(item => item.country)
    .filter(Boolean);
  countries.forEach(country => { fetchCountryDetail(country); });
}

async function fetchCountryDetail(countryCode) {
  if (!countryCode) return null;
  if (exposureScreenState.countryDetailCache[countryCode]) {
    return exposureScreenState.countryDetailCache[countryCode];
  }
  if (exposureScreenState.countryDetailPromises[countryCode]) {
    return exposureScreenState.countryDetailPromises[countryCode];
  }

  exposureScreenState.countryDetailPromises[countryCode] = (async () => {
    try {
      const detail = await api("GET", `/exposures/country/${encodeURIComponent(countryCode)}`);
      exposureScreenState.countryDetailCache[countryCode] = detail;
      return detail;
    } catch (error) {
      exposureScreenState.countryDetailCache[countryCode] = {
        country: countryCode,
        error: error.message || "Country detail could not be loaded.",
        counterparties: [],
      };
      return exposureScreenState.countryDetailCache[countryCode];
    } finally {
      delete exposureScreenState.countryDetailPromises[countryCode];
      if (currentScreen === "exposures" && (exposureScreenState.activeTab === "concentration" || exposureScreenState.viewMode === "long")) {
        syncCountryDetailPanel();
      }
    }
  })();

  return exposureScreenState.countryDetailPromises[countryCode];
}

function buildWorldMapHtml(items, options = {}) {
  const activeCode = options.activeCode || "";
  const clickHandler = options.clickHandler || "";
  const mode = options.mode || "country";
  const markers = (items || [])
    .map((item, index) => buildWorldMapMarker(item, index, activeCode, clickHandler, mode))
    .filter(Boolean)
    .join("");

  return `
    <div class="world-map-card">
      <svg class="world-map-svg" viewBox="0 0 ${WORLD_MAP_WIDTH} ${WORLD_MAP_HEIGHT}" role="img" aria-label="World exposure map">
        <defs>
          <linearGradient id="worldMapBg" x1="0%" x2="100%" y1="0%" y2="100%">
            <stop offset="0%" stop-color="rgba(14, 165, 233, 0.12)"></stop>
            <stop offset="100%" stop-color="rgba(15, 23, 42, 0.02)"></stop>
          </linearGradient>
        </defs>
        <rect x="0" y="0" width="${WORLD_MAP_WIDTH}" height="${WORLD_MAP_HEIGHT}" rx="26" fill="url(#worldMapBg)"></rect>
        ${buildWorldMapGrid()}
        ${buildWorldMapContinents()}
        ${markers}
      </svg>
    </div>`;
}

function buildWorldMapGrid() {
  const verticals = [90, 210, 330, 450, 570, 690, 810];
  const horizontals = [90, 160, 230, 300];
  return `
    <g class="world-map-grid">
      ${verticals.map(x => `<line x1="${x}" y1="38" x2="${x}" y2="${WORLD_MAP_HEIGHT - 38}"></line>`).join("")}
      ${horizontals.map(y => `<line x1="28" y1="${y}" x2="${WORLD_MAP_WIDTH - 28}" y2="${y}"></line>`).join("")}
    </g>`;
}

function buildWorldMapContinents() {
  return `
    <g class="world-map-continents">
      <path d="M74 118 C108 86, 172 78, 221 103 C253 120, 260 151, 236 172 C213 190, 181 189, 160 205 C138 221, 118 248, 91 243 C58 236, 47 193, 54 161 C58 143, 63 129, 74 118 Z"></path>
      <path d="M211 243 C236 220, 280 217, 302 240 C327 265, 329 308, 302 351 C282 381, 248 388, 226 361 C199 329, 191 278, 211 243 Z"></path>
      <path d="M360 108 C405 84, 475 84, 539 97 C594 109, 652 127, 676 153 C700 180, 691 209, 652 221 C614 232, 565 217, 525 221 C485 225, 453 244, 420 238 C376 229, 337 195, 337 160 C337 137, 344 119, 360 108 Z"></path>
      <path d="M444 233 C475 218, 521 224, 550 244 C578 264, 591 309, 575 350 C560 388, 527 408, 490 399 C454 390, 428 357, 423 318 C418 282, 419 246, 444 233 Z"></path>
      <path d="M649 255 C683 237, 738 240, 784 255 C818 266, 846 290, 851 315 C856 340, 844 365, 810 377 C774 391, 726 390, 689 374 C649 357, 619 327, 620 295 C621 278, 631 265, 649 255 Z"></path>
      <path d="M767 128 C789 111, 823 112, 841 129 C858 145, 857 170, 841 184 C822 201, 787 199, 769 182 C752 165, 750 141, 767 128 Z"></path>
    </g>
    <g class="world-map-labels">
      <text x="122" y="112">North America</text>
      <text x="247" y="317">South America</text>
      <text x="468" y="108">Europe / Asia</text>
      <text x="503" y="334">Africa</text>
      <text x="752" y="350">Asia Pacific</text>
    </g>`;
}

function buildWorldMapMarker(item, index, activeCode, clickHandler, mode) {
  const code = String(item.country || item.country_risk || item.country_domicile || "").toUpperCase();
  const coords = COUNTRY_COORDS[code];
  if (!coords) return "";

  const point = projectCountryToWorld(coords.lat, coords.lon);
  const value = Number(item.net_exposure ?? item.rolled_up_net_exposure ?? item.total_net_exposure ?? 0);
  const radius = Math.max(8, Math.min(24, Math.round(Math.sqrt(Math.abs(value || 0)) / 550)));
  const offsetX = (index % 3) * 10 - 10;
  const offsetY = Math.floor(index % 2) * 10 - 5;
  const x = point.x + offsetX;
  const y = point.y + offsetY;
  const label = escapeHtml(code);
  const amount = escapeHtml(moneyShort(value));
  const metaLabel = escapeHtml(item.label || coords.label || code);
  const isActive = activeCode === code;
  const click = clickHandler ? `${clickHandler}('${label}')` : "";

  return `
    <g class="world-map-marker ${isActive ? "active" : ""}" tabindex="0" role="button" onclick="${click}">
      <circle class="world-map-marker-pulse" cx="${x}" cy="${y}" r="${radius + 8}"></circle>
      <circle class="world-map-marker-dot" cx="${x}" cy="${y}" r="${radius}"></circle>
      <text x="${x}" y="${y - radius - 10}">${mode === "organization" ? metaLabel : label}</text>
      <title>${metaLabel}: ${amount}</title>
    </g>`;
}

function projectCountryToWorld(lat, lon) {
  const x = ((lon + 180) / 360) * (WORLD_MAP_WIDTH - 80) + 40;
  const y = ((90 - lat) / 180) * (WORLD_MAP_HEIGHT - 80) + 40;
  return { x: Math.round(x), y: Math.round(y) };
}

function buildCountryDetailPanelHtml(countryCode) {
  if (!countryCode) {
    return `<div class="empty-state"><h4>Select a country</h4><p>Click a marker on the map to review exposure detail.</p></div>`;
  }

  const detail = exposureScreenState.countryDetailCache[countryCode];
  if (!detail) {
    fetchCountryDetail(countryCode);
    return `<div class="empty-state"><h4>Loading ${escapeHtml(countryCode)}</h4><p>Pulling counterparty detail for the selected country.</p></div>`;
  }

  if (detail.error) {
    return `<div class="empty-state"><h4>${escapeHtml(countryCode)} unavailable</h4><p>${escapeHtml(detail.error)}</p></div>`;
  }

  const counterparties = detail.counterparties || [];
  return `
    <div class="exposure-map-detail-head">
      <div>
        <h4>${escapeHtml(detail.country || countryCode)}</h4>
        <div class="dashboard-widget-subtitle">Net exposure ${moneyShort(detail.total_net_exposure || 0)}</div>
      </div>
      <button class="btn btn-sm btn-secondary" onclick="fetchCountryDetail('${escapeHtml(countryCode)}')">Refresh</button>
    </div>
    <div class="exposure-map-detail-list">
      ${counterparties.length ? counterparties.map(cp => `
        <button class="dashboard-list-item" onclick="showExposureDetail(${cp.counterparty_id})">
          <div class="dashboard-list-main">
            <div class="dashboard-list-title">${escapeHtml(cp.legal_name || "Unknown")}</div>
            <div class="dashboard-list-meta">${moneyShort(cp.net_exposure)} net • ${moneyShort(cp.gross_exposure)} gross</div>
          </div>
        </button>`).join("")
        : `<div class="empty-state"><h4>No counterparties</h4><p>No country-level counterparties are currently available.</p></div>`}
    </div>`;
}

function buildGeoMapHostHtml(containerId, loadingLabel) {
  return `
    <div class="world-map-card">
      <div id="${containerId}" class="world-plot-host"></div>
      ${exposureScreenState.plotlyReady
        ? ""
        : `<div class="world-map-loading">
            <div class="spinner"></div>
            <span>${escapeHtml(loadingLabel || "Loading world map...")}</span>
          </div>`}
    </div>`;
}

function showExposureCountryDetail(countryCode) {
  if (!countryCode) return;
  exposureScreenState.selectedCountryCode = countryCode;
  renderActiveExposureTab();
  fetchCountryDetail(countryCode);
}

function syncCountryDetailPanel() {
  const panel = document.getElementById("country-detail-panel");
  if (!panel || (exposureScreenState.activeTab !== "concentration" && exposureScreenState.viewMode !== "long")) return;

  const selectedCountryCode = getSelectedCountryCode(window._exposureScreenData?.overview?.by_country || []);
  panel.innerHTML = buildCountryDetailPanelHtml(selectedCountryCode);

  const legendRows = document.querySelectorAll(".exposure-legend-button");
  legendRows.forEach(row => {
    const isActive = row.getAttribute("onclick")?.includes(`'${selectedCountryCode}'`);
    row.classList.toggle("active", Boolean(isActive));
  });
}

function buildCountryDetailPanelHtml(countryCode) {
  if (!countryCode) {
    return `<div class="empty-state"><h4>Select a country</h4><p>Click a marker on the map to review exposure detail.</p></div>`;
  }

  const detail = exposureScreenState.countryDetailCache[countryCode];
  const summaryRows = getExposureRowsForCountry(countryCode).map(item => ({
    counterparty_id: item.counterparty_id,
    legal_name: item.legal_name,
    short_name: item.short_name,
    gross_exposure: item.total_gross_exposure,
    net_exposure: item.total_net_exposure,
  }));

  if (!detail) {
    fetchCountryDetail(countryCode);
  }

  if (detail?.error && !summaryRows.length) {
    return `<div class="empty-state"><h4>${escapeHtml(countryCode)} unavailable</h4><p>${escapeHtml(detail.error)}</p></div>`;
  }

  const mergedCounterparties = new Map(summaryRows.map(row => [row.counterparty_id, row]));
  (detail?.counterparties || []).forEach(cp => {
    mergedCounterparties.set(cp.counterparty_id, {
      ...mergedCounterparties.get(cp.counterparty_id),
      ...cp,
    });
  });
  const counterparties = Array.from(mergedCounterparties.values())
    .sort((a, b) => Number(b.net_exposure || 0) - Number(a.net_exposure || 0));
  const totalNetExposure = detail?.total_net_exposure != null
    ? detail.total_net_exposure
    : counterparties.reduce((sum, item) => sum + Number(item.net_exposure || 0), 0);

  return `
    <div class="exposure-map-detail-head">
      <div>
        <h4>${escapeHtml(detail?.country || countryCode)}</h4>
        <div class="dashboard-widget-subtitle">Net exposure ${moneyShort(totalNetExposure || 0)} • ${counterparties.length} company${counterparties.length === 1 ? "" : "ies"}</div>
      </div>
      <div class="exposure-inline-actions">
        <button class="btn btn-sm btn-secondary" onclick="fetchCountryDetail('${escapeHtml(countryCode)}')">Refresh</button>
        <button class="btn btn-sm btn-ghost" onclick="clearExposureCountrySelection()">Clear</button>
      </div>
    </div>
    <div class="exposure-map-detail-list">
      ${counterparties.length ? counterparties.map(cp => `
        <button class="dashboard-list-item" onclick="showExposureDetail(${cp.counterparty_id})">
          <div class="dashboard-list-main">
            <div class="dashboard-list-title">${escapeHtml(cp.legal_name || "Unknown")}</div>
            <div class="dashboard-list-meta">${moneyShort(cp.net_exposure)} net • ${moneyShort(cp.gross_exposure)} gross</div>
          </div>
        </button>`).join("")
        : `<div class="empty-state"><h4>No counterparties</h4><p>No country-level counterparties are currently available.</p></div>`}
    </div>`;
}

function showExposureCountryDetail(countryCode) {
  if (!countryCode) return;
  exposureScreenState.selectedCountryCode = String(countryCode || "").toUpperCase();
  exposureScreenState.selectedCounterpartyId = null;
  renderActiveExposureTab();
  fetchCountryDetail(exposureScreenState.selectedCountryCode);
}

function syncCountryDetailPanel() {
  const panel = document.getElementById("country-detail-panel");
  if (!panel || exposureScreenState.activeTab !== "concentration") return;

  const selectedCountryCode = getSelectedCountryCode(getExposureCountryRows(window._exposureScreenData));
  panel.innerHTML = buildCountryDetailPanelHtml(selectedCountryCode);

  const legendRows = document.querySelectorAll(".exposure-legend-button");
  legendRows.forEach(row => {
    const isActive = row.getAttribute("onclick")?.includes(`'${selectedCountryCode}'`);
    row.classList.toggle("active", Boolean(isActive));
  });
}

function clearExposureCountrySelection() {
  exposureScreenState.selectedCountryCode = "";
  exposureScreenState.selectedCounterpartyId = null;
  renderActiveExposureTab();
}

function buildCountryDetailPanelHtml(countryCode) {
  if (!countryCode) {
    return `<div class="empty-state"><h4>Select a country</h4><p>Click a marker on the map to review exposure detail.</p></div>`;
  }

  const detail = exposureScreenState.countryDetailCache[countryCode];
  const summaryRows = getExposureRowsForCountry(countryCode).map(item => ({
    counterparty_id: item.counterparty_id,
    legal_name: item.legal_name,
    short_name: item.short_name,
    gross_exposure: item.total_gross_exposure,
    net_exposure: item.total_net_exposure,
  }));

  if (!detail) {
    fetchCountryDetail(countryCode);
  }

  if (detail?.error && !summaryRows.length) {
    return `<div class="empty-state"><h4>${escapeHtml(countryCode)} unavailable</h4><p>${escapeHtml(detail.error)}</p></div>`;
  }

  const mergedCounterparties = new Map(summaryRows.map(row => [row.counterparty_id, row]));
  (detail?.counterparties || []).forEach(cp => {
    mergedCounterparties.set(cp.counterparty_id, {
      ...mergedCounterparties.get(cp.counterparty_id),
      ...cp,
    });
  });

  const counterparties = Array.from(mergedCounterparties.values())
    .sort((a, b) => Number(b.net_exposure || 0) - Number(a.net_exposure || 0));
  const totalNetExposure = detail?.total_net_exposure != null
    ? detail.total_net_exposure
    : counterparties.reduce((sum, item) => sum + Number(item.net_exposure || 0), 0);

  return `
    <div class="exposure-map-detail-head">
      <div>
        <h4>${escapeHtml(detail?.country || countryCode)}</h4>
        <div class="dashboard-widget-subtitle">Net exposure ${moneyShort(totalNetExposure || 0)} | ${counterparties.length} ${counterparties.length === 1 ? "company" : "companies"}</div>
      </div>
      <div class="exposure-inline-actions">
        <button class="btn btn-sm btn-secondary" onclick="fetchCountryDetail('${escapeHtml(countryCode)}')">Refresh</button>
        <button class="btn btn-sm btn-ghost" onclick="clearExposureCountrySelection()">Clear</button>
      </div>
    </div>
    <div class="exposure-map-detail-list">
      ${counterparties.length ? counterparties.map(cp => `
        <button class="dashboard-list-item" onclick="showExposureDetail(${cp.counterparty_id})">
          <div class="dashboard-list-main">
            <div class="dashboard-list-title">${escapeHtml(cp.legal_name || "Unknown")}</div>
            <div class="dashboard-list-meta">${moneyShort(cp.net_exposure)} net | ${moneyShort(cp.gross_exposure)} gross</div>
          </div>
        </button>`).join("")
        : `<div class="empty-state"><h4>No counterparties</h4><p>No country-level counterparties are currently available.</p></div>`}
    </div>`;
}

function syncCountryDetailPanel() {
  const panel = document.getElementById("country-detail-panel");
  if (!panel || (exposureScreenState.activeTab !== "concentration" && exposureScreenState.viewMode !== "long")) return;

  const selectedCountryCode = getSelectedCountryCode(getExposureCountryRows(window._exposureScreenData));
  panel.innerHTML = buildCountryDetailPanelHtml(selectedCountryCode);

  const legendRows = document.querySelectorAll(".exposure-legend-button");
  legendRows.forEach(row => {
    const isActive = row.getAttribute("onclick")?.includes(`'${selectedCountryCode}'`);
    row.classList.toggle("active", Boolean(isActive));
  });
}

function buildCounterpartiesTabHtml() {
  const organizations = window._exposureScreenData?.organizations || [];
  const treeReady = exposureScreenState.organizationsLoaded && organizations.length;
  const treeNode = treeReady
    ? findOrganizationNodeByKey(organizations, exposureScreenState.selectedCounterpartyNodeKey || organizationExposureState.selectedNodeKey) || organizations[0]
    : null;

  if (treeNode && !exposureScreenState.selectedCounterpartyNodeKey) {
    exposureScreenState.selectedCounterpartyNodeKey = treeNode.node_key;
  }

  return `
    <section class="counterparty-workbench">
      <aside class="card counterparty-tree-card">
        <div class="card-header">
          <div>
            <h3>Exposure Tree</h3>
            <div class="dashboard-widget-subtitle">Browse group and subsidiary structure before drilling into rows</div>
          </div>
        </div>
        <div class="card-body counterparty-tree-body">
          ${treeReady
            ? `<div class="org-tree-scroll counterparty-tree-scroll">
                ${organizations.map(node => buildCounterpartyTreeHtml(node, 0)).join("")}
              </div>`
            : `<div class="empty-state">
                <h4>${exposureScreenState.organizationsLoading ? "Loading hierarchy" : "Hierarchy unavailable"}</h4>
                <p>${exposureScreenState.organizationsLoading ? "Organization structure is loading in the background." : escapeHtml(exposureScreenState.organizationsError || "The counterparty tree will appear here once organization data is available.")}</p>
                <button class="btn btn-sm btn-secondary" onclick="loadOrganizationExposureData(true)">Retry hierarchy</button>
              </div>`}
        </div>
      </aside>

      <section class="card">
        <div class="card-header exposure-table-header">
          <div>
            <h3>Counterparty Exposure Detail</h3>
            <div class="dashboard-widget-subtitle">${treeNode ? `Showing rows under ${escapeHtml(treeNode.label || "selected node")}` : "Search, compare, and open a detailed tenor breakdown"}</div>
          </div>
          <div class="exposure-table-tools">
            <input
              id="exposure-search"
              class="form-control exposure-search"
              placeholder="Search counterparty"
              oninput="exposureFilters.search=this.value;renderExposureTable()">
          </div>
        </div>
        <div class="card-body no-pad">
          <div id="exposure-table-body"></div>
        </div>
      </section>
    </section>`;
}

function buildExposureSubtitle(exposures, topExposure) {
  if (!exposures.length) return "No exposure rows are currently available.";
  return `${topExposure ? truncate(topExposure.legal_name, 32) : "The leading name"} is the largest net exposure in the portfolio, followed by ${Math.max(exposures.length - 1, 0)} other active names.`;
}

function buildAttentionItems(data) {
  const { overview, exposures, topExposure, topThreeShare, topCountry, topCountryShare } = data;
  const items = [];

  if (topExposure) {
    items.push({
      tone: numberTone(topExposure.pct_of_total, 25, 16),
      label: "Largest counterparty",
      value: `${Number(topExposure.pct_of_total || 0).toFixed(1)}%`,
      note: `${truncate(topExposure.legal_name, 28)} is the largest single-name exposure.`,
    });
  }

  items.push({
    tone: numberTone(topThreeShare, 55, 40),
    label: "Top 3 concentration",
    value: `${topThreeShare.toFixed(1)}%`,
    note: "Shows how much of total net sits in the three biggest names.",
  });

  if (topCountry) {
    items.push({
      tone: numberTone(topCountryShare, 40, 28),
      label: "Top country weight",
      value: `${topCountryShare.toFixed(1)}%`,
      note: `${topCountry.country || "Unknown"} carries the highest country-level net exposure.`,
    });
  }

  if (overview.avg_utilisation != null) {
    items.push({
      tone: numberTone(overview.avg_utilisation, 80, 65),
      label: "Average utilisation",
      value: fmtPct(overview.avg_utilisation),
      note: "Useful for spotting whether the portfolio is running tight to facility levels.",
    });
  }

  if (!exposures.length) {
    return [{
      tone: "positive",
      label: "Portfolio status",
      value: "No active rows",
      note: "The exposure feed has not produced active counterparty rows yet.",
    }];
  }

  return items.slice(0, 4);
}

function buildAttentionCard(item) {
  return `
    <article class="exposure-attention-card exposure-attention-${escapeHtml(item.tone || "positive")}">
      <div class="exposure-attention-label">${escapeHtml(item.label || "")}</div>
      <div class="exposure-attention-value">${escapeHtml(item.value || "-")}</div>
      <p>${escapeHtml(item.note || "")}</p>
    </article>`;
}

function numberTone(value, negativeThreshold, warningThreshold) {
  const amount = Number(value || 0);
  if (amount >= negativeThreshold) return "negative";
  if (amount >= warningThreshold) return "warning";
  return "positive";
}

function buildExposureNarrativeHtml() {
  if (exposureScreenState.narrativeLoading && !exposureScreenState.narrativeText) {
    return `<span class="text-muted">Generating an AI summary from the current exposure picture...</span>`;
  }
  if (exposureScreenState.narrativeError) {
    return `<span class="text-muted">AI summary unavailable: ${escapeHtml(exposureScreenState.narrativeError)}</span>`;
  }
  if (exposureScreenState.narrativeText) {
    return escapeHtml(exposureScreenState.narrativeText);
  }
  return `<span class="text-muted">Open the screen to generate a live AI summary of the current book.</span>`;
}

function setExposureTab(tabKey) {
  if (exposureScreenState.viewMode === "long") {
    exposureScreenState.activeTab = tabKey;
    scrollExposureSectionIntoView(tabKey);
    if (tabKey === "organizations" || tabKey === "counterparties") {
      loadOrganizationExposureData();
    }
    return;
  }
  if (exposureScreenState.activeTab === tabKey) return;
  exposureScreenState.activeTab = tabKey;
  renderExposureWorkspace();
  if (tabKey === "organizations" || tabKey === "counterparties") {
    loadOrganizationExposureData();
  }
}

function scrollExposureSectionIntoView(tabKey) {
  const sectionMap = {
    overview: "exposure-section-overview",
    concentration: "exposure-section-concentration",
    organizations: "exposure-section-organizations",
    counterparties: "exposure-section-counterparties",
  };
  const target = document.getElementById(sectionMap[tabKey] || "");
  if (target) {
    target.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

async function loadOrganizationExposureData(force = false) {
  const data = window._exposureScreenData;
  if (!data) return exposureScreenState.organizationPromise;
  const hasExistingOrganizations = Boolean((data.organizations || []).length);
  if (force) {
    exposureScreenState.organizationPromise = null;
    if (!hasExistingOrganizations) {
      exposureScreenState.organizationsLoaded = false;
    }
  }
  if (!force && exposureScreenState.organizationsLoaded) return exposureScreenState.organizationPromise;
  if (!force && exposureScreenState.organizationPromise) return exposureScreenState.organizationPromise;

  exposureScreenState.organizationsLoading = true;
  exposureScreenState.organizationsError = "";
  refreshVisibleExposureSurface();

  exposureScreenState.organizationPromise = (async () => {
    try {
      const response = await fetchOrganizationExposureData();
      data.organizations = response.organizations || [];
      exposureScreenState.organizationsLoaded = true;
    } catch (error) {
      if (!hasExistingOrganizations) {
        exposureScreenState.organizationsError = normaliseErrorMessage(error, "Organization view could not be loaded.");
      } else {
        showToast(normaliseErrorMessage(error, "Organization view could not be refreshed."), "error");
      }
    } finally {
      exposureScreenState.organizationsLoading = false;
      refreshVisibleExposureSurface();
    }
  })();

  return exposureScreenState.organizationPromise;
}

async function fetchOrganizationExposureData() {
  try {
    return await api("GET", "/exposures/organization-tree");
  } catch (primaryError) {
    try {
      return await api("GET", "/exposures/organization-view");
    } catch (_) {
      throw primaryError;
    }
  }
}

function normaliseErrorMessage(error, fallback) {
  if (!error) return fallback;
  if (typeof error === "string") return error;
  if (error.message) return error.message;
  if (error.detail) return error.detail;
  try {
    const serialised = JSON.stringify(error);
    return serialised === "{}" ? fallback : serialised;
  } catch (_) {
    return fallback;
  }
}

async function ensureExposureNarrative(force = false) {
  if (exposureScreenState.narrativeLoading) return;
  if (!force && exposureScreenState.narrativeRequested && exposureScreenState.narrativeText) return;

  exposureScreenState.narrativeRequested = true;
  exposureScreenState.narrativeLoading = true;
  exposureScreenState.narrativeError = "";
  if (force) {
    exposureScreenState.narrativeText = "";
  }
  syncExposureNarrativeDom();

  try {
    let buffer = "";
    await streamAI("/ai-assist/exposure-narrative", {}, chunk => {
      buffer += chunk;
      exposureScreenState.narrativeText = buffer;
      syncExposureNarrativeDom();
    });
  } catch (error) {
    exposureScreenState.narrativeError = error.message || "The summary could not be generated.";
    syncExposureNarrativeDom();
  } finally {
    exposureScreenState.narrativeLoading = false;
    syncExposureNarrativeDom();
  }
}

function refreshExposureNarrative() {
  ensureExposureNarrative(true);
}

function syncExposureNarrativeDom() {
  const text = document.getElementById("exp-ai-summary-text");
  if (text) {
    text.innerHTML = buildExposureNarrativeHtml();
  }
}

function syncExposureAttentionDom() {
  const host = document.querySelector(".exposure-attention-list");
  const items = window._exposureScreenData?.attentionItems || [];
  if (host) {
    host.innerHTML = items.map(buildAttentionCard).join("");
  }
}

function buildExposureHighlight(label, value, note) {
  return `
    <div class="exposure-highlight-card">
      <span>${label}</span>
      <strong>${value}</strong>
      <small>${note}</small>
    </div>`;
}

function buildSignalPill(label, value) {
  return `
    <div class="dashboard-signal-pill">
      <span>${label}</span>
      <strong>${value}</strong>
    </div>`;
}

function buildExposureMetric(label, value, note) {
  return `
    <div class="card dashboard-metric-card">
      <div class="dashboard-metric-label">${label}</div>
      <div class="exposure-metric-value">${value}</div>
      <div class="dashboard-metric-note">${note}</div>
    </div>`;
}

function buildPostureRow(label, value, note) {
  return `
    <div class="exposure-posture-row">
      <div>
        <div class="exposure-posture-label">${label}</div>
        <div class="exposure-posture-note">${note}</div>
      </div>
      <strong>${value}</strong>
    </div>`;
}

function exposureShareTone(pct) {
  if (Number(pct || 0) >= 20) return "tone-negative";
  if (Number(pct || 0) >= 12) return "tone-warning";
  return "tone-positive";
}

function renderOverviewCharts() {
  const data = window._exposureScreenData;
  if (!data) return;

  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};
  const top = data.exposures.slice(0, 6);
  const barCtx = document.getElementById("exposure-bar-chart");
  if (!barCtx || !top.length) return;

  exposureChart = new Chart(barCtx, {
    type: "bar",
    data: {
      labels: top.map(item => truncate(item.short_name || item.legal_name || "Unknown", 18)),
      datasets: [
        {
          label: "Gross",
          data: top.map(item => Number(item.total_gross_exposure || 0)),
          backgroundColor: "rgba(34, 197, 94, 0.76)",
          borderRadius: 10,
        },
        {
          label: "Net",
          data: top.map(item => Number(item.total_net_exposure || 0)),
          backgroundColor: "rgba(6, 182, 212, 0.86)",
          borderRadius: 10,
        },
      ],
    },
    options: exposureChartOptions({
      plugins: {
        legend: { labels: { color: colors.textPrimary || "#0f172a" } },
      },
      scales: {
        x: {
          ticks: { color: colors.textSecondary || "#64748b" },
          grid: { display: false },
        },
        y: {
          ticks: { color: colors.textSecondary || "#64748b", callback: value => `$${(value / 1e6).toFixed(0)}M` },
          grid: { color: colors.border || "#c9d6e5" },
        },
      },
    }),
  });
}

function renderConcentrationCharts() {
  const data = window._exposureScreenData;
  if (!data) return;

  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};
  const countries = data.overview.by_country || [];
  const topNames = data.exposures.slice(0, 8);

  const doughnutCtx = document.getElementById("country-doughnut-chart");
  if (doughnutCtx && countries.length) {
    countryChart = new Chart(doughnutCtx, {
      type: "doughnut",
      data: {
        labels: countries.map(item => item.country || "Unknown"),
        datasets: [{
          data: countries.map(item => Number(item.net_exposure || 0)),
          backgroundColor: [
            colors.chart1 || "#06b6d4",
            colors.chart2 || "#22c55e",
            colors.chart3 || "#f97316",
            colors.chart4 || "#8b5cf6",
            colors.chart5 || "#f43f5e",
            colors.chart6 || "#fbbf24",
          ],
          borderColor: colors.bgSecondary || "#e8eef6",
          borderWidth: 2,
        }],
      },
      options: exposureChartOptions({
        cutout: "58%",
        plugins: {
          legend: { display: false },
        },
      }),
    });
  }

  const concentrationCtx = document.getElementById("concentration-line-chart");
  if (concentrationCtx && topNames.length) {
    let running = 0;
    const cumulative = topNames.map(item => {
      running += Number(item.pct_of_total || 0);
      return Math.min(running, 100);
    });

    concentrationChart = new Chart(concentrationCtx, {
      type: "line",
      data: {
        labels: topNames.map((_, index) => `Top ${index + 1}`),
        datasets: [{
          label: "Cumulative share",
          data: cumulative,
          fill: true,
          borderColor: colors.chart1 || "#06b6d4",
          backgroundColor: "rgba(6, 182, 212, 0.15)",
          tension: 0.28,
          pointRadius: 4,
          pointBackgroundColor: colors.chart2 || "#22c55e",
        }],
      },
      options: exposureChartOptions({
        plugins: {
          legend: { display: false },
        },
        scales: {
          x: {
            ticks: { color: colors.textSecondary || "#64748b" },
            grid: { display: false },
          },
          y: {
            min: 0,
            max: 100,
            ticks: { color: colors.textSecondary || "#64748b", callback: value => `${value}%` },
            grid: { color: colors.border || "#c9d6e5" },
          },
        },
      }),
    });
  }

  const shareCtx = document.getElementById("share-bar-chart");
  if (shareCtx && topNames.length) {
    shareChart = new Chart(shareCtx, {
      type: "bar",
      data: {
        labels: topNames.map(item => truncate(item.short_name || item.legal_name || "Unknown", 18)),
        datasets: [{
          label: "Share of net",
          data: topNames.map(item => Number(item.pct_of_total || 0)),
          backgroundColor: topNames.map(item => {
            const share = Number(item.pct_of_total || 0);
            if (share >= 20) return "rgba(244, 63, 94, 0.85)";
            if (share >= 12) return "rgba(249, 115, 22, 0.82)";
            return "rgba(34, 197, 94, 0.82)";
          }),
          borderRadius: 10,
        }],
      },
      options: exposureChartOptions({
        indexAxis: "y",
        plugins: {
          legend: { display: false },
        },
        scales: {
          x: {
            ticks: { color: colors.textSecondary || "#64748b", callback: value => `${value}%` },
            grid: { color: colors.border || "#c9d6e5" },
          },
          y: {
            ticks: { color: colors.textSecondary || "#64748b" },
            grid: { display: false },
          },
        },
      }),
    });
  }
}

function renderConcentrationCharts() {
  const data = window._exposureScreenData;
  if (!data) return;

  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};
  const countries = getExposureCountryRows(data);
  const selectedCountryCode = getSelectedCountryCode(countries);
  const selectedRows = getSelectedExposureRows(data).slice(0, 8);
  const selectionRows = selectedRows.length ? selectedRows : (data.exposures || []).slice(0, 8);

  const doughnutCtx = document.getElementById("country-doughnut-chart");
  if (doughnutCtx && countries.length) {
    countryChart = new Chart(doughnutCtx, {
      type: "doughnut",
      data: {
        labels: countries.map(item => item.country || "Unknown"),
        datasets: [{
          data: countries.map(item => Number(item.net_exposure || 0)),
          backgroundColor: countries.map((item, index) => {
            const palette = [
              colors.chart1 || "#06b6d4",
              colors.chart2 || "#22c55e",
              colors.chart3 || "#f97316",
              colors.chart4 || "#8b5cf6",
              colors.chart5 || "#f43f5e",
              colors.chart6 || "#fbbf24",
            ];
            return item.country === selectedCountryCode
              ? "rgba(34, 197, 94, 0.92)"
              : palette[index % palette.length];
          }),
          borderColor: colors.bgSecondary || "#e8eef6",
          borderWidth: 2,
        }],
      },
      options: exposureChartOptions({
        cutout: "58%",
        plugins: { legend: { display: false } },
        onClick: (_, elements) => {
          const index = elements?.[0]?.index;
          const country = countries[index]?.country;
          if (country) showExposureCountryDetail(country);
        },
      }),
    });
  }

  const concentrationCtx = document.getElementById("concentration-line-chart");
  if (concentrationCtx && selectionRows.length) {
    let running = 0;
    const totalNet = selectionRows.reduce((sum, item) => sum + Number(item.total_net_exposure || 0), 0) || 1;
    const cumulative = selectionRows.map(item => {
      running += Number(item.total_net_exposure || 0);
      return Math.min((running / totalNet) * 100, 100);
    });

    concentrationChart = new Chart(concentrationCtx, {
      type: "line",
      data: {
        labels: selectionRows.map((item, index) => {
          const label = truncate(item.short_name || item.legal_name || `Top ${index + 1}`, 16);
          return index === 0 ? label : `${index + 1}`;
        }),
        datasets: [{
          label: "Cumulative share",
          data: cumulative,
          fill: true,
          borderColor: colors.chart1 || "#06b6d4",
          backgroundColor: "rgba(6, 182, 212, 0.15)",
          tension: 0.28,
          pointRadius: 4,
          pointBackgroundColor: selectionRows.map(item => exposureCountryOf(item) === selectedCountryCode ? "#22c55e" : (colors.chart2 || "#22c55e")),
        }],
      },
      options: exposureChartOptions({
        plugins: { legend: { display: false } },
        onClick: (_, elements) => {
          const index = elements?.[0]?.index;
          const row = selectionRows[index];
          if (row) focusExposureRowCountry(row);
        },
        scales: {
          x: {
            ticks: { color: colors.textSecondary || "#64748b" },
            grid: { display: false },
          },
          y: {
            min: 0,
            max: 100,
            ticks: { color: colors.textSecondary || "#64748b", callback: value => `${value}%` },
            grid: { color: colors.border || "#c9d6e5" },
          },
        },
      }),
    });
  }

  const shareCtx = document.getElementById("share-bar-chart");
  if (shareCtx && selectionRows.length) {
    const selectionTotalNet = selectionRows.reduce((sum, item) => sum + Number(item.total_net_exposure || 0), 0) || 1;
    shareChart = new Chart(shareCtx, {
      type: "bar",
      data: {
        labels: selectionRows.map(item => truncate(item.short_name || item.legal_name || "Unknown", 20)),
        datasets: [{
          label: "Share of net",
          data: selectionRows.map(item => roundNumber((Number(item.total_net_exposure || 0) / selectionTotalNet) * 100)),
          backgroundColor: selectionRows.map(item => exposureCountryOf(item) === selectedCountryCode
            ? "rgba(34, 197, 94, 0.86)"
            : "rgba(6, 182, 212, 0.82)"),
          borderRadius: 10,
        }],
      },
      options: exposureChartOptions({
        indexAxis: "y",
        plugins: { legend: { display: false } },
        onClick: (_, elements) => {
          const index = elements?.[0]?.index;
          const row = selectionRows[index];
          if (row) focusExposureRowCountry(row);
        },
        scales: {
          x: {
            ticks: { color: colors.textSecondary || "#64748b", callback: value => `${value}%` },
            grid: { color: colors.border || "#c9d6e5" },
          },
          y: {
            ticks: { color: colors.textSecondary || "#64748b" },
            grid: { display: false },
          },
        },
      }),
    });
  }
}

function exposureCountryOf(item) {
  return String(item?.country_risk || item?.country_domicile || item?.country_ppob || "").toUpperCase();
}

function focusExposureRowCountry(row) {
  const countryCode = exposureCountryOf(row);
  if (!countryCode) return;
  showExposureCountryDetail(countryCode);
}

function exposureChartOptions(extra = {}) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    ...extra,
  };
}

function buildExposureProductMonthTableHtml(data) {
  const rows = data?.productMonthExposure || [];
  const query = (exposureFilters.productMonthSearch || "").trim().toLowerCase();
  const filteredRows = rows.filter(row => {
    if (!query) return true;
    return [
      row.product,
      row.contractMonth,
      row.currency,
    ].some(value => String(value || "").toLowerCase().includes(query));
  });

  if (exposureScreenState.productMonthLoading && !rows.length) {
    return `
      <div class="dashboard-loading exposure-inline-loading">
        <div class="spinner"></div>
        <div>
          <h3>Loading grouped exposure</h3>
          <p>Aggregating product and contract-month buckets.</p>
        </div>
      </div>`;
  }

  if (exposureScreenState.productMonthError && !rows.length) {
    return `
      <div class="empty-state exposure-inline-empty">
        <h4>Grouped exposure unavailable</h4>
        <p>${escapeHtml(exposureScreenState.productMonthError)}</p>
        <button class="btn btn-sm btn-secondary" onclick="loadExposureProductMonthData(true)">Retry grouped exposure</button>
      </div>`;
  }

  if (!rows.length) {
    return `
      <div class="empty-state exposure-inline-empty">
        <h4>No grouped exposure rows</h4>
        <p>The product and contract-month surface will appear here once the new aggregation endpoint returns data.</p>
      </div>`;
  }

  if (!filteredRows.length) {
    return `
      <div class="empty-state exposure-inline-empty">
        <h4>No matching buckets</h4>
        <p>Try a broader product or contract-month search.</p>
      </div>`;
  }

  const totalNetExposure = filteredRows.reduce((sum, row) => sum + Number(row.totalNetExposure || 0), 0);

  return `
    <div class="exposure-inline-note">
      <span>${filteredRows.length} grouped bucket${filteredRows.length === 1 ? "" : "s"} shown</span>
      <strong>${moneyShort(totalNetExposure)} total net</strong>
    </div>
    <table class="data-table exposure-data-table">
      <thead>
        <tr>
          <th>Product</th>
          <th>Contract Month</th>
          <th>Trades</th>
          <th>Gross MTM</th>
          <th>Net MTM</th>
          <th>Total Gross</th>
          <th>Total Net</th>
          <th>Share of View</th>
        </tr>
      </thead>
      <tbody>
        ${filteredRows.map(row => {
          const share = totalNetExposure ? (Number(row.totalNetExposure || 0) / totalNetExposure) * 100 : 0;
          return `
            <tr>
              <td>
                <strong>${escapeHtml(row.product || "-")}</strong>
                <br><small class="text-muted">${escapeHtml(row.currency || "USD")}</small>
              </td>
              <td>${escapeHtml(row.contractMonth || "-")}</td>
              <td>${Number(row.tradeCount || 0).toLocaleString()}</td>
              <td>${fmtCurrency(row.grossMtm || 0, row.currency || "USD")}</td>
              <td>${fmtCurrency(row.netMtm || 0, row.currency || "USD")}</td>
              <td>${fmtCurrency(row.totalGrossExposure || 0, row.currency || "USD")}</td>
              <td><strong>${fmtCurrency(row.totalNetExposure || 0, row.currency || "USD")}</strong></td>
              <td><span class="dashboard-score ${exposureShareTone(share)}">${share.toFixed(1)}%</span></td>
            </tr>`;
        }).join("")}
      </tbody>
    </table>`;
}

function renderExposureProductMonthTable() {
  const host = document.getElementById("exposure-product-month-body");
  const data = window._exposureScreenData;
  if (!host || !data) return;
  host.innerHTML = buildExposureProductMonthTableHtml(data);
}

function buildExposureTableHtml(rows, options = {}) {
  const emptyMessage = options.emptyMessage || "No matching counterparties.";
  if (!rows.length) {
    return `<div class="empty-state"><h4>${emptyMessage}</h4><p>Try a broader search term.</p></div>`;
  }

  return `
    <table class="data-table exposure-data-table">
      <thead>
        <tr>
          <th>Counterparty</th>
          <th>Gross MTM</th>
          <th>Net MTM</th>
          <th>Total Gross</th>
          <th>Total Net</th>
          <th>Share of Net</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        ${rows.map(item => `
          <tr class="clickable" onclick="showExposureDetail(${item.counterparty_id})">
            <td>
              <strong>${escapeHtml(item.legal_name)}</strong>
              ${item.short_name ? `<br><small class="text-muted">${escapeHtml(item.short_name)}</small>` : ""}
            </td>
            <td>${fmtCurrency(item.gross_mtm)}</td>
            <td>${fmtCurrency(item.net_mtm)}</td>
            <td>${fmtCurrency(item.total_gross_exposure)}</td>
            <td><strong>${fmtCurrency(item.total_net_exposure)}</strong></td>
            <td><span class="dashboard-score ${exposureShareTone(item.pct_of_total)}">${Number(item.pct_of_total || 0).toFixed(1)}%</span></td>
            <td class="exposure-row-actions">
              <button class="btn btn-sm btn-ghost" onclick="event.stopPropagation();showExposureDetail(${item.counterparty_id})">Detail</button>
              <button class="btn btn-sm btn-secondary" onclick="event.stopPropagation();getExpAI(${item.counterparty_id}, this)">AI</button>
            </td>
          </tr>`).join("")}
      </tbody>
    </table>`;
}

function renderExposureTable() {
  const data = window._exposureScreenData;
  const container = document.getElementById("exposure-table-body");
  if (!data || !container) return;

  const query = (exposureFilters.search || "").trim().toLowerCase();
  const allowedIds = getCounterpartyFilterIds();
  const rows = data.exposures.filter(item => {
    const matchesQuery = !query
      || String(item.legal_name || "").toLowerCase().includes(query)
      || String(item.short_name || "").toLowerCase().includes(query);
    const matchesTree = !allowedIds || allowedIds.has(item.counterparty_id);
    return matchesQuery && matchesTree;
  });

  container.innerHTML = buildExposureTableHtml(rows, { emptyMessage: "No matching counterparties" });
}

function getCounterpartyFilterIds() {
  const organizations = window._exposureScreenData?.organizations || [];
  const selectedNode = findOrganizationNodeByKey(organizations, exposureScreenState.selectedCounterpartyNodeKey);
  if (!selectedNode) return null;

  const ids = new Set();
  collectCounterpartyIdsFromNode(selectedNode, ids);
  return ids.size ? ids : null;
}

function collectCounterpartyIdsFromNode(node, targetSet) {
  if (!node) return;
  if (node.counterparty?.counterparty_id) {
    targetSet.add(node.counterparty.counterparty_id);
  }
  (node.children || []).forEach(child => collectCounterpartyIdsFromNode(child, targetSet));
}

function buildCounterpartyTreeHtml(node, depth) {
  const hasChildren = (node.children || []).length > 0;
  const expanded = organizationExposureState.expandedKeys.has(node.node_key);
  const selected = node.node_key === exposureScreenState.selectedCounterpartyNodeKey;
  const childrenHtml = hasChildren && expanded
    ? (node.children || []).map(child => buildCounterpartyTreeHtml(child, depth + 1)).join("")
    : "";

  return `
    <div class="org-tree-node ${selected ? "org-tree-node-active" : ""}">
      <div class="org-tree-row" style="padding-left:${depth * 18}px">
        ${hasChildren
          ? `<button class="org-tree-toggle" onclick="event.stopPropagation();toggleCounterpartyTreeNode('${escapeHtml(node.node_key)}')" aria-label="Toggle children">${expanded ? "v" : ">"}</button>`
          : `<span class="org-tree-toggle-spacer"></span>`}
        <button class="org-tree-button" onclick="selectCounterpartyTreeNode('${escapeHtml(node.node_key)}')">
          <div class="org-tree-copy">
            <div class="org-tree-title-row">
              <strong>${escapeHtml(node.label || "Node")}</strong>
              <span class="dashboard-score ${organizationToneClass(node.risk_band)}">${moneyShort(node.rolled_up_net_exposure || 0)}</span>
            </div>
            <div class="org-tree-meta-row">
              <span>${node.node_type === "group" ? "Group" : "Entity"}</span>
              <span>${node.child_count || 0} child node${node.child_count === 1 ? "" : "s"}</span>
            </div>
          </div>
        </button>
      </div>
      ${childrenHtml}
    </div>`;
}

function selectCounterpartyTreeNode(nodeKey) {
  exposureScreenState.selectedCounterpartyNodeKey = nodeKey;
  renderActiveExposureTab();
}

function toggleCounterpartyTreeNode(nodeKey) {
  if (organizationExposureState.expandedKeys.has(nodeKey)) {
    organizationExposureState.expandedKeys.delete(nodeKey);
  } else {
    organizationExposureState.expandedKeys.add(nodeKey);
  }
  renderActiveExposureTab();
}

function renderOrganizationUmbrellaSection() {
  const host = document.getElementById("organization-umbrella-section");
  const data = window._exposureScreenData;
  if (!host || !data) return;

  const organizations = data.organizations || [];
  ensureOrganizationExposureState(organizations);
  const selectedNode = findOrganizationNodeByKey(organizations, organizationExposureState.selectedNodeKey)
    || organizations[0]
    || null;

  if (!organizations.length) {
    host.innerHTML = `
      <section class="card org-umbrella-card">
        <div class="card-header org-umbrella-header">
          <div>
            <h3>Organization Umbrella Exposure</h3>
            <div class="dashboard-widget-subtitle">Tree view for parent entities, subsidiaries, and group credit headroom.</div>
          </div>
          <button class="btn btn-primary" onclick="seedOrganizationDemoData()">Load Organization Structure</button>
        </div>
        <div class="card-body">
          <div class="empty-state">
            <h4>No organization exposure trees available</h4>
            <p>Load the Shell organization structure to review group roll-up, umbrella headroom, and drill-down navigation.</p>
          </div>
        </div>
      </section>`;
    return;
  }

  host.innerHTML = `
    <section class="card org-umbrella-card">
      <div class="card-header org-umbrella-header">
        <div>
          <h3>Organization Umbrella Exposure</h3>
          <div class="dashboard-widget-subtitle">Roll up exposure across related legal entities and compare it against the organization umbrella cap.</div>
        </div>
        <div class="org-umbrella-actions">
          <button class="btn btn-secondary" onclick="expandAllOrganizationNodes()">Expand All</button>
          <button class="btn btn-secondary" onclick="collapseOrganizationNodesToRoot()">Collapse</button>
          <button class="btn btn-primary" onclick="seedOrganizationDemoData()">Refresh Organization Structure</button>
        </div>
      </div>
      <div class="card-body org-umbrella-body">
        <div class="org-umbrella-shell">
          <aside class="org-tree-panel">
            <div class="org-tree-meta">
              <span class="docs-meta-pill">${organizations.length} organization${organizations.length === 1 ? "" : "s"}</span>
              <span class="docs-meta-pill docs-meta-pill-accent">Tree + drill-down</span>
            </div>
            <div class="org-tree-scroll">
              ${organizations.map(node => buildOrganizationTreeHtml(node, 0)).join("")}
            </div>
          </aside>
          <section class="org-detail-panel">
            ${selectedNode ? buildOrganizationDetailHtml(selectedNode) : `
              <div class="empty-state">
                <h4>Select an organization node</h4>
                <p>Choose a group or legal entity from the tree to review roll-up exposure, headroom, and child detail.</p>
              </div>`}
          </section>
        </div>
      </div>
    </section>`;

  if (selectedNode) {
    renderOrganizationGeoMap(selectedNode);
  }
}

function flattenOrganizationCounterparties(node) {
  if (!node) return [];
  const current = node.counterparty ? [{
    node_key: node.node_key,
    label: node.label,
    short_name: node.short_name,
    country: node.counterparty.country_risk || node.counterparty.country_domicile || node.country_risk || "",
    own_net_exposure: Number(node.own_net_exposure || 0),
    rolled_up_net_exposure: Number(node.rolled_up_net_exposure || 0),
    counterparty_id: node.counterparty.counterparty_id,
  }] : [];

  return current.concat((node.children || []).flatMap(child => flattenOrganizationCounterparties(child)));
}

function buildOrganizationGeoSummary(node) {
  const entities = flattenOrganizationCounterparties(node).filter(item => item.country);
  const countries = Object.values(entities.reduce((acc, item) => {
    if (!acc[item.country]) {
      acc[item.country] = {
        country: item.country,
        label: item.country,
        net_exposure: 0,
        entities: [],
      };
    }
    acc[item.country].net_exposure += Number(item.own_net_exposure || 0);
    acc[item.country].entities.push(item);
    return acc;
  }, {})).sort((a, b) => b.net_exposure - a.net_exposure);

  return { entities, countries };
}

function getSelectedOrganizationCountryCode(countries = []) {
  const selected = organizationExposureState.selectedCountry;
  if (selected && countries.some(item => item.country === selected)) {
    return selected;
  }
  return countries[0]?.country || "";
}

function buildOrganizationCountryDetailHtml(node, countryCode) {
  const geoSummary = buildOrganizationGeoSummary(node);
  const country = geoSummary.countries.find(item => item.country === countryCode);
  if (!country) {
    return `<div class="empty-state"><h4>Select a country</h4><p>Click a marker to inspect subsidiaries and their exposure.</p></div>`;
  }

  return `
    <div class="exposure-map-detail-head">
      <div>
        <h4>${escapeHtml(country.country)}</h4>
        <div class="dashboard-widget-subtitle">${country.entities.length} subsidiary${country.entities.length === 1 ? "" : "ies"} • ${moneyShort(country.net_exposure)} net</div>
      </div>
    </div>
    <div class="exposure-map-detail-list">
      ${country.entities.map(entity => `
        <div class="dashboard-list-item exposure-map-row" onclick="selectOrganizationNode('${escapeHtml(entity.node_key)}')">
          <div class="dashboard-list-main">
            <div class="dashboard-list-title">${escapeHtml(entity.label || "Entity")}</div>
            <div class="dashboard-list-meta">${moneyShort(entity.own_net_exposure)} own net • ${moneyShort(entity.rolled_up_net_exposure)} rolled-up</div>
          </div>
          <div class="exposure-inline-actions">
            <button class="btn btn-sm btn-secondary" onclick="event.stopPropagation();showExposureDetail(${entity.counterparty_id})">Exposure</button>
          </div>
        </div>`).join("")}
    </div>`;
}

function showOrganizationCountryDetail(countryCode) {
  if (!countryCode) return;
  organizationExposureState.selectedCountry = countryCode;
  renderOrganizationUmbrellaSection();
}

function renderOrganizationGeoMap(node) {
  if (!node) return;
  const geoSummary = buildOrganizationGeoSummary(node);
  const selectedCountryCode = getSelectedOrganizationCountryCode(geoSummary.countries);
  renderExposureGeoMap(geoSummary.countries, {
    containerId: "organization-world-map",
    selectedCountryCode,
    clickHandler: showOrganizationCountryDetail,
    labelMode: "name",
  });
}

async function renderExposureGeoMap(items, options = {}) {
  const container = document.getElementById(options.containerId || "");
  if (!container || !items?.length || !window.Plotly) return;

  const points = items
    .map(item => {
      const code = String(item.country || "").toUpperCase();
      const coords = COUNTRY_COORDS[code];
      if (!coords) return null;
      const value = Number(item.net_exposure ?? item.rolled_up_net_exposure ?? item.total_net_exposure ?? 0);
      return {
        code,
        name: coords.label || code,
        lat: coords.lat,
        lon: coords.lon,
        value,
        label: options.labelMode === "name" ? (item.label || coords.label || code) : code,
        valueLabel: moneyShort(value),
      };
    })
    .filter(Boolean);

  if (!points.length) return;

  const maxValue = Math.max(...points.map(point => Math.abs(point.value || 0)), 1);
  const sizes = points.map(point => 14 + (Math.abs(point.value || 0) / maxValue) * 22);
  const selectedCode = options.selectedCountryCode || "";

  await window.Plotly.react(container, [{
    type: "scattergeo",
    mode: "markers+text",
    lat: points.map(point => point.lat),
    lon: points.map(point => point.lon),
    text: points.map(point => point.label),
    textposition: "top center",
    customdata: points.map(point => [point.code, point.valueLabel]),
    hovertemplate: "%{text}<br>%{customdata[0]}<br>%{customdata[1]} net exposure<extra></extra>",
    marker: {
      size: sizes,
      color: points.map(point => point.code === selectedCode ? "#22c55e" : "#06b6d4"),
      line: { color: "#dce9f8", width: 1.5 },
      opacity: 0.9,
    },
  }], {
    margin: { l: 0, r: 0, t: 0, b: 0 },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    font: { color: "#dbeafe", family: "inherit", size: 11 },
    geo: {
      scope: "world",
      projection: { type: "natural earth" },
      showland: true,
      landcolor: "rgba(92, 113, 146, 0.45)",
      showcountries: true,
      countrycolor: "rgba(201, 214, 229, 0.22)",
      showcoastlines: true,
      coastlinecolor: "rgba(201, 214, 229, 0.18)",
      showocean: true,
      oceancolor: "rgba(13, 23, 42, 0.12)",
      bgcolor: "rgba(0,0,0,0)",
      lataxis: { range: [-60, 85] },
    },
  }, {
    displayModeBar: false,
    responsive: true,
    staticPlot: false,
  });

  if (!container.__mvtPlotlyClickBound) {
    container.on("plotly_click", event => {
      const code = event?.points?.[0]?.customdata?.[0];
      const handler = container.__mvtPlotlyClickHandler;
      if (code && typeof handler === "function") {
        handler(code);
      }
    });
    container.__mvtPlotlyClickBound = true;
  }

  container.__mvtPlotlyClickHandler = options.clickHandler;
}

function ensureOrganizationExposureState(organizations) {
  const current = findOrganizationNodeByKey(organizations, organizationExposureState.selectedNodeKey);
  if (!current && organizations.length) {
    organizationExposureState.selectedNodeKey = organizations[0].node_key;
  }
  if (!organizationExposureState.expandedKeys || !(organizationExposureState.expandedKeys instanceof Set)) {
    organizationExposureState.expandedKeys = new Set();
  }
  if (!organizationExposureState.expandedKeys.size) {
    organizations.forEach(node => collectExpandableNodeKeys(node, organizationExposureState.expandedKeys));
  }
}

function collectExpandableNodeKeys(node, targetSet) {
  if (!node || !(node.children || []).length) return;
  targetSet.add(node.node_key);
  (node.children || []).forEach(child => collectExpandableNodeKeys(child, targetSet));
}

function findOrganizationNodeByKey(nodes, key) {
  for (const node of nodes || []) {
    if (node.node_key === key) return node;
    const childMatch = findOrganizationNodeByKey(node.children || [], key);
    if (childMatch) return childMatch;
  }
  return null;
}

function buildOrganizationTreeHtml(node, depth) {
  const hasChildren = (node.children || []).length > 0;
  const expanded = organizationExposureState.expandedKeys.has(node.node_key);
  const selected = node.node_key === organizationExposureState.selectedNodeKey;
  const exposureValue = moneyShort(node.rolled_up_net_exposure || 0);
  const utilPct = node.utilisation_pct != null ? `${Number(node.utilisation_pct || 0).toFixed(1)}%` : "-";
  const typeLabel = node.node_type === "group" ? "Group" : "Entity";
  const childrenHtml = hasChildren && expanded
    ? (node.children || []).map(child => buildOrganizationTreeHtml(child, depth + 1)).join("")
    : "";

  return `
    <div class="org-tree-node ${selected ? "org-tree-node-active" : ""}">
      <div class="org-tree-row" style="padding-left:${depth * 18}px">
        ${hasChildren
          ? `<button class="org-tree-toggle" onclick="event.stopPropagation();toggleOrganizationNode('${escapeHtml(node.node_key)}')" aria-label="Toggle children">${expanded ? "v" : ">"}</button>`
          : `<span class="org-tree-toggle-spacer"></span>`}
        <button class="org-tree-button" onclick="selectOrganizationNode('${escapeHtml(node.node_key)}')">
          <div class="org-tree-copy">
            <div class="org-tree-title-row">
              <strong>${escapeHtml(node.label || typeLabel)}</strong>
              <span class="dashboard-score ${organizationToneClass(node.risk_band)}">${utilPct}</span>
            </div>
            <div class="org-tree-meta-row">
              <span>${typeLabel}</span>
              <span>${exposureValue} net</span>
              ${node.umbrella_limit_amount ? `<span>${moneyShort(node.umbrella_limit_amount)} cap</span>` : ""}
            </div>
          </div>
        </button>
      </div>
      ${childrenHtml}
    </div>`;
}

function organizationToneClass(riskBand) {
  if (riskBand === "exceeded" || riskBand === "breach") return "tone-negative";
  if (riskBand === "warn") return "tone-warning";
  return "tone-positive";
}

function buildOrganizationDetailHtml(node) {
  const children = node.children || [];
  const limitLines = node.limit_lines || [];
  const headlineNote = buildOrganizationHeadline(node);
  const geoSummary = buildOrganizationGeoSummary(node);
  const selectedCountryCode = getSelectedOrganizationCountryCode(geoSummary.countries);

  return `
    <div class="org-detail-wrap">
      <div class="org-detail-hero">
        <div>
          <div class="dashboard-eyebrow">${escapeHtml(node.node_type === "group" ? "Organization umbrella" : "Legal entity drill-down")}</div>
          <h3>${escapeHtml(node.label || "Node detail")}</h3>
          <p class="org-detail-copy">${escapeHtml(headlineNote)}</p>
        </div>
        <div class="org-detail-actions">
          ${node.counterparty?.counterparty_id ? `<button class="btn btn-secondary" onclick="navigateTo('counterparty-detail',{id:${node.counterparty.counterparty_id}})">Open Counterparty</button>` : ""}
          ${node.counterparty?.counterparty_id ? `<button class="btn btn-primary" onclick="showExposureDetail(${node.counterparty.counterparty_id})">Exposure Drill Down</button>` : ""}
        </div>
      </div>

      <div class="org-detail-metrics">
        ${buildOrgMetricCard("Rolled-up net", moneyShort(node.rolled_up_net_exposure), "Exposure across the node and its descendants")}
        ${buildOrgMetricCard("Own net", moneyShort(node.own_net_exposure), "Exposure directly on the selected legal entity")}
        ${buildOrgMetricCard("Umbrella cap", node.umbrella_limit_amount ? moneyShort(node.umbrella_limit_amount) : "-", "Top-level organization headroom basis")}
        ${buildOrgMetricCard("Headroom", node.umbrella_limit_amount ? moneyShort(node.headroom) : "-", "Negative values indicate the umbrella cap is breached")}
      </div>

      <div class="card exposure-chart-card">
        <div class="card-header">
          <div>
            <h3>Global organization footprint</h3>
            <div class="dashboard-widget-subtitle">Subsidiaries and rolled-up exposure by location</div>
          </div>
        </div>
        <div class="card-body exposure-map-layout">
          ${geoSummary.countries.length ? `
            <div class="exposure-map-shell">
              ${buildGeoMapHostHtml("organization-world-map", "Loading organization world map...")}
            </div>
            <div class="exposure-map-detail">
              ${buildOrganizationCountryDetailHtml(node, selectedCountryCode)}
            </div>`
            : `<div class="empty-state exposure-compact-empty"><h4>No location detail</h4><p>This node does not yet have country-coded subsidiaries to plot on the map.</p></div>`}
        </div>
      </div>

      <div class="card org-summary-card">
        <div class="card-body">
          <div class="docs-section-head">
            <strong>Organization control status</strong>
            <span class="dashboard-score ${organizationToneClass(node.risk_band)}">${Number(node.utilisation_pct || 0).toFixed(1)}%</span>
          </div>
          <p class="org-summary-copy">
            ${escapeHtml(buildOrganizationStatusText(node))}
          </p>
        </div>
      </div>

      <div class="org-detail-grid">
        <div class="card">
          <div class="card-header"><h3>Children and drill-down</h3></div>
          <div class="card-body no-pad">
            <table class="data-table">
              <thead>
                <tr><th>Name</th><th>Rolled-up Net</th><th>Own Net</th><th>Cap</th><th>Utilisation</th><th></th></tr>
              </thead>
              <tbody>
                ${children.length ? children.map(child => `
                  <tr>
                    <td>
                      <strong>${escapeHtml(child.label)}</strong>
                      ${child.short_name ? `<br><small class="text-muted">${escapeHtml(child.short_name)}</small>` : ""}
                    </td>
                    <td>${fmtCurrency(child.rolled_up_net_exposure || 0)}</td>
                    <td>${fmtCurrency(child.own_net_exposure || 0)}</td>
                    <td>${child.umbrella_limit_amount ? fmtCurrency(child.umbrella_limit_amount || 0) : "-"}</td>
                    <td><span class="dashboard-score ${organizationToneClass(child.risk_band)}">${Number(child.utilisation_pct || 0).toFixed(1)}%</span></td>
                    <td><button class="btn btn-sm btn-secondary" onclick="selectOrganizationNode('${escapeHtml(child.node_key)}')">Open</button></td>
                  </tr>`).join("") : `<tr><td colspan="6" class="text-muted">No child entities under this node.</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3>Selected node limit lines</h3></div>
          <div class="card-body no-pad">
            <table class="data-table">
              <thead><tr><th>Type</th><th>Kind</th><th>Amount</th><th>Used</th><th>Status</th></tr></thead>
              <tbody>
                ${limitLines.length ? limitLines.map(line => `
                  <tr>
                    <td>${escapeHtml(line.limit_type || "-")}</td>
                    <td>${escapeHtml(line.limit_kind || "-")}</td>
                    <td>${fmtCurrency(line.limit_amount || 0, line.currency || "USD")}</td>
                    <td>${fmtCurrency(line.used_amount || 0, line.currency || "USD")}</td>
                    <td>${pill(line.status || "-", line.status || "-")}</td>
                  </tr>`).join("") : `<tr><td colspan="5" class="text-muted">No direct limit rows on this node.</td></tr>`}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>`;
}

function buildOrgMetricCard(label, value, note) {
  return `
    <div class="card dashboard-metric-card">
      <div class="dashboard-metric-label">${escapeHtml(label)}</div>
      <div class="exposure-metric-value">${escapeHtml(value)}</div>
      <div class="dashboard-metric-note">${escapeHtml(note)}</div>
    </div>`;
}

function buildOrganizationHeadline(node) {
  if (node.node_type === "group") {
    return `${node.label} rolls up ${node.counterparty_count || 0} legal entities into one umbrella exposure view.`;
  }
  if (node.child_count > 0) {
    return `${node.label} is a parent legal entity with ${node.child_count} direct subsidiary node${node.child_count === 1 ? "" : "s"} below it.`;
  }
  return `${node.label} is a leaf legal entity in the organization tree.`;
}

function buildOrganizationStatusText(node) {
  if (!node.umbrella_limit_amount) {
    return "No umbrella cap is defined on this node yet. Exposure is still visible, but headroom is not being enforced from this node.";
  }
  if (Number(node.utilisation_pct || 0) > 100) {
    return `The rolled-up exposure on this node is above the umbrella cap by ${fmtCurrency(Math.abs(node.headroom || 0))}. This is the state to review as an organization-level breach.`;
  }
  if (Number(node.utilisation_pct || 0) >= 90) {
    return `The node is running close to its umbrella cap with only ${fmtCurrency(node.headroom || 0)} of remaining headroom.`;
  }
  return `The node remains within umbrella appetite with ${fmtCurrency(node.headroom || 0)} of remaining headroom.`;
}

function toggleOrganizationNode(nodeKey) {
  if (organizationExposureState.expandedKeys.has(nodeKey)) {
    organizationExposureState.expandedKeys.delete(nodeKey);
  } else {
    organizationExposureState.expandedKeys.add(nodeKey);
  }
  renderOrganizationUmbrellaSection();
}

function selectOrganizationNode(nodeKey) {
  organizationExposureState.selectedNodeKey = nodeKey;
  renderOrganizationUmbrellaSection();
}

function expandAllOrganizationNodes() {
  const data = window._exposureScreenData;
  organizationExposureState.expandedKeys = new Set();
  (data?.organizations || []).forEach(node => collectExpandableNodeKeys(node, organizationExposureState.expandedKeys));
  renderOrganizationUmbrellaSection();
}

function collapseOrganizationNodesToRoot() {
  const data = window._exposureScreenData;
  organizationExposureState.expandedKeys = new Set((data?.organizations || []).map(node => node.node_key));
  renderOrganizationUmbrellaSection();
}

async function seedOrganizationDemoData() {
  try {
    await api("POST", "/exposures/organization-demo-seed", {});
    showToast("Organization structure loaded", "success");

    const data = window._exposureScreenData;
    if (data) {
      await loadOrganizationExposureData(true);
      if (exposureScreenState.activeTab === "organizations") {
        renderOrganizationUmbrellaSection();
      } else if (exposureScreenState.activeTab === "counterparties") {
        renderActiveExposureTab();
      }
      loadExposureOverviewData(true);
    } else {
      await loadExposures();
    }
  } catch (error) {
    showToast("Error: " + error.message, "error");
  }
}

async function getExposureNarrative() {
  await ensureExposureNarrative(true);
}

async function getExpAI(cpId, btn) {
  const row = btn.closest("tr");
  let resultRow = row.nextElementSibling;
  if (resultRow && resultRow.classList.contains("ai-inline-row")) {
    resultRow.remove();
    return;
  }

  resultRow = document.createElement("tr");
  resultRow.className = "ai-inline-row";
  resultRow.innerHTML = `<td colspan="7"><div class="ai-inline-result type-caption text-secondary" id="exp-ai-${cpId}" style="padding:12px 16px;white-space:pre-wrap"></div></td>`;
  row.after(resultRow);

  try {
    await streamAI("/ai-assist/counterparty-brief/" + cpId, {}, chunk => {
      const el = document.getElementById("exp-ai-" + cpId);
      if (el) el.textContent += chunk;
    });
  } catch (error) {
    const el = document.getElementById("exp-ai-" + cpId);
    if (el) el.textContent = `AI brief unavailable: ${error.message}`;
  }
}

async function showExposureDetail(cpId) {
  try {
    const detail = await api("GET", "/exposures/counterparty/" + cpId);
    const tenorRows = detail.tenor_breakdown || [];
    const limits = detail.limit_headroom || [];

    openModal(`
      <div style="max-width:860px">
        <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:18px 22px;border-bottom:1px solid var(--border)">
          <div>
            <h2 style="margin:0">${escapeHtml(detail.legal_name || ("Counterparty " + cpId))}</h2>
            <div class="dashboard-widget-subtitle" style="margin-top:4px">${escapeHtml(detail.short_name || "")}</div>
          </div>
          <button onclick="closeModal()" class="btn btn-sm btn-ghost">Close</button>
        </div>
        <div class="modal-body" style="padding:22px">
          <div class="grid-2" style="margin-bottom:18px">
            <div class="card"><div class="card-body">
              <div class="dashboard-metric-label">Gross Exposure</div>
              <div class="exposure-metric-value">${fmtCurrency(detail.gross_exposure)}</div>
            </div></div>
            <div class="card"><div class="card-body">
              <div class="dashboard-metric-label">Net Exposure</div>
              <div class="exposure-metric-value">${fmtCurrency(detail.net_exposure)}</div>
            </div></div>
          </div>

          <div class="card" style="margin-bottom:16px">
            <div class="card-header"><h3>Tenor Breakdown</h3></div>
            <div class="card-body no-pad">
              <table class="data-table">
                <thead><tr><th>Bucket</th><th>Gross MTM</th><th>Net MTM</th><th>Limit</th><th>Utilisation</th></tr></thead>
                <tbody>
                  ${tenorRows.length ? tenorRows.map(row => `
                    <tr>
                      <td>${escapeHtml(row.time_bucket)}</td>
                      <td>${fmtCurrency(row.gross_mtm)}</td>
                      <td>${fmtCurrency(row.net_mtm)}</td>
                      <td>${fmtCurrency(row.limit_amount)}</td>
                      <td>${utilBar(row.utilisation_pct)}</td>
                    </tr>`).join("") : `<tr><td colspan="5" class="text-muted">No tenor rows available.</td></tr>`}
                </tbody>
              </table>
            </div>
          </div>

          <div class="card">
            <div class="card-header"><h3>Limit Headroom</h3></div>
            <div class="card-body no-pad">
              <table class="data-table">
                <thead><tr><th>Type</th><th>Status</th><th>Limit</th><th>Used</th><th>Headroom</th><th>Utilisation</th></tr></thead>
                <tbody>
                  ${limits.length ? limits.map(limit => `
                    <tr>
                      <td>${escapeHtml(limit.limit_type || limit.limit_kind || "-")}</td>
                      <td>${pill(limit.status || "-", limit.status || "-")}</td>
                      <td>${fmtCurrency(limit.limit_amount, limit.currency || "USD")}</td>
                      <td>${fmtCurrency(limit.used_amount, limit.currency || "USD")}</td>
                      <td>${fmtCurrency(limit.headroom, limit.currency || "USD")}</td>
                      <td>${utilBar(limit.utilisation_pct)}</td>
                    </tr>`).join("") : `<tr><td colspan="6" class="text-muted">No open limits available.</td></tr>`}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>`);
  } catch (error) {
    showToast("Error: " + error.message, "error");
  }
}

function moneyShort(value) {
  if (value == null) return "-";
  const abs = Math.abs(value);
  if (abs >= 1e9) return `$${(value / 1e9).toFixed(1)}B`;
  if (abs >= 1e6) return `$${(value / 1e6).toFixed(1)}M`;
  if (abs >= 1e3) return `$${(value / 1e3).toFixed(0)}K`;
  return fmtCurrency(value);
}

function roundNumber(value, digits = 2) {
  const factor = 10 ** digits;
  return Math.round(Number(value || 0) * factor) / factor;
}

function truncate(value, size) {
  if (!value || value.length <= size) return value;
  return `${value.slice(0, size - 1)}...`;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

window.addEventListener("mvt:themechange", () => {
  if (currentScreen === "exposures" && window._exposureScreenData) {
    renderExposureWorkspace();
  }
});
