/* ============================================================================
   MVT-Credit - app.js
   Core SPA shell
   ============================================================================ */

let authToken = null;
let currentUser = null;
let currentScreen = "dashboard";
let currentRecord = null;
let lastUserAction = null;
let screenHelpEnhancerObserver = null;
let navigationRequestId = 0;
let topbarKpiIntervalId = null;
let navigationAbortController = null;
let modalStack = [];

const THEME_STORAGE_KEY = "mvt_credit.theme";
const screenLoaders = {};
const resourceCache = new Map();
const screenScriptPromises = new Map();
const SCREEN_SCRIPT_MANIFEST = {
  dashboard: "/static/js/dashboard.js?v=20260624-rating-exposure-layered",
  "executive-dashboard": "/static/js/executive-dashboard.js?v=20260624-rating-exposure-layered",
  counterparties: "/static/js/counterparties.js?v=20260613-navigation-abort",
  "counterparty-detail": "/static/js/counterparties.js?v=20260613-navigation-abort",
  limits: "/static/js/limits.js?v=20260613-limit-actions",
  "credit-notes": "/static/js/credit-notes.js?v=20260616-credit-notes",
  "pre-deal": "/static/js/pre-deal.js?v=20260617-predeal-history",
  "pre-deal-check": "/static/js/pre-deal.js?v=20260617-predeal-history",
  "manual-trades": "/static/js/manual-trades.js?v=20260612-standalone-p1",
  exposures: "/static/js/exposures.js?v=20260612-org-umbrella",
  "atlas-credit": "/static/js/atlas-credit.js?v=20260621-atlas-credit",
  breaches: "/static/js/breaches.js",
  "breach-detail": "/static/js/breaches.js",
  ratings: "/static/js/ratings.js?v=20260613-ratings-workspace",
  config: "/static/js/config.js?v=20260612-theme-refresh",
  "market-data": "/static/js/market-data.js?v=20260612-standalone-p1",
  help: "/static/js/help.js?v=20260612-help-scroll-fix",
  architecture: "/static/js/architecture.js?v=20260617-business-diagram",
  "agent-registry": "/static/js/ai-ops.js?v=20260611-ai-ops-split",
  "ai-ops": "/static/js/ai-ops.js?v=20260611-ai-ops-split",
  compliance: "/static/js/ai-ops.js?v=20260611-ai-ops-split",
};
const DEFAULT_THEME = "light";
const DEFAULT_UI_SETTINGS = {
  "ui.theme_mode": "light",
  "ui.font_family": '"Segoe UI", "Helvetica Neue", Arial, sans-serif',
  "ui.font_size_body": "16",
  "ui.font_size_detail": "15",
  "ui.font_size_caption": "13",
  "ui.font_size_label": "12",
  "ui.font_size_page_title": "30",
  "ui.font_size_section_title": "22",
  "ui.font_size_card_title": "18",
  "ui.font_size_kpi_value": "32",
  "ui.font_size_kpi_label": "12",
  "ui.font_size_table": "15",
  "ui.font_size_modal_title": "22",
  "ui.line_height_body": "1.6",
  "ui.line_height_detail": "1.55",
  "ui.line_height_tight": "1.3",
  "ui.text_color_heading_light": "#0f172a",
  "ui.text_color_primary_light": "#1e293b",
  "ui.text_color_secondary_light": "#475569",
  "ui.text_color_muted_light": "#64748b",
  "ui.text_color_heading_dark": "#f8fafc",
  "ui.text_color_primary_dark": "#e2e8f0",
  "ui.text_color_secondary_dark": "#cbd5e1",
  "ui.text_color_muted_dark": "#94a3b8",
};
let uiSettingsCache = { ...DEFAULT_UI_SETTINGS };
let uiSettingsLoaded = false;
const LOGIN_PROFILES = {
  standard: {
    email: "anna.smith@company.com",
    password: "CreditOfficer2026!",
  },
  executive: {
    email: "olivia.cro@company.com",
    password: "Executive2026!",
  },
};

