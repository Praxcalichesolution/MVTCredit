/* ============================================================================
   MVT-Credit - ai-chat.js
   Shell-integrated copilot drawer
   ============================================================================ */

let copilotOpen = false;
let chatSession = "session_" + Date.now();

const COPILOT_CONTEXT = {
  dashboard: {
    text: "<strong>Portfolio pulse</strong> is ready. Review open breaches, utilisation pressure, and watchlist names before taking new credit risk.",
    actions: ["Morning brief", "Open breaches", "Top exposures"],
  },
  "executive-dashboard": {
    text: "<strong>Executive briefing</strong> is ready. Focus on portfolio concentrations, escalation themes, and the decisions that need senior attention.",
    actions: ["What changed since yesterday?", "Which names need escalation?", "Summarise top concentrations"],
  },
  counterparties: {
    text: "Use the copilot to compare counterparties, spot weak names, and prepare a concise review note.",
    actions: ["Top risks", "Watchlist concerns", "Review cadence"],
  },
  "counterparty-detail": {
    text: "The open counterparty record is in context. Ask for a brief, rating rationale, or line recommendation.",
    actions: ["Generate credit brief", "Rating view", "Limit recommendation"],
  },
  limits: {
    text: "Limits are in focus. Ask where pressure is building and which facilities need action first.",
    actions: ["Near-full limits", "Expiring limits", "Delegation check"],
  },
  "pre-deal": {
    text: "Pre-deal context is attached. Ask why a trade failed and what credit-safe alternatives exist.",
    actions: ["Why did it fail?", "Headroom check", "Safer alternative"],
  },
  exposures: {
    text: "Exposure context is loaded. Ask for concentration, directional stress, or portfolio narrative.",
    actions: ["Exposure summary", "Country concentration", "Biggest risk today"],
  },
  "atlas-credit": {
    text: "Geographic credit context is loaded. Ask about region concentration, point utilization, or obligations driving exposure.",
    actions: ["Why is this region concentrated?", "Which obligations drive this?", "Draft credit control note"],
  },
  breaches: {
    text: "Open breaches are ready for triage. Ask which ones to escalate and which can be resolved quickly.",
    actions: ["Triage open breaches", "Escalate priorities", "Approval guidance"],
  },
  "breach-detail": {
    text: "The selected breach is in context. Ask for root cause, urgency, and recommended next step.",
    actions: ["Explain breach", "Approve or reject?", "Escalation note"],
  },
  ratings: {
    text: "Ratings context is available. Use the copilot to interpret trend changes and watch implications.",
    actions: ["Rating alerts", "Review watchlist", "Impact summary"],
  },
  config: {
    text: "Configuration context is open. Ask how provider choice, controls, and workflow settings affect the platform.",
    actions: ["AI architecture", "Theme guidance", "Provider differences"],
  },
  "manual-trades": {
    text: "Manual trade workflows are ready. You can ask the copilot how to use the desk or give it a supported create command.",
    actions: ["How do I use this desk?", "Review the latest trade", "Create a manual trade"],
  },
  "market-data": {
    text: "Market data maintenance is in focus. Ask for usage guidance or give the copilot a supported create command.",
    actions: ["How do I add a point?", "Summarise market data", "Create a market data point"],
  },
  help: {
    text: "The Help Center documents screens, workflows, and supported copilot commands. Ask a how-to question or jump straight to a guide.",
    actions: ["What can you help me with?", "Open manual trade documentation", "Open delegation documentation"],
  },
};

const COPILOT_SUGGESTIONS = {
  dashboard: ["What is most urgent right now?", "Summarise today's risk", "Give me a morning brief"],
  "executive-dashboard": [
    "What changed since yesterday?",
    "Which names need escalation?",
    "Summarise top concentrations.",
    "What approvals are waiting on senior review?",
  ],
  counterparties: ["Who are my top risks?", "Any watchlist concerns?", "Which reviews are due?"],
  "counterparty-detail": ["Generate credit brief", "Should I increase their limit?", "What rating should I set?"],
  limits: ["Which limits are nearly full?", "What expires soon?", "Suggest a limit action plan"],
  "pre-deal": ["Why did this fail?", "What alternatives do I have?", "What is my headroom?"],
  exposures: ["Summarise exposure picture", "Where is concentration highest?", "What changed today?"],
  "atlas-credit": [
    "Summarise geographic credit risk",
    "Which delivery points need investigation?",
    "Draft a credit committee brief for this Atlas view",
  ],
  breaches: ["Triage all open breaches", "Which ones need escalation?", "Draft a breach note"],
  "breach-detail": ["Explain this breach", "Should I approve this?", "Draft escalation message"],
  ratings: ["Where do I add a rating?", "What moved negative?", "How do ratings affect delegation?"],
  config: ["Explain the AI setup", "How does local LLM work?", "What AI can we add next?"],
  "manual-trades": [
    "How do I use Manual Trade Desk?",
    "Create manual trade: counterparty_id=1, internal_entity=US Power, trade_type=Physical, product=Power, direction=Buy, notional_volume=10, volume_unit=MWh, trade_date=2026-06-12, delivery_start=2026-06-12, delivery_end=2026-06-30, price_type=Fixed",
    "How do I bulk load manual trades?",
  ],
  "market-data": [
    "How do I add a market data point?",
    "Create market data point: price_type=FX, instrument_key=USD/EUR, as_of_datetime=2026-06-12T12:00:00, tenor_label=Spot, value=1.12, quote_currency=USD, source=Manual, status=Active",
    "How do I bulk load market data?",
  ],
  help: ["What can you help me with?", "How do I use Manual Trade Desk?", "Take me to Market Data"],
};

