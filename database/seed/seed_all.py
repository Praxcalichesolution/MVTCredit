"""
Master seeder for MVT Credit System.
Idempotent — safe to run on every startup.
Creates realistic energy-trading counterparty demo data.
"""
import logging
import sys
import os
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Guard: already seeded?
# ---------------------------------------------------------------------------

def is_seeded(db) -> bool:
    from database.models import User
    try:
        return db.query(User).first() is not None
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def seed_users(db):
    from database.models import User
    if db.query(User).first():
        logger.info("Users already seeded — skipping.")
        return

    try:
        from passlib.context import CryptContext
        pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
        def _hash(pw): return pwd_ctx.hash(pw)
    except ImportError:
        import hashlib
        def _hash(pw): return hashlib.sha256(pw.encode()).hexdigest()

    users_data = [
        {
            "email": "sarah.jones@company.com",
            "password": "CreditHead2026!",
            "full_name": "Sarah Jones",
            "role": "credit_officer",
            "seniority_level": "head",
        },
        {
            "email": "mike.chen@company.com",
            "password": "CreditSenior2026!",
            "full_name": "Mike Chen",
            "role": "credit_officer",
            "seniority_level": "senior",
        },
        {
            "email": "anna.smith@company.com",
            "password": "CreditOfficer2026!",
            "full_name": "Anna Smith",
            "role": "credit_officer",
            "seniority_level": "officer",
        },
        {
            "email": "james.trader@company.com",
            "password": "Trader2026!",
            "full_name": "James Trader",
            "role": "trader",
            "seniority_level": "senior",
        },
        {
            "email": "admin@company.com",
            "password": "Admin2026!",
            "full_name": "System Administrator",
            "role": "admin",
            "seniority_level": None,
        },
        {
            "email": "olivia.cro@company.com",
            "password": "Executive2026!",
            "full_name": "Olivia Carter",
            "role": "executive",
            "seniority_level": "head",
            "desk": "Enterprise Risk",
            "title": "Chief Risk Officer",
        },
    ]

    users = []
    for u in users_data:
        users.append(User(
            email=u["email"],
            hashed_password=_hash(u["password"]),
            full_name=u["full_name"],
            role=u["role"],
            seniority_level=u["seniority_level"],
            desk=u.get("desk"),
            title=u.get("title"),
            is_active=1,
        ))

    db.add_all(users)
    db.commit()
    logger.info("Seeded %d users.", len(users))


def ensure_executive_user(db):
    from database.models import User

    existing = db.query(User).filter_by(email="olivia.cro@company.com").first()
    if existing:
        return

    try:
        from passlib.context import CryptContext
        pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")
        hashed_password = pwd_ctx.hash("Executive2026!")
    except ImportError:
        import hashlib
        hashed_password = hashlib.sha256("Executive2026!".encode()).hexdigest()

    db.add(User(
        email="olivia.cro@company.com",
        hashed_password=hashed_password,
        full_name="Olivia Carter",
        role="executive",
        seniority_level="head",
        desk="Enterprise Risk",
        title="Chief Risk Officer",
        is_active=1,
    ))
    db.commit()
    logger.info("Seeded missing executive user.")


# ---------------------------------------------------------------------------
# Counterparty Groups
# ---------------------------------------------------------------------------

def seed_groups(db):
    from database.models import CounterpartyGroup
    if db.query(CounterpartyGroup).first():
        logger.info("CounterpartyGroups already seeded — skipping.")
        return

    groups = [
        CounterpartyGroup(name="Energy Majors",         description="Integrated oil & gas majors and large independents"),
        CounterpartyGroup(name="Financial Institutions", description="Banks, funds, and financial counterparties"),
        CounterpartyGroup(name="Utilities",             description="Power utilities and grid operators"),
    ]
    db.add_all(groups)
    db.commit()
    logger.info("Seeded %d counterparty groups.", len(groups))


# ---------------------------------------------------------------------------
# Counterparties
# ---------------------------------------------------------------------------

