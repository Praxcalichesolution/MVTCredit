"""
calculators/limit_utilisation.py — Pure Python limit utilisation calculations.
No HTTP, no AI. All amounts as float, all dates as ISO strings.
"""
import json
import logging
from datetime import datetime

log = logging.getLogger(__name__)


# ── Colour band helper ────────────────────────────────────────────────────────

def _colour_band(pct: float) -> str:
    """Return colour band label based on utilisation percentage."""
    if pct > 100.0:
        return "exceeded"
    if pct > 90.0:
        return "breach"
    if pct >= 75.0:
        return "warn"
    return "safe"


# ── Public functions ──────────────────────────────────────────────────────────

def get_utilisation(limit_id: int, db) -> dict:
    """Return utilisation metrics for a single credit limit.

    Returns:
        {used, available, limit_amount, pct, colour_band, currency}
    """
    from database.models import CreditLimit

    limit = db.query(CreditLimit).filter(CreditLimit.id == limit_id).first()
    if limit is None:
        return {
            "used": 0.0,
            "available": 0.0,
            "limit_amount": 0.0,
            "pct": 0.0,
            "colour_band": "safe",
            "currency": "USD",
        }

    limit_amount = float(limit.limit_amount or 0.0)
    used = float(limit.used_amount or 0.0)
    available = max(limit_amount - used, 0.0)
    pct = round((used / limit_amount * 100.0) if limit_amount > 0 else 0.0, 2)

    return {
        "used": round(used, 2),
        "available": round(available, 2),
        "limit_amount": round(limit_amount, 2),
        "pct": pct,
        "colour_band": _colour_band(pct),
        "currency": limit.currency or "USD",
    }


def get_headroom_profile(counterparty_id: int, db) -> list:
    """Return headroom profile per time bucket for a counterparty.

    Matches limits to exposures by counterparty and rolls up hierarchy.

    Returns list of:
        {time_bucket, gross_mtm, net_mtm, limit_amount, available, pct}
    """
    from database.models import Exposure, CreditLimit

    # Gather all exposures for this counterparty, grouped by time_bucket
    exposures = (
        db.query(Exposure)
        .filter(Exposure.counterparty_id == counterparty_id)
        .all()
    )

    # Aggregate by time_bucket
    bucket_map: dict = {}
    for exp in exposures:
        bucket = exp.time_bucket or "Unknown"
        if bucket not in bucket_map:
            bucket_map[bucket] = {"gross_mtm": 0.0, "net_mtm": 0.0}
        bucket_map[bucket]["gross_mtm"] += float(exp.gross_mtm or 0.0)
        bucket_map[bucket]["net_mtm"] += float(exp.net_mtm or 0.0)

    # Get total limit for this counterparty (sum of active MAR limits)
    limits = (
        db.query(CreditLimit)
        .filter(
            CreditLimit.counterparty_id == counterparty_id,
            CreditLimit.status == "Open",
        )
        .all()
    )
    total_limit = sum(float(lim.limit_amount or 0.0) for lim in limits)
    total_used = sum(float(lim.used_amount or 0.0) for lim in limits)

    # Build result — one row per bucket
    bucket_order = ["<1M", "1-3M", "3-6M", "6M-1Y", ">1Y", "Unknown"]
    result = []
    for bucket in bucket_order:
        if bucket not in bucket_map:
            continue
        gross = round(bucket_map[bucket]["gross_mtm"], 2)
        net = round(bucket_map[bucket]["net_mtm"], 2)
        available = round(max(total_limit - total_used, 0.0), 2)
        pct = round((total_used / total_limit * 100.0) if total_limit > 0 else 0.0, 2)
        result.append({
            "time_bucket": bucket,
            "gross_mtm": gross,
            "net_mtm": net,
            "limit_amount": round(total_limit, 2),
            "available": available,
            "pct": pct,
        })

    # Add any buckets not in the ordered list
    for bucket, vals in bucket_map.items():
        if bucket not in bucket_order:
            gross = round(vals["gross_mtm"], 2)
            net = round(vals["net_mtm"], 2)
            available = round(max(total_limit - total_used, 0.0), 2)
            pct = round((total_used / total_limit * 100.0) if total_limit > 0 else 0.0, 2)
            result.append({
                "time_bucket": bucket,
                "gross_mtm": gross,
                "net_mtm": net,
                "limit_amount": round(total_limit, 2),
                "available": available,
                "pct": pct,
            })

    return result


def roll_up_hierarchy(limit_id: int, db) -> float:
    """Recursively sum used_amount of all children into the parent limit.

    Returns the total used for this limit including all descendant limits.
    """
    from database.models import CreditLimit

    limit = db.query(CreditLimit).filter(CreditLimit.id == limit_id).first()
    if limit is None:
        return 0.0

    total = float(limit.used_amount or 0.0)

    # Recurse into children
    children = (
        db.query(CreditLimit)
        .filter(CreditLimit.parent_limit_id == limit_id)
        .all()
    )
    for child in children:
        total += roll_up_hierarchy(child.id, db)

    return round(total, 2)


def update_limit_used_amount(limit_id: int, db) -> float:
    """Recompute used_amount from exposures for the counterparty+scope of this limit.

    Updates the credit_limits row in place. Returns new used_amount.
    """
    from database.models import CreditLimit, Exposure

    limit = db.query(CreditLimit).filter(CreditLimit.id == limit_id).first()
    if limit is None:
        return 0.0

    # Sum total_net_exposure across all buckets for this counterparty
    exposures = (
        db.query(Exposure)
        .filter(Exposure.counterparty_id == limit.counterparty_id)
        .all()
    )

    # If the limit is scoped to an internal_entity, restrict accordingly
    if limit.internal_entity:
        exposures = [e for e in exposures if e.internal_entity == limit.internal_entity]

    new_used = sum(float(e.total_net_exposure or 0.0) for e in exposures)
    new_used = round(new_used, 2)

    limit.used_amount = new_used
    db.flush()

    log.info("update_limit_used_amount: limit_id=%d new_used=%.2f", limit_id, new_used)
    return new_used


def check_delegation(
    limit_amount: float, tenor_days: int, seniority_level: str, db
) -> dict:
    """Check whether the user's seniority level permits setting this limit.

    Reads thresholds from AppConfig table using keys:
        delegation_max_<seniority_level>_amount
        delegation_max_<seniority_level>_tenor

    Returns:
        {allowed: bool, reason: str, max_allowed: float, max_tenor: int}
    """
    from calculators.delegation import evaluate_delegation

    return evaluate_delegation(
        limit_amount=limit_amount,
        tenor_days=tenor_days,
        seniority_level=seniority_level,
        db=db,
    )
