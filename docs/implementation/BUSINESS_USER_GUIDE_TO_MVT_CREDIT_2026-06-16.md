# Business User Guide To MVT Credit

Date: 2026-06-16

## 1. What This Application Does

MVT Credit is a business control platform for managing credit risk across counterparties, limits, trades, exposures, breaches, ratings, market data, and oversight.

In simple terms, it helps the business answer five day-to-day questions:

1. Who are we trading with?
2. What credit capacity have we approved for them?
3. Can we safely approve or book the next deal?
4. What is our latest exposure position and where are the pressure points?
5. Are there any exceptions, deteriorations, or governance concerns that need action?

The application is designed for credit officers, traders, risk managers, and administrators.

## 2. Why Business Users Should Care

This system is valuable because it connects business activity to credit control outcomes.

- A new or changed trade can affect exposure.
- Exposure can consume approved limits.
- Limit usage can create a breach or trigger a warning.
- Breaches, ratings changes, and expiring facilities can then appear on dashboards and action queues.
- AI features help users summarize, triage, and understand the situation faster, while the system keeps audit evidence.

This means MVT Credit is not just a static register. It is a working control framework for live decision-making.

## 3. The Business Journey In One Sentence

The business defines counterparties and credit lines, checks new deals against those lines, captures trade activity, updates exposures, detects problems, and monitors the whole portfolio through dashboards, alerts, and review workflows.

## 4. Main Business Users

### Credit Officer

Uses the application to:

- manage counterparty records
- maintain or review limits
- run pre-deal checks
- monitor exposures and breaches
- review ratings and expiring facilities
- use AI summaries to accelerate analysis

### Trader

Uses the application to:

- submit or support pre-deal checks
- enter manual trades where needed
- understand whether a line has enough headroom

### Risk Or Admin User

Uses the application to:

- maintain configuration and thresholds
- manage delegation rules
- update reference data
- review observability and compliance evidence
- manage AI provider settings and agent definitions

## 5. Business Meaning Of Each Major Screen

## 5.1 Dashboard

### Business purpose

This is the senior working view of the portfolio. It is where a user starts the day.

### What a business user gets from it

- overall exposure position
- average utilization
- open breaches
- review and renewal pressure
- rating alerts
- high-risk names and countries
- top concentration points

### Typical business questions it answers

- What needs attention today?
- Which counterparties are under pressure?
- Are any lines close to or above capacity?
- Are there overdue reviews, rating changes, or expiring facilities?

## 5.2 Counterparties

### Business purpose

This is the master record of who the business is taking credit exposure to.

### What a business user can do

- create new counterparties
- bulk load counterparties
- review status, country, health, and review dates
- open supporting detail such as limits, ratings, documents, and audit trail
- process periodic credit reviews

### Why it matters

If the counterparty record is incomplete or incorrect, downstream decisions on pre-deal approval, limit usage, and exposure reporting can be unreliable.

## 5.3 Limits

### Business purpose

This is the formal record of approved credit capacity.

### What a business user can do

- create and update limits
- upload limit data in bulk
- view used amount, available amount, and utilization
- reserve capacity
- reallocate capacity
- review tenor or structural restrictions

### Why it matters

This is the core control that tells the business how much exposure it is willing to carry.

## 5.3A Credit Notes And Approvals

### Business purpose

This is the formal decision pack and approval workflow for credit actions that need documented business rationale and governance.

### What a business user can do

- draft a credit note for a new limit, renewal, temporary increase, annual review, or breach remediation
- link the note to the relevant counterparty, limit, or breach event
- capture business summary, rationale, and approval conditions
- submit the note into approval
- approve, reject, or archive the note depending on role and authority

### Why it matters

This is where commercial intent becomes a governed credit decision. It gives the business a proper approval trail instead of relying on email chains or unmanaged offline documents.

## 5.4 Pre-Deal Check

### Business purpose

This is the approval checkpoint before a deal proceeds.

### What a business user can do

- enter proposed deal details
- see whether the trade fits available headroom
- understand whether the outcome is approve, warn, or reject
- identify structural issues such as wrong product fit, no line, closed line, or tenor breach

### Why it matters

It helps stop unsuitable trades before the business creates unwanted exposure.

## 5.5 Manual Trade Desk

### Business purpose

This is the place to capture deals manually, including hypothetical scenarios and MTM overrides.

### What a business user can do

- add a new manual trade
- amend a trade
- bulk upload trades
- mark trades as hypothetical
- request AI review of a trade entry

### Why it matters

This is one of the most important upstream data-entry points in the system because trades can directly change exposures and limit usage.

## 5.6 Exposures

### Business purpose