function getResourceCache(key, maxAgeMs = 0) {
  const entry = resourceCache.get(key);
  if (!entry) return null;

  const ageMs = Date.now() - entry.cachedAt;
  return {
    value: entry.value,
    cachedAt: entry.cachedAt,
    ageMs,
    isExpired: maxAgeMs > 0 ? ageMs > maxAgeMs : false,
  };
}

function setResourceCache(key, value) {
  resourceCache.set(key, {
    value,
    cachedAt: Date.now(),
  });
  return value;
}

function clearResourceCache(prefix) {
  if (!prefix) {
    resourceCache.clear();
    return;
  }

  Array.from(resourceCache.keys()).forEach(key => {
    if (key === prefix || key.startsWith(prefix)) {
      resourceCache.delete(key);
    }
  });
}

function configPayloadToMap(payload) {
  const map = {};
  const rows = payload?.configs || payload || [];
  rows.forEach(item => {
    if (item?.key) map[item.key] = item.value;
  });
  return map;
}

function setLoginProfile(profileKey) {
  const profile = LOGIN_PROFILES[profileKey] || LOGIN_PROFILES.standard;
  const email = document.getElementById("login-email");
  const password = document.getElementById("login-password");
  if (email) email.value = profile.email;
  if (password) password.value = profile.password;

  document.querySelectorAll(".login-profile-card").forEach(node => {
    node.classList.toggle("is-active", node.id === `login-profile-${profileKey}`);
  });
}

function clampNumber(value, fallback, min, max) {
  const parsed = Number.parseFloat(value);
  if (!Number.isFinite(parsed)) return fallback;
  return Math.min(max, Math.max(min, parsed));
}

function toPx(value, fallback, min = 10, max = 56) {
  return `${clampNumber(value, fallback, min, max)}px`;
}

function toLineHeight(value, fallback) {
  return String(clampNumber(value, fallback, 1.1, 2));
}

function applyUiSettings(settings = {}) {
  const merged = { ...DEFAULT_UI_SETTINGS, ...settings };
  uiSettingsCache = merged;
  uiSettingsLoaded = true;

  const root = document.documentElement.style;
  const fontFamily = merged["ui.font_family"] || DEFAULT_UI_SETTINGS["ui.font_family"];

  root.setProperty("--font-family-base", fontFamily);
  root.setProperty("--font", fontFamily);
  root.setProperty("--font-size-body", toPx(merged["ui.font_size_body"], 16, 14, 24));
  root.setProperty("--font-size-detail", toPx(merged["ui.font_size_detail"], 15, 13, 22));
  root.setProperty("--font-size-caption", toPx(merged["ui.font_size_caption"], 13, 12, 20));
  root.setProperty("--font-size-label", toPx(merged["ui.font_size_label"], 12, 11, 18));
  root.setProperty("--font-size-page-title", toPx(merged["ui.font_size_page_title"], 30, 24, 48));
  root.setProperty("--font-size-section-title", toPx(merged["ui.font_size_section_title"], 22, 18, 36));
  root.setProperty("--font-size-card-title", toPx(merged["ui.font_size_card_title"], 18, 16, 28));
  root.setProperty("--font-size-kpi-value", toPx(merged["ui.font_size_kpi_value"], 32, 24, 48));
  root.setProperty("--font-size-kpi-label", toPx(merged["ui.font_size_kpi_label"], 12, 11, 18));
  root.setProperty("--font-size-table", toPx(merged["ui.font_size_table"], 15, 13, 22));
  root.setProperty("--font-size-modal-title", toPx(merged["ui.font_size_modal_title"], 22, 18, 32));
  root.setProperty("--line-height-body", toLineHeight(merged["ui.line_height_body"], 1.6));
  root.setProperty("--line-height-detail", toLineHeight(merged["ui.line_height_detail"], 1.55));
  root.setProperty("--line-height-tight", toLineHeight(merged["ui.line_height_tight"], 1.3));
  root.setProperty("--text-heading-light", merged["ui.text_color_heading_light"] || DEFAULT_UI_SETTINGS["ui.text_color_heading_light"]);
  root.setProperty("--text-primary-light", merged["ui.text_color_primary_light"] || DEFAULT_UI_SETTINGS["ui.text_color_primary_light"]);
  root.setProperty("--text-secondary-light", merged["ui.text_color_secondary_light"] || DEFAULT_UI_SETTINGS["ui.text_color_secondary_light"]);
  root.setProperty("--text-muted-light", merged["ui.text_color_muted_light"] || DEFAULT_UI_SETTINGS["ui.text_color_muted_light"]);
  root.setProperty("--text-heading-dark", merged["ui.text_color_heading_dark"] || DEFAULT_UI_SETTINGS["ui.text_color_heading_dark"]);
  root.setProperty("--text-primary-dark", merged["ui.text_color_primary_dark"] || DEFAULT_UI_SETTINGS["ui.text_color_primary_dark"]);
  root.setProperty("--text-secondary-dark", merged["ui.text_color_secondary_dark"] || DEFAULT_UI_SETTINGS["ui.text_color_secondary_dark"]);
  root.setProperty("--text-muted-dark", merged["ui.text_color_muted_dark"] || DEFAULT_UI_SETTINGS["ui.text_color_muted_dark"]);
}

