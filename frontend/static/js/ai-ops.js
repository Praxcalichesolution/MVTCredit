/* ============================================================================
   MVT-Credit - ai-ops.js
   Agent registry, execution monitor, and compliance views
   ============================================================================ */

screenLoaders["agent-registry"] = loadAgentRegistry;
screenLoaders["ai-ops"] = loadAIExecution;
screenLoaders["compliance"] = loadComplianceAudit;

let aiOpsState = {
  overview: null,
  logs: [],
  selectedLogId: null,
  filters: {
    query: "",
    agent: "all",
    mode: "all",
    provider: "all",
    screen: "all",
    sort: "recent",
  },
};

async function ensureAIOpsData() {
  if (aiOpsState.overview && aiOpsState.logs.length) return;
  const [overview, logsResult] = await Promise.all([
    api("GET", "/ai-observability/overview").catch(() => null),
    api("GET", "/ai-observability/logs?limit=250").catch(() => ({ logs: [] })),
  ]);
  aiOpsState.overview = overview;
  aiOpsState.logs = logsResult.logs || overview?.recent_logs || [];
  aiOpsState.selectedLogId = aiOpsState.selectedLogId || aiOpsState.logs[0]?.id || null;
}

async function loadAgentRegistry() {
  const content = document.getElementById("main-content");
  showLoading(content);
  aiOpsState.overview = null;
  aiOpsState.logs = [];
  await ensureAIOpsData();

  const overview = aiOpsState.overview;
  if (!overview) {
    content.innerHTML = `<div class="card"><div class="card-body"><p class="text-muted">Agent registry is unavailable right now.</p></div></div>`;
    return;
  }

  const runtime = overview.runtime_truth || {};
  const summary = overview.summary || {};
  const usageMap = (overview.usage_map || []).slice().sort((a, b) => (b.runs_seen || 0) - (a.runs_seen || 0));

  content.innerHTML = `
    <div class="page-header">
      <div class="page-header-left">
        <h1>Agent Registry</h1>
        <p>See which agents exist, what they do, where they are used, and how heavily they are being called.</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary" onclick="loadAgentRegistry()">Refresh</button>
      </div>
    </div>

    <section class="ops-command-hero">
      <div class="ops-command-copy">
        <div class="eyebrow">Agent footprint</div>
        <h2>Operational agents and workflow coverage</h2>
        <p class="text-muted">
          This is the catalog view of your agentic system. It answers what each agent is responsible for,
          where it appears in the platform, and whether the current runtime is backed by live AI.
        </p>
        <div class="ops-signal-ribbon">
          <span class="ops-signal-pill ${runtime.is_live_ai ? "ops-signal-live" : "ops-signal-warn"}">${safeOps(runtime.execution_mode || "-")}</span>
          <span class="ops-signal-pill ops-signal-neutral">${safeOps(titleCase(runtime.provider || "-"))}</span>
          <span class="ops-signal-pill ops-signal-neutral">${safeOps(runtime.model || "-")}</span>
        </div>
      </div>
      <div class="ops-hero-metrics">
        ${renderHeroMetric("Configured agents", String(usageMap.length || 0), "Tracked in the current operating model")}
        ${renderHeroMetric("Observed runs", String(summary.total_runs || 0), "Captured in execution logs")}
        ${renderHeroMetric("Live runs", String(summary.live_runs || 0), "Backed by configured AI provider")}
        ${renderHeroMetric("Avg latency", `${safeOps(String(summary.avg_latency_ms || 0))} ms`, "Current observed runtime")}
      </div>
    </section>

    <section class="ops-registry-grid">
      ${usageMap.map(renderRegistryCard).join("")}
    </section>
  `;
}

async function loadAIExecution() {
  const content = document.getElementById("main-content");
  showLoading(content);
  aiOpsState.overview = null;
  aiOpsState.logs = [];
  await ensureAIOpsData();
  renderAIExecutionView();
}

