/* ============================================================================
   MVT-Credit - executive-dashboard.js
   Executive oversight dashboard with visual CRO summaries and drill-downs.
   ============================================================================ */

screenLoaders["executive-dashboard"] = loadExecutiveDashboard;

const EXECUTIVE_WORKSPACE_CACHE_KEY = "executive-dashboard:workspace";
const EXECUTIVE_WORKSPACE_TTL_MS = 120000;

const executiveDashboardState = {
  workspace: null,
  briefingText: "",
  briefingMode: "morning",
  briefingLoading: false,
  charts: [],
};

function executiveSafe(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function executiveWorkspace() {
  return executiveDashboardState.workspace || { kpis: {}, datasets: {} };
}

function executiveDataset(key, fallback) {
  return executiveWorkspace().datasets?.[key] || fallback;
}

function executiveMoney(value, currency = "USD") {
  return value == null ? "-" : fmtCurrency(value, currency);
}

function executiveMoneyShort(value) {
  if (value == null || !Number.isFinite(Number(value))) return "-";
  const amount = Number(value);
  const abs = Math.abs(amount);
  if (abs >= 1000000000) return `$${(amount / 1000000000).toFixed(1)}bn`;
  if (abs >= 1000000) return `$${(amount / 1000000).toFixed(1)}m`;
  if (abs >= 1000) return `$${(amount / 1000).toFixed(1)}k`;
  return executiveMoney(amount);
}

function executiveEmpty(message) {
  return `<div class="executive-empty">${executiveSafe(message)}</div>`;
}

function executiveList(items, renderer, emptyMessage) {
  if (!items?.length) return executiveEmpty(emptyMessage);
  return `<div class="executive-list">${items.map(renderer).join("")}</div>`;
}

function executiveDestroyCharts() {
  executiveDashboardState.charts.forEach(chart => {
    try {
      chart.destroy();
    } catch (_) {
      /* ignore chart disposal issues */
    }
  });
  executiveDashboardState.charts = [];
}

function executiveRegisterChart(chart) {
  if (chart) executiveDashboardState.charts.push(chart);
}

function executiveReviewSummary() {
  const reviews = executiveDataset("reviews_due", { counts: {}, overdue: [], upcoming: [] });
  return {
    overdueCount: reviews?.counts?.overdue || 0,
    dueSoonCount: reviews?.counts?.due_within_30d || 0,
    items: [...(reviews.overdue || []), ...(reviews.upcoming || [])].slice(0, 4),
  };
}

function executiveSignalSummary() {
  const ratings = executiveDataset("ratings_alerts", { count: 0, items: [] });
  const expiring = executiveDataset("expiring_limits", { count: 0, items: [] });
  const reviews = executiveReviewSummary();

  return {
    ratingsCount: ratings.count || (ratings.items || []).length || 0,
    ratingsItems: (ratings.items || []).slice(0, 3),
    expiringCount: expiring.count || (expiring.items || []).length || 0,
    expiringItems: (expiring.items || []).slice(0, 3),
    overdueReviewCount: reviews.overdueCount,
    dueSoonReviewCount: reviews.dueSoonCount,
    reviewItems: reviews.items,
  };
}

function executiveRiskPosture(kpis, pendingApprovals, signals) {
  const openBreaches = kpis.open_breaches || 0;
  const watchlistCount = kpis.watchlist_count || 0;
  const escalationCount = pendingApprovals.escalation_required_count || 0;
  const attentionTotal =
    openBreaches +
    escalationCount +
    signals.ratingsCount +
    signals.overdueReviewCount +
    signals.expiringCount;

  if (openBreaches >= 3 || escalationCount >= 2) {
    return {
      label: "High attention",
      tone: "risk",
      detail: `${attentionTotal} items need active CRO oversight.`,
    };
  }
  if (openBreaches > 0 || signals.ratingsCount > 0 || signals.overdueReviewCount > 0) {
    return {
      label: "Elevated monitoring",
      tone: "warn",
      detail: `${attentionTotal} live risk signals across breaches, ratings, and reviews.`,
    };
  }
  return {
    label: watchlistCount > 0 ? "Stable with watchlist" : "Stable",
    tone: watchlistCount > 0 ? "watch" : "positive",
    detail: watchlistCount > 0
      ? `${watchlistCount} watchlist names remain under observation.`
      : "No immediate breach or escalation pressure is visible.",
  };
}

function executiveSignalPill(label, value, tone = "") {
  return `
    <div class="executive-signal-pill tone-${executiveSafe(tone)}">
      <span>${executiveSafe(label)}</span>
      <strong>${executiveSafe(value)}</strong>
    </div>
  `;
}

function executiveHeroMetric(label, value, note, tone = "") {
  return `
    <div class="executive-hero-metric tone-${executiveSafe(tone)}">
      <span>${executiveSafe(label)}</span>
      <strong>${executiveSafe(value)}</strong>
      <small>${executiveSafe(note)}</small>
    </div>
  `;
}

function executiveKpiCard(label, value, note, tone = "", action = "") {
  const tag = action ? "button" : "article";
  const attrs = action
    ? `type="button" class="executive-kpi-card tone-${executiveSafe(tone)} is-clickable" onclick="${action}"`
    : `class="executive-kpi-card tone-${executiveSafe(tone)}"`;
  return `
    <${tag} ${attrs}>
      <div class="executive-kpi-label">${executiveSafe(label)}</div>
      <div class="executive-kpi-value">${executiveSafe(value)}</div>
      <div class="executive-kpi-note">${executiveSafe(note)}</div>
    </${tag}>
  `;
}

function executiveSummaryTile(label, value, note, action) {
  return `
    <button type="button" class="executive-summary-tile" onclick="${action}">
      <span>${executiveSafe(label)}</span>
      <strong>${executiveSafe(value)}</strong>
      <small>${executiveSafe(note)}</small>
    </button>
  `;
}

function executiveQuickAction(label, detail, action, tone = "") {
  return `
    <button type="button" class="executive-quick-action tone-${executiveSafe(tone)}" onclick="${action}">
      <strong>${executiveSafe(label)}</strong>
      <span>${executiveSafe(detail)}</span>
    </button>
  `;
}

function executivePreviewKpi(label, value, tone = "") {
  return `
    <div class="executive-preview-kpi tone-${executiveSafe(tone)}">
      <span>${executiveSafe(label)}</span>
      <strong>${executiveSafe(value)}</strong>
    </div>
  `;
}

function executivePreviewBar(label, value, pct) {
  return `
    <div class="executive-preview-bar-row">
      <div class="executive-preview-bar-copy">
        <span>${executiveSafe(label)}</span>
        <strong>${executiveSafe(value)}</strong>
      </div>
      <div class="executive-preview-bar-track"><span style="width:${Math.max(8, Math.min(Number(pct || 0), 100))}%"></span></div>
    </div>
  `;
}

function executivePreviewDonut(label, pct, note, tone = "accent") {
  const normalized = Math.max(0, Math.min(Number(pct || 0), 100));
  return `
    <div class="executive-preview-donut-card tone-${executiveSafe(tone)}">
      <div class="executive-preview-donut" style="--pct:${normalized}">
        <div class="executive-preview-donut-core">
          <strong>${executiveSafe(fmtPct(normalized))}</strong>
          <span>${executiveSafe(label)}</span>
        </div>
      </div>
      <small>${executiveSafe(note)}</small>
    </div>
  `;
}

function executivePreviewSparkline(values, label) {
  const points = (values || []).map(value => Number(value || 0));
  const safePoints = points.length ? points : [20, 35, 28, 42, 38, 54];
  const max = Math.max(...safePoints, 1);
  const min = Math.min(...safePoints, 0);
  const range = Math.max(max - min, 1);
  const width = 220;
  const height = 84;
  const step = safePoints.length > 1 ? width / (safePoints.length - 1) : width;
  const line = safePoints.map((value, index) => {
    const x = Math.round(index * step);
    const y = Math.round(height - ((value - min) / range) * (height - 12) - 6);
    return `${index === 0 ? "M" : "L"} ${x} ${y}`;
  }).join(" ");
  const area = `${line} L ${width} ${height} L 0 ${height} Z`;

  return `
    <div class="executive-preview-sparkline-card">
      <div class="executive-preview-section-head">
        <strong>${executiveSafe(label)}</strong>
        <span>trend view</span>
      </div>
      <svg class="executive-preview-sparkline" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <linearGradient id="executiveSparkFill" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stop-color="rgba(6, 182, 212, 0.28)"></stop>
            <stop offset="100%" stop-color="rgba(6, 182, 212, 0.02)"></stop>
          </linearGradient>
        </defs>
        <path class="executive-preview-sparkline-area" d="${area}"></path>
        <path class="executive-preview-sparkline-line" d="${line}"></path>
      </svg>
    </div>
  `;
}

function executiveDeviceFrame(device, title, subtitle, body, options = {}) {
  const frameClass = options.inModal ? "is-modal" : "";
  return `
    <article class="executive-device-frame executive-device-${executiveSafe(device)} ${frameClass}">
      <div class="executive-device-shell">
        <div class="executive-device-top">
          <div class="executive-device-camera"></div>
          <div class="executive-device-appbar">
            <strong>${executiveSafe(title)}</strong>
            <span>${executiveSafe(subtitle)}</span>
          </div>
        </div>
        <div class="executive-device-body">
          ${body}
        </div>
      </div>
    </article>
  `;
}

function executivePreviewSection(title, subtitle, body) {
  return `
    <section class="executive-preview-section">
      <div class="executive-preview-section-head">
        <strong>${executiveSafe(title)}</strong>
        <span>${executiveSafe(subtitle)}</span>
      </div>
      ${body}
    </section>
  `;
}

function executiveBuildDevicePreview(device) {
  const workspace = executiveWorkspace();
  const kpis = workspace.kpis || {};
  const topExposures = executiveDataset("top_exposures", { items: [] }).items || [];
  const countryExposure = executiveDataset("country_exposure", { items: [] }).items || [];
  const pendingApprovals = executiveDataset("pending_approvals", { items: [] });
  const signals = executiveSignalSummary();
  const posture = executiveRiskPosture(kpis, pendingApprovals, signals);
  const topThreeShare = topExposures
    .slice(0, 3)
    .reduce((sum, item) => sum + Number(item.pct_of_total || 0), 0);
  const topCountryExposure = countryExposure[0]?.total_net_exposure || 0;
  const totalNetExposure = Number(kpis.total_net_exposure || 0);
  const topCountryShare = totalNetExposure > 0
    ? (Number(topCountryExposure) / totalNetExposure) * 100
    : 0;
  const briefText = executiveDashboardState.briefingText || "Morning brief ready for executive review.";
  const previewBrief = briefText.split(/\r?\n/).find(line => line.trim()) || briefText;

  const header = `
    <div class="executive-preview-hero">
      <div class="executive-preview-hero-eyebrow">Chief Risk Officer</div>
      <h3>${executiveSafe(device === "tablet" ? "iPad executive dashboard" : "iPhone executive dashboard")}</h3>
      <p>${executiveSafe(posture.detail)}</p>
    </div>
  `;

  const kpiGrid = `
    <div class="executive-preview-kpi-grid ${device === "phone" ? "phone" : "tablet"}">
      ${executivePreviewKpi("Exposure", executiveMoneyShort(kpis.total_net_exposure || 0), "neutral")}
      ${executivePreviewKpi("Breaches", String(kpis.open_breaches ?? 0), (kpis.open_breaches || 0) > 0 ? "risk" : "positive")}
      ${executivePreviewKpi("Watchlist", String(kpis.watchlist_count ?? 0), (kpis.watchlist_count || 0) > 0 ? "watch" : "positive")}
      ${executivePreviewKpi("Queue", String(pendingApprovals.count || 0), (pendingApprovals.count || 0) > 0 ? "watch" : "positive")}
    </div>
  `;

  const concentration = executivePreviewSection(
    "Top Concentrations",
    "Largest names in the portfolio",
    `
      <div class="executive-preview-visual-grid">
        ${executivePreviewDonut("Top 3 share", topThreeShare, "portfolio concentration", topThreeShare >= 45 ? "risk" : "accent")}
        ${executivePreviewSparkline(
          topExposures.slice(0, 6).map(item => Number(item.pct_of_total || 0)),
          "Concentration slope"
        )}
      </div>
      <div class="executive-preview-stack">
        ${topExposures.slice(0, 5).map(item => executivePreviewBar(
          item.short_name || item.legal_name || "Counterparty",
          executiveMoneyShort(item.total_net_exposure || 0),
          item.pct_of_total || 10
        )).join("")}
      </div>
    `
  );

  const governance = executivePreviewSection(
    "Governance Queue",
    "Submitted and in-review approvals",
    `
      <div class="executive-preview-tile-row">
        ${executivePreviewKpi("Submitted", String(Math.max((pendingApprovals.count || 0) - (pendingApprovals.in_review_count || 0), 0)), "neutral")}
        ${executivePreviewKpi("In Review", String(pendingApprovals.in_review_count || 0), "watch")}
        ${executivePreviewKpi("Escalate", String(pendingApprovals.escalation_required_count || 0), (pendingApprovals.escalation_required_count || 0) > 0 ? "risk" : "positive")}
      </div>
      <div class="executive-preview-stack">
        ${(pendingApprovals.items || []).slice(0, 3).map(item => `
          <div class="executive-preview-list-item">
            <div>
              <strong>${executiveSafe(item.title || "Credit note")}</strong>
              <span>${executiveSafe(item.counterparty_name || "-")}</span>
            </div>
            <small>${executiveSafe(item.status || "Submitted")}</small>
          </div>
        `).join("") || `<div class="executive-preview-empty">No approvals waiting.</div>`}
      </div>
    `
  );

  const geography = executivePreviewSection(
    "Country Exposure",
    "Top country view",
    `
      <div class="executive-preview-visual-grid single-lead">
        ${executivePreviewDonut(
          countryExposure[0]?.country || "Top country",
          topCountryShare,
          countryExposure[0]?.country
            ? `${countryExposure[0].country} concentration`
            : "geographic spread",
          topCountryShare >= 30 ? "warn" : "accent"
        )}
      </div>
      <div class="executive-preview-stack">
        ${countryExposure.slice(0, 4).map(item => `
          <div class="executive-preview-list-item">
            <div>
              <strong>${executiveSafe(item.country || "Unknown")}</strong>
              <span>${executiveSafe(item.counterparty_count || 0)} names</span>
            </div>
            <small>${executiveSafe(executiveMoneyShort(item.total_net_exposure || 0))}</small>
          </div>
        `).join("") || `<div class="executive-preview-empty">No country exposure data.</div>`}
      </div>
    `
  );

  const aiBrief = executivePreviewSection(
    "AI Brief",
    "Board-ready summary",
    `
      <div class="executive-preview-brief">
        <strong>${executiveSafe(posture.label)}</strong>
        <p>${executiveSafe(previewBrief)}</p>
        <div class="executive-preview-brief-meta">
          <span>Top 3 names: ${executiveSafe(fmtPct(topThreeShare))}</span>
          <span>Ratings: ${executiveSafe(String(signals.ratingsCount))}</span>
        </div>
      </div>
    `
  );

  return `
    <div class="executive-device-preview-content ${device === "phone" ? "phone" : "tablet"}">
      ${header}
      ${kpiGrid}
      ${concentration}
      ${governance}
      ${geography}
      ${aiBrief}
    </div>
  `;
}

function openExecutiveDevicePreview(device) {
  if (typeof openModal !== "function") return;
  const deviceKey = device === "phone" ? "phone" : "tablet";
  const title = deviceKey === "phone" ? "iPhone View" : "iPad View";
  const subtitle = deviceKey === "phone" ? "Mobile executive monitoring" : "Tablet executive dashboard";
  openModal(`
    <div class="executive-device-modal">
      <div class="executive-device-modal-head">
        <div>
          <div class="executive-card-eyebrow">Device preview</div>
          <h2>${executiveSafe(title)}</h2>
          <p>${executiveSafe(subtitle)}. Scroll inside the frame to demo the responsive executive experience.</p>
        </div>
        <div class="executive-device-modal-actions">
          <button class="btn btn-secondary btn-sm" onclick="openExecutiveDevicePreview('tablet')">iPad</button>
          <button class="btn btn-secondary btn-sm" onclick="openExecutiveDevicePreview('phone')">iPhone</button>
          <button class="btn btn-primary btn-sm" onclick="closeModal()">Close</button>
        </div>
      </div>
      <div class="executive-device-modal-stage">
        ${executiveDeviceFrame(
          deviceKey,
          title,
          subtitle,
          executiveBuildDevicePreview(deviceKey),
          { inModal: true }
        )}
      </div>
    </div>
  `);
  const modalContent = document.getElementById("modal-content");
  if (modalContent) {
    modalContent.style.maxWidth = "1180px";
    modalContent.style.width = "min(1180px, calc(100vw - 48px))";
  }
}

function executiveChartShell(canvasId, centerMarkup = "", modifier = "") {
  return `
    <div class="executive-chart-shell ${modifier}">
      <canvas id="${executiveSafe(canvasId)}"></canvas>
      ${centerMarkup}
    </div>
  `;
}

function executiveChartLegend(items, formatter) {
  if (!items?.length) return "";
  return `
    <div class="executive-legend-list">
      ${items.map(item => formatter(item)).join("")}
    </div>
  `;
}

function executiveRenderCharts() {
  if (typeof Chart === "undefined") return;

  const colors = typeof getThemeColors === "function"
    ? getThemeColors()
    : {
        textSecondary: "#475569",
        border: "#cbd5e1",
        chart1: "#06b6d4",
        chart2: "#10b981",
        chart3: "#f59e0b",
        chart4: "#ef4444",
        chart5: "#8b5cf6",
        chart6: "#0f766e",
      };

  const workspace = executiveWorkspace();
  const kpis = workspace.kpis || {};
  const topExposures = executiveDataset("top_exposures", { items: [] }).items || [];
  const countryExposure = executiveDataset("country_exposure", { items: [] }).items || [];
  const ratingExposure = executiveDataset("rating_exposure", { items: [] }).items || [];
  const pendingApprovals = executiveDataset("pending_approvals", { items: [] });
  const signals = executiveSignalSummary();

  const concentrationCanvas = document.getElementById("executive-concentration-chart");
  if (concentrationCanvas && topExposures.length) {
    executiveRegisterChart(new Chart(concentrationCanvas, {
      type: "bar",
      data: {
        labels: topExposures.slice(0, 5).map(item => item.short_name || item.legal_name || "Counterparty"),
        datasets: [{
          label: "Net exposure",
          data: topExposures.slice(0, 5).map(item => Number(item.total_net_exposure || 0)),
          backgroundColor: [colors.chart1, colors.chart2, colors.chart3, colors.chart4, colors.chart5],
          borderRadius: 10,
          borderSkipped: false,
          maxBarThickness: 24,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: "y",
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: context => executiveMoneyShort(context.raw),
            },
          },
        },
        scales: {
          x: {
            grid: { color: colors.border },
            ticks: {
              color: colors.textSecondary,
              callback: value => executiveMoneyShort(value),
            },
          },
          y: {
            grid: { display: false },
            ticks: { color: colors.textSecondary },
          },
        },
      },
    }));
  }

  const geographyCanvas = document.getElementById("executive-country-chart");
  if (geographyCanvas && countryExposure.length) {
    executiveRegisterChart(new Chart(geographyCanvas, {
      type: "doughnut",
      data: {
        labels: countryExposure.slice(0, 5).map(item => item.country || "Unknown"),
        datasets: [{
          data: countryExposure.slice(0, 5).map(item => Number(item.total_net_exposure || 0)),
          backgroundColor: [colors.chart6, colors.chart1, colors.chart2, colors.chart3, colors.chart5],
          borderWidth: 0,
          hoverOffset: 6,
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "68%",
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: context => `${context.label}: ${executiveMoneyShort(context.raw)}`,
            },
          },
        },
      },
    }));
  }

  const attentionCanvas = document.getElementById("executive-attention-chart");
  if (attentionCanvas) {
    const attentionData = [
      { label: "Breaches", value: Number(kpis.open_breaches || 0), color: colors.chart4 },
      { label: "Ratings", value: Number(signals.ratingsCount || 0), color: colors.chart3 },
      { label: "Reviews", value: Number(signals.overdueReviewCount + signals.dueSoonReviewCount || 0), color: colors.chart5 },
      { label: "Limit expiries", value: Number(signals.expiringCount || 0), color: colors.chart1 },
      { label: "Escalations", value: Number(pendingApprovals.escalation_required_count || 0), color: colors.chart2 },
    ].filter(item => item.value > 0);

    if (attentionData.length) {
      executiveRegisterChart(new Chart(attentionCanvas, {
        type: "doughnut",
        data: {
          labels: attentionData.map(item => item.label),
          datasets: [{
            data: attentionData.map(item => item.value),
            backgroundColor: attentionData.map(item => item.color),
            borderWidth: 0,
            hoverOffset: 6,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: "72%",
          plugins: {
            legend: { display: false },
          },
        },
      }));
    }
  }

  const ratingCanvas = document.getElementById("executive-rating-exposure-chart");
  if (ratingCanvas && ratingExposure.length) {
    const sliced = ratingExposure.slice(0, 6);
    const bandColors = [colors.chart2, colors.chart1, colors.chart6, colors.chart3, colors.chart4, colors.chart5];
    executiveRegisterChart(new Chart(ratingCanvas, {
      type: "doughnut",
      data: {
        labels: sliced.map(item => item.rating_band || "Unrated"),
        datasets: [
          {
            label: "Net Exposure",
            data: sliced.map(item => Number(item.total_net_exposure || 0)),
            backgroundColor: bandColors,
            borderWidth: 0,
            hoverOffset: 6,
            weight: 1.35,
          },
          {
            label: "Rating Names",
            data: sliced.map(item => Number(item.counterparty_count || 0)),
            backgroundColor: bandColors.map(color => `${color}99`),
            borderWidth: 0,
            hoverOffset: 4,
            weight: 0.82,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: "58%",
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: context => {
                const label = context.label || "Rating";
                const value = Number(context.raw || 0);
                if (context.dataset.label === "Net Exposure") {
                  return `${label}: ${executiveMoneyShort(value)} exposure`;
                }
                return `${label}: ${value} rated name${value === 1 ? "" : "s"}`;
              },
            },
          },
        },
      },
    }));
  }
}

