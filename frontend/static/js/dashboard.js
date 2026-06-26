/* ============================================================================
   MVT-Credit - dashboard.js
   Configurable dashboard workspace with persistent tabs, chart controls,
   and drill-down interactions.
   ============================================================================ */

screenLoaders["dashboard"] = loadDashboard;

let dashCharts = {};

const DASHBOARD_LAYOUT_KEY = "mvt_credit.dashboard.config.v3";
const DASHBOARD_WORKSPACE_CACHE_KEY = "dashboard:workspace";
const DASHBOARD_CONFIG_CACHE_KEY = "dashboard:config";
const DASHBOARD_HEATMAP_CACHE_KEY = "dashboard:heatmap";
const DASHBOARD_COUNTERPARTIES_CACHE_KEY = "dashboard:counterparties";
const DASHBOARD_WIDGET_CATALOG = [
  { id: "brief", title: "Morning Brief", subtitle: "AI credit summary", span: 4, chartTypes: [] },
  { id: "priorityActions", title: "Priority Actions", subtitle: "What needs attention first", span: 4, chartTypes: [] },
  { id: "watchlist", title: "Watchlist", subtitle: "Names needing attention", span: 4, chartTypes: [] },
  { id: "breaches", title: "Open Breaches", subtitle: "Items requiring action", span: 4, chartTypes: [] },
  { id: "reviewCalendar", title: "Review Calendar", subtitle: "Overdue and upcoming reviews", span: 4, chartTypes: [] },
  { id: "limitExpiry", title: "Expiring Limits", subtitle: "Facilities nearing renewal", span: 4, chartTypes: [] },
  { id: "reservationExpiries", title: "Reservation Expiries", subtitle: "Pre-deal holds nearing lapse", span: 4, chartTypes: [] },
  { id: "ratingAlerts", title: "Rating Alerts", subtitle: "Watch status and recent changes", span: 4, chartTypes: [] },
  { id: "heatmap", title: "Utilisation Heatmap", subtitle: "Limit stress by counterparty", span: 8, chartTypes: [] },
  { id: "timeline", title: "Breach Trend", subtitle: "Thirty-day incident profile", span: 4, chartTypes: ["bar", "line"] },
  { id: "breachMix", title: "Breach Mix", subtitle: "Where exceptions are concentrating", span: 4, chartTypes: ["doughnut", "pie", "bar", "polarArea"] },
  { id: "topUtil", title: "Top Limit Utilisation", subtitle: "Highest pressure pockets", span: 8, chartTypes: ["bar", "doughnut", "polarArea"] },
  { id: "health", title: "Credit Health Mix", subtitle: "Portfolio quality distribution", span: 4, chartTypes: ["doughnut", "pie", "polarArea", "bar"] },
  { id: "countryExposure", title: "Country Exposure", subtitle: "Where net exposure is sitting", span: 6, chartTypes: ["bar", "pie", "doughnut", "polarArea"] },
  { id: "topExposure", title: "Top Net Exposures", subtitle: "Largest names in the book", span: 6, chartTypes: ["bar", "doughnut", "polarArea"] },
  { id: "ratingExposure", title: "Credit Exposure By Rating", subtitle: "Layered exposure and rating view", span: 6, chartTypes: ["doughnut"] },
  { id: "tenorExposure", title: "Tenor Exposure", subtitle: "Risk maturity profile", span: 6, chartTypes: ["bar", "line", "doughnut"] },
];

const dashboardState = {
  workspace: null,
  config: null,
  briefText: "",
  dragging: null,
  lastSaveJson: "",
  workspaceSettingsCache: null,
  workspaceLoading: false,
  heatmapLoading: false,
  counterpartiesLoading: false,
  controlsOpen: false,
  demoSeedBusy: false,
};

function defaultDashboardConfig() {
  return {
    version: 4,
    viewMode: "long",
    activeTabId: "tab-overview",
    tabs: [
      {
        id: "tab-overview",
        name: "Overview",
        color: "#0f766e",
        widgets: ["brief", "priorityActions", "watchlist", "breaches", "reviewCalendar", "limitExpiry", "reservationExpiries", "ratingAlerts"],
      },
      {
        id: "tab-risk",
        name: "Risk Radar",
        color: "#b45309",
        widgets: ["heatmap", "topUtil", "breachMix", "timeline", "health"],
      },
      {
        id: "tab-portfolio",
        name: "Portfolio",
        color: "#1d4ed8",
        widgets: ["countryExposure", "topExposure", "ratingExposure", "tenorExposure"],
      },
    ],
    widgetSettings: {
      timeline: { chartType: "bar" },
      breachMix: { chartType: "doughnut" },
      topUtil: { chartType: "bar" },
      health: { chartType: "doughnut" },
      countryExposure: { chartType: "bar" },
      topExposure: { chartType: "bar" },
      ratingExposure: { chartType: "doughnut" },
      tenorExposure: { chartType: "bar" },
    },
  };
}

function widgetCatalogMap() {
  return DASHBOARD_WIDGET_CATALOG.reduce((acc, widget) => {
    acc[widget.id] = widget;
    return acc;
  }, {});
}

