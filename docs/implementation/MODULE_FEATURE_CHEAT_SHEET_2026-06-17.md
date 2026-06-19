# MVT Credit Module Feature Cheat Sheet

Date: 2026-06-17

## 1. One-Line Description

MVT Credit is a credit-risk workbench that connects counterparty setup, approved limits, trade checks, exposure updates, breach handling, credit approvals, and AI-assisted analysis in one platform.

## 2. The Main Story To Tell

The platform is not just a static register.

It connects:

- who we trade with
- how much credit we approved
- whether a new deal should be allowed
- what the latest exposure position is
- whether a breach or approval action is needed
- how decisions are documented and audited

## 3. Feature Cheat Sheet By Module

| Module | What it does | Why it matters | Key downstream links |
| --- | --- | --- | --- |
| Dashboard | Portfolio command center with KPIs, actions, breaches, reviews, alerts, utilisation, and concentration views | Gives leadership and credit officers a daily working view | Pulls from exposures, limits, breaches, ratings, reservations, config |
| Counterparties | Master record for legal entities, hierarchy, ownership, documents, and reviews | Foundation for almost every other workflow | Feeds limits, ratings, pre-deal, exposures, breaches, credit notes |
| Limits | Stores approved credit capacity, tenor rules, reservations, and reallocations | Core credit control layer | Used by pre-deal, exposures, dashboard, breach detection, approvals |
| Credit Notes | Drafts formal credit decision packs linked to counterparties, limits, or breaches | Governance record for important credit decisions | Connects to approvals, delegation, audit logs, breaches, limits |
| Approval Workflow | Submits, approves, rejects, archives, and escalates credit notes with four-eyes support | Makes decisions controlled and traceable | Uses delegation rules and writes approval history and audit evidence |
| Pre-Deal Check | Checks a proposed deal against headroom, limit fit, tenor, and status | Stops unsuitable trades before booking | Reads counterparties, limits, reservations, exposures |
| Manual Trade Desk | Captures manual trades, scenarios, and MTM overrides | Major upstream source of exposure change | Updates exposures, recalculates limit usage, can trigger breaches |
| Exposures | Shows gross/net exposure, country concentration, and organization umbrella rollups | Main risk build-up and concentration view | Feeds dashboard, headroom, breaches, compliance, AI summaries |
| Breaches | Manages exceptions such as limit breaches, no-line, closed-line, and tenor issues | Formal exception workflow | Fed by system detection from exposures and limits; shown on dashboard and counterparty detail |
| Ratings | Tracks internal and external ratings plus watch status | Supports review quality and alerting | Feeds dashboard alerts, counterparty posture, AI analysis |
| Market Data | Maintains pricing points and overrides used for context and commentary | Supports valuation context and AI summaries | Used by AI summary surfaces and operational fallback data |
| Configuration | Maintains app settings, reference data, delegation, and AI runtime settings | Controls how the platform behaves | Affects approvals, thresholds, UI, AI connectors, governance |
| Help Center | In-app documentation and workflow guidance | Makes onboarding easier | Supports user training and copilot prompts |
| Agent Registry / AI Execution / Compliance | Shows AI agents, runtime logs, and governance evidence | Makes AI features visible and governed | Reads AI definitions, execution logs, audit logs, connector settings |

## 4. How The Modules Connect

## 4.1 Foundation Layer

`Counterparties` is the starting point.

It connects directly to:

- `Limits`
- `Ratings`
- `Documents`
- `Exposures`
- `Breaches`
- `Credit Notes`

If the counterparty setup is wrong, every downstream module is affected.

## 4.2 Credit Decision Layer

`Limits` + `Reservations` + `Counterparty status` + `Exposures` power `Pre-Deal Check`.

This is the decision point before a trade goes ahead.

## 4.3 Trade To Risk Layer

`Manual Trades` and feed-driven exposure updates flow into `Exposures`.

`Exposures` then drive:

- limit used amount
- headroom and utilisation
- organization umbrella exposure
- dashboard KPIs
- breach detection

This is the most important flow in the application.

## 4.4 Exception And Governance Layer

If exposure or structure breaks policy, the system creates `Breaches`.

If a decision or remediation needs formal approval, users create `Credit Notes`, then submit them into the `Approval Workflow`.

That process uses:

- `Delegation Rules`
- `Audit Logs`
- approval history

## 4.5 Oversight Layer

`Dashboard`, `AI Execution`, and `Compliance` are oversight surfaces.

They do not create the core business facts. They summarize, monitor, and evidence what happened in upstream modules.

## 5. The Most Important End-To-End Flow

