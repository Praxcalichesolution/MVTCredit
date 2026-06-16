/* ============================================================================
   MVT-Credit - config.js
   System configuration and AI control center
   ============================================================================ */

screenLoaders["config"] = loadConfig;

let currentConfigTab = "risk-thresholds";
let aiStudioOverview = null;
let workspaceDashboardConfig = null;

const CONFIG_TABS = [
  { key: "risk-thresholds", label: "Risk Thresholds" },
  { key: "delegation-matrix", label: "Delegation Matrix" },
  { key: "reference-data", label: "Reference Data" },
  { key: "ai-control-center", label: "AI Control Center" },
  { key: "ai-studio", label: "AI Studio" },
  { key: "workspace", label: "Workspace" },
  { key: "alerts", label: "Alerts" },
];

const TYPOGRAPHY_FIELDS = [
  ["ui.font_size_page_title", "Page title", "Largest heading on every screen.", 24, 48, 1],
  ["ui.font_size_section_title", "Section title", "Card sections, sub-headings, and screen subsections.", 18, 36, 1],
  ["ui.font_size_card_title", "Card title", "Card headers, panel titles, and grouped content blocks.", 16, 28, 1],
  ["ui.font_size_body", "Body text", "Primary screen copy, forms, and standard content.", 14, 24, 1],
  ["ui.font_size_detail", "Detail text", "Supporting paragraphs, summaries, and help content.", 13, 22, 1],
  ["ui.font_size_caption", "Caption text", "Secondary metadata, hints, and compact support copy.", 12, 20, 1],
  ["ui.font_size_label", "Label text", "Form labels, table headers, and eyebrow labels.", 11, 18, 1],
  ["ui.font_size_table", "Table text", "Data table body content on all screens.", 13, 22, 1],
  ["ui.font_size_kpi_label", "KPI label", "Small uppercase metric labels.", 11, 18, 1],
  ["ui.font_size_kpi_value", "KPI value", "Large KPI figures and summary metrics.", 24, 48, 1],
  ["ui.font_size_modal_title", "Modal title", "Titles for all dialogs and modal workflows.", 18, 32, 1],
  ["ui.line_height_body", "Body line height", "Default reading rhythm for standard copy.", 1.3, 2, 0.05],
  ["ui.line_height_detail", "Detail line height", "Reading rhythm for longer descriptions and help text.", 1.3, 2, 0.05],
  ["ui.line_height_tight", "Heading line height", "Compact line height for headings and labels.", 1.1, 1.6, 0.05],
];

const THEME_TEXT_COLOUR_FIELDS = [
  ["ui.text_color_heading", "Heading", "Primary headings and titles."],
  ["ui.text_color_primary", "Primary", "Main body copy and table text."],
  ["ui.text_color_secondary", "Secondary", "Supporting summaries and secondary labels."],
  ["ui.text_color_muted", "Muted", "Hints, captions, and lower-emphasis copy."],
];

async function loadConfig(params = {}) {
  currentConfigTab = params.tab || currentConfigTab || "risk-thresholds";
  const content = document.getElementById("main-content");
  content.innerHTML = `
    <div class="page-header">
      <div class="page-header-left">
        <h1>System Configuration</h1>
        <p>Control credit policy, AI providers, workspace behavior, and operating alerts.</p>
      </div>
    </div>
    <div class="tab-nav config-tab-nav" id="config-tabs">
      ${CONFIG_TABS.map(tab => `
        <div class="tab ${tab.key === currentConfigTab ? "active" : ""}" data-tab="${tab.key}" onclick="switchConfigTab('${tab.key}', this)">
          ${tab.label}
        </div>
      `).join("")}
    </div>
    <div id="config-tab-content" class="card">
      <div class="card-body" id="config-tab-body"></div>
    </div>
  `;

  await switchConfigTab(currentConfigTab, document.querySelector(`#config-tabs .tab[data-tab="${currentConfigTab}"]`));
}

async function switchConfigTab(tab, el) {
  currentConfigTab = tab;
  document.querySelectorAll("#config-tabs .tab").forEach(node => {
    node.classList.toggle("active", node.dataset.tab === tab);
  });

  const body = document.getElementById("config-tab-body");
  if (!body) return;
  showLoading(body);

  if (tab === "risk-thresholds") {
    await renderRiskThresholdsTab(body);
    return;
  }

  if (tab === "delegation-matrix") {
    await renderDelegationMatrixTab(body);
    return;
  }

  if (tab === "reference-data") {
    await renderReferenceDataTab(body);
    return;
  }

  if (tab === "ai-control-center") {
    await renderAIControlCenterTab(body);
    return;
  }

  if (tab === "ai-studio") {
    await renderAIStudioTab(body);
    return;
  }

  if (tab === "workspace") {
    await renderWorkspaceTab(body);
    return;
  }

  await renderAlertsTab(body);
}

async function renderRiskThresholdsTab(body) {
  const cfg = await api("GET", "/configuration/").catch(() => ({ configs: [] }));
  const cfgMap = toConfigMap(cfg);

  body.innerHTML = `
    <div class="config-stack">
      <div>
        <h3>Utilisation thresholds</h3>
        <p class="text-muted">These values drive color states across dashboard, limits, and exposure views.</p>
      </div>
      <form onsubmit="saveConfigBulk(event)">
        <div class="config-form-grid config-form-grid-3">
          <div class="form-group">
            <label class="form-label">Warn threshold (%)</label>
            <input class="form-control" type="number" name="ui.utilisation_warn_pct" value="${cfgMap["ui.utilisation_warn_pct"] || 75}" min="0" max="100">
            <div class="form-hint">Turns amber above this percentage.</div>
          </div>
          <div class="form-group">
            <label class="form-label">Breach threshold (%)</label>
            <input class="form-control" type="number" name="ui.utilisation_breach_pct" value="${cfgMap["ui.utilisation_breach_pct"] || 90}" min="0" max="100">
            <div class="form-hint">Turns red above this percentage.</div>
          </div>
          <div class="form-group">
            <label class="form-label">Base currency</label>
            <select class="form-control" name="credit.base_currency">
              ${["USD", "EUR", "GBP", "JPY"].map(code => `
                <option value="${code}" ${cfgMap["credit.base_currency"] === code ? "selected" : ""}>${code}</option>
              `).join("")}
            </select>
          </div>
        </div>
        <div class="config-section-spacer"></div>
        <h3>Risk colors</h3>
        <div class="config-form-grid config-form-grid-5">
          ${[
            ["ui.risk_colour_green", "Safe"],
            ["ui.risk_colour_amber", "Warn"],
            ["ui.risk_colour_red", "Breach"],
            ["ui.risk_colour_critical", "Critical"],
            ["ui.risk_colour_watchlist", "Watchlist"],
          ].map(([key, label], index) => `
            <div class="form-group">
              <label class="form-label">${label}</label>
              <input class="form-control" type="color" name="${key}" value="${cfgMap[key] || ["#22c55e", "#f59e0b", "#ef4444", "#7c3aed", "#3b82f6"][index]}">
            </div>
          `).join("")}
        </div>
        <div class="config-actions">
          <button type="submit" class="btn btn-primary">Save Changes</button>
        </div>
      </form>
    </div>
  `;
}

