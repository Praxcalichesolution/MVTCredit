/* ============================================================================
   MVT-Credit - market-data.js
   Market data maintenance workbench
   ============================================================================ */

screenLoaders["market-data"] = loadMarketDataWorkbench;

async function loadMarketDataWorkbench() {
  const content = document.getElementById("main-content");
  content.innerHTML = `
    <div class="page-header">
      <div class="page-header-left">
        <h1>Market Data Maintenance</h1>
        <p>Maintain spot prices, FX rates, and rate inputs used by standalone MTM and exposure workflows.</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary ai-btn" onclick="runMarketDataAI()">AI Summary</button>
        <button class="btn btn-secondary" onclick="showMarketDataBulkModal()">Bulk Upload</button>
        <button class="btn btn-primary" onclick="showMarketDataModal()">+ New Point</button>
      </div>
    </div>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:16px" id="market-data-summary"></div>
    <div id="market-data-ai-panel" class="card" style="display:none;margin-bottom:16px;border-left:3px solid var(--accent)">
      <div class="card-body"><div id="market-data-ai-text" style="white-space:pre-wrap"></div></div>
    </div>
    <div class="card">
      <div class="card-body">
        <div style="display:flex;gap:12px;margin-bottom:16px;flex-wrap:wrap">
          <select class="form-control" id="md-type" onchange="refreshMarketDataTable()" style="max-width:220px">
            <option value="">All Types</option>
            <option>Spot</option>
            <option>Forward</option>
            <option>FX</option>
            <option>IR</option>
            <option>Vol</option>
          </select>
          <select class="form-control" id="md-status" onchange="refreshMarketDataTable()" style="max-width:220px">
            <option value="">All Status</option>
            <option>Active</option>
            <option>Stale</option>
            <option>Replaced</option>
          </select>
        </div>
        <div id="market-data-table"></div>
      </div>
    </div>
  `;
  await refreshMarketDataSummary();
  await refreshMarketDataTable();
}

async function refreshMarketDataSummary() {
  const host = document.getElementById("market-data-summary");
  if (!host) return;
  try {
    const summary = await api("GET", "/market-data/summary");
    host.innerHTML = [
      ["Points", summary.point_count],
      ["Stale", summary.stale_count],
      ["Overrides", summary.override_count],
      ["Latest As Of", summary.latest_as_of ? fmtDate(summary.latest_as_of) : "-"],
    ].map(([label, value]) => `
      <div class="card"><div class="card-body">
        <div class="kpi-label">${label}</div>
        <div class="kpi-value" style="margin-top:6px">${value}</div>
      </div></div>
    `).join("");
  } catch (err) {
    host.innerHTML = `<div class="empty-state">Could not load market data summary: ${err.message}</div>`;
  }
}

async function refreshMarketDataTable() {
  const table = document.getElementById("market-data-table");
  if (!table) return;
  showLoading(table);
  const params = new URLSearchParams({ limit: 300 });
  const type = document.getElementById("md-type")?.value;
  const status = document.getElementById("md-status")?.value;
  if (type) params.set("price_type", type);
  if (status) params.set("status", status);

  try {
    const data = await api("GET", "/market-data/?" + params.toString());
    const items = data.items || [];
    if (!items.length) {
      table.innerHTML = `<div class="empty-state" style="padding:40px">No market data points found.</div>`;
      return;
    }
    table.innerHTML = `
      <table class="data-table">
        <thead><tr>
          <th>Type</th><th>Instrument</th><th>As Of</th><th>Tenor</th><th>Strike</th><th>Value</th>
          <th>Currency</th><th>Source</th><th>Status</th><th>Confidence</th><th></th>
        </tr></thead>
        <tbody>
          ${items.map(item => `
            <tr>
              <td>${item.price_type}</td>
              <td><strong>${item.instrument_key}</strong></td>
              <td>${fmtDate(item.as_of_datetime)}</td>
              <td>${item.tenor_label || "-"}</td>
              <td>${item.strike ?? "-"}</td>
              <td>${item.value}</td>
              <td>${item.quote_currency}</td>
              <td>${pill(item.source, item.source === "Override" ? "warn" : "active")}</td>
              <td>${pill(item.status, item.status)}</td>
              <td>${item.confidence_flag || "-"}</td>
              <td><button class="btn btn-sm" onclick='showMarketDataModal(${JSON.stringify(item).replace(/'/g, "&apos;")})'>Edit</button></td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  } catch (err) {
    table.innerHTML = `<div class="empty-state" style="padding:40px">Failed to load market data: ${err.message}</div>`;
  }
}

