"""
SQLAlchemy ORM models for MVT Credit System — AI-first ETRM Credit Management Platform.
All tables matching schema_sqlserver.sql exactly.
SQL Server compatible types via SQLAlchemy (Text -> NVARCHAR(MAX), Integer, Boolean, DateTime, Float).
"""
from sqlalchemy import (
    Column, Integer, Text, String, Boolean, Float, ForeignKey,
    DateTime, Index,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database.db import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False)
    hashed_password = Column(Text, nullable=False)
    full_name = Column(Text, nullable=False)
    role = Column(String(80), nullable=False)     # credit_officer, trader, risk, admin, executive
    seniority_level = Column(String(80))          # analyst, officer, senior, head
    desk = Column(String(200), nullable=True)     # trading desk or team
    title = Column(String(200), nullable=True)    # job title
    is_active = Column(Integer, default=1)
    last_login = Column(DateTime)
    dashboard_layout = Column(Text)               # JSON string of widget config
    created_at = Column(DateTime, server_default=func.now())

    credit_limits = relationship(
        "CreditLimit",
        back_populates="credit_officer",
        foreign_keys="CreditLimit.credit_officer_id",
    )
    approved_limits = relationship(
        "CreditLimit",
        back_populates="approved_by",
        foreign_keys="CreditLimit.approved_by_user_id",
    )
    audit_logs = relationship("AuditLog", back_populates="changed_by")
    chat_history = relationship("ChatHistory", back_populates="user")
    exceeds_assigned = relationship(
        "Excess",
        back_populates="assigned_to",
        foreign_keys="Excess.assigned_to_user_id",
    )
    counterparties_owned = relationship("Counterparty", back_populates="relationship_owner")
    ratings_created = relationship("CreditRating", back_populates="rated_by")
    reservations_made = relationship("LimitReservation", back_populates="reserved_by")
    reallocations_created = relationship("LimitReallocation", back_populates="created_by")
    excess_as_trader = relationship(
        "Excess",
        back_populates="trader",
        foreign_keys="Excess.trader_id",
    )
    documents_uploaded = relationship("CounterpartyDocument", back_populates="uploaded_by")
    ai_context_profile = relationship(
        "AIUserContextProfile",
        back_populates="user",
        uselist=False,
    )
    ai_agent_logs = relationship("AIAgentExecutionLog", back_populates="user")
    pre_deal_checks = relationship("PreDealCheck", back_populates="requested_by")

    def __repr__(self):
        return f"<User id={self.id} email={self.email} role={self.role}>"


class CounterpartyGroup(Base):
    __tablename__ = "counterparty_groups"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    created_at = Column(DateTime, server_default=func.now())

    counterparties = relationship("Counterparty", back_populates="group")

    def __repr__(self):
        return f"<CounterpartyGroup id={self.id} name={self.name}>"


class Counterparty(Base):
    __tablename__ = "counterparties"

    id = Column(Integer, primary_key=True, autoincrement=True)
    legal_name = Column(Text, nullable=False)
    short_name = Column(String(200))
    parent_id = Column(Integer, ForeignKey("counterparties.id"), nullable=True)
    country_domicile = Column(String(10))
    country_risk = Column(String(10))
    country_ppob = Column(String(10))
    industry = Column(String(200))
    group_id = Column(Integer, ForeignKey("counterparty_groups.id"), nullable=True)
    credit_cleared = Column(Boolean, default=False)
    status = Column(String(40), default="Active")  # Active/Inactive/Watchlist
    relationship_owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    last_review_date = Column(DateTime, nullable=True)
    next_review_date = Column(DateTime, nullable=True)
    review_frequency = Column(String(80), default="Quarterly")
    isda_signed = Column(Boolean, default=False)
    netting_type = Column(String(80), default="None")  # Domestic/International/None
    ai_credit_brief = Column(Text, nullable=True)           # cached AI narrative
    ai_brief_updated_at = Column(DateTime, nullable=True)
    credit_health_score = Column(Float, nullable=True)      # 0-100 computed score
    health_score_updated_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())

    credit_limits = relationship("CreditLimit", back_populates="counterparty")
    ratings = relationship("CreditRating", back_populates="counterparty")
    exposures = relationship("Exposure", back_populates="counterparty")
    exceeds = relationship("Excess", back_populates="counterparty")
    credit_notes = relationship("CreditNote", back_populates="counterparty")
    parent = relationship(
        "Counterparty",
        back_populates="children",
        foreign_keys=[parent_id],
        remote_side="Counterparty.id",
    )
    children = relationship(
        "Counterparty",
        back_populates="parent",
        foreign_keys=[parent_id],
    )
    group = relationship("CounterpartyGroup", back_populates="counterparties")
    relationship_owner = relationship("User", back_populates="counterparties_owned")
    documents = relationship("CounterpartyDocument", back_populates="counterparty")
    pre_deal_checks = relationship("PreDealCheck", back_populates="counterparty")

    def __repr__(self):
        return f"<Counterparty id={self.id} legal_name={self.legal_name} status={self.status}>"


