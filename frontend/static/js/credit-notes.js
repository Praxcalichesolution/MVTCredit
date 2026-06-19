/* ============================================================================
   MVT-Credit - credit-notes.js
   Credit note workspace and approval flow
   ============================================================================ */

screenLoaders["credit-notes"] = loadCreditNotes;

const CREDIT_NOTES_LIST_CACHE_KEY = "credit-notes:list";
const CREDIT_NOTES_SUMMARY_CACHE_KEY = "credit-notes:summary";
const CREDIT_NOTES_COUNTERPARTY_CACHE_KEY = "credit-notes:counterparties";
const CREDIT_NOTES_LIST_TTL_MS = 90000;
const CREDIT_NOTES_SUMMARY_TTL_MS = 90000;
const CREDIT_NOTES_COUNTERPARTY_TTL_MS = 300000;
const CREDIT_NOTE_MODAL_HEADER_STYLE = "display:flex;align-items:center;justify-content:space-between;padding:16px 20px;border-bottom:1px solid var(--border)";
const CREDIT_NOTE_MODAL_FOOTER_STYLE = "display:flex;justify-content:flex-end;gap:8px;padding-top:12px;border-top:1px solid var(--border)";

let creditNotesFilters = {
  search: "",
  status: "",
  note_type: "",
  counterparty_id: "",
};

function creditNotesReadOnly() {
  return currentUser?.role === "executive";
}

function creditNoteEscapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function creditNotesListCacheKey(filters = creditNotesFilters) {
  const qs = new URLSearchParams();
  Object.entries(filters || {}).forEach(([key, value]) => {
    if (value != null && String(value).trim() !== "") qs.set(key, String(value).trim());
  });
  qs.set("limit", "200");
  return `${CREDIT_NOTES_LIST_CACHE_KEY}:${qs.toString()}`;
}

function setCreditNoteModalWidth(width = "960px") {
  const content = document.getElementById("modal-content");
  if (!content) return;
  content.style.maxWidth = width;
}

function creditNoteActionButtons(note, options = {}) {
  const id = Number(note?.id || 0);
  const compact = options.compact !== false;
  const buttons = [
    `<button class="btn btn-secondary ${compact ? "btn-sm" : ""}" onclick="openCreditNoteDetailModal(${id})">View</button>`,
  ];
  if (creditNotesReadOnly()) {
    return `<div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:flex-end">${buttons.join("")}</div>`;
  }
  if (note?.status === "Draft") {
    buttons.push(`<button class="btn btn-primary ${compact ? "btn-sm" : ""}" onclick="showCreditNoteModal(${id})">Edit</button>`);
    buttons.push(`<button class="btn btn-secondary ${compact ? "btn-sm" : ""}" onclick="submitCreditNote(${id})">Submit</button>`);
  }
  if (note?.status === "Submitted" || note?.status === "InReview") {
    buttons.push(`<button class="btn btn-primary ${compact ? "btn-sm" : ""}" onclick="approveCreditNote(${id})">Approve</button>`);
    buttons.push(`<button class="btn btn-secondary ${compact ? "btn-sm" : ""}" onclick="rejectCreditNote(${id})">Reject</button>`);
  }
  if (["Draft", "Approved", "Rejected"].includes(note?.status)) {
    buttons.push(`<button class="btn btn-secondary ${compact ? "btn-sm" : ""}" onclick="archiveCreditNote(${id})">Archive</button>`);
  }
  return `<div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:flex-end">${buttons.join("")}</div>`;
}

function renderCreditNotesSummary(summary = {}) {
  const host = document.getElementById("credit-notes-summary");
  if (!host) return;
  const cards = [
    { label: "Total", value: summary.total ?? 0, accent: false },
    { label: "Draft", value: summary.draft ?? 0, accent: false },
    { label: "Submitted", value: summary.submitted ?? 0, accent: false },
    { label: "In Review", value: summary.in_review ?? 0, accent: true },
    { label: "Approved", value: summary.approved ?? 0, accent: false },
    { label: "Rejected", value: summary.rejected ?? 0, accent: false },
  ];
  host.innerHTML = `
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px">
      ${cards.map(card => `
        <div class="card" style="margin:0;background:${card.accent ? "linear-gradient(135deg, rgba(15,118,110,0.12), rgba(14,165,233,0.12))" : "var(--bg-card)"}">
          <div class="card-body" style="padding:16px 18px">
            <div class="dashboard-eyebrow">${card.label}</div>
            <div style="font-size:28px;font-weight:700">${card.value}</div>
          </div>
        </div>
      `).join("")}
    </div>
  `;
}

