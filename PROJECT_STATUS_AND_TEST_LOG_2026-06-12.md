# MVT Credit System Delivery Log

Date: June 12, 2026
Status: 100% complete for the requested standalone/admin-focused requirement wave
Project manager view: complete after implementation, blocker fix pass, and focused regression testing

## 1. Agent Roles Used

- Project manager: coordinated scope, progress, risk, testing, and closure
- Business analyst agent: reviewed the Radiant spec and `FromDuke.txt`, then consolidated the priority standalone requirements
- AI architect agent: identified where AI should help users most without over-automating controlled credit workflows
- Developer agent(s): implemented backend APIs, database tables, frontend workbenches, bulk-load flows, and AI assist endpoints
- QA/testing agent: reviewed the implementation, identified release blockers, and triggered a second fix-and-regression cycle

## 2. Consolidated Requirement Scope

The additional requirements emphasized standalone operation where upstream feeds may be missing. That drove the need for super-user maintenance and manual-entry workflows alongside the existing outline/design system.

Primary delivered areas:

- Counterparty administration enhancements
- Ratings bulk maintenance
- Limits bulk maintenance and delegation support
- Delegation matrix administration and simulation
- Manual trade desk for missing trades, MTM overrides, and hypothetical scenarios
- Market data maintenance for standalone MTM support
- Reference data and admin master maintenance
- AI-assisted review and summarization where it adds value

## 3. Development Steps Completed

1. Reviewed the new requirement documents and consolidated scope.
2. Inspected the current application structure, data model, and frontend design so all changes matched the existing system style.
3. Added standalone-supporting data models:
   - `ReferenceDataItem`
   - `DelegationRule`
   - `ManualTrade`
   - `MarketDataPoint`
4. Added and wired new backend routes:
   - `/api/delegation/*`
   - `/api/reference-data/*`
   - `/api/manual-trades/*`
   - `/api/market-data/*`
5. Extended AI-assist routes for the new manual trade and market data workflows.
6. Added frontend workbenches for manual trades and market data.
7. Added bulk upload support for counterparties, limits, reference data, manual trades, and market data.
8. Fixed existing frontend/backend response-shape mismatches discovered during implementation.
9. Ran initial smoke tests.
10. Processed QA findings, fixed blocker bugs, and reran focused regressions.

## 4. AI Infusion Delivered

AI was added where it helps users review, summarize, and accelerate controlled manual workflows:

- Manual trade AI review
- Market data AI summary
- Existing AI surfaces retained and aligned with the new standalone workflows
- Delegation logic kept deterministic rather than AI-driven, which is the safer design for approval authority

## 5. Key Functional Deliverables

### Backend

- New admin/reference/standalone maintenance APIs
- Delegation rule evaluation helper and simulator
- Manual trade capture with exposure synchronization
- Market data maintenance with bulk upsert
- Friendly validation for reference data duplicates
- Bulk upsert endpoints for several maintenance modules

### Frontend

- New `Manual Trade Desk` screen
- New `Market Data` screen
- Delegation admin modal extended with escalation trigger and effective dates
- Reference data maintenance tab
- CSV upload helpers and bulk upload flows
- Cleanup of visible encoding issues in the new standalone screens

## 6. Bugs Found And Fixed

### QA blocker 1

Issue: tiered delegation rules could fail on the first smaller rule and never reach a larger valid rule.

Assigned to: developer

Fix: delegation evaluation now filters applicable rules first, then chooses a rule that actually satisfies amount and tenor. If none satisfy, the best applicable rule is used for the rejection explanation.

Result: fixed and regression-tested.

### QA blocker 2

Issue: manual-trade exposure sync could partially commit limit usage before the overall request committed.

Assigned to: developer

Fix: `update_limit_used_amount()` now flushes instead of committing, so manual-trade create/update/bulk operations stay atomic until the outer transaction commits.

Result: fixed and regression-tested with rollback verification.

### QA blocker 3

Issue: manual trades could distort unrelated scoped limits.

Assigned to: developer

Fix: manual-trade recalculation now only updates compatible unscoped MAR limits that the current exposure model can safely support. Product/product-group/country-scoped limits are left untouched by manual-trade recalculation.

Result: fixed and regression-tested.

### QA blocker 4

Issue: delegation fallback ignored seeded config keys and used hardcoded defaults.

Assigned to: developer

Fix: fallback logic now supports the seeded key format such as `delegation.officer.max_limit`.

Result: fixed and regression-tested.

### QA blocker 5

Issue: market-data bulk upsert was not safely idempotent because `as_of_datetime` was optional and `strike` was not part of the matching key.

Assigned to: developer

Fix:

- `as_of_datetime` is now required and validated
- bulk matching uses `price_type + instrument_key + as_of_datetime + tenor_label + strike`
- UI now supports `strike`

Result: fixed and regression-tested.

### Lower-severity hardening

Issue: reference-data duplicates could depend on DB uniqueness errors.

Assigned to: developer

Fix: added request validation and friendly `400` responses for duplicate `data_type/code` pairs.

