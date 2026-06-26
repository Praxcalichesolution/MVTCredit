# Atlas Credit API

MVT Credit now exposes map-ready Atlas Credit feeds and a visible **Atlas Credit** screen for business users.

## Screen

- App screen: **Atlas Credit**
- Navigation: **Risk -> Atlas Credit**
- Local URL: `http://127.0.0.1:8008/`

## Endpoints

All endpoints use the existing MVT Credit authentication pattern.

| Endpoint | Feature | Purpose |
| --- | --- | --- |
| `GET /api/atlas/credit/summary` | F-02, F-21, F-22, F-23 | Combined payload for the Atlas Credit workbench |
| `GET /api/atlas/credit/counterparty-heat` | F-02 | Counterparty exposure concentration by mapped region/location |
| `GET /api/atlas/credit/obligation-exposure` | F-21 | Credit exposure tied to physical obligations where possible |
| `GET /api/atlas/credit/limit-utilization` | F-22 | Credit limit utilization grouped by delivery point/location |
| `GET /api/atlas/credit/regional-concentration` | F-23 | Region-level healthy/watch/breach concentration flags |

## Shared Record Shape

Records are Atlas-ready and include:

- `feature_id`
- `layer_key`
- `object_type`
- `counterparty_id` and `counterparty_name` when applicable
- `location_id`, `location_name`, `region_id`, `region_name`
- `lat`, `lon`
- `exposure`
- `limit_amount`
- `utilisation_pct`
- `concentration_pct`
- `status` and `severity`
- `source_system`
- `source_timestamp`
- `is_demo`
- `detail`

## Data State

The current implementation is **mixed**:

- Live values come from MVT Credit counterparties, exposures, credit limits, and manual trades when present.
- Geographic point and region linkage is deterministic demo mapping because the current Credit exposure schema does not yet store canonical physical delivery/receipt point IDs.
- Manual trades are used as the closest available physical obligation linkage. If no active manual trades exist, the obligation endpoint returns clearly labeled demo-backed obligation IDs.

## Thresholds

Statuses are assigned consistently across point, counterparty, and region views:

- `healthy`: utilization below 75% and concentration below 25%
- `watch`: utilization at or above 75% or concentration at or above 25%
- `breach`: utilization at or above 100% or concentration at or above 40%

## Remaining Data Relationship

To make Atlas Credit fully live, the Credit data model needs a real relationship from exposure rows, credit line usage, or physical trades to canonical Atlas locations:

- delivery point ID
- receipt point ID
- route/corridor ID where available
- source-system obligation ID
- source-system location lineage
