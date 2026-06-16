-- =============================================================================
-- MVT Credit System — SQL Server DDL
-- Target: SQL Server 2019+ / Azure SQL
-- All tables guarded with IF NOT EXISTS checks.
-- Run idempotently on every deployment.
-- =============================================================================

-- ---------------------------------------------------------------------------
-- users
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'users')
BEGIN
    CREATE TABLE users (
        id                  INT IDENTITY(1,1)   PRIMARY KEY,
        email               NVARCHAR(500)       NOT NULL UNIQUE,
        hashed_password     NVARCHAR(MAX)       NOT NULL,
        full_name           NVARCHAR(500)       NOT NULL,
        role                NVARCHAR(50)        NOT NULL,   -- credit_officer/trader/risk/admin
        seniority_level     NVARCHAR(50)        NULL,       -- analyst/officer/senior/head
        is_active           BIT                 DEFAULT 1,
        last_login          DATETIME2           NULL,
        dashboard_layout    NVARCHAR(MAX)       NULL,       -- JSON widget config
        created_at          DATETIME2           DEFAULT GETDATE()
    );
    PRINT 'Created table: users';
END;
GO

-- ---------------------------------------------------------------------------
-- counterparty_groups
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'counterparty_groups')
BEGIN
    CREATE TABLE counterparty_groups (
        id          INT IDENTITY(1,1)   PRIMARY KEY,
        name        NVARCHAR(500)       NOT NULL,
        description NVARCHAR(MAX)       NULL,
        created_at  DATETIME2           DEFAULT GETDATE()
    );
    PRINT 'Created table: counterparty_groups';
END;
GO

-- ---------------------------------------------------------------------------
-- counterparties
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'counterparties')
BEGIN
    CREATE TABLE counterparties (
        id                      INT IDENTITY(1,1)   PRIMARY KEY,
        legal_name              NVARCHAR(500)       NOT NULL,
        short_name              NVARCHAR(200)       NULL,
        parent_id               INT                 NULL,
        country_domicile        NVARCHAR(100)       NULL,
        country_risk            NVARCHAR(100)       NULL,
        country_ppob            NVARCHAR(100)       NULL,
        industry                NVARCHAR(200)       NULL,
        group_id                INT                 NULL,
        credit_cleared          BIT                 DEFAULT 0,
        status                  NVARCHAR(50)        DEFAULT 'Active',   -- Active/Inactive/Watchlist
        relationship_owner_id   INT                 NULL,
        last_review_date        DATETIME2           NULL,
        next_review_date        DATETIME2           NULL,
        review_frequency        NVARCHAR(50)        DEFAULT 'Quarterly',
        isda_signed             BIT                 DEFAULT 0,
        netting_type            NVARCHAR(50)        DEFAULT 'None',     -- Domestic/International/None
        ai_credit_brief         NVARCHAR(MAX)       NULL,
        ai_brief_updated_at     DATETIME2           NULL,
        credit_health_score     FLOAT               NULL,
        health_score_updated_at DATETIME2           NULL,
        created_at              DATETIME2           DEFAULT GETDATE(),
        updated_at              DATETIME2           NULL,

        CONSTRAINT fk_cp_parent      FOREIGN KEY (parent_id)             REFERENCES counterparties(id) ON DELETE NO ACTION,
        CONSTRAINT fk_cp_group       FOREIGN KEY (group_id)              REFERENCES counterparty_groups(id) ON DELETE NO ACTION,
        CONSTRAINT fk_cp_rel_owner   FOREIGN KEY (relationship_owner_id) REFERENCES users(id) ON DELETE NO ACTION
    );
    PRINT 'Created table: counterparties';
END;
GO

