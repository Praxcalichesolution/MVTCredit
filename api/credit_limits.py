"""
api/credit_limits.py — Credit limit management endpoints.
MVT Credit System — Phase 2.
"""
import logging
import os
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database.db import get_db
from api.auth import get_current_user, get_current_credit_officer
from api.audit import write_audit_log
from api.dashboard import (
    _get_cached_payload,
    _load_persistent_json_cache,
    _set_cached_payload,
    _store_persistent_json_cache,
)
from calculators.limit_utilisation import get_utilisation
from calculators.delegation import evaluate_delegation

log = logging.getLogger(__name__)
router = APIRouter()
_LIMIT_SNAPSHOT_CACHE = {"expires_at": None, "payload": None}

LIMIT_SNAPSHOT_CACHE_KEY = "cache.limits.snapshot.v1"
LIMIT_SNAPSHOT_TTL_SECONDS = int(os.getenv("LIMIT_SNAPSHOT_TTL_SECONDS", "900"))


# ── Helpers ───────────────────────────────────────────────────────────────────

def _limit_to_dict(lim, util: dict = None) -> dict:
    """Serialise a CreditLimit ORM row to a plain dict."""
    return {
        "id": lim.id,
        "counterparty_id": lim.counterparty_id,
        "counterparty_name": lim.counterparty.legal_name if getattr(lim, "counterparty", None) else None,
        "parent_limit_id": lim.parent_limit_id,
        "internal_entity": lim.internal_entity,
        "portfolio": lim.portfolio,
        "product": lim.product,
        "product_group": lim.product_group,
        "country": lim.country,
        "limit_type": lim.limit_type,
        "limit_kind": lim.limit_kind,
        "status": lim.status,
        "currency": lim.currency,
        "limit_amount": float(lim.limit_amount or 0),
        "used_amount": float(lim.used_amount or 0),
        "max_tenor_buy_days": lim.max_tenor_buy_days,
        "max_tenor_sell_days": lim.max_tenor_sell_days,
        "max_maturity_date": str(lim.max_maturity_date) if lim.max_maturity_date else None,
        "delivery_volume_limit": lim.delivery_volume_limit,
        "delivery_volume_used": float(lim.delivery_volume_used or 0),
        "credit_officer_id": lim.credit_officer_id,
        "approved_by_user_id": lim.approved_by_user_id,
        "approved_at": str(lim.approved_at) if lim.approved_at else None,
        "valid_from": str(lim.valid_from) if lim.valid_from else None,
        "valid_to": str(lim.valid_to) if lim.valid_to else None,
        "ratchet_active": bool(lim.ratchet_active),
        "has_covenants": bool(lim.has_covenants),
        "ai_recommendation": lim.ai_recommendation,
        "created_at": str(lim.created_at) if lim.created_at else None,
        "updated_at": str(lim.updated_at) if lim.updated_at else None,
        "utilisation": util or {},
    }


def _utilisation_from_amounts(limit_amount: float, used_amount: float, currency: str | None) -> dict:
    limit_amount = float(limit_amount or 0.0)
    used_amount = float(used_amount or 0.0)
    available = max(limit_amount - used_amount, 0.0)
    pct = round((used_amount / limit_amount * 100.0) if limit_amount > 0 else 0.0, 2)
    colour_band = "safe"
    if pct > 100.0:
        colour_band = "exceeded"
    elif pct > 90.0:
        colour_band = "breach"
    elif pct >= 75.0:
        colour_band = "warn"

    return {
        "used": round(used_amount, 2),
        "available": round(available, 2),
        "limit_amount": round(limit_amount, 2),
        "pct": pct,
        "colour_band": colour_band,
        "currency": currency or "USD",
    }


def _reservation_to_dict(res) -> dict:
    return {
        "id": res.id,
        "limit_id": res.limit_id,
        "reservation_ref": res.reservation_ref,
        "amount": float(res.amount or 0),
        "reserved_by_user_id": res.reserved_by_user_id,
        "expires_at": str(res.expires_at) if res.expires_at else None,
        "deal_ref": res.deal_ref,
        "status": res.status,
        "created_at": str(res.created_at) if res.created_at else None,
    }


