# Showcase Script And Sample Data

This guide is for demoing the delivered MVT-Credit build in a structured way.

It gives you:

- a business-friendly showcase flow
- the Shell umbrella-credit scenario
- the screens to open
- the exact story to tell
- the sample data behind the demo
- the expected control outcome when the group is pushed above its umbrella cap

## 1. Demo Objective

Use this script to show:

- the standalone credit operating model
- how credit manages counterparties, ratings, limits, market data, and manual trades
- how exposures are surfaced at both legal-entity and organization levels
- how AI helps users navigate and understand the application
- how the system blocks a trade when the full Shell organization would exceed the 1B umbrella cap

## 2. Important Truth Before The Demo

For the requirement:

`One organization like Shell may have a 1 billion USD total group credit appetite, but multiple companies in the group may each apply for credit. We need to see the complete organization exposure and not exceed the group total.`

The current build now supports this requirement in a real demo-ready way.

### What is delivered now

- counterparty groups exist
- parent/child counterparty hierarchy exists
- organization umbrella trees are shown in the `Exposures` screen
- rolled-up group exposure is calculated across descendants
- umbrella cap, utilization, and remaining headroom are displayed
- synthetic Shell demo data can be loaded
- manual trades are blocked if they would push the group above the umbrella cap

### Honest scope note

The strongest enforcement path implemented in this wave is manual-trade create/update.

That means:

- the key demo control is real and working
- broader enforcement across every possible upstream feed path is still future hardening scope

## 3. Where The Feature Lives In The Current Code

### Organization structure

- group and hierarchy models: [models.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/models.py)
- counterparty hierarchy APIs: [counterparties.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/counterparties.py)

### Organization exposure roll-up

- recursive aggregation and umbrella helpers: [exposure.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/calculators/exposure.py)
- exposure endpoints: [exposures.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/exposures.py)

### Enforcement

- manual-trade blocking logic: [manual_trades.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/api/manual_trades.py)

### Demo data

- Shell synthetic seed: [seed_group_umbrella_demo.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/seed/seed_group_umbrella_demo.py)

### Frontend

- exposure workspace and tree view: [exposures.js](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/js/exposures.js)
- styling: [main.css](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/frontend/static/css/main.css)

## 4. How To Explain The Feature In One Minute

Use this wording:

`We now show credit exposure at both the legal-entity level and the organization level. Shell can have separate subsidiaries with their own lines, but the system also rolls the whole group into one umbrella view. Credit can drill down the tree, see which subsidiary is consuming the headroom, and the platform already blocks manual trades that would take the full Shell organization above the 1B umbrella cap.`

## 5. Demo Story

Use this story:

- `Shell Group` is the overall economic parent grouping
- `Shell Energy Holdings Plc` is the top legal entity inside the group tree
- Shell subsidiaries request credit separately
- credit wants both the legal-entity detail and the full-group umbrella view

Suggested entities:

- `Shell Energy Holdings Plc`
- `Shell Trading US Company`
- `Shell Energy Europe Ltd`
- `Shell LNG Asia Pte Ltd`

## 6. Sample Demo Data

### 6.1 Group

| Field | Value |
| --- | --- |
| Group name | `Shell Group` |
| Description | `Synthetic umbrella-credit demo group spanning multiple Shell legal entities.` |

### 6.2 Counterparties

| Legal name | Short name | Parent | Group | Country domicile | Country risk | Industry | Status | Credit cleared |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Shell Energy Holdings Plc | SHELL HOLDCO | none | Shell Group | GB | GB | Integrated Energy | Active | true |
| Shell Trading US Company | SHELL US | Shell Energy Holdings Plc | Shell Group | US | US | Energy Trading | Active | true |
| Shell Energy Europe Ltd | SHELL EU | Shell Energy Holdings Plc | Shell Group | NL | NL | Energy Trading | Active | true |
| Shell LNG Asia Pte Ltd | SHELL LNG ASIA | Shell Energy Holdings Plc | Shell Group | SG | SG | LNG Trading | Active | true |

### 6.3 Ratings

| Counterparty | Agency | Rating |
| --- | --- | --- |
| Shell Energy Holdings Plc | Internal | A |
| Shell Trading US Company | Internal | A2 |
| Shell Energy Europe Ltd | Internal | A- |
| Shell LNG Asia Pte Ltd | Internal | BBB+ |

### 6.4 Limits