function renderAIExecutionView() {
  const content = document.getElementById("main-content");
  const overview = aiOpsState.overview;
  if (!overview) {
    content.innerHTML = `<div class="card"><div class="card-body"><p class="text-muted">AI execution data is unavailable right now.</p></div></div>`;
    return;
  }

  const runtime = overview.runtime_truth || {};
  const summary = overview.summary || {};
  const logs = Array.isArray(aiOpsState.logs) ? aiOpsState.logs : [];
  const filteredLogs = getFilteredAIOpsLogs(logs);
  const selectedLog = filteredLogs.find(item => item.id === aiOpsState.selectedLogId) || filteredLogs[0] || logs[0] || null;
  aiOpsState.selectedLogId = selectedLog ? selectedLog.id : null;
  const quick = buildAIOpsQuickStats(summary);

  content.innerHTML = `
    <div class="page-header">
      <div class="page-header-left">
        <h1>AI Execution</h1>
        <p>Track live runs, fallback behaviour, latency, and individual execution details with filters and drill-down.</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary" onclick="loadAIExecution()">Refresh</button>
      </div>
    </div>

    <section class="ops-command-hero">
      <div class="ops-command-copy">
        <div class="eyebrow">Execution monitor</div>
        <h2>${safeOps(runtime.execution_mode === "live_ai" ? "Live AI execution monitor" : "Fallback-aware execution monitor")}</h2>
        <p class="text-muted">${safeOps(overview.message || "")}</p>
        <div class="ops-signal-ribbon">
          <span class="ops-signal-pill ${runtime.is_live_ai ? "ops-signal-live" : "ops-signal-warn"}">${safeOps(runtime.execution_mode || "-")}</span>
          <span class="ops-signal-pill ops-signal-neutral">${safeOps(titleCase(runtime.provider || "-"))}</span>
          <span class="ops-signal-pill ops-signal-neutral">${safeOps(runtime.data_egress || "-")}</span>
        </div>
      </div>
      <div class="ops-hero-metrics">
        ${renderHeroMetric("Total runs", String(summary.total_runs || 0), "Across tracked agent workflows")}
        ${renderHeroMetric("Success rate", `${quick.successRate}%`, "Based on captured execution logs")}
        ${renderHeroMetric("Live runs", String(summary.live_runs || 0), "Runs completed through configured AI")}
        ${renderHeroMetric("Avg latency", `${safeOps(String(summary.avg_latency_ms || 0))} ms`, "Observed response turnaround")}
      </div>
    </section>

    <section class="ops-workbench">
      <aside class="card config-subcard ops-filter-rail">
        <div class="card-header"><h3>Execution Filters</h3></div>
        <div class="card-body">
          ${renderAIOpsFilters(logs)}
          <div class="ops-mix-stack" style="margin-top:20px">
            ${renderMixBar("Live AI", quick.livePct, "ops-segment-live")}
            ${renderMixBar("Fallback", quick.demoPct, "ops-segment-demo")}
            ${renderMixBar("Errors", quick.errorPct, "ops-segment-error")}
          </div>
        </div>
      </aside>

      <div class="card config-subcard ops-stream-panel">
        <div class="card-header">
          <h3>Execution Stream</h3>
          <span class="text-muted">${safeOps(String(filteredLogs.length))} matching runs</span>
        </div>
        <div class="card-body ops-stream-list">
          ${filteredLogs.length ? filteredLogs.map(renderExecutionStreamCard).join("") : '<div class="ops-empty-state"><strong>No executions match the current filters.</strong><span>Try clearing one or more filters to widen the view.</span></div>'}
        </div>
      </div>

      <aside class="card config-subcard ops-detail-panel">
        <div class="card-header"><h3>Execution Detail</h3></div>
        <div class="card-body">
          ${selectedLog ? renderExecutionDetail(selectedLog) : '<div class="ops-empty-state"><strong>No execution selected.</strong><span>Choose a run from the stream to inspect its runtime details.</span></div>'}
        </div>
      </aside>
    </section>
  `;
}

