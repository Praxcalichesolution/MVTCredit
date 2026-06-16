# Organization Umbrella Exposure Spec

Date: 2026-06-12  
Project: MVT-Credit  
Status: Delivered for demo and controlled manual-trade enforcement

## 1. Business Requirement

Credit needs to manage exposure at two levels at the same time:

- legal entity level, where individual subsidiaries trade and receive lines
- organization level, where the parent group has one total umbrella appetite

Example:

- `Shell Group` has a total umbrella appetite of `USD 1,000,000,000`
- multiple Shell subsidiaries can each trade under their own lines
- the platform must show the complete group exposure in one place
- the platform must prevent additional exposure from pushing the group above the umbrella cap

## 2. What Was Built

The delivered feature adds an organization umbrella exposure workspace inside the `Exposures` screen.

It includes:

- a left-side tree view for groups, parent entities, and subsidiaries
- a right-side drill-down panel for the selected node
- rolled-up net and gross exposure across descendants
- umbrella cap, headroom, and utilization for the selected organization path
- child-entity drill-down from the tree and from the right-side detail table
- synthetic Shell demo data to make the feature demo-ready
- manual-trade enforcement that blocks new exposure if the group umbrella cap would be exceeded

## 3. UX Design

### Screen location

- screen: `Exposures`
- section: `Organization Umbrella Exposure`

### Layout

- top of screen: existing exposure hero and KPI cards
- middle of screen: new umbrella card
- inside umbrella card:
  - left panel: tree view
  - right panel: selected node detail

### Left panel behavior

The left panel shows:

- top-level groups
- child parent entities
- leaf legal entities
- utilization pill on each node
- rolled-up net exposure at each node
- umbrella cap where applicable

Interaction:

- expand/collapse tree branches
- select any node
- keep the tree scrollable inside its own panel

### Right panel behavior

The right panel shows the selected node:

- node heading and node type
- rolled-up net exposure
- own-node net exposure
- umbrella cap
- remaining headroom
- control status message
- child drill-down table
- direct limit lines for the selected node

Actions:

- `Open Counterparty`
- `Exposure Drill Down`

## 4. Functional Rules

### Tree construction

- organization trees are built from `CounterpartyGroup`, `Counterparty.group_id`, and `Counterparty.parent_id`
- one tree can contain:
  - a group node
  - one or more parent legal entities
  - leaf subsidiaries

### Exposure roll-up

For each node:

- `own_*` values represent exposure directly on that node
- `rolled_up_*` values represent the node plus all descendants

### Umbrella limit basis

Umbrella cap is taken from the top parent counterparty's open top-level `MAR` limit.

Meaning:

- if the root holdco has a `USD 1B` umbrella line, that is the organization cap
- child legal entities can still have their own direct subsidiary lines

### Enforcement

Group umbrella enforcement is currently applied when manual trades are created or updated.

Behavior:

- calculate projected additional active net exposure from the manual trade
- roll it into the organization total
- compare against the umbrella limit
- reject the request if the projected organization total exceeds the cap

Returned error:

- `Projected organization exposure ... exceeds umbrella limit ... for Shell Group.`

## 5. Synthetic Demo Data

Synthetic data was added for a ready-made Shell scenario:

- `Shell Group`
- `Shell Energy Holdings Plc`
- `Shell Trading US Company`
- `Shell Energy Europe Ltd`
- `Shell LNG Asia Pte Ltd`

Demo setup includes:

- ratings
- parent-child hierarchy
- top umbrella line
- child lines
- exposure rows

Primary demo story:

- umbrella line: `USD 1,000,000,000`
- live rolled-up net in verification: about `USD 669M`
- remaining headroom in verification: about `USD 331M`

## 6. Files Implementing The Feature

- backend calculations: [exposure.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/calculators/exposure.py)
- exposure APIs: [exposures.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/exposures.py)
- manual trade enforcement: [manual_trades.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/manual_trades.py)
- demo seeding: [seed_group_umbrella_demo.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/seed/seed_group_umbrella_demo.py)
- exposure screen UI: [exposures.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/exposures.js)
- styling: [main.css](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/css/main.css)

## 7. Verification Completed

### API verification

- `GET /api/exposures/organization-view`
- Result: passed

Verified:

- Shell group tree returned
- rolled-up exposure returned
- umbrella cap returned
- child entities returned

### Demo seed verification

- synthetic organization seed executed successfully
- Result: passed

### Manual-trade enforcement verification

- create a smaller Shell trade that stays within cap
- Result: passed

- create a larger Shell trade that would push the group above `USD 1B`
- Result: passed with `403`

Observed response:

- projected organization exposure about `USD 1.15B`
- rejected because it exceeded the Shell umbrella cap

### Browser/UI verification

- Help Center loaded local docs successfully
- Exposures screen loaded organization umbrella section successfully
- selecting `Shell Trading US Company` updated the right-side drill-down panel
- Result: passed

## 8. Known Scope Note

This is delivered as a strong demo and operational foundation.

What is implemented now:

- group tree visualization
- rolled-up organization exposure
- umbrella-cap visibility
- manual-trade enforcement

What can still be expanded later:

- enforcement on every exposure-ingestion path, not only manual-trade changes
- dedicated breach creation for organization-level umbrella overflow
- dedicated trend/history chart for organization roll-up over time

## 9. Demo Message

Use this line in a walkthrough:

`We now have a native organization umbrella view. Credit can see Shell at the group level, drill into each subsidiary, compare the rolled-up exposure against the 1B umbrella cap, and the system already blocks manual trades that would push the whole group above that threshold.`