function loadDashboardBackup() {
  try {
    const raw = localStorage.getItem(DASHBOARD_LAYOUT_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (_) {
    return null;
  }
}

function saveDashboardBackup(config) {
  try {
    localStorage.setItem(DASHBOARD_LAYOUT_KEY, JSON.stringify(config));
  } catch (_) {
    /* ignore storage errors */
  }
  setResourceCache(DASHBOARD_CONFIG_CACHE_KEY, config);
}

function normalizeDashboardConfig(input) {
  const fallback = defaultDashboardConfig();
  const catalog = widgetCatalogMap();
  const source = input && typeof input === "object" ? input : fallback;

  const normalizedTabs = Array.isArray(source.tabs) && source.tabs.length
    ? source.tabs
      .map((tab, index) => ({
        id: tab.id || `tab-${index + 1}`,
        name: tab.name || `Tab ${index + 1}`,
        color: tab.color || fallback.tabs[index % fallback.tabs.length].color || "#0f766e",
        widgets: Array.isArray(tab.widgets)
          ? tab.widgets.filter(widgetId => catalog[widgetId])
          : [],
      }))
    : fallback.tabs.map(tab => ({ ...tab, widgets: [...tab.widgets] }));

  if (!normalizedTabs.length) {
    normalizedTabs.push(...fallback.tabs.map(tab => ({ ...tab, widgets: [...tab.widgets] })));
  }

  const seen = new Set();
  normalizedTabs.forEach(tab => {
    tab.widgets = tab.widgets.filter(widgetId => {
      if (seen.has(widgetId)) return false;
      seen.add(widgetId);
      return true;
    });
  });

  if (Number(source.version || 0) < 4 && !seen.has("ratingExposure")) {
    const portfolioTab = normalizedTabs.find(tab => /portfolio/i.test(tab.name || "")) || normalizedTabs[normalizedTabs.length - 1];
    const insertAfter = portfolioTab.widgets.indexOf("topExposure");
    if (insertAfter >= 0) {
      portfolioTab.widgets.splice(insertAfter + 1, 0, "ratingExposure");
    } else {
      portfolioTab.widgets.push("ratingExposure");
    }
    seen.add("ratingExposure");
  }

  const activeTabId = normalizedTabs.some(tab => tab.id === source.activeTabId)
    ? source.activeTabId
    : normalizedTabs[0].id;

  const widgetSettings = {};
  const incomingSettings = source.widgetSettings || {};
  DASHBOARD_WIDGET_CATALOG.forEach(widget => {
    const validTypes = widget.chartTypes || [];
    const chartType = incomingSettings[widget.id]?.chartType;
    widgetSettings[widget.id] = {
      chartType: validTypes.includes(chartType)
        ? chartType
        : (validTypes[0] || null),
    };
  });

  return {
    version: Math.max(Number(source.version || fallback.version || 4), 4),
    viewMode: source.viewMode === "tabs" ? "tabs" : "long",
    activeTabId,
    tabs: normalizedTabs,
    widgetSettings,
  };
}

function dashboardWidgetById(widgetId) {
  return DASHBOARD_WIDGET_CATALOG.find(widget => widget.id === widgetId);
}

function currentDashboardTab() {
  const config = dashboardState.config || defaultDashboardConfig();
  return config.tabs.find(tab => tab.id === config.activeTabId) || config.tabs[0];
}

function findWidgetTab(widgetId) {
  const config = dashboardState.config;
  if (!config) return null;
  return config.tabs.find(tab => tab.widgets.includes(widgetId)) || null;
}

function assignedWidgetIds() {
  const config = dashboardState.config || defaultDashboardConfig();
  return new Set(config.tabs.flatMap(tab => tab.widgets));
}

function availableWidgetCatalog() {
  const used = assignedWidgetIds();
  return DASHBOARD_WIDGET_CATALOG.filter(widget => !used.has(widget.id));
}

function getWidgetChartType(widgetId) {
  return dashboardState.config?.widgetSettings?.[widgetId]?.chartType || null;
}

function setWidgetChartType(widgetId, nextType) {
  const widget = dashboardWidgetById(widgetId);
  if (!widget || !widget.chartTypes.includes(nextType)) return;
  dashboardState.config.widgetSettings[widgetId] = { chartType: nextType };
  persistDashboardConfig();
  renderDashboardScreen();
}

async function persistDashboardConfig(showFeedback = false) {
  if (!dashboardState.config) return;
  const payload = normalizeDashboardConfig(dashboardState.config);
  const nextJson = JSON.stringify(payload);
  saveDashboardBackup(payload);

  if (dashboardState.lastSaveJson === nextJson) return;
  dashboardState.lastSaveJson = nextJson;

  try {
    await api("PUT", "/dashboard/config", payload);
    if (showFeedback) {
      showToast("Dashboard saved", "success");
    }
  } catch (error) {
    dashboardState.lastSaveJson = "";
    if (showFeedback) {
      showToast(`Could not save dashboard: ${error.message}`, "error");
    }
  }
}

function destroyDashboardCharts() {
  Object.values(dashCharts).forEach(chart => {
    try {
      chart.destroy();
    } catch (_) {
      /* ignore chart cleanup issues */
    }
  });
  dashCharts = {};
}

async function loadDashboard(params = {}) {
  const content = document.getElementById("main-content");
  if (!content) return;
  const requestId = params.__requestId;
  const signal = typeof getNavigationSignal === "function" ? getNavigationSignal(requestId) : null;
  const cachedWorkspace = getResourceCache(DASHBOARD_WORKSPACE_CACHE_KEY, 120000);
  const cachedConfig = getResourceCache(DASHBOARD_CONFIG_CACHE_KEY, 300000);
  const cachedHeatmap = getResourceCache(DASHBOARD_HEATMAP_CACHE_KEY, 180000);
  const cachedCounterparties = getResourceCache(DASHBOARD_COUNTERPARTIES_CACHE_KEY, 120000);

  destroyDashboardCharts();
  dashboardState.workspaceLoading = !cachedWorkspace?.value;
  dashboardState.heatmapLoading = !cachedHeatmap?.value;
  dashboardState.counterpartiesLoading = !cachedCounterparties?.value;
  dashboardState.config = normalizeDashboardConfig(
    cachedConfig?.value || loadDashboardBackup() || defaultDashboardConfig()
  );
  dashboardState.workspace = normalizeDashboardWorkspace(cachedWorkspace?.value || { kpis: {}, datasets: {} });

  if (cachedHeatmap?.value) {
    dashboardState.workspace.heatmap = cachedHeatmap.value;
  }

  if (cachedCounterparties?.value) {
    const counterparties = cachedCounterparties.value;
    dashboardState.workspace.counterparties = counterparties;
    dashboardState.workspace.watchlist = counterparties.filter(cp => cp.status === "Watchlist");
    dashboardState.workspace.kpis.watchlist_count = dashboardState.workspace.kpis.watchlist_count ?? dashboardState.workspace.watchlist.length;
    if (!dashboardState.workspace.reviews.length) {
      dashboardState.workspace.reviews = deriveReviews(counterparties);
    }
  }

  renderDashboardScreen();

  try {
    const [workspacePayload, layoutPayload] = await Promise.all([
      api("GET", "/dashboard/workspace", null, { signal }).catch(error => {
        if (typeof isAbortError === "function" && isAbortError(error)) throw error;
        return {};
      }),
      api("GET", "/dashboard/config", null, { signal }).catch(error => {
        if (typeof isAbortError === "function" && isAbortError(error)) throw error;
        return { config: loadDashboardBackup() };
      }),
    ]);

    if (typeof isCurrentNavigation === "function" && !isCurrentNavigation("dashboard", requestId)) {
      return;
    }

    setResourceCache(DASHBOARD_WORKSPACE_CACHE_KEY, workspacePayload);
    dashboardState.workspace = normalizeDashboardWorkspace(workspacePayload);
    const workspaceHasHeatmap = Boolean((dashboardState.workspace?.heatmap?.counterparties || []).length);
    const workspaceHasCounterparties = Boolean((dashboardState.workspace?.counterparties || []).length);
    if (workspaceHasHeatmap) {
      setResourceCache(DASHBOARD_HEATMAP_CACHE_KEY, dashboardState.workspace.heatmap);
      dashboardState.heatmapLoading = false;
    }
    if (workspaceHasCounterparties) {
      setResourceCache(DASHBOARD_COUNTERPARTIES_CACHE_KEY, dashboardState.workspace.counterparties);
      dashboardState.counterpartiesLoading = false;
    }
    if (typeof updateTopbarKPIs === "function") {
      updateTopbarKPIs(dashboardState.workspace.kpis || {});
    }
    dashboardState.config = normalizeDashboardConfig(
      layoutPayload.config || workspacePayload.config || loadDashboardBackup() || defaultDashboardConfig()
    );
    setResourceCache(DASHBOARD_CONFIG_CACHE_KEY, dashboardState.config);
    dashboardState.lastSaveJson = JSON.stringify(dashboardState.config);
    dashboardState.briefText = dashboardState.workspace.morning_brief?.brief || dashboardState.briefText || "";
    dashboardState.workspaceLoading = false;

    if (cachedHeatmap?.value) {
      dashboardState.heatmapLoading = false;
      dashboardState.workspace.heatmap = cachedHeatmap.value;
    }

    if (cachedCounterparties?.value) {
      dashboardState.counterpartiesLoading = false;
      const counterparties = cachedCounterparties.value;
      dashboardState.workspace.counterparties = counterparties;
      dashboardState.workspace.watchlist = counterparties.filter(cp => cp.status === "Watchlist");
      dashboardState.workspace.kpis.watchlist_count = dashboardState.workspace.kpis.watchlist_count ?? dashboardState.workspace.watchlist.length;
      if (!dashboardState.workspace.reviews.length) {
        dashboardState.workspace.reviews = deriveReviews(counterparties);
      }
    }

    renderDashboardScreen();

    if (!dashboardState.briefText) {
      getDashboardBrief();
    }

    if (!workspaceHasHeatmap && (!cachedHeatmap?.value || cachedHeatmap.isExpired)) {
      api("GET", "/dashboard/heatmap", null, { signal })
        .then(heatmapPayload => {
          if (!isCurrentNavigation("dashboard", requestId) || !dashboardState.workspace) return;
          dashboardState.heatmapLoading = false;
          dashboardState.workspace.heatmap = setResourceCache(
            DASHBOARD_HEATMAP_CACHE_KEY,
            heatmapPayload || { counterparties: [] }
          );
          renderDashboardScreen();
        })
        .catch(error => {
          if (typeof isAbortError === "function" && isAbortError(error)) return;
          if (!isCurrentNavigation("dashboard", requestId)) return;
          dashboardState.heatmapLoading = false;
        });
    }

    if (!workspaceHasCounterparties && (!cachedCounterparties?.value || cachedCounterparties.isExpired)) {
      api("GET", "/counterparties/?limit=200&include_limit_summary=false", null, { signal })
        .then(counterpartiesPayload => {
          if (!isCurrentNavigation("dashboard", requestId) || !dashboardState.workspace) return;
          dashboardState.counterpartiesLoading = false;
          const counterparties = setResourceCache(
            DASHBOARD_COUNTERPARTIES_CACHE_KEY,
            Array.isArray(counterpartiesPayload)
              ? counterpartiesPayload
              : (counterpartiesPayload.items || [])
          );
          dashboardState.workspace.counterparties = counterparties;
          dashboardState.workspace.watchlist = counterparties.filter(cp => cp.status === "Watchlist");
          dashboardState.workspace.kpis.watchlist_count = dashboardState.workspace.kpis.watchlist_count ?? dashboardState.workspace.watchlist.length;
          if (!dashboardState.workspace.reviews.length) {
            dashboardState.workspace.reviews = deriveReviews(counterparties);
          }
          renderDashboardScreen();
        })
        .catch(error => {
          if (typeof isAbortError === "function" && isAbortError(error)) return;
          if (!isCurrentNavigation("dashboard", requestId)) return;
          dashboardState.counterpartiesLoading = false;
        });
    }
  } catch (error) {
    if (typeof isAbortError === "function" && isAbortError(error)) return;
    dashboardState.workspaceLoading = false;
    dashboardState.heatmapLoading = false;
    dashboardState.counterpartiesLoading = false;
    content.innerHTML = `
      <div class="empty-state">
        <div class="empty-state-icon">!</div>
        <h4>Dashboard unavailable</h4>
        <p>${error.message || "The dashboard data could not be loaded."}</p>
      </div>`;
  }
}

function normalizeDashboardWorkspace(payload, heatmapPayload = null) {
  const datasets = payload.datasets || {};
  const counterparties = payload.counterparties || [];
  const breaches = (datasets.breach_mix?.open_items || payload.breaches || []).map(item => ({
    ...item,
    id: item.excess_id || item.id,
    excess_at_datetime: item.excess_at || item.excess_at_datetime,
    assigned_to_name: item.assigned_to || item.assigned_to_name,
  }));
  const reviewsDue = datasets.reviews_due || {};
  const reviews = [
    ...(reviewsDue.overdue || []).map(item => ({
      ...item,
      id: item.counterparty_id,
      legal_name: item.counterparty_name,
      review_overdue: true,
    })),
    ...(reviewsDue.upcoming || []).map(item => ({
      ...item,
      id: item.counterparty_id,
      legal_name: item.counterparty_name,
      review_overdue: false,
    })),
  ];
  const expiringLimits = datasets.expiring_limits?.items || payload.expiring_limits || [];
  const overview = payload.exposure_overview || {};
  const topUtilisation = datasets.utilisation_hotspots?.top_limits || payload.top_utilisation || payload.top_limits || [];
  const heatmap = heatmapPayload || payload.heatmap || { counterparties: [] };
  const ratingAlerts = datasets.ratings_alerts?.items || payload.rating_alerts || [];
  const kpis = payload.kpis || {};
  const timeline = datasets.breach_timeline || payload.breach_timeline || payload.timeline || { dates: [], counts: [] };
  const breachMix = datasets.breach_mix?.by_type || payload.breach_mix || deriveBreachMix(breaches);
  const topExposures = datasets.top_exposures?.items || payload.top_exposures || overview.top_5_exposures || [];
  const countryExposure = datasets.country_exposure?.items || payload.country_exposure || overview.by_country || [];
  const ratingExposure = datasets.rating_exposure?.items || payload.rating_exposure || [];
  const tenorExposure = payload.tenor_exposure || deriveTenorExposure(payload.exposure_rows || []);
  const reservationExpiries = datasets.reservation_expiries?.items || payload.reservation_expiries || [];
  const watchlist = payload.watchlist || counterparties.filter(cp => cp.status === "Watchlist");

  return {
    ...payload,
    kpis: {
      ...kpis,
      active_limits: kpis.active_limits ?? payload.active_limits ?? topUtilisation.length,
      overdue_reviews: kpis.overdue_reviews ?? reviews.filter(item => item.review_overdue).length,
      review_due_30d: kpis.review_due_30d ?? ((reviewsDue.counts?.overdue || 0) + (reviewsDue.counts?.due_within_30d || 0)),
      rating_alert_count: kpis.rating_alert_count ?? ratingAlerts.length,
      expiring_limits_count: kpis.expiring_limits_count ?? expiringLimits.length,
      total_net_exposure: kpis.total_net_exposure ?? overview.total_net ?? 0,
    },
    counterparties,
    breaches,
    reviews,
    expiring_limits: expiringLimits,
    exposure_overview: overview,
    top_utilisation: Array.isArray(topUtilisation) ? topUtilisation : (topUtilisation.top_limits || []),
    heatmap,
    rating_alerts: ratingAlerts,
    breach_timeline: timeline,
    breach_mix: breachMix,
    top_exposures: topExposures,
    country_exposure: countryExposure,
    rating_exposure: ratingExposure,
    tenor_exposure: tenorExposure,
    reservation_expiries: reservationExpiries,
    watchlist,
    morning_brief: payload.morning_brief || null,
  };
}

function deriveReviews(counterparties) {
  const today = new Date();
  return counterparties
    .filter(cp => cp.next_review_date)
    .map(cp => {
      const nextDate = new Date(cp.next_review_date);
      const diffMs = nextDate.getTime() - today.getTime();
      const days = Math.ceil(diffMs / 86400000);
      return {
        id: cp.id,
        legal_name: cp.legal_name,
        short_name: cp.short_name,
        next_review_date: cp.next_review_date,
        review_overdue: days < 0,
        days_until_review: days,
        status: cp.status,
        credit_health_score: cp.credit_health_score,
      };
    })
    .sort((a, b) => new Date(a.next_review_date) - new Date(b.next_review_date));
}

function deriveBreachMix(breaches) {
  const map = {};
  breaches.forEach(item => {
    const key = item.excess_type || "Unknown";
    map[key] = (map[key] || 0) + 1;
  });
  return Object.entries(map).map(([label, count]) => ({ label, count }));
}

function deriveTenorExposure(rows) {
  if (!Array.isArray(rows) || !rows.length) return [];
  const map = {};
  rows.forEach(row => {
    const bucket = row.time_bucket || "Unknown";
    map[bucket] = (map[bucket] || 0) + Number(row.total_net_exposure || 0);
  });
  return Object.entries(map).map(([bucket, total_net_exposure]) => ({ bucket, total_net_exposure }));
}

function renderDashboardScreen() {
  const content = document.getElementById("main-content");
  const workspace = dashboardState.workspace;
  const config = dashboardState.config;
  if (!content || !workspace || !config) return;

  destroyDashboardCharts();

  const activeTab = currentDashboardTab();

  content.innerHTML = `
    <section class="dashboard-shell dashboard-shell-configurable">
      <div class="dashboard-ambient" aria-hidden="true">
        <span class="dashboard-ambient-orb orb-a"></span>
        <span class="dashboard-ambient-orb orb-b"></span>
        <span class="dashboard-ambient-orb orb-c"></span>
        <span class="dashboard-ambient-grid"></span>
      </div>
      <div class="page-header dashboard-page-header">
        <div class="page-header-left">
          <div class="dashboard-eyebrow">Credit command center</div>
          <h1 class="page-title">Portfolio Overview</h1>
          <p class="page-subtitle">${buildDashboardSubtitle(workspace.kpis, workspace.watchlist)}</p>
        </div>
        <div class="page-header-actions dashboard-toolbar dashboard-toolbar-wrap">
          <div class="dashboard-mode-switch dashboard-mode-switch-compact">
            <button class="dashboard-mode-pill ${config.viewMode === "long" ? "is-active" : ""}" onclick="setDashboardViewMode('long')">Long Screen</button>
            <button class="dashboard-mode-pill ${config.viewMode === "tabs" ? "is-active" : ""}" onclick="setDashboardViewMode('tabs')">Tabbed</button>
          </div>
          <button class="dashboard-control-launch" onclick="toggleDashboardControls(true)" aria-label="Open dashboard controls">
            <span class="dashboard-control-launch-icon" aria-hidden="true">${dashboardGearIcon()}</span>
            <span>Workspace Controls</span>
          </button>
        </div>
      </div>

      ${renderDashboardControlDrawer()}

      <section class="card dashboard-hero">
        <div class="dashboard-hero-glow" aria-hidden="true"></div>
        <div class="dashboard-hero-scan" aria-hidden="true"></div>
        <div class="dashboard-hero-main">
          <div class="dashboard-hero-copy">
            <div class="dashboard-hero-title">User-controlled credit workspace</div>
            <p class="dashboard-hero-text">
              Switch between a deep long-form review and a tabbed workbench, then save your own KPI mix, chart styles, and tab structure.
            </p>
          </div>
          <div class="dashboard-signal-row">
            ${buildSignalPill("Risk pulse", riskPulseLabel(workspace.kpis))}
            ${buildSignalPill("Priority", priorityLabel(workspace.kpis))}
            ${buildSignalPill("Coverage", coverageLabel(workspace.kpis))}
          </div>
        </div>
        <div class="dashboard-hero-side">
          ${buildHeroCallout("Open breaches", workspace.kpis.open_breaches ?? "-", (workspace.kpis.open_breaches || 0) > 0 ? "negative" : "positive")}
          ${buildHeroCallout("Reviews due", workspace.kpis.review_due_30d ?? "-", (workspace.kpis.overdue_reviews || 0) > 0 ? "warning" : "positive")}
          ${buildHeroCallout("Rating alerts", workspace.kpis.rating_alert_count ?? "-", (workspace.kpis.rating_alert_count || 0) > 0 ? "warning" : "positive")}
        </div>
        ${buildHeroTape(workspace.kpis)}
      </section>

      <section class="dashboard-kpi-strip">
        ${buildMetricCard("Total net exposure", moneyShort(workspace.kpis.total_net_exposure), "Across the live portfolio", "showTopExposureDrilldown()")}
        ${buildMetricCard("Active limits", workspace.kpis.active_limits ?? "-", "Facilities currently in use", "navigateTo('limits')")}
        ${buildMetricCard("Watchlist counterparties", workspace.kpis.watchlist_count ?? "-", "Monitor and escalate selectively", "showWatchlistDrilldown()")}
        ${buildMetricCard("Pre-deal checks", workspace.kpis.predeal_today ?? "-", "Today", "navigateTo('pre-deal-check')")}
        ${buildMetricCard("Reviews due", workspace.kpis.review_due_30d ?? "-", "Within 30 days", "showReviewDrilldown('all')")}
        ${buildMetricCard("Expiring limits", workspace.kpis.expiring_limits_count ?? "-", "Near-term renewals", "showLimitExpiryDrilldown()")}
      </section>

      <section class="dashboard-board-wrap">
        <div class="dashboard-board-head dashboard-board-head-stack">
          <div>
            <h2>Workspace</h2>
            <p>Click a tab to manage it. Drag cards to reorder them, move them across tabs, or change chart formats where compatible.</p>
          </div>
          <div class="dashboard-active-tab-chip" style="--tab-color:${escapeHtml(activeTab.color || "#0f766e")}">
            <span class="dashboard-active-tab-dot"></span>
            <strong>${escapeHtml(activeTab.name)}</strong>
            <small>${config.viewMode === "tabs" ? "Visible tab" : "Editing target"}</small>
          </div>
        </div>
        ${renderDashboardTabStrip()}
        <div id="dashboard-sections">
          ${config.viewMode === "tabs"
            ? renderDashboardTabSection(activeTab, true)
            : config.tabs.map(tab => renderDashboardTabSection(tab, false)).join("")}
        </div>
      </section>
    </section>`;

  attachDashboardBoardHandlers();
  populateDashboardWidgets();
}

window.addEventListener("mvt:themechange", () => {
  if (currentScreen === "dashboard" && dashboardState.workspace && dashboardState.config) {
    renderDashboardScreen();
  }
});

function renderDashboardTabStrip() {
  const config = dashboardState.config;
  return `
    <div class="dashboard-tab-strip">
      ${config.tabs.map(tab => `
        <button
          class="dashboard-tab-pill ${tab.id === config.activeTabId ? "is-active" : ""}"
          style="--tab-color:${escapeHtml(tab.color || "#0f766e")}"
          onclick="setActiveDashboardTab('${tab.id}')">
          <span class="dashboard-tab-pill-dot"></span>
          <span>${escapeHtml(tab.name)}</span>
          <small>${tab.widgets.length}</small>
        </button>
      `).join("")}
    </div>`;
}

function renderDashboardControlDrawer() {
  const config = dashboardState.config || defaultDashboardConfig();
  const activeTab = currentDashboardTab();
  const isBusy = dashboardState.demoSeedBusy;

  return `
    <div class="dashboard-control-overlay ${dashboardState.controlsOpen ? "is-open" : ""}" onclick="toggleDashboardControls(false)"></div>
    <aside class="dashboard-control-drawer ${dashboardState.controlsOpen ? "is-open" : ""}" aria-hidden="${dashboardState.controlsOpen ? "false" : "true"}">
      <div class="dashboard-control-drawer-head">
        <div>
          <div class="dashboard-eyebrow">Workspace Controls</div>
          <h3>Shape the dashboard</h3>
          <p>Keep the screen clean, then manage mode, tabs, widgets, and demo data from this side panel.</p>
        </div>
        <button class="dashboard-control-close" onclick="toggleDashboardControls(false)" aria-label="Close dashboard controls">X</button>
      </div>

      <div class="dashboard-control-group">
        <span class="dashboard-control-label">View Mode</span>
        <div class="dashboard-mode-switch">
          <button class="dashboard-mode-pill ${config.viewMode === "long" ? "is-active" : ""}" onclick="setDashboardViewMode('long')">Long Screen</button>
          <button class="dashboard-mode-pill ${config.viewMode === "tabs" ? "is-active" : ""}" onclick="setDashboardViewMode('tabs')">Tabbed</button>
        </div>
      </div>

      <div class="dashboard-control-group">
        <span class="dashboard-control-label">Active Tab</span>
        <div class="dashboard-control-note">
          <strong>${escapeHtml(activeTab.name)}</strong>
          <span>${activeTab.widgets.length} widget${activeTab.widgets.length === 1 ? "" : "s"} in focus</span>
        </div>
        <div class="dashboard-control-stack">
          <button class="dashboard-control-action" onclick="showAddWidgetModal()">
            <strong>Add KPI</strong>
            <span>Add another visual or action card to the current tab.</span>
          </button>
          <button class="dashboard-control-action" onclick="showAddTabModal()">
            <strong>Add Tab</strong>
            <span>Create a new review surface for another workflow or audience.</span>
          </button>
          <button class="dashboard-control-action" onclick="showEditActiveTabModal()">
            <strong>Edit Tab</strong>
            <span>Rename the active tab or change the tab color.</span>
          </button>
        </div>
      </div>

      <div class="dashboard-control-group">
        <span class="dashboard-control-label">Data And Narrative</span>
        <div class="dashboard-control-stack">
          <button class="dashboard-control-action" onclick="getDashboardBrief()">
            <strong>Refresh Brief</strong>
            <span>Pull a fresh AI narrative for the current credit picture.</span>
          </button>
          <button class="dashboard-control-action" onclick="loadDashboard()">
            <strong>Refresh Dashboard</strong>
            <span>Reload dashboard datasets and redraw all visuals.</span>
          </button>
          <button class="dashboard-control-action ${isBusy ? "is-busy" : ""}" onclick="seedDashboardShowcaseData()" ${isBusy ? "disabled" : ""}>
            <strong>${isBusy ? "Loading Showcase Data..." : "Load Showcase Data"}</strong>
            <span>Seed richer demo reservations, near-expiry limits, and umbrella visuals for stronger charts.</span>
          </button>
        </div>
      </div>

      <div class="dashboard-control-group">
        <span class="dashboard-control-label">Reset</span>
        <button class="dashboard-control-action dashboard-control-action-danger" onclick="resetDashboardLayout()">
          <strong>Reset Layout</strong>
          <span>Restore the default tabs, widgets, and chart preferences.</span>
        </button>
      </div>
    </aside>`;
}

function renderDashboardTabSection(tab, compactMode) {
  return `
    <section class="dashboard-tab-section ${compactMode ? "dashboard-tab-section-compact" : ""}" data-tab-id="${tab.id}">
      <div class="dashboard-tab-section-head">
        <div class="dashboard-tab-section-copy">
          <span class="dashboard-tab-section-dot" style="background:${escapeHtml(tab.color || "#0f766e")}"></span>
          <div>
            <h3>${escapeHtml(tab.name)}</h3>
            <p>${compactMode ? "Focused tab view." : "Section shown in long-form mode."}</p>
          </div>
        </div>
        <div class="dashboard-tab-section-actions">
          <button class="btn btn-ghost btn-sm" onclick="setActiveDashboardTab('${tab.id}')">Select</button>
          <button class="btn btn-ghost btn-sm" onclick="showEditTabModal('${tab.id}')">Edit</button>
        </div>
      </div>
      <div class="dashboard-board" data-tab-id="${tab.id}">
        ${tab.widgets.length
          ? tab.widgets.map(widgetId => buildDashboardWidget(tab.id, widgetId)).join("")
          : `<div class="card dashboard-widget dashboard-widget-empty-slot span-12">
               <div class="card-body dashboard-widget-body">
                 <div class="empty-state">
                   <h4>No widgets on this tab</h4>
                   <p>Add KPIs here to build the exact review surface you want.</p>
                 </div>
               </div>
             </div>`}
      </div>
    </section>`;
}

function buildDashboardWidget(tabId, widgetId) {
  const widget = dashboardWidgetById(widgetId);
  if (!widget) return "";

  const chartControl = widget.chartTypes.length
    ? `
      <select class="dashboard-widget-select" onchange="setWidgetChartType('${widget.id}', this.value)">
        ${widget.chartTypes.map(type => `
          <option value="${type}" ${getWidgetChartType(widget.id) === type ? "selected" : ""}>${type}</option>
        `).join("")}
      </select>`
    : "";

  return `
    <article class="card dashboard-widget span-${widget.span}" data-widget-id="${widget.id}" data-tab-id="${tabId}" draggable="true">
      <div class="card-header dashboard-widget-header">
        <div>
          <h3>${widget.title}</h3>
          <div class="dashboard-widget-subtitle">${widget.subtitle}</div>
        </div>
        <div class="dashboard-widget-actions">
          ${chartControl}
          <button class="btn btn-ghost btn-sm" onclick="openWidgetDrilldown('${widget.id}')">Drill</button>
          <button class="btn btn-ghost btn-sm" onclick="showMoveWidgetModal('${widget.id}')">Move</button>
          <button class="btn btn-ghost btn-sm" onclick="removeWidgetFromDashboard('${widget.id}')">Hide</button>
          <button class="dashboard-widget-grip" type="button" title="Drag to reorder">Drag</button>
        </div>
      </div>
      <div class="card-body dashboard-widget-body" id="dashboard-widget-${tabId}-${widget.id}">
        <div class="dashboard-widget-empty">Loading...</div>
      </div>
    </article>`;
}

function attachDashboardBoardHandlers() {
  document.querySelectorAll(".dashboard-widget").forEach(card => {
    card.addEventListener("dragstart", handleWidgetDragStart);
    card.addEventListener("dragend", handleWidgetDragEnd);
    card.addEventListener("dragover", handleWidgetDragOver);
    card.addEventListener("dragleave", handleWidgetDragLeave);
    card.addEventListener("drop", handleWidgetDrop);
  });
}

function handleWidgetDragStart(event) {
  const widgetId = event.currentTarget.dataset.widgetId;
  const tabId = event.currentTarget.dataset.tabId;
  dashboardState.dragging = { widgetId, tabId };
  event.dataTransfer.effectAllowed = "move";
  event.dataTransfer.setData("text/plain", widgetId);
  event.currentTarget.classList.add("is-dragging");
}

function handleWidgetDragEnd(event) {
  dashboardState.dragging = null;
  event.currentTarget.classList.remove("is-dragging");
  document.querySelectorAll(".dashboard-widget").forEach(card => card.classList.remove("is-drop-target"));
}

function handleWidgetDragOver(event) {
  event.preventDefault();
  const current = dashboardState.dragging;
  if (!current) return;
  const targetId = event.currentTarget.dataset.widgetId;
  if (current.widgetId !== targetId) {
    event.currentTarget.classList.add("is-drop-target");
  }
}

function handleWidgetDragLeave(event) {
  event.currentTarget.classList.remove("is-drop-target");
}

function handleWidgetDrop(event) {
  event.preventDefault();
  const current = dashboardState.dragging;
  if (!current) return;

  const targetWidgetId = event.currentTarget.dataset.widgetId;
  const targetTabId = event.currentTarget.dataset.tabId;
  event.currentTarget.classList.remove("is-drop-target");

  if (!targetWidgetId || current.widgetId === targetWidgetId) return;

  moveWidgetByDrag(current.widgetId, current.tabId, targetWidgetId, targetTabId);
}

function moveWidgetByDrag(sourceWidgetId, sourceTabId, targetWidgetId, targetTabId) {
  const config = dashboardState.config;
  if (!config) return;

  const sourceTab = config.tabs.find(tab => tab.id === sourceTabId);
  const targetTab = config.tabs.find(tab => tab.id === targetTabId);
  if (!sourceTab || !targetTab) return;

  sourceTab.widgets = sourceTab.widgets.filter(id => id !== sourceWidgetId);
  const targetIndex = targetTab.widgets.indexOf(targetWidgetId);
  if (targetIndex === -1) {
    targetTab.widgets.push(sourceWidgetId);
  } else {
    targetTab.widgets.splice(targetIndex, 0, sourceWidgetId);
  }

  persistDashboardConfig();
  renderDashboardScreen();
}

function populateDashboardWidgets() {
  const config = dashboardState.config;
  if (!config) return;

  config.tabs.forEach(tab => {
    tab.widgets.forEach(widgetId => {
      const widget = dashboardWidgetById(widgetId);
      if (!widget) return;
      const host = document.getElementById(`dashboard-widget-${tab.id}-${widget.id}`);
      if (!host) return;

      switch (widget.id) {
        case "brief":
          renderBriefWidget(host);
          break;
        case "priorityActions":
          renderPriorityActionsWidget(host);
          break;
        case "watchlist":
          renderWatchlistWidget(host);
          break;
        case "breaches":
          renderBreachesWidget(host);
          break;
        case "reviewCalendar":
          renderReviewCalendarWidget(host);
          break;
        case "limitExpiry":
          renderLimitExpiryWidget(host);
          break;
        case "reservationExpiries":
          renderReservationExpiriesWidget(host);
          break;
        case "ratingAlerts":
          renderRatingAlertsWidget(host);
          break;
        case "heatmap":
          renderHeatmapWidget(host);
          break;
        case "timeline":
          renderTimelineWidget(host, tab.id);
          break;
        case "breachMix":
          renderBreachMixWidget(host, tab.id);
          break;
        case "topUtil":
          renderTopUtilWidget(host, tab.id);
          break;
        case "health":
          renderHealthWidget(host, tab.id);
          break;
        case "countryExposure":
          renderCountryExposureWidget(host, tab.id);
          break;
        case "topExposure":
          renderTopExposureWidget(host, tab.id);
          break;
        case "ratingExposure":
          renderRatingExposureWidget(host, tab.id);
          break;
        case "tenorExposure":
          renderTenorExposureWidget(host, tab.id);
          break;
        default:
          host.innerHTML = `<div class="empty-state"><h4>Unavailable</h4><p>This widget is not wired yet.</p></div>`;
      }
    });
  });
}

function widgetBodyLoading(title = "Loading") {
  return `
    <div class="dashboard-widget-loading">
      <div class="dashboard-widget-skeleton dashboard-widget-skeleton-title"></div>
      <div class="dashboard-widget-skeleton"></div>
      <div class="dashboard-widget-skeleton dashboard-widget-skeleton-short"></div>
      <span>${title}</span>
    </div>`;
}

function renderBriefWidget(host) {
  if (dashboardState.workspaceLoading && !dashboardState.briefText) {
    host.innerHTML = widgetBodyLoading("Building morning brief...");
    return;
  }
  const text = dashboardState.briefText || "Generating morning brief...";
  host.innerHTML = `
    <div class="dashboard-brief-card">
      <div class="dashboard-brief-lead">${priorityLabel(dashboardState.workspace.kpis)}</div>
      <div class="dashboard-brief-text">${escapeHtml(text)}</div>
      <div class="dashboard-inline-actions">
        <button class="btn btn-secondary btn-sm" onclick="navigateTo('exposures')">Open Exposures</button>
        <button class="btn btn-secondary btn-sm" onclick="navigateTo('breaches')">Open Breaches</button>
      </div>
    </div>`;
}

function renderPriorityActionsWidget(host) {
  const workspace = dashboardState.workspace;
  if (dashboardState.workspaceLoading && !(workspace.kpis.open_breaches > 0)) {
    host.innerHTML = widgetBodyLoading("Reviewing priority actions...");
    return;
  }
  const actions = [];

  if (workspace.kpis.open_breaches > 0) {
    actions.push({
      label: `${workspace.kpis.open_breaches} breach${workspace.kpis.open_breaches === 1 ? "" : "es"} open`,
      detail: "Review exceptions before adding new credit.",
      onclick: "showBreachDrilldown()",
      tone: "negative",
    });
  }
  if ((workspace.kpis.overdue_reviews || 0) > 0) {
    actions.push({
      label: `${workspace.kpis.overdue_reviews} overdue review${workspace.kpis.overdue_reviews === 1 ? "" : "s"}`,
      detail: "Reviews are already past target date.",
      onclick: "showReviewDrilldown('overdue')",
      tone: "warning",
    });
  }
  if ((workspace.kpis.expiring_limits_count || 0) > 0) {
    actions.push({
      label: `${workspace.kpis.expiring_limits_count} limit${workspace.kpis.expiring_limits_count === 1 ? "" : "s"} expiring`,
      detail: "Renew or restructure near-term facilities.",
      onclick: "showLimitExpiryDrilldown()",
      tone: "warning",
    });
  }
  if ((workspace.kpis.rating_alert_count || 0) > 0) {
    actions.push({
      label: `${workspace.kpis.rating_alert_count} rating alert${workspace.kpis.rating_alert_count === 1 ? "" : "s"}`,
      detail: "Review watch status or recent rating changes.",
      onclick: "showRatingAlertDrilldown()",
      tone: "warning",
    });
  }

  if (!actions.length) {
    host.innerHTML = `<div class="empty-state"><h4>Portfolio looks steady</h4><p>No urgent workflow blockers are currently visible from the live signals.</p></div>`;
    return;
  }

  host.innerHTML = actions.map(item => `
    <button class="dashboard-list-item" onclick="${item.onclick}">
      <div class="dashboard-list-main">
        <div class="dashboard-list-title">${escapeHtml(item.label)}</div>
        <div class="dashboard-list-meta">${escapeHtml(item.detail)}</div>
      </div>
      <div class="dashboard-pill tone-${item.tone}">Open</div>
    </button>
  `).join("");
}

function renderWatchlistWidget(host) {
  const items = dashboardState.workspace.watchlist || [];
  if (dashboardState.workspaceLoading && !items.length) {
    host.innerHTML = widgetBodyLoading("Checking watchlist names...");
    return;
  }
  if (!items.length) {
    host.innerHTML = `<div class="empty-state"><h4>No watchlist names</h4><p>Portfolio watchlist coverage is currently clear.</p></div>`;
    return;
  }

  host.innerHTML = items.slice(0, 6).map(cp => `
    <button class="dashboard-list-item" onclick="navigateTo('counterparty-detail',{id:${cp.id}})">
      <div class="dashboard-list-main">
        <div class="dashboard-list-title">${escapeHtml(cp.legal_name || cp.short_name || "Unknown")}</div>
        <div class="dashboard-list-meta">${escapeHtml(cp.country_domicile || "Unknown domicile")} - ${fmtPct(cp.avg_utilisation_pct || 0)} util.</div>
      </div>
      <div class="dashboard-score tone-${healthTone(cp.credit_health_score)}">${cp.credit_health_score != null ? cp.credit_health_score.toFixed(0) : "-"}</div>
    </button>
  `).join("");
}

function renderBreachesWidget(host) {
  const items = dashboardState.workspace.breaches || [];
  if (dashboardState.workspaceLoading && !items.length) {
    host.innerHTML = widgetBodyLoading("Loading breach feed...");
    return;
  }
  if (!items.length) {
    host.innerHTML = `<div class="empty-state"><h4>No open breaches</h4><p>That is the state this dashboard should make obvious, not surprising.</p></div>`;
    return;
  }

  host.innerHTML = items.slice(0, 6).map(ex => `
    <button class="dashboard-list-item" onclick="navigateTo('breach-detail',{id:${ex.id}})">
      <div class="dashboard-list-main">
        <div class="dashboard-list-title">${escapeHtml(ex.counterparty_name || "Unknown counterparty")}</div>
        <div class="dashboard-list-meta">${escapeHtml(ex.excess_type || "Breach")} - ${fmtCurrency(ex.excess_amount)}</div>
      </div>
      <div class="dashboard-pill tone-negative">${escapeHtml(ex.status || "Open")}</div>
    </button>
  `).join("");
}

function renderReviewCalendarWidget(host) {
  const items = dashboardState.workspace.reviews || [];
  if (dashboardState.workspaceLoading && !items.length) {
    host.innerHTML = widgetBodyLoading("Loading review calendar...");
    return;
  }
  if (!items.length) {
    host.innerHTML = `<div class="empty-state"><h4>No review dates</h4><p>No review schedule was returned for the current dataset.</p></div>`;
    return;
  }

  host.innerHTML = items.slice(0, 6).map(item => `
    <button class="dashboard-list-item" onclick="navigateTo('counterparty-detail',{id:${item.id}})">
      <div class="dashboard-list-main">
        <div class="dashboard-list-title">${escapeHtml(item.legal_name || item.short_name || "Unknown")}</div>
        <div class="dashboard-list-meta">${item.review_overdue ? "Overdue" : `Due ${fmtDate(item.next_review_date)}`}</div>
      </div>
      <div class="dashboard-pill tone-${item.review_overdue ? "negative" : item.days_until_review <= 30 ? "warning" : "positive"}">
        ${item.review_overdue ? `${Math.abs(item.days_until_review)}d late` : `${item.days_until_review}d`}
      </div>
    </button>
  `).join("");
}

function renderLimitExpiryWidget(host) {
  const items = dashboardState.workspace.expiring_limits || [];
  if (dashboardState.workspaceLoading && !items.length) {
    host.innerHTML = widgetBodyLoading("Loading expiring limits...");
    return;
  }
  if (!items.length) {
    host.innerHTML = `<div class="empty-state"><h4>No expiring limits</h4><p>No open facilities are approaching expiry in the selected horizon.</p></div>`;
    return;
  }

  host.innerHTML = items.slice(0, 6).map(limit => `
    <button class="dashboard-list-item" onclick="showLimitDetailModal(${limit.id})">
      <div class="dashboard-list-main">
        <div class="dashboard-list-title">${escapeHtml(limit.counterparty_name || "Unknown counterparty")}</div>
        <div class="dashboard-list-meta">${escapeHtml(limit.limit_type || "Limit")} - expires ${fmtDate(limit.valid_to)}</div>
      </div>
      <div class="dashboard-pill tone-warning">${fmtPct(limit.utilisation_pct || limit.utilisation?.pct || 0)}</div>
    </button>
  `).join("");
}

function renderReservationExpiriesWidget(host) {
  const items = dashboardState.workspace.reservation_expiries || [];
  if (dashboardState.workspaceLoading && !items.length) {
    host.innerHTML = widgetBodyLoading("Loading reservations...");
    return;
  }
  if (!items.length) {
    host.innerHTML = `<div class="empty-state"><h4>No reservation expiries</h4><p>No active pre-deal holds are nearing expiry in the current horizon.</p></div>`;
    return;
  }

  host.innerHTML = items.slice(0, 6).map(item => `
    <button class="dashboard-list-item" onclick="showLimitDrilldown(${item.limit_id})">
      <div class="dashboard-list-main">
        <div class="dashboard-list-title">${escapeHtml(item.counterparty_name || item.deal_ref || "Reservation")}</div>
        <div class="dashboard-list-meta">${escapeHtml(item.deal_ref || item.reservation_ref || "Pre-deal reservation")} - expires ${fmtDate(item.expires_at)}</div>
      </div>
      <div class="dashboard-pill tone-warning">${item.hours_to_expiry != null ? `${Math.max(0, Math.round(item.hours_to_expiry))}h` : "Soon"}</div>
    </button>
  `).join("");
}

function renderRatingAlertsWidget(host) {
  const alerts = dashboardState.workspace.rating_alerts || [];
  if (dashboardState.workspaceLoading && !alerts.length) {
    host.innerHTML = widgetBodyLoading("Loading rating alerts...");
    return;
  }
  if (!alerts.length) {
    host.innerHTML = `<div class="empty-state"><h4>No rating alerts</h4><p>No recent watch or rating-change signals need immediate review.</p></div>`;
    return;
  }

  host.innerHTML = alerts.slice(0, 6).map(alert => `
    <button class="dashboard-list-item" onclick="navigateTo('counterparty-detail',{id:${alert.counterparty_id}})">
      <div class="dashboard-list-main">
        <div class="dashboard-list-title">${escapeHtml(alert.counterparty_name || alert.agency || "Rating alert")}</div>
        <div class="dashboard-list-meta">${escapeHtml(alert.rating || "-")} - ${escapeHtml(alert.alert_reason || alert.watch_status || "Review required")}</div>
      </div>
      <div class="dashboard-pill tone-warning">${escapeHtml(alert.watch_status || "Alert")}</div>
    </button>
  `).join("");
}

function renderHeatmapWidget(host) {
  const counterparties = dashboardState.workspace.heatmap.counterparties || [];
  if ((dashboardState.workspaceLoading || dashboardState.heatmapLoading) && !counterparties.length) {
    host.innerHTML = widgetBodyLoading("Loading utilisation heatmap...");
    return;
  }
  if (!counterparties.length) {
    host.innerHTML = `<div class="empty-state"><h4>No utilisation data</h4><p>There are no live limit stress points to visualise.</p></div>`;
    return;
  }

  host.innerHTML = counterparties.map(cp => `
    <div class="heatmap-row">
      <button class="heatmap-name heatmap-name-btn" onclick="showHeatmapCounterpartyDrilldown(${cp.id})">${escapeHtml(cp.name || "Unknown")}</button>
      <div class="heatmap-cells">
        ${(cp.limits || []).length
          ? (cp.limits || []).map(limit => {
              const pct = limit.utilisation_pct || 0;
              return `<button class="heatmap-cell tone-${utilTone(pct)}" onclick="showLimitDrilldown(${limit.limit_id})" title="${escapeHtml(limit.type || "Limit")}: ${pct.toFixed(0)}%">
                ${pct.toFixed(0)}
              </button>`;
            }).join("")
          : `<div class="heatmap-empty">No limits</div>`}
      </div>
    </div>
  `).join("");
}

function renderTimelineWidget(host, tabId) {
  const timeline = dashboardState.workspace.breach_timeline || { dates: [], counts: [] };
  if (dashboardState.workspaceLoading && !(timeline.dates || []).length) {
    host.innerHTML = widgetBodyLoading("Loading breach trend...");
    return;
  }
  if (!(timeline.dates || []).length) {
    host.innerHTML = `<div class="empty-state"><h4>No breach history</h4><p>No historical breaches were returned for the selected period.</p></div>`;
    return;
  }

  const canvasId = `dashboard-timeline-chart-${tabId}`;
  host.innerHTML = `<canvas id="${canvasId}" class="dashboard-chart-canvas"></canvas>`;
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const type = getWidgetChartType("timeline") || "bar";
  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};

  dashCharts[canvasId] = new Chart(ctx, {
    type,
    data: {
      labels: timeline.dates || [],
      datasets: [{
        label: "Breaches",
        data: timeline.counts || [],
        backgroundColor: "rgba(239, 68, 68, 0.68)",
        borderColor: "rgba(239, 68, 68, 1)",
        borderWidth: 2,
        borderRadius: 10,
        tension: 0.35,
        fill: type === "line",
      }],
    },
    options: chartOptions({
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: colors.textSecondary || "#64748b", maxTicksLimit: 6 }, grid: { color: colors.border || "#c9d6e5" } },
        y: { ticks: { color: colors.textSecondary || "#64748b", stepSize: 1 }, grid: { color: colors.border || "#c9d6e5" }, min: 0 },
      },
      onClick: (_, elements) => {
        if (!elements.length) return;
        const date = timeline.dates[elements[0].index];
        showTimelineDayDrilldown(date);
      },
    }),
  });
}