def seed_counterparties(db):
    from database.models import Counterparty, CounterpartyGroup, User
    if db.query(Counterparty).first():
        logger.info("Counterparties already seeded — skipping.")
        return

    energy_group = db.query(CounterpartyGroup).filter_by(name="Energy Majors").first()
    officer = db.query(User).filter_by(email="mike.chen@company.com").first()
    head = db.query(User).filter_by(email="sarah.jones@company.com").first()
    now = datetime.utcnow()

    cps = [
        Counterparty(
            legal_name="Shell International Trading and Shipping Company B.V.",
            short_name="Shell Intl",
            country_domicile="NL",
            country_risk="NL",
            country_ppob="NL",
            industry="Integrated Oil & Gas",
            group_id=energy_group.id if energy_group else None,
            credit_cleared=True,
            status="Active",
            relationship_owner_id=head.id if head else None,
            last_review_date=now - timedelta(days=60),
            next_review_date=now + timedelta(days=30),
            review_frequency="Quarterly",
            isda_signed=True,
            netting_type="International",
            credit_health_score=88.5,
            health_score_updated_at=now,
        ),
        Counterparty(
            legal_name="BP Oil International Limited",
            short_name="BP Oil",
            country_domicile="GB",
            country_risk="GB",
            country_ppob="GB",
            industry="Integrated Oil & Gas",
            group_id=energy_group.id if energy_group else None,
            credit_cleared=True,
            status="Active",
            relationship_owner_id=head.id if head else None,
            last_review_date=now - timedelta(days=45),
            next_review_date=now + timedelta(days=45),
            review_frequency="Quarterly",
            isda_signed=True,
            netting_type="International",
            credit_health_score=85.0,
            health_score_updated_at=now,
        ),
        Counterparty(
            legal_name="Vitol Group B.V.",
            short_name="Vitol",
            country_domicile="NL",
            country_risk="NL",
            country_ppob="NL",
            industry="Independent Commodity Trader",
            group_id=energy_group.id if energy_group else None,
            credit_cleared=True,
            status="Active",
            relationship_owner_id=officer.id if officer else None,
            last_review_date=now - timedelta(days=90),
            next_review_date=now + timedelta(days=0),
            review_frequency="Quarterly",
            isda_signed=True,
            netting_type="International",
            credit_health_score=75.2,
            health_score_updated_at=now,
        ),
        Counterparty(
            legal_name="Trafigura Group Pte. Ltd.",
            short_name="Trafigura",
            country_domicile="SG",
            country_risk="SG",
            country_ppob="SG",
            industry="Independent Commodity Trader",
            group_id=energy_group.id if energy_group else None,
            credit_cleared=True,
            status="Active",
            relationship_owner_id=officer.id if officer else None,
            last_review_date=now - timedelta(days=75),
            next_review_date=now + timedelta(days=15),
            review_frequency="Quarterly",
            isda_signed=True,
            netting_type="Domestic",
            credit_health_score=72.8,
            health_score_updated_at=now,
        ),
        Counterparty(
            legal_name="Glencore Energy UK Ltd.",
            short_name="Glencore",
            country_domicile="GB",
            country_risk="CH",
            country_ppob="CH",
            industry="Diversified Mining & Trading",
            group_id=energy_group.id if energy_group else None,
            credit_cleared=True,
            status="Watchlist",
            relationship_owner_id=head.id if head else None,
            last_review_date=now - timedelta(days=30),
            next_review_date=now + timedelta(days=60),
            review_frequency="Monthly",
            isda_signed=False,
            netting_type="None",
            credit_health_score=55.0,
            health_score_updated_at=now,
        ),
        Counterparty(
            legal_name="Gunvor Group Ltd.",
            short_name="Gunvor",
            country_domicile="CH",
            country_risk="CH",
            country_ppob="CH",
            industry="Independent Commodity Trader",
            group_id=energy_group.id if energy_group else None,
            credit_cleared=False,
            status="Active",
            relationship_owner_id=officer.id if officer else None,
            last_review_date=now - timedelta(days=120),
            next_review_date=now + timedelta(days=60),
            review_frequency="Semi-Annual",
            isda_signed=False,
            netting_type="None",
            credit_health_score=48.3,
            health_score_updated_at=now,
        ),
        Counterparty(
            legal_name="European Energy Exchange AG",
            short_name="EEX",
            country_domicile="DE",
            country_risk="DE",
            country_ppob="DE",
            industry="Exchange / CCP",
            group_id=None,
            credit_cleared=True,
            status="Active",
            relationship_owner_id=head.id if head else None,
            last_review_date=now - timedelta(days=180),
            next_review_date=now + timedelta(days=180),
            review_frequency="Annual",
            isda_signed=True,
            netting_type="International",
            credit_health_score=95.0,
            health_score_updated_at=now,
        ),
        Counterparty(
            legal_name="Mercuria Energy Trading S.A.",
            short_name="Mercuria",
            country_domicile="CH",
            country_risk="CH",
            country_ppob="CH",
            industry="Independent Commodity Trader",
            group_id=energy_group.id if energy_group else None,
            credit_cleared=True,
            status="Active",
            relationship_owner_id=officer.id if officer else None,
            last_review_date=now - timedelta(days=55),
            next_review_date=now + timedelta(days=35),
            review_frequency="Quarterly",
            isda_signed=True,
            netting_type="International",
            credit_health_score=70.1,
            health_score_updated_at=now,
        ),
    ]

    db.add_all(cps)
    db.commit()
    logger.info("Seeded %d counterparties.", len(cps))


