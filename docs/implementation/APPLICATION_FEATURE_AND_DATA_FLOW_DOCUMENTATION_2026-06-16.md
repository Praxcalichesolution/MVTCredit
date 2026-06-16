# MVT Credit Application Feature And Data Flow Documentation

Date: 2026-06-16

## 1. Scope And Method

This document was produced from:

- code analysis of the FastAPI backend, frontend JavaScript modules, database models, calculators, scheduled jobs, and seed data
- a live Playwright-backed application walkthrough in the browser after login
- authenticated API inspection to confirm response structures and seeded demo data

Live browser coverage included:

- Login
- Dashboard
- Counterparties
- Pre-Deal Check
- Manual Trade Desk
- Market Data
- Help Center
- Agent Registry
- AI Execution
- Compliance

Some browser runs kept a few screens in intermediate loading states during exploration. Those screens were still documented from the actual frontend and backend code:

- Exposures
- Breaches
- Ratings
- Configuration

## 2. What This Application Is

MVT Credit is a credit risk operations application for managing:

- counterparty master data
- credit limits and headroom
- pre-deal credit checks
- manual trade capture and MTM overrides
- exposure aggregation and organization umbrella rollups
- credit breaches and workflow triage
- ratings management
- market data maintenance
- configuration, reference data, and delegation rules
- AI-assisted summaries, triage, and governance

Technically, it is a single-page frontend served by a FastAPI backend with a relational database and a set of calculators/jobs that maintain exposures, used limits, breach records, caches, and AI observability evidence.

## 3. High-Level Architecture

### 3.1 Frontend

Main UI shell:

- `frontend/index.html`
- `frontend/static/js/app.js`

Major screen modules:

- `frontend/static/js/dashboard.js`
- `frontend/static/js/counterparties.js`
- `frontend/static/js/limits.js`
- `frontend/static/js/pre-deal.js`
- `frontend/static/js/manual-trades.js`
- `frontend/static/js/exposures.js`
- `frontend/static/js/breaches.js`
- `frontend/static/js/ratings.js`
- `frontend/static/js/config.js`
- `frontend/static/js/market-data.js`
- `frontend/static/js/help.js`
- `frontend/static/js/ai-ops.js`

### 3.2 Backend APIs

Key API modules:

- `api/auth.py`
- `api/dashboard.py`
- `api/counterparties.py`
- `api/credit_limits.py`
- `api/pre_deal_check.py`
- `api/manual_trades.py`
- `api/exposures.py`
- `api/exceeds.py`
- `api/credit_ratings.py`
- `api/market_data.py`
- `api/configuration.py`
- `api/reference_data.py`
- `api/delegation.py`
- `api/ai_assist.py`
- `api/ai_settings.py`
- `api/ai_studio.py`
- `api/ai_observability.py`
- `api/help.py`
- `api/chat.py`

### 3.3 Database Layer

Main model file:

- `database/models.py`

Primary business tables:

- `users`
- `counterparty_groups`
- `counterparties`
- `counterparty_documents`
- `credit_limits`
- `limit_reservations`
- `limit_reallocations`
- `credit_ratings`
- `exposures`
- `excesses`
- `manual_trades`
- `market_data_points`
- `reference_data_items`
- `delegation_rules`
- `app_config`
- `audit_logs`
- `chat_history`
- `ai_agent_definitions`
- `ai_user_context_profiles`
- `ai_agent_execution_logs`
- `external_connectors`

### 3.4 Calculators And Jobs

Core processing modules:

- `calculators/pre_deal.py`
- `calculators/exposure.py`
- `calculators/breach_detector.py`
- `calculators/delegation.py`
- `calculators/credit_health_score.py`

Background and snapshot jobs:

- `jobs/dashboard_snapshot_refresh.py`
- `jobs/application_snapshot_refresh.py`
- `jobs/etrm_feed_sync.py`
- `jobs/reservation_expiry.py`
- `feeds/breach_monitor.py`

## 4. Core Data Model By Business Purpose

### 4.1 Master Data

- `counterparties`: legal entities, status, credit-cleared flag, countries, ownership, hierarchy, review dates, health score
- `counterparty_groups`: umbrella/group structures for rollup exposure views
- `users`: authenticated users, roles, personal dashboard layout
- `reference_data_items`: reusable code lists and business reference values

### 4.2 Credit Control Data

- `credit_limits`: approved facilities, status, amount, tenor controls, scope, used amount
- `limit_reservations`: temporary holds against a limit
- `limit_reallocations`: movements of capacity across lines
- `delegation_rules`: approval authority matrix

### 4.3 Risk And Trading Data

- `manual_trades`: manually captured deals and hypothetical scenarios
- `exposures`: exposure rows by source/counterparty/tenor that feed concentration and headroom calculations
- `credit_ratings`: external/internal ratings and watch statuses
- `excesses`: breach records and workflow state
- `market_data_points`: price, curve, FX, vol, or rate points

### 4.4 Platform And Governance Data