function renderRegistryCard(item) {
  const intensity = Math.min(100, 18 + (Number(item.runs_seen || 0) * 8));
  return `
    <article class="card config-subcard ops-registry-card">
      <div class="card-header">
        <div class="ops-agent-card-head">
          <div>
            <h3>${safeOps(item.agent_name || item.agent_key)}</h3>
            <span>${safeOps(item.feature_label || "-")}</span>
          </div>
          <span class="ops-agent-version">v${safeOps(String(item.agent_version || 1))}</span>
        </div>
      </div>
      <div class="card-body">
        <p class="text-muted">${safeOps(item.description || "")}</p>
        <div class="ops-agent-meter">
          <div class="ops-agent-meter-fill" style="width:${intensity}%"></div>
        </div>
        <div class="feature-list">
          <div class="feature-item">
            <strong>Entrypoint</strong>
            <span>${safeOps(item.entrypoint || "-")}</span>
          </div>
          <div class="feature-item">
            <strong>Screens</strong>
            <span>${safeOps(item.screens || "-")}</span>
          </div>
          <div class="feature-item">
            <strong>Observed activity</strong>
            <span>${safeOps(String(item.runs_seen || 0))} runs · ${safeOps(String(item.live_runs_seen || 0))} live</span>
          </div>
          <div class="feature-item">
            <strong>Last seen</strong>
            <span>${item.last_run_at ? formatOpsDateTime(item.last_run_at) : "No recent run"}</span>
          </div>
        </div>
      </div>
    </article>
  `;
}

function buildAIOpsQuickStats(summary) {
  const totalRuns = Number(summary.total_runs || 0);
  const successfulRuns = Number(summary.successful_runs || 0);
  const liveRuns = Number(summary.live_runs || 0);
  const demoRuns = Number(summary.demo_runs || 0);
  const errorRuns = Math.max(totalRuns - successfulRuns, 0);
  const denom = totalRuns || 1;

  return {
    successRate: Math.round((successfulRuns / denom) * 100),
    livePct: Math.round((liveRuns / denom) * 100),
    demoPct: Math.round((demoRuns / denom) * 100),
    errorPct: Math.round((errorRuns / denom) * 100),
  };
}

function renderHeroMetric(label, value, hint) {
  return `
    <div class="ops-hero-metric">
      <span class="ops-hero-label">${safeOps(label)}</span>
      <strong>${safeOps(value)}</strong>
      <small>${safeOps(hint)}</small>
    </div>
  `;
}

function renderMixBar(label, pct, cls) {
  return `
    <div class="ops-mix-row">
      <div class="ops-mix-label-row">
        <span>${safeOps(label)}</span>
        <strong>${safeOps(String(pct || 0))}%</strong>
      </div>
      <div class="ops-mix-track">
        <div class="ops-mix-fill ${cls}" style="width:${Math.max(8, Math.min(Number(pct || 0), 100))}%"></div>
      </div>
    </div>
  `;
}