# ---------------------------------------------------------------------------
# Credit Ratings
# ---------------------------------------------------------------------------

def seed_ratings(db):
    from database.models import CreditRating, Counterparty, User
    if db.query(CreditRating).first():
        logger.info("CreditRatings already seeded — skipping.")
        return

    now = datetime.utcnow()
    analyst = db.query(User).filter_by(email="anna.smith@company.com").first()

    # (short_name, agency, current_rating, current_watch, historical_rating, hist_watch)
    rating_data = [
        ("Shell Intl",  "Moody's", "A1",   "Stable",   "Aa3",  "Negative"),
        ("Shell Intl",  "S&P",     "A+",   "Stable",   "AA-",  "Negative"),
        ("BP Oil",      "Moody's", "A2",   "Stable",   "A1",   "Negative"),
        ("BP Oil",      "S&P",     "A",    "Stable",   "A+",   "Negative"),
        ("Vitol",       "Moody's", "Baa1", "Stable",   "Baa1", "Positive"),
        ("Vitol",       "S&P",     "BBB+", "Stable",   "BBB",  "Positive"),
        ("Trafigura",   "Moody's", "Baa2", "Stable",   "Baa2", "Stable"),
        ("Trafigura",   "S&P",     "BBB",  "Stable",   "BBB-", "Positive"),
        ("Glencore",    "Moody's", "Baa3", "Negative", "Baa2", "Negative"),
        ("Glencore",    "S&P",     "BBB-", "Negative", "BBB",  "Negative"),
        ("Gunvor",      "Moody's", "Ba1",  "Stable",   "Ba2",  "Positive"),
        ("Gunvor",      "S&P",     "BB+",  "Stable",   "BB",   "Positive"),
        ("EEX",         "Moody's", "Aa3",  "Stable",   "Aa3",  "Stable"),
        ("EEX",         "S&P",     "AA-",  "Stable",   "AA-",  "Stable"),
        ("Mercuria",    "Moody's", "Baa2", "Stable",   "Baa3", "Positive"),
        ("Mercuria",    "S&P",     "BBB",  "Stable",   "BBB-", "Positive"),
    ]

    ratings = []
    for short_name, agency, cur_rating, cur_watch, hist_rating, hist_watch in rating_data:
        cp = db.query(Counterparty).filter_by(short_name=short_name).first()
        if not cp:
            continue
        # Historical
        ratings.append(CreditRating(
            counterparty_id=cp.id,
            rating_type="External",
            agency=agency,
            rating=hist_rating,
            rating_date=now - timedelta(days=365),
            is_current=False,
            watch_status=hist_watch,
            recovery_rate_pct=40.0,
            rated_by_user_id=analyst.id if analyst else None,
        ))
        # Current
        ratings.append(CreditRating(
            counterparty_id=cp.id,
            rating_type="External",
            agency=agency,
            rating=cur_rating,
            rating_date=now - timedelta(days=30),
            is_current=True,
            watch_status=cur_watch,
            recovery_rate_pct=40.0,
            rated_by_user_id=analyst.id if analyst else None,
        ))

    db.add_all(ratings)
    db.commit()
    logger.info("Seeded %d credit ratings.", len(ratings))


# ---------------------------------------------------------------------------
# Credit Limits
# ---------------------------------------------------------------------------