function renderCreditNotesTable(rows = []) {
  const host = document.getElementById("credit-notes-table");
  if (!host) return;
  if (!rows.length) {
    host.innerHTML = '<div class="empty-state" style="padding:40px">No credit notes matched the current filters.</div>';
    return;
  }

  host.innerHTML = `
    <table class="data-table">
      <thead>
        <tr>
          <th>Title</th>
          <th>Counterparty</th>
          <th>Type</th>
          <th>Recommendation</th>
          <th>Status</th>
          <th>Approvals</th>
          <th>Requested</th>
          <th>Submitted</th>
          <th>Author</th>
          <th style="text-align:right">Actions</th>
        </tr>
      </thead>
      <tbody>
        ${rows.map(note => `
          <tr>
            <td>
              <div style="display:flex;flex-direction:column;gap:4px">
                <strong>${creditNoteEscapeHtml(note.title || "-")}</strong>
                <span class="type-caption text-secondary">${creditNoteEscapeHtml(note.currency || "USD")}${note.linked_limit_id ? ` · Limit #${note.linked_limit_id}` : ""}${note.linked_excess_id ? ` · Breach #${note.linked_excess_id}` : ""}</span>
              </div>
            </td>
            <td>${creditNoteEscapeHtml(note.counterparty_name || "-")}</td>
            <td>${creditNoteEscapeHtml(note.note_type || "-")}</td>
            <td>${creditNoteEscapeHtml(note.recommendation || "-")}</td>
            <td>${pill(note.status || "Draft", note.status || "Draft")}</td>
            <td>${creditNoteEscapeHtml(note.approval_progress || "0/1")}</td>
            <td>${note.requested_limit_amount != null ? fmtCurrency(note.requested_limit_amount, note.currency || "USD") : "-"}</td>
            <td>${fmtDate(note.submitted_at)}</td>
            <td>${creditNoteEscapeHtml(note.created_by_name || "-")}</td>
            <td style="text-align:right">${creditNoteActionButtons(note)}</td>
          </tr>
        `).join("")}
      </tbody>
    </table>
  `;
}

