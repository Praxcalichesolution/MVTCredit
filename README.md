# MVT Credit

MVT Credit is a FastAPI-based credit risk workbench for energy and commodity trading workflows. It includes counterparty management, credit limits, exposure monitoring, breach handling, ratings, manual trade capture, market data maintenance, and AI-assisted analysis surfaces.

## Stack

- Python + FastAPI
- SQLAlchemy ORM
- SQL Server or SQLite
- Vanilla JS frontend
- Optional Anthropic or local LLM integration

## Quick Start

1. Create a virtual environment and install dependencies.
2. Copy `.env.template` to `.env`.
3. Choose a database:
   - For a simple local run, set `DATABASE_URL=sqlite:///./dev_credit.db`
   - For shared environments, use the SQL Server connection string pattern in `.env.template`
4. Start the app:

```powershell
python serve.py
```

5. Open:

```text
http://127.0.0.1:8008
```

## Environment Notes

- `serve.py` starts the app on port `8008`
- `scripts/start-local-demo.ps1` starts the local demo and writes `mvt-credit-server.pid`
- `scripts/stop-local-demo.ps1` stops the local demo
- Background jobs are controlled by `ENABLE_BACKGROUND_SCHEDULER`
- Auto-seeding is controlled by `AUTO_SEED_ON_STARTUP`
- Startup migrations are controlled by `RUN_DB_MIGRATIONS_ON_STARTUP`
- Breach alert email settings use `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` or `SMTP_PASSWORD`, plus `BREACH_ALERT_EMAILS` or `BREACH_ALERT_RECIPIENTS`

## Validation

Useful local checks:

```powershell
python -m compileall .
python -c "import main; print('IMPORT_OK')"
```

## Repository Layout

- `api/` FastAPI route modules
- `ai/` AI orchestration, prompts, adapters, and observability
- `calculators/` deterministic financial and credit calculations
- `database/` ORM models, DB helpers, migrations, and seed data
- `feeds/` background feed and monitoring jobs
- `frontend/` static SPA assets
- `jobs/` scheduled refresh and sync tasks

## Notes

- The repo intentionally ignores local logs, SQLite files, caches, and `.env`
- This repository currently does not include a license file