class CounterpartyDocument(Base):
    __tablename__ = "counterparty_documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    counterparty_id = Column(Integer, ForeignKey("counterparties.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    content_type = Column(String(120))
    file_size = Column(Integer)
    uploaded_by_user_id = Column(Integer, ForeignKey("users.id"))
    uploaded_at = Column(DateTime, server_default=func.now())
    file_content = Column(Text, nullable=True)           # base64-encoded file content
    ai_extracted_content = Column(Text, nullable=True)  # AI-extracted metrics

    counterparty = relationship("Counterparty", back_populates="documents")
    uploaded_by = relationship("User", back_populates="documents_uploaded")

    def __repr__(self):
        return f"<CounterpartyDocument id={self.id} filename={self.filename}>"


class CreditLimit(Base):
    __tablename__ = "credit_limits"

    id = Column(Integer, primary_key=True, autoincrement=True)
    counterparty_id = Column(Integer, ForeignKey("counterparties.id"), nullable=False)
    parent_limit_id = Column(Integer, ForeignKey("credit_limits.id"), nullable=True)
    internal_entity = Column(String(200), nullable=True)
    portfolio = Column(String(200), nullable=True)
    product = Column(String(200), nullable=True)
    product_group = Column(String(200), nullable=True)
    country = Column(String(10), nullable=True)
    limit_type = Column(String(40), default="MAR")    # MAR/DeliveryVolume/PFE
    limit_kind = Column(String(40), default="Hard")   # Hard/Soft/Reserve/Ratchet
    status = Column(String(40), default="Open")       # Open/Closed/Pending/Watchlist
    currency = Column(String(20), default="USD")
    limit_amount = Column(Float, nullable=False)
    used_amount = Column(Float, default=0)
    max_tenor_buy_days = Column(Integer, nullable=True)
    max_tenor_sell_days = Column(Integer, nullable=True)
    max_maturity_date = Column(DateTime, nullable=True)
    delivery_volume_limit = Column(Float, nullable=True)
    delivery_volume_used = Column(Float, default=0)
    credit_officer_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    valid_from = Column(DateTime, nullable=True)
    valid_to = Column(DateTime, nullable=True)
    ratchet_active = Column(Boolean, default=False)
    has_covenants = Column(Boolean, default=False)
    ai_recommendation = Column(Text, nullable=True)   # AI limit size recommendation
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())

    counterparty = relationship("Counterparty", back_populates="credit_limits")
    credit_officer = relationship(
        "User",
        back_populates="credit_limits",
        foreign_keys=[credit_officer_id],
    )
    approved_by = relationship(
        "User",
        back_populates="approved_limits",
        foreign_keys=[approved_by_user_id],
    )
    children = relationship(
        "CreditLimit",
        back_populates="parent",
        foreign_keys=[parent_limit_id],
    )
    parent = relationship(
        "CreditLimit",
        back_populates="children",
        foreign_keys=[parent_limit_id],
        remote_side="CreditLimit.id",
    )
    reservations = relationship("LimitReservation", back_populates="limit")
    reallocations_from = relationship(
        "LimitReallocation",
        back_populates="from_limit",
        foreign_keys="LimitReallocation.from_limit_id",
    )
    reallocations_to = relationship(
        "LimitReallocation",
        back_populates="to_limit",
        foreign_keys="LimitReallocation.to_limit_id",
    )
    exceeds = relationship("Excess", back_populates="limit")
    credit_notes = relationship("CreditNote", back_populates="linked_limit")

    def __repr__(self):
        return (
            f"<CreditLimit id={self.id} counterparty_id={self.counterparty_id} "
            f"type={self.limit_type} amount={self.limit_amount} status={self.status}>"
        )