function renderBreachMixWidget(host, tabId) {
  const items = dashboardState.workspace.breach_mix || [];
  if (dashboardState.workspaceLoading && !items.length) {
    host.innerHTML = widgetBodyLoading("Loading breach mix...");
    return;
  }
  if (!items.length) {
    host.innerHTML = `<div class="empty-state"><h4>No breach mix</h4><p>No open exceptions are available to classify.</p></div>`;
    return;
  }

  const canvasId = `dashboard-breach-mix-chart-${tabId}`;
  host.innerHTML = `<canvas id="${canvasId}" class="dashboard-chart-canvas"></canvas>`;
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};
  const chartType = getWidgetChartType("breachMix") || "doughnut";

  dashCharts[canvasId] = new Chart(ctx, {
    type: chartType,
    data: {
      labels: items.map(item => item.label),
      datasets: [{
        data: items.map(item => item.count),
        backgroundColor: [colors.riskBreach || "#ef4444", colors.riskWarn || "#f59e0b", colors.riskCritical || "#7c3aed", colors.chart2 || "#a78bfa", colors.chart1 || "#06b6d4"],
        borderColor: colors.bgSecondary || "#e8eef6",
        borderWidth: 2,
      }],
    },
    options: chartOptions({
      plugins: { legend: { position: "bottom" } },
      onClick: (_, elements) => {
        if (!elements.length) return;
        const type = items[elements[0].index]?.label;
        showBreachDrilldown(type);
      },
    }),
  });
}