-- ---------------------------------------------------------------------------
-- counterparty_documents
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'counterparty_documents')
BEGIN
    CREATE TABLE counterparty_documents (
        id                      INT IDENTITY(1,1)   PRIMARY KEY,
        counterparty_id         INT                 NOT NULL,
        filename                NVARCHAR(500)       NOT NULL,
        original_filename       NVARCHAR(500)       NOT NULL,
        content_type            NVARCHAR(200)       NULL,
        file_size               INT                 NULL,
        uploaded_by_user_id     INT                 NULL,
        uploaded_at             DATETIME2           DEFAULT GETDATE(),
        ai_extracted_content    NVARCHAR(MAX)       NULL,

        CONSTRAINT fk_doc_cp    FOREIGN KEY (counterparty_id)     REFERENCES counterparties(id) ON DELETE NO ACTION,
        CONSTRAINT fk_doc_user  FOREIGN KEY (uploaded_by_user_id) REFERENCES users(id) ON DELETE NO ACTION
    );
    PRINT 'Created table: counterparty_documents';
END;
GO

-- ---------------------------------------------------------------------------
-- credit_limits
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'credit_limits')
BEGIN
    CREATE TABLE credit_limits (
        id                      INT IDENTITY(1,1)   PRIMARY KEY,
        counterparty_id         INT                 NOT NULL,
        parent_limit_id         INT                 NULL,
        internal_entity         NVARCHAR(200)       NULL,
        portfolio               NVARCHAR(200)       NULL,
        product                 NVARCHAR(200)       NULL,
        product_group           NVARCHAR(200)       NULL,
        country                 NVARCHAR(100)       NULL,
        limit_type              NVARCHAR(50)        DEFAULT 'MAR',      -- MAR/DeliveryVolume/PFE
        limit_kind              NVARCHAR(50)        DEFAULT 'Hard',     -- Hard/Soft/Reserve/Ratchet
        status                  NVARCHAR(50)        DEFAULT 'Open',     -- Open/Closed/Pending/Watchlist
        currency                NVARCHAR(10)        DEFAULT 'USD',
        limit_amount            DECIMAL(20,2)       NOT NULL,
        used_amount             DECIMAL(20,2)       DEFAULT 0,
        max_tenor_buy_days      INT                 NULL,
        max_tenor_sell_days     INT                 NULL,
        max_maturity_date       DATETIME2           NULL,
        delivery_volume_limit   FLOAT               NULL,
        delivery_volume_used    FLOAT               DEFAULT 0,
        credit_officer_id       INT                 NULL,
        approved_by_user_id     INT                 NULL,
        approved_at             DATETIME2           NULL,
        valid_from              DATETIME2           NULL,
        valid_to                DATETIME2           NULL,
        ratchet_active          BIT                 DEFAULT 0,
        has_covenants           BIT                 DEFAULT 0,
        ai_recommendation       NVARCHAR(MAX)       NULL,
        created_at              DATETIME2           DEFAULT GETDATE(),
        updated_at              DATETIME2           NULL,

        CONSTRAINT fk_cl_cp         FOREIGN KEY (counterparty_id)     REFERENCES counterparties(id) ON DELETE NO ACTION,
        CONSTRAINT fk_cl_parent     FOREIGN KEY (parent_limit_id)     REFERENCES credit_limits(id) ON DELETE NO ACTION,
        CONSTRAINT fk_cl_officer    FOREIGN KEY (credit_officer_id)   REFERENCES users(id) ON DELETE NO ACTION,
        CONSTRAINT fk_cl_approved   FOREIGN KEY (approved_by_user_id) REFERENCES users(id) ON DELETE NO ACTION
    );
    PRINT 'Created table: credit_limits';
END;
GO

-- ---------------------------------------------------------------------------
-- limit_reservations
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'limit_reservations')
BEGIN
    CREATE TABLE limit_reservations (
        id                  INT IDENTITY(1,1)   PRIMARY KEY,
        limit_id            INT                 NOT NULL,
        reservation_ref     NVARCHAR(200)       NULL,
        amount              DECIMAL(20,2)       NOT NULL,
        reserved_by_user_id INT                 NULL,
        expires_at          DATETIME2           NOT NULL,
        deal_ref            NVARCHAR(200)       NULL,
        status              NVARCHAR(50)        DEFAULT 'Active',   -- Active/Expired/Cancelled
        created_at          DATETIME2           DEFAULT GETDATE(),

        CONSTRAINT fk_lr_limit  FOREIGN KEY (limit_id)             REFERENCES credit_limits(id) ON DELETE NO ACTION,
        CONSTRAINT fk_lr_user   FOREIGN KEY (reserved_by_user_id)  REFERENCES users(id) ON DELETE NO ACTION
    );
    PRINT 'Created table: limit_reservations';