- `app_config`: thresholds, workspace settings, dashboard caches, AI defaults
- `audit_logs`: who changed what and when
- `chat_history`: copilot interactions
- `ai_agent_definitions`: agent catalog and prompts
- `ai_user_context_profiles`: persistent user context for AI behavior
- `ai_agent_execution_logs`: AI execution telemetry and auditability
- `external_connectors`: AI provider connector settings and status

## 5. Screen-By-Screen Documentation

## 5.1 Login

### What this screen is for

Authenticate the user and establish role-based access to the application.

### Main behavior

- user enters email and password
- frontend calls `/api/auth/login`
- token is stored and attached to subsequent API requests
- user profile can be fetched from `/api/auth/me`

### Data origin

- `users`
- JWT token generated by `api/auth.py`

### Add/upload capability

- No self-service user creation was observed on the login screen

### Where the data is used

- authorization on every protected screen
- personalization such as dashboard layout and AI/user context

## 5.2 Dashboard

### What this screen is for

The dashboard is the operational command center. It gives a credit officer a consolidated portfolio view across exposures, reviews, breaches, utilization, ratings, and limit expiries.

### Main widgets and sections

- KPI strip and hero cards
- Morning Brief
- Priority Actions
- Watchlist
- Open Breaches
- Review Calendar
- Expiring Limits
- Reservation Expiries
- Rating Alerts
- Utilisation Heatmap
- Top Limit Utilisation
- Breach Mix
- Breach Trend
- Credit Health Mix
- Country Exposure
- Top Net Exposures
- Tenor Exposure

### Key KPI fields seen in the live app

- Total Exposure
- Avg Utilisation
- Breaches
- Pending Checks

### Data source

Frontend endpoints:

- `/api/dashboard/workspace`
- `/api/dashboard/kpis`
- `/api/dashboard/heatmap`
- `/api/dashboard/config`
- `/api/dashboard/morning-brief`
- optional cached AI brief via `/api/ai-assist/morning-brief`

Backend source tables:

- `counterparties`
- `credit_limits`
- `exposures`
- `excesses`
- `limit_reservations`
- `credit_ratings`
- `chat_history`
- `app_config`
- `users.dashboard_layout`

### Can users add data or upload data here

- No direct business data upload
- Yes, users can change dashboard layout and save personalization
- Yes, users can trigger showcase/demo seed actions

### Where dashboard data is used

- day-to-day monitoring and prioritization
- drill-through into counterparties, breaches, limits, and exposures
- morning brief summaries
- cached workspace snapshots stored in `app_config`

## 5.3 Counterparties

### What this screen is for

Counterparties is the master data and review workspace for legal entities. It is the foundation for limits, exposures, ratings, pre-deal decisions, breaches, and manual trades.

### Main list columns

- Name
- Country
- Status
- Cleared
- Health
- Avg Util
- Breaches
- Review Due
- AI

### Detail workspace sections

- Overview
- Limits
- Ratings
- Exposure
- Breaches
- Documents
- Audit

### Detail fields and tables

Overview includes:

- legal name / short name
- status
- credit-cleared flag
- domicile/risk/PPOB countries
- industry
- relationship owner
- group / parent hierarchy
- ISDA and netting details
- last review date
- next review date
- review frequency

Limits tab columns:

- Type
- Kind
- Scope
- Currency
- Limit
- Used
- Utilisation
- Status

Ratings tab columns:

- Type
- Agency
- Rating
- Date
- Watch
- Current

Exposure tab summary fields:

- Gross MTM
- Net MTM
- Total Gross Exposure
- Total Net Exposure
- Netting
- Headroom

Exposure bucket table columns:

- Bucket
- Gross MTM
- Net MTM
- Open Limit
- Utilisation

Breaches tab columns:

- Type
- Amount
- Status
- Trade Ref
- When
- Assigned To

Documents tab columns:

- Filename
- Type
- Size
- Uploaded
- Download

Audit tab columns:

- Action
- Changed By
- When
- Changes

### Actions available

- `AI Priority Queue`
- `Upload Bulk Load`
- `+ New Counterparty`
- open detail
- add rating from detail
- upload supporting documents
- process a review
- generate AI counterparty brief

### Data source

Frontend/API calls:

- `/api/counterparties/`
- `/api/counterparties/{id}`
- `/api/counterparties/{id}/hierarchy`
- `/api/counterparties/{id}/documents`
- `/api/counterparties/{id}/audit`
- `/api/counterparties/{id}/review`
- `/api/limits/by-counterparty/{id}`
- `/api/ratings/counterparty/{id}`
- `/api/exposures/counterparty/{id}`
- `/api/exceeds/?counterparty_id={id}`

Backend source tables:

- `counterparties`
- `counterparty_groups`
- `users`
- `credit_limits`
- `credit_ratings`
- `exposures`
- `excesses`
- `counterparty_documents`
- `audit_logs`

### Can users add data or upload data here

- Yes, create a new counterparty
- Yes, bulk upload via `/api/counterparties/bulk-upsert`
- Yes, upload documents via `/api/counterparties/{id}/documents`
- Yes, process credit review updates

### Where this data is used

