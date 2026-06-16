"""
MVT Credit System — column-level migrations.
run_migrations(engine) is called from db.run_migrations() on every startup.
Uses SQLAlchemy inspect — works for BOTH SQLite and SQL Server.
Idempotent: only adds columns that do not already exist.
"""
import logging
from sqlalchemy import inspect as sa_inspect, text as sa_text

_log = logging.getLogger(__name__)
STARTUP_MIGRATION_SIGNATURE = "2026-06-16-startup-v2-credit-notes"
STARTUP_MIGRATION_KEY = "system.startup_migration_signature"


def _is_mssql(engine) -> bool:
    try:
        return engine.dialect.name.lower().startswith("mssql")
    except Exception:
        return False


def run_migrations(engine):
    """
    Add missing columns to existing tables.
    Column migrations: (table, column, sql_server_type, sqlite_type)
    """
    # Phase-1 and future phase columns for MVT Credit tables
    migrations = [
        # counterparties — AI enrichment fields (Phase 2+)
        ("counterparties", "ai_credit_brief",           "NVARCHAR(MAX)",  "TEXT"),
        ("counterparties", "ai_brief_updated_at",       "DATETIME2",      "DATETIME"),
        ("counterparties", "credit_health_score",       "FLOAT",          "REAL"),
        ("counterparties", "health_score_updated_at",   "DATETIME2",      "DATETIME"),

        # credit_limits — AI recommendation field (Phase 2+)
        ("credit_limits",  "ai_recommendation",         "NVARCHAR(MAX)",  "TEXT"),
        ("credit_limits",  "ratchet_active",             "BIT DEFAULT 0",  "INTEGER DEFAULT 0"),
        ("credit_limits",  "has_covenants",              "BIT DEFAULT 0",  "INTEGER DEFAULT 0"),

        # credit_ratings — AI impact field (Phase 2+)
        ("credit_ratings", "ai_impact_analysis",        "NVARCHAR(MAX)",  "TEXT"),

        # excesses — AI triage field (Phase 2+)
        ("excesses",       "ai_triage_note",            "NVARCHAR(MAX)",  "TEXT"),
        ("excesses",       "resolved_at",               "DATETIME2",      "DATETIME"),

        # counterparty_documents — file storage + AI extraction (Phase 2+)
        ("counterparty_documents", "file_content",         "NVARCHAR(MAX)", "TEXT"),
        ("counterparty_documents", "ai_extracted_content", "NVARCHAR(MAX)", "TEXT"),

        # users — dashboard personalisation (Phase 2+)
        ("users",          "dashboard_layout",          "NVARCHAR(MAX)",  "TEXT"),
        ("users",          "seniority_level",           "NVARCHAR(50)",   "TEXT"),
        ("users",          "desk",                      "NVARCHAR(200)",  "TEXT"),
        ("users",          "title",                     "NVARCHAR(200)",  "TEXT"),

        # chat_history — extended context fields (Phase 2+)
        ("chat_history",   "record_context",            "NVARCHAR(MAX)",  "TEXT"),
        ("chat_history",   "last_action",               "NVARCHAR(500)",  "TEXT"),

        # exposures — PFE field (Phase 2+)
        ("exposures",      "pfe",                       "FLOAT",          "REAL"),
        ("exposures",      "source",                    "NVARCHAR(200)",  "TEXT"),

        # limit_reservations — deal ref (Phase 2+)
        ("limit_reservations", "deal_ref",              "NVARCHAR(200)",  "TEXT"),

        # limit_reallocations — notes (Phase 2+)
        ("limit_reallocations", "notes",                "NVARCHAR(MAX)",  "TEXT"),

        # app_config — description column (belt-and-braces — already in model)
        ("app_config",     "description",               "NVARCHAR(500)",  "TEXT"),
    ]

    index_migrations = [
        (
            "idx_counterparties_legal_name",
            "counterparties",
            "CREATE INDEX idx_counterparties_legal_name ON counterparties (legal_name)",
            "CREATE INDEX IF NOT EXISTS idx_counterparties_legal_name ON counterparties (legal_name)",
        ),
        (
            "idx_counterparties_status_country",
            "counterparties",
            "CREATE INDEX idx_counterparties_status_country ON counterparties (status, country_domicile)",
            "CREATE INDEX IF NOT EXISTS idx_counterparties_status_country ON counterparties (status, country_domicile)",
        ),
        (
            "idx_credit_limits_cp_status",
            "credit_limits",
            "CREATE INDEX idx_credit_limits_cp_status ON credit_limits (counterparty_id, status)",
            "CREATE INDEX IF NOT EXISTS idx_credit_limits_cp_status ON credit_limits (counterparty_id, status)",
        ),
        (
            "idx_credit_limits_counterparty",
            "credit_limits",
            "CREATE INDEX idx_credit_limits_counterparty ON credit_limits (counterparty_id)",
            "CREATE INDEX IF NOT EXISTS idx_credit_limits_counterparty ON credit_limits (counterparty_id)",
        ),
        (
            "idx_credit_limits_cp_type_status",
            "credit_limits",
            "CREATE INDEX idx_credit_limits_cp_type_status ON credit_limits (counterparty_id, limit_type, status)",
            "CREATE INDEX IF NOT EXISTS idx_credit_limits_cp_type_status ON credit_limits (counterparty_id, limit_type, status)",
        ),
        (
            "idx_credit_ratings_cp_current",
            "credit_ratings",
            "CREATE INDEX idx_credit_ratings_cp_current ON credit_ratings (counterparty_id, is_current)",
            "CREATE INDEX IF NOT EXISTS idx_credit_ratings_cp_current ON credit_ratings (counterparty_id, is_current)",
        ),
        (
            "idx_credit_ratings_cp_date",
            "credit_ratings",
            "CREATE INDEX idx_credit_ratings_cp_date ON credit_ratings (counterparty_id, rating_date)",
            "CREATE INDEX IF NOT EXISTS idx_credit_ratings_cp_date ON credit_ratings (counterparty_id, rating_date)",
        ),
        (
            "idx_exposures_counterparty",
            "exposures",
            "CREATE INDEX idx_exposures_counterparty ON exposures (counterparty_id)",
            "CREATE INDEX IF NOT EXISTS idx_exposures_counterparty ON exposures (counterparty_id)",
        ),
        (
            "idx_excesses_cp_datetime",
            "excesses",
            "CREATE INDEX idx_excesses_cp_datetime ON excesses (counterparty_id, excess_at_datetime)",
            "CREATE INDEX IF NOT EXISTS idx_excesses_cp_datetime ON excesses (counterparty_id, excess_at_datetime)",
        ),
        (
            "idx_audit_logs_record_lookup",
            "audit_logs",
            "CREATE INDEX idx_audit_logs_record_lookup ON audit_logs (table_name, record_id, changed_at)",
            "CREATE INDEX IF NOT EXISTS idx_audit_logs_record_lookup ON audit_logs (table_name, record_id, changed_at)",
        ),
        (
            "idx_counterparty_documents_cp_uploaded",
            "counterparty_documents",
            "CREATE INDEX idx_counterparty_documents_cp_uploaded ON counterparty_documents (counterparty_id, uploaded_at)",
            "CREATE INDEX IF NOT EXISTS idx_counterparty_documents_cp_uploaded ON counterparty_documents (counterparty_id, uploaded_at)",
        ),
        (
            "idx_credit_notes_cp_status",
            "credit_notes",
            "CREATE INDEX idx_credit_notes_cp_status ON credit_notes (counterparty_id, status)",
            "CREATE INDEX IF NOT EXISTS idx_credit_notes_cp_status ON credit_notes (counterparty_id, status)",
        ),
        (
            "idx_credit_note_approvals_note",
            "credit_note_approvals",
            "CREATE INDEX idx_credit_note_approvals_note ON credit_note_approvals (credit_note_id, approval_order)",
            "CREATE INDEX IF NOT EXISTS idx_credit_note_approvals_note ON credit_note_approvals (credit_note_id, approval_order)",
        ),
    ]

    is_mssql = _is_mssql(engine)

    try:
        inspector = sa_inspect(engine)
        existing_tables = set(inspector.get_table_names())
        if "app_config" in existing_tables:
            try:
                signature_select = (
                    "SELECT value FROM app_config WHERE [key] = :key"
                    if is_mssql
                    else "SELECT value FROM app_config WHERE key = :key"
                )
                with engine.connect() as conn:
                    existing_signature = conn.execute(
                        sa_text(signature_select),
                        {"key": STARTUP_MIGRATION_KEY},
                    ).scalar()
                if existing_signature == STARTUP_MIGRATION_SIGNATURE:
                    _log.info("Startup migrations already up to date; skipping.")
                    return True
            except Exception as exc:
                _log.debug("Migration signature read skip: %s", exc)

        with engine.connect() as conn:
            for table, col, mssql_type, sqlite_type in migrations:
                if table not in existing_tables:
                    continue
                try:
                    existing_cols = {c["name"].lower() for c in inspector.get_columns(table)}
                    if col.lower() not in existing_cols:
                        col_type = mssql_type if is_mssql else sqlite_type
                        alter = f"ALTER TABLE {table} ADD {col} {col_type}"
                        conn.execute(sa_text(alter))
                        conn.commit()
                        _log.info("Migration: added %s.%s (%s)", table, col, col_type)
                except Exception as exc:
                    _log.debug("Migration skip %s.%s: %s", table, col, exc)

            existing_indexes_by_table = {}
            for table in existing_tables:
                try:
                    existing_indexes_by_table[table] = {
                        idx["name"].lower()
                        for idx in inspector.get_indexes(table)
                    }
                except Exception:
                    existing_indexes_by_table[table] = set()

            for index_name, table, mssql_sql, sqlite_sql in index_migrations:
                if table not in existing_tables:
                    continue
                if index_name.lower() in existing_indexes_by_table.get(table, set()):
                    continue
                try:
                    conn.execute(sa_text(mssql_sql if is_mssql else sqlite_sql))
                    conn.commit()
                    _log.info("Migration: created index %s on %s", index_name, table)
                except Exception as exc:
                    _log.debug("Migration index skip %s on %s: %s", index_name, table, exc)

        # Ensure external_connectors table exists (belt-and-braces — ORM handles it)
        if "external_connectors" not in existing_tables:
            if is_mssql:
                conn_sql = """
                    IF NOT EXISTS (
                        SELECT * FROM INFORMATION_SCHEMA.TABLES
                        WHERE TABLE_NAME = 'external_connectors'
                    )
                    CREATE TABLE external_connectors (
                        id INT IDENTITY(1,1) PRIMARY KEY,
                        name NVARCHAR(255) NOT NULL,
                        connector_type NVARCHAR(50) NOT NULL,
                        provider NVARCHAR(100) NOT NULL,
                        host_url NVARCHAR(500),
                        api_key NVARCHAR(500),
                        extra_config NVARCHAR(MAX),
                        polling_interval_sec INT DEFAULT 60,
                        is_active INT DEFAULT 1,
                        last_connected_at DATETIME2,
                        last_status NVARCHAR(200) DEFAULT 'Not tested',
                        last_error NVARCHAR(MAX),
                        created_at DATETIME2 DEFAULT GETDATE(),
                        updated_at DATETIME2 DEFAULT GETDATE()
                    )
                """
            else:
                conn_sql = """
                    CREATE TABLE IF NOT EXISTS external_connectors (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        connector_type TEXT NOT NULL,
                        provider TEXT NOT NULL,
                        host_url TEXT,
                        api_key TEXT,
                        extra_config TEXT,
                        polling_interval_sec INTEGER DEFAULT 60,
                        is_active INTEGER DEFAULT 1,
                        last_connected_at DATETIME,
                        last_status TEXT DEFAULT 'Not tested',
                        last_error TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """
            try:
                with engine.connect() as conn:
                    conn.execute(sa_text(conn_sql))
                    conn.commit()
                _log.info("Migration: created external_connectors table")
            except Exception as exc:
                _log.debug("Migration external_connectors skip: %s", exc)

        if is_mssql:
            ai_agent_sql = """
                IF NOT EXISTS (
                    SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'ai_agent_definitions'
                )
                CREATE TABLE ai_agent_definitions (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    agent_key NVARCHAR(200) NOT NULL UNIQUE,
                    name NVARCHAR(255) NOT NULL,
                    category NVARCHAR(120) NOT NULL,
                    description NVARCHAR(MAX),
                    system_prompt NVARCHAR(MAX) NOT NULL,
                    task_prompt_template NVARCHAR(MAX) NOT NULL,
                    output_instructions NVARCHAR(MAX),
                    model_override NVARCHAR(255),
                    temperature FLOAT DEFAULT 0.3,
                    max_tokens INT DEFAULT 1024,
                    allowed_screens NVARCHAR(MAX),
                    allowed_roles NVARCHAR(MAX),
                    is_active INT DEFAULT 1,
                    sort_order INT DEFAULT 0,
                    version INT DEFAULT 1,
                    created_at DATETIME2 DEFAULT GETDATE(),
                    updated_at DATETIME2 DEFAULT GETDATE()
                )
            """
            ai_user_ctx_sql = """
                IF NOT EXISTS (
                    SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'ai_user_context_profiles'
                )
                CREATE TABLE ai_user_context_profiles (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    user_id INT NOT NULL UNIQUE,
                    role_profile NVARCHAR(MAX),
                    industries_covered NVARCHAR(MAX),
                    commodities_covered NVARCHAR(MAX),
                    regions_covered NVARCHAR(MAX),
                    preferred_answer_style NVARCHAR(120),
                    risk_appetite NVARCHAR(120),
                    default_focus_areas NVARCHAR(MAX),
                    analyst_preferences NVARCHAR(MAX),
                    context_notes NVARCHAR(MAX),
                    created_at DATETIME2 DEFAULT GETDATE(),
                    updated_at DATETIME2 DEFAULT GETDATE()
                )
            """
            ai_log_sql = """
                IF NOT EXISTS (
                    SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'ai_agent_execution_logs'
                )
                CREATE TABLE ai_agent_execution_logs (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    agent_key NVARCHAR(200) NOT NULL,
                    feature_key NVARCHAR(200),
                    entrypoint NVARCHAR(255),
                    screen_context NVARCHAR(120),
                    record_context NVARCHAR(MAX),
                    user_id INT NULL,
                    provider NVARCHAR(120),
                    model NVARCHAR(255),
                    execution_mode NVARCHAR(80),
                    is_live_ai INT DEFAULT 0,
                    success INT DEFAULT 1,
                    latency_ms INT,
                    prompt_version INT,
                    input_excerpt NVARCHAR(MAX),
                    output_excerpt NVARCHAR(MAX),
                    error_message NVARCHAR(MAX),
                    created_at DATETIME2 DEFAULT GETDATE()
                )
            """
        else:
            ai_agent_sql = """
                CREATE TABLE IF NOT EXISTS ai_agent_definitions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_key TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT,
                    system_prompt TEXT NOT NULL,
                    task_prompt_template TEXT NOT NULL,
                    output_instructions TEXT,
                    model_override TEXT,
                    temperature REAL DEFAULT 0.3,
                    max_tokens INTEGER DEFAULT 1024,
                    allowed_screens TEXT,
                    allowed_roles TEXT,
                    is_active INTEGER DEFAULT 1,
                    sort_order INTEGER DEFAULT 0,
                    version INTEGER DEFAULT 1,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """
            ai_user_ctx_sql = """
                CREATE TABLE IF NOT EXISTS ai_user_context_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL UNIQUE,
                    role_profile TEXT,
                    industries_covered TEXT,
                    commodities_covered TEXT,
                    regions_covered TEXT,
                    preferred_answer_style TEXT,
                    risk_appetite TEXT,
                    default_focus_areas TEXT,
                    analyst_preferences TEXT,
                    context_notes TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """
            ai_log_sql = """
                CREATE TABLE IF NOT EXISTS ai_agent_execution_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_key TEXT NOT NULL,
                    feature_key TEXT,
                    entrypoint TEXT,
                    screen_context TEXT,
                    record_context TEXT,
                    user_id INTEGER,
                    provider TEXT,
                    model TEXT,
                    execution_mode TEXT,
                    is_live_ai INTEGER DEFAULT 0,
                    success INTEGER DEFAULT 1,
                    latency_ms INTEGER,
                    prompt_version INTEGER,
                    input_excerpt TEXT,
                    output_excerpt TEXT,
                    error_message TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """
        try:
            with engine.connect() as conn:
                conn.execute(sa_text(ai_agent_sql))
                conn.execute(sa_text(ai_user_ctx_sql))
                conn.execute(sa_text(ai_log_sql))
                conn.commit()
        except Exception as exc:
            _log.debug("Migration AI Studio table creation skip: %s", exc)

        if is_mssql:
            reference_data_sql = """
                IF NOT EXISTS (
                    SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'reference_data_items'
                )
                CREATE TABLE reference_data_items (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    data_type NVARCHAR(120) NOT NULL,
                    code NVARCHAR(120) NOT NULL,
                    display_name NVARCHAR(255) NOT NULL,
                    description NVARCHAR(MAX),
                    attributes_json NVARCHAR(MAX),
                    effective_from DATETIME2 NULL,
                    effective_to DATETIME2 NULL,
                    status NVARCHAR(40) DEFAULT 'Active',
                    created_at DATETIME2 DEFAULT GETDATE(),
                    updated_at DATETIME2 DEFAULT GETDATE()
                )
            """
            reference_data_idx_sql = """
                IF NOT EXISTS (
                    SELECT * FROM sys.indexes WHERE name = 'idx_reference_data_type_code'
                )
                CREATE UNIQUE INDEX idx_reference_data_type_code
                ON reference_data_items (data_type, code)
            """
            delegation_rule_sql = """
                IF NOT EXISTS (
                    SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'delegation_rules'
                )
                CREATE TABLE delegation_rules (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    seniority_level NVARCHAR(80) NOT NULL,
                    rating_min_rank INT NULL,
                    rating_max_rank INT NULL,
                    max_approval_amount FLOAT NOT NULL,
                    max_approval_tenor_days INT NOT NULL,
                    limit_types_json NVARCHAR(MAX),
                    four_eyes_required BIT DEFAULT 0,
                    four_eyes_min_level NVARCHAR(80) NULL,
                    escalation_target_role NVARCHAR(120) NULL,
                    escalation_trigger NVARCHAR(MAX) NULL,
                    effective_from DATETIME2 NULL,
                    effective_to DATETIME2 NULL,
                    status NVARCHAR(40) DEFAULT 'Active',
                    created_at DATETIME2 DEFAULT GETDATE(),
                    updated_at DATETIME2 DEFAULT GETDATE()
                )
            """
            manual_trades_sql = """
                IF NOT EXISTS (
                    SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'manual_trades'
                )
                CREATE TABLE manual_trades (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    external_trade_ref NVARCHAR(200) NULL,
                    counterparty_id INT NOT NULL,
                    internal_entity NVARCHAR(200) NOT NULL,
                    trade_type NVARCHAR(80) NOT NULL,
                    product NVARCHAR(200) NOT NULL,
                    direction NVARCHAR(20) NOT NULL,
                    notional_volume FLOAT NOT NULL,
                    volume_unit NVARCHAR(50) NOT NULL,
                    trade_date DATETIME2 NOT NULL,
                    delivery_start DATETIME2 NOT NULL,
                    delivery_end DATETIME2 NOT NULL,
                    price_type NVARCHAR(60) NOT NULL,
                    fixed_price FLOAT NULL,
                    index_formula NVARCHAR(MAX) NULL,
                    trade_currency NVARCHAR(20) DEFAULT 'USD',
                    mtm_source NVARCHAR(40) DEFAULT 'Manual',
                    current_mtm FLOAT DEFAULT 0,
                    override_reason NVARCHAR(MAX) NULL,
                    override_expiry DATETIME2 NULL,
                    hypothetical_flag BIT DEFAULT 0,
                    linked_agreement NVARCHAR(200) NULL,
                    status NVARCHAR(40) DEFAULT 'Active',
                    created_by_user_id INT NULL,
                    updated_by_user_id INT NULL,
                    created_at DATETIME2 DEFAULT GETDATE(),
                    updated_at DATETIME2 DEFAULT GETDATE()
                )
            """
            market_data_sql = """
                IF NOT EXISTS (
                    SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'market_data_points'
                )
                CREATE TABLE market_data_points (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    price_type NVARCHAR(40) NOT NULL,
                    instrument_key NVARCHAR(200) NOT NULL,
                    as_of_datetime DATETIME2 NOT NULL,
                    tenor_label NVARCHAR(80) NULL,
                    strike FLOAT NULL,
                    value FLOAT NOT NULL,
                    quote_currency NVARCHAR(20) DEFAULT 'USD',
                    unit NVARCHAR(40) NULL,
                    source NVARCHAR(40) DEFAULT 'Manual',
                    source_reference NVARCHAR(255) NULL,
                    override_reason NVARCHAR(MAX) NULL,
                    status NVARCHAR(40) DEFAULT 'Active',
                    confidence_flag NVARCHAR(20) NULL,
                    created_by_user_id INT NULL,
                    created_at DATETIME2 DEFAULT GETDATE(),
                    updated_at DATETIME2 DEFAULT GETDATE()
                )
            """
            market_data_idx_sql = """
                IF NOT EXISTS (
                    SELECT * FROM sys.indexes WHERE name = 'idx_market_data_lookup'
                )
                CREATE INDEX idx_market_data_lookup
                ON market_data_points (price_type, instrument_key, as_of_datetime)
            """
        else:
            reference_data_sql = """
                CREATE TABLE IF NOT EXISTS reference_data_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    data_type TEXT NOT NULL,
                    code TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    description TEXT,
                    attributes_json TEXT,
                    effective_from DATETIME,
                    effective_to DATETIME,
                    status TEXT DEFAULT 'Active',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """
            reference_data_idx_sql = """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_reference_data_type_code
                ON reference_data_items (data_type, code)
            """
            delegation_rule_sql = """
                CREATE TABLE IF NOT EXISTS delegation_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    seniority_level TEXT NOT NULL,
                    rating_min_rank INTEGER,
                    rating_max_rank INTEGER,
                    max_approval_amount REAL NOT NULL,
                    max_approval_tenor_days INTEGER NOT NULL,
                    limit_types_json TEXT,
                    four_eyes_required INTEGER DEFAULT 0,
                    four_eyes_min_level TEXT,
                    escalation_target_role TEXT,
                    escalation_trigger TEXT,
                    effective_from DATETIME,
                    effective_to DATETIME,
                    status TEXT DEFAULT 'Active',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """
            manual_trades_sql = """
                CREATE TABLE IF NOT EXISTS manual_trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    external_trade_ref TEXT,
                    counterparty_id INTEGER NOT NULL,
                    internal_entity TEXT NOT NULL,
                    trade_type TEXT NOT NULL,
                    product TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    notional_volume REAL NOT NULL,
                    volume_unit TEXT NOT NULL,
                    trade_date DATETIME NOT NULL,
                    delivery_start DATETIME NOT NULL,
                    delivery_end DATETIME NOT NULL,
                    price_type TEXT NOT NULL,
                    fixed_price REAL,
                    index_formula TEXT,
                    trade_currency TEXT DEFAULT 'USD',
                    mtm_source TEXT DEFAULT 'Manual',
                    current_mtm REAL DEFAULT 0,
                    override_reason TEXT,
                    override_expiry DATETIME,
                    hypothetical_flag INTEGER DEFAULT 0,
                    linked_agreement TEXT,
                    status TEXT DEFAULT 'Active',
                    created_by_user_id INTEGER,
                    updated_by_user_id INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """
            market_data_sql = """
                CREATE TABLE IF NOT EXISTS market_data_points (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    price_type TEXT NOT NULL,
                    instrument_key TEXT NOT NULL,
                    as_of_datetime DATETIME NOT NULL,
                    tenor_label TEXT,
                    strike REAL,
                    value REAL NOT NULL,
                    quote_currency TEXT DEFAULT 'USD',
                    unit TEXT,
                    source TEXT DEFAULT 'Manual',
                    source_reference TEXT,
                    override_reason TEXT,
                    status TEXT DEFAULT 'Active',
                    confidence_flag TEXT,
                    created_by_user_id INTEGER,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """
            market_data_idx_sql = """
                CREATE INDEX IF NOT EXISTS idx_market_data_lookup
                ON market_data_points (price_type, instrument_key, as_of_datetime)
            """
        try:
            with engine.connect() as conn:
                conn.execute(sa_text(reference_data_sql))
                conn.execute(sa_text(reference_data_idx_sql))
                conn.execute(sa_text(delegation_rule_sql))
                conn.execute(sa_text(manual_trades_sql))
                conn.execute(sa_text(market_data_sql))
                conn.execute(sa_text(market_data_idx_sql))
                conn.commit()
        except Exception as exc:
            _log.debug("Migration standalone-credit table creation skip: %s", exc)

        if is_mssql:
            credit_notes_sql = """
                IF NOT EXISTS (
                    SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'credit_notes'
                )
                CREATE TABLE credit_notes (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    counterparty_id INT NOT NULL,
                    linked_limit_id INT NULL,
                    linked_excess_id INT NULL,
                    note_type NVARCHAR(80) NOT NULL DEFAULT 'Annual Review',
                    title NVARCHAR(255) NOT NULL,
                    recommendation NVARCHAR(40) NOT NULL DEFAULT 'Approve',
                    summary NVARCHAR(MAX) NULL,
                    rationale NVARCHAR(MAX) NULL,
                    conditions NVARCHAR(MAX) NULL,
                    requested_limit_amount FLOAT NULL,
                    requested_tenor_days INT NULL,
                    currency NVARCHAR(20) NOT NULL DEFAULT 'USD',
                    status NVARCHAR(40) NOT NULL DEFAULT 'Draft',
                    required_approvals INT NOT NULL DEFAULT 1,
                    required_min_seniority NVARCHAR(80) NULL,
                    four_eyes_required BIT DEFAULT 0,
                    escalation_target_role NVARCHAR(120) NULL,
                    created_by_user_id INT NULL,
                    submitted_by_user_id INT NULL,
                    final_decision_by_user_id INT NULL,
                    submitted_at DATETIME2 NULL,
                    final_decision_at DATETIME2 NULL,
                    expires_at DATETIME2 NULL,
                    created_at DATETIME2 DEFAULT GETDATE(),
                    updated_at DATETIME2 DEFAULT GETDATE(),
                    CONSTRAINT fk_credit_notes_counterparty FOREIGN KEY (counterparty_id) REFERENCES counterparties(id),
                    CONSTRAINT fk_credit_notes_limit FOREIGN KEY (linked_limit_id) REFERENCES credit_limits(id),
                    CONSTRAINT fk_credit_notes_excess FOREIGN KEY (linked_excess_id) REFERENCES excesses(id),
                    CONSTRAINT fk_credit_notes_created_by FOREIGN KEY (created_by_user_id) REFERENCES users(id),
                    CONSTRAINT fk_credit_notes_submitted_by FOREIGN KEY (submitted_by_user_id) REFERENCES users(id),
                    CONSTRAINT fk_credit_notes_final_decision_by FOREIGN KEY (final_decision_by_user_id) REFERENCES users(id)
                )
            """
            credit_notes_idx_sql = """
                IF NOT EXISTS (
                    SELECT * FROM sys.indexes WHERE name = 'idx_credit_notes_cp_status'
                )
                CREATE INDEX idx_credit_notes_cp_status
                ON credit_notes (counterparty_id, status)
            """
            credit_note_approvals_sql = """
                IF NOT EXISTS (
                    SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'credit_note_approvals'
                )
                CREATE TABLE credit_note_approvals (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    credit_note_id INT NOT NULL,
                    approver_user_id INT NOT NULL,
                    decision NVARCHAR(40) NOT NULL,
                    decision_notes NVARCHAR(MAX) NULL,
                    approval_order INT NULL,
                    decided_at DATETIME2 DEFAULT GETDATE(),
                    CONSTRAINT fk_credit_note_approvals_note FOREIGN KEY (credit_note_id) REFERENCES credit_notes(id),
                    CONSTRAINT fk_credit_note_approvals_approver FOREIGN KEY (approver_user_id) REFERENCES users(id)
                )
            """
            credit_note_approvals_idx_sql = """
                IF NOT EXISTS (
                    SELECT * FROM sys.indexes WHERE name = 'idx_credit_note_approvals_note'
                )
                CREATE INDEX idx_credit_note_approvals_note
                ON credit_note_approvals (credit_note_id, approval_order)
            """
        else:
            credit_notes_sql = """
                CREATE TABLE IF NOT EXISTS credit_notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    counterparty_id INTEGER NOT NULL,
                    linked_limit_id INTEGER,
                    linked_excess_id INTEGER,
                    note_type TEXT NOT NULL DEFAULT 'Annual Review',
                    title TEXT NOT NULL,
                    recommendation TEXT NOT NULL DEFAULT 'Approve',
                    summary TEXT,
                    rationale TEXT,
                    conditions TEXT,
                    requested_limit_amount REAL,
                    requested_tenor_days INTEGER,
                    currency TEXT NOT NULL DEFAULT 'USD',
                    status TEXT NOT NULL DEFAULT 'Draft',
                    required_approvals INTEGER NOT NULL DEFAULT 1,
                    required_min_seniority TEXT,
                    four_eyes_required INTEGER DEFAULT 0,
                    escalation_target_role TEXT,
                    created_by_user_id INTEGER,
                    submitted_by_user_id INTEGER,
                    final_decision_by_user_id INTEGER,
                    submitted_at DATETIME,
                    final_decision_at DATETIME,
                    expires_at DATETIME,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (counterparty_id) REFERENCES counterparties(id),
                    FOREIGN KEY (linked_limit_id) REFERENCES credit_limits(id),
                    FOREIGN KEY (linked_excess_id) REFERENCES excesses(id),
                    FOREIGN KEY (created_by_user_id) REFERENCES users(id),
                    FOREIGN KEY (submitted_by_user_id) REFERENCES users(id),
                    FOREIGN KEY (final_decision_by_user_id) REFERENCES users(id)
                )
            """
            credit_notes_idx_sql = """
                CREATE INDEX IF NOT EXISTS idx_credit_notes_cp_status
                ON credit_notes (counterparty_id, status)
            """
            credit_note_approvals_sql = """
                CREATE TABLE IF NOT EXISTS credit_note_approvals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    credit_note_id INTEGER NOT NULL,
                    approver_user_id INTEGER NOT NULL,
                    decision TEXT NOT NULL,
                    decision_notes TEXT,
                    approval_order INTEGER,
                    decided_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (credit_note_id) REFERENCES credit_notes(id),
                    FOREIGN KEY (approver_user_id) REFERENCES users(id)
                )
            """
            credit_note_approvals_idx_sql = """
                CREATE INDEX IF NOT EXISTS idx_credit_note_approvals_note
                ON credit_note_approvals (credit_note_id, approval_order)
            """
        try:
            with engine.connect() as conn:
                conn.execute(sa_text(credit_notes_sql))
                conn.execute(sa_text(credit_note_approvals_sql))
                conn.execute(sa_text(credit_notes_idx_sql))
                conn.execute(sa_text(credit_note_approvals_idx_sql))
                conn.commit()
        except Exception as exc:
            _log.debug("Migration credit-note table creation skip: %s", exc)

        if "app_config" in existing_tables:
            try:
                if is_mssql:
                    signature_sql = """
                        DELETE FROM app_config WHERE [key] = :key;
                        INSERT INTO app_config ([key], value, description)
                        VALUES (:key, :value, 'Startup migration signature');
                    """
                else:
                    signature_sql = """
                        INSERT INTO app_config (key, value, description)
                        VALUES (:key, :value, 'Startup migration signature')
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value, description = excluded.description
                    """
                with engine.connect() as conn:
                    if is_mssql:
                        conn.execute(sa_text("DELETE FROM app_config WHERE [key] = :key"), {"key": STARTUP_MIGRATION_KEY})
                        conn.execute(
                            sa_text(
                                "INSERT INTO app_config ([key], value, description) "
                                "VALUES (:key, :value, 'Startup migration signature')"
                            ),
                            {"key": STARTUP_MIGRATION_KEY, "value": STARTUP_MIGRATION_SIGNATURE},
                        )
                    else:
                        conn.execute(
                            sa_text(signature_sql),
                            {"key": STARTUP_MIGRATION_KEY, "value": STARTUP_MIGRATION_SIGNATURE},
                        )
                    conn.commit()
            except Exception as exc:
                _log.debug("Migration signature write skip: %s", exc)

    except Exception as exc:
        _log.error("run_migrations error: %s", exc)

    return True