def _reallocation_to_dict(r) -> dict:
    return {
        "id": r.id,
        "from_limit_id": r.from_limit_id,
        "to_limit_id": r.to_limit_id,
        "reallocation_type": r.reallocation_type,
        "amount": float(r.amount or 0),
        "start_date": str(r.start_date) if r.start_date else None,
        "end_date": str(r.end_date) if r.end_date else None,
        "created_by_user_id": r.created_by_user_id,
        "notes": r.notes,
        "created_at": str(r.created_at) if r.created_at else None,
    }


def _tenor_from_limit(lim) -> int:
    """Derive maximum tenor days from limit for delegation check."""
    t = lim.max_tenor_buy_days or lim.max_tenor_sell_days or 0
    if lim.valid_from and lim.valid_to:
        delta = (lim.valid_to - lim.valid_from).days
        t = max(t, delta)
    return t


def invalidate_limit_snapshot_cache() -> None:
    _LIMIT_SNAPSHOT_CACHE["payload"] = None
    _LIMIT_SNAPSHOT_CACHE["expires_at"] = None


def _refresh_organization_tree_snapshot_best_effort(db: Session) -> None:
    try:
        from api.exposures import refresh_organization_tree_snapshot_best_effort

        refresh_organization_tree_snapshot_best_effort(db)
    except Exception as exc:
        log.warning("organization tree snapshot refresh skipped: %s", exc)


def _serialise_limit_row(row) -> dict:
    limit_amount = float(row.limit_amount or 0.0)
    used_amount = float(row.used_amount or 0.0)
    return {
        "id": row.id,
        "counterparty_id": row.counterparty_id,
        "counterparty_name": row.counterparty_name,
        "parent_limit_id": row.parent_limit_id,
        "internal_entity": row.internal_entity,
        "portfolio": row.portfolio,
        "product": row.product,
        "product_group": row.product_group,
        "country": row.country,
        "limit_type": row.limit_type,
        "limit_kind": row.limit_kind,
        "status": row.status,
        "currency": row.currency,
        "limit_amount": limit_amount,
        "used_amount": used_amount,
        "max_tenor_buy_days": row.max_tenor_buy_days,
        "max_tenor_sell_days": row.max_tenor_sell_days,
        "max_maturity_date": str(row.max_maturity_date) if row.max_maturity_date else None,
        "delivery_volume_limit": row.delivery_volume_limit,
        "delivery_volume_used": float(row.delivery_volume_used or 0),
        "credit_officer_id": row.credit_officer_id,
        "approved_by_user_id": row.approved_by_user_id,
        "approved_at": str(row.approved_at) if row.approved_at else None,
        "valid_from": str(row.valid_from) if row.valid_from else None,
        "valid_to": str(row.valid_to) if row.valid_to else None,
        "ratchet_active": bool(row.ratchet_active),
        "has_covenants": bool(row.has_covenants),
        "ai_recommendation": row.ai_recommendation,
        "created_at": str(row.created_at) if row.created_at else None,
        "updated_at": str(row.updated_at) if row.updated_at else None,
        "utilisation": _utilisation_from_amounts(limit_amount, used_amount, row.currency),
    }