END;
GO

-- ---------------------------------------------------------------------------
-- limit_reallocations
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'limit_reallocations')
BEGIN
    CREATE TABLE limit_reallocations (
        id                  INT IDENTITY(1,1)   PRIMARY KEY,
        from_limit_id       INT                 NULL,
        to_limit_id         INT                 NULL,
        reallocation_type   NVARCHAR(50)        NULL,   -- Permanent/Temporary
        amount              DECIMAL(20,2)       NOT NULL,
        start_date          DATETIME2           NULL,
        end_date            DATETIME2           NULL,
        created_by_user_id  INT                 NULL,
        notes               NVARCHAR(MAX)       NULL,
        created_at          DATETIME2           DEFAULT GETDATE(),

        CONSTRAINT fk_realloc_from  FOREIGN KEY (from_limit_id)       REFERENCES credit_limits(id) ON DELETE NO ACTION,
        CONSTRAINT fk_realloc_to    FOREIGN KEY (to_limit_id)         REFERENCES credit_limits(id) ON DELETE NO ACTION,
        CONSTRAINT fk_realloc_user  FOREIGN KEY (created_by_user_id)  REFERENCES users(id) ON DELETE NO ACTION
    );
    PRINT 'Created table: limit_reallocations';
END;
GO

-- ---------------------------------------------------------------------------
-- credit_ratings
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'credit_ratings')
BEGIN
    CREATE TABLE credit_ratings (
        id                  INT IDENTITY(1,1)   PRIMARY KEY,
        counterparty_id     INT                 NOT NULL,
        rating_type         NVARCHAR(50)        NOT NULL,   -- Internal/External
        agency              NVARCHAR(100)       NULL,       -- S&P/Moody's/Fitch/Internal
        rating              NVARCHAR(50)        NOT NULL,
        rating_date         DATETIME2           NOT NULL,
        is_current          BIT                 DEFAULT 1,
        watch_status        NVARCHAR(50)        DEFAULT 'Stable',   -- Positive/Negative/Stable/None
        recovery_rate_pct   FLOAT               DEFAULT 40.0,
        rated_by_user_id    INT                 NULL,
        ai_impact_analysis  NVARCHAR(MAX)       NULL,
        created_at          DATETIME2           DEFAULT GETDATE(),

        CONSTRAINT fk_rating_cp     FOREIGN KEY (counterparty_id)  REFERENCES counterparties(id) ON DELETE NO ACTION,
        CONSTRAINT fk_rating_user   FOREIGN KEY (rated_by_user_id) REFERENCES users(id) ON DELETE NO ACTION
    );
    PRINT 'Created table: credit_ratings';
END;
GO

-- ---------------------------------------------------------------------------
-- exposures
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'exposures')
BEGIN
    CREATE TABLE exposures (
        id                      INT IDENTITY(1,1)   PRIMARY KEY,
        counterparty_id         INT                 NOT NULL,
        internal_entity         NVARCHAR(200)       NULL,
        time_bucket             NVARCHAR(50)        NULL,   -- <1M/1-3M/3-6M/6M-1Y/>1Y
        bucket_date             DATETIME2           NULL,
        gross_mtm               FLOAT               DEFAULT 0,
        net_mtm                 FLOAT               DEFAULT 0,
        settlement_receivable   FLOAT               DEFAULT 0,
        settlement_payable      FLOAT               DEFAULT 0,
        total_gross_exposure    FLOAT               DEFAULT 0,
        total_net_exposure      FLOAT               DEFAULT 0,
        pfe                     FLOAT               DEFAULT 0,
        currency                NVARCHAR(10)        DEFAULT 'USD',
        as_of_datetime          DATETIME2           DEFAULT GETDATE(),
        source                  NVARCHAR(200)       DEFAULT 'ETRM-Simulator',

        CONSTRAINT fk_exp_cp FOREIGN KEY (counterparty_id) REFERENCES counterparties(id) ON DELETE NO ACTION
    );
    PRINT 'Created table: exposures';