function initAIChat() {
  updateCopilotContext(currentScreen || "dashboard");
}

function openCopilot() {
  copilotOpen = true;
  document.getElementById("copilot-panel")?.classList.add("open");
  document.getElementById("copilot-backdrop")?.classList.add("show");
  updateCopilotContext(currentScreen || "dashboard");
  document.getElementById("copilot-input")?.focus();
}

function closeCopilot() {
  copilotOpen = false;
  document.getElementById("copilot-panel")?.classList.remove("open");
  document.getElementById("copilot-backdrop")?.classList.remove("show");
}

function toggleAIChat() {
  if (copilotOpen) closeCopilot();
  else openCopilot();
}

function updateCopilotContext(screen) {
  const normalized = normalizeCopilotScreen(screen);
  const config = COPILOT_CONTEXT[normalized] || COPILOT_CONTEXT.dashboard;
  const contextBanner = document.getElementById("copilot-context-banner");
  const conciergeText = document.getElementById("concierge-text");
  const conciergeActions = document.getElementById("concierge-actions");
  const suggestions = document.getElementById("copilot-suggestions");
  const label = document.getElementById("copilot-context-label");

  const labelText = formatCopilotContextLabel(normalized);
  if (label) label.textContent = labelText;
  if (contextBanner) contextBanner.innerHTML = buildCopilotBanner(normalized);
  if (conciergeText) conciergeText.innerHTML = config.text;
  if (conciergeActions) {
    conciergeActions.innerHTML = config.actions.map(action => (
      `<button class="btn btn-secondary btn-sm" onclick="sendCopilotMessage('${escapeForSingleQuotes(action)}')">${action}</button>`
    )).join("");
  }
  if (suggestions) {
    const chips = COPILOT_SUGGESTIONS[normalized] || COPILOT_SUGGESTIONS.dashboard;
    suggestions.innerHTML = chips.map(chip => (
      `<span class="cp-chip" data-msg="${escapeHtml(chip)}" onclick="sendCopilotMessage(this.dataset.msg)">${escapeHtml(chip)}</span>`
    )).join("");
  }
}

function normalizeCopilotScreen(screen) {
  if (!screen) return "dashboard";
  if (screen.startsWith("counterparty-detail")) return "counterparty-detail";
  if (screen.startsWith("breach-detail")) return "breach-detail";
  return screen;
}

function formatCopilotContextLabel(screen) {
  const labels = {
    dashboard: "Dashboard",
    "executive-dashboard": "Executive Dashboard",
    counterparties: "Counterparties",
    "counterparty-detail": currentRecord?.legal_name || "Counterparty Detail",
    limits: "Limits",
    "pre-deal": "Pre-Deal Check",
    exposures: "Exposures",
    "atlas-credit": currentRecord?.name || "Atlas Credit",
    breaches: "Breaches",
    "breach-detail": currentRecord?.trade_ref ? `Breach ${currentRecord.trade_ref}` : "Breach Detail",
    ratings: "Ratings",
    config: "Configuration",
    "manual-trades": "Manual Trade Desk",
    "market-data": "Market Data",
    help: "Help Center",
  };
  return labels[screen] || titleCase(screen.replaceAll("-", " "));
}

function buildCopilotBanner(screen) {
  const screenLabel = formatCopilotContextLabel(screen);
  const recordLabel = currentRecord?.legal_name || currentRecord?.short_name || currentRecord?.trade_ref || "";
  const suffix = recordLabel && recordLabel !== screenLabel ? ` with <strong>${escapeHtml(recordLabel)}</strong> in focus.` : ".";
  return `You're viewing <strong>${escapeHtml(screenLabel)}</strong>${suffix}`;
}