- Pre-Deal Check counterparty selection
- Limits and headroom calculations
- Ratings register and alerts
- Exposure aggregation and concentration views
- Breach views and workflow
- Manual trade capture
- AI summary context

## 5.4 Limits

### What this screen is for

The Limits screen manages facilities, used amounts, tenor constraints, reservations, and reallocations. It is the main control surface for approved credit capacity.

### Main grid columns

- Counterparty
- Type
- Kind
- Scope
- Currency
- Limit
- Used
- Available
- Utilisation
- Status
- Valid To
- AI
- View

### Workbench and detail sections

Headroom/workbench columns:

- Line
- Status
- Limit
- Used
- Headroom
- Utilisation

Detail content includes:

- internal entity
- portfolio
- product
- product group
- country
- valid-from / valid-to
- max tenor buy
- max tenor sell
- max maturity date
- ratchet active
- covenants
- reservations
- reallocations

### Actions available

- create new limit
- bulk upload
- AI recommendation
- reserve limit headroom
- reallocate limit
- view/edit line

### Data source

Frontend/API calls:

- `/api/limits/`
- `/api/limits/{id}`
- `/api/limits/by-counterparty/{id}`
- exposure headroom support from `/api/exposures/counterparty/{id}?include_limit_headroom=true`

Backend source tables:

- `credit_limits`
- `limit_reservations`
- `limit_reallocations`
- `counterparties`
- `exposures`

### Can users add data or upload data here

- Yes, create a new limit
- Yes, bulk upload via `/api/limits/bulk-upsert`
- Yes, reserve used capacity
- Yes, reallocate capacity

### Important business logic

- create/update/bulk flows evaluate approval delegation
- used amounts are recalculated downstream when exposure-driving trades change
- umbrella/group utilization is also updated from downstream exposure sync logic

### Where this data is used

- Pre-Deal Check approval logic
- exposure headroom calculations
- breach detection
- dashboard KPI and expiry widgets
- organization umbrella monitoring

## 5.5 Pre-Deal Check

### What this screen is for

This screen performs a go/no-go credit check before a trade is booked. It is an advisory control that validates a proposed trade against current counterparty status, limits, headroom, and tenor rules.

### Input fields

- Counterparty
- Product
- Trade Type
- Direction
- Currency
- Notional Amount
- Maturity Date
- Portfolio
- Internal Entity
- Upfront Collateral

### Results table columns

- Limit ID
- Type
- Kind
- Headroom
- Util %
- Outcome

### Typical outcomes checked by the calculator

- credit-cleared status
- counterparty status active/inactive
- applicable line existence
- closed line restrictions
- product/scope match
- maturity beyond allowed tenor or date
- hard headroom breach
- soft warning conditions

### Data source

Frontend/API calls:

- `/api/counterparties/`
- `/api/pre-deal/check`
- `/api/pre-deal/headroom/{counterparty_id}`
- `/api/pre-deal/alternatives`

Backend source tables and calculators:

- `counterparties`
- `credit_limits`
- `limit_reservations`
- `exposures`
- `calculators/pre_deal.py`

### Can users add data or upload data here

- No direct data creation
- No upload workflow on this screen

### Where this data is used

- immediate credit decision support before trading
- escalation or alternative structure discussion
- audit trail of pre-deal checks

## 5.6 Manual Trade Desk

### What this screen is for

Manual Trade Desk captures manually entered trades and hypothetical scenarios, supports MTM overrides, and is one of the most important upstream sources for exposure and used-limit updates.

### Summary cards

- Active Trades
- Hypothetical
- Overrides
- Active MTM

### Main grid columns

- Ref
- Counterparty
- Product
- Type
- Direction
- Delivery End
- MTM
- Source
- Scenario
- Status
- actions

### Create/edit form fields

- External Trade Ref
- Counterparty
- Internal Entity
- Trade Type
- Product
- Direction
- Notional Volume
- Volume Unit
- Trade Date
- Delivery Start
- Delivery End
- Price Type
- Fixed Price
- Trade Currency
- Current MTM
- MTM Source
- Override Reason
- Status
- Hypothetical only

### Actions available

- `AI Review`
- `Preview AI Review`
- `Bulk Upload`
- `+ New Manual Trade`
- edit trade

### Data source

Frontend/API calls:

- `/api/manual-trades/summary`
- `/api/manual-trades/`
- `/api/manual-trades/{id}`
- `/api/manual-trades/bulk-upsert`
- `/api/ai-assist/manual-trade-review`

Backend source tables:

- `manual_trades`
- `counterparties`
- `exposures`
- `credit_limits`
- `audit_logs`

### Can users add data or upload data here

- Yes, create a manual trade
- Yes, edit a manual trade
- Yes, bulk upload manual trades

Expected upload columns from the UI:

- `external_trade_ref`
- `counterparty_id`
- `internal_entity`
- `trade_type`
- `product`
- `direction`
- `notional_volume`
- `volume_unit`
- `trade_date`
- `delivery_start`
- `delivery_end`
- `price_type`
- `fixed_price`
- `trade_currency`
- `current_mtm`
- `mtm_source`
- `hypothetical_flag`
- `status`