END;
GO

-- ---------------------------------------------------------------------------
-- excesses
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'excesses')
BEGIN
    CREATE TABLE excesses (
        id                  INT IDENTITY(1,1)   PRIMARY KEY,
        limit_id            INT                 NULL,
        counterparty_id     INT                 NOT NULL,
        excess_type         NVARCHAR(100)       NOT NULL,   -- ClosedLine/LimitBreached/NoLine/TenorExceeded/ProductNotCovered
        trade_ref           NVARCHAR(200)       NULL,
        trader_id           INT                 NULL,
        excess_amount       FLOAT               DEFAULT 0,
        excess_at_datetime  DATETIME2           DEFAULT GETDATE(),
        status              NVARCHAR(50)        DEFAULT 'Open',   -- Open/Acknowledged/Approved/Rejected/Escalated
        assigned_to_user_id INT                 NULL,
        notification_sent   BIT                 DEFAULT 0,
        resolved_at         DATETIME2           NULL,
        ai_triage_note      NVARCHAR(MAX)       NULL,
        notes               NVARCHAR(MAX)       NULL,

        CONSTRAINT fk_exc_limit     FOREIGN KEY (limit_id)            REFERENCES credit_limits(id) ON DELETE NO ACTION,
        CONSTRAINT fk_exc_cp        FOREIGN KEY (counterparty_id)     REFERENCES counterparties(id) ON DELETE NO ACTION,
        CONSTRAINT fk_exc_trader    FOREIGN KEY (trader_id)           REFERENCES users(id) ON DELETE NO ACTION,
        CONSTRAINT fk_exc_assigned  FOREIGN KEY (assigned_to_user_id) REFERENCES users(id) ON DELETE NO ACTION
    );
    PRINT 'Created table: excesses';
END;
GO

-- ---------------------------------------------------------------------------
-- audit_logs
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'audit_logs')
BEGIN
    CREATE TABLE audit_logs (
        id                  INT IDENTITY(1,1)   PRIMARY KEY,
        table_name          NVARCHAR(200)       NULL,
        record_id           INT                 NULL,
        action              NVARCHAR(50)        NULL,   -- Create/Update/Delete
        changed_by_user_id  INT                 NULL,
        changed_at          DATETIME2           DEFAULT GETDATE(),
        old_values          NVARCHAR(MAX)       NULL,
        new_values          NVARCHAR(MAX)       NULL,

        CONSTRAINT fk_al_user FOREIGN KEY (changed_by_user_id) REFERENCES users(id) ON DELETE NO ACTION
    );
    PRINT 'Created table: audit_logs';
END;
GO

-- ---------------------------------------------------------------------------
-- chat_history
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'chat_history')
BEGIN
    CREATE TABLE chat_history (
        id              INT IDENTITY(1,1)   PRIMARY KEY,
        user_id         INT                 NULL,
        session_id      NVARCHAR(200)       NOT NULL,
        role            NVARCHAR(50)        NOT NULL,   -- user/assistant
        content         NVARCHAR(MAX)       NOT NULL,
        screen_context  NVARCHAR(200)       NULL,
        record_context  NVARCHAR(MAX)       NULL,
        last_action     NVARCHAR(500)       NULL,
        timestamp       DATETIME2           DEFAULT GETDATE(),

        CONSTRAINT fk_ch_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE NO ACTION
    );
    PRINT 'Created table: chat_history';
END;
GO

-- ---------------------------------------------------------------------------
-- app_config
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'app_config')
BEGIN
    CREATE TABLE app_config (
        [key]       NVARCHAR(200)   NOT NULL PRIMARY KEY,
        value       NVARCHAR(MAX)   NULL,
        description NVARCHAR(500)   NULL,
        updated_at  DATETIME2       DEFAULT GETDATE()
    );
    PRINT 'Created table: app_config';
END;
GO

