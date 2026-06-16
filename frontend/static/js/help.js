/* ============================================================================
   MVT-Credit - help.js
   Local, file-backed Help Center
   ============================================================================ */

screenLoaders["help"] = loadHelpCenter;

const helpCenterState = {
  items: [],
  filteredItems: [],
  selectedArticleId: "",
  query: "",
};

const HELP_GROUP_ORDER = ["Credit", "Risk", "Tools", "Support"];
let helpLayoutResizeBound = false;

async function loadHelpCenter(params = {}) {
  const content = document.getElementById("main-content");
  content.innerHTML = `
    <div class="page-header">
      <div class="page-header-left">
        <h1>Help Center</h1>
        <p>Local documentation loaded directly from the source tree.</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary ai-btn" onclick="openCopilot(); sendCopilotMessage('What can you help me do in this application?')">Ask Agent</button>
      </div>
    </div>

    <div class="card docs-search-card">
      <div class="card-body docs-search-body">
        <div class="docs-search-row">
          <input id="help-search" class="form-control docs-search-input" placeholder="Search screens, workflows, prompts, or actions">
          <button class="btn btn-primary" onclick="runHelpSearch()">Search</button>
          <button class="btn btn-secondary" onclick="resetHelpSearch()">Show All</button>
        </div>
        <div class="docs-search-tip">
          Loaded from <code>docs/help/catalog.json</code>. No database dependency for the Help Center screen.
        </div>
      </div>
    </div>

    <div class="card docs-shell-card">
      <div class="card-body docs-shell-card-body">
        <div class="docs-shell">
          <aside class="docs-nav-panel">
            <div class="docs-nav-header">
              <div class="kpi-label">Documentation</div>
              <h3>Workspaces and guides</h3>
              <p>Choose a screen or workflow on the left and read the details on the right.</p>
              <div id="docs-nav-meta" class="docs-nav-meta"></div>
            </div>
            <div id="help-tree" class="docs-nav-tree"></div>
          </aside>
          <section id="help-detail" class="docs-detail-panel"></section>
        </div>
      </div>
    </div>
  `;

  const searchBox = document.getElementById("help-search");
  if (searchBox) {
    searchBox.value = params.query || "";
    searchBox.addEventListener("keydown", event => {
      if (event.key === "Enter") {
        event.preventDefault();
        runHelpSearch();
      }
    });
  }

  ensureHelpLayoutSizing();
  syncHelpLayoutHeight();
  await loadHelpCatalogData(params);
}

async function loadHelpCatalogData(params = {}) {
  const tree = document.getElementById("help-tree");
  const detail = document.getElementById("help-detail");
  if (!tree || !detail) return;

  const requestId = params.__requestId;
  showLoading(tree);
  showLoading(detail);

  try {
    const response = await fetch("/help-docs/catalog.json", { cache: "no-store" });
    if (!response.ok) throw new Error(`Static help load failed (${response.status})`);
    const items = await response.json();
    if (typeof isCurrentNavigation === "function" && !isCurrentNavigation("help", requestId)) return;

    helpCenterState.items = Array.isArray(items) ? items : [];
    helpCenterState.query = params.query || "";
    filterLocalHelp(helpCenterState.query);
    helpCenterState.selectedArticleId = params.article
      || helpCenterState.filteredItems[0]?.id
      || helpCenterState.items[0]?.id
      || "";

    renderHelpTree();
    renderHelpDetail();
  } catch (err) {
    tree.innerHTML = `<div class="docs-empty-state">Help content is unavailable: ${safeText(err.message)}</div>`;
    detail.innerHTML = `<div class="docs-empty-state">Help content is unavailable right now.</div>`;
  }
}

function normalizeHelpText(value) {
  return String(value || "").toLowerCase().replaceAll("_", " ").replaceAll("-", " ");
}

function filterLocalHelp(query) {
  const normalized = normalizeHelpText(query).trim();
  helpCenterState.query = query || "";

  if (!normalized) {
    helpCenterState.filteredItems = [...helpCenterState.items];
  } else {
    const tokens = normalized.split(/\s+/).filter(Boolean);
    helpCenterState.filteredItems = [...helpCenterState.items]
      .map(item => ({ item, score: scoreHelpItem(item, normalized, tokens) }))
      .filter(entry => entry.score > 0)
      .sort((a, b) => b.score - a.score || a.item.title.localeCompare(b.item.title))
      .map(entry => entry.item);
  }

  if (!helpCenterState.filteredItems.some(item => item.id === helpCenterState.selectedArticleId)) {
    helpCenterState.selectedArticleId = helpCenterState.filteredItems[0]?.id || "";
  }
}