async function fetchUiSettings(force = false) {
  if (uiSettingsLoaded && !force) return uiSettingsCache;
  try {
    const response = await fetch("/api/configuration/ui-settings", { cache: "no-store" });
    if (!response.ok) throw new Error(`UI settings unavailable (${response.status})`);
    const payload = await response.json();
    applyUiSettings(configPayloadToMap(payload));
  } catch (_) {
    applyUiSettings(DEFAULT_UI_SETTINGS);
  }
  return uiSettingsCache;
}

async function refreshUiSettings(force = false) {
  const settings = await fetchUiSettings(force);
  applyUiSettings(settings);
  return settings;
}

function ensureThemeToggleButton() {
  const right = document.querySelector(".tb-right");
  if (!right || document.getElementById("theme-toggle-btn")) return;

  const button = document.createElement("button");
  button.type = "button";
  button.id = "theme-toggle-btn";
  button.className = "theme-toggle-btn";
  button.innerHTML = `
    <span class="theme-toggle-icon" aria-hidden="true">☀</span>
    <span class="theme-toggle-label">Theme</span>
  `;
  button.addEventListener("click", toggleThemePreference);
  right.insertBefore(button, right.firstChild);
}

function syncThemeToggleButton(theme) {
  const button = document.getElementById("theme-toggle-btn");
  if (!button) return;

  const isDark = theme === "dark";
  const icon = button.querySelector(".theme-toggle-icon");
  const label = button.querySelector(".theme-toggle-label");
  if (icon) icon.textContent = isDark ? "☾" : "☀";
  if (label) label.textContent = isDark ? "Dark" : "Light";

  const nextThemeLabel = isDark ? "light" : "dark";
  button.setAttribute("title", `Switch to ${nextThemeLabel} mode`);
  button.setAttribute("aria-label", `Switch to ${nextThemeLabel} mode`);
}

function setAssistantShellVisibility(isVisible) {
  const visible = Boolean(isVisible);
  const panel = document.getElementById("copilot-panel");
  const backdrop = document.getElementById("copilot-backdrop");
  const bottombar = document.getElementById("bottombar");
  const fab = document.getElementById("copilot-fab");

  if (panel) {
    if (!visible) panel.classList.remove("open");
    panel.style.display = visible ? "flex" : "none";
  }
  if (backdrop) {
    if (!visible) backdrop.classList.remove("show");
    backdrop.style.display = visible ? "block" : "none";
  }
  if (bottombar) bottombar.style.display = visible ? "flex" : "none";
  if (fab) fab.style.display = visible ? "flex" : "none";
}

function isExecutiveUser() {
  return currentUser?.role === "executive";
}

