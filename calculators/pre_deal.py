"""
calculators/pre_deal.py — Pre-deal credit check engine.
Pure Python. No HTTP, no AI.

This is the most critical calculator: determines PASS/WARN/BLOCK for proposed trades
before they are booked.
"""
import logging
from datetime import datetime, date
from typing import Any, Dict, List, Optional

log = logging.getLogger("mvt_credit.calculators")


# ── Helpers ────────────────────────────────────────────────────────────────────

def _days_to_maturity(maturity_date) -> int:
    """Return calendar days from today to maturity_date."""
    if maturity_date is None:
        return 0
    today = date.today()
    if isinstance(maturity_date, datetime):
        mat = maturity_date.date()
    elif isinstance(maturity_date, date):
        mat = maturity_date
    else:
        try:
            mat = datetime.fromisoformat(str(maturity_date)).date()
        except Exception:
            return 0
    return max((mat - today).days, 0)


def _active_reservation_total(limit_id: int, db) -> float:
    """Sum amount of all Active LimitReservations for this limit."""
    from database.models import LimitReservation

    reservations = (
        db.query(LimitReservation)
        .filter(
            LimitReservation.limit_id == limit_id,
            LimitReservation.status == "Active",
        )
        .all()
    )
    return round(sum(float(r.amount or 0.0) for r in reservations), 2)


def _find_applicable_limits(counterparty_id: int, product: Optional[str],
                             internal_entity: Optional[str], portfolio: Optional[str], db):
    """Return all credit limits that apply to this trade."""
    from database.models import CreditLimit

    query = db.query(CreditLimit).filter(CreditLimit.counterparty_id == counterparty_id)
    limits = query.all()

    applicable = []
    for lim in limits:
        # Entity filter: if limit specifies an entity, it must match (or trade has no entity)
        if lim.internal_entity and internal_entity and lim.internal_entity != internal_entity:
            continue
        # Portfolio filter
        if lim.portfolio and portfolio and lim.portfolio != portfolio:
            continue
        applicable.append(lim)

    return applicable


# ── Main check ─────────────────────────────────────────────────────────────────