def refresh_limit_snapshot(db: Session) -> dict:
    from database.models import Counterparty, CreditLimit, LimitReallocation, LimitReservation

    limit_rows = (
        db.query(
            CreditLimit.id.label("id"),
            CreditLimit.counterparty_id.label("counterparty_id"),
            Counterparty.legal_name.label("counterparty_name"),
            CreditLimit.parent_limit_id.label("parent_limit_id"),
            CreditLimit.internal_entity.label("internal_entity"),
            CreditLimit.portfolio.label("portfolio"),
            CreditLimit.product.label("product"),
            CreditLimit.product_group.label("product_group"),
            CreditLimit.country.label("country"),
            CreditLimit.limit_type.label("limit_type"),
            CreditLimit.limit_kind.label("limit_kind"),
            CreditLimit.status.label("status"),
            CreditLimit.currency.label("currency"),
            CreditLimit.limit_amount.label("limit_amount"),
            CreditLimit.used_amount.label("used_amount"),
            CreditLimit.max_tenor_buy_days.label("max_tenor_buy_days"),
            CreditLimit.max_tenor_sell_days.label("max_tenor_sell_days"),
            CreditLimit.max_maturity_date.label("max_maturity_date"),
            CreditLimit.delivery_volume_limit.label("delivery_volume_limit"),
            CreditLimit.delivery_volume_used.label("delivery_volume_used"),
            CreditLimit.credit_officer_id.label("credit_officer_id"),
            CreditLimit.approved_by_user_id.label("approved_by_user_id"),
            CreditLimit.approved_at.label("approved_at"),
            CreditLimit.valid_from.label("valid_from"),
            CreditLimit.valid_to.label("valid_to"),
            CreditLimit.ratchet_active.label("ratchet_active"),
            CreditLimit.has_covenants.label("has_covenants"),
            CreditLimit.ai_recommendation.label("ai_recommendation"),
            CreditLimit.created_at.label("created_at"),
            CreditLimit.updated_at.label("updated_at"),
        )
        .outerjoin(Counterparty, CreditLimit.counterparty_id == Counterparty.id)
        .order_by(CreditLimit.created_at.desc(), CreditLimit.id.desc())
        .all()
    )

    limits = [_serialise_limit_row(row) for row in limit_rows]
    limits_by_id = {str(limit["id"]): limit for limit in limits}

    children_map: dict[int, list[dict]] = {}
    for limit in limits:
        parent_limit_id = limit.get("parent_limit_id")
        if parent_limit_id is None:
            continue
        children_map.setdefault(int(parent_limit_id), []).append(
            {
                "id": limit["id"],
                "limit_amount": float(limit.get("limit_amount") or 0.0),
                "status": limit.get("status"),
            }
        )
    for child_list in children_map.values():
        child_list.sort(key=lambda row: row["id"])

    reservation_rows = (
        db.query(LimitReservation)
        .filter(LimitReservation.status == "Active")
        .order_by(LimitReservation.created_at.desc(), LimitReservation.id.desc())
        .all()
    )
    reservations_map: dict[int, list[dict]] = {}
    for reservation in reservation_rows:
        reservations_map.setdefault(int(reservation.limit_id), []).append(_reservation_to_dict(reservation))

    reallocation_rows = (
        db.query(LimitReallocation)
        .order_by(LimitReallocation.created_at.desc(), LimitReallocation.id.desc())
        .all()
    )
    reallocations_from_map: dict[int, list[dict]] = {}
    reallocations_to_map: dict[int, list[dict]] = {}
    for reallocation in reallocation_rows:
        item = _reallocation_to_dict(reallocation)
        reallocations_from_map.setdefault(int(reallocation.from_limit_id), []).append(item)
        reallocations_to_map.setdefault(int(reallocation.to_limit_id), []).append(item)

    detail_meta = {}
    for limit in limits:
        parent = limits_by_id.get(str(limit.get("parent_limit_id")))
        detail_meta[str(limit["id"])] = {
            "parent": (
                {
                    "id": parent["id"],
                    "limit_amount": float(parent.get("limit_amount") or 0.0),
                    "status": parent.get("status"),
                }
                if parent else None
            ),
            "children": children_map.get(limit["id"], []),
            "reservations": reservations_map.get(limit["id"], []),
            "reallocations_from": reallocations_from_map.get(limit["id"], []),
            "reallocations_to": reallocations_to_map.get(limit["id"], []),
        }

    payload = {
        "generated_at": datetime.utcnow().isoformat(),
        "limits": limits,
        "limits_by_id": limits_by_id,
        "detail_meta": detail_meta,
    }
    _store_persistent_json_cache(
        db,
        LIMIT_SNAPSHOT_CACHE_KEY,
        payload,
        "Pre-aggregated credit limit list and detail snapshot",
    )
    db.commit()
    _set_cached_payload(_LIMIT_SNAPSHOT_CACHE, payload, 60)
    return payload


