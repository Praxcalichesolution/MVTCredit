/* ============================================================================
   MVT-Credit - manual-trades.js
   Standalone manual trade capture / MTM override desk
   ============================================================================ */

screenLoaders["manual-trades"] = loadManualTrades;

async function loadManualTrades() {
  const content = document.getElementById("main-content");
  content.innerHTML = `
    <div class="page-header">
      <div class="page-header-left">
        <h1>Manual Trade Desk</h1>
        <p>Capture missing trades, manage MTM overrides, and run hypothetical what-if scenarios.</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary ai-btn" onclick="runManualTradeDeskAI()">AI Review</button>
        <button class="btn btn-secondary" onclick="showManualTradeBulkModal()">Bulk Upload</button>
        <button class="btn btn-primary" onclick="showManualTradeModal()">+ New Manual Trade</button>
      </div>
    </div>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:16px" id="manual-trade-summary"></div>
    <div id="manual-trade-ai-panel" class="card" style="display:none;margin-bottom:16px;border-left:3px solid var(--accent)">
      <div class="card-body"><div id="manual-trade-ai-text" style="white-space:pre-wrap"></div></div>
    </div>
    <div class="card">
      <div class="card-body">
        <div style="display:flex;gap:12px;margin-bottom:16px;flex-wrap:wrap">
          <select class="form-control" id="mt-status" onchange="refreshManualTrades()" style="max-width:220px">
            <option value="">All Status</option>
            <option>Active</option>
            <option>Cancelled</option>
            <option>Closed-out</option>
            <option>Matured</option>
          </select>
          <select class="form-control" id="mt-hypo" onchange="refreshManualTrades()" style="max-width:220px">
            <option value="">All Trades</option>
            <option value="false">Booked / Actual</option>
            <option value="true">Hypothetical</option>
          </select>
        </div>
        <div id="manual-trades-table"></div>
      </div>
    </div>
  `;
  await refreshManualTradeSummary();
  await refreshManualTrades();
}

async function refreshManualTradeSummary() {
  const host = document.getElementById("manual-trade-summary");
  if (!host) return;
  try {
    const summary = await api("GET", "/manual-trades/summary");
    host.innerHTML = [
      ["Active Trades", summary.active_trade_count],
      ["Hypothetical", summary.hypothetical_trade_count],
      ["Overrides", summary.override_count],
      ["Active MTM", fmtCurrency(summary.active_mtm_total)],
    ].map(([label, value]) => `
      <div class="card"><div class="card-body">
        <div class="kpi-label">${label}</div>
        <div class="kpi-value" style="margin-top:6px">${value}</div>
      </div></div>
    `).join("");
  } catch (err) {
    host.innerHTML = `<div class="empty-state">Could not load summary: ${err.message}</div>`;
  }
}

async function refreshManualTrades() {
  const table = document.getElementById("manual-trades-table");
  if (!table) return;
  showLoading(table);
  const params = new URLSearchParams({ limit: 250 });
  const status = document.getElementById("mt-status")?.value;
  const hypo = document.getElementById("mt-hypo")?.value;
  if (status) params.set("status", status);
  if (hypo) params.set("hypothetical", hypo);

  try {
    const data = await api("GET", "/manual-trades/?" + params.toString());
    const items = data.items || [];
    if (!items.length) {
      table.innerHTML = `<div class="empty-state" style="padding:40px">No manual trades found.</div>`;
      return;
    }
    table.innerHTML = `
      <table class="data-table">
        <thead><tr>
          <th>Ref</th><th>Counterparty</th><th>Product</th><th>Type</th><th>Direction</th>
          <th>Delivery End</th><th>MTM</th><th>Source</th><th>Scenario</th><th>Status</th><th></th>
        </tr></thead>
        <tbody>
          ${items.map(item => `
            <tr>
              <td><strong>${item.external_trade_ref || "#" + item.id}</strong></td>
              <td>${item.counterparty_name || item.counterparty_id}</td>
              <td>${item.product}</td>
              <td>${item.trade_type}</td>
              <td>${item.direction}</td>
              <td>${fmtDate(item.delivery_end)}</td>
              <td>${fmtCurrency(item.current_mtm, item.trade_currency)}</td>
              <td>${pill(item.mtm_source, item.mtm_source === "Override" ? "warn" : "active")}</td>
              <td>${item.hypothetical_flag ? '<span class="badge-warn">Hypothetical</span>' : '<span class="badge-safe">Booked</span>'}</td>
              <td>${pill(item.status, item.status)}</td>
              <td style="display:flex;gap:6px">
                <button class="btn btn-sm" onclick='showManualTradeModal(${JSON.stringify(item).replace(/'/g, "&apos;")})'>Edit</button>
                <button class="btn btn-sm ai-btn" onclick='reviewSingleManualTrade(${JSON.stringify(item).replace(/'/g, "&apos;")})'>AI</button>
              </td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  } catch (err) {
    table.innerHTML = `<div class="empty-state" style="padding:40px">Failed to load manual trades: ${err.message}</div>`;
  }
}