function updateNavSectionVisibility() {
  const navInner = document.querySelector("#nav .nav-inner");
  if (!navInner) return;

  const children = Array.from(navInner.children);
  children.forEach((node, index) => {
    if (!node.classList.contains("nav-section")) return;

    let hasVisibleItem = false;
    for (let i = index + 1; i < children.length; i += 1) {
      const sibling = children[i];
      if (sibling.classList.contains("nav-section")) break;
      if (sibling.classList.contains("nav-item") && sibling.style.display !== "none") {
        hasVisibleItem = true;
        break;
      }
    }
    node.style.display = hasVisibleItem ? "" : "none";
  });
}

function configureNavigationForUser(user) {
  const items = document.querySelectorAll(".nav-item");
  const pendingKpi = document.getElementById("tb-pending")?.closest(".tb-kpi");
  items.forEach(node => {
    node.style.display = "";
  });
  if (pendingKpi) pendingKpi.style.display = "";

  const adminNav = document.getElementById("nav-admin");
  if (adminNav) adminNav.style.display = user?.role === "admin" ? "" : "none";

  if (user?.role === "executive") {
    const allowed = new Set(["executive-dashboard", "exposures", "atlas-credit", "breaches", "credit-notes", "help"]);
    items.forEach(node => {
      node.style.display = allowed.has(node.dataset.screen) ? "" : "none";
    });
    if (pendingKpi) pendingKpi.style.display = "none";
  } else {
    const executiveNav = document.querySelector('.nav-item[data-screen="executive-dashboard"]');
    if (executiveNav) executiveNav.style.display = "none";
  }

  updateNavSectionVisibility();
}

function getNavigationSignal(requestId) {
  if (requestId == null || requestId !== navigationRequestId) return null;
  return navigationAbortController?.signal || null;
}

function isAbortError(error) {
  return error?.name === "AbortError";
}

async function api(method, path, body = null, options = {}) {
  const opts = { method, headers: { "Content-Type": "application/json" } };
  if (authToken) opts.headers.Authorization = "Bearer " + authToken;
  if (body) opts.body = JSON.stringify(body);
  if (options.signal) opts.signal = options.signal;

  let response;
  try {
    response = await fetch("/api" + path, opts);
  } catch (error) {
    if (isAbortError(error)) throw error;
    throw error;
  }
  if (response.status === 401) {
    handleLogout();
    throw new Error("Unauthorised");
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Request failed");
  return data;
}

async function streamAI(path, body, onChunk, onDone) {
  const response = await fetch("/api" + path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + authToken,
    },
    body: JSON.stringify(body),
  });

  if (!response.ok || !response.body) {
    if (onDone) onDone();
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (!line.startsWith("data: ")) continue;
      try {
        const payload = JSON.parse(line.slice(6));
        if (payload.chunk) onChunk(payload.chunk);
        if (payload.done) {
          if (onDone) onDone();
          return;
        }
      } catch (_) {
        /* ignore malformed SSE chunks */
      }
    }
  }

  if (onDone) onDone();
}

async function handleLogin(e) {
  e.preventDefault();

  const button = document.getElementById("login-btn");
  const errorEl = document.getElementById("login-error");
  const email = document.getElementById("login-email").value.trim();
  const password = document.getElementById("login-password").value;

  errorEl.style.display = "none";
  button.disabled = true;
  button.textContent = "Signing in...";

  try {
    const response = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.detail || "Login failed");

    authToken = data.access_token;
    currentUser = data;

    try {
      const me = await api("GET", "/auth/me");
      currentUser = { ...currentUser, ...me };
    } catch (_) {
      /* fall back to login payload */
    }

    const user = currentUser;
    const initials = (user.full_name || user.email || "?")
      .split(" ")
      .map(word => word[0])
      .join("")
      .slice(0, 2)
      .toUpperCase();

    document.getElementById("user-avatar").textContent = initials;
    document.getElementById("user-name-display").textContent = user.full_name || user.email;
    document.getElementById("user-role-display").textContent = user.title || titleCase(user.role || "");

    const landingScreen = user.role === "executive" ? "executive-dashboard" : "dashboard";

    if (SCREEN_SCRIPT_MANIFEST[landingScreen]) {
      await prefetchScreenScript(landingScreen);
    }

    document.getElementById("login-screen").style.display = "none";
    document.getElementById("app-shell").style.display = "block";
    setAssistantShellVisibility(true);
    configureNavigationForUser(user);
    await navigateTo(landingScreen);

    if (landingScreen === "executive-dashboard") {
      window.setTimeout(() => {
        const content = document.getElementById("main-content");
        const stillLoading = content?.textContent?.includes("Loading executive dashboard");
        if (currentScreen === "executive-dashboard" && stillLoading) {
          navigateTo("executive-dashboard", { retry: "post-login" });
        }
      }, 1500);
    }

    await loadThemePreference({ forceUi: true });
    await refreshAIProviderBadge();
    if (topbarKpiIntervalId) clearInterval(topbarKpiIntervalId);
    topbarKpiIntervalId = setInterval(refreshTopbarKPIs, 120000);
  } catch (err) {
    errorEl.textContent = err.message || "Login failed";
    errorEl.style.display = "block";
  } finally {
    button.disabled = false;
    button.textContent = "Sign In";
  }
}