function appendCopilotMessage(role, text) {
  const messages = document.getElementById("copilot-messages");
  if (!messages) return null;

  const wrapper = document.createElement("div");
  wrapper.className = `cp-msg ${role === "user" ? "user" : "ai"}`;

  const bubble = document.createElement("div");
  bubble.className = "cp-bubble";
  if (role === "assistant" || role === "ai") {
    bubble.innerHTML = renderCopilotMarkdown(text || "");
  } else {
    bubble.textContent = text || "";
  }

  wrapper.appendChild(bubble);
  messages.appendChild(wrapper);
  messages.scrollTop = messages.scrollHeight;
  return wrapper;
}

function appendCopilotMeta(wrapper, meta = {}) {
  if (!wrapper) return;

  const existing = wrapper.querySelector(".cp-tool-row");
  existing?.remove();

  const actions = dedupeCopilotActions(meta.actions || []);
  const helpMatches = meta.help_matches || [];
  if (!actions.length && !helpMatches.length) return;

  const row = document.createElement("div");
  row.className = "cp-tool-row";
  row.style.display = "flex";
  row.style.flexWrap = "wrap";
  row.style.gap = "8px";
  row.style.marginTop = "8px";

  for (const action of actions) {
    const button = document.createElement("button");
    button.className = "btn btn-secondary btn-sm";
    button.textContent = action.label || formatActionLabel(action);
    button.addEventListener("click", () => executeCopilotAction(action));
    row.appendChild(button);
  }

  for (const item of helpMatches.slice(0, 3)) {
    if (!item) continue;
    if (!actions.some(action => action.screen === "help" && action.params?.article === item.id)) {
      const docBtn = document.createElement("button");
      docBtn.className = "btn btn-secondary btn-sm";
      docBtn.textContent = `Docs: ${item.title}`;
      docBtn.addEventListener("click", () => navigateTo("help", { article: item.id }));
      row.appendChild(docBtn);
    }
    if (item.screen && item.screen !== "help" && !actions.some(action => action.screen === item.screen)) {
      const screenBtn = document.createElement("button");
      screenBtn.className = "btn btn-secondary btn-sm";
      screenBtn.textContent = `Open ${item.title}`;
      screenBtn.addEventListener("click", () => navigateTo(item.screen));
      row.appendChild(screenBtn);
    }
  }

  wrapper.appendChild(row);
}

function formatActionLabel(action) {
  if (action.type === "navigate") return `Open ${titleCase(action.screen || "screen")}`;
  if (action.type === "workflow") return action.submit ? "Run workflow" : "Prepare workflow";
  return "Run action";
}

function dedupeCopilotActions(actions) {
  const seen = new Set();
  return actions.filter(action => {
    const key = JSON.stringify([action.type, action.screen, action.label, action.params, action.opener]);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function showCopilotTyping() {
  const messages = document.getElementById("copilot-messages");
  if (!messages) return null;
  const wrapper = document.createElement("div");
  wrapper.className = "cp-msg ai typing";
  wrapper.innerHTML = `
    <div class="cp-bubble">
      <span class="cp-dots"><span></span><span></span><span></span></span>
    </div>
  `;
  messages.appendChild(wrapper);
  messages.scrollTop = messages.scrollHeight;
  return wrapper;
}

async function sendCopilotMessage(text) {
  const input = document.getElementById("copilot-input");
  const message = (text != null ? text : input?.value || "").trim();
  if (!message) return;

  if (input) input.value = "";
  if (!copilotOpen) openCopilot();

  updateCopilotContext(currentScreen || "dashboard");
  appendCopilotMessage("user", message);
  const typing = showCopilotTyping();

  const ctx = getAIContext();
  const sendBtn = document.getElementById("copilot-send-btn");
  if (sendBtn) sendBtn.disabled = true;

  try {
    const response = await fetch("/api/chat/", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer " + authToken,
      },
      body: JSON.stringify({
        message,
        screen_context: ctx.screen,
        record_context: JSON.stringify(ctx.record || {}),
        last_action: ctx.lastAction,
        session_id: chatSession,
      }),
    });

    if (!response.ok || !response.body) throw new Error("Chat request failed");
    typing?.remove();

    const reply = appendCopilotMessage("assistant", "");
    const bubble = reply?.querySelector(".cp-bubble");
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let accumulated = "";
    let finalMeta = { actions: [], help_matches: [] };

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const line of lines) {
        if (!line.startsWith("data: ")) continue;
        const payload = line.slice(6).trim();
        if (!payload || payload === "[DONE]") continue;
        try {
          const parsed = JSON.parse(payload);
          if (parsed.done) {
            finalMeta = {
              actions: parsed.actions || [],
              help_matches: parsed.help_matches || [],
            };
            continue;
          }
          accumulated += parsed.chunk || parsed.content || parsed.text || "";
        } catch (_) {
          accumulated += payload;
        }
        if (bubble) bubble.textContent = accumulated;
      }
      const messages = document.getElementById("copilot-messages");
      if (messages) messages.scrollTop = messages.scrollHeight;
    }

    if (bubble) bubble.innerHTML = renderCopilotMarkdown(accumulated);
    appendCopilotMeta(reply, finalMeta);

    const autoActions = (finalMeta.actions || []).filter(action => action.auto_execute);
    if (autoActions.length) {
      await executeCopilotActions(autoActions);
    }
  } catch (err) {
    typing?.remove();
    appendCopilotMessage("assistant", `I'm having trouble connecting right now. ${err.message || "Please try again."}`);
  } finally {
    if (sendBtn) sendBtn.disabled = false;
  }
}