async function loadCreditNotes(params = {}) {
  const requestId = params.__requestId;
  const signal = typeof getNavigationSignal === "function" ? getNavigationSignal(requestId) : null;
  const content = document.getElementById("main-content");
  if (!content) return;

  const readOnly = creditNotesReadOnly();
  content.innerHTML = `
    <section class="credit-notes-screen">
      <div class="page-header">
        <div>
          <div class="dashboard-eyebrow">Decisioning and approvals</div>
          <h1 class="page-title">Credit Notes</h1>
          <p class="page-subtitle">${readOnly
            ? "Review the approval queue, escalation posture, and supporting underwriting narrative in a read-only executive view."
            : "Draft formal recommendations, submit them into approval, and keep the underwriting rationale tied to the counterparty, limit, or breach that triggered the request."}</p>
        </div>
        <div class="page-header-actions" ${readOnly ? 'style="display:none"' : ""}>
          <button class="btn btn-primary" onclick="showCreditNoteModal()">New Credit Note</button>
        </div>
      </div>

      <div id="credit-notes-summary"></div>

      <section class="card" style="margin-top:16px">
        <div class="card-body">
          <div style="display:grid;grid-template-columns:2fr repeat(3, 1fr);gap:12px;align-items:end">
            <div class="form-group">
              <label class="form-label">Search</label>
              <input id="credit-note-search" class="form-control" placeholder="Title or counterparty" oninput="creditNotesFilters.search=this.value;refreshCreditNotesWorkspace()">
            </div>
            <div class="form-group">
              <label class="form-label">Status</label>
              <select id="credit-note-status" class="form-control" onchange="creditNotesFilters.status=this.value;refreshCreditNotesWorkspace()">
                <option value="">All status</option>
                <option>Draft</option>
                <option>Submitted</option>
                <option>InReview</option>
                <option>Approved</option>
                <option>Rejected</option>
                <option>Archived</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Note Type</label>
              <select id="credit-note-type" class="form-control" onchange="creditNotesFilters.note_type=this.value;refreshCreditNotesWorkspace()">
                <option value="">All types</option>
                <option>Annual Review</option>
                <option>New Limit</option>
                <option>Limit Renewal</option>
                <option>Temporary Increase</option>
                <option>Breach Resolution</option>
                <option>Credit Note</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Counterparty</label>
              <select id="credit-note-counterparty" class="form-control" onchange="creditNotesFilters.counterparty_id=this.value;refreshCreditNotesWorkspace()">
                <option value="">All counterparties</option>
              </select>
            </div>
          </div>

          <div id="credit-notes-table" style="margin-top:18px"></div>
        </div>
      </section>
    </section>
  `;

  const cachedSummary = getResourceCache(CREDIT_NOTES_SUMMARY_CACHE_KEY, CREDIT_NOTES_SUMMARY_TTL_MS)?.value;
  const cachedList = getResourceCache(creditNotesListCacheKey(), CREDIT_NOTES_LIST_TTL_MS)?.value;
  if (cachedSummary) renderCreditNotesSummary(cachedSummary);
  if (cachedList?.items) renderCreditNotesTable(cachedList.items);
  if (!cachedList?.items) showLoading(document.getElementById("credit-notes-table"));

  try {
    const [summary, listPayload, counterparties] = await Promise.all([
      api("GET", "/credit-notes/summary", null, { signal }),
      api("GET", "/credit-notes/?" + new URLSearchParams({ limit: "200" }), null, { signal }),
      fetchCreditNoteCounterparties(signal),
    ]);
    if (!isCurrentNavigation("credit-notes", requestId)) return;
    setResourceCache(CREDIT_NOTES_SUMMARY_CACHE_KEY, summary);
    setResourceCache(creditNotesListCacheKey(), listPayload);
    renderCreditNotesSummary(summary);
    populateCreditNoteCounterpartyFilter(counterparties);
    renderCreditNotesTable(listPayload.items || []);
  } catch (error) {
    if (typeof isAbortError === "function" && isAbortError(error)) return;
    if (!isCurrentNavigation("credit-notes", requestId)) return;
    document.getElementById("credit-notes-table").innerHTML = `<div class="empty-state" style="padding:40px;color:var(--risk-breach)">Failed to load credit notes: ${creditNoteEscapeHtml(error.message)}</div>`;
  }
}

async function fetchCreditNoteCounterparties(signal = null) {
  const cached = getResourceCache(CREDIT_NOTES_COUNTERPARTY_CACHE_KEY, CREDIT_NOTES_COUNTERPARTY_TTL_MS)?.value;
  if (cached?.length) return cached;
  const rows = await api("GET", "/counterparties/?" + new URLSearchParams({ limit: "200", include_limit_summary: "false" }), null, { signal });
  return setResourceCache(CREDIT_NOTES_COUNTERPARTY_CACHE_KEY, rows || []);
}

function populateCreditNoteCounterpartyFilter(rows = []) {
  const select = document.getElementById("credit-note-counterparty");
  if (!select) return;
  const current = creditNotesFilters.counterparty_id || "";
  select.innerHTML = '<option value="">All counterparties</option>' + rows.map(cp => `
    <option value="${cp.id}" ${String(cp.id) === String(current) ? "selected" : ""}>${creditNoteEscapeHtml(cp.legal_name || `Counterparty ${cp.id}`)}</option>
  `).join("");
}