function handleLogout() {
  authToken = null;
  currentUser = null;
  if (topbarKpiIntervalId) {
    clearInterval(topbarKpiIntervalId);
    topbarKpiIntervalId = null;
  }
  document.getElementById("app-shell").style.display = "none";
  document.getElementById("login-screen").style.display = "flex";
  setAssistantShellVisibility(false);
  configureNavigationForUser(null);
}

function logout() {
  handleLogout();
}

function getAIContext() {
  return {
    screen: currentScreen,
    record: currentRecord,
    lastAction: lastUserAction,
    timestamp: new Date().toISOString(),
  };
}

function resolveHelpArticleForScreen(screen) {
  if (!screen) return "dashboard";
  if (screen === "executive-dashboard") return "dashboard";
  if (screen.startsWith("counterparty-detail")) return "counterparty-detail";
  if (screen.startsWith("breach-detail")) return "breach-detail";
  return screen;
}

function openScreenHelp(screen = currentScreen) {
  const article = resolveHelpArticleForScreen(screen);
  const label = titleCase(String(article || "screen").replaceAll("-", " "));
  if (typeof openCopilot === "function" && typeof sendCopilotMessage === "function") {
    openCopilot();
    sendCopilotMessage(`Explain the functionality of the ${label} page and what I can do here.`);
  }
}

function injectScreenHelpButton(screen = currentScreen) {
  const content = document.getElementById("main-content");
  if (!content) return;

  const pageHeader = content.querySelector(".page-header");
  if (!pageHeader) return;
  if (pageHeader.querySelector(".screen-help-btn")) return;

  let actions = pageHeader.querySelector(".page-header-actions");
  if (!actions) {
    actions = document.createElement("div");
    actions.className = "page-header-actions";
    pageHeader.appendChild(actions);
  }

  const button = document.createElement("button");
  button.type = "button";
  button.className = "btn btn-secondary screen-help-btn";
  button.innerHTML = `<span aria-hidden="true">?</span> <span>Page Help</span>`;
  button.title = "Explain this page";
  button.addEventListener("click", () => openScreenHelp(screen));
  actions.insertBefore(button, actions.firstChild);
}

function ensureScreenHelpEnhancer() {
  if (screenHelpEnhancerObserver) return;
  const content = document.getElementById("main-content");
  if (!content) return;

  screenHelpEnhancerObserver = new MutationObserver(() => {
    injectScreenHelpButton(currentScreen);
  });
  screenHelpEnhancerObserver.observe(content, { childList: true, subtree: true });
  injectScreenHelpButton(currentScreen);
}

function isCurrentNavigation(screen, requestId) {
  if (requestId == null) return currentScreen === screen;
  return currentScreen === screen && navigationRequestId === requestId;
}