function renderTopUtilWidget(host, tabId) {
  const limits = dashboardState.workspace.top_utilisation || [];
  if (dashboardState.workspaceLoading && !limits.length) {
    host.innerHTML = widgetBodyLoading("Loading utilisation leaders...");
    return;
  }
  if (!limits.length) {
    host.innerHTML = `<div class="empty-state"><h4>No utilisation leaders</h4><p>No facilities are carrying material load.</p></div>`;
    return;
  }

  const canvasId = `dashboard-top-util-chart-${tabId}`;
  host.innerHTML = `<canvas id="${canvasId}" class="dashboard-chart-canvas"></canvas>`;
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const chartType = getWidgetChartType("topUtil") || "bar";

  dashCharts[canvasId] = new Chart(ctx, {
    type: chartType,
    data: {
      labels: limits.map(limit => truncate(limit.counterparty_name || "Unknown", 18)),
      datasets: [{
        label: "Utilisation %",
        data: limits.map(limit => limit.utilisation_pct || 0),
        backgroundColor: limits.map(limit => chartTone(limit.utilisation_pct || 0)),
        borderRadius: 10,
      }],
    },
    options: chartOptions({
      indexAxis: chartType === "bar" ? "y" : undefined,
      plugins: { legend: { display: chartType !== "bar" } },
      onClick: (_, elements) => {
        if (!elements.length) return;
        const row = limits[elements[0].index];
        showLimitDrilldown(row.limit_id);
      },
    }),
  });
}