async function refreshCreditNotesWorkspace() {
  const host = document.getElementById("credit-notes-table");
  if (!host) return;
  showLoading(host);
  try {
    const qs = new URLSearchParams({ limit: "200" });
    Object.entries(creditNotesFilters).forEach(([key, value]) => {
      if (value != null && String(value).trim() !== "") qs.set(key, String(value).trim());
    });
    const payload = await api("GET", "/credit-notes/?" + qs);
    setResourceCache(creditNotesListCacheKey(creditNotesFilters), payload);
    renderCreditNotesTable(payload.items || []);
  } catch (error) {
    host.innerHTML = `<div class="empty-state" style="padding:40px;color:var(--risk-breach)">Failed to load credit notes: ${creditNoteEscapeHtml(error.message)}</div>`;
  }
}

async function loadCreditNoteReferenceOptions(counterpartyId, options = {}) {
  const limitSelect = document.getElementById(options.limitSelectId || "credit-note-linked-limit");
  const excessSelect = document.getElementById(options.excessSelectId || "credit-note-linked-excess");
  if (!limitSelect || !excessSelect || !counterpartyId) return;

  limitSelect.innerHTML = '<option value="">Loading limits...</option>';
  excessSelect.innerHTML = '<option value="">Loading breaches...</option>';

  try {
    const [limits, breaches] = await Promise.all([
      api("GET", `/limits/by-counterparty/${counterpartyId}`),
      api("GET", `/exceeds/?counterparty_id=${counterpartyId}&limit=100&include_total=false`),
    ]);
    const limitRows = Object.values(limits.by_type || {}).flat();
    const breachRows = breaches.items || [];
    limitSelect.innerHTML = '<option value="">No linked limit</option>' + limitRows.map(limit => `
      <option value="${limit.id}">#${limit.id} · ${creditNoteEscapeHtml(limit.limit_type || "Limit")} · ${fmtCurrency(limit.limit_amount, limit.currency || "USD")} · ${creditNoteEscapeHtml(limit.status || "Active")}</option>
    `).join("");
    excessSelect.innerHTML = '<option value="">No linked breach</option>' + breachRows.map(item => `
      <option value="${item.id}">#${item.id} · ${creditNoteEscapeHtml(item.excess_type || "Breach")} · ${fmtCurrency(item.excess_amount, item.currency || "USD")} · ${creditNoteEscapeHtml(item.status || "Open")}</option>
    `).join("");
    if (options.selectedLimitId) limitSelect.value = String(options.selectedLimitId);
    if (options.selectedExcessId) excessSelect.value = String(options.selectedExcessId);
  } catch (error) {
    limitSelect.innerHTML = `<option value="">Could not load limits</option>`;
    excessSelect.innerHTML = `<option value="">Could not load breaches</option>`;
  }
}