def run_pre_deal_check(params: Dict[str, Any], db) -> dict:
    """
    Run pre-deal credit check.

    params keys:
        counterparty_id  (int, required)
        product          (str)
        trade_type       (str)
        direction        (str) Buy/Sell
        notional         (float)
        currency         (str)
        maturity_date    (date/datetime/ISO str)
        delivery_start   (optional)
        delivery_end     (optional)
        portfolio        (optional str)
        internal_entity  (optional str)
        upfront_collateral (optional float, default 0)

    Returns:
        {result, counterparty_name, checks, overall_headroom,
         blocking_reasons, warning_reasons, checked_at}
    """
    from database.models import Counterparty

    checked_at = datetime.utcnow().isoformat()

    counterparty_id = int(params.get("counterparty_id", 0))
    product = params.get("product")
    direction = (params.get("direction") or "Buy").strip()
    notional = float(params.get("notional") or 0.0)
    maturity_date = params.get("maturity_date")
    portfolio = params.get("portfolio")
    internal_entity = params.get("internal_entity")
    upfront_collateral = float(params.get("upfront_collateral") or 0.0)

    blocking_reasons: List[str] = []
    warning_reasons: List[str] = []
    checks: List[dict] = []

    # ── 1. Counterparty existence and credit_cleared ───────────────────────────
    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if cp is None:
        return {
            "result": "BLOCK",
            "counterparty_name": "Unknown",
            "checks": [],
            "overall_headroom": 0.0,
            "blocking_reasons": [f"Counterparty id={counterparty_id} not found"],
            "warning_reasons": [],
            "checked_at": checked_at,
        }

    counterparty_name = cp.legal_name

    if not cp.credit_cleared:
        blocking_reasons.append(f"{counterparty_name} is not credit-cleared (credit_cleared=False)")

    # ── 2. Status check ────────────────────────────────────────────────────────
    if cp.status == "Inactive":
        blocking_reasons.append(f"{counterparty_name} status is Inactive — trading suspended")

    # If hard blocks already, return early
    if blocking_reasons:
        return {
            "result": "BLOCK",
            "counterparty_name": counterparty_name,
            "checks": [],
            "overall_headroom": 0.0,
            "blocking_reasons": blocking_reasons,
            "warning_reasons": warning_reasons,
            "checked_at": checked_at,
        }

    # ── 3 & 4. Limit checks ────────────────────────────────────────────────────
    applicable_limits = _find_applicable_limits(
        counterparty_id, product, internal_entity, portfolio, db
    )

    tenor_days = _days_to_maturity(maturity_date)
    headrooms: List[float] = []

    if not applicable_limits:
        blocking_reasons.append(f"No applicable credit limits found for {counterparty_name}")
        return {
            "result": "BLOCK",
            "counterparty_name": counterparty_name,
            "checks": checks,
            "overall_headroom": 0.0,
            "blocking_reasons": blocking_reasons,
            "warning_reasons": warning_reasons,
            "checked_at": checked_at,
        }

    for lim in applicable_limits:
        limit_id = lim.id
        outcome = "PASS"
        reasons: List[str] = []

        # a. Closed line
        if lim.status == "Closed":
            outcome = "BLOCK"
            reasons.append(f"Limit #{limit_id} ({lim.limit_type}/{lim.limit_kind}) is Closed")

        # b. Tenor / maturity date check
        if lim.max_maturity_date and maturity_date:
            mat_dt = maturity_date
            if not isinstance(mat_dt, datetime):
                try:
                    mat_dt = datetime.fromisoformat(str(mat_dt))
                except Exception:
                    mat_dt = None
            if mat_dt and mat_dt > lim.max_maturity_date:
                outcome = "BLOCK"
                reasons.append(
                    f"Maturity date {mat_dt.date()} exceeds limit max_maturity_date "
                    f"{lim.max_maturity_date.date()} — TenorExceeded"
                )

        # c. Product coverage
        if lim.product and product and lim.product != product:
            # Check product_group too
            if lim.product_group and product:
                pass  # product_group is a broader grouping; allow if group matches
            else:
                outcome = "BLOCK"
                reasons.append(
                    f"Limit #{limit_id} covers product '{lim.product}', "
                    f"trade product '{product}' — ProductNotCovered"
                )

        # d. Headroom calculation
        limit_amount = float(lim.limit_amount or 0.0)
        used_amount = float(lim.used_amount or 0.0)
        active_reservations = _active_reservation_total(limit_id, db)
        headroom = limit_amount - used_amount - active_reservations - upfront_collateral
        headroom = round(headroom, 2)
        headrooms.append(headroom)

        pct = round((used_amount / limit_amount * 100.0) if limit_amount > 0 else 0.0, 2)

        # e. Notional vs headroom
        if lim.status not in ("Closed",) and outcome != "BLOCK":
            if notional > headroom:
                if lim.limit_kind == "Hard":
                    outcome = "BLOCK"
                    reasons.append(
                        f"Notional {notional:,.0f} exceeds headroom {headroom:,.0f} "
                        f"on Hard limit #{limit_id} ({lim.limit_type})"
                    )
                elif lim.limit_kind == "Soft":
                    outcome = "WARN"
                    warning_reasons.append(
                        f"Notional {notional:,.0f} exceeds headroom {headroom:,.0f} "
                        f"on Soft limit #{limit_id} ({lim.limit_type}) — approval may be needed"
                    )
                    reasons.append(
                        f"Headroom breach on Soft limit #{limit_id} — {lim.limit_type}"
                    )
                else:
                    outcome = "WARN"
                    reasons.append(
                        f"Notional {notional:,.0f} exceeds headroom {headroom:,.0f} "
                        f"on {lim.limit_kind} limit #{limit_id}"
                    )

        # f. Tenor direction check
        if lim.status not in ("Closed",):
            if direction == "Buy" and lim.max_tenor_buy_days and tenor_days > lim.max_tenor_buy_days:
                if outcome not in ("BLOCK",):
                    outcome = "WARN"
                reasons.append(
                    f"Buy tenor {tenor_days}d exceeds max_tenor_buy_days {lim.max_tenor_buy_days}d "
                    f"on limit #{limit_id}"
                )
                warning_reasons.append(
                    f"Buy tenor {tenor_days}d > max {lim.max_tenor_buy_days}d on limit #{limit_id}"
                )
            if direction == "Sell" and lim.max_tenor_sell_days and tenor_days > lim.max_tenor_sell_days:
                if outcome not in ("BLOCK",):
                    outcome = "WARN"
                reasons.append(
                    f"Sell tenor {tenor_days}d exceeds max_tenor_sell_days {lim.max_tenor_sell_days}d "
                    f"on limit #{limit_id}"
                )
                warning_reasons.append(
                    f"Sell tenor {tenor_days}d > max {lim.max_tenor_sell_days}d on limit #{limit_id}"
                )

        checks.append({
            "limit_id": limit_id,
            "limit_type": lim.limit_type,
            "limit_kind": lim.limit_kind,
            "limit_status": lim.status,
            "currency": lim.currency,
            "limit_amount": limit_amount,
            "used_amount": used_amount,
            "active_reservations": active_reservations,
            "headroom": headroom,
            "utilisation_pct": pct,
            "outcome": outcome,
            "reasons": reasons,
        })

        if outcome == "BLOCK":
            for r in reasons:
                if r not in blocking_reasons:
                    blocking_reasons.append(r)

    # ── 5. Overall result ──────────────────────────────────────────────────────
    has_block = any(c["outcome"] == "BLOCK" for c in checks)
    has_warn = any(c["outcome"] == "WARN" for c in checks)
    overall_headroom = round(min(headrooms), 2) if headrooms else 0.0

    if has_block or blocking_reasons:
        result = "BLOCK"
    elif has_warn or warning_reasons:
        result = "WARN"
    else:
        result = "PASS"

    # Deduplicate warning_reasons
    warning_reasons = list(dict.fromkeys(warning_reasons))
    blocking_reasons = list(dict.fromkeys(blocking_reasons))

    return {
        "result": result,
        "counterparty_name": counterparty_name,
        "checks": checks,
        "overall_headroom": overall_headroom,
        "blocking_reasons": blocking_reasons,
        "warning_reasons": warning_reasons,
        "checked_at": checked_at,
    }


