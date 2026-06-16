# Requirement Traceability Matrix

Date: 2026-06-12  
Project: MVT-Credit  
Purpose: map the requirement sources to what was actually developed, so delivery can be demonstrated clearly.

## 1. Source Documents Used

- Primary architectural requirement source: [Radiant_Credit_Module_Spec_Sheet.docx](</C:/Users/Praxb/Documents/Code/MVT Credit System/Radiant_Credit_Module_Spec_Sheet.docx>)
- Additional standalone/admin requirement source: [FromDuke.txt](</C:/Users/Praxb/Documents/Code/MVT Credit System/FromDuke.txt>)
- Delivery/test evidence: [PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md)
- Help/SQL follow-up evidence: [2026-06-12-help-center-sql-update.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/2026-06-12-help-center-sql-update.md)
- Organization umbrella feature evidence: [ORGANIZATION_UMBRELLA_EXPOSURE_SPEC.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/ORGANIZATION_UMBRELLA_EXPOSURE_SPEC.md)

## 2. Scope Interpretation

The Radiant spec document defines a larger multi-phase product plan across Phase 1 to Phase 4.

This delivery wave did **not** implement the full 19-module roadmap. It implemented:

- the Phase 1 standalone/admin-heavy modules needed when upstream feeds may be missing
- AI assistance where safe and useful
- the in-app Help Center, page help, and chatbot help grounding
- SQL Server wiring requested later in the thread
- organization umbrella tree view, drill-down, and Shell-style group exposure control requested later in the thread

Because of that, this matrix uses these statuses:

- `Delivered`
- `Delivered with scope notes`
- `Deferred / not in this wave`

## 3. Executive Coverage Summary

### Delivered or materially delivered in this wave

- M-01 Counterparty Master
- M-02 Credit Rating & Assessment
- M-03 Limit Structure Builder
- M-04 Authorization & Delegation Matrix
- M-05 Manual Trade & MTM Entry
- M-06 Market Data Maintenance
- M-08 Reference Data & Admin
- Help Center / page help / chatbot help grounding
- SQL Server configuration and startup support
- Organization umbrella exposure tree, drill-down, synthetic demo data, and manual-trade umbrella enforcement

### Present in the product and usable, but not the primary focus of this wave

- M-07 Excess Disposition Console

### Deferred from the larger Radiant roadmap

- M-09 through M-19

## 4. Requirement-to-Delivery Mapping