async function showCreditNoteModal(noteIdOrOptions = null) {
  if (creditNotesReadOnly()) {
    showToast("Executive credit note access is read-only.", "info");
    return;
  }
  let existing = null;
  let forcedCounterpartyId = null;

  if (typeof noteIdOrOptions === "number") {
    existing = await api("GET", `/credit-notes/${noteIdOrOptions}`);
  } else if (typeof noteIdOrOptions === "object" && noteIdOrOptions !== null) {
    forcedCounterpartyId = noteIdOrOptions.counterparty_id || null;
    if (noteIdOrOptions.id) existing = await api("GET", `/credit-notes/${noteIdOrOptions.id}`);
  }

  const counterparties = await fetchCreditNoteCounterparties();
  const ex = existing || {};
  const selectedCounterpartyId = forcedCounterpartyId || ex.counterparty_id || "";

  openModal(`
    <div class="modal" style="padding:0;max-width:960px">
      <div class="modal-header" style="${CREDIT_NOTE_MODAL_HEADER_STYLE}">
        <h2 style="margin:0">${ex.id ? "Edit Credit Note" : "New Credit Note"}</h2>
        <button onclick="closeModal()" class="btn btn-sm" style="line-height:1;padding:4px 8px">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <form id="credit-note-form" onsubmit="saveCreditNote(event,${ex.id || "null"})">
          <div style="display:grid;grid-template-columns:1.2fr 1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label">Counterparty *</label>
              <select class="form-control" id="credit-note-counterparty-select" name="counterparty_id" onchange="loadCreditNoteReferenceOptions(this.value)" required>
                <option value="">Select counterparty</option>
                ${counterparties.map(cp => `
                  <option value="${cp.id}" ${String(cp.id) === String(selectedCounterpartyId) ? "selected" : ""}>${creditNoteEscapeHtml(cp.legal_name || `Counterparty ${cp.id}`)}</option>
                `).join("")}
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Note Type</label>
              <select class="form-control" name="note_type">
                ${["Annual Review", "New Limit", "Limit Renewal", "Temporary Increase", "Breach Resolution", "Credit Note"].map(item => `
                  <option ${ex.note_type === item ? "selected" : ""}>${item}</option>
                `).join("")}
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Recommendation</label>
              <select class="form-control" name="recommendation">
                ${["Approve", "Approve with Conditions", "Reject", "Escalate"].map(item => `
                  <option ${ex.recommendation === item ? "selected" : ""}>${item}</option>
                `).join("")}
              </select>
            </div>
          </div>

          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label">Title *</label>
            <input class="form-control" name="title" required value="${creditNoteEscapeHtml(ex.title || "")}" placeholder="Example: Annual review and renewal recommendation">
          </div>

          <div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label">Linked Limit</label>
              <select class="form-control" id="credit-note-linked-limit" name="linked_limit_id">
                <option value="">No linked limit</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Linked Breach</label>
              <select class="form-control" id="credit-note-linked-excess" name="linked_excess_id">
                <option value="">No linked breach</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Requested Amount</label>
              <input class="form-control" type="number" step="0.01" name="requested_limit_amount" value="${creditNoteEscapeHtml(ex.requested_limit_amount ?? "")}">
            </div>
            <div class="form-group">
              <label class="form-label">Tenor (days)</label>
              <input class="form-control" type="number" name="requested_tenor_days" value="${creditNoteEscapeHtml(ex.requested_tenor_days ?? "")}">
            </div>
          </div>

          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px">
            <div class="form-group">
              <label class="form-label">Currency</label>
              <input class="form-control" name="currency" value="${creditNoteEscapeHtml(ex.currency || "USD")}">
            </div>
            <div class="form-group">
              <label class="form-label">Expiry Date</label>
              <input class="form-control" type="datetime-local" name="expires_at" value="${formatCreditNoteDateTimeLocal(ex.expires_at)}">
            </div>
          </div>

          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label">Executive Summary</label>
            <textarea class="form-control" name="summary" rows="4" placeholder="Summarise the request, rationale, and headline risk.">${creditNoteEscapeHtml(ex.summary || "")}</textarea>
          </div>
          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label">Rationale</label>
            <textarea class="form-control" name="rationale" rows="5" placeholder="Write the supporting analysis, financial view, market context, and underwriting rationale.">${creditNoteEscapeHtml(ex.rationale || "")}</textarea>
          </div>
          <div class="form-group" style="margin-bottom:12px">
            <label class="form-label">Conditions / Covenants</label>
            <textarea class="form-control" name="conditions" rows="4" placeholder="List approval conditions, collateral asks, review cadence, or monitoring triggers.">${creditNoteEscapeHtml(ex.conditions || "")}</textarea>
          </div>

          <div style="${CREDIT_NOTE_MODAL_FOOTER_STYLE}">
            <button type="button" class="btn btn-secondary" onclick="closeModal()">Cancel</button>
            <button type="submit" class="btn btn-primary">${ex.id ? "Save Draft" : "Create Draft"}</button>
          </div>
        </form>
      </div>
    </div>
  `);
  setCreditNoteModalWidth("960px");

  if (selectedCounterpartyId) {
    await loadCreditNoteReferenceOptions(selectedCounterpartyId, {
      selectedLimitId: ex.linked_limit_id,
      selectedExcessId: ex.linked_excess_id,
    });
  }
}

function formatCreditNoteDateTimeLocal(value) {
  if (!value) return "";
  const dt = new Date(value);
  if (Number.isNaN(dt.getTime())) return "";
  const pad = part => String(part).padStart(2, "0");
  return `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}T${pad(dt.getHours())}:${pad(dt.getMinutes())}`;
}

