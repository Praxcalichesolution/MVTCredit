/* ============================================================================
   MVT-Credit - Atlas Credit geographic workbench
   ============================================================================ */

screenLoaders["atlas-credit"] = loadAtlasCredit;

let atlasCreditState = {
  data: null,
  loading: false,
  error: "",
};

async function loadAtlasCredit(params = {}) {
  const content = document.getElementById("main-content");
  if (!content) return;

  atlasCreditState.loading = true;
  atlasCreditState.error = "";
  content.innerHTML = `
    <div class="dashboard-loading">
      <div class="spinner"></div>
      <div>
        <h2>Loading Atlas Credit</h2>
        <p>Building geographic exposure, limit utilization, and obligation concentration signals.</p>
      </div>
    </div>`;

  try {
    const data = await api("GET", "/atlas/credit/summary", null, {
      signal: getNavigationSignal(params.__requestId),
    });
    if (!isCurrentNavigation("atlas-credit", params.__requestId)) return;
    atlasCreditState.data = data;
    atlasCreditState.loading = false;
    renderAtlasCredit();
  } catch (error) {
    if (isAbortError(error)) return;
    atlasCreditState.loading = false;
    atlasCreditState.error = error.message || "Atlas Credit data could not be loaded.";
    renderAtlasCredit();
  }
}

function renderAtlasCredit() {
  const content = document.getElementById("main-content");
  if (!content) return;

  if (atlasCreditState.error) {
    content.innerHTML = `
      <div class="page-header">
        <div>
          <h1>Atlas Credit</h1>
          <p>Geographic Credit Risk</p>
        </div>
        <div class="page-header-actions">
          <button class="btn btn-secondary" onclick="loadAtlasCredit()">Retry</button>
          <button class="btn btn-primary" onclick="openCopilot()">Ask AI</button>
        </div>
      </div>
      <div class="empty-state">
        <div class="empty-state-icon">!</div>
        <h4>Atlas Credit unavailable</h4>
        <p>${atlasEscape(atlasCreditState.error)}</p>
      </div>`;
    return;
  }

  const data = atlasCreditState.data || {};
  const summary = data.summary || {};
  const regions = data.regional_concentration || [];
  const counterparties = data.counterparty_heat || [];
  const points = data.limit_utilization || [];
  const obligations = data.obligation_exposure || [];

  content.innerHTML = `
    <section class="atlas-credit-screen">
      <div class="page-header">
        <div>
          <h1>Atlas Credit</h1>
          <p>Geographic Credit Risk</p>
        </div>
        <div class="page-header-actions">
          <span class="atlas-source-pill">${atlasEscape(data.data_state || "mixed")} source</span>
          <button class="btn btn-secondary" onclick="atlasCreditAI(null, 'Summarize for credit committee')">Credit Committee Brief</button>
          <button class="btn btn-primary" onclick="openCopilot()">Ask AI</button>
        </div>
      </div>

      <div class="atlas-note">
        <strong>Source note</strong>
        <span>${atlasEscape(data.mapping_note || "Atlas Credit data is available.")}</span>
      </div>

      <div class="atlas-kpi-grid">
        ${atlasKpi("Total Exposure", fmtCurrency(summary.total_exposure || 0), "Live credit value")}
        ${atlasKpi("Total Limit", fmtCurrency(summary.total_limit || 0), "Open credit facilities")}
        ${atlasKpi("Weighted Utilization", fmtPct(Number(summary.weighted_utilisation_pct || 0)), "Exposure divided by limit")}
        ${atlasKpi("Watch Regions", String(summary.watch_regions || 0), "Region threshold flags")}
        ${atlasKpi("Breached Items", String(summary.breached_counterparties_or_points || 0), "Counterparties or points")}
        ${atlasKpi("Obligation Linked", fmtCurrency(summary.obligation_linked_exposure || 0), "Physical obligation exposure")}
      </div>

      <div class="atlas-main-grid">
        <section class="atlas-panel atlas-map-panel">
          <div class="atlas-panel-head">
            <div>
              <h2>Region Concentration Heat</h2>
              <p>Exposure by region with point-level pressure visible at a glance.</p>
            </div>
          </div>
          <div class="atlas-map-preview">
            ${regions.length ? regions.map(renderAtlasRegionBubble).join("") : atlasEmpty("No regional concentration data")}
          </div>
          <div class="atlas-region-list">
            ${regions.length ? regions.map(renderAtlasRegionCard).join("") : ""}
          </div>
        </section>

        <section class="atlas-panel">
          <div class="atlas-panel-head">
            <div>
              <h2>Regional Flags</h2>
              <p>Healthy, watch, and breach states based on utilization and concentration thresholds.</p>
            </div>
          </div>
          <div class="atlas-flag-stack">
            ${regions.length ? regions.map(renderAtlasFlagRow).join("") : atlasEmpty("No region flags yet")}
          </div>
        </section>
      </div>

      <div class="atlas-section-grid">
        <section class="atlas-panel">
          <div class="atlas-panel-head">
            <div>
              <h2>Counterparty Concentration</h2>
              <p>Top names by exposure and geographic share.</p>
            </div>
          </div>
          <div class="atlas-counterparty-list">
            ${counterparties.length ? counterparties.slice(0, 8).map(renderAtlasCounterparty).join("") : atlasEmpty("No counterparty heat records")}
          </div>
        </section>

        <section class="atlas-panel">
          <div class="atlas-panel-head">
            <div>
              <h2>Credit Limit Utilization At Points</h2>
              <p>Delivery point gauges highlight where headroom is getting tight.</p>
            </div>
          </div>
          <div class="atlas-point-grid">
            ${points.length ? points.map(renderAtlasPointGauge).join("") : atlasEmpty("No point utilization records")}
          </div>
        </section>
      </div>

      <section class="atlas-panel">
        <div class="atlas-panel-head">
          <div>
            <h2>Exposure Tied To Physical Obligation</h2>
            <p>Credit exposure linked to receipt and delivery obligations where the current data model permits it.</p>
          </div>
        </div>
        <div class="atlas-obligation-grid">
          ${obligations.length ? obligations.slice(0, 10).map(renderAtlasObligation).join("") : atlasEmpty("No obligation exposure records")}
        </div>
      </section>
    </section>`;
}