def seed_limits(db):
    from database.models import CreditLimit, Counterparty, User
    if db.query(CreditLimit).first():
        logger.info("CreditLimits already seeded — skipping.")
        return

    now = datetime.utcnow()
    head = db.query(User).filter_by(email="sarah.jones@company.com").first()
    officer = db.query(User).filter_by(email="mike.chen@company.com").first()
    anna = db.query(User).filter_by(email="anna.smith@company.com").first()

    # (short_name, internal_entity, product_group, limit_amount, used_pct, limit_type, limit_kind, status)
    limit_specs = [
        # Shell — global + product
        ("Shell Intl", "MVT Energy Europe", None,           100_000_000, 0.42, "MAR", "Hard",  "Open"),
        ("Shell Intl", "MVT Energy Europe", "Natural Gas",   30_000_000, 0.67, "MAR", "Soft",  "Open"),
        ("Shell Intl", "MVT Energy Asia",   None,            20_000_000, 0.15, "MAR", "Hard",  "Open"),
        # BP
        ("BP Oil",     "MVT Energy Europe", None,            80_000_000, 0.55, "MAR", "Hard",  "Open"),
        ("BP Oil",     "MVT Energy Europe", "Crude",         25_000_000, 0.88, "MAR", "Soft",  "Open"),
        ("BP Oil",     "MVT Energy Asia",   None,            15_000_000, 0.20, "MAR", "Hard",  "Open"),
        # Vitol
        ("Vitol",      "MVT Energy Europe", None,            50_000_000, 0.73, "MAR", "Hard",  "Open"),
        ("Vitol",      "MVT Energy Europe", "Power",         10_000_000, 0.45, "MAR", "Soft",  "Open"),
        ("Vitol",      "MVT Energy US",     None,             8_000_000, 0.10, "MAR", "Hard",  "Open"),
        # Trafigura
        ("Trafigura",  "MVT Energy Europe", None,            40_000_000, 0.61, "MAR", "Hard",  "Open"),
        ("Trafigura",  "MVT Energy Asia",   "LNG",           12_000_000, 0.80, "MAR", "Hard",  "Open"),
        # Glencore — watchlist, restricted
        ("Glencore",   "MVT Energy Europe", None,            25_000_000, 0.91, "MAR", "Hard",  "Watchlist"),
        ("Glencore",   "MVT Energy Europe", "Coal",           5_000_000, 0.50, "MAR", "Soft",  "Watchlist"),
        # Gunvor — credit not cleared, reserve only
        ("Gunvor",     "MVT Energy Europe", None,             5_000_000, 0.05, "MAR", "Reserve", "Pending"),
        # EEX — exchange, very high limit
        ("EEX",        "MVT Energy Europe", None,            50_000_000, 0.30, "PFE", "Hard",  "Open"),
        # Mercuria
        ("Mercuria",   "MVT Energy Europe", None,            35_000_000, 0.58, "MAR", "Hard",  "Open"),
        ("Mercuria",   "MVT Energy Europe", "NGLs",           8_000_000, 0.92, "MAR", "Hard",  "Open"),
        ("Mercuria",   "MVT Energy US",     None,             6_000_000, 0.15, "MAR", "Soft",  "Open"),
    ]

    limits = []
    for short_name, entity, prod_group, amount, used_pct, ltype, lkind, lstatus in limit_specs:
        cp = db.query(Counterparty).filter_by(short_name=short_name).first()
        if not cp:
            continue
        used = round(amount * used_pct, 2)
        limits.append(CreditLimit(
            counterparty_id=cp.id,
            internal_entity=entity,
            product_group=prod_group,
            limit_type=ltype,
            limit_kind=lkind,
            status=lstatus,
            currency="USD",
            limit_amount=amount,
            used_amount=used,
            max_tenor_buy_days=365,
            max_tenor_sell_days=180,
            credit_officer_id=officer.id if officer else None,
            approved_by_user_id=head.id if head else None,
            approved_at=now - timedelta(days=90),
            valid_from=now - timedelta(days=365),
            valid_to=now + timedelta(days=365),
            ratchet_active=False,
            has_covenants=(lstatus == "Watchlist"),
        ))

    db.add_all(limits)
    db.commit()
    logger.info("Seeded %d credit limits.", len(limits))


# ---------------------------------------------------------------------------
# Exposures
# ---------------------------------------------------------------------------