function renderAIOpsFilters(logs) {
  const agents = uniqueAIOpsOptions(logs.map(log => log.agent_key).filter(Boolean));
  const modes = uniqueAIOpsOptions(logs.map(log => log.execution_mode).filter(Boolean));
  const providers = uniqueAIOpsOptions(logs.map(log => log.provider).filter(Boolean));
  const screens = uniqueAIOpsOptions(logs.map(log => log.screen_context).filter(Boolean));
  const filters = aiOpsState.filters;

  return `
    <div class="ops-filter-stack">
      <div class="form-group">
        <label class="form-label">Search</label>
        <input class="form-control" type="text" value="${safeOpsAttr(filters.query)}" placeholder="Agent, provider, output, prompt" oninput="updateAIOpsFilter('query', this.value)">
      </div>
      <div class="form-group">
        <label class="form-label">Agent</label>
        <select class="form-control" onchange="updateAIOpsFilter('agent', this.value)">
          ${renderOpsSelectOption("all", filters.agent, "All agents")}
          ${agents.map(value => renderOpsSelectOption(value, filters.agent, titleCase(value))).join("")}
        </select>
      </div>
      <div class="form-group">
        <label class="form-label">Execution mode</label>
        <select class="form-control" onchange="updateAIOpsFilter('mode', this.value)">
          ${renderOpsSelectOption("all", filters.mode, "All modes")}
          ${modes.map(value => renderOpsSelectOption(value, filters.mode, titleCase(value))).join("")}
        </select>
      </div>
      <div class="form-group">
        <label class="form-label">Provider</label>
        <select class="form-control" onchange="updateAIOpsFilter('provider', this.value)">
          ${renderOpsSelectOption("all", filters.provider, "All providers")}
          ${providers.map(value => renderOpsSelectOption(value, filters.provider, titleCase(value))).join("")}
        </select>
      </div>
      <div class="form-group">
        <label class="form-label">Screen</label>
        <select class="form-control" onchange="updateAIOpsFilter('screen', this.value)">
          ${renderOpsSelectOption("all", filters.screen, "All screens")}
          ${screens.map(value => renderOpsSelectOption(value, filters.screen, titleCase(value))).join("")}
        </select>
      </div>
      <div class="form-group">
        <label class="form-label">Sort by</label>
        <select class="form-control" onchange="updateAIOpsFilter('sort', this.value)">
          ${renderOpsSelectOption("recent", filters.sort, "Most recent")}
          ${renderOpsSelectOption("latency_desc", filters.sort, "Latency high to low")}
          ${renderOpsSelectOption("latency_asc", filters.sort, "Latency low to high")}
          ${renderOpsSelectOption("agent", filters.sort, "Agent A to Z")}
          ${renderOpsSelectOption("provider", filters.sort, "Provider")}
        </select>
      </div>
      <div class="ops-filter-actions">
        <button class="btn btn-primary" type="button" onclick="resetAIOpsFilters()">Reset</button>
      </div>
    </div>
  `;
}

function renderOpsSelectOption(value, current, label) {
  return `<option value="${safeOpsAttr(value)}" ${current === value ? "selected" : ""}>${safeOps(label)}</option>`;
}

function updateAIOpsFilter(key, value) {
  aiOpsState.filters[key] = value;
  renderAIExecutionView();
}

function resetAIOpsFilters() {
  aiOpsState.filters = {
    query: "",
    agent: "all",
    mode: "all",
    provider: "all",
    screen: "all",
    sort: "recent",
  };
  renderAIExecutionView();
}

function getFilteredAIOpsLogs(logs) {
  const filters = aiOpsState.filters;
  const query = String(filters.query || "").trim().toLowerCase();
  const filtered = logs.filter(log => {
    if (filters.agent !== "all" && log.agent_key !== filters.agent) return false;
    if (filters.mode !== "all" && log.execution_mode !== filters.mode) return false;
    if (filters.provider !== "all" && log.provider !== filters.provider) return false;
    if (filters.screen !== "all" && log.screen_context !== filters.screen) return false;
    if (!query) return true;
    const haystack = [
      log.agent_key,
      log.feature_key,
      log.entrypoint,
      log.screen_context,
      log.provider,
      log.model,
      log.input_excerpt,
      log.output_excerpt,
      log.error_message,
    ].join(" ").toLowerCase();
    return haystack.includes(query);
  });

  filtered.sort((a, b) => {
    switch (filters.sort) {
      case "latency_desc":
        return Number(b.latency_ms || 0) - Number(a.latency_ms || 0);
      case "latency_asc":
        return Number(a.latency_ms || 0) - Number(b.latency_ms || 0);
      case "agent":
        return String(a.agent_key || "").localeCompare(String(b.agent_key || ""));
      case "provider":
        return String(a.provider || "").localeCompare(String(b.provider || ""));
      case "recent":
      default:
        return new Date(b.created_at || 0) - new Date(a.created_at || 0);
    }
  });

  return filtered;
}