class LimitReservation(Base):
    __tablename__ = "limit_reservations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    limit_id = Column(Integer, ForeignKey("credit_limits.id"), nullable=False)
    reservation_ref = Column(String(200))
    amount = Column(Float, nullable=False)
    reserved_by_user_id = Column(Integer, ForeignKey("users.id"))
    expires_at = Column(DateTime, nullable=False)
    deal_ref = Column(String(200), nullable=True)
    status = Column(String(40), default="Active")     # Active/Expired/Cancelled
    created_at = Column(DateTime, server_default=func.now())

    limit = relationship("CreditLimit", back_populates="reservations")
    reserved_by = relationship("User", back_populates="reservations_made")

    def __repr__(self):
        return f"<LimitReservation id={self.id} limit_id={self.limit_id} amount={self.amount} status={self.status}>"


class LimitReallocation(Base):
    __tablename__ = "limit_reallocations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    from_limit_id = Column(Integer, ForeignKey("credit_limits.id"))
    to_limit_id = Column(Integer, ForeignKey("credit_limits.id"))
    reallocation_type = Column(String(40))            # Permanent/Temporary
    amount = Column(Float, nullable=False)
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"))
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    from_limit = relationship(
        "CreditLimit",
        back_populates="reallocations_from",
        foreign_keys=[from_limit_id],
    )
    to_limit = relationship(
        "CreditLimit",
        back_populates="reallocations_to",
        foreign_keys=[to_limit_id],
    )
    created_by = relationship("User", back_populates="reallocations_created")

    def __repr__(self):
        return (
            f"<LimitReallocation id={self.id} from={self.from_limit_id} "
            f"to={self.to_limit_id} amount={self.amount}>"
        )


class CreditRating(Base):
    __tablename__ = "credit_ratings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    counterparty_id = Column(Integer, ForeignKey("counterparties.id"), nullable=False)
    rating_type = Column(String(40), nullable=False)  # Internal/External
    agency = Column(String(80))                       # S&P/Moody's/Fitch/Internal
    rating = Column(String(50), nullable=False)       # BBB+, A2, etc.
    rating_date = Column(DateTime, nullable=False)
    is_current = Column(Boolean, default=True)
    watch_status = Column(String(40), default="Stable")  # Positive/Negative/Stable/None
    recovery_rate_pct = Column(Float, default=40.0)
    rated_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    ai_impact_analysis = Column(Text, nullable=True)  # AI narrative on rating change
    created_at = Column(DateTime, server_default=func.now())

    counterparty = relationship("Counterparty", back_populates="ratings")
    rated_by = relationship("User", back_populates="ratings_created")

    def __repr__(self):
        return (
            f"<CreditRating id={self.id} counterparty_id={self.counterparty_id} "
            f"agency={self.agency} rating={self.rating} is_current={self.is_current}>"
        )