function showManualTradeModal(existing = null) {
  const ex = existing || {};
  openModal(`
    <div class="modal" style="padding:0;max-width:760px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">${ex.id ? "Edit" : "New"} Manual Trade</h2>
        <button class="btn btn-sm" onclick="closeModal()">x</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveManualTrade(event, ${ex.id || "null"})">
          <div class="config-form-grid config-form-grid-2">
            <div class="form-group"><label class="form-label">External Trade Ref</label><input class="form-control" name="external_trade_ref" value="${safeAttr(ex.external_trade_ref || "")}"></div>
            <div class="form-group"><label class="form-label">Counterparty ID *</label><input class="form-control" type="number" name="counterparty_id" required value="${safeAttr(String(ex.counterparty_id || ""))}"></div>
            <div class="form-group"><label class="form-label">Internal Entity *</label><input class="form-control" name="internal_entity" required value="${safeAttr(ex.internal_entity || "")}"></div>
            <div class="form-group"><label class="form-label">Trade Type *</label><input class="form-control" name="trade_type" required value="${safeAttr(ex.trade_type || "Physical")}"></div>
            <div class="form-group"><label class="form-label">Product *</label><input class="form-control" name="product" required value="${safeAttr(ex.product || "")}"></div>
            <div class="form-group"><label class="form-label">Direction *</label><select class="form-control" name="direction"><option ${ex.direction === "Buy" ? "selected" : ""}>Buy</option><option ${ex.direction === "Sell" ? "selected" : ""}>Sell</option></select></div>
            <div class="form-group"><label class="form-label">Notional Volume *</label><input class="form-control" type="number" step="0.01" name="notional_volume" required value="${safeAttr(String(ex.notional_volume || ""))}"></div>
            <div class="form-group"><label class="form-label">Volume Unit *</label><input class="form-control" name="volume_unit" required value="${safeAttr(ex.volume_unit || "MWh")}"></div>
            <div class="form-group"><label class="form-label">Trade Date *</label><input class="form-control" type="date" name="trade_date" required value="${safeAttr((ex.trade_date || "").split(" ")[0].split("T")[0] || "")}"></div>
            <div class="form-group"><label class="form-label">Delivery Start *</label><input class="form-control" type="date" name="delivery_start" required value="${safeAttr((ex.delivery_start || "").split(" ")[0].split("T")[0] || "")}"></div>
            <div class="form-group"><label class="form-label">Delivery End *</label><input class="form-control" type="date" name="delivery_end" required value="${safeAttr((ex.delivery_end || "").split(" ")[0].split("T")[0] || "")}"></div>
            <div class="form-group"><label class="form-label">Price Type *</label><select class="form-control" name="price_type"><option ${ex.price_type === "Fixed" ? "selected" : ""}>Fixed</option><option ${ex.price_type === "Index" ? "selected" : ""}>Index</option><option ${ex.price_type === "Index +/- diff" ? "selected" : ""}>Index +/- diff</option></select></div>
            <div class="form-group"><label class="form-label">Fixed Price</label><input class="form-control" type="number" step="0.0001" name="fixed_price" value="${safeAttr(String(ex.fixed_price || ""))}"></div>
            <div class="form-group"><label class="form-label">Trade Currency</label><input class="form-control" name="trade_currency" value="${safeAttr(ex.trade_currency || "USD")}"></div>
            <div class="form-group"><label class="form-label">Current MTM</label><input class="form-control" type="number" step="0.01" name="current_mtm" value="${safeAttr(String(ex.current_mtm || 0))}"></div>
            <div class="form-group"><label class="form-label">MTM Source</label><select class="form-control" name="mtm_source"><option ${ex.mtm_source === "Manual" ? "selected" : ""}>Manual</option><option ${ex.mtm_source === "Feed" ? "selected" : ""}>Feed</option><option ${ex.mtm_source === "Override" ? "selected" : ""}>Override</option></select></div>
            <div class="form-group"><label class="form-label">Override Reason</label><input class="form-control" name="override_reason" value="${safeAttr(ex.override_reason || "")}"></div>
            <div class="form-group"><label class="form-label">Status</label><select class="form-control" name="status"><option ${ex.status === "Active" ? "selected" : ""}>Active</option><option ${ex.status === "Cancelled" ? "selected" : ""}>Cancelled</option><option ${ex.status === "Closed-out" ? "selected" : ""}>Closed-out</option><option ${ex.status === "Matured" ? "selected" : ""}>Matured</option></select></div>
          </div>
          <div style="display:flex;gap:18px;margin-top:12px">
            <label><input type="checkbox" name="hypothetical_flag" ${ex.hypothetical_flag ? "checked" : ""}> Hypothetical only</label>
          </div>
          <div style="display:flex;justify-content:space-between;gap:8px;margin-top:18px">
            <button type="button" class="btn btn-secondary ai-btn" onclick="previewManualTradeAIFromForm(this.closest('form'))">Preview AI Review</button>
            <div style="display:flex;gap:8px">
              <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
              <button type="submit" class="btn btn-primary">Save Trade</button>
            </div>
          </div>
          <div id="manual-trade-modal-ai" style="display:none;margin-top:12px;padding:12px;border-radius:8px;background:rgba(6,182,212,0.08);white-space:pre-wrap"></div>
        </form>
      </div>
    </div>
  `);
}