function loadScreenScript(screen) {
  const src = SCREEN_SCRIPT_MANIFEST[screen];
  if (!src) return Promise.resolve(false);
  if (screenLoaders[screen]) return Promise.resolve(true);
  if (screenScriptPromises.has(src)) return screenScriptPromises.get(src);

  const promise = new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.async = true;
    script.onload = () => resolve(true);
    script.onerror = () => reject(new Error(`Could not load the ${screen} screen.`));
    document.body.appendChild(script);
  }).finally(() => {
    if (screenLoaders[screen]) return;
    screenScriptPromises.delete(src);
  });

  screenScriptPromises.set(src, promise);
  return promise;
}

async function prefetchScreenScript(screen) {
  try {
    await loadScreenScript(screen);
  } catch (_) {
    /* screen prefetch should never block the UI */
  }
}

async function renderScreen(screen, loaderParams, requestId) {
  if (!screenLoaders[screen] && SCREEN_SCRIPT_MANIFEST[screen]) {
    await loadScreenScript(screen);
  }

  if (!isCurrentNavigation(screen, requestId)) return;

  if (screenLoaders[screen]) {
    await screenLoaders[screen](loaderParams);
    setTimeout(() => injectScreenHelpButton(screen), 0);
    return;
  }

  const content = document.getElementById("main-content");
  content.innerHTML = `
    <div class="page-header"><h1>${screen}</h1></div>
    <div class="card">
      <div class="card-body">
        <p class="text-muted">This screen is not wired yet.</p>
      </div>
    </div>
  `;
}

function navigateTo(screen, params = {}) {
  if (navigationAbortController) {
    navigationAbortController.abort();
  }
  navigationAbortController = new AbortController();
  currentScreen = screen;
  currentRecord = params.record || null;
  lastUserAction = `navigate:${screen}`;
  navigationRequestId += 1;
  const requestId = navigationRequestId;
  const loaderParams = { ...params, __requestId: requestId };

  if (typeof updateCopilotContext === "function") {
    updateCopilotContext(screen);
  }

  document.querySelectorAll(".nav-item").forEach(node => {
    node.classList.toggle("active", node.dataset.screen === screen);
  });

  const content = document.getElementById("main-content");
  const labels = {
    dashboard: "Dashboard",
    "executive-dashboard": "Executive Dashboard",
    counterparties: "Counterparties",
    limits: "Credit Limits",
    "credit-notes": "Credit Notes",
    "pre-deal-check": "Pre-Deal Check",
    "manual-trades": "Manual Trade Desk",
    "market-data": "Market Data",
    exposures: "Exposures",
    "atlas-credit": "Atlas Credit",
    breaches: "Breaches",
    ratings: "Credit Ratings",
    config: "Configuration",
    architecture: "Architecture",
    "agent-registry": "Agent Registry",
    "ai-ops": "AI Execution",
    compliance: "Compliance & Audit",
    admin: "Admin",
    help: "Help Center",
  };

  content.innerHTML = `
    <div class="page-header"><h1>${labels[screen] || screen}</h1></div>
    <div class="loading-state">
      <div class="spinner"></div>
      <p>Loading ${labels[screen] || screen}...</p>
    </div>
  `;

  return renderScreen(screen, loaderParams, requestId).catch(error => {
    if (!isCurrentNavigation(screen, requestId)) return;
    content.innerHTML = `
      <div class="page-header"><h1>${labels[screen] || screen}</h1></div>
      <div class="card">
        <div class="card-body">
          <p class="text-muted">${error.message || "This screen could not be loaded."}</p>
        </div>
      </div>
    `;
  });
}

function updateTopbarKPIs(data = {}) {
  const breachesEl = document.getElementById("tb-breaches");
  if (breachesEl) {
    breachesEl.textContent = data.open_breaches ?? "-";
    breachesEl.className = "tb-kpi-value " + (data.open_breaches > 0 ? "negative" : "positive");
  }

  const navBreachesEl = document.getElementById("nb-breaches");
  if (navBreachesEl) navBreachesEl.textContent = data.open_breaches ?? "-";

  const utilEl = document.getElementById("tb-utilisation");
  if (utilEl) utilEl.textContent = data.avg_utilisation_pct != null ? `${data.avg_utilisation_pct.toFixed(0)}%` : "-";

  const exposureEl = document.getElementById("tb-exposure");
  const totalExposure = data.total_exposure ?? data.total_net_exposure;
  if (exposureEl && totalExposure != null) {
    exposureEl.textContent = fmtCurrency(totalExposure);
  }

  const pendingEl = document.getElementById("tb-pending");
  if (pendingEl) pendingEl.textContent = data.predeal_today ?? data.pending_checks ?? "-";
}