### Critical downstream usage

On create/update/bulk-upsert, backend logic synchronizes the trade into exposure and limit consumption:

- manual trade creates or updates exposure rows
- exposure rows are stored in `exposures`
- impacted counterparty exposure totals change
- matching credit limit `used_amount` is recalculated
- group umbrella used amount is synchronized where applicable
- hard umbrella limit checks can block the trade
- audit logs are written for traceability

This flow is central to the application data flow diagram.

## 5.7 Exposures

### What this screen is for

The Exposures workspace shows concentration and aggregation across counterparties, countries, and corporate groups. It is the main analytical screen for understanding risk build-up and umbrella usage.

### Main tabs

- Command Center
- Concentration
- Organization
- Counterparties

### Main tables and columns

Top net exposures / priority table:

- Counterparty
- Gross MTM
- Net MTM
- Total Gross
- Total Net
- Share of Net

Organization children table:

- Name
- Rolled-up Net
- Own Net
- Cap
- Utilisation
- Open

Selected node limit lines table:

- Type
- Kind
- Amount
- Used
- Status

Counterparty detail tenor table:

- Bucket
- Gross MTM
- Net MTM
- Limit
- Utilisation

Counterparty detail headroom table:

- Type
- Status
- Limit
- Used
- Headroom
- Utilisation

### Data source

Frontend/API calls:

- `/api/exposures/`
- `/api/exposures/real-time-overview`
- `/api/exposures/organization-tree`
- `/api/exposures/organization-view`
- `/api/exposures/country/{country}`
- `/api/exposures/counterparty/{id}`
- `/api/exposures/refresh-cache`
- `/api/exposures/update`
- `/api/exposures/organization-demo-seed`

Backend source tables and logic:

- `exposures`
- `counterparties`
- `counterparty_groups`
- `credit_limits`
- `calculators/exposure.py`

### Can users add data or upload data here

- No direct user-entered exposure grid add flow was observed in the UI
- Exposure updates are system-fed through APIs and upstream workflows
- Demo seed exists for organization showcase data

### Where this data is used

- dashboard country exposure, top exposure, and heatmap widgets
- organization umbrella risk analysis
- limit headroom and utilization views
- manual trade umbrella enforcement
- compliance evidence on data provenance

## 5.8 Breaches

### What this screen is for

Breaches is the exception management screen for exposure excesses, line closures, no-line situations, and tenor problems.

### Main list columns

- ID
- Counterparty
- Type
- Amount
- Status
- Detected
- Assigned To
- AI Triage
- action

### Detail fields

- Type
- Status
- Excess Amount
- Counterparty
- Trade Ref
- Detected At
- Assigned To
- Resolved At
- AI Triage Note
- Notes

### Actions available

- `Triage All`
- row-level AI triage
- acknowledge
- approve
- reject
- escalate

### Data source

Frontend/API calls:

- `/api/exceeds/`
- `/api/exceeds/{id}`
- `/api/ai-assist/breach-triage/{id}`

Backend source tables and logic:

- `excesses`
- `counterparties`
- `credit_limits`
- `users`
- `calculators/breach_detector.py`

### Where breach data comes from

- demo seed data
- periodic breach detection jobs/monitors
- rules that compare exposures and limit state

Observed breach categories in logic include:

- `ClosedLine`
- `LimitBreached`
- `NoLine`
- `TenorExceeded`

### Can users add data or upload data here

- No manual create or upload workflow was observed
- users manage workflow state rather than creating breach records directly

### Where this data is used

- dashboard breach counts and breach widgets
- counterparty detail breach tab
- AI triage flows
- operational resolution workflow
- auditability of exception handling

## 5.9 Ratings

### What this screen is for

Ratings is the cross-counterparty credit rating register and alert queue. It highlights deteriorations, watch statuses, and review triggers.

### Main register columns

- Counterparty
- Type
- Agency
- Rating
- Date
- Watch
- State
- Open

### Main workspace behavior

- attention queue for items needing review
- rating register with filters
- add rating modal

### Add rating form fields

- Counterparty
- Type
- Agency
- Rating
- Date
- Watch Status

### Data source

Frontend/API calls:

- `/api/ratings/?limit=500`
- `/api/ratings/alerts`
- `/api/ratings/counterparty/{id}`
- `/api/counterparties/?limit=500&include_limit_summary=false`

Backend source tables:

- `credit_ratings`
- `counterparties`

### Can users add data or upload data here

- Yes, add a rating from the Ratings workspace
- Yes, add a rating from counterparty detail
- No bulk upload UI was clearly surfaced on this screen

### Where this data is used

- counterparty detail Ratings tab
- dashboard Rating Alerts widget
- credit review posture
- AI summaries and recommendations

## 5.10 Configuration

### What this screen is for

Configuration is the administrative control center for thresholds, delegation, reference data, AI runtime, workspace settings, and alerting.

### Main tabs

- Risk Thresholds
- Delegation Matrix
- Reference Data
- AI Control Center
- AI Studio
- Workspace
- Alerts

### Key fields and tables