def refresh_limit_snapshot_best_effort(db: Session) -> None:
    try:
        refresh_limit_snapshot(db)
    except Exception as exc:
        db.rollback()
        log.warning("limit snapshot refresh failed: %s", exc)


def _get_limit_snapshot(db: Session) -> dict:
    cached_payload = _get_cached_payload(_LIMIT_SNAPSHOT_CACHE)
    if cached_payload is not None:
        return cached_payload

    persistent_payload = _load_persistent_json_cache(
        db,
        LIMIT_SNAPSHOT_CACHE_KEY,
        LIMIT_SNAPSHOT_TTL_SECONDS,
    )
    if persistent_payload is not None:
        return _set_cached_payload(_LIMIT_SNAPSHOT_CACHE, persistent_payload, 60)

    return refresh_limit_snapshot(db)


def _get_limit_detail_from_snapshot(snapshot: dict, limit_id: int) -> Optional[dict]:
    base = (snapshot.get("limits_by_id") or {}).get(str(limit_id))
    if base is None:
        return None

    detail = dict(base)
    detail.update((snapshot.get("detail_meta") or {}).get(str(limit_id), {}))
    detail.setdefault("parent", None)
    detail.setdefault("children", [])
    detail.setdefault("reservations", [])
    detail.setdefault("reallocations_from", [])
    detail.setdefault("reallocations_to", [])
    return detail


# ── Aggregated / grouped queries ──────────────────────────────────────────────

