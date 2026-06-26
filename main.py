"""
main.py — MVT-Credit FastAPI Application Entry Point
ETRM Credit Management System
"""
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from database.db import init_db, run_migrations

# ── Configure logging ────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("mvt_credit")
request_logger = logging.getLogger("mvt_credit.requests")


def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def should_auto_seed() -> bool:
    database_url = os.getenv("DATABASE_URL", "")
    default = not database_url.startswith("mssql")
    return _env_flag("AUTO_SEED_ON_STARTUP", default)


def should_start_scheduler() -> bool:
    return _env_flag("ENABLE_BACKGROUND_SCHEDULER", False)


def should_run_startup_migrations() -> bool:
    database_url = os.getenv("DATABASE_URL", "sqlite:///./dev_credit.db")
    if not database_url.startswith("sqlite"):
        return _env_flag("RUN_DB_MIGRATIONS_ON_STARTUP", True)

    sqlite_path = database_url.replace("sqlite:///", "", 1)
    if sqlite_path in {"", ":memory:"} or ":memory:" in database_url:
        return True

    default = not os.path.exists(sqlite_path)
    return _env_flag("RUN_DB_MIGRATIONS_ON_STARTUP", default)


# ── Request / Response logging middleware ────────────────────────────────────
class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        client = request.client.host if request.client else "unknown"
        request_logger.info(
            "→ %s %s  [client=%s]", request.method, request.url.path, client
        )
        try:
            response = await call_next(request)
        except Exception as exc:
            elapsed = (time.perf_counter() - start) * 1000
            request_logger.error(
                "✗ %s %s  ERROR=%s  %.1fms", request.method, request.url.path, exc, elapsed
            )
            raise
        elapsed = (time.perf_counter() - start) * 1000
        level = logging.WARNING if response.status_code >= 400 else logging.INFO
        request_logger.log(
            level,
            "← %s %s  status=%d  %.1fms",
            request.method, request.url.path, response.status_code, elapsed,
        )
        return response


# ── Scheduler setup ──────────────────────────────────────────────────────────
def _build_scheduler():
    from apscheduler.schedulers.asyncio import AsyncIOScheduler

    scheduler = AsyncIOScheduler(timezone="UTC")

    # Breach monitor — every 60 s
    try:
        from feeds.breach_monitor import run_breach_monitor
        scheduler.add_job(run_breach_monitor, "interval", seconds=60, id="breach_monitor")
    except ImportError:
        logger.warning("breach_monitor job not yet available — skipping.")

    # Rating alerts — every 5 minutes
    try:
        from feeds.rating_alerts import check_rating_changes
        scheduler.add_job(check_rating_changes, "interval", minutes=5, id="rating_alerts")
    except ImportError:
        logger.warning("rating_alerts job not yet available — skipping.")

    # ETRM feed sync — every 30 s
    try:
        from jobs.etrm_feed_sync import run_etrm_feed_sync
        scheduler.add_job(run_etrm_feed_sync, "interval", seconds=30, id="etrm_feed_sync")
    except ImportError:
        logger.warning("etrm_feed_sync job not yet available — skipping.")

    # Reservation expiry — every 60 s
    try:
        from jobs.reservation_expiry import run_reservation_expiry
        scheduler.add_job(run_reservation_expiry, "interval", seconds=60, id="reservation_expiry")
    except ImportError:
        logger.warning("reservation_expiry job not yet available — skipping.")

    # Review date check — daily 07:00 UTC
    try:
        from jobs.review_date_check import run_review_date_check
        scheduler.add_job(
            run_review_date_check, "cron", hour=7, minute=0, id="review_date_check"
        )
    except ImportError:
        logger.warning("review_date_check job not yet available — skipping.")

    # Health score refresh — daily 07:30 UTC
    try:
        from jobs.health_score_refresh import run_health_score_refresh
        scheduler.add_job(
            run_health_score_refresh, "cron", hour=7, minute=30, id="health_score_refresh"
        )
    except ImportError:
        logger.warning("health_score_refresh job not yet available — skipping.")

    # Morning brief — daily 07:45 UTC
    try:
        from jobs.morning_brief import run_morning_brief
        scheduler.add_job(
            run_morning_brief, "cron", hour=7, minute=45, id="morning_brief"
        )
    except ImportError:
        logger.warning("morning_brief job not yet available — skipping.")

    # Dashboard snapshot refresh — every 5 minutes
    try:
        from jobs.dashboard_snapshot_refresh import run_dashboard_snapshot_refresh
        scheduler.add_job(
            run_dashboard_snapshot_refresh,
            "interval",
            minutes=5,
            id="dashboard_snapshot_refresh",
        )
    except ImportError:
        logger.warning("dashboard_snapshot_refresh job not yet available — skipping.")

    # Application snapshots — every 5 minutes
    try:
        from jobs.application_snapshot_refresh import run_application_snapshot_refresh
        scheduler.add_job(
            run_application_snapshot_refresh,
            "interval",
            minutes=5,
            id="application_snapshot_refresh",
        )
    except ImportError:
        logger.warning("application_snapshot_refresh job not yet available — skipping.")

    return scheduler


