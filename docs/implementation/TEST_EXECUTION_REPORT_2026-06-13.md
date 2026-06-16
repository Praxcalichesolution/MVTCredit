# Test Execution Report

Date: 2026-06-13  
Application under test: `http://127.0.0.1:8010`  
Execution mode: multi-agent coordinated pass with defect-fix loop  
Requirement sources:

- [Radiant_Credit_Module_Spec_Sheet.docx](</C:/Users/Praxb/Documents/Code/MVT Credit System/Radiant_Credit_Module_Spec_Sheet.docx>)
- [FromDuke.txt](</C:/Users/Praxb/Documents/Code/MVT Credit System/FromDuke.txt>)
- [REQUIREMENT_TRACEABILITY_MATRIX.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/docs/implementation/REQUIREMENT_TRACEABILITY_MATRIX.md)
- [PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md)

## 1. Agent Workflow Used

- Test-design agent: spawned to derive the regression pack from the requirement sources.
- Test-execution agent: spawned to execute against `localhost:8010` and document proof.
- Dev-fix agent: spawned after a live failure was confirmed on the organization demo seed endpoint.
- Coordinator: completed the final dated proof artifacts after the original design/execution agents stalled and the fix cycle succeeded.

## 2. Real Defect Found

### Failure observed before fix

- Case: `TC-010A`
- Endpoint: `POST /api/exposures/organization-demo-seed`
- Result: `500 Internal Server Error`
- Evidence:
  - `credit-8010-stdout.log` showed `POST /api/exposures/organization-demo-seed HTTP/1.1" 500`
  - `credit-8010-stderr.log` recorded SQL Server deadlock victim error `40001 / 1205`

### Root cause

- The organization demo seed ran as a long write-heavy transaction while background jobs were also updating and reading exposure and limit data.
- SQL Server chose the seed transaction as the deadlock victim, which bubbled up as a `500`.

### Fix applied

- File changed: [seed_group_umbrella_demo.py](/C:/Users/Praxb/Documents/Code/MVT%20Credit%20System/MVT-Credit/database/seed/seed_group_umbrella_demo.py)
- Change summary:
  - added bounded retry/backoff for retryable SQL Server deadlock errors
  - reduced repeated umbrella-limit sync work to a single root sync

### Retest after fix

- `POST /api/exposures/organization-demo-seed`
- Result: `200 OK`
- Observed response:

```json
{
  "message": "Organization umbrella demo data is ready.",
  "group_created": false,
  "counterparties_created": 0,
  "limits_created": 0,
  "ratings_created": 4,
  "exposures_created": 0,
  "group_name": "Shell Group",
  "organization_net_exposure": 910000000.0,
  "umbrella_limit_amount": 1000000000.0
}
```

## 3. Final Test Results

| Test ID | What Was Tested | Result | Proof |
| --- | --- | --- | --- |
| `TC-001` | Admin login to live app | Pass | `200`, returned bearer token for `admin@company.com` |
| `TC-002` | Authenticated identity lookup | Pass | `200`, `/api/auth/me` returned role `admin` |
| `TC-003` | Counterparty master list availability | Pass | `200`, list contained `12` counterparties; sample names: `BP Oil International Limited`, `European Energy Exchange AG`, `Glencore Energy UK Ltd.` |
| `TC-004` | Help catalog availability | Pass | `200`, help catalog returned `17` items; first IDs: `dashboard`, `counterparties`, `counterparty-detail` |
| `TC-005` | Reference-data uniqueness validation | Pass | First create returned `201`; duplicate create returned `400` with detail `data_type and code must be unique` |
| `TC-006` | Delegation simulator | Pass | `200`, result `allowed=true`, reason `Within fallback delegation authority for 'officer'.`, `max_allowed=5000000.0` |
| `TC-007` | Market-data dry-run validation | Pass | `200`, dry-run error payload included `as_of_datetime is required` |
| `TC-008` | Market-data idempotent bulk upsert | Pass | Two upserts returned `200`; filtered query returned exactly `1` row with updated value `11.5` |
| `TC-009` | Organization umbrella tree view | Pass | `200`, Shell Group returned with rolled-up net `647127315.13`, headroom `352872684.87`, Shell Trading US counterparty ID `10` |
| `TC-010A` | Organization demo seed before fix | Fail | `500` with SQL Server deadlock victim evidence in runtime logs |
| `TC-010B` | Organization demo seed after fix | Pass | `200`, returned success payload for Shell Group seed |
| `TC-011` | Manual-trade umbrella enforcement | Pass | `403`, detail `Projected organization exposure 1,141,666,653.87 exceeds umbrella limit 1,000,000,000.00 for Shell Group.` |
| `TC-012` | Market-data summary endpoint | Pass | `200`, summary returned `point_count=1`, `stale_count=0`, `override_count=0`, `latest_as_of=2026-06-13 10:53:48` |

## 4. Pass/Fail Summary

- Total cases executed: `12`
- Passed: `11`
- Failed before fix: `1`
- Failed after fix and retest: `0`

## 5. Proof Details By Case

### `TC-001` Login

- Request: `POST /api/auth/login`
- Credentials used: seeded admin
- Result: success token returned for `user_id=5`, role `admin`

### `TC-002` Identity

- Request: `GET /api/auth/me`
- Result: confirmed authenticated admin context

### `TC-003` Counterparties

- Request: `GET /api/counterparties/`
- Result: list response returned active counterparty records; endpoint is live and populated

### `TC-004` Help Catalog

- Request: `GET /api/help/catalog`
- Result: help content is present and consumable by the app

### `TC-005` Reference Data Duplicate Guard

- Requests:
  - create unique `qa_test/AUTO_<timestamp>`
  - repeat same payload
- Result: uniqueness guard is enforced cleanly with a `400`

### `TC-006` Delegation

- Request: `POST /api/delegation/simulate`
- Payload summary: `amount=5000000`, `tenor_days=30`, `seniority_level=officer`, `limit_type=MAR`, `rating_rank=5`
- Result: deterministic fallback authority response returned

### `TC-007` Market Data Validation

- Request: `POST /api/market-data/bulk-upsert` with `dry_run=true`
- Invalid field intentionally omitted: `as_of_datetime`
- Result: row-level validation error returned as expected

### `TC-008` Market Data Idempotence

- Requests:
  - upsert unique row
  - upsert same key again with changed value
  - query by `instrument_key`
- Result: only one record remained, and it reflected the updated value

### `TC-009` Organization View

- Request: `GET /api/exposures/organization-view`
- Result:
  - Shell Group returned
  - rolled-up exposure values returned
  - headroom returned
  - Shell Trading US node resolved for downstream enforcement test

### `TC-010A` and `TC-010B` Defect Loop

- Initial request failed with a SQL Server deadlock-driven `500`
- Dev-fix agent implemented deadlock retry logic and reduced repeated sync contention
- Retest passed with a clean `200`

### `TC-011` Manual Trade Cap Enforcement

- Request: `POST /api/manual-trades/`
- Scenario: large active MTM against Shell Trading US
- Result: request blocked with `403` and explicit umbrella-limit message

### `TC-012` Market Data Summary

- Request: `GET /api/market-data/summary`
- Result: aggregate summary endpoint returned current metrics successfully

## 6. Final Status

- The requested proof package now exists in-repo.
- One genuine live defect was found during testing.
- That defect was fixed and the affected case was rerun successfully.
- At the end of the loop, all executed cases passed.