function renderExecutionStreamCard(log) {
  const isSelected = aiOpsState.selectedLogId === log.id;
  return `
    <button class="ops-stream-card ${isSelected ? "ops-stream-card-active" : ""}" onclick="selectAIOpsLog(${Number(log.id)})">
      <div class="ops-stream-top">
        <div>
          <strong>${safeOps(titleCase(log.agent_key || "-"))}</strong>
          <span>${safeOps(log.feature_key || "agent execution")}</span>
        </div>
        <span class="ops-pill ops-pill-${safeOpsClass(log.execution_mode || "unknown")}">${safeOps(log.execution_mode || "-")}</span>
      </div>
      <div class="ops-stream-meta">
        <span>${safeOps([titleCase(log.provider || ""), log.model || ""].filter(Boolean).join(" / ") || "-")}</span>
        <span>${safeOps(log.screen_context || "-")}</span>
        <span>${safeOps(String(log.latency_ms || 0))} ms</span>
      </div>
      <p>${safeOps(shortenOpsText(log.output_excerpt || log.input_excerpt || log.error_message || "No excerpt recorded.", 150))}</p>
      <div class="ops-stream-foot">
        <span>${formatOpsDateTime(log.created_at)}</span>
        <span class="${log.success ? "ops-success-text" : "ops-error-text"}">${log.success ? "OK" : "Error"}</span>
      </div>
    </button>
  `;
}

function selectAIOpsLog(logId) {
  aiOpsState.selectedLogId = logId;
  renderAIExecutionView();
}

function renderExecutionDetail(log) {
  return `
    <div class="ops-detail-stack">
      <div class="ops-detail-hero">
        <div>
          <div class="eyebrow">Selected run</div>
          <h3>${safeOps(titleCase(log.agent_key || "-"))}</h3>
          <p class="text-muted">${safeOps(log.entrypoint || "-")}</p>
        </div>
        <span class="ops-pill ops-pill-${safeOpsClass(log.execution_mode || "unknown")}">${safeOps(log.execution_mode || "-")}</span>
      </div>
      <div class="ops-detail-metrics">
        ${renderDetailMetric("Provider", [titleCase(log.provider || ""), log.model || ""].filter(Boolean).join(" / ") || "-")}
        ${renderDetailMetric("Screen", log.screen_context || "-")}
        ${renderDetailMetric("Latency", `${safeOps(String(log.latency_ms || 0))} ms`)}
        ${renderDetailMetric("Prompt version", log.prompt_version ? `v${log.prompt_version}` : "-")}
      </div>
      <div class="ops-detail-section">
        <h4>Input excerpt</h4>
        <pre>${safeOps(log.input_excerpt || "No input excerpt recorded.")}</pre>
      </div>
      <div class="ops-detail-section">
        <h4>Output excerpt</h4>
        <pre>${safeOps(log.output_excerpt || "No output excerpt recorded.")}</pre>
      </div>
      ${log.error_message ? `<div class="ops-detail-section"><h4>Error detail</h4><pre>${safeOps(log.error_message)}</pre></div>` : ""}
      <div class="ops-detail-footer">
        <span>Run ID ${safeOps(String(log.id))}</span>
        <span>${formatOpsDateTime(log.created_at)}</span>
      </div>
    </div>
  `;
}

function renderDetailMetric(label, value) {
  return `
    <div class="ops-detail-metric">
      <span>${safeOps(label)}</span>
      <strong>${safeOps(value)}</strong>
    </div>
  `;
}