| Counterparty | Line type | Currency | Amount | Meaning |
| --- | --- | --- | --- | --- |
| Shell Energy Holdings Plc | Umbrella MAR | USD | 1,000,000,000 | Top-level organization umbrella cap |
| Shell Trading US Company | Subsidiary MAR | USD | 450,000,000 | US trading line |
| Shell Energy Europe Ltd | Subsidiary MAR | USD | 300,000,000 | Europe trading line |
| Shell LNG Asia Pte Ltd | Subsidiary MAR | USD | 250,000,000 | Asia LNG line |

### 6.5 Exposure talking points

Live verification on 2026-06-12 showed approximately:

| Node | Net exposure |
| --- | --- |
| Shell Trading US Company | 266,500,994 |
| Shell Energy Europe Ltd | 260,251,106 |
| Shell LNG Asia Pte Ltd | 142,545,735 |
| Total Shell rolled-up exposure | 669,297,835 |
| Shell umbrella cap | 1,000,000,000 |
| Remaining headroom | 330,702,165 |

### 6.6 Breach proof point

The following manual trade scenario was verified live:

| Scenario | Result |
| --- | --- |
| Add a Shell trade with `50,000,000` MTM | allowed |
| Add a Shell trade with `500,000,000` MTM | blocked |

Observed blocked message:

`Projected organization exposure 1,150,283,023.86 exceeds umbrella limit 1,000,000,000.00 for Shell Group.`

## 7. Step-By-Step Demo Script

## Step 1. Open Counterparties

Screen:

- `Counterparties`

What to do:

- search for `Shell`
- open `Shell Energy Holdings Plc`

What to say:

`This is where credit maintains the legal entities the business trades with. The organization structure starts here, including parent-child hierarchy and group membership.`

## Step 2. Show The Hierarchy

Screen:

- `Counterparty Detail`

What to do:

- show the Shell parent
- point to the subsidiaries

What to say:

`This shows the legal-entity hierarchy. The system knows which Shell entities sit under the same economic umbrella.`

## Step 3. Show Ratings And Limits

Screens:

- ratings section in counterparty detail
- `Limits`

What to do:

- point out the credit ratings
- show the 1B umbrella line on the holdco
- show the child entity lines

What to say:

`Each subsidiary can have its own operating line, but we can also maintain the top-level umbrella line that represents total group appetite.`

## Step 4. Open Exposures

Screen:

- `Exposures`

What to do:

- scroll to `Organization Umbrella Exposure`
- point to the left-side tree
- point to the right-side detail panel

What to say:

`This is the new organization umbrella view. On the left we have the group tree, and on the right we have the drill-down detail for whichever node is selected.`

## Step 5. Show The Group-Level Story

What to do:

- select `Shell Group`
- show rolled-up net exposure
- show the 1B umbrella cap
- show remaining headroom

What to say:

`Instead of manually summing subsidiaries, the system now rolls the group together for us. Credit can see the total Shell exposure and exactly how much group headroom is left.`

## Step 6. Drill Into A Subsidiary

What to do:

- click `Shell Trading US Company` in the tree

What to say:

`Now we can drill into the US entity and see its own net usage, direct limit line, and how it contributes to the full Shell umbrella picture.`

## Step 7. Explain The Control

What to say:

`The important point is that this is not only visual. The platform also checks whether a new manual trade would push the full Shell organization above the umbrella cap.`

## Step 8. Show The Manual Trade Control

Screen:

- `Manual Trade Desk`

What to do:

- explain that a smaller Shell trade is accepted
- explain that a larger Shell trade was tested and rejected

What to say:

`We tested a Shell trade that kept the group within the 1B umbrella and it was allowed. We then tested a larger trade that would have pushed the group to about 1.15B, and the system rejected it with a group-level umbrella-limit message.`

## Step 9. Show The Help Center

Screen:

- `Help Center`

What to do:

- open the help screen
- click a topic
- point to `Ask Agent`

What to say:

`The application also documents its own workflows inside the product. Users can learn the screens here, ask the copilot questions, and jump to the right place without leaving the app.`

## 8. Optional Short Executive Summary

Use this line if time is short:

`The demo shows that MVT-Credit can now represent Shell as both a legal-entity hierarchy and a group-level credit umbrella, display the full rolled-up organization exposure in a drill-down tree, and block manual trades that would exceed the 1B Shell umbrella cap.`
