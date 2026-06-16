"""
calculators/breach_detector.py — Pure Python breach detection.
Scans all Open limits and creates Excess records for new breaches.
No HTTP, no AI — called by breach_monitor scheduler job.
"""
from datetime import datetime
import logging

from sqlalchemy.orm import Session

logger = logging.getLogger("mvt_credit.breach_detector")


def detect_all(db: Session) -> dict:
    """
    Scans all Open credit limits. Creates new Excess records for breaches not yet logged.

    Breach types:
    1. ClosedLine  — limit.status == 'Closed' but there is active exposure
    2. LimitBreached — (limit.used_amount / limit.limit_amount) > 1.0
    3. NoLine      — counterparty has exposures but no Open credit limits
    4. TenorExceeded — any exposure bucket_date beyond limit.max_maturity_date
    5. ProductNotCovered — (future; skipped for MVP)

    Returns {new_breaches: int, checks_run: int}
    """
    from database.models import CreditLimit, Counterparty, Exposure, Excess

    new_breaches = 0
    checks_run = 0

    # ── Pass 1: iterate over all Open + Closed limits ─────────────────────────
    limits = (
        db.query(CreditLimit)
        .filter(CreditLimit.status.in_(["Open", "Closed", "Watchlist"]))
        .all()
    )

    for limit in limits:
        checks_run += 1
        breaches = check_limit_for_breach(limit, db)
        for breach in breaches:
            if not is_breach_already_logged(limit.id, breach["excess_type"], db):
                excess = Excess(
                    limit_id=limit.id,
                    counterparty_id=limit.counterparty_id,
                    excess_type=breach["excess_type"],
                    excess_amount=breach.get("excess_amount", 0.0),
                    notes=breach.get("reason", ""),
                    status="Open",
                    notification_sent=False,
                    excess_at_datetime=datetime.utcnow(),
                )
                db.add(excess)
                new_breaches += 1
                logger.info(
                    "New breach detected: type=%s limit_id=%d counterparty_id=%d amount=%.2f",
                    breach["excess_type"], limit.id, limit.counterparty_id,
                    breach.get("excess_amount", 0.0),
                )

    # ── Pass 2: NoLine — counterparties with exposures but no Open limits ──────
    counterparties_with_open_limits = set(
        row[0]
        for row in db.query(CreditLimit.counterparty_id)
        .filter(CreditLimit.status == "Open")
        .distinct()
        .all()
    )
    counterparties_with_exposure = set(
        row[0]
        for row in db.query(Exposure.counterparty_id)
        .distinct()
        .all()
    )

    no_line_cps = counterparties_with_exposure - counterparties_with_open_limits
    for cp_id in no_line_cps:
        checks_run += 1
        # Use limit_id=None for NoLine breaches (no limit exists)
        if not _is_noline_already_logged(cp_id, db):
            total_exposure = (
                db.query(Exposure)
                .filter(Exposure.counterparty_id == cp_id)
                .all()
            )
            total_net = sum(float(e.total_net_exposure or 0.0) for e in total_exposure)
            excess = Excess(
                limit_id=None,
                counterparty_id=cp_id,
                excess_type="NoLine",
                excess_amount=total_net,
                notes="Counterparty has active exposure but no Open credit limits.",
                status="Open",
                notification_sent=False,
                excess_at_datetime=datetime.utcnow(),
            )
            db.add(excess)
            new_breaches += 1
            logger.info(
                "NoLine breach: counterparty_id=%d total_net_exposure=%.2f",
                cp_id, total_net,
            )

    if new_breaches > 0:
        db.commit()

    logger.info(
        "detect_all complete: checks_run=%d new_breaches=%d",
        checks_run, new_breaches,
    )
    return {"new_breaches": new_breaches, "checks_run": checks_run}


def check_limit_for_breach(limit, db: Session) -> list:
    """
    Returns list of {excess_type, excess_amount, reason} for all breaches on this limit.
    Checks: ClosedLine, LimitBreached, TenorExceeded.
    """
    from database.models import Exposure

    results = []
    limit_amount = float(limit.limit_amount or 0.0)
    used_amount = float(limit.used_amount or 0.0)

    # ── 1. ClosedLine ────────────────────────────────────────────────────────
    if limit.status == "Closed":
        exposures = (
            db.query(Exposure)
            .filter(Exposure.counterparty_id == limit.counterparty_id)
            .all()
        )
        total_net = sum(float(e.total_net_exposure or 0.0) for e in exposures)
        if total_net > 0:
            results.append({
                "excess_type": "ClosedLine",
                "excess_amount": total_net,
                "reason": (
                    f"Limit #{limit.id} is Closed but counterparty has "
                    f"active net exposure of {total_net:,.2f} {limit.currency or 'USD'}."
                ),
            })

    # ── 2. LimitBreached ────────────────────────────────────────────────────
    if limit.status in ("Open", "Watchlist") and limit_amount > 0:
        utilisation = used_amount / limit_amount
        if utilisation > 1.0:
            excess_amount = used_amount - limit_amount
            results.append({
                "excess_type": "LimitBreached",
                "excess_amount": round(excess_amount, 2),
                "reason": (
                    f"Limit #{limit.id} breached: used {used_amount:,.2f} "
                    f"exceeds limit {limit_amount:,.2f} "
                    f"({utilisation * 100:.1f}% utilisation)."
                ),
            })

    # ── 3. TenorExceeded ────────────────────────────────────────────────────
    if limit.max_maturity_date and limit.status in ("Open", "Watchlist"):
        exposures_with_date = (
            db.query(Exposure)
            .filter(
                Exposure.counterparty_id == limit.counterparty_id,
                Exposure.bucket_date.isnot(None),
            )
            .all()
        )
        for exp in exposures_with_date:
            if exp.bucket_date and exp.bucket_date > limit.max_maturity_date:
                tenor_net = float(exp.total_net_exposure or 0.0)
                if tenor_net > 0:
                    results.append({
                        "excess_type": "TenorExceeded",
                        "excess_amount": tenor_net,
                        "reason": (
                            f"Exposure bucket {exp.time_bucket} "
                            f"(date {exp.bucket_date.date()}) exceeds "
                            f"max maturity date {limit.max_maturity_date.date()} "
                            f"on limit #{limit.id}. Net exposure: {tenor_net:,.2f}."
                        ),
                    })
                    break  # one TenorExceeded per limit is enough

    return results


def is_breach_already_logged(limit_id: int, excess_type: str, db: Session) -> bool:
    """True if an Open excess of this type already exists for this limit."""
    from database.models import Excess

    exists = (
        db.query(Excess)
        .filter(
            Excess.limit_id == limit_id,
            Excess.excess_type == excess_type,
            Excess.status == "Open",
        )
        .first()
    )
    return exists is not None


def _is_noline_already_logged(counterparty_id: int, db: Session) -> bool:
    """True if an Open NoLine excess already exists for this counterparty (no limit)."""
    from database.models import Excess

    exists = (
        db.query(Excess)
        .filter(
            Excess.counterparty_id == counterparty_id,
            Excess.excess_type == "NoLine",
            Excess.status == "Open",
            Excess.limit_id.is_(None),
        )
        .first()
    )
    return exists is not None
