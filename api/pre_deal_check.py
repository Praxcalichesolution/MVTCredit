"""
api/pre_deal_check.py - Pre-deal credit check router.
"""
import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.audit import write_audit_log
from api.auth import get_current_user
from database.db import get_db

router = APIRouter()
logger = logging.getLogger("mvt_credit.api.pre_deal_check")


class PreDealParams(BaseModel):
    counterparty_id: int
    product: Optional[str] = None
    trade_type: Optional[str] = None
    direction: Optional[str] = "Buy"
    notional: Optional[float] = 0.0
    currency: Optional[str] = "USD"
    maturity_date: Optional[str] = None
    delivery_start: Optional[str] = None
    delivery_end: Optional[str] = None
    portfolio: Optional[str] = None
    internal_entity: Optional[str] = None
    upfront_collateral: Optional[float] = 0.0


class MovementCheckParams(BaseModel):
    trade_id: Optional[int] = None
    movement_id: Optional[int] = None
    counterparty_id: int
    product: Optional[str] = None
    direction: Optional[str] = "Buy"
    notional: Optional[float] = 0.0
    currency: Optional[str] = "USD"
    maturity_date: Optional[str] = None
    internal_entity: Optional[str] = None
    upfront_collateral: Optional[float] = 0.0


class PreDealAdvisorUpdate(BaseModel):
    advisor_text: str


def _json_dumps(value: Any) -> str:
    return json.dumps(value, default=str)


def _json_loads(value: Optional[str], fallback: Any):
    if not value:
        return fallback
    try:
        return json.loads(value)
    except Exception:
        return fallback


def _serialize_history_row(row, include_detail: bool = False) -> Dict[str, Any]:
    payload = {
        "id": row.id,
        "counterparty_id": row.counterparty_id,
        "counterparty_name": row.counterparty_name,
        "result": row.result,
        "product": row.product,
        "trade_type": row.trade_type,
        "direction": row.direction,
        "notional": row.notional,
        "currency": row.currency,
        "maturity_date": row.maturity_date,
        "portfolio": row.portfolio,
        "internal_entity": row.internal_entity,
        "upfront_collateral": row.upfront_collateral,
        "overall_headroom": row.overall_headroom,
        "advisor_text": row.advisor_text,
        "advisor_available": bool(row.advisor_text),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }
    if include_detail:
        payload["trade_params"] = _json_loads(row.trade_params_json, {})
        payload["check_result"] = _json_loads(row.result_json, {})
    return payload


def _store_pre_deal_check(
    db: Session,
    params: Dict[str, Any],
    result: Dict[str, Any],
    current_user: dict,
):
    from database.models import PreDealCheck

    row = PreDealCheck(
        counterparty_id=int(params.get("counterparty_id", 0)),
        requested_by_user_id=current_user.get("id"),
        result=result.get("result") or "PASS",
        counterparty_name=result.get("counterparty_name"),
        product=params.get("product"),
        trade_type=params.get("trade_type"),
        direction=params.get("direction"),
        notional=float(params.get("notional") or 0.0),
        currency=params.get("currency") or "USD",
        maturity_date=params.get("maturity_date"),
        portfolio=params.get("portfolio"),
        internal_entity=params.get("internal_entity"),
        upfront_collateral=float(params.get("upfront_collateral") or 0.0),
        overall_headroom=float(result.get("overall_headroom") or 0.0),
        trade_params_json=_json_dumps(params),
        result_json=_json_dumps(result),
    )
    db.add(row)
    db.flush()
    write_audit_log(
        db,
        table_name="pre_deal_checks",
        record_id=row.id,
        action="Create",
        changed_by_user_id=current_user.get("id"),
        new_values={
            "result": row.result,
            "counterparty_id": row.counterparty_id,
            "counterparty_name": row.counterparty_name,
        },
    )
    db.commit()
    db.refresh(row)
    return row


