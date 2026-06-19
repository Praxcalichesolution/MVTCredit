"""
api/exposures.py — Exposure data endpoints.
"""
import logging
import os
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func

from database.db import get_db
from api.auth import get_current_credit_officer, get_current_user
from api.dashboard import (
    _get_cached_payload,
    _load_persistent_json_cache,
    _set_cached_payload,
    _store_persistent_json_cache,
)

router = APIRouter()
logger = logging.getLogger("mvt_credit.api.exposures")
_ORGANIZATION_TREE_CACHE = {"expires_at": None, "payload": None}

EXPOSURE_ORGANIZATION_TREE_CACHE_KEY = "cache.exposures.organization_tree.v1"
EXPOSURE_ORGANIZATION_TREE_TTL_SECONDS = int(os.getenv("EXPOSURE_ORGANIZATION_TREE_TTL_SECONDS", "900"))


# ── Request models ─────────────────────────────────────────────────────────────

class ExposureUpdate(BaseModel):
    counterparty_id: int
    time_bucket: str
    gross_mtm: float
    net_mtm: float
    settlement_receivable: Optional[float] = 0.0
    settlement_payable: Optional[float] = 0.0
    pfe: Optional[float] = 0.0
    currency: Optional[str] = "USD"
    internal_entity: Optional[str] = None
    source: Optional[str] = "ETRM"


def invalidate_organization_tree_cache() -> None:
    _ORGANIZATION_TREE_CACHE["payload"] = None
    _ORGANIZATION_TREE_CACHE["expires_at"] = None


def refresh_organization_tree_snapshot(db: Session) -> dict:
    from calculators.exposure import get_organization_exposure_forest

    organizations = get_organization_exposure_forest(db)
    payload = {
        "organizations": organizations,
        "count": len(organizations),
    }
    _store_persistent_json_cache(
        db,
        EXPOSURE_ORGANIZATION_TREE_CACHE_KEY,
        payload,
        "Pre-aggregated organization exposure tree snapshot",
    )
    db.commit()
    _set_cached_payload(_ORGANIZATION_TREE_CACHE, payload, 60)
    return payload


def refresh_organization_tree_snapshot_best_effort(db: Session) -> None:
    try:
        refresh_organization_tree_snapshot(db)
    except Exception as exc:
        db.rollback()
        logger.warning("organization tree snapshot refresh failed: %s", exc)