function showMarketDataModal(existing = null) {
  const ex = existing || {};
  openModal(`
    <div class="modal" style="padding:0;max-width:680px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">${ex.id ? "Edit" : "New"} Market Data Point</h2>
        <button class="btn btn-sm" onclick="closeModal()">x</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form onsubmit="saveMarketDataPoint(event, ${ex.id || "null"})">
          <div class="config-form-grid config-form-grid-2">
            <div class="form-group"><label class="form-label">Type *</label><select class="form-control" name="price_type"><option ${ex.price_type === "Spot" ? "selected" : ""}>Spot</option><option ${ex.price_type === "Forward" ? "selected" : ""}>Forward</option><option ${ex.price_type === "FX" ? "selected" : ""}>FX</option><option ${ex.price_type === "IR" ? "selected" : ""}>IR</option><option ${ex.price_type === "Vol" ? "selected" : ""}>Vol</option></select></div>
            <div class="form-group"><label class="form-label">Instrument Key *</label><input class="form-control" name="instrument_key" required value="${safeAttr(ex.instrument_key || "")}" placeholder="Brent, USD/EUR, SOFR"></div>
            <div class="form-group"><label class="form-label">As Of *</label><input class="form-control" type="datetime-local" name="as_of_datetime" required value="${safeAttr((ex.as_of_datetime || "").replace(" ", "T").slice(0,16))}"></div>
            <div class="form-group"><label class="form-label">Tenor</label><input class="form-control" name="tenor_label" value="${safeAttr(ex.tenor_label || "")}" placeholder="1M, Q3, 6M"></div>
            <div class="form-group"><label class="form-label">Strike</label><input class="form-control" type="number" step="0.0001" name="strike" value="${safeAttr(String(ex.strike || ""))}"></div>
            <div class="form-group"><label class="form-label">Value *</label><input class="form-control" type="number" step="0.0001" name="value" required value="${safeAttr(String(ex.value || ""))}"></div>
            <div class="form-group"><label class="form-label">Currency</label><input class="form-control" name="quote_currency" value="${safeAttr(ex.quote_currency || "USD")}"></div>
            <div class="form-group"><label class="form-label">Unit</label><input class="form-control" name="unit" value="${safeAttr(ex.unit || "")}"></div>
            <div class="form-group"><label class="form-label">Source</label><select class="form-control" name="source"><option ${ex.source === "Manual" ? "selected" : ""}>Manual</option><option ${ex.source === "Feed" ? "selected" : ""}>Feed</option><option ${ex.source === "Override" ? "selected" : ""}>Override</option><option ${ex.source === "Interpolated" ? "selected" : ""}>Interpolated</option></select></div>
            <div class="form-group"><label class="form-label">Source Reference</label><input class="form-control" name="source_reference" value="${safeAttr(ex.source_reference || "")}"></div>
            <div class="form-group"><label class="form-label">Override Reason</label><input class="form-control" name="override_reason" value="${safeAttr(ex.override_reason || "")}"></div>
            <div class="form-group"><label class="form-label">Status</label><select class="form-control" name="status"><option ${ex.status === "Active" ? "selected" : ""}>Active</option><option ${ex.status === "Stale" ? "selected" : ""}>Stale</option><option ${ex.status === "Replaced" ? "selected" : ""}>Replaced</option></select></div>
            <div class="form-group"><label class="form-label">Confidence</label><select class="form-control" name="confidence_flag"><option value=""></option><option ${ex.confidence_flag === "High" ? "selected" : ""}>High</option><option ${ex.confidence_flag === "Medium" ? "selected" : ""}>Medium</option><option ${ex.confidence_flag === "Low" ? "selected" : ""}>Low</option></select></div>
          </div>
          <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:18px">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">Save Point</button>
          </div>
        </form>
      </div>
    </div>
  `);
}

async function saveMarketDataPoint(e, id) {
  e.preventDefault();
  const fd = new FormData(e.target);
  const body = Object.fromEntries(fd.entries());
  body.value = parseFloat(body.value);
  if (body.strike) body.strike = parseFloat(body.strike);
  try {
    if (id) {
      await api("PUT", `/market-data/${id}`, body);
      showToast("Market data updated", "success");
    } else {
      await api("POST", "/market-data/", body);
      showToast("Market data point created", "success");
    }
    closeModal();
    await refreshMarketDataSummary();
    await refreshMarketDataTable();
  } catch (err) {
    showToast("Error: " + err.message, "error");
  }
}

async function runMarketDataAI() {
  const panel = document.getElementById("market-data-ai-panel");
  const text = document.getElementById("market-data-ai-text");
  panel.style.display = "block";
  text.textContent = "";
  await streamAI("/ai-assist/market-data-summary", {}, chunk => { text.textContent += chunk; });
}

function showMarketDataBulkModal() {
  openModal(`
    <div class="modal" style="padding:0;max-width:680px">
      <div class="modal-header" style="display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)">
        <h2 style="margin:0">Bulk Upload Market Data</h2>
        <button class="btn btn-sm" onclick="closeModal()">x</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <p class="text-muted" style="margin-bottom:12px">Upload CSV with columns like <code>price_type,instrument_key,as_of_datetime,tenor_label,strike,value,quote_currency,unit,source,source_reference,override_reason,status,confidence_flag</code>.</p>
        <input id="market-data-bulk-file" type="file" accept=".csv" class="form-control">
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px">
          <button class="btn btn-secondary" onclick="closeModal()">Cancel</button>
          <button class="btn btn-primary" onclick="submitMarketDataBulk()">Validate & Import</button>
        </div>
        <div id="market-data-bulk-result" style="display:none;margin-top:12px;white-space:pre-wrap"></div>
      </div>
    </div>
  `);
}

async function submitMarketDataBulk() {
  const file = document.getElementById("market-data-bulk-file")?.files?.[0];
  const result = document.getElementById("market-data-bulk-result");
  if (!file || !result) {
    showToast("Choose a CSV file first", "warn");
    return;
  }
  const text = await file.text();
  const rows = parseCsvText(text).map(row => ({
    ...row,
    value: row.value ? parseFloat(row.value) : undefined,
    strike: row.strike ? parseFloat(row.strike) : undefined,
  }));
  result.style.display = "block";
  result.textContent = "Validating...";
  const preview = await api("POST", "/market-data/bulk-upsert", { rows, dry_run: true });
  if (preview.errors?.length) {
    result.textContent = `Validation errors:\n${preview.errors.map(err => `Row ${err.row}: ${err.message}`).join("\n")}`;
    return;
  }
  const commit = await api("POST", "/market-data/bulk-upsert", { rows, dry_run: false });
  result.textContent = `Imported successfully. Created: ${commit.created || 0}, Updated: ${commit.updated || 0}`;
  await refreshMarketDataSummary();
  await refreshMarketDataTable();
}