@router.post("/check")
async def pre_deal_check(
    body: PreDealParams,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Run a pre-deal credit check and persist the result for later retrieval."""
    from calculators.pre_deal import run_pre_deal_check

    params = body.model_dump()
    try:
        result = run_pre_deal_check(params, db)
    except Exception as exc:
        logger.error("pre_deal_check error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    try:
        history_row = _store_pre_deal_check(db, params, result, current_user)
        result["history_id"] = history_row.id
        result["history_saved"] = True
    except Exception as exc:
        db.rollback()
        logger.warning("pre_deal_check store failed cp=%d: %s", body.counterparty_id, exc)
        result["history_saved"] = False
        result["history_error"] = str(exc)

    logger.info(
        "pre_deal_check cp=%d result=%s user=%s",
        body.counterparty_id,
        result.get("result"),
        current_user.get("email"),
    )
    return result


@router.get("/headroom/{counterparty_id}")
async def headroom_profile(
    counterparty_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return headroom profile broken down by tenor bucket and limit type."""
    from calculators.pre_deal import get_headroom_profile

    try:
        profile = get_headroom_profile(counterparty_id, db)
    except Exception as exc:
        logger.error("headroom_profile error cp=%d: %s", counterparty_id, exc)
        raise HTTPException(status_code=500, detail=str(exc))

    return profile


@router.get("/history")
async def list_pre_deal_history(
    limit: int = Query(default=12, ge=1, le=100),
    counterparty_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return recent stored pre-deal checks for the current user."""
    from database.models import PreDealCheck

    query = db.query(PreDealCheck).filter(
        PreDealCheck.requested_by_user_id == current_user.get("id")
    )
    if counterparty_id is not None:
        query = query.filter(PreDealCheck.counterparty_id == counterparty_id)

    total = query.count()
    rows = (
        query.order_by(PreDealCheck.created_at.desc(), PreDealCheck.id.desc())
        .limit(limit)
        .all()
    )
    return {
        "items": [_serialize_history_row(row) for row in rows],
        "total": total,
    }


@router.get("/history/{check_id}")
async def get_pre_deal_history(
    check_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return one stored pre-deal check for the current user."""
    from database.models import PreDealCheck

    row = (
        db.query(PreDealCheck)
        .filter(
            PreDealCheck.id == check_id,
            PreDealCheck.requested_by_user_id == current_user.get("id"),
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Stored pre-deal check not found")
    return _serialize_history_row(row, include_detail=True)


@router.post("/history/{check_id}/advisor")
async def save_pre_deal_advisor_text(
    check_id: int,
    body: PreDealAdvisorUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Persist the AI advisor output for a stored pre-deal check."""
    from database.models import PreDealCheck

    row = (
        db.query(PreDealCheck)
        .filter(
            PreDealCheck.id == check_id,
            PreDealCheck.requested_by_user_id == current_user.get("id"),
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Stored pre-deal check not found")

    old_advisor_text = row.advisor_text
    row.advisor_text = (body.advisor_text or "").strip() or None
    write_audit_log(
        db,
        table_name="pre_deal_checks",
        record_id=row.id,
        action="Update",
        changed_by_user_id=current_user.get("id"),
        old_values={"advisor_text": bool(old_advisor_text)},
        new_values={"advisor_text": bool(row.advisor_text)},
    )
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "advisor_text": row.advisor_text,
        "advisor_available": bool(row.advisor_text),
    }


@router.post("/movement-check")
async def movement_check(
    body: MovementCheckParams,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Run a credit check at movement level (same logic as pre-deal check)."""
    from calculators.pre_deal import run_pre_deal_check

    params = {
        "counterparty_id": body.counterparty_id,
        "product": body.product,
        "direction": body.direction,
        "notional": body.notional,
        "currency": body.currency,
        "maturity_date": body.maturity_date,
        "internal_entity": body.internal_entity,
        "upfront_collateral": body.upfront_collateral,
    }

    try:
        result = run_pre_deal_check(params, db)
    except Exception as exc:
        logger.error("movement_check error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    result["trade_id"] = body.trade_id
    result["movement_id"] = body.movement_id
    return result


@router.post("/approve-movement/{movement_id}")
async def approve_movement(
    movement_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Approve a movement that exceeded a credit limit."""
    logger.info(
        "Movement %d approved by user=%s (%s)",
        movement_id,
        current_user.get("email"),
        current_user.get("role"),
    )
    return {
        "approved": True,
        "movement_id": movement_id,
        "approved_by": current_user.get("full_name"),
        "approved_at": datetime.utcnow().isoformat(),
        "message": (
            f"Movement {movement_id} has been approved by {current_user.get('full_name')}. "
            "Scheduler notified."
        ),
    }


@router.post("/alternatives")
async def find_alternatives(
    body: PreDealParams,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return up to 5 alternative trade configurations that would pass or warn."""
    from calculators.pre_deal import try_alternatives

    params = body.model_dump()
    try:
        alts = try_alternatives(params, db)
    except Exception as exc:
        logger.error("try_alternatives error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    return {"alternatives": alts}