class Exposure(Base):
    __tablename__ = "exposures"

    id = Column(Integer, primary_key=True, autoincrement=True)
    counterparty_id = Column(Integer, ForeignKey("counterparties.id"), nullable=False)
    internal_entity = Column(String(200), nullable=True)
    time_bucket = Column(String(40))                  # <1M/1-3M/3-6M/6M-1Y/>1Y
    bucket_date = Column(DateTime, nullable=True)
    gross_mtm = Column(Float, default=0)
    net_mtm = Column(Float, default=0)
    settlement_receivable = Column(Float, default=0)
    settlement_payable = Column(Float, default=0)
    total_gross_exposure = Column(Float, default=0)
    total_net_exposure = Column(Float, default=0)
    pfe = Column(Float, default=0)                    # Potential Future Exposure
    currency = Column(String(20), default="USD")
    as_of_datetime = Column(DateTime, server_default=func.now())
    source = Column(String(200), default="ETRM-Simulator")

    counterparty = relationship("Counterparty", back_populates="exposures")

    __table_args__ = (
        Index("idx_exposures_cp_bucket", "counterparty_id", "time_bucket"),
    )

    def __repr__(self):
        return (
            f"<Exposure id={self.id} counterparty_id={self.counterparty_id} "
            f"bucket={self.time_bucket} net_exposure={self.total_net_exposure}>"
        )


class Excess(Base):
    __tablename__ = "excesses"

    id = Column(Integer, primary_key=True, autoincrement=True)
    limit_id = Column(Integer, ForeignKey("credit_limits.id"), nullable=True)
    counterparty_id = Column(Integer, ForeignKey("counterparties.id"), nullable=False)
    excess_type = Column(String(80), nullable=False)  # ClosedLine/LimitBreached/NoLine/TenorExceeded/ProductNotCovered
    trade_ref = Column(String(200), nullable=True)
    trader_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    excess_amount = Column(Float, default=0)
    excess_at_datetime = Column(DateTime, server_default=func.now())
    status = Column(String(40), default="Open")  # Open/Acknowledged/Approved/Rejected/Escalated
    assigned_to_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    notification_sent = Column(Boolean, default=False)
    resolved_at = Column(DateTime, nullable=True)
    ai_triage_note = Column(Text, nullable=True)  # Auto-generated AI triage
    notes = Column(Text, nullable=True)

    limit = relationship("CreditLimit", back_populates="exceeds")
    counterparty = relationship("Counterparty", back_populates="exceeds")
    trader = relationship(
        "User",
        back_populates="excess_as_trader",
        foreign_keys=[trader_id],
    )
    assigned_to = relationship(
        "User",
        back_populates="exceeds_assigned",
        foreign_keys=[assigned_to_user_id],
    )

    __table_args__ = (
        Index("idx_excesses_cp_status", "counterparty_id", "status"),
    )

    def __repr__(self):
        return (
            f"<Excess id={self.id} counterparty_id={self.counterparty_id} "
            f"type={self.excess_type} status={self.status}>"
        )