function scoreHelpItem(item, normalizedQuery, tokens) {
  const fields = [
    item.id,
    item.title,
    item.screen,
    item.category,
    item.summary,
    item.why_it_matters,
    ...(item.steps || []),
    ...(item.features || []),
    ...(item.quick_questions || []),
    ...(item.automation_examples || []),
  ].map(normalizeHelpText);

  let score = 0;
  for (const field of fields) {
    if (field.includes(normalizedQuery)) score += 8;
    for (const token of tokens) {
      if (field.includes(token)) score += 2;
    }
  }
  if (normalizeHelpText(item.screen) === normalizedQuery || normalizeHelpText(item.id) === normalizedQuery) {
    score += 12;
  }
  return score;
}

async function runHelpSearch() {
  const query = document.getElementById("help-search")?.value?.trim() || "";
  filterLocalHelp(query);
  renderHelpTree();
  renderHelpDetail();
}

function resetHelpSearch() {
  const input = document.getElementById("help-search");
  if (input) input.value = "";
  filterLocalHelp("");
  renderHelpTree();
  renderHelpDetail();
}

function buildHelpGroups() {
  const groups = new Map();
  for (const item of helpCenterState.filteredItems) {
    const key = item.category || "Other";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(item);
  }

  return Array.from(groups.entries()).sort((a, b) => {
    const aRank = HELP_GROUP_ORDER.indexOf(a[0]);
    const bRank = HELP_GROUP_ORDER.indexOf(b[0]);
    const left = aRank === -1 ? 999 : aRank;
    const right = bRank === -1 ? 999 : bRank;
    if (left !== right) return left - right;
    return a[0].localeCompare(b[0]);
  });
}

function renderHelpTree() {
  const host = document.getElementById("help-tree");
  const meta = document.getElementById("docs-nav-meta");
  if (!host) return;

  const filteredCount = helpCenterState.filteredItems.length;
  const totalCount = helpCenterState.items.length;
  if (meta) {
    meta.innerHTML = `
      <span class="docs-meta-pill">${filteredCount} topic${filteredCount === 1 ? "" : "s"}</span>
      ${helpCenterState.query ? `<span class="docs-meta-pill docs-meta-pill-accent">Search: ${safeText(helpCenterState.query)}</span>` : ""}
      <span class="docs-meta-pill">${totalCount} loaded</span>
    `;
  }

  if (!filteredCount) {
    host.innerHTML = `<div class="docs-empty-state">No documentation matched your search.</div>`;
    return;
  }

  host.innerHTML = buildHelpGroups().map(([group, items]) => `
    <section class="docs-group">
      <div class="docs-group-title">${safeText(group)}</div>
      <div class="docs-group-list">
        ${items.map(item => {
          const isSelected = item.id === helpCenterState.selectedArticleId;
          const isAgentReady = (item.automation_examples || []).length > 0;
          return `
            <button
              class="docs-topic ${isSelected ? "docs-topic-active" : ""}"
              onclick="selectHelpArticle('${safeAttr(item.id)}')"
            >
              <div class="docs-topic-main">
                <div class="docs-topic-title-row">
                  <strong>${safeText(item.title)}</strong>
                  ${isAgentReady ? `<span class="docs-topic-badge">Agent</span>` : ""}
                </div>
                <div class="docs-topic-slug">${safeText(item.screen || item.id)}</div>
              </div>
            </button>
          `;
        }).join("")}
      </div>
    </section>
  `).join("");
}

function selectHelpArticle(articleId) {
  helpCenterState.selectedArticleId = articleId;
  renderHelpTree();
  renderHelpDetail();
  scrollHelpDetailToTop();
}