# ── Lifespan ─────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("=== MVT-Credit starting up ===")

    # 1. Initialise database
    logger.info("Initialising database …")
    init_db()
    if should_run_startup_migrations():
        run_migrations()
    else:
        logger.info("Startup migrations skipped for existing SQLite database.")
    logger.info("Database ready.")

    # 2. Seed database if empty
    if should_auto_seed():
        try:
            from database.seed import run_seed
            run_seed()
        except Exception as exc:
            logger.warning("Seed skipped or failed: %s", exc)
    else:
        logger.info("Automatic seed disabled for this environment.")

    try:
        from database.db import SessionLocal
        from ai.agent_runtime import ensure_default_ai_studio
        db = SessionLocal()
        try:
            ensure_default_ai_studio(db)
        finally:
            db.close()
    except Exception as exc:
        logger.warning("AI Studio seed skipped or failed: %s", exc)

    # 3. Start background scheduler
    scheduler = None
    if should_start_scheduler():
        scheduler = _build_scheduler()
        scheduler.start()
        logger.info("Background scheduler started (%d jobs).", len(scheduler.get_jobs()))
    else:
        logger.info("Background scheduler disabled for this environment.")

    yield  # ── application runs ──

    logger.info("=== MVT-Credit shutting down ===")
    if scheduler is not None:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")


# ── App factory ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="MVT-Credit",
    description="ETRM Credit Management System",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# ── Rate limiter ──────────────────────────────────────────────────────────────