function renderExecutiveDashboard() {
  const host = document.getElementById("main-content");
  if (!host) return;

  executiveDestroyCharts();

  const workspace = executiveWorkspace();
  const kpis = workspace.kpis || {};
  const topExposures = executiveDataset("top_exposures", { items: [] }).items || [];
  const countryExposure = executiveDataset("country_exposure", { items: [] }).items || [];
  const ratingExposure = executiveDataset("rating_exposure", { items: [] }).items || [];
  const pendingApprovals = executiveDataset("pending_approvals", { items: [] });
  const signals = executiveSignalSummary();
  const briefText = executiveDashboardState.briefingText || "Generating executive briefing...";
  const posture = executiveRiskPosture(kpis, pendingApprovals, signals);

  const totalNetExposure = Number(kpis.total_net_exposure || 0);
  const topThreeShare = topExposures
    .slice(0, 3)
    .reduce((sum, item) => sum + Number(item.pct_of_total || 0), 0);
  const topCountryExposure = countryExposure[0]?.total_net_exposure || 0;
  const topCountryShare = totalNetExposure > 0
    ? (Number(topCountryExposure) / totalNetExposure) * 100
    : 0;
  const topExposure = topExposures[0];
  const attentionTotal =
    Number(kpis.open_breaches || 0) +
    Number(signals.ratingsCount || 0) +
    Number(signals.overdueReviewCount || 0) +
    Number(signals.dueSoonReviewCount || 0) +
    Number(signals.expiringCount || 0) +
    Number(pendingApprovals.escalation_required_count || 0);
  const ratedExposureTotal = ratingExposure
    .slice(0, 6)
    .reduce((sum, item) => sum + Number(item.total_net_exposure || 0), 0);
  const totalApprovals = pendingApprovals.count || 0;
  const submittedCount = Math.max(
    totalApprovals - (pendingApprovals.in_review_count || 0),
    0
  );
  host.innerHTML = `
    <section class="executive-dashboard-screen">
      <section class="executive-hero">
        <div class="executive-hero-copy">
          <div class="executive-eyebrow">Executive oversight</div>
          <h1 class="executive-title">Chief Risk Officer Dashboard</h1>
          <p class="executive-subtitle">A visual risk cockpit built for one-tap monitoring, escalation spotting, and quick drill-down into the operating book.</p>
          <div class="executive-signal-row">
            ${executiveSignalPill("Risk posture", posture.label, posture.tone)}
            ${executiveSignalPill("Concentration", fmtPct(topThreeShare), topThreeShare >= 45 ? "warn" : "positive")}
            ${executiveSignalPill("Governance", `${totalApprovals} queue`, totalApprovals > 0 ? "watch" : "positive")}
          </div>
        </div>
        <div class="executive-hero-side">
          ${executiveHeroMetric("Top 3 names", fmtPct(topThreeShare), "share of total net exposure", topThreeShare >= 45 ? "warn" : "positive")}
          ${executiveHeroMetric("Top country", fmtPct(topCountryShare), countryExposure[0]?.country || "no dominant country", topCountryShare >= 30 ? "warn" : "positive")}
          ${executiveHeroMetric("Attention load", String(attentionTotal), posture.detail, attentionTotal > 0 ? posture.tone : "positive")}
        </div>
        <div class="executive-hero-actions">
          <button class="btn btn-primary" onclick="loadExecutiveBriefing('morning')">Refresh Morning Brief</button>
          <button class="btn btn-secondary" onclick="loadExecutiveBriefing('risk')">Run Risk Scan</button>
          <button class="btn btn-secondary" onclick="openCopilot(); sendCopilotMessage('What changed since yesterday?')">Ask Executive AI</button>
          <div class="executive-device-switch">
            <button class="executive-device-toggle" type="button" onclick="openExecutiveDevicePreview('tablet')" title="Open iPad preview">
              <span class="executive-device-icon tablet" aria-hidden="true"></span>
              <span>iPad View</span>
            </button>
            <button class="executive-device-toggle" type="button" onclick="openExecutiveDevicePreview('phone')" title="Open iPhone preview">
              <span class="executive-device-icon phone" aria-hidden="true"></span>
              <span>iPhone View</span>
            </button>
          </div>
        </div>
      </section>

      <section class="executive-kpi-strip">
        ${executiveKpiCard("Total Net Exposure", executiveMoney(kpis.total_net_exposure), "Portfolio-level risk across active names", "neutral", "navigateTo('exposures')")}
        ${executiveKpiCard("Average Utilisation", fmtPct(kpis.avg_utilisation_pct || 0), "Touch to review utilisation hotspots", (kpis.avg_utilisation_pct || 0) >= 75 ? "warn" : "neutral", "navigateTo('exposures')")}
        ${executiveKpiCard("Open Breaches", String(kpis.open_breaches ?? 0), "Immediate risk events needing review", (kpis.open_breaches || 0) > 0 ? "risk" : "neutral", "navigateTo('breaches')")}
        ${executiveKpiCard("Watchlist Names", String(kpis.watchlist_count ?? 0), "Counterparties under enhanced monitoring", (kpis.watchlist_count || 0) > 0 ? "watch" : "neutral", "navigateTo('counterparties')")}
      </section>

      <section class="executive-grid">
        <article class="executive-card executive-card-wide">
          <div class="executive-card-head">
            <div>
              <div class="executive-card-eyebrow">Portfolio concentration</div>
              <h2>Top Counterparties</h2>
            </div>
            <button class="btn btn-secondary btn-sm" onclick="navigateTo('exposures')">Open exposures</button>
          </div>
          ${topExposures.length
            ? executiveChartShell("executive-concentration-chart", "", "executive-chart-shell-tall")
            : executiveEmpty("No exposure concentration data is available.")}
          <div class="executive-chart-caption">Largest five names by total net exposure.</div>
          <div class="executive-summary-grid">
            ${topExposures.slice(0, 3).map(item => executiveSummaryTile(
              item.short_name || item.legal_name || "Counterparty",
              executiveMoneyShort(item.total_net_exposure || 0),
              `${fmtPct(item.pct_of_total || 0)} of total`,
              "navigateTo('exposures')"
            )).join("")}
          </div>
        </article>

        <article class="executive-card executive-card-side">
          <div class="executive-card-head">
            <div>
              <div class="executive-card-eyebrow">Credit quality</div>
              <h2>Exposure By Rating</h2>
            </div>
            <button class="btn btn-secondary btn-sm" onclick="navigateTo('ratings')">Open ratings</button>
          </div>
          ${ratingExposure.length
            ? executiveChartShell(
                "executive-rating-exposure-chart",
                `<div class="executive-chart-center executive-chart-center-compact"><strong>${executiveMoneyShort(ratedExposureTotal)}</strong><span>rated exposure</span></div>`
              )
            : executiveEmpty("No rating exposure data is available.")}
          ${executiveChartLegend(
            ratingExposure.slice(0, 4),
            item => `
              <div class="executive-legend-row">
                <div>
                  <strong>${executiveSafe(item.rating_band || "Unrated")}</strong>
                  <span>${executiveSafe(item.counterparty_count || 0)} names | ${executiveSafe(fmtPct(item.pct_of_total || 0))}</span>
                </div>
                <span>${executiveSafe(executiveMoneyShort(item.total_net_exposure || 0))}</span>
              </div>
            `
          )}
        </article>

        <article class="executive-card executive-card-side">
          <div class="executive-card-head">
            <div>
              <div class="executive-card-eyebrow">Geographic mix</div>
              <h2>Country Exposure</h2>
            </div>
            <button class="btn btn-secondary btn-sm" onclick="navigateTo('exposures')">Open map</button>
          </div>
          ${countryExposure.length
            ? executiveChartShell("executive-country-chart")
            : executiveEmpty("No country exposure data is available.")}
          ${executiveChartLegend(
            countryExposure.slice(0, 4),
            item => `
              <div class="executive-legend-row">
                <div>
                  <strong>${executiveSafe(item.country || "Unknown")}</strong>
                  <span>${executiveSafe(item.counterparty_count || 0)} names</span>
                </div>
                <span>${executiveSafe(executiveMoneyShort(item.total_net_exposure || 0))}</span>
              </div>
            `
          )}
        </article>

        <article class="executive-card executive-card-side">
          <div class="executive-card-head">
            <div>
              <div class="executive-card-eyebrow">Attention radar</div>
              <h2>Open Risk Signals</h2>
            </div>
            <button class="btn btn-secondary btn-sm" onclick="navigateTo('breaches')">Open alerts</button>
          </div>
          ${attentionTotal > 0
            ? executiveChartShell(
                "executive-attention-chart",
                `<div class="executive-chart-center"><strong>${attentionTotal}</strong><span>live items</span></div>`
              )
            : executiveEmpty("No immediate attention items are open right now.")}
          <div class="executive-alert-grid">
            ${executiveSummaryTile("Breaches", String(kpis.open_breaches ?? 0), "Open breach events", "navigateTo('breaches')")}
            ${executiveSummaryTile("Ratings", String(signals.ratingsCount), "Active alert names", "navigateTo('ratings')")}
            ${executiveSummaryTile("Reviews", String(signals.overdueReviewCount + signals.dueSoonReviewCount), "Overdue and due soon", "navigateTo('ratings')")}
            ${executiveSummaryTile("Expiries", String(signals.expiringCount), "Limits nearing expiry", "navigateTo('limits')")}
          </div>
        </article>

        <article class="executive-card executive-card-wide">
          <div class="executive-card-head">
            <div>
              <div class="executive-card-eyebrow">Governance queue</div>
              <h2>Approvals Awaiting Attention</h2>
            </div>
            <button class="btn btn-secondary btn-sm" onclick="navigateTo('credit-notes')">Open register</button>
          </div>
          <div class="executive-governance-strip">
            ${executiveSummaryTile("Submitted", String(submittedCount), "Newly submitted notes", "navigateTo('credit-notes')")}
            ${executiveSummaryTile("In Review", String(pendingApprovals.in_review_count || 0), "Working through approvals", "navigateTo('credit-notes')")}
            ${executiveSummaryTile("Escalate", String(pendingApprovals.escalation_required_count || 0), "Require senior attention", "navigateTo('credit-notes')")}
          </div>
          ${executiveList(
            (pendingApprovals.items || []).slice(0, 4),
            item => `
              <button type="button" class="executive-list-button" onclick="navigateTo('credit-notes')">
                <div>
                  <div class="executive-row-title">${executiveSafe(item.title || "Credit note")}</div>
                  <div class="executive-row-meta">${executiveSafe(item.counterparty_name || "-")} | ${executiveSafe(item.approval_progress || "0/1")} approvals | ${executiveSafe(item.required_min_seniority || "-")} minimum seniority</div>
                </div>
                <div class="executive-row-side">
                  ${pill(item.status || "Submitted", item.status || "Submitted")}
                  ${item.needs_escalation ? '<span class="executive-flag">Escalate</span>' : ""}
                </div>
              </button>
            `,
            "No pending approvals are waiting in the governance queue."
          )}
        </article>

        <article class="executive-card executive-card-brief">
          <div class="executive-card-head">
            <div>
              <div class="executive-card-eyebrow">AI briefing</div>
              <h2>Board-Ready Summary</h2>
            </div>
            <div class="executive-chip-row">
              <button class="executive-chip-btn" onclick="openCopilot(); sendCopilotMessage('What changed since yesterday?')">What changed?</button>
              <button class="executive-chip-btn" onclick="openCopilot(); sendCopilotMessage('Which names need escalation?')">Escalations</button>
              <button class="executive-chip-btn" onclick="openCopilot(); sendCopilotMessage('Summarise top concentrations.')">Concentrations</button>
            </div>
          </div>
          <div class="executive-brief-body" id="executive-briefing-output">${renderCopilotMarkdown(briefText)}</div>
        </article>

        <article class="executive-card executive-card-actions">
          <div class="executive-card-head">
            <div>
              <div class="executive-card-eyebrow">One-click details</div>
              <h2>Drill Down Fast</h2>
            </div>
          </div>
          <div class="executive-action-grid">
            ${executiveQuickAction("Open Exposures", "See concentration, geography, and utilisation drivers.", "navigateTo('exposures')", "positive")}
            ${executiveQuickAction("Open Breaches", "Review open events and escalation pressure.", "navigateTo('breaches')", "risk")}
            ${executiveQuickAction("Open Credit Notes", "Check the queue and governance progression.", "navigateTo('credit-notes')", "watch")}
            ${executiveQuickAction("Ask What Changed", "Launch AI with an executive delta summary.", "openCopilot(); sendCopilotMessage('What changed since yesterday?')", "neutral")}
          </div>
          <div class="executive-secondary-stack">
            ${signals.ratingsItems[0] ? `
              <div class="executive-inline-note">
                <strong>Top rating alert</strong>
                <span>${executiveSafe(signals.ratingsItems[0].counterparty_name || "Counterparty")} | ${executiveSafe(signals.ratingsItems[0].agency || "-")} ${executiveSafe(signals.ratingsItems[0].rating || "-")}</span>
              </div>
            ` : ""}
            ${signals.reviewItems[0] ? `
              <div class="executive-inline-note">
                <strong>Nearest review</strong>
                <span>${executiveSafe(signals.reviewItems[0].counterparty_name || "Counterparty")} | ${signals.reviewItems[0].days_until_review < 0 ? `${Math.abs(signals.reviewItems[0].days_until_review)} days overdue` : `${signals.reviewItems[0].days_until_review} days to review`}</span>
              </div>
            ` : ""}
            ${signals.expiringItems[0] ? `
              <div class="executive-inline-note">
                <strong>Nearest expiry</strong>
                <span>${executiveSafe(signals.expiringItems[0].counterparty_name || "Counterparty")} | ${executiveSafe(signals.expiringItems[0].days_to_expiry ?? "-")} days</span>
              </div>
            ` : ""}
          </div>
        </article>
      </section>
    </section>
  `;

  executiveRenderCharts();
}