function renderHelpDetail() {
  const host = document.getElementById("help-detail");
  if (!host) return;

  const item = helpCenterState.filteredItems.find(entry => entry.id === helpCenterState.selectedArticleId)
    || helpCenterState.items.find(entry => entry.id === helpCenterState.selectedArticleId);

  if (!item) {
    host.innerHTML = `<div class="docs-empty-state">Select a documentation topic from the left.</div>`;
    return;
  }

  const features = item.features || [];
  const steps = item.steps || [];
  const quickQuestions = item.quick_questions || [];
  const automationExamples = item.automation_examples || [];

  host.innerHTML = `
    <div class="docs-detail-wrap">
      <div class="docs-detail-hero">
        <div class="docs-detail-copy">
          <div class="kpi-label">${safeText(item.category || "Guide")}</div>
          <h2>${safeText(item.title)}</h2>
          <p>${safeText(item.summary || "")}</p>
        </div>
        <div class="docs-detail-actions">
          ${item.screen ? `<button class="btn btn-primary btn-sm" onclick="navigateTo('${safeAttr(item.screen)}')">Open Screen</button>` : ""}
          <button class="btn btn-secondary btn-sm ai-btn" onclick="openCopilot(); sendCopilotMessage('How do I use ${escapeForSingleQuotes(item.title)}?')">Ask Agent</button>
          <button class="btn btn-secondary btn-sm" onclick="openScreenHelp('${safeAttr(item.screen || item.id)}')">Page Help</button>
        </div>
      </div>

      <div class="card docs-focus-card">
        <div class="card-body">
          <strong>Why this page matters</strong>
          <p class="text-muted docs-focus-copy">${safeText(item.why_it_matters || "")}</p>
        </div>
      </div>

      <div class="docs-detail-grid">
        <div class="card">
          <div class="card-body">
            <div class="docs-section-head">
              <strong>How to use it</strong>
              <span class="docs-meta-pill">${steps.length} steps</span>
            </div>
            <div class="docs-step-list">
              ${steps.map((step, index) => `
                <div class="docs-step">
                  <div class="docs-step-index">${index + 1}</div>
                  <div class="docs-step-copy">${safeText(step)}</div>
                </div>
              `).join("")}
            </div>
          </div>
        </div>

        <div class="docs-side-column">
          <div class="card">
            <div class="card-body">
              <div class="docs-section-head">
                <strong>Available features</strong>
                <span class="docs-meta-pill">${features.length}</span>
              </div>
              <div class="docs-chip-list">
                ${features.map(feature => `<span class="cp-chip">${safeText(feature)}</span>`).join("")}
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-body">
              <div class="docs-section-head">
                <strong>Good agent prompts</strong>
                <span class="docs-meta-pill docs-meta-pill-accent">AI ready</span>
              </div>
              <div class="docs-prompt-list">
                ${quickQuestions.map(prompt => `
                  <button class="btn btn-secondary btn-sm docs-prompt-btn" onclick="openCopilot(); sendCopilotMessage('${escapeForSingleQuotes(prompt)}')">${safeText(prompt)}</button>
                `).join("")}
              </div>
            </div>
          </div>
        </div>
      </div>

      ${automationExamples.length ? `
        <div class="card">
          <div class="card-body">
            <div class="docs-section-head">
              <strong>Agent-enabled actions</strong>
              <span class="docs-meta-pill docs-meta-pill-accent">Run from chat</span>
            </div>
            <div class="docs-action-list">
              ${automationExamples.map(example => `
                <div class="docs-action-card">
                  <code>${safeText(example)}</code>
                  <button class="btn btn-primary btn-sm" onclick="openCopilot(); sendCopilotMessage('${escapeForSingleQuotes(example)}')">Run with Agent</button>
                </div>
              `).join("")}
            </div>
          </div>
        </div>
      ` : ""}
    </div>
  `;

  scrollHelpDetailToTop();
}

function ensureHelpLayoutSizing() {
  if (helpLayoutResizeBound) return;
  helpLayoutResizeBound = true;
  window.addEventListener("resize", syncHelpLayoutHeight);
}

function syncHelpLayoutHeight() {
  const content = document.getElementById("main-content");
  const shellCard = document.querySelector(".docs-shell-card");
  const shell = document.querySelector(".docs-shell");
  if (!content || !shellCard || !shell || currentScreen !== "help") return;

  const contentRect = content.getBoundingClientRect();
  const shellCardRect = shellCard.getBoundingClientRect();
  const availableHeight = Math.floor(contentRect.bottom - shellCardRect.top);
  const clampedHeight = Math.max(420, availableHeight);
  shellCard.style.height = `${clampedHeight}px`;
}

function scrollHelpDetailToTop() {
  const detail = document.getElementById("help-detail");
  if (!detail) return;
  detail.scrollTop = 0;
}