def seed_exposures(db):
    from database.models import Exposure, Counterparty
    if db.query(Exposure).first():
        logger.info("Exposures already seeded — skipping.")
        return

    now = datetime.utcnow()

    # (short_name, bucket, gross_mtm, net_mtm, settlement_rcv, settlement_pay, pfe)
    exposure_data = [
        # Shell
        ("Shell Intl", "<1M",   8_500_000,  7_200_000, 1_200_000, 300_000,  2_500_000),
        ("Shell Intl", "1-3M",  12_000_000, 10_500_000, 500_000,  200_000,  4_200_000),
        ("Shell Intl", "3-6M",  9_000_000,  8_100_000,  0,        0,        3_800_000),
        ("Shell Intl", "6M-1Y", 6_500_000,  5_900_000,  0,        0,        2_900_000),
        # BP
        ("BP Oil",     "<1M",   6_200_000,  5_400_000, 900_000,   150_000,  2_000_000),
        ("BP Oil",     "1-3M",  10_500_000, 9_200_000,  0,        0,        3_600_000),
        ("BP Oil",     "3-6M",  8_000_000,  7_100_000,  0,        0,        3_000_000),
        ("BP Oil",     ">1Y",   5_000_000,  4_500_000,  0,        0,        2_500_000),
        # Vitol
        ("Vitol",      "<1M",   4_800_000,  4_200_000, 700_000,   100_000,  1_500_000),
        ("Vitol",      "1-3M",  9_500_000,  8_400_000,  0,        0,        2_900_000),
        ("Vitol",      "3-6M",  6_200_000,  5_500_000,  0,        0,        2_200_000),
        ("Vitol",      "6M-1Y", 3_000_000,  2_700_000,  0,        0,        1_100_000),
        # Trafigura
        ("Trafigura",  "<1M",   3_500_000,  3_000_000, 500_000,   80_000,   1_200_000),
        ("Trafigura",  "1-3M",  7_200_000,  6_500_000,  0,        0,        2_300_000),
        ("Trafigura",  "3-6M",  4_800_000,  4_300_000,  0,        0,        1_700_000),
        ("Trafigura",  "6M-1Y", 2_200_000,  2_000_000,  0,        0,        900_000),
        # Glencore — elevated
        ("Glencore",   "<1M",   5_500_000,  4_900_000, 800_000,   50_000,   1_800_000),
        ("Glencore",   "1-3M",  9_800_000,  8_900_000,  0,        0,        3_200_000),
        ("Glencore",   "3-6M",  6_500_000,  5_900_000,  0,        0,        2_300_000),
        # Gunvor — small
        ("Gunvor",     "<1M",   200_000,    180_000,    50_000,   10_000,   80_000),
        ("Gunvor",     "1-3M",  80_000,     70_000,     0,        0,        30_000),
        # EEX — exchange, low credit exposure
        ("EEX",        "<1M",   2_000_000,  1_800_000, 300_000,   50_000,   500_000),
        ("EEX",        "1-3M",  5_500_000,  5_000_000,  0,        0,        1_200_000),
        ("EEX",        "3-6M",  4_000_000,  3_700_000,  0,        0,        900_000),
        # Mercuria
        ("Mercuria",   "<1M",   3_200_000,  2_900_000, 400_000,   60_000,   1_100_000),
        ("Mercuria",   "1-3M",  6_800_000,  6_100_000,  0,        0,        2_000_000),
        ("Mercuria",   "3-6M",  4_500_000,  4_000_000,  0,        0,        1_500_000),
        ("Mercuria",   "6M-1Y", 2_800_000,  2_500_000,  0,        0,        900_000),
    ]

    exposures = []
    for short_name, bucket, gross, net, rcv, pay, pfe in exposure_data:
        cp = db.query(Counterparty).filter_by(short_name=short_name).first()
        if not cp:
            continue
        exposures.append(Exposure(
            counterparty_id=cp.id,
            internal_entity="MVT Energy Europe",
            time_bucket=bucket,
            gross_mtm=gross,
            net_mtm=net,
            settlement_receivable=rcv,
            settlement_payable=pay,
            total_gross_exposure=gross + rcv,
            total_net_exposure=net + rcv - pay,
            pfe=pfe,
            currency="USD",
            as_of_datetime=now,
            source="ETRM-Simulator",
        ))

    db.add_all(exposures)
    db.commit()
    logger.info("Seeded %d exposure rows.", len(exposures))