async function loadExecutiveDashboard(params = {}) {
  const content = document.getElementById("main-content");
  if (!content) return;

  const requestId = params.__requestId;
  const signal = typeof getNavigationSignal === "function" ? getNavigationSignal(requestId) : null;
  const cachedWorkspace = getResourceCache(EXECUTIVE_WORKSPACE_CACHE_KEY, EXECUTIVE_WORKSPACE_TTL_MS)?.value;

  if (cachedWorkspace) {
    executiveDashboardState.workspace = cachedWorkspace;
    renderExecutiveDashboard();
  } else {
    content.innerHTML = `
      <section class="executive-dashboard-screen">
        <div class="executive-hero">
          <div class="executive-hero-copy">
            <div class="executive-eyebrow">Executive oversight</div>
            <h1 class="executive-title">Chief Risk Officer Dashboard</h1>
            <p class="executive-subtitle">Loading the portfolio view and executive signal board...</p>
          </div>
        </div>
        <div class="loading-state"><div class="spinner"></div><p>Loading executive dashboard...</p></div>
      </section>
    `;
  }

  try {
    const workspace = await api("GET", "/dashboard/executive-workspace", null, { signal });
    if (!isCurrentNavigation("executive-dashboard", requestId)) return;
    executiveDashboardState.workspace = workspace;
    setResourceCache(EXECUTIVE_WORKSPACE_CACHE_KEY, workspace);
    renderExecutiveDashboard();

    if (!executiveDashboardState.briefingText) {
      loadExecutiveBriefing("morning", true);
    }
  } catch (error) {
    if (typeof isAbortError === "function" && isAbortError(error)) return;
    if (!isCurrentNavigation("executive-dashboard", requestId)) return;
    content.innerHTML = `
      <section class="executive-dashboard-screen">
        <div class="card">
          <div class="card-body">
            <p class="text-muted">The executive dashboard could not be loaded: ${executiveSafe(error.message || "Unknown error")}.</p>
          </div>
        </div>
      </section>
    `;
  }
}