class CreditNote(Base):
    __tablename__ = "credit_notes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    counterparty_id = Column(Integer, ForeignKey("counterparties.id"), nullable=False)
    linked_limit_id = Column(Integer, ForeignKey("credit_limits.id"), nullable=True)
    linked_excess_id = Column(Integer, ForeignKey("excesses.id"), nullable=True)
    note_type = Column(String(80), nullable=False, default="Annual Review")
    title = Column(String(255), nullable=False)
    recommendation = Column(String(40), nullable=False, default="Approve")
    summary = Column(Text, nullable=True)
    rationale = Column(Text, nullable=True)
    conditions = Column(Text, nullable=True)
    requested_limit_amount = Column(Float, nullable=True)
    requested_tenor_days = Column(Integer, nullable=True)
    currency = Column(String(20), nullable=False, default="USD")
    status = Column(String(40), nullable=False, default="Draft")  # Draft/Submitted/InReview/Approved/Rejected/Archived
    required_approvals = Column(Integer, nullable=False, default=1)
    required_min_seniority = Column(String(80), nullable=True)
    four_eyes_required = Column(Boolean, default=False)
    escalation_target_role = Column(String(120), nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    submitted_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    final_decision_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    final_decision_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    counterparty = relationship("Counterparty", back_populates="credit_notes")
    linked_limit = relationship("CreditLimit", back_populates="credit_notes")
    linked_excess = relationship("Excess")
    created_by = relationship("User", foreign_keys=[created_by_user_id])
    submitted_by = relationship("User", foreign_keys=[submitted_by_user_id])
    final_decision_by = relationship("User", foreign_keys=[final_decision_by_user_id])
    approvals = relationship("CreditNoteApproval", back_populates="credit_note")

    __table_args__ = (
        Index("idx_credit_notes_cp_status", "counterparty_id", "status"),
    )

    def __repr__(self):
        return (
            f"<CreditNote id={self.id} counterparty_id={self.counterparty_id} "
            f"type={self.note_type} status={self.status}>"
        )


class CreditNoteApproval(Base):
    __tablename__ = "credit_note_approvals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    credit_note_id = Column(Integer, ForeignKey("credit_notes.id"), nullable=False)
    approver_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    decision = Column(String(40), nullable=False)  # Approved/Rejected
    decision_notes = Column(Text, nullable=True)
    approval_order = Column(Integer, nullable=True)
    decided_at = Column(DateTime, server_default=func.now())

    credit_note = relationship("CreditNote", back_populates="approvals")
    approver = relationship("User")

    __table_args__ = (
        Index("idx_credit_note_approvals_note", "credit_note_id", "approval_order"),
    )

    def __repr__(self):
        return (
            f"<CreditNoteApproval id={self.id} credit_note_id={self.credit_note_id} "
            f"decision={self.decision}>"
        )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    table_name = Column(String(120))
    record_id = Column(Integer)
    action = Column(String(40))                      # Create/Update/Delete
    changed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    changed_at = Column(DateTime, server_default=func.now())
    old_values = Column(Text, nullable=True)          # JSON
    new_values = Column(Text, nullable=True)          # JSON

    changed_by = relationship("User", back_populates="audit_logs")

    def __repr__(self):
        return (
            f"<AuditLog id={self.id} table={self.table_name} "
            f"record_id={self.record_id} action={self.action}>"
        )


class ChatHistory(Base):
    __tablename__ = "chat_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    session_id = Column(String(255), nullable=False)
    role = Column(String(40), nullable=False)         # user/assistant
    content = Column(Text, nullable=False)
    screen_context = Column(String(120), nullable=True)  # screen name
    record_context = Column(Text, nullable=True)      # JSON of open record
    last_action = Column(String(500), nullable=True)
    timestamp = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="chat_history")

    def __repr__(self):
        return f"<ChatHistory id={self.id} user_id={self.user_id} role={self.role}>"


class PreDealCheck(Base):
    __tablename__ = "pre_deal_checks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    counterparty_id = Column(Integer, ForeignKey("counterparties.id"), nullable=False)
    requested_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    result = Column(String(20), nullable=False, default="PASS")
    counterparty_name = Column(Text, nullable=True)
    product = Column(String(200), nullable=True)
    trade_type = Column(String(80), nullable=True)
    direction = Column(String(20), nullable=True)
    notional = Column(Float, nullable=True)
    currency = Column(String(20), nullable=True, default="USD")
    maturity_date = Column(String(40), nullable=True)
    portfolio = Column(String(200), nullable=True)
    internal_entity = Column(String(200), nullable=True)
    upfront_collateral = Column(Float, nullable=True)
    overall_headroom = Column(Float, nullable=True)
    trade_params_json = Column(Text, nullable=False)
    result_json = Column(Text, nullable=False)
    advisor_text = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    counterparty = relationship("Counterparty", back_populates="pre_deal_checks")
    requested_by = relationship("User", back_populates="pre_deal_checks")

    __table_args__ = (
        Index("idx_pre_deal_checks_user_created", "requested_by_user_id", "created_at"),
        Index("idx_pre_deal_checks_cp_created", "counterparty_id", "created_at"),
    )

    def __repr__(self):
        return (
            f"<PreDealCheck id={self.id} counterparty_id={self.counterparty_id} "
            f"result={self.result}>"
        )