| Source requirement | What was requested | What was developed | Status | Evidence |
| --- | --- | --- | --- | --- |
| `FromDuke` Phase 1 item 1 and `Radiant` M-01 Counterparty Master | Counterparty master with legal entity capture, hierarchy, status, review cadence, ownership, attachments, bulk management | Counterparty list and detail workbench, create/edit, hierarchy endpoint, documents endpoint, audit endpoint, review action, bulk upsert, counterparty detail tabs | Delivered with scope notes | UI: [counterparties.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/counterparties.js), API: [counterparties.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/counterparties.py), Model: [models.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/models.py) |
| `Radiant` M-01 source requirements `CR-001` to `CR-007` | Base counterparty onboarding and maintenance footprint | Counterparty create/update, country/industry fields, status, parent linkage, review frequency, documents, audit, bulk load | Delivered with scope notes | [counterparties.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/counterparties.py), [counterparties.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/counterparties.js) |
| `FromDuke` Phase 1 item 2 and `Radiant` M-02 Credit Rating & Assessment | External ratings entry, history, scorecard input, internal assessment support, recovery rate capture | Ratings are managed from counterparty detail, ratings API supports create/history/bulk create, scorecard endpoints exist, recovery rate is stored on rating rows, alerts endpoint exists | Delivered with scope notes | UI: [counterparties.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/counterparties.js), API: [credit_ratings.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/credit_ratings.py), Model: [models.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/models.py), Help note: [10-ratings.json](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/help/articles/10-ratings.json) |
| `FromDuke` Phase 1 item 3 and `Radiant` M-03 Limit Structure Builder | Structured limits, parent-child linkage, reservations, reallocations, tenor controls, bulk maintenance | Credit limits workspace supports list/detail, create/edit, parent limit links, reservation, reallocation, scope fields, bulk upsert, delegation-aware validation during limit save | Delivered with scope notes | UI: [limits.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/limits.js), API: [credit_limits.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/credit_limits.py), Model: [models.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/models.py) |
| `FromDuke` Phase 1 item 4 and `Radiant` M-04 Authorization & Delegation Matrix | Approval matrix by seniority/rating/amount/tenor, 4-eyes rules, escalation logic, simulation | Delegation rule CRUD, 4-eyes fields, escalation fields, effective dates, simulator, deterministic resolution helper, config tab UI | Delivered | UI: [config.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/config.js), API: [delegation.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/delegation.py), Logic: [delegation.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/calculators/delegation.py), Model: [models.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/models.py) |
| `FromDuke` Phase 1 item 5 and `Radiant` M-05 Manual Trade & MTM Entry | Missing trade capture, hypothetical trades, MTM override, bulk entry, manual trade desk | Manual Trade Desk workspace, create/update, hypothetical flag, MTM source/override reason, bulk upsert, exposure sync, summary endpoint, AI review endpoint | Delivered | UI: [manual-trades.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/manual-trades.js), API: [manual_trades.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/manual_trades.py), Model: [models.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/models.py), Test log: [PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md) |
| `FromDuke` Phase 1 item 6 and `Radiant` M-06 Market Data Maintenance | Manual and bulk market data entry for FX, spot, rates, overrides, confidence/status fields | Market Data workspace, create/update, bulk upsert, validation, strike support, summary endpoint, override reason handling, AI summary endpoint | Delivered with scope notes | UI: [market-data.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/market-data.js), API: [market_data.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/market_data.py), Model: [models.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/models.py) |
| `FromDuke` Phase 1 item 7 and `Radiant` M-07 Excess Disposition Console | Capture breach cause, commentary, sign-off, escalation workflow | Breach inbox/detail screens, acknowledge/approve/reject/escalate flows, assignment, AI triage, breach stats and open-count endpoints | Delivered with scope notes | UI: [breaches.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/breaches.js), API: [exceeds.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/exceeds.py) |
| `FromDuke` Phase 1 item 8 and `Radiant` M-08 Reference Data & Admin | Foundational admin data, mappings, users/roles/configuration, bulk reference maintenance | Reference data CRUD and bulk upsert, config workspace tab, delegation admin in config, generic reference item model, safer duplicate validation | Delivered with scope notes | UI: [config.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/config.js), API: [reference_data.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/reference_data.py), Model: [models.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/models.py) |
| `FromDuke` cross-cutting requirement | Bulk upload plus validation on every major module | Bulk upload/import flows were added for counterparties, limits, ratings, reference data, manual trades, and market data with dry-run style validation patterns | Delivered | [counterparties.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/counterparties.js), [limits.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/limits.js), [manual-trades.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/manual-trades.js), [market-data.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/market-data.js), [credit_ratings.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/credit_ratings.py), [reference_data.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/reference_data.py) |
| `FromDuke` cross-cutting requirement | AI-assisted help on high-manual-effort surfaces | AI review/summarization endpoints for manual trades and market data, AI triage on breaches, page-aware Help Center prompts, chatbot grounded on local help catalog | Delivered | AI APIs: [ai_assist.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/ai_assist.py), Help integration: [help_catalog.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/ai/help_catalog.py), Help UI: [help.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/help.js) |
| `FromDuke` cross-cutting requirement | Audit trail and traceability | Counterparty audit endpoint exists, breach actions are explicit status transitions, write-audit-log infrastructure is present, delivery/test log captures the change history | Delivered with scope notes | API: [counterparties.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/counterparties.py), [audit.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/audit.py), Delivery log: [PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md) |
| User follow-up request in this thread | In-app Help Center with grouped navigation, right-side details, local docs, page help, chatbot awareness, action prompts | Local-file-backed Help Center, two-panel layout, local catalog, page help button, chatbot grounding from the same help source, agent prompt buttons, action examples, independent panel scrolling | Delivered | UI: [help.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/help.js), Styles: [main.css](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/css/main.css), Data: [catalog.json](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/help/catalog.json), Loader: [help_catalog.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/ai/help_catalog.py), Static mount: [main.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/main.py) |
| User follow-up request in this thread | SQL Server support using provided connection string | SQL Server connection configuration, safer startup seeding behavior, ORM compatibility fixes for MSSQL indexed/unique strings, successful schema/migration validation | Delivered | Config/runtime notes: [2026-06-12-help-center-sql-update.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/2026-06-12-help-center-sql-update.md), Models: [models.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/models.py), Runtime entry: [main.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/main.py) |
| User follow-up request in this thread | One organization such as Shell can have multiple legal entities under one global credit umbrella; users need a tree view, drill-down, synthetic demo data, and cap control so the whole group does not exceed 1B | Added organization umbrella tree and drill-down on the `Exposures` screen, recursive group roll-up calculations, Shell demo seed data, group-level headroom/utilization display, and manual-trade enforcement that blocks trades which would push the organization above its umbrella cap | Delivered with scope notes | Spec: [ORGANIZATION_UMBRELLA_EXPOSURE_SPEC.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/ORGANIZATION_UMBRELLA_EXPOSURE_SPEC.md), Calc: [exposure.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/calculators/exposure.py), API: [exposures.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/exposures.py), Enforcement: [manual_trades.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/manual_trades.py), UI: [exposures.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/exposures.js) |