async function loadExecutiveBriefing(mode = "morning", silent = false) {
  const output = document.getElementById("executive-briefing-output");
  if (!output || executiveDashboardState.briefingLoading) return;

  executiveDashboardState.briefingLoading = true;
  executiveDashboardState.briefingMode = mode;
  executiveDashboardState.briefingText = "";
  output.innerHTML = `<div class="executive-brief-loading">Generating ${mode === "risk" ? "risk scan" : "morning brief"}...</div>`;

  try {
    const endpoint = mode === "risk" ? "/ai-assist/risk-scan" : "/ai-assist/morning-brief";
    await streamAI(endpoint, {}, chunk => {
      executiveDashboardState.briefingText += chunk;
      const target = document.getElementById("executive-briefing-output");
      if (target) target.innerHTML = renderCopilotMarkdown(executiveDashboardState.briefingText);
    });
  } catch (error) {
    executiveDashboardState.briefingText = `Could not generate the ${mode === "risk" ? "risk scan" : "morning brief"}: ${error.message || "Unknown error"}`;
    if (output) output.innerHTML = renderCopilotMarkdown(executiveDashboardState.briefingText);
    if (!silent) showToast("Executive briefing failed", "error");
  } finally {
    executiveDashboardState.briefingLoading = false;
  }
}

window.addEventListener("mvt:themechange", () => {
  if (currentScreen === "executive-dashboard" && executiveDashboardState.workspace) {
    renderExecutiveDashboard();
  }
});

window.loadExecutiveBriefing = loadExecutiveBriefing;
window.openExecutiveDevicePreview = openExecutiveDevicePreview;