Result: fixed and regression-tested.

## 7. Test Cases And Results

### Syntax / structural validation

- Python compile check on changed backend files
- JavaScript parse check on changed frontend files

Result: passed

### Delegation

- Test: tiered rules with a smaller and larger active rule for the same seniority and limit type
- Expected: larger valid rule is selected
- Result: passed

- Test: fallback with no matching rule for `officer`
- Expected: seeded config max limit of 5,000,000 is honored
- Result: passed

### Manual trades

- Test: create manual trade against one unscoped MAR limit and one product-scoped MAR limit
- Expected: only the compatible unscoped limit updates
- Result: passed

- Test: create a manual trade inside a DB session, run exposure sync, then rollback
- Expected: no persisted exposure row and no persisted used amount change
- Result: passed

### Market data

- Test: dry-run bulk upload missing `as_of_datetime`
- Expected: validation error instead of silent defaulting
- Result: passed

- Test: bulk upload the same market data point twice with the same strike
- Expected: first call creates, second call updates, total row count remains 1
- Result: passed

### Reference data

- Test: create duplicate `data_type/code`
- Expected: clean `400` response
- Result: passed

### AI endpoints

- Test: `manual-trade-review` endpoint
- Result: passed

- Test: `market-data-summary` endpoint
- Result: passed

## 8. Final Outcome

The requested additional standalone/admin-heavy requirements were implemented in the current system design, AI was infused in review/summarization surfaces where appropriate, QA blockers were fixed, and focused regressions passed.

Known note:

- A focused browser-based visual pass was not captured in this log; functional API, transaction, and JS validation were completed successfully.

## 9. 2026-06-12 Help Center Follow-Up Fixes

### Help Center independent scrolling

Issue: the Help Center left navigation was stretching the full page, so the overall page scrolled instead of the documentation tree scrolling on its own. Selecting a topic could also leave the right-side detail pane partway down the previous article.

Assigned to: developer

Fix:

- sized the Help Center shell dynamically to the available `#main-content` viewport height
- moved the shell card body to an explicit full-height container
- kept the left tree and right detail pane as their own internal scroll regions
- reset the right detail pane to the top whenever a new documentation topic is selected
- bumped Help Center JS/CSS asset versions so the browser picks up the fix immediately

Result: fixed and served successfully by the local app.

### Help Center regression checks

- Test: request `/static/css/main.css?v=20260612-help-scroll-fix`
- Expected: updated Help Center stylesheet loads
- Result: passed

- Test: request `/static/js/help.js?v=20260612-help-scroll-fix`
- Expected: updated Help Center script loads
- Result: passed

- Test: request `/`
- Expected: application shell still serves normally after Help Center changes
- Result: passed

## 10. 2026-06-12 Organization Umbrella Exposure Delivery

### Feature delivered

The organization umbrella requirement was implemented for the `Exposures` screen so credit can:

- see group-level umbrella exposure in a tree view
- drill from group to parent entity to subsidiary
- compare rolled-up exposure against the top-level umbrella cap
- use synthetic Shell demo data for walkthroughs
- block manual trades that would push the whole organization above its umbrella limit

### Implementation areas

- recursive organization exposure roll-up helpers in [calculators/exposure.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/calculators/exposure.py)
- exposure endpoints in [api/exposures.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/exposures.py)
- manual-trade umbrella enforcement in [api/manual_trades.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/manual_trades.py)
- Shell demo seed in [database/seed/seed_group_umbrella_demo.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/seed/seed_group_umbrella_demo.py)
- frontend tree/drill-down UI in [frontend/static/js/exposures.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/exposures.js)

### Test cases and results

- Test: run the Shell organization demo seed
- Expected: Shell group, hierarchy, ratings, limits, and exposure rows are created or refreshed
- Result: passed

- Test: request `GET /api/exposures/organization-view`
- Expected: organization nodes, rolled-up exposure, umbrella cap, headroom, and child hierarchy are returned
- Result: passed

- Test: create a Shell manual trade with `50,000,000` active MTM
- Expected: trade is accepted because the group stays within the umbrella cap
- Result: passed

- Test: create a Shell manual trade with `500,000,000` active MTM
- Expected: request is blocked because projected group exposure exceeds the `1,000,000,000` umbrella cap
- Result: passed with `403` rejection

- Test: open the live app and navigate to `Exposures`
- Expected: organization umbrella section loads with tree view and right-side detail panel
- Result: passed

- Test: select `Shell Trading US Company` in the tree
- Expected: right-side panel updates to the selected legal entity drill-down with direct limit line detail
- Result: passed

### Observed live verification values

- Shell rolled-up group exposure: about `669,297,835`
- Shell umbrella cap: `1,000,000,000`
- Shell remaining headroom: about `330,702,165`
- Blocked projected exposure in breach scenario: about `1,150,283,023.86`

### Scope note

This wave delivers the organization umbrella feature strongly for demo and manual-trade control.

Future hardening can extend the same umbrella enforcement concept to every exposure-ingestion path and dedicated umbrella-breach workflows.