class AppConfig(Base):
    __tablename__ = "app_config"

    key = Column(String(120), primary_key=True)
    value = Column(Text)
    description = Column(Text, nullable=True)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<AppConfig key={self.key} value={self.value}>"


class ReferenceDataItem(Base):
    __tablename__ = "reference_data_items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    data_type = Column(String(120), nullable=False)   # country/currency/product/sector/agency/role/etc.
    code = Column(String(120), nullable=False)
    display_name = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    attributes_json = Column(Text, nullable=True)     # JSON blob for type-specific attributes
    effective_from = Column(DateTime, nullable=True)
    effective_to = Column(DateTime, nullable=True)
    status = Column(String(40), default="Active")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        Index("idx_reference_data_type_code", "data_type", "code", unique=True),
    )

    def __repr__(self):
        return f"<ReferenceDataItem type={self.data_type} code={self.code}>"


class DelegationRule(Base):
    __tablename__ = "delegation_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    seniority_level = Column(String(80), nullable=False)
    rating_min_rank = Column(Integer, nullable=True)
    rating_max_rank = Column(Integer, nullable=True)
    max_approval_amount = Column(Float, nullable=False)
    max_approval_tenor_days = Column(Integer, nullable=False)
    limit_types_json = Column(Text, nullable=True)    # JSON list of limit types
    four_eyes_required = Column(Boolean, default=False)
    four_eyes_min_level = Column(String(80), nullable=True)
    escalation_target_role = Column(String(120), nullable=True)
    escalation_trigger = Column(Text, nullable=True)
    effective_from = Column(DateTime, nullable=True)
    effective_to = Column(DateTime, nullable=True)
    status = Column(String(40), default="Active")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self):
        return (
            f"<DelegationRule seniority={self.seniority_level} "
            f"amount={self.max_approval_amount} tenor={self.max_approval_tenor_days}>"
        )


class ManualTrade(Base):
    __tablename__ = "manual_trades"

    id = Column(Integer, primary_key=True, autoincrement=True)
    external_trade_ref = Column(String(200), nullable=True)
    counterparty_id = Column(Integer, ForeignKey("counterparties.id"), nullable=False)
    internal_entity = Column(String(200), nullable=False)
    trade_type = Column(String(80), nullable=False)
    product = Column(String(200), nullable=False)
    direction = Column(String(20), nullable=False)    # Buy/Sell
    notional_volume = Column(Float, nullable=False)
    volume_unit = Column(String(50), nullable=False)
    trade_date = Column(DateTime, nullable=False)
    delivery_start = Column(DateTime, nullable=False)
    delivery_end = Column(DateTime, nullable=False)
    price_type = Column(String(60), nullable=False)   # Fixed / Index / Index ± diff
    fixed_price = Column(Float, nullable=True)
    index_formula = Column(Text, nullable=True)
    trade_currency = Column(String(20), nullable=False, default="USD")
    mtm_source = Column(String(40), nullable=False, default="Manual")
    current_mtm = Column(Float, nullable=False, default=0.0)
    override_reason = Column(Text, nullable=True)
    override_expiry = Column(DateTime, nullable=True)
    hypothetical_flag = Column(Boolean, default=False)
    linked_agreement = Column(String(200), nullable=True)
    status = Column(String(40), default="Active")
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    counterparty = relationship("Counterparty")
    created_by = relationship("User", foreign_keys=[created_by_user_id])
    updated_by = relationship("User", foreign_keys=[updated_by_user_id])

    def __repr__(self):
        return (
            f"<ManualTrade id={self.id} counterparty_id={self.counterparty_id} "
            f"product={self.product} mtm={self.current_mtm}>"
        )