Risk Thresholds:

- Warn threshold (%)
- Breach threshold (%)
- Base currency
- risk color and display settings

Delegation Matrix columns:

- Seniority
- Rating Range
- Limit Types
- Max Amount
- Max Tenor
- 4-Eyes
- Escalation
- Status

Reference Data table columns:

- Type
- Code
- Name
- Status
- Attributes
- Edit

AI Studio agent fields include:

- Agent name
- Category
- Description
- Model override
- Temperature
- Max tokens
- Allowed screens
- Allowed roles
- System prompt
- Task prompt template
- Output instructions

Workspace section includes:

- dashboard mode
- font family and typography settings
- theme and color configuration
- text sizing and display preferences

Alerts section includes:

- SMTP host
- SMTP port
- sender/from
- recipient lists
- breach email and auto-triage style flags

### Data source

Frontend/API calls:

- `/api/configuration/`
- `/api/configuration/ui-settings`
- `/api/configuration/{key}`
- `/api/configuration/bulk-update`
- `/api/delegation/`
- `/api/delegation/simulate`
- `/api/reference-data/types`
- `/api/reference-data/items`
- `/api/reference-data/bulk-upsert`
- `/api/ai-settings/provider`
- `/api/ai-settings/connectors`
- `/api/ai-settings/status`
- `/api/ai-studio/...`

Backend source tables:

- `app_config`
- `delegation_rules`
- `reference_data_items`
- `external_connectors`
- `ai_agent_definitions`
- `ai_user_context_profiles`

### Can users add data or upload data here

- Yes, add/update delegation rules
- Yes, add/update reference data items
- Yes, bulk upload reference data
- Yes, save AI provider connector settings
- Yes, maintain agent definitions and AI user context
- Yes, modify workspace and alert configuration

### Where this data is used

- limits approval and delegation checks
- pre-deal and review workflows
- UI appearance and dashboard mode
- AI provider selection and model behavior
- notification routing
- reference values across forms and screens

## 5.11 Market Data

### What this screen is for

Market Data maintains manually entered or overridden pricing points used for risk context, valuation support, and AI summaries.

### Summary cards

- Points
- Stale
- Overrides
- Latest As Of

### Main grid columns

- Type
- Instrument
- As Of
- Tenor
- Strike
- Value
- Currency
- Source
- Status
- Confidence
- Edit

### Create/edit form fields

- Type
- Instrument Key
- As Of
- Tenor
- Strike
- Value
- Currency
- Unit
- Source
- Source Reference
- Override Reason
- Status
- Confidence

### Actions available

- `AI Summary`
- `Bulk Upload`
- `+ New Point`
- edit point

### Data source

Frontend/API calls:

- `/api/market-data/summary`
- `/api/market-data/`
- `/api/market-data/{id}`
- `/api/market-data/bulk-upsert`
- `/api/ai-assist/market-data-summary`

Backend source table:

- `market_data_points`

### Can users add data or upload data here

- Yes, create a point
- Yes, edit a point
- Yes, bulk upload market data

Expected upload columns from the UI:

- `price_type`
- `instrument_key`
- `as_of_datetime`
- `tenor_label`
- `strike`
- `value`
- `quote_currency`
- `unit`
- `source`
- `source_reference`
- `override_reason`
- `status`
- `confidence_flag`

### Where this data is used

- valuation support and MTM context
- AI summaries and commentary
- operational fallback when feed data is unavailable or overridden

## 5.12 Help Center

### What this screen is for

Help Center is in-app documentation and onboarding. It teaches users what each screen does and lets them jump directly to relevant pages.

### Main actions

- Ask Agent
- Search
- Show All
- Open Screen
- Page Help

### Data source

Frontend loads local documentation:

- `/help-docs/catalog.json`

Backend help endpoints also expose:

- `/api/help/catalog`
- `/api/help/search`
- `/api/help/article/{id}`

Content source on disk:

- `docs/help/catalog.json`
- `docs/help/articles/*.json`

### Can users add data or upload data here

- No end-user content authoring flow was observed in the UI
- content is maintained in local JSON files by developers or admins

### Where this data is used

- user onboarding
- contextual help
- AI/copilot references

## 5.13 Agent Registry

### What this screen is for

Agent Registry catalogs available AI agents and shows what business workflow each one supports.

### Observed agent cards

- Breach Resolution Agent
- Daily Briefing Agent
- Chat Copilot Agent
- Counterparty Analyst Agent
- Exposure Narrative Agent
- Limit Recommendation Agent
- Risk Scan Agent

### Data source

- `/api/ai-observability/overview`
- agent definitions from `ai_agent_definitions`

### Can users add data or upload data here

- not directly from this screen
- agent definitions are maintained from Configuration -> AI Studio

### Where this data is used

- AI feature discoverability
- governance and monitoring context

## 5.14 AI Execution

### What this screen is for

AI Execution is the operational monitoring view for AI runs across the application.

### Main filters

- Search
- Agent
- Execution mode
- Provider
- Screen
- Sort by

### Main behavior

- execution stream
- detail drill-down
- provider/mode/screen filtering
- observability metrics