function renderHealthWidget(host, tabId) {
  const counterparties = dashboardState.workspace.counterparties || [];
  if ((dashboardState.workspaceLoading || dashboardState.counterpartiesLoading) && !counterparties.length) {
    host.innerHTML = widgetBodyLoading("Loading health mix...");
    return;
  }
  if (!counterparties.length) {
    host.innerHTML = `<div class="empty-state"><h4>No health data</h4><p>No counterparties were returned for health scoring.</p></div>`;
    return;
  }

  const bands = { Healthy: 0, Watch: 0, Concern: 0, Critical: 0, Unknown: 0 };
  counterparties.forEach(cp => {
    const score = cp.credit_health_score;
    if (score == null) bands.Unknown += 1;
    else if (score >= 80) bands.Healthy += 1;
    else if (score >= 60) bands.Watch += 1;
    else if (score >= 40) bands.Concern += 1;
    else bands.Critical += 1;
  });

  const canvasId = `dashboard-health-chart-${tabId}`;
  host.innerHTML = `
    <canvas id="${canvasId}" class="dashboard-chart-canvas"></canvas>
    <div class="dashboard-health-legend">
      ${Object.entries(bands).map(([label, value]) => `
        <button class="dashboard-health-row dashboard-health-row-btn" onclick="showHealthDrilldown('${label}')">
          <span>${label}</span>
          <strong>${value}</strong>
        </button>
      `).join("")}
    </div>`;

  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};
  const chartType = getWidgetChartType("health") || "doughnut";

  dashCharts[canvasId] = new Chart(ctx, {
    type: chartType,
    data: {
      labels: Object.keys(bands),
      datasets: [{
        data: Object.values(bands),
        backgroundColor: [
          colors.riskSafe || "#22c55e",
          colors.riskWarn || "#f59e0b",
          colors.chart3 || "#f97316",
          colors.riskBreach || "#ef4444",
          colors.textMuted || "#64748b",
        ],
        borderColor: colors.bgSecondary || "#e8eef6",
        borderWidth: 2,
      }],
    },
    options: chartOptions({
      cutout: chartType === "bar" ? undefined : "68%",
      plugins: { legend: { display: chartType !== "bar" } },
      onClick: (_, elements) => {
        if (!elements.length) return;
        const label = Object.keys(bands)[elements[0].index];
        showHealthDrilldown(label);
      },
    }),
  });
}

function renderCountryExposureWidget(host, tabId) {
  const rows = dashboardState.workspace.country_exposure || [];
  if (dashboardState.workspaceLoading && !rows.length) {
    host.innerHTML = widgetBodyLoading("Loading country exposure...");
    return;
  }
  if (!rows.length) {
    host.innerHTML = `<div class="empty-state"><h4>No country exposure</h4><p>No country aggregation is currently available.</p></div>`;
    return;
  }

  const canvasId = `dashboard-country-exposure-chart-${tabId}`;
  host.innerHTML = `<canvas id="${canvasId}" class="dashboard-chart-canvas"></canvas>`;
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};
  const chartType = getWidgetChartType("countryExposure") || "bar";
  const sliced = rows.slice(0, 8);

  dashCharts[canvasId] = new Chart(ctx, {
    type: chartType,
    data: {
      labels: sliced.map(item => item.country || "Unknown"),
      datasets: [{
        label: "Net Exposure",
        data: sliced.map(item => Number(item.net_exposure || 0)),
        backgroundColor: [colors.chart1 || "#06b6d4", colors.chart2 || "#a78bfa", colors.chart3 || "#f97316", colors.chart4 || "#10b981", colors.chart5 || "#f43f5e", colors.chart6 || "#fbbf24", colors.riskWarn || "#f59e0b", colors.riskBreach || "#ef4444"],
        borderRadius: 10,
      }],
    },
    options: chartOptions({
      indexAxis: chartType === "bar" ? "y" : undefined,
      plugins: { legend: { display: chartType !== "bar" } },
      onClick: (_, elements) => {
        if (!elements.length) return;
        showCountryExposureDrilldown(sliced[elements[0].index].country);
      },
    }),
  });
}

function renderTopExposureWidget(host, tabId) {
  const rows = dashboardState.workspace.top_exposures || [];
  if (dashboardState.workspaceLoading && !rows.length) {
    host.innerHTML = widgetBodyLoading("Loading exposure concentration...");
    return;
  }
  if (!rows.length) {
    host.innerHTML = `<div class="empty-state"><h4>No exposure concentration</h4><p>No top net exposure rows were returned.</p></div>`;
    return;
  }

  const canvasId = `dashboard-top-exposure-chart-${tabId}`;
  host.innerHTML = `<canvas id="${canvasId}" class="dashboard-chart-canvas"></canvas>`;
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};
  const chartType = getWidgetChartType("topExposure") || "bar";
  const sliced = rows.slice(0, 8);

  dashCharts[canvasId] = new Chart(ctx, {
    type: chartType,
    data: {
      labels: sliced.map(row => truncate(row.legal_name || row.counterparty_name || "Unknown", 18)),
      datasets: [{
        label: "Net Exposure",
        data: sliced.map(row => Number(row.total_net_exposure || row.net_exposure || 0)),
        backgroundColor: [colors.chart1 || "#06b6d4", colors.chart2 || "#a78bfa", colors.chart3 || "#f97316", colors.chart4 || "#10b981", colors.chart5 || "#f43f5e"],
        borderRadius: 10,
      }],
    },
    options: chartOptions({
      indexAxis: chartType === "bar" ? "y" : undefined,
      plugins: { legend: { display: chartType !== "bar" } },
      onClick: (_, elements) => {
        if (!elements.length) return;
        const row = sliced[elements[0].index];
        if (row.counterparty_id) {
          navigateTo("counterparty-detail", { id: row.counterparty_id });
        }
      },
    }),
  });
}