async function saveCreditNote(event, id) {
  event.preventDefault();
  const fd = new FormData(event.target);
  const body = Object.fromEntries(fd.entries());
  ["linked_limit_id", "linked_excess_id", "requested_limit_amount", "requested_tenor_days"].forEach(key => {
    if (body[key] === "") body[key] = null;
  });
  if (body.expires_at === "") body.expires_at = null;

  try {
    const note = id
      ? await api("PUT", `/credit-notes/${id}`, body)
      : await api("POST", "/credit-notes/", body);
    closeModal();
    clearResourceCache(CREDIT_NOTES_LIST_CACHE_KEY);
    clearResourceCache(CREDIT_NOTES_SUMMARY_CACHE_KEY);
    clearResourceCache("counterparty:tab:");
    showToast(id ? "Credit note updated" : "Credit note created", "success");
    await refreshCreditNoteViews(note.counterparty_id);
    if (!id) {
      await openCreditNoteDetailModal(note.id);
    }
  } catch (error) {
    showToast("Credit note save failed: " + error.message, "error");
  }
}

async function openCreditNoteDetailModal(noteId) {
  try {
    const note = await api("GET", `/credit-notes/${noteId}`);
    openModal(renderCreditNoteDetailModal(note));
    setCreditNoteModalWidth("980px");
  } catch (error) {
    showToast("Could not open credit note: " + error.message, "error");
  }
}

function renderCreditNoteDetailModal(note) {
  const approvals = note.approvals || [];
  return `
    <div class="modal" style="padding:0;max-width:980px">
      <div class="modal-header" style="${CREDIT_NOTE_MODAL_HEADER_STYLE}">
        <div>
          <div class="dashboard-eyebrow">${creditNoteEscapeHtml(note.note_type || "Credit Note")}</div>
          <h2 style="margin:0">${creditNoteEscapeHtml(note.title || "Credit Note")}</h2>
        </div>
        <button onclick="closeModal()" class="btn btn-sm" style="line-height:1;padding:4px 8px">X</button>
      </div>
      <div class="modal-body" style="padding:20px">
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:18px">
          <div class="card"><div class="card-body" style="padding:14px"><div class="dashboard-eyebrow">Counterparty</div><strong>${creditNoteEscapeHtml(note.counterparty_name || "-")}</strong></div></div>
          <div class="card"><div class="card-body" style="padding:14px"><div class="dashboard-eyebrow">Status</div><strong>${creditNoteEscapeHtml(note.status || "-")}</strong></div></div>
          <div class="card"><div class="card-body" style="padding:14px"><div class="dashboard-eyebrow">Approvals</div><strong>${creditNoteEscapeHtml(note.approval_progress || "0/1")}</strong></div></div>
          <div class="card"><div class="card-body" style="padding:14px"><div class="dashboard-eyebrow">Requested</div><strong>${note.requested_limit_amount != null ? fmtCurrency(note.requested_limit_amount, note.currency || "USD") : "-"}</strong></div></div>
        </div>

        <div style="display:grid;grid-template-columns:1.25fr 1fr;gap:18px">
          <div>
            <div class="form-group" style="margin-bottom:14px">
              <label class="form-label">Summary</label>
              <div class="card"><div class="card-body" style="white-space:pre-wrap;padding:14px">${creditNoteEscapeHtml(note.summary || "No summary recorded.")}</div></div>
            </div>
            <div class="form-group" style="margin-bottom:14px">
              <label class="form-label">Rationale</label>
              <div class="card"><div class="card-body" style="white-space:pre-wrap;padding:14px">${creditNoteEscapeHtml(note.rationale || "No rationale recorded.")}</div></div>
            </div>
            <div class="form-group">
              <label class="form-label">Conditions</label>
              <div class="card"><div class="card-body" style="white-space:pre-wrap;padding:14px">${creditNoteEscapeHtml(note.conditions || "No conditions recorded.")}</div></div>
            </div>
          </div>
          <div>
            <div class="card" style="margin-bottom:14px">
              <div class="card-body" style="padding:14px">
                <div class="dashboard-eyebrow">Workflow</div>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px">
                  <div><span class="type-caption text-secondary">Recommendation</span><div><strong>${creditNoteEscapeHtml(note.recommendation || "-")}</strong></div></div>
                  <div><span class="type-caption text-secondary">Minimum seniority</span><div><strong>${creditNoteEscapeHtml(note.required_min_seniority || "-")}</strong></div></div>
                  <div><span class="type-caption text-secondary">4-eyes</span><div><strong>${note.four_eyes_required ? "Yes" : "No"}</strong></div></div>
                  <div><span class="type-caption text-secondary">Escalation</span><div><strong>${creditNoteEscapeHtml(note.escalation_target_role || "-")}</strong></div></div>
                  <div><span class="type-caption text-secondary">Submitted</span><div><strong>${fmtDate(note.submitted_at)}</strong></div></div>
                  <div><span class="type-caption text-secondary">Final decision</span><div><strong>${fmtDate(note.final_decision_at)}</strong></div></div>
                </div>
              </div>
            </div>

            <div class="card">
              <div class="card-body" style="padding:14px">
                <div class="dashboard-eyebrow">Approval history</div>
                ${approvals.length ? `
                  <table class="data-table" style="margin-top:10px">
                    <thead>
                      <tr>
                        <th>Approver</th>
                        <th>Decision</th>
                        <th>Notes</th>
                        <th>When</th>
                      </tr>
                    </thead>
                    <tbody>
                      ${approvals.map(item => `
                        <tr>
                          <td>${creditNoteEscapeHtml(item.approver_name || `User ${item.approver_user_id || ""}`)}</td>
                          <td>${pill(item.decision || "-", item.decision || "-")}</td>
                          <td>${creditNoteEscapeHtml(item.decision_notes || "-")}</td>
                          <td>${fmtDate(item.decided_at)}</td>
                        </tr>
                      `).join("")}
                    </tbody>
                  </table>
                ` : '<div class="empty-state" style="padding:18px;margin-top:10px">No approvals recorded yet.</div>'}
              </div>
            </div>
          </div>
        </div>

        <div style="${CREDIT_NOTE_MODAL_FOOTER_STYLE};margin-top:18px">
          ${creditNoteActionButtons(note, { compact: false })}
        </div>
      </div>
    </div>
  `;
}

