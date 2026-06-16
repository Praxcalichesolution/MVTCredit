# Help Center and SQL Server Update

Date: 2026-06-12
Project: MVT-Credit
Status: Complete
Completion: 100%

## Scope
- Improve Help Center left-panel layout and split-view usability
- Store help content in a source-managed folder
- Wire the app to the provided SQL Server database
- Keep page help and copilot guidance aligned with the new help source
- Capture implementation, testing, and bug-fix notes

## Agent Roles
- Project manager / integrator: mainline implementation, SQL wiring, bug fixing, validation, and documentation
- Business analyst agent (`Leibniz`): consolidated requirements and acceptance criteria for help, page help, AI affordances, and SQL delivery
- AI architect agent (`Cicero`): recommended shared help/action registry direction, stronger page-aware help, and deterministic action patterns
- Developer agent (`Meitner`): independently confirmed the split-view Help Center direction and validation approach
- Developer agent (`Galileo`): independently proposed a file-backed help catalog structure with validation
- Testing agent (`Hume`): assigned for verification pass

## Implemented Changes
- Moved help content out of hardcoded Python and into `docs/help/catalog.json`
- Refactored `ai/help_catalog.py` to load help content from the source folder
- Reworked Help Center UI into a cleaner two-panel layout with a stronger left documentation tree
- Switched Help Center search to use the backend ranked search endpoint when searching
- Added safer SQL startup behavior with `AUTO_SEED_ON_STARTUP`
- Created a local `.env` using the provided SQL Server connection string
- Fixed SQL Server ORM compatibility issues by bounding indexed and unique string columns in `database/models.py`
- Performed a one-time manual seed so the SQL-backed app remains usable for demo and testing while auto-seed stays disabled on restart
- Added a navigation request guard to reduce stale async screen renders during rapid screen changes

## Files Updated
- `.env`
- `.env.template`
- `ai/help_catalog.py`
- `database/models.py`
- `docs/help/catalog.json`
- `docs/help/README.md`
- `frontend/index.html`
- `frontend/static/css/main.css`
- `frontend/static/js/app.js`
- `frontend/static/js/dashboard.js`
- `frontend/static/js/help.js`
- `main.py`

## Bugs Found and Fixes
- Bug: SQL Server startup failed because unique or indexed text columns were being created as `VARCHAR(MAX)`, which SQL Server does not allow in key columns.
  - Assigned to: mainline developer
  - Fix: changed key/indexed ORM text columns in `database/models.py` to bounded `String(length)` types
  - Result: `init_db()` and `run_migrations()` succeeded against SQL Server

- Bug: Automatic startup seeding would be risky on a persistent SQL Server database.
  - Assigned to: mainline developer
  - Fix: added `AUTO_SEED_ON_STARTUP`, default-safe for MSSQL via environment configuration
  - Result: app can start against SQL Server without re-seeding demo data on every restart

- Observation: browser automation produced duplicate login requests during one visual verification flow, which made Help Center route verification noisy.
  - Assigned to: mainline developer
  - Mitigation: moved initial dashboard navigation earlier in the login flow and added a navigation request guard for async screen loaders
  - Result: reduced stale-render risk; API and backend validation passed cleanly

## Test Cases
- TC01: Load help catalog directly from source-backed loader
  - Method: Python smoke test via `ai.help_catalog.get_help_catalog()`
  - Result: Passed
  - Notes: 16 help articles loaded from `docs/help/catalog.json`

- TC02: Search help content
  - Method: Python smoke test and HTTP `/api/help/search`
  - Result: Passed
  - Notes: `manual trade` returned `manual-trades` as the top result

- TC03: Fetch specific help article
  - Method: HTTP `GET /api/help/article/config`
  - Result: Passed
  - Notes: returned the expected `config` help article

- TC04: Validate SQL connection
  - Method: `test_db_connection()`
  - Result: Passed
  - Notes: connection to the provided SQL Server succeeded

- TC05: Build SQL schema and run migrations
  - Method: `init_db()` and `run_migrations()`
  - Result: Passed after ORM type fix
  - Notes: schema creation completed successfully on MSSQL

- TC06: Seed SQL database once for usability
  - Method: manual execution of `run_all_seeds()`
  - Result: Passed
  - Notes: users and demo data were created; a bcrypt-version warning was emitted by passlib but seeding completed

- TC07: Login against SQL-backed app
  - Method: HTTP `POST /api/auth/login`
  - Result: Passed
  - Notes: `anna.smith@company.com` authenticated successfully

- TC08: Validate DB status endpoint
  - Method: HTTP `GET /api/db-status`
  - Result: Passed
  - Notes: reported `db_type=sql_server`, `connected=true`, and table inventory

- TC09: Validate DB health endpoint
  - Method: HTTP `GET /api/health/db`
  - Result: Passed
  - Notes: returned `database=true`

- TC10: Validate frontend script syntax
  - Method: Node parse check for `app.js`, `dashboard.js`, `help.js`, and `ai-chat.js`
  - Result: Passed

## Test Result Summary
- Passed: 10
- Failed: 0
- Fixed during run: 2
- Residual notes: browser-based visual verification was partially impacted by duplicate automated login posts, but backend, startup, and help APIs validated successfully

## Runtime Notes
- SQL Server is now the active configured database via `.env`
- Automatic startup seeding is disabled to protect the SQL environment on restart
- Help content is now maintained under `docs/help/`