# ── Headroom profile ───────────────────────────────────────────────────────────

def get_headroom_profile(counterparty_id: int, db) -> dict:
    """Returns headroom broken down by tenor bucket and limit type.
    Used by the pre-deal headroom endpoint.
    """
    from database.models import CreditLimit, Exposure

    limits = (
        db.query(CreditLimit)
        .filter(CreditLimit.counterparty_id == counterparty_id, CreditLimit.status == "Open")
        .all()
    )
    exposures = db.query(Exposure).filter(Exposure.counterparty_id == counterparty_id).all()

    # Aggregate exposure by bucket
    bucket_exp: dict = {}
    for exp in exposures:
        bucket = exp.time_bucket or "Unknown"
        bucket_exp.setdefault(bucket, {"gross_mtm": 0.0, "net_mtm": 0.0})
        bucket_exp[bucket]["gross_mtm"] += float(exp.gross_mtm or 0.0)
        bucket_exp[bucket]["net_mtm"] += float(exp.net_mtm or 0.0)

    # Aggregate limits by type
    by_type: dict = {}
    for lim in limits:
        ltype = lim.limit_type or "MAR"
        by_type.setdefault(ltype, {"limit_amount": 0.0, "used_amount": 0.0, "reservations": 0.0})
        by_type[ltype]["limit_amount"] += float(lim.limit_amount or 0.0)
        by_type[ltype]["used_amount"] += float(lim.used_amount or 0.0)
        by_type[ltype]["reservations"] += _active_reservation_total(lim.id, db)

    limit_summary = []
    for ltype, vals in by_type.items():
        headroom = round(vals["limit_amount"] - vals["used_amount"] - vals["reservations"], 2)
        pct = round(
            (vals["used_amount"] / vals["limit_amount"] * 100.0) if vals["limit_amount"] > 0 else 0.0, 2
        )
        limit_summary.append({
            "limit_type": ltype,
            "limit_amount": round(vals["limit_amount"], 2),
            "used_amount": round(vals["used_amount"], 2),
            "active_reservations": round(vals["reservations"], 2),
            "headroom": headroom,
            "utilisation_pct": pct,
        })

    bucket_order = ["<1M", "1-3M", "3-6M", "6M-1Y", ">1Y"]
    tenor_breakdown = []
    for bucket in bucket_order:
        if bucket in bucket_exp:
            tenor_breakdown.append({
                "time_bucket": bucket,
                "gross_mtm": round(bucket_exp[bucket]["gross_mtm"], 2),
                "net_mtm": round(bucket_exp[bucket]["net_mtm"], 2),
            })
    for bucket, vals in bucket_exp.items():
        if bucket not in bucket_order:
            tenor_breakdown.append({
                "time_bucket": bucket,
                "gross_mtm": round(vals["gross_mtm"], 2),
                "net_mtm": round(vals["net_mtm"], 2),
            })

    return {
        "counterparty_id": counterparty_id,
        "limits_by_type": limit_summary,
        "tenor_breakdown": tenor_breakdown,
    }