function atlasKpi(label, value, detail) {
  return `
    <button class="atlas-kpi-card" onclick="atlasCreditAI(null, 'Explain the Atlas Credit KPI ${atlasEscape(label)}')">
      <span>${atlasEscape(label)}</span>
      <strong>${atlasEscape(value)}</strong>
      <small>${atlasEscape(detail)}</small>
    </button>`;
}

function renderAtlasRegionBubble(item, index) {
  const left = 12 + ((index * 23) % 72);
  const top = 12 + ((index * 31) % 62);
  const size = Math.max(78, Math.min(156, 78 + Number(item.concentration_pct || 0) * 1.9));
  return `
    <button class="atlas-bubble atlas-status-${atlasStatus(item)}"
      style="left:${left}%;top:${top}%;width:${size}px;height:${size}px"
      onclick='openAtlasCreditDetail(${atlasJson(item)})'>
      <strong>${atlasEscape(item.region_name || item.name)}</strong>
      <span>${fmtPct(Number(item.concentration_pct || 0))}</span>
    </button>`;
}

function renderAtlasRegionCard(item) {
  return `
    <button class="atlas-region-card atlas-status-border-${atlasStatus(item)}" onclick='openAtlasCreditDetail(${atlasJson(item)})'>
      <div>
        <strong>${atlasEscape(item.region_name || item.name)}</strong>
        <span>${atlasStatusPill(item)}</span>
      </div>
      <div class="atlas-card-metrics">
        <span>${fmtCurrency(item.exposure || 0)}</span>
        <small>${fmtPct(Number(item.concentration_pct || 0))} concentration</small>
      </div>
      ${atlasMiniBar(item.concentration_pct, item.status)}
    </button>`;
}

function renderAtlasFlagRow(item) {
  return `
    <button class="atlas-flag-row" onclick='openAtlasCreditDetail(${atlasJson(item)})'>
      <span class="atlas-flag-dot atlas-status-bg-${atlasStatus(item)}"></span>
      <div>
        <strong>${atlasEscape(item.region_name || item.name)}</strong>
        <small>${fmtPct(Number(item.utilisation_pct || 0))} utilized / ${fmtPct(Number(item.concentration_pct || 0))} concentration</small>
      </div>
      ${atlasStatusPill(item)}
    </button>`;
}

function renderAtlasCounterparty(item) {
  return `
    <button class="atlas-counterparty-row" onclick='openAtlasCreditDetail(${atlasJson(item)})'>
      <div class="atlas-row-main">
        <strong>${atlasEscape(item.counterparty_name || item.name)}</strong>
        <small>${atlasEscape(item.region_name || "-")} / ${atlasEscape(item.location_name || "-")}</small>
      </div>
      <div class="atlas-row-value">
        <strong>${fmtCurrency(item.exposure || 0)}</strong>
        <small>${fmtPct(Number(item.concentration_pct || 0))} share</small>
      </div>
      ${atlasStatusPill(item)}
    </button>`;
}

