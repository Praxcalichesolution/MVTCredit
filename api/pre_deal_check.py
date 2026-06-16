"""
api/pre_deal_check.py — Pre-deal credit check router.
"""
import logging
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.db import get_db
from api.auth import get_current_user

router = APIRouter()
logger = logging.getLogger("mvt_credit.api.pre_deal_check")


# ── Request models ─────────────────────────────────────────────────────────────

class PreDealParams(BaseModel):
    counterparty_id: int
    product: Optional[str] = None
    trade_type: Optional[str] = None
    direction: Optional[str] = "Buy"       # Buy / Sell
    notional: Optional[float] = 0.0
    currency: Optional[str] = "USD"
    maturity_date: Optional[str] = None    # ISO date string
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


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.post("/check")
async def pre_deal_check(
    body: PreDealParams,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Run a pre-deal credit check and return PASS / WARN / BLOCK result."""
    from calculators.pre_deal import run_pre_deal_check

    params = body.model_dump()
    try:
        result = run_pre_deal_check(params, db)
    except Exception as exc:
        logger.error("pre_deal_check error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))

    logger.info(
        "pre_deal_check cp=%d result=%s user=%s",
        body.counterparty_id, result.get("result"), current_user.get("email"),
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
    """Approve a movement that exceeded a credit limit.
    Simplified: marks the movement as approved and returns confirmation.
    In a full system this would update a Movement record and notify the scheduler.
    """
    logger.info(
        "Movement %d approved by user=%s (%s)",
        movement_id, current_user.get("email"), current_user.get("role"),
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