This is the analytical view of current risk build-up.

### What a business user can do

- see top exposures by name
- review country concentration
- drill into organization or umbrella exposure
- understand gross, net, and rolled-up positions
- assess remaining headroom by counterparty or group

### Why it matters

This screen shows where the portfolio is concentrated and where risk is accumulating.

## 5.7 Breaches

### Business purpose

This is the exception management screen.

### What a business user can do

- see open breach records
- review the type and size of a problem
- acknowledge, approve, reject, or escalate issues
- use AI triage to summarize next-step recommendations

### Why it matters

This is where the business manages situations that fall outside policy or approved structure.

## 5.8 Ratings

### Business purpose

This is the rating register and alert queue.

### What a business user can do

- add or review rating changes
- monitor watch status
- identify counterparties needing closer review

### Why it matters

Deteriorating ratings can change the business view of acceptable risk and can support limit review or escalation.

## 5.9 Market Data

### Business purpose

This is the maintained set of business pricing points used for valuation context and risk interpretation.

### What a business user can do

- add market data points
- update stale or overridden values
- bulk load points
- request an AI summary of the market data picture

### Why it matters

Good market data supports better valuation context and helps explain exposure changes.

## 5.10 Configuration

### Business purpose

This is the administrative control panel for how the platform behaves.

### What a business user or admin can do

- set risk thresholds
- manage delegation rules
- maintain reference data
- manage AI provider settings
- configure workspace behavior and alerts

### Why it matters

This is where the operating model of the system is controlled.

## 5.11 Agent Registry, AI Execution, And Compliance

### Business purpose

These screens explain and govern the AI-enabled side of the platform.

### What a business user can do

- understand what AI agents exist
- review AI activity and usage
- see governance, connectors, and audit evidence

### Why it matters

These screens make AI support more transparent and controllable for business and control teams.

## 5.12 Help Center

### Business purpose

This is the in-app learning and guidance area.

### What a business user can do

- search for screen help
- open documentation by topic
- jump directly to the relevant workspace

### Why it matters

It reduces onboarding friction and helps people use the application consistently.

## 6. Where Business Data Comes From

The system combines data from several sources:

- user-entered business records such as counterparties, limits, ratings, and manual trades
- bulk uploads for faster data maintenance
- system-generated calculations such as exposure rollups and breach detection
- maintained market data points
- administrative settings and delegation rules
- AI runtime and audit evidence

From a business perspective, the application contains both:

- source records that users maintain
- derived views that the system calculates for monitoring and control

## 7. The Most Important Business Data Flow

The single most important flow in the application is:

`Manual Trade or Exposure Change -> Exposure Update -> Limit Usage Recalculation -> Breach Detection -> Dashboard and Action Queues`

Why this matters:

- a trade is not just stored for reference
- it changes the live risk picture
- the live risk picture affects available credit
- reduced availability can trigger warnings or breaches
- those outcomes then appear in dashboards and workflows

This is the best way to explain the application to non-technical stakeholders.

## 8. What Data Users Can Maintain Directly

Business users can directly maintain:

- counterparties
- counterparty documents
- limits
- reservations and reallocations
- ratings
- manual trades
- market data points
- some configuration and reference data, depending on role

Business users generally do not directly maintain:

- calculated exposures as a normal workflow
- system-detected breach records
- dashboard metrics
- AI execution logs
- compliance evidence tables

These are derived or system-generated outputs.

## 9. What The Business Gets Out Of The System

The application produces business value in four main ways:

### Better Decisions

- pre-deal checks improve trade approval quality
- clearer headroom views reduce avoidable exceptions

### Better Visibility

- dashboards and exposure views make concentration easier to understand
- rating alerts and expiring limits support forward-looking action

### Better Control

- breaches are tracked in a formal workflow
- delegation and thresholds are explicit
- audit and compliance evidence are available

### Better Productivity

- bulk uploads accelerate maintenance
- AI summaries help users review complex situations faster

## 10. Suggested Business Message For Stakeholders

If you want a simple description to share with business users, use this:

MVT Credit gives the business one place to manage counterparties, approved credit capacity, live exposure impacts, and exception handling. It connects trade and exposure activity to limit usage, alerts, and governance so that users can make faster and better-informed credit decisions.

## 11. Shareable Business Diagram

The recommended high-level business feature diagram is available here:

- [credit_application_business_feature_diagram.svg](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/credit_application_business_feature_diagram.svg)

PNG version:

- [credit_application_business_feature_diagram.png](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/credit_application_business_feature_diagram.png)

Its Mermaid source is available here:

- [credit_application_business_feature_diagram.mmd](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/credit_application_business_feature_diagram.mmd)