function renderRatingExposureWidget(host, tabId) {
  const rows = dashboardState.workspace.rating_exposure || [];
  if (dashboardState.workspaceLoading && !rows.length) {
    host.innerHTML = widgetBodyLoading("Loading rating exposure...");
    return;
  }
  if (!rows.length) {
    host.innerHTML = `<div class="empty-state"><h4>No rating exposure</h4><p>No rated exposure rows are currently available.</p></div>`;
    return;
  }

  const canvasId = `dashboard-rating-exposure-chart-${tabId}`;
  const sliced = rows.slice(0, 8);
  const totalExposure = sliced.reduce((sum, row) => sum + Number(row.total_net_exposure || 0), 0);
  host.innerHTML = `
    <div class="dashboard-layered-chart-wrap">
      <canvas id="${canvasId}" class="dashboard-chart-canvas"></canvas>
      <div class="dashboard-layered-chart-center">
        <strong>${moneyShort(totalExposure)}</strong>
        <span>rated exposure</span>
      </div>
    </div>
    <div class="dashboard-health-legend">
      ${sliced.map(row => `
        <button class="dashboard-health-row dashboard-health-row-btn" onclick="showRatingExposureDrilldown('${escapeHtml(row.rating_band || "Unrated")}')">
          <span>${escapeHtml(row.rating_band || "Unrated")}</span>
          <strong>${moneyShort(row.total_net_exposure || 0)} / ${escapeHtml(row.counterparty_count || 0)} names</strong>
        </button>
      `).join("")}
    </div>`;
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};
  const bandColors = [
    colors.riskSafe || "#22c55e",
    colors.chart4 || "#10b981",
    colors.chart1 || "#06b6d4",
    colors.riskWarn || "#f59e0b",
    colors.chart3 || "#f97316",
    colors.riskBreach || "#ef4444",
    colors.riskCritical || "#7c3aed",
    colors.textMuted || "#64748b",
  ];

  dashCharts[canvasId] = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: sliced.map(row => row.rating_band || "Unrated"),
      datasets: [
        {
          label: "Net Exposure",
          data: sliced.map(row => Number(row.total_net_exposure || 0)),
          backgroundColor: bandColors,
          borderColor: colors.bgSecondary || "#e8eef6",
          borderWidth: 2,
          hoverOffset: 5,
          weight: 1.35,
        },
        {
          label: "Rating Names",
          data: sliced.map(row => Number(row.counterparty_count || 0)),
          backgroundColor: bandColors.map(color => `${color}99`),
          borderColor: colors.bgSecondary || "#e8eef6",
          borderWidth: 2,
          hoverOffset: 3,
          weight: 0.82,
        },
      ],
    },
    options: chartOptions({
      cutout: "58%",
      plugins: {
        legend: { position: "bottom" },
        tooltip: {
          callbacks: {
            label(context) {
              const label = context.label || "Rating";
              const datasetLabel = context.dataset.label || "";
              const value = Number(context.raw || 0);
              if (datasetLabel === "Net Exposure") {
                return `${label}: ${moneyShort(value)} exposure`;
              }
              return `${label}: ${value} rated name${value === 1 ? "" : "s"}`;
            },
          },
        },
      },
      onClick: (_, elements) => {
        if (!elements.length) return;
        showRatingExposureDrilldown(sliced[elements[0].index]?.rating_band || "Unrated");
      },
    }),
  });
}

function renderTenorExposureWidget(host, tabId) {
  const rows = dashboardState.workspace.tenor_exposure || [];
  if (dashboardState.workspaceLoading && !rows.length) {
    host.innerHTML = widgetBodyLoading("Loading tenor profile...");
    return;
  }
  if (!rows.length) {
    host.innerHTML = `<div class="empty-state"><h4>No tenor profile</h4><p>No bucketed exposure rows are currently available.</p></div>`;
    return;
  }

  const canvasId = `dashboard-tenor-exposure-chart-${tabId}`;
  host.innerHTML = `<canvas id="${canvasId}" class="dashboard-chart-canvas"></canvas>`;
  const ctx = document.getElementById(canvasId);
  if (!ctx) return;

  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};
  const chartType = getWidgetChartType("tenorExposure") || "bar";

  dashCharts[canvasId] = new Chart(ctx, {
    type: chartType,
    data: {
      labels: rows.map(row => row.bucket || row.time_bucket || "Unknown"),
      datasets: [{
        label: "Net Exposure",
        data: rows.map(row => Number(row.total_net_exposure || 0)),
        backgroundColor: [colors.chart4 || "#10b981", colors.chart1 || "#06b6d4", colors.chart2 || "#a78bfa", colors.chart3 || "#f97316", colors.chart6 || "#fbbf24"],
        borderRadius: 10,
        tension: 0.3,
      }],
    },
    options: chartOptions({
      plugins: { legend: { display: chartType !== "bar" } },
      onClick: (_, elements) => {
        if (!elements.length) return;
        const bucket = rows[elements[0].index]?.bucket || rows[elements[0].index]?.time_bucket;
        showTenorDrilldown(bucket);
      },
    }),
  });
}

function chartOptions(extra) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      tooltip: {
        callbacks: {
          label(context) {
            const value = context.parsed?.x ?? context.parsed?.y ?? context.parsed ?? 0;
            if (typeof value === "number" && Math.abs(value) >= 1000) {
              return `${context.dataset.label || ""} ${moneyShort(value)}`.trim();
            }
            return `${context.dataset.label || ""} ${value}`.trim();
          },
        },
      },
    },
    ...extra,
  };
}

function buildDashboardSubtitle(kpis, watchlist) {
  if (dashboardState.workspaceLoading) {
    return "Loading live portfolio signals and shaping the dashboard visuals.";
  }
  if ((kpis.open_breaches || 0) > 0) {
    return `${kpis.open_breaches} open breach${kpis.open_breaches === 1 ? "" : "es"} need attention before new risk is added.`;
  }
  if ((kpis.overdue_reviews || 0) > 0) {
    return `${kpis.overdue_reviews} review${kpis.overdue_reviews === 1 ? "" : "s"} are overdue and should be cleared before committee or trading activity accelerates.`;
  }
  if ((watchlist.length || 0) > 0) {
    return `${watchlist.length} watchlist name${watchlist.length === 1 ? "" : "s"} are being monitored across the portfolio.`;
  }
  return "No immediate pressure points detected. Use the workspace below to shape the view around your own credit review flow.";
}

function buildSignalPill(label, value) {
  return `
    <div class="dashboard-signal-pill">
      <span>${label}</span>
      <strong>${value}</strong>
    </div>`;
}

function buildHeroCallout(label, value, tone) {
  return `
    <div class="dashboard-hero-callout tone-${tone || "neutral"}">
      <span>${label}</span>
      <strong>${value}</strong>
    </div>`;
}

function buildMetricCard(label, value, note, onclick) {
  return `
    <button class="card dashboard-metric-card dashboard-metric-card-btn" onclick="${onclick}">
      <div class="dashboard-metric-label">${label}</div>
      <div class="dashboard-metric-value">${value}</div>
      <div class="dashboard-metric-note">${note}</div>
    </button>`;
}

function buildHeroTape(kpis) {
  const items = [
    { label: "Net exposure", value: moneyShort(kpis.total_net_exposure) },
    { label: "Open breaches", value: kpis.open_breaches ?? "-" },
    { label: "Avg utilisation", value: fmtCompactPct(kpis.avg_utilisation_pct) },
    { label: "Watchlist", value: kpis.watchlist_count ?? "-" },
    { label: "Reviews due", value: kpis.review_due_30d ?? "-" },
    { label: "Rating alerts", value: kpis.rating_alert_count ?? "-" },
  ];
  const repeated = items.concat(items);
  return `
    <div class="dashboard-hero-tape" aria-hidden="true">
      <div class="dashboard-hero-tape-track">
        ${repeated.map(item => `
          <span class="dashboard-hero-tape-pill">
            <small>${item.label}</small>
            <strong>${item.value}</strong>
          </span>
        `).join("")}
      </div>
    </div>`;
}

function riskPulseLabel(kpis) {
  if (dashboardState.workspaceLoading) return "Loading";
  if ((kpis.open_breaches || 0) > 0) return "Escalated";
  if ((kpis.overdue_reviews || 0) > 0) return "Reviews overdue";
  if ((kpis.watchlist_count || 0) > 0) return "Watch";
  return "Stable";
}

function priorityLabel(kpis) {
  if (dashboardState.workspaceLoading) return "Assessing";
  if ((kpis.open_breaches || 0) > 0) return "Resolve breaches";
  if ((kpis.overdue_reviews || 0) > 0) return "Clear overdue reviews";
  if ((kpis.avg_utilisation_pct || 0) >= 75) return "Review utilisation";
  return "Maintain coverage";
}

function coverageLabel(kpis) {
  if (dashboardState.workspaceLoading) return "Loading facilities";
  if ((kpis.active_limits || 0) === 0) return "No active limits";
  return `${kpis.active_limits || 0} live facilities`;
}

function riskToneFromUtil(value) {
  if (value == null) return "neutral";
  if (value >= 90) return "negative";
  if (value >= 75) return "warning";
  return "positive";
}

function healthTone(value) {
  if (value == null) return "neutral";
  if (value >= 70) return "positive";
  if (value >= 50) return "warning";
  return "negative";
}

function fmtCompactPct(value) {
  return value != null ? `${Number(value).toFixed(0)}%` : "-";
}

function moneyShort(value) {
  if (value == null) return "-";
  const numeric = Number(value || 0);
  const abs = Math.abs(numeric);
  if (abs >= 1e9) return `$${(numeric / 1e9).toFixed(1)}B`;
  if (abs >= 1e6) return `$${(numeric / 1e6).toFixed(0)}M`;
  if (abs >= 1e3) return `$${(numeric / 1e3).toFixed(0)}K`;
  return fmtCurrency(numeric);
}

function chartTone(value) {
  const colors = typeof getThemeColors === "function" ? getThemeColors() : {};
  if (value >= 100) return colors.riskCritical || "#7c3aed";
  if (value >= 90) return colors.riskBreach || "#ef4444";
  if (value >= 75) return colors.riskWarn || "#f59e0b";
  return colors.riskSafe || "#22c55e";
}

function utilTone(value) {
  if (value >= 100) return "critical";
  if (value >= 90) return "negative";
  if (value >= 75) return "warning";
  return "positive";
}

async function getDashboardBrief() {
  const targets = document.querySelectorAll("[id^='dashboard-widget-'][id$='-brief']");
  targets.forEach(el => {
    el.innerHTML = `
      <div class="dashboard-brief-card">
        <div class="dashboard-brief-lead">Refreshing morning brief</div>
        <div class="dashboard-brief-text">Pulling the latest portfolio narrative...</div>
      </div>`;
  });

  try {
    const cached = await api("GET", "/ai-assist/morning-brief").catch(() => null);
    if (cached && cached.brief) {
      dashboardState.briefText = cached.brief;
      renderDashboardScreen();
      return;
    }

    let text = "";
    await streamAI("/ai-assist/exposure-narrative", {}, chunk => {
      text += chunk;
      dashboardState.briefText = text;
      renderDashboardScreen();
    });

    if (!text) {
      dashboardState.briefText = "Brief unavailable. The narrative service returned no summary.";
      renderDashboardScreen();
    }
  } catch (error) {
    dashboardState.briefText = `Brief unavailable: ${error.message}`;
    renderDashboardScreen();
  }
}

function setDashboardViewMode(mode) {
  if (!dashboardState.config) return;
  dashboardState.config.viewMode = mode === "tabs" ? "tabs" : "long";
  persistDashboardConfig();
  renderDashboardScreen();
}

function toggleDashboardControls(forceOpen = null) {
  dashboardState.controlsOpen = typeof forceOpen === "boolean"
    ? forceOpen
    : !dashboardState.controlsOpen;
  renderDashboardScreen();
}

function setActiveDashboardTab(tabId) {
  if (!dashboardState.config || !dashboardState.config.tabs.some(tab => tab.id === tabId)) return;
  dashboardState.config.activeTabId = tabId;
  persistDashboardConfig();
  renderDashboardScreen();
}

function resetDashboardLayout() {
  dashboardState.config = normalizeDashboardConfig(defaultDashboardConfig());
  dashboardState.lastSaveJson = "";
  dashboardState.controlsOpen = false;
  persistDashboardConfig(true);
  renderDashboardScreen();
}

function createTabId(name) {
  const safe = String(name || "tab")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 20);
  const baseId = `tab-${safe || "custom"}`;
  const existingIds = new Set((dashboardState.config?.tabs || []).map(tab => tab.id));
  if (!existingIds.has(baseId)) return baseId;

  let suffix = 2;
  while (existingIds.has(`${baseId}-${suffix}`)) {
    suffix += 1;
  }
  return `${baseId}-${suffix}`;
}

function showAddTabModal() {
  dashboardState.controlsOpen = false;
  openModal(`
    <div class="modal" style="padding:0;max-width:520px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">Add Dashboard Tab</h2>
        <button class="btn btn-sm" onclick="closeModal()">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveNewDashboardTab(event)">
          <div class="form-group">
            <label class="form-label">Tab name</label>
            <input class="form-control" name="name" value="New Tab" required>
          </div>
          <div class="form-group" style="margin-top:12px">
            <label class="form-label">Tab color</label>
            <input class="form-control" type="color" name="color" value="#0f766e">
          </div>
          <div class="config-actions">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Create Tab</button>
          </div>
        </form>
      </div>
    </div>`);
}

function saveNewDashboardTab(event) {
  event.preventDefault();
  const fd = new FormData(event.target);
  const name = String(fd.get("name") || "New Tab").trim();
  const color = String(fd.get("color") || "#0f766e");
  const tabId = createTabId(name);

  dashboardState.config.tabs.push({
    id: tabId,
    name,
    color,
    widgets: [],
  });
  dashboardState.config.activeTabId = tabId;
  dashboardState.lastSaveJson = "";
  persistDashboardConfig(true);
  closeModal();
  renderDashboardScreen();
}

