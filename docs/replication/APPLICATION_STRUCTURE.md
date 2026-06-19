# MVT Application Structure For Sibling Builds

Date: 2026-06-17

## Goal

This document defines how the current product is assembled so a sibling module or sibling application can reproduce the same operational structure.

## Stack Pattern

The current product uses this structure:

- FastAPI application backend
- SQLAlchemy ORM and relational database
- static single-page frontend served by the backend
- vanilla JavaScript screen-loader architecture
- CSS token-driven shell and workspace styling
- optional background scheduler for refresh, sync, and monitoring jobs
- AI orchestration layer separated from deterministic calculators

## Top-Level Layout

Replicate this repository shape for a sibling product:

- `main.py`
  - FastAPI entrypoint, lifespan, middleware, router registration, static mounting, SPA catch-all
- `api/`
  - feature and platform endpoints
- `ai/`
  - adapters, context builder, agent runtime, copilot logic, observability helpers
- `calculators/`
  - deterministic domain logic and business calculations
- `database/`
  - DB connection, models, migrations, seed scripts
- `feeds/`
  - monitoring and polling logic
- `jobs/`
  - scheduled refresh and sync jobs
- `frontend/`
  - `index.html` and static SPA assets

Do not collapse AI, calculators, and feature APIs into one generic folder. The separation is part of the maintainable platform shape.

## Runtime Entry Flow

The live application flow is:

1. `main.py` creates the FastAPI app.
2. Lifespan initializes the database.
3. Startup migrations run when configured.
4. Seed data can load when configured.
5. default AI Studio data is ensured
6. background scheduler starts when enabled
7. API routers are attached
8. `/static` and `/help-docs` are mounted
9. `/` and the SPA catch-all serve `frontend/index.html`

Preserve this pattern for sibling apps:

- backend serves the SPA directly
- API and frontend share one deployment shape
- background jobs remain optional via environment flags

## Middleware And Platform Concerns

The current app includes:

- request logging middleware
- CORS middleware
- security headers for API responses
- rate limiting support
- health endpoints

A sibling build should preserve:

- request tracing
- health and DB health endpoints
- static asset caching
- secure defaults for non-streaming API responses

## Authentication Contract

Replicate the same auth posture:

- login form posts credentials to `/api/auth/login`
- backend validates against `users`
- backend returns JWT bearer token and user profile fields
- frontend stores token in memory and sends `Authorization: Bearer ...`
- frontend calls `/api/auth/me` to refresh the current-user profile
- logout is client-side token discard

### Login Response Shape

The current login payload includes:

- `access_token`
- `token_type`
- `user_id`
- `email`
- `full_name`
- `role`
- `seniority_level`
- `desk`
- `title`

Preserve role, seniority, desk, and title in the auth payload. They are part of the AI context contract, not just display data.

## Frontend Shell Structure

The shell is defined in `frontend/index.html` and populated by `frontend/static/js/app.js`.

Replicate these DOM zones:

- `#login-screen`
- `#app-shell`
- `#topbar`
- `#nav`
- `#main` or `#main-content`
- `#copilot-panel`
- `#copilot-backdrop`
- `#bottombar`
- `#copilot-fab`
- `#modal-overlay`
- `#toast-container`

Keep the shell persistent and swap business screens inside the main content region.

## Screen Loader Architecture

The current SPA does not use a frontend framework router. It uses a screen registry and lazy script loading.

### Shared Runtime State

The current shared state lives in `app.js` and should be preserved conceptually:

- `authToken`
- `currentUser`
- `currentScreen`
- `currentRecord`
- `lastUserAction`
- theme preference
- dashboard layout/config
- chat session state
- resource cache
- navigation abort controller

### Required Frontend Helpers

Preserve these runtime helpers and their responsibilities:

- `api(method, path, body, options)`
  - authenticated JSON API helper
- `streamAI(path, body, onChunk, onDone)`
  - SSE streaming helper
- `getAIContext()`
  - current screen, record, and action context
- `navigateTo(screen, params)`
  - screen activation, nav state, loading placeholder, and loader dispatch

### Screen Manifest Pattern

The live app maps screens to individual JS modules. Preserve the same pattern.

Current screen family:

- `dashboard`
- `counterparties`
- `counterparty-detail`
- `limits`
- `credit-notes`
- `pre-deal`
- `pre-deal-check`
- `manual-trades`
- `exposures`
- `breaches`
- `breach-detail`
- `ratings`
- `config`
- `market-data`
- `help`
- `architecture`
- `agent-registry`
- `ai-ops`
- `compliance`
- `admin`

The new product can rename business modules, but should preserve:

- one dashboard
- one master-data workspace
- one decision/check workflow
- one exception workflow
- one monitoring workspace
- one configuration workspace
- one AI observability workspace
- one help workspace

## Navigation Model

The current app uses grouped left-nav sections.

Current grouping:

- Credit
  - Dashboard
  - Counterparties
  - Limits
  - Credit Notes
  - Pre-Deal Check
  - Manual Trade Desk
- Risk
  - Exposures
  - Breaches
  - Ratings
- Tools
  - Config
  - Market Data
  - Help Center
  - Architecture
  - Agent Registry
  - AI Execution
  - Compliance
  - Admin

For a sibling app:

- keep the grouped-nav model
- keep a similar ratio of operational screens to platform/admin screens
- keep high-attention badges only where useful

## Module Map

These are the current major workspaces and their platform purpose:

- Dashboard
  - operational command center and briefing surface
- Counterparties
  - master record workspace
- Limits
  - approved capacity and headroom control
- Credit Notes
  - formal decision and approval package workflow
- Pre-Deal
  - pre-transaction decision gate
- Manual Trades
  - upstream manual activity that changes exposures
- Exposures
  - concentration and umbrella monitoring
- Breaches
  - exception triage and workflow
- Ratings
  - cross-portfolio ratings register and alerting
- Config
  - runtime config, reference data, delegation, AI settings, AI Studio
- Market Data
  - fallback and override data maintenance
- Help
  - in-app documentation workspace
- Agent Registry
  - AI feature discoverability
- AI Execution
  - AI observability and operational monitoring
- Compliance
  - control evidence and runtime governance

## Backend API Structure

A sibling product should keep business APIs, platform APIs, and AI APIs as separate modules.

### Current Endpoint Families

- `api/auth.py`
  - login, current user, logout
- `api/users.py`
  - user management
- `api/dashboard.py`
  - KPI, workspace, config, briefing, widgets
- `api/counterparties.py`
  - master data and detail flows
- `api/credit_limits.py`
  - limit register and actions
- `api/credit_notes.py`
  - decision package workflow
- `api/pre_deal_check.py`
  - transactional fit checking
- `api/manual_trades.py`
  - manual upstream activity capture
- `api/exposures.py`
  - concentration, detail, rollups
- `api/exceeds.py`
  - breaches and exception workflow
- `api/credit_ratings.py`
  - ratings register and alerts
- `api/market_data.py`
  - data point maintenance
- `api/configuration.py`
  - runtime config and public UI settings
- `api/reference_data.py`
  - reusable reference values
- `api/delegation.py`
  - approval/delegation rules
- `api/help.py`
  - help catalog access
- `api/chat.py`
  - streaming copilot endpoint
- `api/ai_assist.py`
  - task-specific AI actions and summaries
- `api/ai_settings.py`
  - providers, connectors, status, tests
- `api/ai_studio.py`
  - agent registry and user AI context
- `api/ai_observability.py`
  - AI logs, overview, compliance reporting

Do not hide platform operations inside one monolithic `settings` endpoint. The split is part of the reusable platform pattern.

## Data Model Pattern

Preserve the same class of data stores even when domain entities change.

### Identity And Personalization

- `users`
  - auth identity, roles, dashboard layout

### Domain Master Data

- domain master record table, analogous to `counterparties`
- grouping or hierarchy table, analogous to `counterparty_groups`
- documents/attachments table when needed

### Control Layer

- approved limits or caps, analogous to `credit_limits`
- temporary reservations, analogous to `limit_reservations`
- reallocations or capacity moves, analogous to `limit_reallocations`
- approval/delegation rules

### Monitoring Layer

- exposures or equivalent monitored facts
- exception/breach table
- ratings/health/quality table where applicable

### Platform Layer

- `app_config`
- `audit_logs`
- `chat_history`
- `ai_agent_definitions`
- `ai_user_context_profiles`
- `ai_agent_execution_logs`
- `external_connectors`

Preserve these platform tables even if business tables are renamed.

## Scheduled Jobs And Feeds

The live app treats jobs as first-class operational infrastructure.

Current job families:

- breach monitoring
- rating-alert refresh
- ETRM or upstream feed sync
- reservation expiry cleanup
- dashboard snapshot refresh
- application snapshot refresh
- periodic briefing or health-score refresh when enabled

Sibling apps should keep the same pattern:

- deterministic jobs update cached or monitored state
- scheduled jobs are environment-controlled
- AI is downstream of refreshed facts, not the source of facts

## UI Configuration Pattern

The current app exposes public UI settings from runtime config using `ui.*` keys.

Preserve this behavior:

- frontend can fetch unauthenticated public UI settings
- settings can alter theme mode, font family, sizes, line heights, and colors
- frontend applies the settings dynamically

This is important because the current product treats visual configuration as runtime behavior, not compile-time styling only.

## Screen Lifecycle Pattern

The current runtime does the following on navigation:

1. aborts any in-flight screen request
2. updates `currentScreen`, `currentRecord`, and `lastUserAction`
3. updates nav active state
4. renders a loading placeholder
5. lazy-loads the screen script if needed
6. calls the registered screen loader
7. updates copilot context
8. injects page help affordances

Preserve this lifecycle. It is part of what makes the app feel fast and cohesive without a heavy framework.

## Help And Copilot Shell Integration

The app shell is built so every screen can surface help and AI with minimal friction.

Preserve these behaviors:

- page-level help button injection
- bottom AI bar always visible after login
- one-click copilot opening from anywhere
- contextual suggested prompts based on screen

## Build Sequence

Implement sibling applications in this order:

1. auth and shell scaffolding
2. shared runtime state and helper functions
3. nav and screen-loader architecture
4. dashboard and one core operational screen
5. deterministic calculators and domain APIs
6. AI chat and context builder
7. AI settings and provider management
8. help center and shared help catalog
9. AI observability and compliance surfaces
10. jobs, caches, and refresh flows

## Acceptance Checklist

The structural replication is correct only if:

- the backend serves the SPA and APIs together
- auth, nav, theme, and AI state all live in shared runtime helpers
- screens are loaded by registry instead of being hardwired into one file
- deterministic business logic is separated from AI orchestration
- runtime configuration affects UI and AI behavior
- observability and help are embedded as first-class modules