@router.get("/by-counterparty/{counterparty_id}")
async def limits_by_counterparty(
    counterparty_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """All limits for a counterparty, grouped by limit_type."""
    snapshot = _get_limit_snapshot(db)
    limits = sorted(
        [
            limit for limit in (snapshot.get("limits") or [])
            if int(limit.get("counterparty_id") or 0) == int(counterparty_id)
        ],
        key=lambda row: ((row.get("limit_type") or "Unknown"), (row.get("status") or "")),
    )
    grouped: dict = {}
    for lim in limits:
        lt = lim.get("limit_type") or "Unknown"
        grouped.setdefault(lt, []).append(lim)
    return {"counterparty_id": counterparty_id, "by_type": grouped, "total": len(limits)}


@router.get("/by-country/{country}")
async def limits_by_country(
    country: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """All limits for counterparties in a given country."""
    from database.models import CreditLimit, Counterparty
    limits = (
        db.query(CreditLimit)
        .join(Counterparty, CreditLimit.counterparty_id == Counterparty.id)
        .filter(Counterparty.country_domicile == country)
        .all()
    )
    return {
        "country": country,
        "limits": [_limit_to_dict(l, _utilisation_from_amounts(l.limit_amount, l.used_amount, l.currency)) for l in limits],
        "total": len(limits),
    }


@router.get("/by-industry/{industry}")
async def limits_by_industry(
    industry: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """All limits for counterparties in a given industry."""
    from database.models import CreditLimit, Counterparty
    limits = (
        db.query(CreditLimit)
        .join(Counterparty, CreditLimit.counterparty_id == Counterparty.id)
        .filter(Counterparty.industry == industry)
        .all()
    )
    return {
        "industry": industry,
        "limits": [_limit_to_dict(l, _utilisation_from_amounts(l.limit_amount, l.used_amount, l.currency)) for l in limits],
        "total": len(limits),
    }


@router.get("/by-tenor")
async def limits_by_tenor(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Limits grouped by tenor bucket (<90d, 90-365d, 1-3Y, >3Y)."""
    from database.models import CreditLimit
    limits = db.query(CreditLimit).filter(CreditLimit.status == "Open").all()

    buckets: dict = {"<90d": [], "90-365d": [], "1-3Y": [], ">3Y": [], "no_tenor": []}
    for lim in limits:
        t = _tenor_from_limit(lim)
        if t == 0:
            buckets["no_tenor"].append(_limit_to_dict(lim))
        elif t < 90:
            buckets["<90d"].append(_limit_to_dict(lim))
        elif t <= 365:
            buckets["90-365d"].append(_limit_to_dict(lim))
        elif t <= 1095:
            buckets["1-3Y"].append(_limit_to_dict(lim))
        else:
            buckets[">3Y"].append(_limit_to_dict(lim))

    return {"by_tenor": buckets, "total": len(limits)}


@router.get("/expiring")
async def expiring_limits(
    days: int = Query(default=30, le=365),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Limits expiring within the given number of days (default 30)."""
    from database.models import CreditLimit
    cutoff = datetime.utcnow() + timedelta(days=days)
    limits = (
        db.query(CreditLimit)
        .filter(
            CreditLimit.status == "Open",
            CreditLimit.valid_to != None,
            CreditLimit.valid_to <= cutoff,
        )
        .order_by(CreditLimit.valid_to)
        .all()
    )
    return {
        "expiring_within_days": days,
        "limits": [_limit_to_dict(l, _utilisation_from_amounts(l.limit_amount, l.used_amount, l.currency)) for l in limits],
        "total": len(limits),
    }


# ── Reservation endpoints ─────────────────────────────────────────────────────

@router.delete("/reservations/{res_id}", status_code=status.HTTP_200_OK)
async def cancel_reservation(
    res_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Cancel (soft-delete) a limit reservation."""
    from database.models import LimitReservation
    res = db.query(LimitReservation).filter(LimitReservation.id == res_id).first()
    if res is None:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if res.status != "Active":
        raise HTTPException(status_code=400, detail=f"Reservation is already {res.status}")
    res.status = "Cancelled"
    db.commit()
    invalidate_limit_snapshot_cache()
    refresh_limit_snapshot_best_effort(db)
    return {"id": res_id, "status": "Cancelled"}


# ── List / Create ─────────────────────────────────────────────────────────────

@router.get("/")
async def list_limits(
    counterparty_id: Optional[int] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    limit_type: Optional[str] = None,
    limit_kind: Optional[str] = None,
    currency: Optional[str] = None,
    limit: int = Query(default=100, le=500),
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """List credit limits with optional filters. Returns live utilisation."""
    snapshot = _get_limit_snapshot(db)
    filtered_limits = list(snapshot.get("limits") or [])

    if counterparty_id is not None:
        filtered_limits = [row for row in filtered_limits if int(row.get("counterparty_id") or 0) == int(counterparty_id)]
    if status_filter:
        filtered_limits = [row for row in filtered_limits if row.get("status") == status_filter]
    if limit_type:
        filtered_limits = [row for row in filtered_limits if row.get("limit_type") == limit_type]
    if limit_kind:
        filtered_limits = [row for row in filtered_limits if row.get("limit_kind") == limit_kind]
    if currency:
        filtered_limits = [row for row in filtered_limits if row.get("currency") == currency]

    total = len(filtered_limits)
    limits_rows = filtered_limits[offset: offset + limit]
    return {"limits": limits_rows, "total": total, "limit": limit, "offset": offset}


@router.post("/refresh-cache")
async def refresh_limits_cache(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    try:
        payload = refresh_limit_snapshot(db)
    except Exception as exc:
        log.error("refresh_limits_cache error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
    return {
        "ok": True,
        "limits": len(payload.get("limits") or []),
    }


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_limit(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Create a credit limit. Runs delegation check. Writes audit log."""
    from database.models import CreditLimit

    # Delegation check
    seniority = current_user.get("seniority_level", "analyst")
    tenor = int(body.get("max_tenor_buy_days") or body.get("max_tenor_sell_days") or 0)
    amount = float(body.get("limit_amount", 0))
    delegation = evaluate_delegation(
        amount,
        tenor,
        seniority,
        db,
        counterparty_id=body.get("counterparty_id"),
        limit_type=body.get("limit_type", "MAR"),
    )
    if not delegation["allowed"]:
        raise HTTPException(status_code=403, detail=delegation["reason"])

    lim = CreditLimit(
        counterparty_id=body["counterparty_id"],
        parent_limit_id=body.get("parent_limit_id"),
        internal_entity=body.get("internal_entity"),
        portfolio=body.get("portfolio"),
        product=body.get("product"),
        product_group=body.get("product_group"),
        country=body.get("country"),
        limit_type=body.get("limit_type", "MAR"),
        limit_kind=body.get("limit_kind", "Hard"),
        status=body.get("status", "Open"),
        currency=body.get("currency", "USD"),
        limit_amount=amount,
        used_amount=0.0,
        max_tenor_buy_days=body.get("max_tenor_buy_days"),
        max_tenor_sell_days=body.get("max_tenor_sell_days"),
        delivery_volume_limit=body.get("delivery_volume_limit"),
        credit_officer_id=current_user["id"],
        ratchet_active=body.get("ratchet_active", False),
        has_covenants=body.get("has_covenants", False),
    )
    if body.get("valid_from"):
        lim.valid_from = datetime.fromisoformat(str(body["valid_from"]))
    if body.get("valid_to"):
        lim.valid_to = datetime.fromisoformat(str(body["valid_to"]))
    if body.get("max_maturity_date"):
        lim.max_maturity_date = datetime.fromisoformat(str(body["max_maturity_date"]))

    db.add(lim)
    db.flush()

    write_audit_log(
        db=db,
        table_name="credit_limits",
        record_id=lim.id,
        action="Create",
        changed_by_user_id=current_user["id"],
        old_values=None,
        new_values=body,
    )

    db.commit()
    db.refresh(lim)
    invalidate_limit_snapshot_cache()
    refresh_limit_snapshot_best_effort(db)
    _refresh_organization_tree_snapshot_best_effort(db)
    util = _utilisation_from_amounts(lim.limit_amount, lim.used_amount, lim.currency)
    return _limit_to_dict(lim, util)


@router.post("/bulk-upsert")
async def bulk_upsert_limits(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Bulk create/update limits from JSON rows."""
    from database.models import CreditLimit

    rows = body.get("rows") or []
    dry_run = bool(body.get("dry_run", False))
    errors = []
    valid_rows = []
    seniority = current_user.get("seniority_level", "analyst")

    for idx, row in enumerate(rows, start=1):
        if not row.get("counterparty_id"):
            errors.append({"row": idx, "message": "counterparty_id is required"})
            continue
        if row.get("limit_amount") in (None, ""):
            errors.append({"row": idx, "message": "limit_amount is required"})
            continue
        delegation = evaluate_delegation(
            float(row.get("limit_amount", 0)),
            int(row.get("max_tenor_buy_days") or row.get("max_tenor_sell_days") or 0),
            seniority,
            db,
            counterparty_id=row.get("counterparty_id"),
            limit_type=row.get("limit_type", "MAR"),
        )
        if not delegation["allowed"]:
            errors.append({"row": idx, "message": delegation["reason"]})
            continue
        valid_rows.append(row)

    if dry_run or errors:
        return {"dry_run": True, "valid_rows": len(valid_rows), "errors": errors}

    created = 0
    updated = 0
    for row in valid_rows:
        lim = db.query(CreditLimit).filter(CreditLimit.id == int(row["id"])).first() if row.get("id") else None
        if lim:
            for field in (
                "counterparty_id", "parent_limit_id", "internal_entity", "portfolio",
                "product", "product_group", "country", "limit_type", "limit_kind",
                "status", "currency", "limit_amount", "max_tenor_buy_days",
                "max_tenor_sell_days", "delivery_volume_limit", "ratchet_active",
                "has_covenants",
            ):
                if field in row:
                    setattr(lim, field, row[field])
            updated += 1
        else:
            db.add(CreditLimit(
                counterparty_id=int(row["counterparty_id"]),
                parent_limit_id=row.get("parent_limit_id"),
                internal_entity=row.get("internal_entity"),
                portfolio=row.get("portfolio"),
                product=row.get("product"),
                product_group=row.get("product_group"),
                country=row.get("country"),
                limit_type=row.get("limit_type", "MAR"),
                limit_kind=row.get("limit_kind", "Hard"),
                status=row.get("status", "Open"),
                currency=row.get("currency", "USD"),
                limit_amount=float(row.get("limit_amount", 0)),
                used_amount=float(row.get("used_amount", 0) or 0),
                max_tenor_buy_days=row.get("max_tenor_buy_days"),
                max_tenor_sell_days=row.get("max_tenor_sell_days"),
                delivery_volume_limit=row.get("delivery_volume_limit"),
                credit_officer_id=current_user["id"],
                ratchet_active=bool(row.get("ratchet_active", False)),
                has_covenants=bool(row.get("has_covenants", False)),
            ))
            created += 1

    db.commit()
    invalidate_limit_snapshot_cache()
    refresh_limit_snapshot_best_effort(db)
    _refresh_organization_tree_snapshot_best_effort(db)
    return {"created": created, "updated": updated, "errors": []}


# ── Detail / Update ───────────────────────────────────────────────────────────

@router.get("/{limit_id}")
async def get_limit(
    limit_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Limit detail with parent, children, reservations, reallocations, utilisation."""
    snapshot = _get_limit_snapshot(db)
    data = _get_limit_detail_from_snapshot(snapshot, limit_id)
    if data is None:
        raise HTTPException(status_code=404, detail="Credit limit not found")
    return data


@router.put("/{limit_id}")
async def update_limit(
    limit_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Update a credit limit. Runs delegation check on new values. Writes audit log."""
    from database.models import CreditLimit

    lim = db.query(CreditLimit).filter(CreditLimit.id == limit_id).first()
    if lim is None:
        raise HTTPException(status_code=404, detail="Credit limit not found")

    # Delegation check on new amount/tenor if provided
    if "limit_amount" in body or "max_tenor_buy_days" in body:
        seniority = current_user.get("seniority_level", "analyst")
        new_amount = float(body.get("limit_amount", lim.limit_amount or 0))
        new_tenor = int(body.get("max_tenor_buy_days", lim.max_tenor_buy_days or 0))
        delegation = evaluate_delegation(
            new_amount,
            new_tenor,
            seniority,
            db,
            counterparty_id=lim.counterparty_id,
            limit_type=body.get("limit_type", lim.limit_type),
        )
        if not delegation["allowed"]:
            raise HTTPException(status_code=403, detail=delegation["reason"])

    updatable = [
        "internal_entity", "portfolio", "product", "product_group", "country",
        "limit_type", "limit_kind", "status", "currency", "limit_amount",
        "max_tenor_buy_days", "max_tenor_sell_days", "delivery_volume_limit",
        "ratchet_active", "has_covenants", "ai_recommendation",
    ]
    old_values = {k: getattr(lim, k, None) for k in updatable if k in body}

    for k in updatable:
        if k in body:
            setattr(lim, k, body[k])

    for date_col in ("valid_from", "valid_to", "max_maturity_date"):
        if date_col in body and body[date_col]:
            setattr(lim, date_col, datetime.fromisoformat(str(body[date_col])))

    write_audit_log(
        db=db,
        table_name="credit_limits",
        record_id=limit_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values=old_values,
        new_values={k: body[k] for k in updatable if k in body},
    )

    db.commit()
    db.refresh(lim)
    invalidate_limit_snapshot_cache()
    refresh_limit_snapshot_best_effort(db)
    _refresh_organization_tree_snapshot_best_effort(db)
    util = _utilisation_from_amounts(lim.limit_amount, lim.used_amount, lim.currency)
    return _limit_to_dict(lim, util)


# ── Reallocate / Reserve ──────────────────────────────────────────────────────

@router.post("/{limit_id}/reallocate", status_code=status.HTTP_201_CREATED)
async def reallocate_limit(
    limit_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Reallocate an amount from this limit to another limit.

    Body: {to_limit_id, amount, reallocation_type, start_date?, end_date?, notes?}
    """
    from database.models import CreditLimit, LimitReallocation

    lim = db.query(CreditLimit).filter(CreditLimit.id == limit_id).first()
    if lim is None:
        raise HTTPException(status_code=404, detail="Source limit not found")
    if lim.status != "Open":
        raise HTTPException(status_code=400, detail="Source limit must be open for reallocation")

    to_id = body.get("to_limit_id")
    to_lim = db.query(CreditLimit).filter(CreditLimit.id == to_id).first()
    if to_lim is None:
        raise HTTPException(status_code=404, detail="Destination limit not found")
    if to_lim.status != "Open":
        raise HTTPException(status_code=400, detail="Destination limit must be open for reallocation")
    if int(to_id) == int(limit_id):
        raise HTTPException(status_code=400, detail="Destination limit must be different from source limit")
    if (to_lim.currency or "USD") != (lim.currency or "USD"):
        raise HTTPException(status_code=400, detail="Reallocation requires matching currencies")

    amount = float(body.get("amount", 0))
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Reallocation amount must be greater than zero")
    util = _utilisation_from_amounts(lim.limit_amount, lim.used_amount, lim.currency)
    if amount > util["available"]:
        raise HTTPException(
            status_code=400,
            detail=f"Reallocation amount {amount} exceeds available {util['available']}",
        )
    if body.get("start_date") and body.get("end_date"):
        start_date = datetime.fromisoformat(str(body["start_date"]))
        end_date = datetime.fromisoformat(str(body["end_date"]))
        if end_date < start_date:
            raise HTTPException(status_code=400, detail="Reallocation end date cannot be before start date")
    else:
        start_date = datetime.fromisoformat(str(body["start_date"])) if body.get("start_date") else None
        end_date = datetime.fromisoformat(str(body["end_date"])) if body.get("end_date") else None

    realloc = LimitReallocation(
        from_limit_id=limit_id,
        to_limit_id=to_id,
        reallocation_type=body.get("reallocation_type", "Temporary"),
        amount=amount,
        created_by_user_id=current_user["id"],
        notes=body.get("notes"),
    )
    realloc.start_date = start_date
    realloc.end_date = end_date

    db.add(realloc)
    db.commit()
    db.refresh(realloc)
    invalidate_limit_snapshot_cache()
    refresh_limit_snapshot_best_effort(db)
    return _reallocation_to_dict(realloc)


@router.post("/{limit_id}/reserve", status_code=status.HTTP_201_CREATED)
async def reserve_limit(
    limit_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Create a limit reservation.

    Body: {amount, deal_ref?, expires_in_minutes?}
    Default expiry: 30 minutes.
    """
    from database.models import CreditLimit, LimitReservation
    import uuid

    lim = db.query(CreditLimit).filter(CreditLimit.id == limit_id).first()
    if lim is None:
        raise HTTPException(status_code=404, detail="Credit limit not found")
    if lim.status != "Open":
        raise HTTPException(status_code=400, detail="Only open limits can be reserved")

    amount = float(body.get("amount", 0))
    if amount <= 0:
        raise HTTPException(status_code=400, detail="Reservation amount must be greater than zero")
    util = _utilisation_from_amounts(lim.limit_amount, lim.used_amount, lim.currency)
    if amount > util["available"]:
        raise HTTPException(
            status_code=400,
            detail=f"Reservation amount {amount} exceeds available {util['available']}",
        )

    expires_in = int(body.get("expires_in_minutes", 30))
    expires_at = datetime.utcnow() + timedelta(minutes=expires_in)

    res = LimitReservation(
        limit_id=limit_id,
        reservation_ref=str(uuid.uuid4())[:8].upper(),
        amount=amount,
        reserved_by_user_id=current_user["id"],
        expires_at=expires_at,
        deal_ref=body.get("deal_ref"),
        status="Active",
    )
    db.add(res)
    db.commit()
    db.refresh(res)
    invalidate_limit_snapshot_cache()
    refresh_limit_snapshot_best_effort(db)
    return _reservation_to_dict(res)