function showEditActiveTabModal() {
  showEditTabModal(currentDashboardTab().id);
}

function showEditTabModal(tabId) {
  const tab = dashboardState.config?.tabs?.find(item => item.id === tabId);
  if (!tab) return;
  dashboardState.controlsOpen = false;

  openModal(`
    <div class="modal" style="padding:0;max-width:520px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">Edit Dashboard Tab</h2>
        <button class="btn btn-sm" onclick="closeModal()">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveDashboardTabEdit(event, '${tab.id}')">
          <div class="form-group">
            <label class="form-label">Tab name</label>
            <input class="form-control" name="name" value="${escapeHtml(tab.name)}" required>
          </div>
          <div class="form-group" style="margin-top:12px">
            <label class="form-label">Tab color</label>
            <input class="form-control" type="color" name="color" value="${escapeHtml(tab.color || "#0f766e")}">
          </div>
          <div class="config-actions">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Tab</button>
          </div>
        </form>
      </div>
    </div>`);
}

function saveDashboardTabEdit(event, tabId) {
  event.preventDefault();
  const fd = new FormData(event.target);
  const tab = dashboardState.config.tabs.find(item => item.id === tabId);
  if (!tab) return;

  tab.name = String(fd.get("name") || tab.name).trim() || tab.name;
  tab.color = String(fd.get("color") || tab.color || "#0f766e");
  dashboardState.lastSaveJson = "";
  persistDashboardConfig(true);
  closeModal();
  renderDashboardScreen();
}

function showAddWidgetModal() {
  const widgets = availableWidgetCatalog();
  const activeTab = currentDashboardTab();
  dashboardState.controlsOpen = false;

  openModal(`
    <div class="modal" style="padding:0;max-width:720px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">Add KPI To ${escapeHtml(activeTab.name)}</h2>
        <button class="btn btn-sm" onclick="closeModal()">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        ${widgets.length ? `
          <div class="dashboard-widget-picker">
            ${widgets.map(widget => `
              <button class="dashboard-picker-card" onclick="addWidgetToActiveTab('${widget.id}')">
                <strong>${escapeHtml(widget.title)}</strong>
                <span>${escapeHtml(widget.subtitle)}</span>
              </button>
            `).join("")}
          </div>
        ` : `
          <div class="empty-state">
            <h4>All widgets are already in use</h4>
            <p>Move or hide a widget if you want to reorganize the workspace.</p>
          </div>
        `}
      </div>
    </div>`);
}

function addWidgetToActiveTab(widgetId) {
  const activeTab = currentDashboardTab();
  if (!activeTab || !dashboardWidgetById(widgetId)) return;
  if (findWidgetTab(widgetId)) return;

  activeTab.widgets.push(widgetId);
  dashboardState.lastSaveJson = "";
  persistDashboardConfig(true);
  closeModal();
  renderDashboardScreen();
}

async function seedDashboardShowcaseData() {
  if (dashboardState.demoSeedBusy) return;
  dashboardState.demoSeedBusy = true;
  renderDashboardScreen();

  try {
    const result = await api("POST", "/dashboard/demo-seed", {});
    dashboardState.controlsOpen = false;
    showToast(result?.message || "Showcase data loaded", "success");
    await loadDashboard();
  } catch (error) {
    showToast(`Could not load showcase data: ${error.message}`, "error");
  } finally {
    dashboardState.demoSeedBusy = false;
    renderDashboardScreen();
  }
}

function removeWidgetFromDashboard(widgetId) {
  const tab = findWidgetTab(widgetId);
  if (!tab) return;
  tab.widgets = tab.widgets.filter(id => id !== widgetId);
  dashboardState.lastSaveJson = "";
  persistDashboardConfig(true);
  renderDashboardScreen();
}

function showMoveWidgetModal(widgetId) {
  const widget = dashboardWidgetById(widgetId);
  const currentTab = findWidgetTab(widgetId);
  if (!widget || !currentTab) return;
  dashboardState.controlsOpen = false;

  openModal(`
    <div class="modal" style="padding:0;max-width:520px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">Move ${escapeHtml(widget.title)}</h2>
        <button class="btn btn-sm" onclick="closeModal()">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="moveWidgetToSelectedTab(event, '${widgetId}')">
          <div class="form-group">
            <label class="form-label">Target tab</label>
            <select class="form-control" name="tab_id">
              ${dashboardState.config.tabs.map(tab => `
                <option value="${tab.id}" ${tab.id === currentTab.id ? "selected" : ""}>${escapeHtml(tab.name)}</option>
              `).join("")}
            </select>
          </div>
          <div class="config-actions">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Move Widget</button>
          </div>
        </form>
      </div>
    </div>`);
}

function moveWidgetToSelectedTab(event, widgetId) {
  event.preventDefault();
  const fd = new FormData(event.target);
  const targetTabId = String(fd.get("tab_id") || "");
  const sourceTab = findWidgetTab(widgetId);
  const targetTab = dashboardState.config.tabs.find(tab => tab.id === targetTabId);
  if (!sourceTab || !targetTab) return;

  sourceTab.widgets = sourceTab.widgets.filter(id => id !== widgetId);
  if (!targetTab.widgets.includes(widgetId)) {
    targetTab.widgets.push(widgetId);
  }
  dashboardState.config.activeTabId = targetTab.id;
  dashboardState.lastSaveJson = "";
  persistDashboardConfig(true);
  closeModal();
  renderDashboardScreen();
}

function openWidgetDrilldown(widgetId) {
  switch (widgetId) {
    case "watchlist":
      showWatchlistDrilldown();
      break;
    case "breaches":
    case "breachMix":
    case "timeline":
      showBreachDrilldown();
      break;
    case "reviewCalendar":
      showReviewDrilldown("all");
      break;
    case "limitExpiry":
    case "topUtil":
      showLimitExpiryDrilldown();
      break;
    case "ratingAlerts":
      showRatingAlertDrilldown();
      break;
    case "reservationExpiries":
      showReservationExpiryDrilldown();
      break;
    case "countryExposure":
      showCountryExposureDrilldown();
      break;
    case "topExposure":
      showTopExposureDrilldown();
      break;
    case "ratingExposure":
      showRatingExposureDrilldown();
      break;
    case "tenorExposure":
      showTenorDrilldown();
      break;
    case "heatmap":
      showHeatmapDrilldown();
      break;
    case "health":
      showHealthDrilldown();
      break;
    default:
      showToast("This widget does not have a separate drill-down panel.", "info");
  }
}

function dashboardModalShell(title, bodyHtml, actionHtml = "") {
  openModal(`
    <div class="modal" style="padding:0;max-width:920px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">${title}</h2>
        <button class="btn btn-sm" onclick="closeModal()">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        ${bodyHtml}
        ${actionHtml ? `<div class="config-actions">${actionHtml}</div>` : ""}
      </div>
    </div>`);
}

function showWatchlistDrilldown() {
  const rows = dashboardState.workspace.watchlist || [];
  dashboardModalShell(
    "Watchlist Drill-Down",
    rows.length
      ? `<div class="dashboard-drill-list">${rows.map(cp => `
          <button class="dashboard-list-item" onclick="navigateTo('counterparty-detail',{id:${cp.id}});closeModal();">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(cp.legal_name || "Unknown")}</div>
              <div class="dashboard-list-meta">${escapeHtml(cp.country_domicile || "-")} - ${fmtPct(cp.avg_utilisation_pct || 0)} util.</div>
            </div>
            <div class="dashboard-score tone-${healthTone(cp.credit_health_score)}">${cp.credit_health_score != null ? cp.credit_health_score.toFixed(0) : "-"}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No watchlist items</h4><p>There are no current watchlist names.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('counterparties');closeModal();">Open Counterparties</button>`
  );
}

function showBreachDrilldown(typeFilter = "") {
  const rows = (dashboardState.workspace.breaches || []).filter(item => !typeFilter || item.excess_type === typeFilter);
  dashboardModalShell(
    typeFilter ? `Breaches: ${escapeHtml(typeFilter)}` : "Open Breaches",
    rows.length
      ? `<div class="dashboard-drill-list">${rows.map(ex => `
          <button class="dashboard-list-item" onclick="navigateTo('breach-detail',{id:${ex.id}});closeModal();">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(ex.counterparty_name || "Unknown")}</div>
              <div class="dashboard-list-meta">${escapeHtml(ex.excess_type || "Breach")} - ${fmtCurrency(ex.excess_amount)} - ${fmtDate(ex.excess_at_datetime)}</div>
            </div>
            <div class="dashboard-pill tone-negative">${escapeHtml(ex.status || "Open")}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No matching breaches</h4><p>There are no open breaches for this selection.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('breaches');closeModal();">Open Breach Inbox</button>`
  );
}

function showReviewDrilldown(mode = "all") {
  const rows = (dashboardState.workspace.reviews || []).filter(item => {
    if (mode === "overdue") return item.review_overdue;
    return true;
  });
  dashboardModalShell(
    mode === "overdue" ? "Overdue Reviews" : "Review Calendar",
    rows.length
      ? `<div class="dashboard-drill-list">${rows.map(item => `
          <button class="dashboard-list-item" onclick="navigateTo('counterparty-detail',{id:${item.id}});closeModal();">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(item.legal_name || "Unknown")}</div>
              <div class="dashboard-list-meta">${item.review_overdue ? "Overdue" : `Due ${fmtDate(item.next_review_date)}`}</div>
            </div>
            <div class="dashboard-pill tone-${item.review_overdue ? "negative" : item.days_until_review <= 30 ? "warning" : "positive"}">
              ${item.review_overdue ? `${Math.abs(item.days_until_review)}d late` : `${item.days_until_review}d`}
            </div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No review items</h4><p>No review schedule items matched this filter.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('counterparties');closeModal();">Open Counterparties</button>`
  );
}

function showLimitExpiryDrilldown() {
  const rows = dashboardState.workspace.expiring_limits || [];
  dashboardModalShell(
    "Expiring Limits",
    rows.length
      ? `<div class="dashboard-drill-list">${rows.map(limit => `
          <button class="dashboard-list-item" onclick="showLimitDetailModal(${limit.id})">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(limit.counterparty_name || "Unknown")}</div>
              <div class="dashboard-list-meta">${escapeHtml(limit.limit_type || "Limit")} - expires ${fmtDate(limit.valid_to)}</div>
            </div>
            <div class="dashboard-pill tone-warning">${fmtPct(limit.utilisation_pct || limit.utilisation?.pct || 0)}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No expiring limits</h4><p>No open facilities are approaching expiry.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('limits');closeModal();">Open Limits</button>`
  );
}

function showRatingAlertDrilldown() {
  const rows = dashboardState.workspace.rating_alerts || [];
  dashboardModalShell(
    "Rating Alerts",
    rows.length
      ? `<div class="dashboard-drill-list">${rows.map(alert => `
          <button class="dashboard-list-item" onclick="navigateTo('counterparty-detail',{id:${alert.counterparty_id}});closeModal();">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(alert.counterparty_name || "Unknown")}</div>
              <div class="dashboard-list-meta">${escapeHtml(alert.rating || "-")} - ${escapeHtml(alert.alert_reason || alert.watch_status || "Alert")}</div>
            </div>
            <div class="dashboard-pill tone-warning">${escapeHtml(alert.watch_status || "Alert")}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No rating alerts</h4><p>No current alerts require review.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('counterparties');closeModal();">Open Counterparties</button>`
  );
}

function showReservationExpiryDrilldown() {
  const rows = dashboardState.workspace.reservation_expiries || [];
  dashboardModalShell(
    "Reservation Expiries",
    rows.length
      ? `<div class="dashboard-drill-list">${rows.map(item => `
          <button class="dashboard-list-item" onclick="showLimitDrilldown(${item.limit_id})">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(item.counterparty_name || item.deal_ref || "Reservation")}</div>
              <div class="dashboard-list-meta">${escapeHtml(item.deal_ref || item.reservation_ref || "Pre-deal reservation")} - ${fmtCurrency(item.amount || 0, item.currency || "USD")} - expires ${fmtDate(item.expires_at)}</div>
            </div>
            <div class="dashboard-pill tone-warning">${item.hours_to_expiry != null ? `${Math.max(0, Math.round(item.hours_to_expiry))}h` : "Soon"}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No reservation expiries</h4><p>No active reservations are close to expiry.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('limits');closeModal();">Open Limits</button>`
  );
}