async function loadComplianceAudit() {
  const content = document.getElementById("main-content");
  showLoading(content);
  const data = await api("GET", "/ai-observability/compliance").catch(() => null);
  if (!data) {
    content.innerHTML = `<div class="card"><div class="card-body"><p class="text-muted">Compliance data is unavailable right now.</p></div></div>`;
    return;
  }

  const runtime = data.runtime_truth || {};
  const controls = data.controls || [];
  const connectors = data.connectors || [];
  const sources = data.exposure_sources || [];
  const audits = data.recent_audits || [];
  const aiLogs = data.recent_ai_logs || [];

  content.innerHTML = `
    <div class="page-header">
      <div class="page-header-left">
        <h1>Compliance & Audit</h1>
        <p>Review provider posture, prompt governance, portfolio data provenance, and audit evidence for AI-assisted workflows.</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary" onclick="loadComplianceAudit()">Refresh</button>
      </div>
    </div>

    <section class="config-two-column">
      <div class="card config-subcard">
        <div class="card-header"><h3>Control Posture</h3></div>
        <div class="card-body">
          <div class="feature-list">
            ${controls.map(control => `<div class="feature-item"><strong>${safeOps(control.control)}</strong><span>${safeOps(control.status)} - ${safeOps(control.detail)}</span></div>`).join("")}
          </div>
        </div>
      </div>
      <div class="card config-subcard">
        <div class="card-header"><h3>Runtime Declaration</h3></div>
        <div class="card-body">
          <div class="feature-list">
            <div class="feature-item"><strong>Provider</strong><span>${safeOps(titleCase(runtime.provider || "-"))}</span></div>
            <div class="feature-item"><strong>Model</strong><span>${safeOps(runtime.model || "-")}</span></div>
            <div class="feature-item"><strong>Execution mode</strong><span>${safeOps(runtime.execution_mode || "-")}</span></div>
            <div class="feature-item"><strong>What this means</strong><span>${runtime.is_live_ai ? "Responses are being generated through a configured provider or local endpoint." : "The app can still render demo fallback text if live provider credentials are missing."}</span></div>
          </div>
        </div>
      </div>
    </section>

    <section class="config-two-column">
      <div class="card config-subcard">
        <div class="card-header"><h3>AI Connectors</h3></div>
        <div class="card-body">
          <div class="feature-list">
            ${connectors.map(connector => `<div class="feature-item"><strong>${safeOps(connector.name || connector.provider)}</strong><span>${safeOps(titleCase(connector.provider || ""))} - ${safeOps(connector.last_status || "Not tested")} - ${safeOps(connector.host_url || "-")}</span></div>`).join("") || '<p class="text-muted">No AI connectors configured.</p>'}
          </div>
        </div>
      </div>
      <div class="card config-subcard">
        <div class="card-header"><h3>Portfolio Data Sources</h3></div>
        <div class="card-body">
          <div class="feature-list">
            ${sources.map(source => `<div class="feature-item"><strong>${safeOps(source.source)}</strong><span>${safeOps(String(source.count || 0))} exposure rows</span></div>`).join("") || '<p class="text-muted">No exposure source information available.</p>'}
          </div>
        </div>
      </div>
    </section>

    <section class="config-two-column">
      <div class="card config-subcard">
        <div class="card-header"><h3>Recent Human Audit Events</h3></div>
        <div class="card-body">
          <div class="feature-list">
            ${audits.map(audit => `<div class="feature-item"><strong>${safeOps(audit.action)} - ${safeOps(audit.table_name)} #${safeOps(String(audit.record_id || "-"))}</strong><span>User ${safeOps(String(audit.changed_by_user_id || "-"))} - ${formatOpsDateTime(audit.changed_at)}</span></div>`).join("") || '<p class="text-muted">No audit events found.</p>'}
          </div>
        </div>
      </div>
      <div class="card config-subcard">
        <div class="card-header"><h3>Recent AI Audit Events</h3></div>
        <div class="card-body">
          <div class="feature-list">
            ${aiLogs.map(log => `<div class="feature-item"><strong>${safeOps(log.agent_key)} - ${safeOps(log.execution_mode || "-")}</strong><span>${safeOps(log.entrypoint || "-")} - ${formatOpsDateTime(log.created_at)}</span></div>`).join("") || '<p class="text-muted">No AI execution events found.</p>'}
          </div>
        </div>
      </div>
    </section>
  `;
}

function uniqueAIOpsOptions(values) {
  return Array.from(new Set(values)).sort((a, b) => String(a).localeCompare(String(b)));
}

function shortenOpsText(value, maxLength) {
  const text = String(value || "");
  return text.length <= maxLength ? text : `${text.slice(0, maxLength - 3)}...`;
}

function formatOpsDateTime(value) {
  if (!value) return "-";
  try {
    return new Date(value).toLocaleString();
  } catch (_) {
    return value;
  }
}

function safeOps(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function safeOpsAttr(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function safeOpsClass(value) {
  return String(value || "")
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, "-");
}