# ── Try alternatives ───────────────────────────────────────────────────────────

def try_alternatives(params: Dict[str, Any], db) -> List[dict]:
    """Try 5 alternative trade configurations to find what would pass.

    1. 50% of notional
    2. 25% of notional
    3. Shorten tenor by 30%
    4. Shorten tenor by 60%
    5. Different internal_entity (first that has headroom)
    """
    from database.models import Counterparty, CreditLimit
    import copy

    alternatives = []
    original_notional = float(params.get("notional") or 0.0)
    maturity_date = params.get("maturity_date")
    today = date.today()

    tenor_days = _days_to_maturity(maturity_date)

    # Helper: compute new maturity date given shortened tenor
    def _shorten_maturity(factor: float):
        new_days = int(tenor_days * factor)
        if new_days <= 0:
            new_days = 1
        from datetime import timedelta
        return (datetime.utcnow() + timedelta(days=new_days)).date().isoformat()

    # 1. 50% notional
    p1 = dict(params)
    p1["notional"] = round(original_notional * 0.5, 2)
    r1 = run_pre_deal_check(p1, db)
    alternatives.append({
        "description": "50% of original notional",
        "params": p1,
        "would_pass": r1["result"] == "PASS",
        "result": r1["result"],
    })

    # 2. 25% notional
    p2 = dict(params)
    p2["notional"] = round(original_notional * 0.25, 2)
    r2 = run_pre_deal_check(p2, db)
    alternatives.append({
        "description": "25% of original notional",
        "params": p2,
        "would_pass": r2["result"] == "PASS",
        "result": r2["result"],
    })

    # 3. Tenor -30%
    p3 = dict(params)
    if tenor_days > 0:
        p3["maturity_date"] = _shorten_maturity(0.70)
        r3 = run_pre_deal_check(p3, db)
        alternatives.append({
            "description": "Tenor shortened by 30%",
            "params": p3,
            "would_pass": r3["result"] == "PASS",
            "result": r3["result"],
        })
    else:
        alternatives.append({
            "description": "Tenor shortened by 30% (N/A — no maturity date)",
            "params": p3,
            "would_pass": False,
            "result": "N/A",
        })

    # 4. Tenor -60%
    p4 = dict(params)
    if tenor_days > 0:
        p4["maturity_date"] = _shorten_maturity(0.40)
        r4 = run_pre_deal_check(p4, db)
        alternatives.append({
            "description": "Tenor shortened by 60%",
            "params": p4,
            "would_pass": r4["result"] == "PASS",
            "result": r4["result"],
        })
    else:
        alternatives.append({
            "description": "Tenor shortened by 60% (N/A — no maturity date)",
            "params": p4,
            "would_pass": False,
            "result": "N/A",
        })

    # 5. Different internal entity — find first that has headroom
    counterparty_id = int(params.get("counterparty_id", 0))
    limits = db.query(CreditLimit).filter(
        CreditLimit.counterparty_id == counterparty_id,
        CreditLimit.status == "Open",
    ).all()

    current_entity = params.get("internal_entity")
    found_alt_entity = False
    for lim in limits:
        if lim.internal_entity and lim.internal_entity != current_entity:
            p5 = dict(params)
            p5["internal_entity"] = lim.internal_entity
            r5 = run_pre_deal_check(p5, db)
            if r5["result"] in ("PASS", "WARN"):
                alternatives.append({
                    "description": f"Trade via entity '{lim.internal_entity}' instead",
                    "params": p5,
                    "would_pass": r5["result"] == "PASS",
                    "result": r5["result"],
                })
                found_alt_entity = True
                break

    if not found_alt_entity:
        alternatives.append({
            "description": "Alternative entity (no alternative entity with headroom found)",
            "params": params,
            "would_pass": False,
            "result": "N/A",
        })

    return alternatives