function showCountryExposureDrilldown(country = "") {
  const rows = dashboardState.workspace.country_exposure || [];
  const selected = country ? rows.find(item => item.country === country) : null;
  const counterparties = dashboardState.workspace.counterparties || [];
  const matches = country
    ? counterparties.filter(cp => cp.country_risk === country || cp.country_domicile === country || cp.country_ppob === country)
    : [];

  dashboardModalShell(
    country ? `Country Exposure: ${escapeHtml(country)}` : "Country Exposure",
    country
      ? `
        <div class="dashboard-drill-summary">
          <div class="dashboard-mini-stat">
            <span>Country</span>
            <strong>${escapeHtml(country)}</strong>
          </div>
          <div class="dashboard-mini-stat">
            <span>Net exposure</span>
            <strong>${moneyShort(selected?.net_exposure || 0)}</strong>
          </div>
        </div>
        <div class="dashboard-drill-list">
          ${matches.length ? matches.map(cp => `
            <button class="dashboard-list-item" onclick="navigateTo('counterparty-detail',{id:${cp.id}});closeModal();">
              <div class="dashboard-list-main">
                <div class="dashboard-list-title">${escapeHtml(cp.legal_name || "Unknown")}</div>
                <div class="dashboard-list-meta">${escapeHtml(cp.country_domicile || "-")} - ${fmtPct(cp.avg_utilisation_pct || 0)} util.</div>
              </div>
              <div class="dashboard-score tone-${healthTone(cp.credit_health_score)}">${cp.credit_health_score != null ? cp.credit_health_score.toFixed(0) : "-"}</div>
            </button>
          `).join("") : `<div class="empty-state"><p>No counterparties were matched to this country.</p></div>`}
        </div>`
      : `
        <div class="dashboard-drill-list">
          ${rows.map(item => `
            <button class="dashboard-list-item" onclick="showCountryExposureDrilldown('${escapeHtml(item.country || "Unknown")}')">
              <div class="dashboard-list-main">
                <div class="dashboard-list-title">${escapeHtml(item.country || "Unknown")}</div>
                <div class="dashboard-list-meta">Net exposure by country</div>
              </div>
              <div class="dashboard-pill tone-${item.net_exposure > 0 ? "warning" : "positive"}">${moneyShort(item.net_exposure || 0)}</div>
            </button>
          `).join("")}
        </div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('exposures');closeModal();">Open Exposures</button>`
  );
}

function showTopExposureDrilldown() {
  const rows = dashboardState.workspace.top_exposures || [];
  dashboardModalShell(
    "Top Net Exposures",
    rows.length
      ? `<div class="dashboard-drill-list">${rows.map(row => `
          <button class="dashboard-list-item" onclick="navigateTo('counterparty-detail',{id:${row.counterparty_id}});closeModal();">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(row.legal_name || row.counterparty_name || "Unknown")}</div>
              <div class="dashboard-list-meta">Gross ${moneyShort(row.total_gross_exposure || row.gross_exposure || 0)}</div>
            </div>
            <div class="dashboard-pill tone-warning">${moneyShort(row.total_net_exposure || row.net_exposure || 0)}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No top exposure rows</h4><p>No current top concentration rows were returned.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('exposures');closeModal();">Open Exposures</button>`
  );
}

function showRatingExposureDrilldown(ratingBand = "") {
  const rows = dashboardState.workspace.rating_exposure || [];
  const filtered = ratingBand
    ? rows.filter(row => (row.rating_band || "Unrated") === ratingBand)
    : rows;

  dashboardModalShell(
    ratingBand ? `Rating Exposure: ${escapeHtml(ratingBand)}` : "Credit Exposure By Rating",
    filtered.length
      ? `<div class="dashboard-drill-list">${filtered.map(row => `
          <button class="dashboard-list-item" onclick="navigateTo('ratings');closeModal();">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(row.rating_band || "Unrated")}</div>
              <div class="dashboard-list-meta">
                ${escapeHtml(row.counterparty_count || 0)} counterparties - ${fmtPct(row.pct_of_total || 0)} of total exposure
                ${(row.ratings || []).length ? ` - ${(row.ratings || []).slice(0, 3).map(item => `${escapeHtml(item.rating)} (${escapeHtml(item.count)})`).join(", ")}` : ""}
              </div>
            </div>
            <div class="dashboard-pill tone-warning">${moneyShort(row.total_net_exposure || 0)}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No rating exposure</h4><p>No exposure rows matched this rating band.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('ratings');closeModal();">Open Ratings</button>`
  );
}

function showTenorDrilldown(bucket = "") {
  const rows = dashboardState.workspace.tenor_exposure || [];
  const filtered = bucket ? rows.filter(row => (row.bucket || row.time_bucket) === bucket) : rows;
  dashboardModalShell(
    bucket ? `Tenor Bucket: ${escapeHtml(bucket)}` : "Tenor Exposure",
    filtered.length
      ? `<div class="dashboard-drill-list">${filtered.map(row => `
          <button class="dashboard-list-item" onclick="navigateTo('exposures');closeModal();">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(row.bucket || row.time_bucket || "Unknown")}</div>
              <div class="dashboard-list-meta">Portfolio net exposure in this maturity bucket</div>
            </div>
            <div class="dashboard-pill tone-warning">${moneyShort(row.total_net_exposure || 0)}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No tenor rows</h4><p>No tenor buckets were available.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('exposures');closeModal();">Open Exposures</button>`
  );
}

function showHealthDrilldown(label = "") {
  const counterparties = dashboardState.workspace.counterparties || [];
  const filtered = counterparties.filter(cp => {
    const score = cp.credit_health_score;
    const band = score == null
      ? "Unknown"
      : score >= 80
        ? "Healthy"
        : score >= 60
          ? "Watch"
          : score >= 40
            ? "Concern"
            : "Critical";
    return !label || band === label;
  });

  dashboardModalShell(
    label ? `Health Band: ${escapeHtml(label)}` : "Credit Health Mix",
    filtered.length
      ? `<div class="dashboard-drill-list">${filtered.map(cp => `
          <button class="dashboard-list-item" onclick="navigateTo('counterparty-detail',{id:${cp.id}});closeModal();">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(cp.legal_name || "Unknown")}</div>
              <div class="dashboard-list-meta">${escapeHtml(cp.status || "Active")} - ${fmtPct(cp.avg_utilisation_pct || 0)} util.</div>
            </div>
            <div class="dashboard-score tone-${healthTone(cp.credit_health_score)}">${cp.credit_health_score != null ? cp.credit_health_score.toFixed(0) : "-"}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No counterparties</h4><p>No counterparties matched this health band.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('counterparties');closeModal();">Open Counterparties</button>`
  );
}

function showHeatmapDrilldown() {
  const rows = dashboardState.workspace.heatmap.counterparties || [];
  dashboardModalShell(
    "Utilisation Heatmap",
    rows.length
      ? `<div class="dashboard-drill-list">${rows.map(cp => `
          <button class="dashboard-list-item" onclick="showHeatmapCounterpartyDrilldown(${cp.id})">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(cp.name || "Unknown")}</div>
              <div class="dashboard-list-meta">${(cp.limits || []).length} limit${(cp.limits || []).length === 1 ? "" : "s"} in the heatmap</div>
            </div>
            <div class="dashboard-pill tone-${healthTone(cp.credit_health_score)}">${cp.credit_health_score != null ? cp.credit_health_score.toFixed(0) : "-"}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No heatmap rows</h4><p>No utilisation heatmap data was returned.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('limits');closeModal();">Open Limits</button>`
  );
}

function showHeatmapCounterpartyDrilldown(counterpartyId) {
  const cp = (dashboardState.workspace.heatmap.counterparties || []).find(item => item.id === counterpartyId);
  if (!cp) return;

  dashboardModalShell(
    `Heatmap Detail: ${escapeHtml(cp.name || "Counterparty")}`,
    `
      <div class="dashboard-drill-list">
        ${(cp.limits || []).map(limit => `
          <button class="dashboard-list-item" onclick="showLimitDrilldown(${limit.limit_id})">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(limit.type || "Limit")} - ${escapeHtml(limit.kind || limit.limit_kind || "")}</div>
              <div class="dashboard-list-meta">${fmtCurrency(limit.used_amount || 0, limit.currency || "USD")} used of ${fmtCurrency(limit.limit_amount || 0, limit.currency || "USD")}</div>
            </div>
            <div class="dashboard-pill tone-${utilTone(limit.utilisation_pct || 0)}">${fmtCompactPct(limit.utilisation_pct || 0)}</div>
          </button>
        `).join("")}
      </div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('counterparty-detail',{id:${cp.id}});closeModal();">Open Counterparty</button>`
  );
}

function showTimelineDayDrilldown(date) {
  const rows = (dashboardState.workspace.breaches || []).filter(item => String(item.excess_at_datetime || "").slice(0, 10) === String(date || ""));
  dashboardModalShell(
    `Breaches On ${escapeHtml(date || "Selected Day")}`,
    rows.length
      ? `<div class="dashboard-drill-list">${rows.map(ex => `
          <button class="dashboard-list-item" onclick="navigateTo('breach-detail',{id:${ex.id}});closeModal();">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(ex.counterparty_name || "Unknown")}</div>
              <div class="dashboard-list-meta">${escapeHtml(ex.excess_type || "Breach")} - ${fmtCurrency(ex.excess_amount)}</div>
            </div>
            <div class="dashboard-pill tone-negative">${escapeHtml(ex.status || "Open")}</div>
          </button>
        `).join("")}</div>`
      : `<div class="empty-state"><h4>No breaches on this day</h4><p>The selected day has no breach rows in the currently loaded data.</p></div>`,
    `<button type="button" class="btn btn-secondary" onclick="navigateTo('breaches');closeModal();">Open Breach Inbox</button>`
  );
}

async function showLimitDrilldown(limitId) {
  try {
    const limit = await api("GET", `/limits/${limitId}`);
    dashboardModalShell(
      `Limit ${limit.id}`,
      `
        <div class="dashboard-drill-summary">
          <div class="dashboard-mini-stat"><span>Type</span><strong>${escapeHtml(limit.limit_type || "-")}</strong></div>
          <div class="dashboard-mini-stat"><span>Kind</span><strong>${escapeHtml(limit.limit_kind || "-")}</strong></div>
          <div class="dashboard-mini-stat"><span>Utilisation</span><strong>${fmtPct(limit.utilisation?.pct || 0)}</strong></div>
          <div class="dashboard-mini-stat"><span>Headroom</span><strong>${fmtCurrency(limit.utilisation?.available || 0, limit.currency || "USD")}</strong></div>
        </div>
        <div class="dashboard-drill-list">
          <div class="dashboard-list-item">
            <div class="dashboard-list-main">
              <div class="dashboard-list-title">${escapeHtml(limit.counterparty_name || "Unknown counterparty")}</div>
              <div class="dashboard-list-meta">${fmtCurrency(limit.used_amount || 0, limit.currency || "USD")} used of ${fmtCurrency(limit.limit_amount || 0, limit.currency || "USD")}</div>
            </div>
            <div class="dashboard-pill tone-${utilTone(limit.utilisation?.pct || 0)}">${fmtPct(limit.utilisation?.pct || 0)}</div>
          </div>
        </div>`,
      `<button type="button" class="btn btn-secondary" onclick="navigateTo('counterparty-detail',{id:${limit.counterparty_id}});closeModal();">Open Counterparty</button>`
    );
  } catch (error) {
    showToast(`Could not load limit detail: ${error.message}`, "error");
  }
}

async function showLimitDetailModal(limitId) {
  closeModal();
  await showLimitDrilldown(limitId);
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

function dashboardGearIcon() {
  return `
    <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <circle cx="12" cy="12" r="3.2"></circle>
      <path d="M19.4 15a1.7 1.7 0 0 0 .34 1.87l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.7 1.7 0 0 0-1.87-.34 1.7 1.7 0 0 0-1.04 1.56V21a2 2 0 1 1-4 0v-.08a1.7 1.7 0 0 0-1.04-1.56 1.7 1.7 0 0 0-1.87.34l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.7 1.7 0 0 0 4.6 15a1.7 1.7 0 0 0-1.56-1.04H3a2 2 0 1 1 0-4h.08A1.7 1.7 0 0 0 4.64 8.4a1.7 1.7 0 0 0-.34-1.87l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.7 1.7 0 0 0 9 4.04a1.7 1.7 0 0 0 1.04-1.56V2.4a2 2 0 1 1 4 0v.08A1.7 1.7 0 0 0 15.08 4a1.7 1.7 0 0 0 1.87-.34l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.7 1.7 0 0 0-.34 1.87A1.7 1.7 0 0 0 21 9.96h.08a2 2 0 1 1 0 4H21A1.7 1.7 0 0 0 19.4 15z"></path>
    </svg>`;
}
