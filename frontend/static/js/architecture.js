/* ============================================================================
   MVT-Credit - architecture.js
   Quick architecture view and navigation menu
   ============================================================================ */

screenLoaders["architecture"] = loadArchitectureScreen;

const ARCHITECTURE_IMAGE_PATH = "/static/images/radiant-credit-business-feature-diagram.png";

function loadArchitectureScreen() {
  const content = document.getElementById("main-content");
  if (!content) return;

  content.innerHTML = `
    <div class="page-header">
      <div class="page-header-left">
        <h1>Architecture</h1>
        <p>Business feature architecture with a quick jump menu into the modules shown in the diagram.</p>
      </div>
      <div class="page-header-actions">
        <button class="btn btn-secondary" onclick="openArchitectureImageModal()">Open Full Size</button>
      </div>
    </div>

    <div class="architecture-screen">
      <div class="architecture-jump-grid">
        ${renderArchitectureJumpCard(
          "Credit Foundation",
          "Open the core setup modules that anchor the platform.",
          [
            { label: "Counterparties", screen: "counterparties" },
            { label: "Limits", screen: "limits" },
            { label: "Ratings", screen: "ratings" },
            { label: "Market Data", screen: "market-data" },
          ]
        )}
        ${renderArchitectureJumpCard(
          "Decisioning And Control",
          "Go directly to the operational control points from the architecture.",
          [
            { label: "Pre-Deal Check", screen: "pre-deal" },
            { label: "Exposures", screen: "exposures" },
            { label: "Breaches", screen: "breaches" },
            { label: "Credit Notes", screen: "credit-notes" },
          ]
        )}
        ${renderArchitectureJumpCard(
          "Oversight And Enablement",
          "Open the monitoring and support surfaces around the credit workflow.",
          [
            { label: "Dashboard", screen: "dashboard" },
            { label: "Config", screen: "config" },
            { label: "Help Center", screen: "help" },
            { label: "AI Execution", screen: "ai-ops" },
          ]
        )}
      </div>

      <div class="card architecture-hero-card">
        <div class="card-body architecture-hero-body">
          <div class="architecture-diagram-head">
            <div>
              <div class="kpi-label">Business View</div>
              <h3>Radiant Credit Feature Architecture</h3>
              <p class="text-muted">This view shows how source systems feed the shared data foundation, which then powers core credit capabilities, oversight functions, and business outcomes.</p>
            </div>
            <div class="architecture-diagram-actions">
              <button class="btn btn-primary btn-sm" onclick="navigateTo('help')">Open Help Center</button>
              <button class="btn btn-secondary btn-sm" onclick="openArchitectureImageModal()">Expand Diagram</button>
            </div>
          </div>
          <button type="button" class="architecture-image-shell" onclick="openArchitectureImageModal()" title="Open architecture diagram">
            <img class="architecture-image" src="${ARCHITECTURE_IMAGE_PATH}" alt="Radiant Credit Business Feature Diagram">
          </button>
        </div>
      </div>

      <div class="architecture-summary-grid">
        <div class="card">
          <div class="card-body architecture-summary-card">
            <div class="kpi-label">Source Systems</div>
            <h3>Enterprise Inputs</h3>
            <p class="text-muted">ETRM or CTRM, market data, CRM, ratings, ERP, reference data, and early warning sources feed the shared credit data layer.</p>
          </div>
        </div>
        <div class="card">
          <div class="card-body architecture-summary-card">
            <div class="kpi-label">Shared Data Layer</div>
            <h3>Radiant Nexus</h3>
            <p class="text-muted">The architecture positions Radiant Nexus as the consolidation and standardization layer that distributes trusted data into credit workflows.</p>
          </div>
        </div>
        <div class="card">
          <div class="card-body architecture-summary-card">
            <div class="kpi-label">Business Outcomes</div>
            <h3>What The Business Gets</h3>
            <p class="text-muted">Safer deal approval, better portfolio visibility, stronger credit control, and faster user productivity.</p>
          </div>
        </div>
      </div>
    </div>
  `;
}

function renderArchitectureJumpCard(title, description, items) {
  return `
    <div class="card architecture-jump-card">
      <div class="card-body architecture-jump-card-body">
        <div class="architecture-jump-copy">
          <div class="kpi-label">${title}</div>
          <p class="text-muted">${description}</p>
        </div>
        <div class="architecture-jump-actions">
          ${items.map(item => `
            <button class="btn btn-secondary btn-sm architecture-jump-btn" onclick="navigateTo('${item.screen}')">${item.label}</button>
          `).join("")}
        </div>
      </div>
    </div>
  `;
}

function openArchitectureImageModal() {
  openModal(`
    <div class="architecture-modal">
      <div class="architecture-modal-head">
        <div>
          <div class="kpi-label">Architecture Diagram</div>
          <h3>Radiant Credit Business Feature Diagram</h3>
        </div>
        <button class="btn btn-secondary btn-sm" onclick="closeModal()">Close</button>
      </div>
      <img class="architecture-modal-image" src="${ARCHITECTURE_IMAGE_PATH}" alt="Radiant Credit Business Feature Diagram">
    </div>
  `);
}

window.openArchitectureImageModal = openArchitectureImageModal;