class MarketDataPoint(Base):
    __tablename__ = "market_data_points"

    id = Column(Integer, primary_key=True, autoincrement=True)
    price_type = Column(String(40), nullable=False)   # Spot / Forward / FX / IR / Vol
    instrument_key = Column(String(200), nullable=False)  # product / pair / curve key
    as_of_datetime = Column(DateTime, nullable=False)
    tenor_label = Column(String(80), nullable=True)
    strike = Column(Float, nullable=True)
    value = Column(Float, nullable=False)
    quote_currency = Column(String(20), nullable=False, default="USD")
    unit = Column(String(40), nullable=True)
    source = Column(String(40), nullable=False, default="Manual")
    source_reference = Column(String(255), nullable=True)
    override_reason = Column(Text, nullable=True)
    status = Column(String(40), default="Active")
    confidence_flag = Column(String(20), nullable=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    created_by = relationship("User", foreign_keys=[created_by_user_id])

    __table_args__ = (
        Index("idx_market_data_lookup", "price_type", "instrument_key", "as_of_datetime"),
    )

    def __repr__(self):
        return (
            f"<MarketDataPoint type={self.price_type} key={self.instrument_key} "
            f"value={self.value}>"
        )


class AIAgentDefinition(Base):
    __tablename__ = "ai_agent_definitions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_key = Column(String(200), unique=True, nullable=False)
    name = Column(String(255), nullable=False)
    category = Column(String(120), nullable=False)
    description = Column(Text, nullable=True)
    system_prompt = Column(Text, nullable=False)
    task_prompt_template = Column(Text, nullable=False)
    output_instructions = Column(Text, nullable=True)
    model_override = Column(String(255), nullable=True)
    temperature = Column(Float, default=0.3)
    max_tokens = Column(Integer, default=1024)
    allowed_screens = Column(Text, nullable=True)   # CSV / JSON-lite
    allowed_roles = Column(Text, nullable=True)     # CSV
    is_active = Column(Integer, default=1)
    sort_order = Column(Integer, default=0)
    version = Column(Integer, default=1)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<AIAgentDefinition key={self.agent_key} name={self.name}>"


class AIUserContextProfile(Base):
    __tablename__ = "ai_user_context_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    role_profile = Column(Text, nullable=True)
    industries_covered = Column(Text, nullable=True)
    commodities_covered = Column(Text, nullable=True)
    regions_covered = Column(Text, nullable=True)
    preferred_answer_style = Column(Text, nullable=True)
    risk_appetite = Column(Text, nullable=True)
    default_focus_areas = Column(Text, nullable=True)
    analyst_preferences = Column(Text, nullable=True)
    context_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="ai_context_profile")

    def __repr__(self):
        return f"<AIUserContextProfile user_id={self.user_id}>"


class AIAgentExecutionLog(Base):
    __tablename__ = "ai_agent_execution_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_key = Column(String(200), nullable=False)
    feature_key = Column(String(200), nullable=True)
    entrypoint = Column(String(255), nullable=True)
    screen_context = Column(String(120), nullable=True)
    record_context = Column(Text, nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    provider = Column(String(120), nullable=True)
    model = Column(String(255), nullable=True)
    execution_mode = Column(String(80), nullable=True)  # live_ai | demo_fallback | error
    is_live_ai = Column(Integer, default=0)
    success = Column(Integer, default=1)
    latency_ms = Column(Integer, nullable=True)
    prompt_version = Column(Integer, nullable=True)
    input_excerpt = Column(Text, nullable=True)
    output_excerpt = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    user = relationship("User", back_populates="ai_agent_logs")

    def __repr__(self):
        return (
            f"<AIAgentExecutionLog id={self.id} agent_key={self.agent_key} "
            f"provider={self.provider} success={self.success}>"
        )


class ExternalConnector(Base):
    __tablename__ = "external_connectors"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    connector_type = Column(String(50), nullable=False)  # etrm | market_data | news | ai_model
    provider = Column(String(100), nullable=False)
    host_url = Column(String(500))
    api_key = Column(String(500))
    extra_config = Column(Text)                       # JSON blob
    polling_interval_sec = Column(Integer, default=60)
    is_active = Column(Integer, default=1)
    last_connected_at = Column(DateTime)
    last_status = Column(String(200), default="Not tested")
    last_error = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self):
        return f"<ExternalConnector id={self.id} name={self.name} type={self.connector_type}>"