async function executeCopilotActions(actions) {
  for (const action of actions) {
    try {
      await executeCopilotAction(action, true);
    } catch (err) {
      showToast(`Copilot action failed: ${err.message}`, "error");
    }
  }
}

async function executeCopilotAction(action, silent = false) {
  if (!action || !action.type) return;

  if (action.type === "navigate") {
    navigateTo(action.screen, action.params || {});
    lastUserAction = `copilot:navigate:${action.screen}`;
    if (!silent) showToast(`Opened ${titleCase(action.screen || "screen")}`, "success");
    return;
  }

  if (action.type === "workflow") {
    await runCopilotWorkflow(action, silent);
    return;
  }

  throw new Error("Unsupported copilot action type");
}

async function runCopilotWorkflow(action, silent = false) {
  if (!action.screen || !action.opener) {
    throw new Error("Workflow action is incomplete");
  }

  navigateTo(action.screen, action.params || {});
  await waitForMs(250);

  const opener = window[action.opener];
  if (typeof opener !== "function") {
    throw new Error(`Workflow opener ${action.opener} is not available`);
  }
  opener();
  await waitForElement(action.form_selector || "#modal-content form", 2000);

  const form = document.querySelector(action.form_selector || "#modal-content form");
  if (!form) {
    throw new Error("Could not find the workflow form");
  }

  fillCopilotForm(form, action.fields || {});
  if (action.submit) {
    lastUserAction = `copilot:submit:${action.screen}`;
    form.requestSubmit();
    if (!silent) showToast("Copilot submitted the workflow", "success");
  } else if (!silent) {
    showToast("Copilot prepared the workflow form", "success");
  }
}

function fillCopilotForm(form, fields) {
  Object.entries(fields || {}).forEach(([name, rawValue]) => {
    const input = form.querySelector(`[name="${CSS.escape(name)}"]`);
    if (!input) return;

    if (input.type === "checkbox") {
      input.checked = String(rawValue).toLowerCase() === "true";
      input.dispatchEvent(new Event("change", { bubbles: true }));
      return;
    }

    input.value = rawValue;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
  });
}

function waitForMs(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function waitForElement(selector, timeoutMs = 1500) {
  const started = Date.now();
  while (Date.now() - started < timeoutMs) {
    const found = document.querySelector(selector);
    if (found) return found;
    await waitForMs(50);
  }
  return null;
}

function clearAIChat() {
  const messages = document.getElementById("copilot-messages");
  if (messages) {
    messages.innerHTML = `
      <div class="cp-msg ai">
        <div class="cp-bubble">The credit copilot is ready. Ask about exposure, breaches, limits, counterparties, workflows, or how to use the application.</div>
      </div>
    `;
  }
  chatSession = "session_" + Date.now();
}

function sendAIMessage() {
  return sendCopilotMessage();
}

function quickPrompt(text) {
  return sendCopilotMessage(text);
}

function escapeForSingleQuotes(value) {
  return String(value || "").replace(/\\/g, "\\\\").replace(/'/g, "\\'");
}

function escapeHtml(value) {
  return String(value || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderCopilotMarkdown(text) {
  const escaped = escapeHtml(text || "");
  const withLinks = escaped.replace(/\[([^\]]+)\]\((app:\/\/navigate\/([^)]+))\)/g, (_match, label, _href, screen) => {
    return `<a href="#" onclick="navigateTo('${escapeForSingleQuotes(screen)}');return false">${label}</a>`;
  });
  return withLinks
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\n\n+/g, "</p><p>")
    .replace(/\n- /g, "<br>- ")
    .replace(/\n/g, "<br>");
}

document.addEventListener("DOMContentLoaded", () => {
  initAIChat();
});