function renderAtlasPointGauge(item) {
  const pct = Math.max(0, Math.min(140, Number(item.utilisation_pct || 0)));
  const deg = Math.min(360, pct * 3.6);
  return `
    <button class="atlas-point-card" onclick='openAtlasCreditDetail(${atlasJson(item)})'>
      <div class="atlas-gauge atlas-status-ring-${atlasStatus(item)}" style="--atlas-gauge:${deg}deg">
        <span>${fmtPct(Number(item.utilisation_pct || 0))}</span>
      </div>
      <div class="atlas-point-copy">
        <strong>${atlasEscape(item.location_name || item.name)}</strong>
        <small>${atlasEscape(item.region_name || "-")}</small>
      </div>
      <div class="atlas-point-numbers">
        <span>${fmtCurrency(item.exposure || 0)}</span>
        <small>of ${fmtCurrency(item.limit_amount || 0)}</small>
      </div>
    </button>`;
}

function renderAtlasObligation(item) {
  const ids = item.detail?.physical_obligation_ids || [];
  return `
    <button class="atlas-obligation-card atlas-status-border-${atlasStatus(item)}" onclick='openAtlasCreditDetail(${atlasJson(item)})'>
      <div class="atlas-obligation-top">
        <strong>${atlasEscape(item.name || ids[0] || "Obligation")}</strong>
        ${atlasStatusPill(item)}
      </div>
      <div class="atlas-obligation-body">
        <span>${atlasEscape(item.counterparty_name || "Counterparty")}</span>
        <span>${atlasEscape(item.location_name || "-")}</span>
        <span>${atlasEscape(item.detail?.product || "Product pending")}</span>
      </div>
      <div class="atlas-obligation-foot">
        <strong>${fmtCurrency(item.exposure || 0)}</strong>
        <small>${ids.length ? atlasEscape(ids.join(", ")) : "Demo obligation mapping"}</small>
      </div>
    </button>`;
}

function openAtlasCreditDetail(item) {
  currentRecord = {
    screen: "atlas-credit",
    object_type: item.object_type,
    id: item.id,
    name: item.name,
    exposure: item.exposure,
    limit_amount: item.limit_amount,
    utilisation_pct: item.utilisation_pct,
    concentration_pct: item.concentration_pct,
    region_name: item.region_name,
    location_name: item.location_name,
    status: item.status,
    severity: item.severity,
    physical_obligations: item.detail?.physical_obligation_ids || [],
    source_timestamp: item.source_timestamp,
    is_demo: item.is_demo,
  };
  lastUserAction = `atlas-credit:select:${item.object_type}:${item.id}`;
  if (typeof updateCopilotContext === "function") updateCopilotContext("atlas-credit");

  const counterparties = item.detail?.related_counterparties || [];
  const points = item.detail?.points || [];
  const obligations = item.detail?.physical_obligation_ids || [];

  openModal(`
    <div class="modal modal-lg">
      <div class="modal-header">
        <div>
          <div class="modal-title">${atlasEscape(item.name || item.region_name || item.location_name)}</div>
          <p class="text-muted" style="margin-top:4px">${atlasEscape(titleCase(item.object_type || "item"))} / ${atlasEscape(item.region_name || "-")} / ${atlasEscape(item.location_name || "-")}</p>
        </div>
        <button class="modal-close" onclick="closeModal()">&times;</button>
      </div>
      <div class="modal-body atlas-detail-body">
        <div class="atlas-detail-kpis">
          ${atlasDetailMetric("Exposure", fmtCurrency(item.exposure || 0))}
          ${atlasDetailMetric("Credit limit", fmtCurrency(item.limit_amount || 0))}
          ${atlasDetailMetric("Utilization", fmtPct(Number(item.utilisation_pct || 0)))}
          ${atlasDetailMetric("Concentration", fmtPct(Number(item.concentration_pct || 0)))}
        </div>
        <div class="atlas-detail-meta">
          <span>${atlasStatusPill(item)}</span>
          <span class="atlas-source-pill">${item.is_demo ? "demo mapped" : "live"}</span>
          <span>${atlasEscape(item.source_timestamp || "-")}</span>
        </div>
        <div class="atlas-detail-grid">
          <div>
            <h4>Related counterparties</h4>
            ${counterparties.length ? counterparties.slice(0, 6).map(cp => `<p>${atlasEscape(cp.counterparty_name || cp.name || "-")} <strong>${fmtCurrency(cp.exposure || 0)}</strong></p>`).join("") : `<p class="text-muted">${atlasEscape(item.counterparty_name || "No related counterparty list available.")}</p>`}
          </div>
          <div>
            <h4>Physical obligations</h4>
            ${obligations.length ? obligations.map(id => `<p>${atlasEscape(id)}</p>`).join("") : `<p class="text-muted">No native obligation ID on this record yet.</p>`}
          </div>
          <div>
            <h4>Region points</h4>
            ${points.length ? points.map(point => `<p>${atlasEscape(point.location_name || "-")} <strong>${fmtPct(Number(point.utilisation_pct || 0))}</strong></p>`).join("") : `<p class="text-muted">${atlasEscape(item.location_name || "Point detail unavailable.")}</p>`}
          </div>
          <div>
            <h4>Data note</h4>
            <p>${atlasEscape(item.detail?.mapping_note || "Live financial data with Atlas-ready response shape.")}</p>
          </div>
        </div>
        <div class="atlas-ai-actions">
          ${atlasAIButton(item, "Explain this credit exposure")}
          ${atlasAIButton(item, "Why is this region concentrated?")}
          ${atlasAIButton(item, "Which obligations are driving this?")}
          ${atlasAIButton(item, "What should I investigate first?")}
          ${atlasAIButton(item, "Draft credit control note")}
          ${atlasAIButton(item, "Identify data quality concerns")}
        </div>
      </div>
    </div>`);
  const modalContent = document.getElementById("modal-content");
  if (modalContent) modalContent.style.maxWidth = "980px";
}