`Manual Trade -> Exposure Update -> Limit Usage Recalculation -> Umbrella Utilisation -> Breach Detection -> Dashboard / Breaches / Compliance`

This is the best flow to explain in a presentation because it shows how business activity becomes risk visibility and control action.

## 6. Technical Module Map

| Business module | Frontend screen | Backend API | Main data objects | Core logic |
| --- | --- | --- | --- | --- |
| Dashboard | `frontend/static/js/dashboard.js` | `api/dashboard.py` | `exposures`, `credit_limits`, `excesses`, `credit_ratings`, `app_config` | snapshot refresh jobs |
| Counterparties | `frontend/static/js/counterparties.js` | `api/counterparties.py` | `counterparties`, `counterparty_groups`, `counterparty_documents`, `audit_logs` | hierarchy and review flows |
| Limits | `frontend/static/js/limits.js` | `api/credit_limits.py` | `credit_limits`, `limit_reservations`, `limit_reallocations` | delegation evaluation |
| Credit Notes | `frontend/static/js/credit-notes.js` | `api/credit_notes.py` | `credit_notes`, `credit_note_approvals`, `audit_logs` | approval requirements and four-eyes logic |
| Pre-Deal | `frontend/static/js/pre-deal.js` | `api/pre_deal_check.py` | `counterparties`, `credit_limits`, `limit_reservations`, `exposures` | `calculators/pre_deal.py` |
| Manual Trades | `frontend/static/js/manual-trades.js` | `api/manual_trades.py` | `manual_trades`, `exposures`, `credit_limits` | exposure sync and umbrella enforcement |
| Exposures | `frontend/static/js/exposures.js` | `api/exposures.py` | `exposures`, `counterparties`, `counterparty_groups`, `credit_limits` | `calculators/exposure.py` |
| Breaches | `frontend/static/js/breaches.js` | `api/exceeds.py` | `excesses` | `calculators/breach_detector.py`, `feeds/breach_monitor.py` |
| Ratings | `frontend/static/js/ratings.js` | `api/credit_ratings.py` | `credit_ratings` | `feeds/rating_alerts.py` |
| Market Data | `frontend/static/js/market-data.js` | `api/market_data.py` | `market_data_points` | AI summary support |
| Config / Admin | `frontend/static/js/config.js` | `api/configuration.py`, `api/reference_data.py`, `api/delegation.py`, `api/ai_settings.py`, `api/ai_studio.py` | `app_config`, `reference_data_items`, `delegation_rules`, `external_connectors`, `ai_agent_definitions` | runtime control |
| Help / AI Ops | `frontend/static/js/help.js`, `frontend/static/js/ai-ops.js` | `api/help.py`, `api/ai_observability.py`, `api/chat.py`, `api/ai_assist.py` | help JSON, `chat_history`, `ai_agent_execution_logs` | AI orchestration and observability |

## 7. Simple Module Connection Diagram

```mermaid
flowchart LR
    A["Counterparties"] --> B["Limits"]
    A --> C["Ratings"]
    A --> D["Credit Notes"]
    A --> E["Pre-Deal Check"]
    A --> F["Exposures"]

    B --> E
    B --> F
    B --> G["Breaches"]
    B --> H["Dashboard"]

    I["Manual Trades"] --> F
    F --> B
    F --> G
    F --> H
    F --> J["Compliance"]

    G --> H
    G --> D

    D --> K["Approval Workflow"]
    L["Delegation Rules"] --> K
    K --> M["Audit Logs"]
    M --> J

    N["Configuration / AI Settings"] --> H
    N --> E
    N --> K
    N --> O["AI Features"]

    C --> H
    P["Market Data"] --> O
    Q["Help Center"] --> O
```

## 8. 60-Second Presentation Talk Track

Use this wording if you want a short walkthrough:

`MVT Credit starts with counterparty and limit setup, because those are the foundation records. From there, the business can run a pre-deal check before taking risk, or capture manual trades that update exposure in the system. Those exposure changes recalculate limit usage, update group umbrella utilisation, and can trigger breaches if policy is exceeded. If a credit action needs formal sign-off, users create a credit note and route it through delegated approval workflow with full audit evidence. The dashboard, AI, and compliance modules then sit on top of that process to summarize activity, support decisions, and provide governance.`

## 9. Best Single Message For Stakeholders

If you only want to land one point, use this:

`MVT Credit connects business activity to credit control outcomes. A trade or exposure change does not just get stored. It changes headroom, can trigger a breach, can require an approval action, and becomes visible immediately in dashboard and governance views.`