from api.rate_limit import limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# ── Middleware ────────────────────────────────────────────────────────────────
app.add_middleware(RequestLoggingMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With"],
    expose_headers=["Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    ct = response.headers.get("content-type", "")
    is_api = request.url.path.startswith("/api/")
    if request.url.path.startswith("/static/") and response.status_code < 400:
        response.headers["Cache-Control"] = "public, max-age=86400, immutable"
    if is_api and "text/event-stream" not in ct:
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


# ── Health endpoints ──────────────────────────────────────────────────────────
@app.get("/api/db-status", tags=["System"])
async def db_status():
    """Diagnostic: shows DB connection, version, and all table names."""
    from database.db import engine, get_database_url
    from sqlalchemy import inspect as sa_inspect, text
    DATABASE_URL = get_database_url()
    result = {
        "database_url": DATABASE_URL[:60] + "..." if len(DATABASE_URL) > 60 else DATABASE_URL,
        "db_type": "sql_server" if DATABASE_URL.startswith("mssql") else "sqlite",
        "connected": False,
        "server_version": None,
        "tables": [],
        "error": None,
    }
    try:
        with engine.connect() as conn:
            if DATABASE_URL.startswith("mssql"):
                result["server_version"] = conn.execute(text("SELECT @@VERSION")).scalar()[:80]
            else:
                result["server_version"] = "SQLite"
            result["connected"] = True
        inspector = sa_inspect(engine)
        result["tables"] = sorted(inspector.get_table_names())
        result["table_count"] = len(result["tables"])
    except Exception as e:
        result["error"] = str(e)
    return result


@app.get("/api/health", tags=["System"])
async def health():
    return {
        "status": "ok",
        "app": "MVT-Credit",
        "version": "1.0.0",
        "description": "ETRM Credit Management System",
    }


@app.get("/api/health/db", tags=["System"])
async def health_db():
    from database.db import test_db_connection
    result = test_db_connection()
    return {"database": result}


# ── API routers ───────────────────────────────────────────────────────────────
from api.auth           import router as auth_router
from api.users          import router as users_router

# Routers added progressively as modules are built (Phase 2+)
try:
    from api.counterparties  import router as counterparties_router
    app.include_router(counterparties_router, prefix="/api/counterparties", tags=["Counterparties"])
except ImportError:
    logger.warning("api.counterparties not yet available.")

try:
    from api.credit_limits   import router as credit_limits_router
    app.include_router(credit_limits_router, prefix="/api/credit-limits", tags=["Credit Limits"])
    app.include_router(credit_limits_router, prefix="/api/limits", tags=["Credit Limits (alias)"])
except ImportError:
    logger.warning("api.credit_limits not yet available.")

try:
    from api.credit_ratings  import router as credit_ratings_router
    app.include_router(credit_ratings_router, prefix="/api/credit-ratings", tags=["Credit Ratings"])
    app.include_router(credit_ratings_router, prefix="/api/ratings", tags=["Credit Ratings (alias)"])
except ImportError:
    logger.warning("api.credit_ratings not yet available.")

try:
    from api.pre_deal_check  import router as pre_deal_check_router
    app.include_router(pre_deal_check_router, prefix="/api/pre-deal-check", tags=["Pre-Deal Check"])
    app.include_router(pre_deal_check_router, prefix="/api/pre-deal",       tags=["Pre-Deal Check (alias)"])
except ImportError:
    logger.warning("api.pre_deal_check not yet available.")

try:
    from api.exposures       import router as exposures_router
    app.include_router(exposures_router, prefix="/api/exposures", tags=["Exposures"])
except ImportError:
    logger.warning("api.exposures not yet available.")

try:
    from api.atlas_credit import router as atlas_credit_router
    app.include_router(atlas_credit_router, prefix="/api/atlas/credit", tags=["Atlas Credit"])
except ImportError:
    logger.warning("api.atlas_credit not yet available.")

try:
    from api.exceeds         import router as exceeds_router
    app.include_router(exceeds_router, prefix="/api/exceeds", tags=["Exceeds"])
except ImportError:
    logger.warning("api.exceeds not yet available.")

try:
    from api.trade_limits    import router as trade_limits_router
    app.include_router(trade_limits_router, prefix="/api/trade-limits", tags=["Trade Limits"])
except ImportError:
    logger.warning("api.trade_limits not yet available.")

try:
    from api.dashboard       import router as dashboard_router
    app.include_router(dashboard_router, prefix="/api/dashboard", tags=["Dashboard"])
except ImportError:
    logger.warning("api.dashboard not yet available.")

try:
    from api.chat            import router as chat_router
    app.include_router(chat_router, prefix="/api/chat", tags=["AI Chat"])
except ImportError:
    logger.warning("api.chat not yet available.")

try:
    from api.ai_assist       import router as ai_assist_router
    app.include_router(ai_assist_router, prefix="/api/ai-assist", tags=["AI Assist"])
except ImportError:
    logger.warning("api.ai_assist not yet available.")

try:
    from api.configuration   import router as configuration_router
    app.include_router(configuration_router, prefix="/api/configuration", tags=["Configuration"])
except ImportError:
    logger.warning("api.configuration not yet available.")

try:
    from api.ai_settings     import router as ai_settings_router
    app.include_router(ai_settings_router, prefix="/api/ai-settings", tags=["AI Settings"])
    app.include_router(ai_settings_router, prefix="/api/ai",           tags=["AI Settings (alias)"])
except ImportError:
    logger.warning("api.ai_settings not yet available.")

try:
    from api.ai_studio       import router as ai_studio_router
    app.include_router(ai_studio_router, prefix="/api/ai-studio", tags=["AI Studio"])
except ImportError:
    logger.warning("api.ai_studio not yet available.")

try:
    from api.ai_observability import router as ai_observability_router
    app.include_router(ai_observability_router, prefix="/api/ai-observability", tags=["AI Observability"])
except ImportError:
    logger.warning("api.ai_observability not yet available.")

try:
    from api.reference_data import router as reference_data_router
    app.include_router(reference_data_router, prefix="/api/reference-data", tags=["Reference Data"])
except ImportError:
    logger.warning("api.reference_data not yet available.")

try:
    from api.delegation import router as delegation_router
    app.include_router(delegation_router, prefix="/api/delegation", tags=["Delegation"])
except ImportError:
    logger.warning("api.delegation not yet available.")

try:
    from api.manual_trades import router as manual_trades_router
    app.include_router(manual_trades_router, prefix="/api/manual-trades", tags=["Manual Trades"])
except ImportError:
    logger.warning("api.manual_trades not yet available.")

try:
    from api.market_data import router as market_data_router
    app.include_router(market_data_router, prefix="/api/market-data", tags=["Market Data"])
except ImportError:
    logger.warning("api.market_data not yet available.")

try:
    from api.credit_notes import router as credit_notes_router
    app.include_router(credit_notes_router, prefix="/api/credit-notes", tags=["Credit Notes"])
except ImportError:
    logger.warning("api.credit_notes not yet available.")

try:
    from api.help import router as help_router
    app.include_router(help_router, prefix="/api/help", tags=["Help"])
except ImportError:
    logger.warning("api.help not yet available.")

# Always-present routers
app.include_router(auth_router,  prefix="/api/auth",  tags=["Auth"])
app.include_router(users_router, prefix="/api/users", tags=["Users"])


# ── Static files & SPA catch-all ─────────────────────────────────────────────
STATIC_DIR = os.path.join(os.path.dirname(__file__), "frontend", "static")
HELP_DOCS_DIR = os.path.join(os.path.dirname(__file__), "docs", "help")
INDEX_HTML = os.path.join(os.path.dirname(__file__), "frontend", "index.html")

if os.path.isdir(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
if os.path.isdir(HELP_DOCS_DIR):
    app.mount("/help-docs", StaticFiles(directory=HELP_DOCS_DIR), name="help-docs")


@app.get("/", include_in_schema=False)
async def serve_root():
    """Serve frontend — no auth required."""
    if os.path.exists(INDEX_HTML):
        return FileResponse(INDEX_HTML)
    return JSONResponse({"message": "MVT-Credit API running."})


@app.get("/favicon.ico", include_in_schema=False)
async def serve_favicon():
    return JSONResponse({}, status_code=204)


@app.get("/{full_path:path}", include_in_schema=False)
async def spa_catch_all(full_path: str, request: Request):
    """Serve the SPA index.html for all non-API routes."""
    if full_path.startswith("api/"):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    if os.path.exists(INDEX_HTML):
        return FileResponse(INDEX_HTML)
    return JSONResponse(
        {"message": "MVT-Credit API running. Frontend not yet deployed."},
        status_code=200,
    )


# ── Dev entry point ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True, log_level="info")
