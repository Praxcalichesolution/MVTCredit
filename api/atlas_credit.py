"""
Atlas Credit API endpoints.
"""
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.auth import get_current_user
from database.db import get_db
from calculators.atlas_credit import (
    get_atlas_credit_summary,
    get_counterparty_heat,
    get_limit_utilization,
    get_obligation_exposure,
    get_regional_concentration,
)


router = APIRouter()
logger = logging.getLogger("mvt_credit.api.atlas_credit")


def _handle(fn, db: Session) -> dict:
    try:
        return fn(db)
    except Exception as exc:
        logger.exception("Atlas Credit endpoint failed")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/summary")
async def atlas_credit_summary(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return _handle(get_atlas_credit_summary, db)


@router.get("/counterparty-heat")
async def atlas_credit_counterparty_heat(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return _handle(get_counterparty_heat, db)


@router.get("/obligation-exposure")
async def atlas_credit_obligation_exposure(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return _handle(get_obligation_exposure, db)


@router.get("/limit-utilization")
async def atlas_credit_limit_utilization(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return _handle(get_limit_utilization, db)


@router.get("/regional-concentration")
async def atlas_credit_regional_concentration(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return _handle(get_regional_concentration, db)