async function submitCreditNote(noteId) {
  try {
    const note = await api("POST", `/credit-notes/${noteId}/submit`, {});
    clearResourceCache(CREDIT_NOTES_SUMMARY_CACHE_KEY);
    clearResourceCache(CREDIT_NOTES_LIST_CACHE_KEY);
    showToast("Credit note submitted", "success");
    closeModal({ restorePrevious: false });
    await refreshCreditNoteViews(note.counterparty_id);
    await openCreditNoteDetailModal(noteId);
  } catch (error) {
    showToast("Submit failed: " + error.message, "error");
  }
}

async function approveCreditNote(noteId) {
  const notes = window.prompt("Approval notes (optional):", "") ?? "";
  try {
    const note = await api("POST", `/credit-notes/${noteId}/approve`, { notes });
    clearResourceCache(CREDIT_NOTES_SUMMARY_CACHE_KEY);
    clearResourceCache(CREDIT_NOTES_LIST_CACHE_KEY);
    showToast("Credit note approved", "success");
    closeModal({ restorePrevious: false });
    await refreshCreditNoteViews(note.counterparty_id);
    await openCreditNoteDetailModal(noteId);
  } catch (error) {
    showToast("Approval failed: " + error.message, "error");
  }
}

async function rejectCreditNote(noteId) {
  const notes = window.prompt("Rejection notes:", "") ?? "";
  if (!notes.trim()) {
    showToast("Please enter rejection notes.", "warn");
    return;
  }
  try {
    const note = await api("POST", `/credit-notes/${noteId}/reject`, { notes });
    clearResourceCache(CREDIT_NOTES_SUMMARY_CACHE_KEY);
    clearResourceCache(CREDIT_NOTES_LIST_CACHE_KEY);
    showToast("Credit note rejected", "success");
    closeModal({ restorePrevious: false });
    await refreshCreditNoteViews(note.counterparty_id);
    await openCreditNoteDetailModal(noteId);
  } catch (error) {
    showToast("Rejection failed: " + error.message, "error");
  }
}