## 5. Scope Notes And Honest Gaps

These are important if this document is used for formal walkthroughs.

### M-01 Counterparty Master

Delivered:

- core counterparty maintenance
- hierarchy linkage
- documents endpoint
- audit and review support

Not fully evidenced as delivered:

- drag-and-drop hierarchy editor
- full attachment UX depth expected by a document vault
- explicit dual-approval workflow for sanctioned or DNDB status changes

### M-02 Credit Rating & Assessment

Delivered:

- ratings capture
- history
- bulk create
- scorecard endpoints

Not fully evidenced as delivered:

- standalone dedicated ratings workspace
- rich rating timeline/chart UI
- full analyst-to-committee approval workflow

### M-03 Limit Structure Builder

Delivered:

- limits CRUD
- parent-child relationships
- reservations
- reallocations
- scope fields

Not fully evidenced as delivered:

- visual drag-and-drop hierarchy editor
- full graphical hierarchy editing experience described in the Radiant spec

### M-06 Market Data Maintenance

Delivered:

- point-in-time manual market data maintenance
- bulk upsert
- override handling

Deferred:

- advanced forward curve and vol surface capabilities described as later-phase depth in the Radiant roadmap

### M-07 Excess Disposition Console

Delivered and usable:

- breach inbox
- actions and routing
- AI triage

Not fully evidenced as delivered:

- full cause taxonomy/comment-thread/sign-off richness exactly as described in the Radiant spec

### M-08 Reference Data & Admin

Delivered:

- generic reference data management
- delegation admin

Not fully evidenced as delivered:

- complete admin coverage for all reference subdomains named in the spec, such as full holiday calendar UX, email template editor, and a full user/role administration workbench

### Organization umbrella exposure control

Delivered:

- group tree visualization inside `Exposures`
- recursive roll-up of parent and child legal entities
- umbrella cap, headroom, and utilization display
- synthetic Shell demo data
- manual-trade blocking when projected group exposure would breach the umbrella cap

Not yet fully evidenced as delivered:

- enforcement on every possible upstream exposure ingestion path
- dedicated organization breach workflow separate from manual-trade rejection

## 6. Deferred Modules From The Larger Radiant Spec

The following modules appear in the Radiant architecture document but were not part of the implemented wave:

- M-09 Legal Agreement Module
- M-10 Letters of Credit Module
- M-11 Guarantees Module
- M-12 Cash & Securities Collateral
- M-13 Receivables & Settlement
- M-14 Watchlist & Review Manager
- M-15 Margin Call Console
- M-16 Forward Curves & Vol Surfaces
- M-17 Advanced Collateral Operations
- M-18 Specialty Instruments
- M-19 KPI & SLA Configuration

Status for these rows:

- `Deferred / not in this wave`

## 7. How To Demonstrate That Requested Scope Was Developed

Use this 5-part proof package.

### 1. Start with the source requirement

Show:

- [Radiant_Credit_Module_Spec_Sheet.docx](</C:/Users/Praxb/Documents/Code/MVT Credit System/Radiant_Credit_Module_Spec_Sheet.docx>)
- [FromDuke.txt](</C:/Users/Praxb/Documents/Code/MVT Credit System/FromDuke.txt>)

### 2. Show the matching screen or API

Suggested demo order:

1. Counterparties
2. Ratings in Counterparty Detail
3. Limits
4. Config > Delegation Matrix
5. Manual Trade Desk
6. Market Data
7. Breaches
8. Config > Reference Data
9. Help Center
10. Organization umbrella exposure

### 3. Show code evidence

For each item, point to:

- frontend screen file
- backend route file
- data model

This makes the proof stronger than a UI-only demo.

### 4. Show validation and testing

Use:

- [PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md)
- [2026-06-12-help-center-sql-update.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/2026-06-12-help-center-sql-update.md)
- [ORGANIZATION_UMBRELLA_EXPOSURE_SPEC.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/ORGANIZATION_UMBRELLA_EXPOSURE_SPEC.md)

### 5. Be explicit about deferred items

Do not claim the entire 19-module roadmap is complete.

The honest statement is:

- the standalone Phase 1 admin/manual-entry wave was delivered
- Help Center, SQL follow-up, and organization umbrella demo control were delivered
- later-phase Radiant modules remain future scope

## 8. Recommended Sign-Off Statement

Use this wording if you want a concise delivery statement:

`The delivered MVT-Credit build satisfies the requested standalone Phase 1 operating model described in FromDuke and materially implements the corresponding Radiant Phase 1 modules for counterparties, ratings, limits, delegation, manual trades, market data, excess handling, and reference/admin support, with additional delivery of the in-app Help Center, SQL Server support, and an organization umbrella exposure demo control for group-level credit visibility and manual-trade enforcement. Later-phase Radiant modules remain deferred and are not represented as complete in this delivery.`