async function refreshTopbarKPIs() {
  try {
    const data = await api("GET", "/dashboard/kpis");
    updateTopbarKPIs(data);
  } catch (_) {
    /* topbar KPIs are non-critical */
  }
}

function fmtCurrency(value, currency = "USD") {
  if (value == null) return "-";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency,
    maximumFractionDigits: 0,
  }).format(value);
}

function fmtPct(value) {
  return value != null ? `${value.toFixed(1)}%` : "-";
}

function fmtDate(value) {
  return value
    ? new Date(value).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" })
    : "-";
}

function riskClass(pct) {
  if (pct == null) return "";
  if (pct >= 100) return "risk-critical";
  if (pct >= 90) return "risk-breach";
  if (pct >= 75) return "risk-warn";
  return "risk-safe";
}

function utilBar(pct) {
  const width = Math.min(pct || 0, 100);
  return `
    <div class="util-cell">
      <div class="util-bar-wrap">
        <div class="util-bar ${riskClass(pct)}" style="width:${width}%"></div>
      </div>
      <span class="util-pct">${fmtPct(pct)}</span>
    </div>
  `;
}

function parseCsvText(text) {
  const rows = [];
  const lines = String(text || "")
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .split("\n")
    .filter(line => line.trim().length > 0);
  if (!lines.length) return rows;

  const headers = splitCsvLine(lines[0]).map(h => h.trim());
  for (let i = 1; i < lines.length; i += 1) {
    const values = splitCsvLine(lines[i]);
    const row = {};
    headers.forEach((header, idx) => {
      row[header] = (values[idx] ?? "").trim();
    });
    rows.push(row);
  }
  return rows;
}

function splitCsvLine(line) {
  const out = [];
  let current = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    if (char === '"') {
      if (inQuotes && line[i + 1] === '"') {
        current += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
      continue;
    }
    if (char === "," && !inQuotes) {
      out.push(current);
      current = "";
      continue;
    }
    current += char;
  }
  out.push(current);
  return out;
}

function pill(text, type) {
  return `<span class="pill pill-${(type || text || "").toLowerCase()}">${text}</span>`;
}

function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;

  const toast = document.createElement("div");
  toast.className = `toast ${type === "warn" ? "warning" : type}`;
  toast.textContent = message;

  container.appendChild(toast);
  setTimeout(() => toast.remove(), 3500);
}

function showLoading(el) {
  el.innerHTML = `
    <div class="loading-state">
      <div class="spinner"></div>
      <p>Loading...</p>
    </div>
  `;
}

function applyTheme(theme, persist = true) {
  const normalized = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", normalized);
  syncThemeToggleButton(normalized);
  if (persist) {
    try {
      localStorage.setItem(THEME_STORAGE_KEY, normalized);
    } catch (_) {
      /* ignore local storage issues */
    }
  }
  window.dispatchEvent(new CustomEvent("mvt:themechange", { detail: { theme: normalized } }));
}

async function persistThemePreference(theme) {
  if (!authToken) return;
  try {
    await api("PUT", "/configuration/ui.theme_mode", { value: theme });
    uiSettingsCache["ui.theme_mode"] = theme;
  } catch (_) {
    /* keep local theme even if backend persistence fails */
  }
}

async function toggleThemePreference() {
  const currentTheme = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
  const nextTheme = currentTheme === "dark" ? "light" : "dark";
  applyTheme(nextTheme);
  await persistThemePreference(nextTheme);
}

