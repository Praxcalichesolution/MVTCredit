# Test Case Matrix

Date: 2026-06-13  
Application under test: `http://127.0.0.1:8010`  
Scope basis:

- `Radiant_Credit_Module_Spec_Sheet.docx`
- `FromDuke.txt`
- `REQUIREMENT_TRACEABILITY_MATRIX.md`
- `PROJECT_STATUS_AND_TEST_LOG_2026-06-12.md`

## Scope Notes

- This matrix covers the delivered standalone/admin-heavy Phase 1 wave and the organization umbrella feature.
- Deferred Radiant modules `M-09` through `M-19` are out of scope for this pass.
- Cases were prioritized toward executable API/application checks with direct proof artifacts.

## Cases

| Test ID | Requirement Source | Objective | Preconditions | Steps | Expected Result | Proof Artifact |
| --- | --- | --- | --- | --- | --- | --- |
| `TC-001` | Cross-cutting access control | Verify seeded admin can authenticate to the live app | App running on `8010` | `POST /api/auth/login` with seeded admin credentials | `200` and bearer token returned | Login response JSON |
| `TC-002` | Cross-cutting identity/roles | Verify authenticated identity resolves correctly | Valid bearer token from `TC-001` | `GET /api/auth/me` | `200` and role resolves as `admin` | `/api/auth/me` response |
| `TC-003` | `FromDuke` P1 item 1, Radiant `M-01` | Verify counterparties master list is available | Valid bearer token | `GET /api/counterparties/` | `200` and non-empty counterparty list | Counterparty list sample |
| `TC-004` | Help Center follow-up scope | Verify help catalog is available to the app | Valid bearer token | `GET /api/help/catalog` | `200` and non-empty help catalog payload | Help catalog item count and sample IDs |
| `TC-005` | `FromDuke` P1 item 8, Radiant `M-08` | Verify reference data uniqueness validation | Valid bearer token with admin access | Create unique reference item, then post the same payload again | First request `201`, second request `400` with uniqueness detail | Create response + duplicate rejection detail |
| `TC-006` | `FromDuke` P1 item 4, Radiant `M-04` | Verify delegation simulation returns a deterministic decision | Valid bearer token | `POST /api/delegation/simulate` with amount, tenor, level, and limit type | `200` with simulation result including `allowed` and authority explanation | Delegation simulation JSON |
| `TC-007` | Cross-cutting bulk upload + validation, Radiant `M-06` | Verify market-data dry-run rejects missing required `as_of_datetime` | Valid bearer token | `POST /api/market-data/bulk-upsert` with `dry_run=true` and invalid row | `200` dry-run result with row-level validation error | Dry-run error payload |
| `TC-008` | Cross-cutting bulk upload + validation, Radiant `M-06` | Verify market-data bulk upsert is idempotent for matching key fields | Valid bearer token | Upsert one unique market-data row twice with same composite key and changed value, then query by instrument key | Two `200` upserts, query returns exactly one row with updated value | Upsert responses + filtered list response |
| `TC-009` | Organization umbrella follow-up scope | Verify organization tree view returns Shell group roll-up data | Valid bearer token and seeded Shell demo data | `GET /api/exposures/organization-view` | `200`, Shell Group present, Shell Trading US node present, headroom and rolled-up net returned | Organization-view response sample |
| `TC-010A` | Organization umbrella follow-up scope | Verify organization demo seed endpoint under live scheduler load | Valid bearer token | `POST /api/exposures/organization-demo-seed` during live app activity | Should succeed without `500` | Runtime log evidence if failure occurs |
| `TC-010B` | Organization umbrella follow-up scope | Retest organization demo seed after any defect fix | Same as `TC-010A` | Repeat `POST /api/exposures/organization-demo-seed` after fix | `200` and seed success JSON | Successful seed response JSON |
| `TC-011` | `FromDuke` P1 item 5 and umbrella enforcement | Verify manual trade creation is blocked when projected group exposure breaches umbrella cap | Valid bearer token and Shell Trading US counterparty ID | `POST /api/manual-trades/` with large active MTM for Shell US | `403` with umbrella-limit breach detail | Manual-trade rejection JSON |
| `TC-012` | `FromDuke` P1 item 6, Radiant `M-06` | Verify market-data summary endpoint returns current aggregate stats | Valid bearer token | `GET /api/market-data/summary` | `200` and summary fields returned | Summary response JSON |
