"""
database/db.py — MVT Credit System database engine and session management.

Engine creation is deferred until first use so callers can set DATABASE_URL
in os.environ before importing this module (required for testing with SQLite).
"""
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy.pool import StaticPool
import logging
import os
import time
from dotenv import load_dotenv

load_dotenv()

SLOW_QUERY_MS = float(os.getenv("SQL_SLOW_QUERY_MS", "250"))
sql_logger = logging.getLogger("mvt_credit.sql")


class Base(DeclarativeBase):
    pass


def _get_database_url() -> str:
    return os.getenv(
        "DATABASE_URL",
        "sqlite:///./dev_credit.db",
    )


# Module-level singletons — None until first call to _get_engine()
_engine = None
_SessionLocal = None


def _get_engine():
    """Return the SQLAlchemy engine, creating it on first call."""
    global _engine, _SessionLocal
    if _engine is not None:
        return _engine

    url = _get_database_url()
    if url.startswith("mssql"):
        _engine = create_engine(
            url,
            pool_size=10,
            max_overflow=20,
            pool_timeout=30,
            pool_recycle=1800,
            pool_pre_ping=True,
            echo=False,
        )
    else:
        sqlite_connect_args = {"check_same_thread": False, "timeout": 30}
        is_in_memory = url in {"sqlite://", "sqlite:///:memory:"} or ":memory:" in url

        if is_in_memory:
            _engine = create_engine(
                url,
                connect_args=sqlite_connect_args,
                poolclass=StaticPool,
                echo=False,
            )
        else:
            _engine = create_engine(
                url,
                connect_args=sqlite_connect_args,
                pool_pre_ping=True,
                echo=False,
            )

    @event.listens_for(_engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        if _get_database_url().startswith("sqlite"):
            cursor = dbapi_connection.cursor()
            # Try WAL first; fall back to off for restricted filesystems (e.g. CIFS mounts)
            try:
                cursor.execute("PRAGMA journal_mode=WAL")
                result = cursor.fetchone()
                if not result or result[0].upper() != "WAL":
                    raise Exception("WAL not available")
            except Exception:
                try:
                    cursor.execute("PRAGMA journal_mode=off")
                    cursor.fetchone()
                except Exception:
                    pass
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            except Exception:
                pass
            try:
                cursor.execute("PRAGMA synchronous=OFF")
            except Exception:
                pass
            try:
                cursor.execute("PRAGMA cache_size=10000")
            except Exception:
                pass
            cursor.close()

    @event.listens_for(_engine, "before_cursor_execute")
    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        conn.info.setdefault("query_start_time", []).append(time.perf_counter())

    @event.listens_for(_engine, "after_cursor_execute")
    def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        try:
            started = conn.info["query_start_time"].pop(-1)
        except Exception:
            return
        elapsed_ms = (time.perf_counter() - started) * 1000
        if elapsed_ms >= SLOW_QUERY_MS:
            compact_sql = " ".join(statement.split())
            sql_logger.warning(
                "Slow SQL %.1fms rows=%s sql=%s",
                elapsed_ms,
                cursor.rowcount,
                compact_sql[:500],
            )

    _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)
    return _engine


def get_database_url() -> str:
    """Return the current DATABASE_URL (reads env at call time)."""
    return _get_database_url()


# ── Public aliases ────────────────────────────────────────────────────────────
# These are *functions* that return the singleton objects.  We also expose
# module-level `engine` and `SessionLocal` names via __getattr__ so that
# `from database.db import engine` works without triggering early construction.

def get_database_dialect(bind=None) -> str:
    target = bind if bind is not None else _get_engine()
    try:
        return target.dialect.name.lower()
    except Exception:
        return "unknown"


def is_sql_server(bind=None) -> bool:
    return get_database_dialect(bind).startswith("mssql")


def is_sqlite(bind=None) -> bool:
    return get_database_dialect(bind) == "sqlite"