function atlasDetailMetric(label, value) {
  return `
    <div class="atlas-detail-metric">
      <span>${atlasEscape(label)}</span>
      <strong>${atlasEscape(value)}</strong>
    </div>`;
}

function atlasAIButton(item, action) {
  return `<button class="btn btn-secondary btn-sm" onclick='atlasCreditAI(${atlasJson(item)}, "${atlasEscape(action)}")'>${atlasEscape(action)}</button>`;
}

function atlasCreditAI(item, action) {
  if (item) {
    currentRecord = {
      screen: "atlas-credit",
      object_type: item.object_type,
      id: item.id,
      name: item.name,
      exposure: item.exposure,
      limit_amount: item.limit_amount,
      utilisation_pct: item.utilisation_pct,
      concentration_pct: item.concentration_pct,
      region_name: item.region_name,
      location_name: item.location_name,
      status: item.status,
      severity: item.severity,
      physical_obligations: item.detail?.physical_obligation_ids || [],
      source_timestamp: item.source_timestamp,
      is_demo: item.is_demo,
    };
  } else if (!currentRecord || currentScreen !== "atlas-credit") {
    currentRecord = {
      screen: "atlas-credit",
      name: "Atlas Credit geographic workbench",
      summary: atlasCreditState.data?.summary || {},
      data_state: atlasCreditState.data?.data_state || "mixed",
      mapping_note: atlasCreditState.data?.mapping_note || "",
    };
  }
  lastUserAction = `atlas-credit:ai:${action}`;
  if (typeof updateCopilotContext === "function") updateCopilotContext("atlas-credit");
  const prompt = [
    action,
    "",
    "Use this selected Atlas Credit context:",
    JSON.stringify(currentRecord, null, 2),
  ].join("\n");
  openCopilot();
  sendCopilotMessage(prompt);
}

function atlasMiniBar(value, status) {
  const width = Math.max(2, Math.min(100, Number(value || 0)));
  return `<div class="atlas-mini-bar"><span class="atlas-status-bg-${atlasNormalizeStatus(status)}" style="width:${width}%"></span></div>`;
}

function atlasStatusPill(item) {
  const status = atlasNormalizeStatus(item?.status);
  return `<span class="badge badge-${status === "healthy" ? "safe" : status}">${atlasEscape(titleCase(status))}</span>`;
}

function atlasStatus(item) {
  return atlasNormalizeStatus(item?.status);
}

function atlasNormalizeStatus(status) {
  const normalized = String(status || "healthy").toLowerCase();
  if (normalized === "ok" || normalized === "safe") return "healthy";
  if (normalized === "critical") return "breach";
  if (["healthy", "watch", "breach"].includes(normalized)) return normalized;
  return "healthy";
}

function atlasEmpty(message) {
  return `<div class="empty-state atlas-inline-empty"><h4>${atlasEscape(message)}</h4></div>`;
}

function atlasJson(value) {
  return atlasEscape(JSON.stringify(value || {}));
}

function atlasEscape(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
