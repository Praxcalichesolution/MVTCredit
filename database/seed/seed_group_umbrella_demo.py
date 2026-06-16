"""
Synthetic demo seed for organization umbrella exposure.

Creates a Shell-style group with a parent umbrella limit, subsidiary lines,
ratings, and multi-bucket exposure data so the organization tree view has
meaningful drill-down content.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta

from sqlalchemy.exc import DBAPIError


logger = logging.getLogger(__name__)

_DEADLOCK_RETRY_DELAYS_SECONDS = (0.25, 0.75, 1.5)


def _find_user_id(db) -> int | None:
    from database.models import User

    user = (
        db.query(User)
        .filter(User.role.in_(["credit_officer", "admin"]))
        .order_by(User.id.asc())
        .first()
    )
    return user.id if user else None


def _is_retryable_sqlserver_deadlock(exc: Exception) -> bool:
    if not isinstance(exc, DBAPIError):
        return False

    message_parts = [str(exc)]
    if getattr(exc, "orig", None) is not None:
        message_parts.append(str(exc.orig))
        orig_args = getattr(exc.orig, "args", ())
        message_parts.extend(str(arg) for arg in orig_args)

    message = " ".join(message_parts).lower()
    return "deadlock victim" in message or "transaction (process id" in message or "(1205)" in message


def seed_group_umbrella_demo(db) -> dict:
    attempts = len(_DEADLOCK_RETRY_DELAYS_SECONDS) + 1
    for attempt in range(1, attempts + 1):
        try:
            return _seed_group_umbrella_demo_once(db)
        except Exception as exc:
            db.rollback()
            try:
                db.expire_all()
            except Exception:
                pass

            if not _is_retryable_sqlserver_deadlock(exc) or attempt >= attempts:
                raise

            delay = _DEADLOCK_RETRY_DELAYS_SECONDS[attempt - 1]
            logger.warning(
                "Retrying organization umbrella demo seed after SQL Server deadlock "
                "(attempt %d/%d, sleep %.2fs).",
                attempt + 1,
                attempts,
                delay,
            )
            time.sleep(delay)


def _seed_group_umbrella_demo_once(db) -> dict:
    from calculators.exposure import sync_group_umbrella_limit_used_amount
    from database.models import Counterparty, CounterpartyGroup, CreditLimit, CreditRating, Exposure

    now = datetime.utcnow()
    user_id = _find_user_id(db)

    group = db.query(CounterpartyGroup).filter(CounterpartyGroup.name == "Shell Group").first()
    created_group = False
    if not group:
        group = CounterpartyGroup(
            name="Shell Group",
            description="Synthetic umbrella-credit demo group spanning multiple Shell legal entities.",
        )
        db.add(group)
        db.flush()
        created_group = True

    counterparty_specs = [
        {
            "key": "holdco",
            "legal_name": "Shell Energy Holdings Plc",
            "short_name": "SHELL HOLDCO",
            "country_domicile": "GB",
            "country_risk": "GB",
            "country_ppob": "GB",
            "industry": "Integrated Energy",
            "status": "Active",
            "credit_cleared": True,
            "review_frequency": "Quarterly",
            "isda_signed": True,
            "netting_type": "International",
        },
        {
            "key": "us",
            "legal_name": "Shell Trading US Company",
            "short_name": "SHELL US",
            "country_domicile": "US",
            "country_risk": "US",
            "country_ppob": "US",
            "industry": "Energy Trading",
            "status": "Active",
            "credit_cleared": True,
            "review_frequency": "Quarterly",
            "isda_signed": True,
            "netting_type": "International",
        },
        {
            "key": "eu",
            "legal_name": "Shell Energy Europe Ltd",
            "short_name": "SHELL EU",
            "country_domicile": "NL",
            "country_risk": "NL",
            "country_ppob": "NL",
            "industry": "Energy Trading",
            "status": "Active",
            "credit_cleared": True,
            "review_frequency": "Quarterly",
            "isda_signed": True,
            "netting_type": "International",
        },
        {
            "key": "asia",
            "legal_name": "Shell LNG Asia Pte Ltd",
            "short_name": "SHELL LNG ASIA",
            "country_domicile": "SG",
            "country_risk": "SG",
            "country_ppob": "SG",
            "industry": "LNG Trading",
            "status": "Active",
            "credit_cleared": True,
            "review_frequency": "Quarterly",
            "isda_signed": True,
            "netting_type": "International",
        },
    ]

    counterparties: dict[str, Counterparty] = {}
    created_counterparties = 0
    for spec in counterparty_specs:
        cp = db.query(Counterparty).filter(Counterparty.legal_name == spec["legal_name"]).first()
        if not cp:
            cp = Counterparty(
                legal_name=spec["legal_name"],
                short_name=spec["short_name"],
                group_id=group.id,
                country_domicile=spec["country_domicile"],
                country_risk=spec["country_risk"],
                country_ppob=spec["country_ppob"],
                industry=spec["industry"],
                status=spec["status"],
                credit_cleared=spec["credit_cleared"],
                relationship_owner_id=user_id,
                review_frequency=spec["review_frequency"],
                last_review_date=now - timedelta(days=35),
                next_review_date=now + timedelta(days=55),
                isda_signed=spec["isda_signed"],
                netting_type=spec["netting_type"],
                credit_health_score=86.0 if spec["key"] == "holdco" else 82.0,
                health_score_updated_at=now,
            )
            db.add(cp)
            db.flush()
            created_counterparties += 1
        else:
            cp.group_id = group.id
            cp.country_domicile = spec["country_domicile"]
            cp.country_risk = spec["country_risk"]
            cp.country_ppob = spec["country_ppob"]
            cp.industry = spec["industry"]
            cp.status = spec["status"]
            cp.credit_cleared = spec["credit_cleared"]
            cp.relationship_owner_id = cp.relationship_owner_id or user_id
            cp.review_frequency = spec["review_frequency"]
            cp.isda_signed = spec["isda_signed"]
            cp.netting_type = spec["netting_type"]
        counterparties[spec["key"]] = cp

    holdco = counterparties["holdco"]
    for child_key in ["us", "eu", "asia"]:
        counterparties[child_key].parent_id = holdco.id

    limit_specs = [
        {
            "key": "holdco-umbrella",
            "counterparty": "holdco",
            "parent_key": None,
            "amount": 1_000_000_000.0,
            "type": "MAR",
            "kind": "Hard",
            "internal_entity": "MVT Global Credit",
            "product_group": None,
            "country": None,
        },
        {
            "key": "us-line",
            "counterparty": "us",
            "parent_key": "holdco-umbrella",
            "amount": 450_000_000.0,
            "type": "MAR",
            "kind": "Hard",
            "internal_entity": "MVT Energy Americas",
            "product_group": "Crude and Refined",
            "country": "US",
        },
        {
            "key": "eu-line",
            "counterparty": "eu",
            "parent_key": "holdco-umbrella",
            "amount": 300_000_000.0,
            "type": "MAR",
            "kind": "Hard",
            "internal_entity": "MVT Energy Europe",
            "product_group": "Gas and Power",
            "country": "NL",
        },
        {
            "key": "asia-line",
            "counterparty": "asia",
            "parent_key": "holdco-umbrella",
            "amount": 250_000_000.0,
            "type": "MAR",
            "kind": "Hard",
            "internal_entity": "MVT LNG Asia",
            "product_group": "LNG",
            "country": "SG",
        },
    ]

    limit_rows: dict[str, CreditLimit] = {}
    created_limits = 0
    for spec in limit_specs:
        cp = counterparties[spec["counterparty"]]
        row = (
            db.query(CreditLimit)
            .filter(
                CreditLimit.counterparty_id == cp.id,
                CreditLimit.limit_type == spec["type"],
                CreditLimit.limit_kind == spec["kind"],
                CreditLimit.internal_entity == spec["internal_entity"],
            )
            .first()
        )
        if not row:
            row = CreditLimit(
                counterparty_id=cp.id,
                internal_entity=spec["internal_entity"],
                product_group=spec["product_group"],
                country=spec["country"],
                limit_type=spec["type"],
                limit_kind=spec["kind"],
                status="Open",
                currency="USD",
                limit_amount=spec["amount"],
                used_amount=0.0,
                credit_officer_id=user_id,
                valid_from=now - timedelta(days=30),
                valid_to=now + timedelta(days=365),
            )
            db.add(row)
            db.flush()
            created_limits += 1
        else:
            row.status = "Open"
            row.currency = "USD"
            row.limit_amount = spec["amount"]
            row.internal_entity = spec["internal_entity"]
            row.product_group = spec["product_group"]
            row.country = spec["country"]
            row.valid_from = row.valid_from or (now - timedelta(days=30))
            row.valid_to = row.valid_to or (now + timedelta(days=365))
        limit_rows[spec["key"]] = row

    for spec in limit_specs:
        row = limit_rows[spec["key"]]
        parent_key = spec["parent_key"]
        row.parent_limit_id = limit_rows[parent_key].id if parent_key else None

    rating_specs = [
        ("holdco", "S&P", "A", "Stable", 55.0),
        ("us", "Moody's", "A2", "Stable", 52.0),
        ("eu", "Fitch", "A-", "Stable", 50.0),
        ("asia", "S&P", "BBB+", "Stable", 48.0),
    ]
    created_ratings = 0
    for key, agency, rating, watch_status, recovery in rating_specs:
        cp = counterparties[key]
        db.query(CreditRating).filter(
            CreditRating.counterparty_id == cp.id,
            CreditRating.agency == agency,
            CreditRating.is_current == True,  # noqa: E712
        ).update({"is_current": False})
        existing = (
            db.query(CreditRating)
            .filter(
                CreditRating.counterparty_id == cp.id,
                CreditRating.agency == agency,
                CreditRating.rating == rating,
                CreditRating.is_current == True,  # noqa: E712
            )
            .first()
        )
        if not existing:
            existing = CreditRating(
                counterparty_id=cp.id,
                rating_type="External",
                agency=agency,
                rating=rating,
                rating_date=now - timedelta(days=12),
                is_current=True,
                watch_status=watch_status,
                recovery_rate_pct=recovery,
                rated_by_user_id=user_id,
            )
            db.add(existing)
            created_ratings += 1
        else:
            existing.rating_date = now - timedelta(days=12)
            existing.is_current = True
            existing.watch_status = watch_status
            existing.recovery_rate_pct = recovery

    exposure_specs = [
        ("us", "1-3M", 280_000_000.0, 260_000_000.0, "MVT Energy Americas", "UmbrellaDemo:SHELL-US:1-3M"),
        ("us", "3-6M", 175_000_000.0, 160_000_000.0, "MVT Energy Americas", "UmbrellaDemo:SHELL-US:3-6M"),
        ("eu", "1-3M", 205_000_000.0, 190_000_000.0, "MVT Energy Europe", "UmbrellaDemo:SHELL-EU:1-3M"),
        ("eu", "6M-1Y", 135_000_000.0, 120_000_000.0, "MVT Energy Europe", "UmbrellaDemo:SHELL-EU:6M-1Y"),
        ("asia", "1-3M", 122_000_000.0, 110_000_000.0, "MVT LNG Asia", "UmbrellaDemo:SHELL-ASIA:1-3M"),
        ("asia", ">1Y", 78_000_000.0, 70_000_000.0, "MVT LNG Asia", "UmbrellaDemo:SHELL-ASIA:>1Y"),
    ]
    created_exposures = 0
    for cp_key, bucket, gross, net, internal_entity, source in exposure_specs:
        cp = counterparties[cp_key]
        row = db.query(Exposure).filter(Exposure.source == source).first()
        if not row:
            row = Exposure(source=source)
            db.add(row)
            created_exposures += 1
        row.counterparty_id = cp.id
        row.internal_entity = internal_entity
        row.time_bucket = bucket
        row.bucket_date = now + timedelta(days=90 if bucket == "1-3M" else 160 if bucket == "3-6M" else 320 if bucket == "6M-1Y" else 420)
        row.gross_mtm = gross
        row.net_mtm = net
        row.settlement_receivable = 0.0
        row.settlement_payable = 0.0
        row.total_gross_exposure = gross
        row.total_net_exposure = net
        row.pfe = round(net * 0.18, 2)
        row.currency = "USD"
        row.as_of_datetime = now

    db.flush()
    sync_group_umbrella_limit_used_amount(holdco.id, db)

    db.commit()

    return {
        "message": "Organization umbrella demo data is ready.",
        "group_created": created_group,
        "counterparties_created": created_counterparties,
        "limits_created": created_limits,
        "ratings_created": created_ratings,
        "exposures_created": created_exposures,
        "group_name": group.name,
        "organization_net_exposure": 910_000_000.0,
        "umbrella_limit_amount": 1_000_000_000.0,
    }