async function saveManualTrade(e, id) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const body = Object.fromEntries(fd.entries());
  body.counterparty_id = parseInt(body.counterparty_id, 10);
  body.notional_volume = parseFloat(body.notional_volume);
  body.current_mtm = parseFloat(body.current_mtm || 0);
  if (body.fixed_price) body.fixed_price = parseFloat(body.fixed_price);
  body.hypothetical_flag = fd.get("hypothetical_flag") === "on";
  try {
    if (id) {
      await api("PUT", `/manual-trades/${id}`, body);
      showToast("Manual trade updated", "success");
    } else {
      await api("POST", "/manual-trades/", body);
      showToast("Manual trade created", "success");
    }
    closeModal();
    await refreshManualTradeSummary();
    await refreshManualTrades();
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

async function previewManualTradeAIFromForm(form) {
  const panel = document.getElementById("manual-trade-modal-ai");
  if (!form || !panel) return;
  const fd = new FormData(form);
  const body = Object.fromEntries(fd.entries());
  body.hypothetical_flag = fd.get("hypothetical_flag") === "on";
  panel.style.display = "block";
  panel.textContent = "";
  await streamAI("/ai-assist/manual-trade-review", body, chunk => { panel.textContent += chunk; });
}

async function reviewSingleManualTrade(item) {
  const panel = document.getElementById("manual-trade-ai-panel");
  const text = document.getElementById("manual-trade-ai-text");
  panel.style.display = "block";
  text.textContent = "";
  await streamAI("/ai-assist/manual-trade-review", item, chunk => { text.textContent += chunk; });
}

async function runManualTradeDeskAI() {
  const panel = document.getElementById("manual-trade-ai-panel");
  const text = document.getElementById("manual-trade-ai-text");
  panel.style.display = "block";
  text.textContent = "Select or create a trade to review it with AI.";
}

function showManualTradeBulkModal() {
  openModal(`
    <div class="modal" style="padding:0;max-width:680px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">Bulk Upload Manual Trades</h2>
        <button class="btn btn-sm" onclick="closeModal()">x</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <p class="text-muted" style="margin-bottom:12px">Upload CSV with columns like <code>external_trade_ref,counterparty_id,internal_entity,trade_type,product,direction,notional_volume,volume_unit,trade_date,delivery_start,delivery_end,price_type,fixed_price,trade_currency,current_mtm,mtm_source,hypothetical_flag,status</code>.</p>
        <input id="manual-trade-bulk-file" type="file" accept=".csv" class="form-control">
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px">
          <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
          <button class="btn btn-primary" onclick="submitManualTradeBulk()">Validate & Import</button>
        </div>
        <div id="manual-trade-bulk-result" style="display:none;margin-top:12px;white-space:pre-wrap"></div>
      </div>
    </div>
  `);
}

async function submitManualTradeBulk() {
  const file = document.getElementById("manual-trade-bulk-file")?.files?.[0];
  const result = document.getElementById("manual-trade-bulk-result");
  if (!file || !result) {
    showToast("Choose a CSV file first", "warn");
    return;
  }
  const text = await file.text();
  const rows = parseCsvText(text).map(row => ({
    ...row,
    counterparty_id: row.counterparty_id ? parseInt(row.counterparty_id, 10) : undefined,
    notional_volume: row.notional_volume ? parseFloat(row.notional_volume) : undefined,
    fixed_price: row.fixed_price ? parseFloat(row.fixed_price) : undefined,
    current_mtm: row.current_mtm ? parseFloat(row.current_mtm) : 0,
    hypothetical_flag: String(row.hypothetical_flag).toLowerCase() === "true",
  }));
  result.style.display = "block";
  result.textContent = "Validating...";
  const preview = await api("POST", "/manual-trades/bulk-upsert", { rows, dry_run: true });
  if (preview.errors?.length) {
    result.textContent = `Validation errors:\n${preview.errors.map(err => `Row ${err.row}: ${err.message}`).join("\n")}`;
    return;
  }
  const commit = await api("POST", "/manual-trades/bulk-upsert", { rows, dry_run: false });
  result.textContent = `Imported successfully. Created: ${commit.created || 0}, Updated: ${commit.updated || 0}`;
  await refreshManualTradeSummary();
  await refreshManualTrades();
}