def get_active_ai_connector(db, provider: str | None = None):
    """Return the active AI model connector row, optionally filtered by provider."""
    try:
        sql = (
            "SELECT id, provider, host_url, api_key, extra_config "
            "FROM external_connectors "
            "WHERE connector_type='ai_model' AND is_active=1 "
        )
        params = {}
        if provider:
            sql += "AND provider = :provider "
            params["provider"] = provider
        sql += "ORDER BY updated_at DESC"
        row = db.execute(text(sql), params).fetchone()
        return row
    except Exception:
        return None


def test_db_connection() -> bool:
    try:
        with _get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def get_db():
    """FastAPI dependency that yields a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables. Works for both SQLite and SQL Server."""
    import logging as _logging
    _log = _logging.getLogger(__name__)
    eng = _get_engine()
    try:
        from database.models import Base as _Base  # noqa: F401 — registers all ORM models
        Base.metadata.create_all(bind=eng)
        _log.info("Base.metadata.create_all() completed")
    except Exception as e:
        _log.warning("Base.metadata.create_all failed: %s", e)

    # Run legacy schema.sql only for SQLite (it has SQLite-specific syntax)
    if is_sqlite():
        schema_path = "database/schema.sql"
        if os.path.exists(schema_path):
            with open(schema_path, "r") as f:
                sql = f.read()
            with eng.connect() as conn:
                for statement in sql.split(";"):
                    stmt = statement.strip()
                    if stmt and not stmt.startswith("--"):
                        try:
                            conn.execute(text(stmt))
                        except Exception:
                            pass
                conn.commit()
    return True


def run_migrations():
    """Add missing columns to existing tables via run_migrations in migrations.py."""
    from database.migrations import run_migrations as _run_migrations
    return _run_migrations(_get_engine())


# ── Lazy module-level attributes ──────────────────────────────────────────────
# `engine` and `SessionLocal` are resolved lazily so that DATABASE_URL set in
# os.environ before the first import is honoured.

class _LazySessionLocal:
    """Callable that delegates to the real sessionmaker on first use."""

    def __call__(self, *args, **kwargs):
        _get_engine()  # ensure _SessionLocal is built
        return _SessionLocal(*args, **kwargs)

    def configure(self, **kwargs):
        _get_engine()
        return _SessionLocal.configure(**kwargs)

    def __repr__(self):
        if _SessionLocal is None:
            return "<LazySessionLocal (not yet initialised)>"
        return repr(_SessionLocal)


class _LazyEngine:
    """
    Thin proxy that forwards every attribute access / call to the real engine.
    SQLAlchemy's inspect() uses type-based dispatch, so we also expose
    __class__ as the real engine's class to make inspect() work.
    """

    # SQLAlchemy inspection looks at the object's *class* to find an inspector.
    # We override __class__ so isinstance checks against Engine pass.
    @property
    def __class__(self):
        return type(_get_engine())

    def __getattr__(self, name):
        return getattr(_get_engine(), name)

    def __repr__(self):
        return repr(_get_engine())

    # Explicit forwarding for the most common use-cases (avoids __getattr__
    # recursion issues with some Python internals).
    def connect(self, *a, **kw):
        return _get_engine().connect(*a, **kw)

    def begin(self, *a, **kw):
        return _get_engine().begin(*a, **kw)

    def dispose(self, *a, **kw):
        return _get_engine().dispose(*a, **kw)

    @property
    def dialect(self):
        return _get_engine().dialect

    @property
    def url(self):
        return _get_engine().url

    @property
    def pool(self):
        return _get_engine().pool


engine = _LazyEngine()
SessionLocal = _LazySessionLocal()

# Register _LazyEngine with SQLAlchemy's inspection system so that
# sqlalchemy.inspect(engine) works even though engine is a proxy.
try:
    from sqlalchemy.inspection import _registrars
    from sqlalchemy.engine.base import Engine as _SAEngine
    _registrars[_LazyEngine] = _registrars[_SAEngine]
except Exception:
    pass

# Make DATABASE_URL a readable module attribute (evaluates lazily)
DATABASE_URL = property(_get_database_url)  # type: ignore[assignment]