async function archiveCreditNote(noteId) {
  const confirmed = window.confirm("Archive this credit note?");
  if (!confirmed) return;
  try {
    const note = await api("POST", `/credit-notes/${noteId}/archive`, {});
    clearResourceCache(CREDIT_NOTES_SUMMARY_CACHE_KEY);
    clearResourceCache(CREDIT_NOTES_LIST_CACHE_KEY);
    showToast("Credit note archived", "success");
    closeModal({ restorePrevious: false });
    await refreshCreditNoteViews(note.counterparty_id);
  } catch (error) {
    showToast("Archive failed: " + error.message, "error");
  }
}

async function refreshCreditNoteViews(counterpartyId = null) {
  if (currentScreen === "credit-notes") {
    await refreshCreditNotesWorkspace();
    try {
      const summary = await api("GET", "/credit-notes/summary");
      setResourceCache(CREDIT_NOTES_SUMMARY_CACHE_KEY, summary);
      renderCreditNotesSummary(summary);
    } catch (_) {
      /* summary refresh is best effort */
    }
  }

  if (counterpartyId) {
    clearResourceCache(`counterparty:tab:${counterpartyId}:credit-notes`);
    const activeTab = document.querySelector("#cp-tabs .counterparty-tab.is-active");
    if (
      currentScreen === "counterparty-detail"
      && Number(window._cpDetail?.id) === Number(counterpartyId)
      && activeTab?.dataset?.tab === "credit-notes"
      && typeof window.switchCPTab === "function"
    ) {
      await window.switchCPTab("credit-notes", activeTab);
    }
  }
}

function renderCounterpartyCreditNotesTab(counterpartyId, rows = []) {
  return `
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px">
      <div>
        <div class="dashboard-eyebrow">Approval package register</div>
        <h3 style="margin:0">Credit notes</h3>
      </div>
      ${creditNotesReadOnly() ? "" : `<button class="btn btn-primary" onclick="showCreditNoteModal({ counterparty_id: ${Number(counterpartyId)} })">New Credit Note</button>`}
    </div>
    ${rows.length ? `
      <table class="data-table counterparty-table">
        <thead>
          <tr>
            <th>Title</th>
            <th>Type</th>
            <th>Recommendation</th>
            <th>Status</th>
            <th>Approvals</th>
            <th>Submitted</th>
            <th style="text-align:right">Actions</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map(note => `
            <tr>
              <td>
                <div style="display:flex;flex-direction:column;gap:4px">
                  <strong>${creditNoteEscapeHtml(note.title || "-")}</strong>
                  <span class="type-caption text-secondary">${note.requested_limit_amount != null ? fmtCurrency(note.requested_limit_amount, note.currency || "USD") : "No amount requested"}</span>
                </div>
              </td>
              <td>${creditNoteEscapeHtml(note.note_type || "-")}</td>
              <td>${creditNoteEscapeHtml(note.recommendation || "-")}</td>
              <td>${pill(note.status || "Draft", note.status || "Draft")}</td>
              <td>${creditNoteEscapeHtml(note.approval_progress || "0/1")}</td>
              <td>${fmtDate(note.submitted_at)}</td>
              <td style="text-align:right">${creditNoteActionButtons(note)}</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    ` : '<div class="empty-state" style="padding:36px">No credit notes have been created for this counterparty yet.</div>'}
  `;
}

window.showCreditNoteModal = showCreditNoteModal;
window.openCreditNoteDetailModal = openCreditNoteDetailModal;
window.submitCreditNote = submitCreditNote;
window.approveCreditNote = approveCreditNote;
window.rejectCreditNote = rejectCreditNote;
window.archiveCreditNote = archiveCreditNote;
window.saveCreditNote = saveCreditNote;
window.refreshCreditNotesWorkspace = refreshCreditNotesWorkspace;
window.loadCreditNoteReferenceOptions = loadCreditNoteReferenceOptions;
window.renderCounterpartyCreditNotesTab = renderCounterpartyCreditNotesTab;