### Data source

- `/api/ai-observability/overview`
- `/api/ai-observability/logs`
- `ai_agent_execution_logs`

### Can users add data or upload data here

- No direct data entry
- records are generated by AI-enabled workflows

### Where this data is used

- AI operations support
- failure analysis
- governance and compliance evidence

## 5.15 Compliance

### What this screen is for

Compliance is the control-evidence view for AI and portfolio data governance.

### Main sections seen in the UI

- Control Posture
- Runtime Declaration
- AI Connectors
- Portfolio Data Sources
- Recent Human Audit Events
- Recent AI Audit Events

### Data source

- `/api/ai-observability/compliance`
- `external_connectors`
- `audit_logs`
- `ai_agent_execution_logs`
- `exposures`
- configuration/runtime metadata

### Can users add data or upload data here

- No direct create/upload workflow on this screen
- it is a reporting and evidence surface

### Where this data is used

- model governance
- audit response
- evidence for control reviews

## 6. Cross-Screen Data Flows

## 6.1 Counterparty Master Data Flow

1. user creates or updates a counterparty
2. data is stored in `counterparties`
3. optional documents are stored in `counterparty_documents`
4. review activity writes `audit_logs`
5. counterparty attributes drive:
   - limit ownership and matching
   - pre-deal eligibility
   - exposure aggregation
   - ratings association
   - breach reporting
   - dashboard review and watchlist widgets

## 6.2 Limit Management Flow

1. user creates or updates a limit
2. delegation checks run before approval or update
3. approved line is stored in `credit_limits`
4. reservations and reallocations change available headroom
5. limit data is consumed by:
   - Pre-Deal Check
   - Exposures headroom views
   - Dashboard utilization widgets
   - breach detection

## 6.3 Manual Trade To Exposure To Limit Flow

This is the most important operational data path in the application.

1. user creates, edits, or bulk uploads a manual trade
2. trade is stored in `manual_trades`
3. backend sync logic writes or updates associated `exposures` rows
4. counterparty gross/net exposure totals change
5. matching `credit_limits.used_amount` values are recalculated
6. group umbrella usage is recalculated when the counterparty belongs to a group
7. headroom, utilization, dashboard KPIs, and exposure views update
8. breach detection can subsequently create exception records if thresholds are exceeded
9. audit logs are written

## 6.4 Exposure Aggregation And Organization Rollup Flow

1. exposures are created from upstream processes such as manual trades or explicit exposure update feeds
2. exposure aggregation logic groups rows by counterparty, country, tenor, and organization hierarchy
3. organization tree payload is generated with own and rolled-up exposure
4. umbrella cap and headroom are computed from `credit_limits`
5. outputs feed:
   - Exposures screen
   - Dashboard widgets
   - Compliance data source reporting
   - AI exposure narrative workflows

## 6.5 Breach Detection Flow

1. breach monitor / scheduled detection reads:
   - `credit_limits`
   - `exposures`
   - counterparty state
2. detector checks for limit, tenor, or line-control failures
3. exceptions are written to `excesses`
4. Breaches screen displays and manages workflow state
5. dashboard breach metrics and feeds update
6. AI triage can summarize next actions

## 6.6 Ratings Flow

1. user creates a rating entry
2. rating is stored in `credit_ratings`
3. rating register and alert queue update
4. counterparty detail ratings tab updates
5. dashboard rating alerts may change
6. AI summaries and credit review posture use the rating context

## 6.7 Market Data Flow

1. user creates or bulk uploads market data points
2. points are stored in `market_data_points`
3. summary cards and grid update
4. AI market-data summary uses the current point set
5. manual or override sources provide operational fallback for pricing context

## 6.8 Configuration And AI Runtime Flow

1. admin updates configuration, reference data, delegation, AI connectors, or AI agent definitions
2. values are stored in:
   - `app_config`
   - `reference_data_items`
   - `delegation_rules`
   - `external_connectors`
   - `ai_agent_definitions`
   - `ai_user_context_profiles`
3. downstream effects include:
   - limit approval logic
   - pre-deal and review thresholds
   - UI presentation
   - AI provider selection
   - model prompts and execution behavior
   - compliance/runtime declarations

## 6.9 Help And Copilot Flow

1. help content is maintained in local JSON files
2. Help Center loads the catalog and article metadata
3. users search or open a screen from help
4. copilot can use screen context and help framing to answer workflow questions

## 7. Screen-To-Data-Source Matrix