# ---------------------------------------------------------------------------
# Excesses (sample breach events)
# ---------------------------------------------------------------------------

def seed_excesses(db):
    from database.models import Excess, Counterparty, CreditLimit, User
    if db.query(Excess).first():
        logger.info("Excesses already seeded — skipping.")
        return

    now = datetime.utcnow()
    trader = db.query(User).filter_by(email="james.trader@company.com").first()
    officer = db.query(User).filter_by(email="anna.smith@company.com").first()

    # Glencore limit is at 91% — simulate a breach
    glencore_cp = db.query(Counterparty).filter_by(short_name="Glencore").first()
    glencore_lim = db.query(CreditLimit).filter_by(
        counterparty_id=glencore_cp.id if glencore_cp else -1,
        status="Watchlist",
        product_group=None,
    ).first() if glencore_cp else None

    # Mercuria NGLs at 92% — simulate a breach
    mercuria_cp = db.query(Counterparty).filter_by(short_name="Mercuria").first()
    mercuria_lim = db.query(CreditLimit).filter_by(
        counterparty_id=mercuria_cp.id if mercuria_cp else -1,
        product_group="NGLs",
    ).first() if mercuria_cp else None

    excesses = []

    if glencore_cp and glencore_lim:
        excesses.append(Excess(
            limit_id=glencore_lim.id,
            counterparty_id=glencore_cp.id,
            excess_type="LimitBreached",
            trade_ref="TRD-2026-04821",
            trader_id=trader.id if trader else None,
            excess_amount=250_000,
            excess_at_datetime=now - timedelta(hours=3),
            status="Acknowledged",
            assigned_to_user_id=officer.id if officer else None,
            notification_sent=True,
            ai_triage_note=(
                "Glencore exposure has breached the global MAR limit by $250k. "
                "Current watchlist status and covenant conditions apply. "
                "Recommend escalation to Head Credit Officer before approving. "
                "Breach driven by intraday MTM move on Natural Gas desk."
            ),
        ))

    if mercuria_cp and mercuria_lim:
        excesses.append(Excess(
            limit_id=mercuria_lim.id,
            counterparty_id=mercuria_cp.id,
            excess_type="LimitBreached",
            trade_ref="TRD-2026-04899",
            trader_id=trader.id if trader else None,
            excess_amount=580_000,
            excess_at_datetime=now - timedelta(minutes=45),
            status="Open",
            assigned_to_user_id=officer.id if officer else None,
            notification_sent=True,
            ai_triage_note=(
                "Mercuria NGLs sub-limit breached by $580k. "
                "Global Mercuria limit remains within bounds (58% utilised). "
                "Consider requesting a temporary sub-limit increase or re-hedging. "
                "ISDA netting agreement is in place — net exposure is lower."
            ),
        ))

    if excesses:
        db.add_all(excesses)
        db.commit()
        logger.info("Seeded %d excess events.", len(excesses))
    else:
        logger.info("No excess events seeded (counterparties/limits missing).")


# ---------------------------------------------------------------------------
# Master run_seed entry point
# ---------------------------------------------------------------------------

def run_seed(db):
    """
    Run all seed functions in dependency order.
    Callable from the API startup or CLI.
    """
    seed_users(db)
    ensure_executive_user(db)
    seed_groups(db)
    seed_counterparties(db)
    seed_ratings(db)
    seed_limits(db)
    seed_exposures(db)
    seed_excesses(db)

    from database.seed.seed_config import run_config_seed
    run_config_seed(db)

    logger.info("All MVT Credit seeds completed.")


def run_all_seeds():
    """CLI entry point — calls run_seed with a fresh session."""
    from database.db import SessionLocal, init_db

    init_db()

    db = SessionLocal()
    try:
        if is_seeded(db):
            logger.info("Database already seeded. Skipping.")
            print("Database already seeded. Skipping.")
            return

        print("Seeding MVT Credit database...")
        run_seed(db)
        print("All seeds complete.")
    except Exception as exc:
        db.rollback()
        logger.error("Seed error: %s", exc)
        print(f"ERROR during seeding: {exc}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    )
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    run_all_seeds()