def get_cached_organization_tree_snapshot(db: Session) -> dict:
    cached_payload = _get_cached_payload(_ORGANIZATION_TREE_CACHE)
    if cached_payload is not None:
        return cached_payload

    persistent_payload = _load_persistent_json_cache(
        db,
        EXPOSURE_ORGANIZATION_TREE_CACHE_KEY,
        EXPOSURE_ORGANIZATION_TREE_TTL_SECONDS,
    )
    if persistent_payload is not None:
        return _set_cached_payload(_ORGANIZATION_TREE_CACHE, persistent_payload, 60)

    return refresh_organization_tree_snapshot(db)


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.get("/")
async def get_all_exposures(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """All counterparties exposure summary sorted by net exposure descending."""
    from calculators.exposure import calc_total_exposure_summary

    try:
        summary = calc_total_exposure_summary(db)
    except Exception as exc:
        logger.error("get_all_exposures error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    return {"exposures": summary, "count": len(summary)}


@router.get("/by-contract-month")
async def get_exposure_by_contract_month_view(
    counterparty_id: Optional[int] = Query(default=None),
    product: Optional[str] = Query(default=None),
    internal_entity: Optional[str] = Query(default=None),
    month_from: Optional[str] = Query(default=None, description="YYYY-MM or ISO date"),
    month_to: Optional[str] = Query(default=None, description="YYYY-MM or ISO date"),
    include_details: bool = Query(default=True),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Exposure aggregation grouped by inferred product and contract month."""
    from calculators.exposure import get_exposure_by_contract_month

    try:
        return get_exposure_by_contract_month(
            db,
            counterparty_id=counterparty_id,
            product=product,
            internal_entity=internal_entity,
            month_from=month_from,
            month_to=month_to,
            include_details=include_details,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("get_exposure_by_contract_month error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/real-time-overview")
async def real_time_overview(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Real-time exposure overview: totals, top 5, by country, avg utilisation."""
    from calculators.exposure import calc_total_exposure_summary
    from database.models import CreditLimit

    try:
        summary = calc_total_exposure_summary(db)

        total_gross = round(sum(r["total_gross_exposure"] for r in summary), 2)
        total_net = round(sum(r["total_net_exposure"] for r in summary), 2)
        top_5 = summary[:5]

        country_map: dict = {}
        for row in summary:
            country = (row.get("country_risk") or row.get("country_domicile") or row.get("country_ppob") or "Unknown").upper()
            country_map[country] = round(country_map.get(country, 0.0) + float(row.get("total_net_exposure") or 0.0), 2)

        by_country = [{"country": k, "net_exposure": v} for k, v in
                      sorted(country_map.items(), key=lambda x: x[1], reverse=True)]

        # Average utilisation across open limits
        limits = db.query(CreditLimit).filter(CreditLimit.status == "Open").all()
        utils = []
        for lim in limits:
            if lim.limit_amount and lim.limit_amount > 0:
                utils.append(float(lim.used_amount or 0.0) / float(lim.limit_amount) * 100.0)
        avg_utilisation = round(sum(utils) / len(utils), 2) if utils else 0.0

    except Exception as exc:
        logger.error("real_time_overview error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    return {
        "total_gross": total_gross,
        "total_net": total_net,
        "top_5_exposures": top_5,
        "by_country": by_country,
        "avg_utilisation": avg_utilisation,
    }


async def _organization_view_response(
    db: Session,
    current_user: dict,
):
    """Organization/group umbrella exposure view with recursive counterparty drill-down."""
    try:
        return get_cached_organization_tree_snapshot(db)
    except Exception as exc:
        logger.error("organization_view error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/organization-tree")
async def organization_tree_view(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Dedicated organization/group umbrella exposure endpoint with drill-down tree."""
    return await _organization_view_response(db, current_user)


@router.get("/organization-view")
async def organization_view(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Backwards-compatible organization/group umbrella exposure endpoint."""
    return await _organization_view_response(db, current_user)


@router.post("/organization-demo-seed")
async def seed_organization_demo(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Seed synthetic Shell-style umbrella exposure demo data."""
    from database.seed.seed_group_umbrella_demo import seed_group_umbrella_demo

    try:
        result = seed_group_umbrella_demo(db)
    except Exception as exc:
        logger.error("seed_organization_demo error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    return result


@router.get("/country/{country}")
async def get_country_exposure(
    country: str,
    basis: str = Query("risk", enum=["domicile", "risk", "ppob"]),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Country risk exposure.  basis=domicile|risk|ppob"""
    from calculators.exposure import calc_total_exposure_summary

    try:
        summary = calc_total_exposure_summary(db)
        country_upper = country.upper()
        basis_field = {
            "domicile": "country_domicile",
            "ppob": "country_ppob",
            "risk": "country_risk",
        }.get(basis, "country_risk")

        breakdown = [
            {
                "counterparty_id": row["counterparty_id"],
                "legal_name": row["legal_name"],
                "short_name": row.get("short_name"),
                "net_exposure": row["total_net_exposure"],
                "gross_exposure": row["total_gross_exposure"],
                "group_id": row.get("group_id"),
                "parent_id": row.get("parent_id"),
            }
            for row in summary
            if str(row.get(basis_field) or "").upper() == country_upper
        ]
        total = round(sum(float(item["net_exposure"] or 0.0) for item in breakdown), 2)

    except Exception as exc:
        logger.error("get_country_exposure error country=%s: %s", country, exc)
        raise HTTPException(status_code=500, detail=str(exc))

    return {
        "country": country,
        "basis": basis,
        "total_net_exposure": total,
        "counterparties": breakdown,
    }


@router.get("/counterparty/{counterparty_id}")
async def get_counterparty_exposure(
    counterparty_id: int,
    include_limit_headroom: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Full exposure breakdown for a single counterparty: gross, net, by tenor, limit headroom."""
    from database.models import Counterparty, CreditLimit, Exposure

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if not cp:
        raise HTTPException(status_code=404, detail=f"Counterparty {counterparty_id} not found")

    try:
        exposure_totals = (
            db.query(
                func.coalesce(func.sum(Exposure.gross_mtm), 0.0).label("gross_mtm"),
                func.coalesce(func.sum(Exposure.net_mtm), 0.0).label("net_mtm"),
                func.coalesce(func.sum(Exposure.total_gross_exposure), 0.0).label("total_gross_exposure"),
                func.coalesce(func.sum(Exposure.total_net_exposure), 0.0).label("total_net_exposure"),
            )
            .filter(Exposure.counterparty_id == counterparty_id)
            .one()
        )

        open_limit_total = 0.0
        if include_limit_headroom:
            open_limit_total = (
                db.query(func.coalesce(func.sum(CreditLimit.limit_amount), 0.0))
                .filter(
                    CreditLimit.counterparty_id == counterparty_id,
                    CreditLimit.status == "Open",
                )
                .scalar()
                or 0.0
            )

        tenor_rows = (
            db.query(
                Exposure.time_bucket,
                func.coalesce(func.sum(Exposure.gross_mtm), 0.0).label("gross_mtm"),
                func.coalesce(func.sum(Exposure.net_mtm), 0.0).label("net_mtm"),
            )
            .filter(Exposure.counterparty_id == counterparty_id)
            .group_by(Exposure.time_bucket)
            .all()
        )
        bucket_order = ["<1M", "1-3M", "3-6M", "6M-1Y", ">1Y", "Unknown"]
        tenor_map = {
            (row.time_bucket or "Unknown"): {
                "time_bucket": row.time_bucket or "Unknown",
                "gross_mtm": round(float(row.gross_mtm or 0.0), 2),
                "net_mtm": round(float(row.net_mtm or 0.0), 2),
                "limit_amount": round(float(open_limit_total or 0.0), 2) if include_limit_headroom else None,
                "utilisation_pct": round(
                    (float(row.net_mtm or 0.0) / float(open_limit_total) * 100.0)
                    if include_limit_headroom and open_limit_total
                    else 0.0,
                    2,
                ),
            }
            for row in tenor_rows
        }
        tenor_breakdown = [tenor_map[key] for key in bucket_order if key in tenor_map]
        tenor_breakdown.extend(
            value for key, value in tenor_map.items() if key not in bucket_order
        )

        limit_headroom = []
        if include_limit_headroom:
            limits = db.query(CreditLimit).filter(CreditLimit.counterparty_id == counterparty_id).all()
            for lim in limits:
                limit_amount = float(lim.limit_amount or 0.0)
                used = float(lim.used_amount or 0.0)
                headroom = round(limit_amount - used, 2)
                pct = round((used / limit_amount * 100.0) if limit_amount > 0 else 0.0, 2)
                limit_headroom.append({
                    "limit_id": lim.id,
                    "limit_type": lim.limit_type,
                    "limit_kind": lim.limit_kind,
                    "status": lim.status,
                    "currency": lim.currency,
                    "limit_amount": limit_amount,
                    "used_amount": used,
                    "headroom": headroom,
                    "utilisation_pct": pct,
                    "internal_entity": lim.internal_entity,
                    "product_group": lim.product_group,
                })

    except Exception as exc:
        logger.error("get_counterparty_exposure cp=%d: %s", counterparty_id, exc)
        raise HTTPException(status_code=500, detail=str(exc))

    return {
        "counterparty_id": counterparty_id,
        "legal_name": cp.legal_name,
        "short_name": cp.short_name,
        "isda_signed": cp.isda_signed,
        "netting_type": cp.netting_type,
        "gross_exposure": round(float(exposure_totals.gross_mtm or 0.0), 2),
        "net_exposure": round(float(exposure_totals.net_mtm or 0.0), 2),
        "total_gross_exposure": round(float(exposure_totals.total_gross_exposure or 0.0), 2),
        "total_net_exposure": round(float(exposure_totals.total_net_exposure or 0.0), 2),
        "tenor_breakdown": tenor_breakdown,
        "limit_headroom": limit_headroom,
        "limit_headroom_deferred": not include_limit_headroom,
    }


@router.post("/refresh-cache")
async def refresh_exposure_cache(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    try:
        payload = refresh_organization_tree_snapshot(db)
    except Exception as exc:
        logger.error("refresh_exposure_cache error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))
    return {
        "ok": True,
        "organizations": payload.get("count", 0),
    }


@router.post("/update")
async def update_exposures(
    updates: List[ExposureUpdate],
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """ETRM pushes MTM updates. Upserts Exposure rows by counterparty_id + time_bucket."""
    from database.models import Exposure
    from calculators.exposure import sync_group_umbrella_limit_used_amount
    from datetime import datetime as _dt

    created = 0
    updated = 0
    touched_counterparty_ids = set()

    try:
        for upd in updates:
            existing = (
                db.query(Exposure)
                .filter(
                    Exposure.counterparty_id == upd.counterparty_id,
                    Exposure.time_bucket == upd.time_bucket,
                )
                .first()
            )

            gross = float(upd.gross_mtm)
            net = float(upd.net_mtm)
            rcv = float(upd.settlement_receivable or 0.0)
            pay = float(upd.settlement_payable or 0.0)

            if existing:
                existing.gross_mtm = gross
                existing.net_mtm = net
                existing.settlement_receivable = rcv
                existing.settlement_payable = pay
                existing.total_gross_exposure = gross + rcv
                existing.total_net_exposure = net + rcv - pay
                existing.pfe = float(upd.pfe or 0.0)
                existing.currency = upd.currency or "USD"
                existing.as_of_datetime = _dt.utcnow()
                if upd.source:
                    existing.source = upd.source
                if upd.internal_entity:
                    existing.internal_entity = upd.internal_entity
                updated += 1
            else:
                row = Exposure(
                    counterparty_id=upd.counterparty_id,
                    time_bucket=upd.time_bucket,
                    gross_mtm=gross,
                    net_mtm=net,
                    settlement_receivable=rcv,
                    settlement_payable=pay,
                    total_gross_exposure=gross + rcv,
                    total_net_exposure=net + rcv - pay,
                    pfe=float(upd.pfe or 0.0),
                    currency=upd.currency or "USD",
                    internal_entity=upd.internal_entity,
                    source=upd.source or "ETRM",
                    as_of_datetime=_dt.utcnow(),
                )
                db.add(row)
                created += 1
            touched_counterparty_ids.add(upd.counterparty_id)

        for counterparty_id in touched_counterparty_ids:
            sync_group_umbrella_limit_used_amount(counterparty_id, db)

        db.commit()
        refresh_organization_tree_snapshot_best_effort(db)
        logger.info("Exposure update: created=%d updated=%d", created, updated)

    except Exception as exc:
        db.rollback()
        logger.error("update_exposures error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    return {"updated": updated, "created": created}