| Screen | Primary API(s) | Main Tables / Sources | Can Add? | Can Upload? | Downstream Use |
| --- | --- | --- | --- | --- | --- |
| Login | `/api/auth/login`, `/api/auth/me` | `users` | No | No | Auth, roles, personalization |
| Dashboard | `/api/dashboard/workspace`, `/api/dashboard/kpis` | `counterparties`, `credit_limits`, `exposures`, `excesses`, `credit_ratings`, `app_config` | Layout/config only | No | Monitoring, drill-through, brief |
| Counterparties | `/api/counterparties/*` | `counterparties`, `counterparty_groups`, `documents`, `audit_logs` | Yes | Yes | Master data for most workflows |
| Limits | `/api/limits/*` | `credit_limits`, `limit_reservations`, `limit_reallocations`, `exposures` | Yes | Yes | Pre-deal, exposure, breaches |
| Pre-Deal | `/api/pre-deal/*` | `counterparties`, `credit_limits`, `limit_reservations`, `exposures` | No | No | Go/no-go decisioning |
| Manual Trades | `/api/manual-trades/*` | `manual_trades`, `exposures`, `credit_limits`, `audit_logs` | Yes | Yes | Exposure and used-limit updates |
| Exposures | `/api/exposures/*` | `exposures`, `counterparties`, `counterparty_groups`, `credit_limits` | No direct UI add | System-fed | Concentration, umbrella analysis |
| Breaches | `/api/exceeds/*` | `excesses`, detector logic | No | No | Exception workflow, dashboard |
| Ratings | `/api/ratings/*` | `credit_ratings`, `counterparties` | Yes | Not surfaced | Alerts and review posture |
| Configuration | `/api/configuration/*`, `/api/reference-data/*`, `/api/delegation/*`, `/api/ai-settings/*` | `app_config`, `reference_data_items`, `delegation_rules`, AI tables | Yes | Yes for reference data | App behavior and governance |
| Market Data | `/api/market-data/*` | `market_data_points` | Yes | Yes | Pricing context, AI summary |
| Help | `/api/help/*`, `/help-docs/catalog.json` | local JSON docs | No | No | User guidance |
| Agent Registry | `/api/ai-observability/overview` | `ai_agent_definitions` | No | No | AI discoverability |
| AI Execution | `/api/ai-observability/logs` | `ai_agent_execution_logs` | No | No | AI ops and support |
| Compliance | `/api/ai-observability/compliance` | `audit_logs`, `external_connectors`, `ai_agent_execution_logs`, `exposures` | No | No | Control evidence |

## 8. Recommended Detailed Data Flow Diagram Scope

For a detailed DFD, the application should be represented at two levels:

### Level 0

External actors:

- Credit Officer
- Trader
- Risk/Admin
- Scheduler / Background Jobs
- ETRM / Exposure Feed
- Market Data Feed
- AI Providers
- SMTP / Email Recipients

Core processes:

- Authentication and Session Context
- Counterparty Management
- Limit Management
- Pre-Deal Credit Check
- Manual Trade Capture
- Exposure Aggregation
- Breach Detection and Exception Handling
- Ratings Management
- Market Data Maintenance
- Configuration and Reference Data
- AI Runtime and Copilot Services
- Dashboard and Reporting
- Compliance and Audit Evidence
- Help and Documentation

Core data stores:

- Users
- Counterparties / Groups / Documents
- Credit Limits / Reservations / Reallocations
- Ratings
- Exposures
- Excesses
- Manual Trades
- Market Data
- Reference Data
- Delegation Rules
- App Config
- Audit Logs
- Chat History
- AI Agent Definitions / Context Profiles / Execution Logs
- External Connectors

### Level 1

The Level 1 diagram should explicitly show:

- manual trade create/update/upload -> `manual_trades` -> exposure sync -> `exposures` -> limit used amount recalculation -> group umbrella sync
- exposure update feed -> `exposures` -> organization rollup process -> dashboard concentration widgets and compliance data-source reporting
- counterparty review -> `counterparties` update -> `audit_logs` -> dashboard review alerts
- limit create/update/reserve/reallocate -> `credit_limits` / `limit_reservations` / `limit_reallocations` -> pre-deal and headroom outputs
- breach detection job reading `credit_limits` and `exposures` -> writing `excesses`
- ratings maintenance -> `credit_ratings` -> dashboard rating alerts and counterparty detail
- market data maintenance -> `market_data_points` -> AI market-data summary
- config/delegation/reference/AI settings maintenance -> `app_config`, `delegation_rules`, `reference_data_items`, `external_connectors`, `ai_agent_definitions` -> downstream operational screens
- AI workflow execution -> provider connectors -> `ai_agent_execution_logs` and `audit_logs`
- help center loading from local JSON docs instead of transactional database tables

## 9. Ready-To-Use GCP Prompt For A Detailed DFD

Use the following prompt in Gemini or another GCP diagram-generation workflow:

```text
Create a professional, detailed data flow diagram set for a credit risk operations application called "MVT Credit".

I need:
1. A Level 0 context diagram
2. A Level 1 detailed data flow diagram
3. A clear legend
4. Consistent process numbering
5. Separate data stores from processing steps
6. Business-friendly labels, but technically accurate flows

Application context:
MVT Credit is a FastAPI + SPA credit risk application used by credit officers, traders, and admins to manage counterparties, credit limits, pre-deal checks, manual trades, exposures, breaches, ratings, market data, configuration, AI observability, and compliance evidence.

External entities to show:
- Credit Officer
- Trader
- Risk/Admin
- Scheduler / Background Jobs
- ETRM / Exposure Feed
- Market Data Feed
- AI Providers (OpenAI / Anthropic / local provider)
- SMTP / Email Recipients

Processes to show at Level 0:
1. Authentication and Session Context
2. Counterparty Master Data Management
3. Credit Limit Management
4. Pre-Deal Credit Decisioning
5. Manual Trade Capture and MTM Override
6. Exposure Aggregation and Organization Rollup
7. Breach Detection and Exception Workflow
8. Ratings Management
9. Market Data Maintenance
10. Configuration, Reference Data, and Delegation Control
11. AI Runtime, Copilot, and Agent Services
12. Dashboard, Reporting, and Monitoring
13. Compliance, Observability, and Audit Evidence
14. Help and Documentation

Data stores to show:
- D1 Users
- D2 Counterparties
- D3 Counterparty Groups
- D4 Counterparty Documents
- D5 Credit Limits
- D6 Limit Reservations
- D7 Limit Reallocations
- D8 Credit Ratings
- D9 Exposures
- D10 Excesses / Breaches
- D11 Manual Trades
- D12 Market Data Points
- D13 Reference Data Items
- D14 Delegation Rules
- D15 App Config
- D16 Audit Logs
- D17 Chat History
- D18 AI Agent Definitions
- D19 AI User Context Profiles
- D20 AI Agent Execution Logs
- D21 External Connectors

Required Level 1 flow detail:
- Show login/authentication reading Users and returning a session/token and user context.
- Show counterparty create/update/review flows writing Counterparties and Audit Logs.
- Show counterparty documents upload writing Counterparty Documents.
- Show limit create/update flows writing Credit Limits and referencing Delegation Rules.
- Show reservation flows writing Limit Reservations.
- Show reallocation flows writing Limit Reallocations.
- Show pre-deal check reading Counterparties, Credit Limits, Limit Reservations, and Exposures, then returning approve / warn / reject outcomes.
- Show manual trade create/update/bulk upload writing Manual Trades.
- Show manual trade sync process writing Exposures.
- Show exposure sync recalculating Credit Limits used_amount.
- Show group umbrella sync / organization rollup using Counterparty Groups, Exposures, and Credit Limits.
- Show exposure outputs feeding Dashboard and Exposures workspace.
- Show breach detection scheduler reading Credit Limits, Exposures, and Counterparties, then writing Excesses / Breaches.
- Show breaches feeding Dashboard, Counterparty detail, and AI triage.
- Show ratings maintenance writing Credit Ratings and feeding Dashboard rating alerts and Counterparty detail.
- Show market data maintenance writing Market Data Points and feeding AI market-data summary.
- Show configuration maintenance writing App Config.
- Show reference data maintenance writing Reference Data Items.
- Show delegation maintenance writing Delegation Rules.
- Show AI provider settings writing External Connectors and App Config.
- Show AI studio maintenance writing AI Agent Definitions and AI User Context Profiles.
- Show AI-assisted workflows reading business data and writing AI Agent Execution Logs and, where relevant, Audit Logs.
- Show dashboard aggregation reading Counterparties, Credit Limits, Exposures, Excesses, Ratings, and Reservations.
- Show dashboard workspace/cache snapshots being persisted in App Config.
- Show compliance and observability reading Audit Logs, AI Agent Execution Logs, External Connectors, Exposures, and App Config.
- Show help center reading local JSON documentation rather than operational business tables.
- Show chat/copilot reading Chat History and writing Chat History.

Important business rules to make visible in the Level 1 diagram:
- Manual trades are a major upstream source of Exposures.
- Exposures drive used limit recalculation and organization umbrella utilization.
- Breaches are system-detected from limit and exposure comparisons, not primarily user-entered.
- Dashboard is a derived reporting surface, not the system of record.
- App Config is used both for functional configuration and cached dashboard/application snapshots.
- AI connectors and providers are configurable and must appear as governed integrations.
- Audit Logs and AI Agent Execution Logs are key compliance evidence stores.

Rendering instructions:
- Use a clean enterprise architecture style.
- Distinguish external entities, processes, data stores, and outputs with standard DFD notation.
- Keep arrow labels explicit, for example: "trade details", "exposure update", "limit headroom", "breach record", "rating alert", "AI execution log", "dashboard cache snapshot".
- If space allows, place the Manual Trade -> Exposure -> Limit Recalc -> Breach Detection path prominently because it is the most important operational flow.
- Make the result suitable for architecture review and business stakeholder walkthrough.
```

## 10. Practical Observations From The Review

### Strongest data-control areas

- counterparty-to-limit-to-exposure linkage is implemented end to end
- manual trade workflows have meaningful downstream impact
- breach management is modeled as a system-detected workflow, which is appropriate
- configuration and AI governance are separated into explicit administrative surfaces
- help content is embedded in-product, which improves onboarding

### Most important implementation detail for architecture discussions

If you only highlight one data flow in workshops, highlight this one:

`Manual Trade -> Exposure Sync -> Limit Used Amount Recalculation -> Organization Umbrella Utilisation -> Breach Detection -> Dashboard / Breaches / Compliance`

That path explains how front-office-like actions propagate into risk monitoring and exception handling.