async function loadThemePreference(options = {}) {
  const settings = await refreshUiSettings(Boolean(options.forceUi));
  let theme = settings["ui.theme_mode"] || DEFAULT_THEME;

  try {
    const stored = localStorage.getItem(THEME_STORAGE_KEY);
    if (stored) theme = stored;
  } catch (_) {
    /* ignore local storage issues */
  }

  applyTheme(theme, false);
}

function getCssVar(name, fallback = "") {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

function getThemeColors() {
  return {
    bgCard: getCssVar("--bg-card", "#ffffff"),
    bgSecondary: getCssVar("--bg-secondary", "#e8eef6"),
    border: getCssVar("--border", "#c9d6e5"),
    borderLight: getCssVar("--border-light", "#b7c8db"),
    textPrimary: getCssVar("--text-primary", "#0f172a"),
    textSecondary: getCssVar("--text-secondary", "#475569"),
    textMuted: getCssVar("--text-muted", "#64748b"),
    accent: getCssVar("--accent", "#0f766e"),
    riskSafe: getCssVar("--risk-safe", "#22c55e"),
    riskWarn: getCssVar("--risk-warn", "#f59e0b"),
    riskBreach: getCssVar("--risk-breach", "#ef4444"),
    riskCritical: getCssVar("--risk-critical", "#7c3aed"),
    chart1: getCssVar("--chart-1", "#06b6d4"),
    chart2: getCssVar("--chart-2", "#a78bfa"),
    chart3: getCssVar("--chart-3", "#f97316"),
    chart4: getCssVar("--chart-4", "#10b981"),
    chart5: getCssVar("--chart-5", "#f43f5e"),
    chart6: getCssVar("--chart-6", "#fbbf24"),
  };
}

async function refreshAIProviderBadge() {
  const label = document.getElementById("ai-provider-label");
  if (!label || !authToken) return;

  try {
    const status = await api("GET", "/ai-settings/provider");
    label.textContent = `MVT AI · ${titleCase(status.provider || "claude")}`;
  } catch (_) {
    label.textContent = "MVT AI";
  }
}

function titleCase(value) {
  return String(value || "")
    .split(/[_\s-]+/)
    .filter(Boolean)
    .map(part => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function toggleNav() {
  const nav = document.getElementById("nav");
  const main = document.getElementById("main");
  const mainContent = document.getElementById("main-content");
  nav.classList.toggle("collapsed");
  main.classList.toggle("nav-collapsed");
  if (mainContent) mainContent.classList.toggle("nav-collapsed");
}

function handleUserMenu() {
  showToast("User settings are not wired yet.", "info");
}

function openModal(html, options = {}) {
  const overlay = document.getElementById("modal-overlay");
  const content = document.getElementById("modal-content");
  const isOpen = overlay?.style.display === "flex";
  const currentHtml = content?.innerHTML || "";

  if (isOpen && currentHtml.trim() && options.stack !== false) {
    modalStack.push(currentHtml);
  }

  content.innerHTML = html;
  overlay.style.display = "flex";
}

function closeModal(options = {}) {
  const overlay = document.getElementById("modal-overlay");
  const content = document.getElementById("modal-content");
  const shouldRestorePrevious = options.restorePrevious !== false;

  if (shouldRestorePrevious && modalStack.length) {
    content.innerHTML = modalStack.pop();
    overlay.style.display = "flex";
    return;
  }

  modalStack = [];
  content.innerHTML = "";
  content.style.maxWidth = "600px";
  content.style.width = "100%";
  overlay.style.display = "none";
}

document.addEventListener("DOMContentLoaded", () => {
  setAssistantShellVisibility(false);
  configureNavigationForUser(null);
  ensureThemeToggleButton();
  loadThemePreference();
  ensureScreenHelpEnhancer();
  prefetchScreenScript("dashboard");
  prefetchScreenScript("executive-dashboard");
  setLoginProfile("standard");

  const overlay = document.getElementById("modal-overlay");
  if (overlay) {
    overlay.addEventListener("click", event => {
      if (event.target === overlay) closeModal();
    });
  }
});

window.setLoginProfile = setLoginProfile;