-- ---------------------------------------------------------------------------
-- external_connectors
-- ---------------------------------------------------------------------------
IF NOT EXISTS (SELECT * FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_NAME = 'external_connectors')
BEGIN
    CREATE TABLE external_connectors (
        id                      INT IDENTITY(1,1)   PRIMARY KEY,
        name                    NVARCHAR(255)       NOT NULL,
        connector_type          NVARCHAR(50)        NOT NULL,
        provider                NVARCHAR(100)       NOT NULL,
        host_url                NVARCHAR(500)       NULL,
        api_key                 NVARCHAR(500)       NULL,
        extra_config            NVARCHAR(MAX)       NULL,
        polling_interval_sec    INT                 DEFAULT 60,
        is_active               INT                 DEFAULT 1,
        last_connected_at       DATETIME2           NULL,
        last_status             NVARCHAR(200)       DEFAULT 'Not tested',
        last_error              NVARCHAR(MAX)       NULL,
        created_at              DATETIME2           DEFAULT GETDATE(),
        updated_at              DATETIME2           DEFAULT GETDATE()
    );
    PRINT 'Created table: external_connectors';
END;
GO

-- =============================================================================
-- INDEXES — FK columns and commonly-queried fields
-- =============================================================================

-- counterparties
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_cp_group_id')
    CREATE INDEX idx_cp_group_id ON counterparties (group_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_cp_parent_id')
    CREATE INDEX idx_cp_parent_id ON counterparties (parent_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_cp_status')
    CREATE INDEX idx_cp_status ON counterparties (status);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_cp_rel_owner')
    CREATE INDEX idx_cp_rel_owner ON counterparties (relationship_owner_id);
GO

-- counterparty_documents
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_doc_cp')
    CREATE INDEX idx_doc_cp ON counterparty_documents (counterparty_id);
GO

-- credit_limits
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_cl_cp')
    CREATE INDEX idx_cl_cp ON credit_limits (counterparty_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_cl_parent')
    CREATE INDEX idx_cl_parent ON credit_limits (parent_limit_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_cl_status')
    CREATE INDEX idx_cl_status ON credit_limits (status);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_cl_officer')
    CREATE INDEX idx_cl_officer ON credit_limits (credit_officer_id);
GO

-- limit_reservations
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_lr_limit')
    CREATE INDEX idx_lr_limit ON limit_reservations (limit_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_lr_status')
    CREATE INDEX idx_lr_status ON limit_reservations (status);
GO

-- limit_reallocations
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_realloc_from')
    CREATE INDEX idx_realloc_from ON limit_reallocations (from_limit_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_realloc_to')
    CREATE INDEX idx_realloc_to ON limit_reallocations (to_limit_id);
GO

-- credit_ratings
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_rating_cp')
    CREATE INDEX idx_rating_cp ON credit_ratings (counterparty_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_rating_current')
    CREATE INDEX idx_rating_current ON credit_ratings (counterparty_id, is_current);
GO

-- exposures
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_exp_cp')
    CREATE INDEX idx_exp_cp ON exposures (counterparty_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_exp_cp_bucket')
    CREATE INDEX idx_exp_cp_bucket ON exposures (counterparty_id, time_bucket);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_exp_as_of')
    CREATE INDEX idx_exp_as_of ON exposures (as_of_datetime);
GO

-- excesses
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_exc_cp')
    CREATE INDEX idx_exc_cp ON excesses (counterparty_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_exc_status')
    CREATE INDEX idx_exc_status ON excesses (status);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_exc_limit')
    CREATE INDEX idx_exc_limit ON excesses (limit_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_exc_assigned')
    CREATE INDEX idx_exc_assigned ON excesses (assigned_to_user_id);
GO

-- audit_logs
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_al_table_record')
    CREATE INDEX idx_al_table_record ON audit_logs (table_name, record_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_al_changed_by')
    CREATE INDEX idx_al_changed_by ON audit_logs (changed_by_user_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_al_changed_at')
    CREATE INDEX idx_al_changed_at ON audit_logs (changed_at);
GO

-- chat_history
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_ch_user_session')
    CREATE INDEX idx_ch_user_session ON chat_history (user_id, session_id);
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_ch_timestamp')
    CREATE INDEX idx_ch_timestamp ON chat_history (timestamp);
GO

-- users
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'idx_users_role')
    CREATE INDEX idx_users_role ON users (role);
GO

PRINT 'MVT Credit System schema applied successfully.';
GO