async function renderDelegationMatrixTab(body) {
  const data = await api("GET", "/delegation/rules").catch(() => ({ rules: [] }));
  const rules = data.rules || [];

  body.innerHTML = `
    <div class="config-stack">
      <div class="config-section-head">
        <div>
          <h3>Delegation authority matrix</h3>
          <p class="text-muted">Define approval envelope by seniority, rating bucket, tenor, and 4-eyes policy.</p>
        </div>
        <button class="btn btn-primary" onclick="showDelegationRuleModal()">+ Add Rule</button>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Seniority</th>
              <th>Rating Range</th>
              <th>Limit Types</th>
              <th>Max Amount</th>
              <th>Max Tenor</th>
              <th>4-Eyes</th>
              <th>Escalation</th>
              <th>Status</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${rules.map(rule => `
              <tr>
                <td style="text-transform:capitalize;font-weight:600">${safeText(rule.seniority_level)}</td>
                <td>${rule.rating_min_rank || "-"} to ${rule.rating_max_rank || "-"}</td>
                <td>${(rule.limit_types || []).join(", ") || "All"}</td>
                <td>${fmtCurrency(rule.max_approval_amount)}</td>
                <td>${rule.max_approval_tenor_days} days</td>
                <td>${rule.four_eyes_required ? `Yes (${rule.four_eyes_min_level || "-"})` : "No"}</td>
                <td>${rule.escalation_target_role || "-"}</td>
                <td>${pill(rule.status, rule.status)}</td>
                <td><button class="btn btn-sm" onclick='showDelegationRuleModal(${JSON.stringify(rule).replace(/'/g, "&apos;")})'>Edit</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      </div>
      <div class="card config-subcard">
        <div class="card-header"><h3>Authorization Simulator</h3></div>
        <div class="card-body">
          <form onsubmit="runDelegationSimulator(event)">
            <div class="config-form-grid config-form-grid-3">
              <div class="form-group">
                <label class="form-label">Seniority</label>
                <select class="form-control" name="seniority_level">
                  <option>analyst</option><option>officer</option><option>senior</option><option>head</option>
                </select>
              </div>
              <div class="form-group">
                <label class="form-label">Counterparty ID</label>
                <input class="form-control" type="number" name="counterparty_id">
              </div>
              <div class="form-group">
                <label class="form-label">Limit Type</label>
                <input class="form-control" name="limit_type" value="MAR">
              </div>
              <div class="form-group">
                <label class="form-label">Amount</label>
                <input class="form-control" type="number" name="amount" value="1000000" required>
              </div>
              <div class="form-group">
                <label class="form-label">Tenor (days)</label>
                <input class="form-control" type="number" name="tenor_days" value="180" required>
              </div>
            </div>
            <div class="config-actions">
              <button type="submit" class="btn btn-primary">Run Simulator</button>
            </div>
          </form>
          <div id="delegation-sim-result" class="provider-result" style="display:none;margin-top:12px"></div>
        </div>
      </div>
    </div>
  `;
}

async function renderReferenceDataTab(body) {
  const types = await api("GET", "/reference-data/types").catch(() => ({ types: [] }));
  const firstType = types.types?.[0]?.data_type || "country";
  const items = await api("GET", `/reference-data/items?data_type=${encodeURIComponent(firstType)}`).catch(() => ({ items: [] }));

  body.innerHTML = `
    <div class="config-stack">
      <div class="config-section-head">
        <div>
          <h3>Reference Data & Admin</h3>
          <p class="text-muted">Manage countries, currencies, products, sectors, agencies, and other core system masters.</p>
        </div>
        <div style="display:flex;gap:8px">
          <button class="btn btn-secondary" onclick="showReferenceBulkModal()">Bulk Upload</button>
          <button class="btn btn-primary" onclick="showReferenceItemModal()">+ Add Item</button>
        </div>
      </div>
      <div class="config-kpi-grid">
        ${(types.types || []).map(type => `
          <button class="config-kpi-card" onclick="loadReferenceType('${type.data_type}')" style="text-align:left;cursor:pointer">
            <span class="config-kpi-label">${safeText(type.data_type)}</span>
            <strong>${type.item_count}</strong>
            <small>Active and historical items</small>
          </button>
        `).join("")}
      </div>
      <div class="card config-subcard">
        <div class="card-header"><h3 id="reference-data-title">Reference items: ${safeText(firstType)}</h3></div>
        <div class="card-body" id="reference-data-table">
          ${renderReferenceTable(items.items || [])}
        </div>
      </div>
    </div>
  `;
}

function renderReferenceTable(items) {
  if (!items.length) {
    return '<div class="empty-state">No reference items found.</div>';
  }
  return `
    <table class="data-table">
      <thead><tr><th>Type</th><th>Code</th><th>Name</th><th>Status</th><th>Attributes</th><th></th></tr></thead>
      <tbody>
        ${items.map(item => `
          <tr>
            <td>${safeText(item.data_type)}</td>
            <td><strong>${safeText(item.code)}</strong></td>
            <td>${safeText(item.display_name)}</td>
            <td>${pill(item.status, item.status)}</td>
            <td style="max-width:320px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${safeText(JSON.stringify(item.attributes || {}))}</td>
            <td><button class="btn btn-sm" onclick='showReferenceItemModal(${JSON.stringify(item).replace(/'/g, "&apos;")})'>Edit</button></td>
          </tr>
        `).join("")}
      </tbody>
    </table>
  `;
}

async function loadReferenceType(dataType) {
  const title = document.getElementById("reference-data-title");
  const table = document.getElementById("reference-data-table");
  if (title) title.textContent = `Reference items: ${dataType}`;
  if (!table) return;
  showLoading(table);
  const data = await api("GET", `/reference-data/items?data_type=${encodeURIComponent(dataType)}`).catch(() => ({ items: [] }));
  table.innerHTML = renderReferenceTable(data.items || []);
}

async function renderAIControlCenterTab(body) {
  const status = await api("GET", "/ai-settings/status").catch(() => ({}));
  const activeProvider = status.active_provider || status.provider || "claude";
  const connectors = status.connectors || {};
  const footprint = status.ai_footprint || [];
  const opportunities = status.ai_opportunities || [];
  const contextAwareness = status.context_awareness || {};

  body.innerHTML = `
    <div class="config-stack">
      <section class="ai-control-hero">
        <div>
          <div class="eyebrow">AI operating model</div>
          <h2>Provider control center</h2>
          <p class="text-muted">
            Choose which model runs the application, configure each provider independently,
            and validate connectivity without leaving the platform.
          </p>
        </div>
        <div class="ai-control-hero-stats">
          <div class="ai-mini-stat">
            <span>Active provider</span>
            <strong>${titleCase(activeProvider)}</strong>
          </div>
          <div class="ai-mini-stat">
            <span>Context aware</span>
            <strong>${contextAwareness.enabled ? "Yes" : "No"}</strong>
          </div>
          <div class="ai-mini-stat">
            <span>Data egress</span>
            <strong>${safeText(status.data_egress || "-")}</strong>
          </div>
        </div>
      </section>

      <div class="config-kpi-grid">
        <div class="config-kpi-card">
          <span class="config-kpi-label">Active model</span>
          <strong>${safeText(status.model || "-")}</strong>
          <small>${safeText(status.endpoint || "-")}</small>
        </div>
        <div class="config-kpi-card">
          <span class="config-kpi-label">AI-enabled workflows</span>
          <strong>${footprint.length}</strong>
          <small>Chat, triage, narratives, and monitoring</small>
        </div>
        <div class="config-kpi-card">
          <span class="config-kpi-label">Provider choices</span>
          <strong>${Object.keys(connectors).length || 3}</strong>
          <small>Claude, OpenAI, and local model endpoints</small>
        </div>
      </div>

      <section>
        <div class="config-section-head">
          <div>
            <h3>Provider stack</h3>
            <p class="text-muted">Each provider keeps its own endpoint, model, and credential profile.</p>
          </div>
          <button class="btn btn-secondary" onclick="testAI()">Test active provider</button>
        </div>
        <div class="provider-grid">
          ${["claude", "openai", "local"].map(provider => renderAIProviderCard(provider, connectors[provider] || {}, activeProvider)).join("")}
        </div>
      </section>

      <section class="config-two-column">
        <div class="card config-subcard">
          <div class="card-header"><h3>Current AI coverage</h3></div>
          <div class="card-body">
            <div class="feature-list">
              ${footprint.map(item => `
                <div class="feature-item">
                  <strong>${safeText(item.label)}</strong>
                  <span>${safeText(item.description)}</span>
                </div>
              `).join("")}
            </div>
          </div>
        </div>
        <div class="card config-subcard">
          <div class="card-header"><h3>Architecture opportunities</h3></div>
          <div class="card-body">
            <div class="feature-list">
              ${opportunities.map(item => `
                <div class="feature-item">
                  <strong>${safeText(item.title)}</strong>
                  <span>${safeText(item.value)}</span>
                </div>
              `).join("")}
            </div>
          </div>
        </div>
      </section>

      <section class="card config-subcard">
        <div class="card-header"><h3>Context-aware assistant</h3></div>
        <div class="card-body">
          <div class="context-grid">
            <div>
              <strong>Scope</strong>
              <p class="text-muted">${safeText(contextAwareness.scope || "Chat uses the current screen and open record as context.")}</p>
            </div>
            <div>
              <strong>Context sources</strong>
              <p class="text-muted">${safeText(contextAwareness.source || "screen_context + record_context + conversation history")}</p>
            </div>
          </div>
        </div>
      </section>
    </div>
  `;
}

async function renderWorkspaceTab(body) {
  const cfg = await api("GET", "/configuration/").catch(() => ({ configs: [] }));
  const cfgMap = toConfigMap(cfg);
  const theme = cfgMap["ui.theme_mode"] || localStorage.getItem("mvt_credit.theme") || "light";
  const dashboardConfigResult = await api("GET", "/dashboard/config").catch(() => ({ config: null }));
  workspaceDashboardConfig = dashboardConfigResult.config || null;
  const dashboardMode = workspaceDashboardConfig?.viewMode === "tabs" ? "tabs" : "long";

  body.innerHTML = `
    <div class="config-stack">
      <div>
        <h3>Workspace behavior</h3>
        <p class="text-muted">Tune the look and feel of the app without changing underlying credit logic.</p>
      </div>
      <form onsubmit="saveWorkspaceSettings(event)">
        <div class="theme-choice-grid">
          ${renderThemeCard("light", "Light mode", "Brighter review surface for committee and stakeholder walkthroughs.", theme)}
          ${renderThemeCard("dark", "Dark mode", "High-contrast control room for daily monitoring.", theme)}
        </div>
        <div class="card config-subcard">
          <div class="card-header"><h3>Dashboard mode</h3></div>
          <div class="card-body">
            <div class="config-form-grid config-form-grid-2">
              <label class="theme-card ${dashboardMode === "long" ? "theme-card-active" : ""}">
                <input type="radio" name="dashboard_view_mode" value="long" ${dashboardMode === "long" ? "checked" : ""}>
                <div class="theme-preview theme-preview-light"></div>
                <div class="theme-copy">
                  <strong>Long screen</strong>
                  <span>Show all tabs as one scrollable review surface.</span>
                </div>
              </label>
              <label class="theme-card ${dashboardMode === "tabs" ? "theme-card-active" : ""}">
                <input type="radio" name="dashboard_view_mode" value="tabs" ${dashboardMode === "tabs" ? "checked" : ""}>
                <div class="theme-preview theme-preview-dark"></div>
                <div class="theme-copy">
                  <strong>Tabbed workspace</strong>
                  <span>Show one dashboard tab at a time with less scrolling.</span>
                </div>
              </label>
            </div>
            <div class="feature-list" style="margin-top:16px">
              <div class="feature-item">
                <strong>Saved per user</strong>
                <span>The mode, tab structure, widget placement, and chart choices are stored with your dashboard configuration.</span>
              </div>
              <div class="feature-item">
                <strong>Manage details on the dashboard screen</strong>
                <span>Use the dashboard itself to add KPIs, move widgets, rename tabs, and change tab colors.</span>
              </div>
            </div>
          </div>
        </div>
        <div class="card config-subcard">
          <div class="card-header"><h3>Typography system</h3></div>
          <div class="card-body">
            <div class="config-stack">
              <div>
                <p class="text-muted">Every heading, sub-heading, detail line, table cell, modal, and help article should read from this shared scale. This is the part the app has been missing.</p>
              </div>
              <div class="config-form-grid config-form-grid-2">
                <div class="form-group" style="grid-column:1 / -1">
                  <label class="form-label">Font family</label>
                  <input class="form-control" name="ui.font_family" value="${safeAttr(cfgMap["ui.font_family"] || '"Segoe UI", "Helvetica Neue", Arial, sans-serif')}" placeholder='"Segoe UI", "Helvetica Neue", Arial, sans-serif'>
                  <div class="form-hint">Applied across the shell, forms, tables, dialogs, and documentation.</div>
                </div>
                ${TYPOGRAPHY_FIELDS.map(([key, label, hint, min, max, step]) => `
                  <div class="form-group">
                    <label class="form-label">${label}</label>
                    <input
                      class="form-control"
                      type="number"
                      name="${key}"
                      value="${safeAttr(cfgMap[key] || "")}"
                      min="${min}"
                      max="${max}"
                      step="${step}"
                    >
                    <div class="form-hint">${hint}</div>
                  </div>
                `).join("")}
              </div>
            </div>
          </div>
        </div>
        <div class="card config-subcard">
          <div class="card-header"><h3>Text colors by theme</h3></div>
          <div class="card-body">
            <div class="config-form-grid config-form-grid-2">
              ${["light", "dark"].map(mode => `
                <div class="config-stack">
                  <div>
                    <h3>${titleCase(mode)} mode</h3>
                    <p class="text-muted">Semantic text colours for ${mode} theme surfaces.</p>
                  </div>
                  <div class="config-form-grid config-form-grid-2">
                    ${THEME_TEXT_COLOUR_FIELDS.map(([baseKey, label, hint]) => {
                      const fullKey = `${baseKey}_${mode}`;
                      return `
                        <div class="form-group">
                          <label class="form-label">${label}</label>
                          <input class="form-control" type="color" name="${fullKey}" value="${safeAttr(cfgMap[fullKey] || "")}">
                          <div class="form-hint">${hint}</div>
                        </div>
                      `;
                    }).join("")}
                  </div>
                </div>
              `).join("")}
            </div>
          </div>
        </div>
        <div class="card config-subcard">
          <div class="card-header"><h3>Assistant behavior</h3></div>
          <div class="card-body">
            <div class="feature-list">
              <div class="feature-item">
                <strong>Screen-aware chat</strong>
                <span>The chat assistant already receives the current screen, selected record, and conversation thread.</span>
              </div>
              <div class="feature-item">
                <strong>Integrated copilot drawer</strong>
                <span>The assistant now lives in the application shell with a contextual side panel and a concierge bar that adapts to the screen you are viewing.</span>
              </div>
            </div>
            <input type="hidden" name="chat.context_mode" value="screen-aware">
          </div>
        </div>
        <div class="config-actions">
          <button type="button" class="btn btn-secondary" onclick="navigateTo('dashboard')">Open Dashboard</button>
          <button type="submit" class="btn btn-primary">Save Workspace</button>
        </div>
      </form>
    </div>
  `;
}

async function renderAIStudioTab(body) {
  aiStudioOverview = await api("GET", "/ai-studio/overview").catch(() => ({ agents: [], my_context: {} }));
  const agents = aiStudioOverview.agents || [];
  const profile = aiStudioOverview.my_context || {};
  const selectedAgent = agents[0] || null;

  body.innerHTML = `
    <div class="config-stack">
      <section class="ai-control-hero">
        <div>
          <div class="eyebrow">AI Studio</div>
          <h2>Agent prompts and user context</h2>
          <p class="text-muted">
            Configure the agents behind daily briefings, chat, risk narratives, and breach workflows.
            Prompt templates, model settings, and your persistent analyst context all live here.
          </p>
        </div>
        <div class="ai-control-hero-stats">
          <div class="ai-mini-stat">
            <span>Configured agents</span>
            <strong>${agents.length}</strong>
          </div>
          <div class="ai-mini-stat">
            <span>Role profile</span>
            <strong>${safeText(profile.role_profile || profile.role || "-")}</strong>
          </div>
          <div class="ai-mini-stat">
            <span>Answer style</span>
            <strong>${safeText(profile.preferred_answer_style || "-")}</strong>
          </div>
        </div>
      </section>

      <section class="ai-studio-grid">
        <div class="card config-subcard">
          <div class="card-header"><h3>Agent Registry</h3></div>
          <div class="card-body ai-agent-list" id="ai-agent-list">
            ${agents.map(agent => renderAgentListCard(agent, selectedAgent && agent.agent_key === selectedAgent.agent_key)).join("")}
          </div>
        </div>
        <div class="card config-subcard">
          <div class="card-header"><h3>Agent Editor</h3></div>
          <div class="card-body" id="ai-agent-editor">
            ${selectedAgent ? renderAgentEditor(selectedAgent) : '<p class="text-muted">No agent selected.</p>'}
          </div>
        </div>
      </section>

      <section class="config-two-column">
        <div class="card config-subcard">
          <div class="card-header"><h3>My AI Context Profile</h3></div>
          <div class="card-body">
            <form id="ai-context-form" onsubmit="saveMyAIContext(event)">
              <div class="config-form-grid config-form-grid-2">
                <div class="form-group">
                  <label class="form-label">Role profile</label>
                  <input class="form-control" name="role_profile" value="${safeAttr(profile.role_profile || "")}" placeholder="Credit analyst for refined products and utilities">
                </div>
                <div class="form-group">
                  <label class="form-label">Preferred answer style</label>
                  <input class="form-control" name="preferred_answer_style" value="${safeAttr(profile.preferred_answer_style || "")}" placeholder="Concise, challenge-oriented, committee ready">
                </div>
                <div class="form-group">
                  <label class="form-label">Industries covered</label>
                  <input class="form-control" name="industries_covered" value="${safeAttr(profile.industries_covered || "")}" placeholder="Utilities, commodity traders, airlines">
                </div>
                <div class="form-group">
                  <label class="form-label">Commodities covered</label>
                  <input class="form-control" name="commodities_covered" value="${safeAttr(profile.commodities_covered || "")}" placeholder="Crude, products, gas, LNG, power">
                </div>
                <div class="form-group">
                  <label class="form-label">Regions covered</label>
                  <input class="form-control" name="regions_covered" value="${safeAttr(profile.regions_covered || "")}" placeholder="EMEA, US, APAC">
                </div>
                <div class="form-group">
                  <label class="form-label">Risk appetite / posture</label>
                  <input class="form-control" name="risk_appetite" value="${safeAttr(profile.risk_appetite || "")}" placeholder="Conservative, balanced, growth-aware">
                </div>
              </div>
              <div class="form-group">
                <label class="form-label">Default focus areas</label>
                <input class="form-control" name="default_focus_areas" value="${safeAttr(profile.default_focus_areas || "")}" placeholder="Breaches, wrong-way risk, concentration, ratings drift">
              </div>
              <div class="form-group">
                <label class="form-label">Analyst preferences</label>
                <textarea class="form-control" name="analyst_preferences" rows="3" placeholder="Explain rationale, challenge weak assumptions, state missing inputs.">${safeText(profile.analyst_preferences || "")}</textarea>
              </div>
              <div class="form-group">
                <label class="form-label">Context notes</label>
                <textarea class="form-control" name="context_notes" rows="3" placeholder="I support the credit officer for EMEA utilities and want answers framed for portfolio review.">${safeText(profile.context_notes || "")}</textarea>
              </div>
              <div class="config-actions">
                <button type="submit" class="btn btn-primary">Save My Context</button>
              </div>
            </form>
          </div>
        </div>
        <div class="card config-subcard">
          <div class="card-header"><h3>What To Add Next</h3></div>
          <div class="card-body">
            <div class="feature-list">
              <div class="feature-item">
                <strong>Early warning agent</strong>
                <span>Blend breaches, ratings drift, missed settlements, and news to surface forward-looking credit stress.</span>
              </div>
              <div class="feature-item">
                <strong>Committee memo agent</strong>
                <span>Draft a credit committee summary from the current counterparty, limit, and breach context.</span>
              </div>
              <div class="feature-item">
                <strong>Sector specialist agents</strong>
                <span>Create targeted agents for LNG, power, utilities, refined products, and emerging-market sovereign overlays.</span>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  `;
}

function renderAgentListCard(agent, isActive) {
  return `
    <button class="ai-agent-card ${isActive ? "ai-agent-card-active" : ""}" onclick="selectAIStudioAgent('${agent.agent_key}')">
      <div class="ai-agent-card-head">
        <strong>${safeText(agent.name)}</strong>
        <span>${safeText(agent.category)}</span>
      </div>
      <p>${safeText(agent.description || "")}</p>
      <div class="ai-agent-card-meta">
        <span>v${safeText(String(agent.version || 1))}</span>
        <span>${safeText(agent.model_override || "default model")}</span>
      </div>
    </button>
  `;
}

function renderAgentEditor(agent) {
  return `
    <form id="ai-agent-form" onsubmit="saveAIStudioAgent(event, '${agent.agent_key}')">
      <div class="config-form-grid config-form-grid-2">
        <div class="form-group">
          <label class="form-label">Agent name</label>
          <input class="form-control" name="name" value="${safeAttr(agent.name || "")}">
        </div>
        <div class="form-group">
          <label class="form-label">Category</label>
          <input class="form-control" name="category" value="${safeAttr(agent.category || "")}">
        </div>
      </div>
      <div class="form-group">
        <label class="form-label">Description</label>
        <input class="form-control" name="description" value="${safeAttr(agent.description || "")}">
      </div>
      <div class="config-form-grid config-form-grid-3">
        <div class="form-group">
          <label class="form-label">Model override</label>
          <input class="form-control" name="model_override" value="${safeAttr(agent.model_override || "")}" placeholder="Optional">
        </div>
        <div class="form-group">
          <label class="form-label">Temperature</label>
          <input class="form-control" type="number" step="0.1" min="0" max="2" name="temperature" value="${safeAttr(String(agent.temperature ?? 0.3))}">
        </div>
        <div class="form-group">
          <label class="form-label">Max tokens</label>
          <input class="form-control" type="number" min="64" max="32000" name="max_tokens" value="${safeAttr(String(agent.max_tokens ?? 1024))}">
        </div>
      </div>
      <div class="form-group">
        <label class="form-label">Allowed screens</label>
        <input class="form-control" name="allowed_screens" value="${safeAttr(agent.allowed_screens || "")}" placeholder="dashboard, exposures, breaches">
      </div>
      <div class="form-group">
        <label class="form-label">Allowed roles</label>
        <input class="form-control" name="allowed_roles" value="${safeAttr(agent.allowed_roles || "")}" placeholder="credit_officer, risk, admin">
      </div>
      <div class="form-group">
        <label class="form-label">System prompt</label>
        <textarea class="form-control ai-studio-textarea-lg" name="system_prompt">${safeText(agent.system_prompt || "")}</textarea>
      </div>
      <div class="form-group">
        <label class="form-label">Task prompt template</label>
        <textarea class="form-control ai-studio-textarea-md" name="task_prompt_template">${safeText(agent.task_prompt_template || "")}</textarea>
      </div>
      <div class="form-group">
        <label class="form-label">Output instructions</label>
        <textarea class="form-control" rows="3" name="output_instructions">${safeText(agent.output_instructions || "")}</textarea>
      </div>
      <div class="config-actions">
        <button type="submit" class="btn btn-primary">Save Agent</button>
        <button type="button" class="btn btn-secondary" onclick="testAIStudioAgent('${agent.agent_key}')">Test Agent</button>
      </div>
      <div id="ai-agent-test-result" class="provider-result" style="display:none;margin-top:12px"></div>
    </form>
  `;
}

function selectAIStudioAgent(agentKey) {
  const agent = (aiStudioOverview?.agents || []).find(item => item.agent_key === agentKey);
  if (!agent) return;
  const list = document.getElementById("ai-agent-list");
  const editor = document.getElementById("ai-agent-editor");
  if (list) {
    list.innerHTML = (aiStudioOverview.agents || []).map(item => renderAgentListCard(item, item.agent_key === agentKey)).join("");
  }
  if (editor) {
    editor.innerHTML = renderAgentEditor(agent);
  }
}

async function saveAIStudioAgent(e, agentKey) {
  e.preventDefault();
  const form = e.target;
  const payload = collectFormValues(form);
  try {
    const result = await api("PUT", `/ai-studio/agents/${agentKey}`, {
      ...payload,
      temperature: Number(payload.temperature || 0.3),
      max_tokens: Number(payload.max_tokens || 1024),
    });
    showToast("Agent updated", "success");
    const idx = (aiStudioOverview.agents || []).findIndex(item => item.agent_key === agentKey);
    if (idx >= 0) aiStudioOverview.agents[idx] = result.agent;
    selectAIStudioAgent(agentKey);
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

async function testAIStudioAgent(agentKey) {
  const resultEl = document.getElementById("ai-agent-test-result");
  const question = prompt("Test question for this agent:", "What should I focus on today?");
  if (!question || !resultEl) return;
  resultEl.style.display = "block";
  resultEl.className = "provider-result";
  resultEl.textContent = "Running agent test...";
  try {
    const result = await api("POST", `/ai-studio/agents/${agentKey}/test`, {
      question,
      screen_context: currentScreen || "dashboard",
      task_context: "Agent test requested from AI Studio.",
    });
    resultEl.className = "provider-result provider-result-success";
    resultEl.textContent = result.response || "No response";
  } catch (err) {
    resultEl.className = "provider-result provider-result-error";
    resultEl.textContent = err.message || "Test failed";
  }
}

async function saveMyAIContext(e) {
  e.preventDefault();
  const payload = collectFormValues(e.target);
  try {
    const result = await api("PUT", "/ai-studio/my-context", payload);
    aiStudioOverview.my_context = result.profile;
    showToast("AI context updated", "success");
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

async function renderAlertsTab(body) {
  const cfg = await api("GET", "/configuration/").catch(() => ({ configs: [] }));
  const cfgMap = toConfigMap(cfg);

  body.innerHTML = `
    <div class="config-stack">
      <div>
        <h3>Alert routing</h3>
        <p class="text-muted">Configure where operational notices and breach notifications are sent.</p>
      </div>
      <form onsubmit="saveConfigBulk(event)">
        <div class="config-form-grid config-form-grid-2">
          <div class="form-group">
            <label class="form-label">SMTP host</label>
            <input class="form-control" name="alerts.smtp_host" value="${cfgMap["alerts.smtp_host"] || ""}">
          </div>
          <div class="form-group">
            <label class="form-label">SMTP port</label>
            <input class="form-control" type="number" name="alerts.smtp_port" value="${cfgMap["alerts.smtp_port"] || 587}">
          </div>
          <div class="form-group">
            <label class="form-label">From address</label>
            <input class="form-control" name="alerts.smtp_user" value="${cfgMap["alerts.smtp_user"] || ""}">
          </div>
          <div class="form-group">
            <label class="form-label">Recipients</label>
            <input class="form-control" name="alerts.breach_recipients" value="${cfgMap["alerts.breach_recipients"] || ""}">
          </div>
        </div>
        <div class="config-inline-flags">
          <label><input type="checkbox" name="alerts.breach_email_enabled" ${cfgMap["alerts.breach_email_enabled"] === "true" ? "checked" : ""}> Email on breach</label>
          <label><input type="checkbox" name="ai.auto_triage_breaches" ${cfgMap["ai.auto_triage_breaches"] !== "false" ? "checked" : ""}> Auto-triage with AI</label>
        </div>
        <div class="config-actions">
          <button type="submit" class="btn btn-primary">Save Alerts</button>
        </div>
      </form>
    </div>
  `;
}

function renderAIProviderCard(provider, connector, activeProvider) {
  const isActive = provider === activeProvider;
  const displayName = connector.display_name || titleCase(provider);
  const statusText = connector.last_status || "Not tested";
  const statusClass = /online/i.test(statusText) ? "is-online" : /error|offline/i.test(statusText) ? "is-error" : "is-neutral";

  return `
    <article class="provider-card ${isActive ? "provider-card-active" : ""}">
      <div class="provider-card-head">
        <div>
          <div class="provider-card-title-row">
            <h3>${safeText(displayName)}</h3>
            ${isActive ? '<span class="provider-pill provider-pill-active">Active</span>' : ""}
            <span class="provider-pill ${statusClass}">${safeText(statusText)}</span>
          </div>
          <p class="text-muted">${safeText(connector.data_egress || "")}</p>
        </div>
      </div>
      <form id="ai-provider-form-${provider}" class="provider-form" onsubmit="saveAIConnector(event, '${provider}')">
        <div class="form-group">
          <label class="form-label">Display name</label>
          <input class="form-control" name="name" value="${safeAttr(connector.name || displayName)}">
        </div>
        <div class="form-group">
          <label class="form-label">Endpoint</label>
          <input class="form-control" name="host_url" value="${safeAttr(connector.host_url || "")}" placeholder="https://api.example.com/v1">
        </div>
        <div class="provider-form-row">
          <div class="form-group">
            <label class="form-label">Model</label>
            <input class="form-control" name="model" value="${safeAttr(connector.model || "")}" placeholder="gpt-4.1">
          </div>
          <div class="form-group">
            <label class="form-label">Temperature</label>
            <input class="form-control" type="number" step="0.1" min="0" max="2" name="temperature" value="${safeAttr(String(connector.temperature ?? 0.3))}">
          </div>
        </div>
        <div class="provider-form-row">
          <div class="form-group">
            <label class="form-label">Max tokens</label>
            <input class="form-control" type="number" min="1" max="32000" name="max_tokens" value="${safeAttr(String(connector.max_tokens ?? 1024))}">
          </div>
          <div class="form-group">
            <label class="form-label">API key</label>
            <input class="form-control" type="password" name="api_key" value="" placeholder="${safeAttr(connector.key_configured ? `Stored: ${connector.api_key_masked}` : "Enter provider key")}" ${provider === "local" ? "" : ""}>
            <div class="form-hint">${connector.requires_key ? "Leave blank to keep the stored key." : "Optional for local gateways that still expect bearer auth."}</div>
          </div>
        </div>
        <label class="config-inline-checkbox">
          <input type="checkbox" name="clear_api_key">
          Clear stored API key on save
        </label>
        ${connector.last_error ? `<div class="provider-result provider-result-error">${safeText(connector.last_error)}</div>` : ""}
        <div class="provider-actions">
          <button type="submit" class="btn btn-primary">Save</button>
          <button type="button" class="btn btn-secondary" onclick="activateAIProvider('${provider}')">${isActive ? "Selected" : "Use Provider"}</button>
          <button type="button" class="btn btn-secondary" onclick="testAIProvider('${provider}')">Test</button>
        </div>
        <div class="provider-meta">
          <span>${connector.key_configured ? "Credential stored" : "No credential stored"}</span>
          <span>${connector.last_connected_at ? `Last online ${new Date(connector.last_connected_at).toLocaleString()}` : "No successful connection recorded yet"}</span>
        </div>
        <div id="ai-provider-result-${provider}" class="provider-result" style="display:none"></div>
      </form>
    </article>
  `;
}

function renderThemeCard(value, title, description, selectedTheme) {
  return `
    <label class="theme-card ${selectedTheme === value ? "theme-card-active" : ""}">
      <input type="radio" name="ui.theme_mode" value="${value}" ${selectedTheme === value ? "checked" : ""}>
      <div class="theme-preview theme-preview-${value}"></div>
      <div class="theme-copy">
        <strong>${title}</strong>
        <span>${description}</span>
      </div>
    </label>
  `;
}

async function saveConfigBulk(e) {
  e.preventDefault();
  const updates = collectFormValues(e.target);
  try {
    await api("POST", "/configuration/bulk-update", { configs: updates });
    showToast("Configuration saved", "success");
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

async function saveWorkspaceSettings(e) {
  e.preventDefault();
  const updates = collectFormValues(e.target);
  try {
    const configUpdates = { ...updates };
    const dashboardViewMode = configUpdates.dashboard_view_mode;
    delete configUpdates.dashboard_view_mode;

    await api("POST", "/configuration/bulk-update", { configs: configUpdates });

    if (dashboardViewMode) {
      const nextDashboardConfig = {
        ...(workspaceDashboardConfig || {}),
        viewMode: dashboardViewMode === "tabs" ? "tabs" : "long",
      };
      const savedDashboard = await api("PUT", "/dashboard/config", nextDashboardConfig).catch(() => null);
      workspaceDashboardConfig = savedDashboard?.config || nextDashboardConfig;
    }

    if (typeof refreshUiSettings === "function") {
      await refreshUiSettings(true);
    }
    if (typeof applyTheme === "function") {
      applyTheme(updates["ui.theme_mode"] || "light", false);
    }
    showToast("Workspace settings saved", "success");
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

async function saveAIConnector(e, provider, options = {}) {
  if (e && typeof e.preventDefault === "function") e.preventDefault();

  const form = document.getElementById(`ai-provider-form-${provider}`);
  if (!form) return;

  const data = collectFormValues(form);
  const payload = {
    name: data.name || titleCase(provider),
    host_url: data.host_url || "",
    model: data.model || "",
    temperature: Number(data.temperature || 0.3),
    max_tokens: Number(data.max_tokens || 1024),
    api_key: data.api_key || "",
    clear_api_key: data.clear_api_key === "true",
    make_active: Boolean(options.makeActive),
  };

  try {
    await api("PUT", `/ai-settings/connectors/${provider}`, payload);
    if (typeof refreshAIProviderBadge === "function") {
      await refreshAIProviderBadge();
    }
    if (options.toast !== false) {
      showToast(`${titleCase(provider)} settings saved`, "success");
    }
    if (options.refresh !== false) {
      await renderAIControlCenterTab(document.getElementById("config-tab-body"));
    }
  } catch (err) {
    showToast("Error: " + err.message, "error");
    throw err;
  }
}

async function activateAIProvider(provider) {
  try {
    await saveAIConnector(null, provider, { makeActive: true, toast: false });
    showToast(`${titleCase(provider)} is now active`, "success");
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

async function testAIProvider(provider) {
  const resultEl = document.getElementById(`ai-provider-result-${provider}`);
  if (!resultEl) return;

  resultEl.style.display = "block";
  resultEl.className = "provider-result";
  resultEl.textContent = "Saving current settings and testing connectivity...";

  try {
    await saveAIConnector(null, provider, { refresh: false, toast: false });
    const test = await api("POST", "/ai-settings/test", {
      provider,
      prompt: "Reply with exactly: MVT CREDIT ONLINE",
    });

    if (test.success) {
      resultEl.className = "provider-result provider-result-success";
      resultEl.textContent = `${titleCase(provider)} online in ${test.latency_ms || "-"} ms. Response: ${test.response || "-"}`;
    } else {
      resultEl.className = "provider-result provider-result-error";
      resultEl.textContent = test.error || "Connection test failed";
    }
  } catch (err) {
    resultEl.className = "provider-result provider-result-error";
    resultEl.textContent = err.message || "Connection test failed";
  }
}

async function testAI() {
  try {
    const test = await api("POST", "/ai-settings/test", {});
    if (test.success) {
      showToast(`${titleCase(test.provider)} online`, "success");
    } else {
      showToast(test.error || "AI test failed", "error");
    }
    await renderAIControlCenterTab(document.getElementById("config-tab-body"));
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

function showDelegationRuleModal(existing = null) {
  const ex = existing || {};
  openModal(`
    <div class="modal" style="padding:0;max-width:700px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">${ex.id ? "Edit" : "New"} Delegation Rule</h2>
        <button class="btn btn-sm" onclick="closeModal()">✕</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveDelegationRule(event, ${ex.id || "null"})">
          <div class="config-form-grid config-form-grid-3">
            <div class="form-group"><label class="form-label">Seniority</label><select class="form-control" name="seniority_level"><option ${ex.seniority_level === "analyst" ? "selected" : ""}>analyst</option><option ${ex.seniority_level === "officer" ? "selected" : ""}>officer</option><option ${ex.seniority_level === "senior" ? "selected" : ""}>senior</option><option ${ex.seniority_level === "head" ? "selected" : ""}>head</option></select></div>
            <div class="form-group"><label class="form-label">Rating Min Rank</label><input class="form-control" type="number" name="rating_min_rank" value="${safeAttr(String(ex.rating_min_rank || ""))}"></div>
            <div class="form-group"><label class="form-label">Rating Max Rank</label><input class="form-control" type="number" name="rating_max_rank" value="${safeAttr(String(ex.rating_max_rank || ""))}"></div>
            <div class="form-group"><label class="form-label">Max Amount</label><input class="form-control" type="number" name="max_approval_amount" required value="${safeAttr(String(ex.max_approval_amount || ""))}"></div>
            <div class="form-group"><label class="form-label">Max Tenor Days</label><input class="form-control" type="number" name="max_approval_tenor_days" required value="${safeAttr(String(ex.max_approval_tenor_days || ""))}"></div>
            <div class="form-group"><label class="form-label">Limit Types (comma separated)</label><input class="form-control" name="limit_types" value="${safeAttr((ex.limit_types || []).join(", "))}" placeholder="MAR, PFE"></div>
            <div class="form-group"><label class="form-label">4-Eyes Min Level</label><input class="form-control" name="four_eyes_min_level" value="${safeAttr(ex.four_eyes_min_level || "")}"></div>
            <div class="form-group"><label class="form-label">Escalation Target Role</label><input class="form-control" name="escalation_target_role" value="${safeAttr(ex.escalation_target_role || "")}"></div>
            <div class="form-group"><label class="form-label">Escalation Trigger</label><input class="form-control" name="escalation_trigger" value="${safeAttr(ex.escalation_trigger || "")}" placeholder="Amount > 50m"></div>
            <div class="form-group"><label class="form-label">Effective From</label><input class="form-control" type="date" name="effective_from" value="${safeAttr((ex.effective_from || "").split(" ")[0].split("T")[0] || "")}"></div>
            <div class="form-group"><label class="form-label">Effective To</label><input class="form-control" type="date" name="effective_to" value="${safeAttr((ex.effective_to || "").split(" ")[0].split("T")[0] || "")}"></div>
            <div class="form-group"><label class="form-label">Status</label><select class="form-control" name="status"><option ${ex.status === "Active" ? "selected" : ""}>Active</option><option ${ex.status === "Inactive" ? "selected" : ""}>Inactive</option></select></div>
          </div>
          <label class="config-inline-checkbox" style="margin-top:8px"><input type="checkbox" name="four_eyes_required" ${ex.four_eyes_required ? "checked" : ""}> 4-eyes required</label>
          <div class="config-actions">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Rule</button>
          </div>
        </form>
      </div>
    </div>
  `);
}

async function saveDelegationRule(e, id) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const body = Object.fromEntries(fd.entries());
  body.max_approval_amount = parseFloat(body.max_approval_amount);
  body.max_approval_tenor_days = parseInt(body.max_approval_tenor_days, 10);
  body.rating_min_rank = body.rating_min_rank ? parseInt(body.rating_min_rank, 10) : null;
  body.rating_max_rank = body.rating_max_rank ? parseInt(body.rating_max_rank, 10) : null;
  body.limit_types = (body.limit_types || "").split(",").map(x => x.trim()).filter(Boolean);
  body.four_eyes_required = fd.get("four_eyes_required") === "on";
  try {
    if (id) {
      await api("PUT", `/delegation/rules/${id}`, body);
    } else {
      await api("POST", "/delegation/rules", body);
    }
    closeModal();
    await renderDelegationMatrixTab(document.getElementById("config-tab-body"));
    showToast("Delegation rule saved", "success");
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

async function runDelegationSimulator(e) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const body = Object.fromEntries(fd.entries());
  body.amount = parseFloat(body.amount);
  body.tenor_days = parseInt(body.tenor_days, 10);
  if (body.counterparty_id) body.counterparty_id = parseInt(body.counterparty_id, 10);
  const host = document.getElementById("delegation-sim-result");
  host.style.display = "block";
  host.className = "provider-result";
  host.textContent = "Running simulation...";
  try {
    const result = await api("POST", "/delegation/simulate", body);
    const sim = result.simulation || {};
    host.className = "provider-result " + (sim.allowed ? "provider-result-success" : "provider-result-error");
    host.textContent = `${sim.allowed ? "Allowed" : "Blocked"}\n${sim.reason}\nMax amount: ${fmtCurrency(sim.max_allowed)} | Max tenor: ${sim.max_tenor} days${sim.matched_rule_id ? ` | Rule #${sim.matched_rule_id}` : ""}`;
  } catch (err) {
    host.className = "provider-result provider-result-error";
    host.textContent = err.message || "Simulation failed";
  }
}

function showReferenceItemModal(existing = null) {
  const ex = existing || {};
  openModal(`
    <div class="modal" style="padding:0;max-width:680px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">${ex.id ? "Edit" : "New"} Reference Item</h2>
        <button class="btn btn-sm" onclick="closeModal()">✕</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveReferenceItem(event, ${ex.id || "null"})">
          <div class="config-form-grid config-form-grid-2">
            <div class="form-group"><label class="form-label">Type</label><input class="form-control" name="data_type" required value="${safeAttr(ex.data_type || "")}" placeholder="country"></div>
            <div class="form-group"><label class="form-label">Code</label><input class="form-control" name="code" required value="${safeAttr(ex.code || "")}" placeholder="US"></div>
            <div class="form-group"><label class="form-label">Display Name</label><input class="form-control" name="display_name" required value="${safeAttr(ex.display_name || "")}"></div>
            <div class="form-group"><label class="form-label">Status</label><select class="form-control" name="status"><option ${ex.status === "Active" ? "selected" : ""}>Active</option><option ${ex.status === "Deprecated" ? "selected" : ""}>Deprecated</option><option ${ex.status === "Pending" ? "selected" : ""}>Pending</option></select></div>
          </div>
          <div class="form-group"><label class="form-label">Description</label><input class="form-control" name="description" value="${safeAttr(ex.description || "")}"></div>
          <div class="form-group"><label class="form-label">Attributes JSON</label><textarea class="form-control" rows="5" name="attributes_json">${safeText(JSON.stringify(ex.attributes || {}, null, 2))}</textarea></div>
          <div class="config-actions">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Item</button>
          </div>
        </form>
      </div>
    </div>
  `);
}

async function saveReferenceItem(e, id) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const body = Object.fromEntries(fd.entries());
  try {
    body.attributes = body.attributes_json ? JSON.parse(body.attributes_json) : {};
  } catch (_) {
    showToast("Attributes JSON is invalid", "error");
    return;
  }
  delete body.attributes_json;
  try {
    if (id) {
      await api("PUT", `/reference-data/items/${id}`, body);
    } else {
      await api("POST", "/reference-data/items", body);
    }
    closeModal();
    await renderReferenceDataTab(document.getElementById("config-tab-body"));
    showToast("Reference item saved", "success");
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

function showReferenceBulkModal() {
  openModal(`
    <div class="modal" style="padding:0;max-width:680px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">Bulk Upload Reference Data</h2>
        <button class="btn btn-sm" onclick="closeModal()">✕</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <p class="text-muted" style="margin-bottom:12px">Upload CSV with columns like <code>data_type,code,display_name,description,status</code>.</p>
        <input id="reference-bulk-file" type="file" accept=".csv" class="form-control">
        <div class="config-actions">
          <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
          <button type="button" class="btn btn-primary" onclick="submitReferenceBulk()">Validate & Import</button>
        </div>
        <div id="reference-bulk-result" style="display:none;white-space:pre-wrap"></div>
      </div>
    </div>
  `);
}

async function submitReferenceBulk() {
  const file = document.getElementById("reference-bulk-file")?.files?.[0];
  const host = document.getElementById("reference-bulk-result");
  if (!file || !host) {
    showToast("Choose a CSV file first", "warn");
    return;
  }
  const rows = parseCsvText(await file.text());
  host.style.display = "block";
  host.textContent = "Validating...";
  const preview = await api("POST", "/reference-data/bulk-upsert", { rows, dry_run: true });
  if (preview.errors?.length) {
    host.textContent = `Validation errors:\n${preview.errors.map(err => `Row ${err.row}: ${err.message}`).join("\n")}`;
    return;
  }
  const commit = await api("POST", "/reference-data/bulk-upsert", { rows, dry_run: false });
  host.textContent = `Imported successfully. Created: ${commit.created || 0}, Updated: ${commit.updated || 0}`;
  await renderReferenceDataTab(document.getElementById("config-tab-body"));
}

function collectFormValues(form) {
  const updates = {};
  const fd = new FormData(form);
  fd.forEach((value, key) => {
    updates[key] = value === "on" ? "true" : value;
  });
  form.querySelectorAll('input[type="checkbox"]').forEach(cb => {
    if (!cb.checked && cb.name) updates[cb.name] = "false";
  });
  return updates;
}

function toConfigMap(cfg) {
  const map = {};
  const rows = cfg.configs || cfg || [];
  rows.forEach(item => {
    map[item.key] = item.value;
  });
  return map;
}

function titleCase(value) {
  return String(value || "")
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map(part => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function safeText(value) {
  return String(value == null ? "" : value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function safeAttr(value) {
  return safeText(value)
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
