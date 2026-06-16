"""
api/credit_ratings.py — Credit rating management endpoints.
MVT Credit System — Phase 2.
"""
import logging
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database.db import get_db
from api.auth import get_current_user, get_current_credit_officer
from api.audit import write_audit_log

log = logging.getLogger(__name__)
router = APIRouter()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _rating_to_dict(r) -> dict:
    return {
        "id": r.id,
        "counterparty_id": r.counterparty_id,
        "rating_type": r.rating_type,
        "agency": r.agency,
        "rating": r.rating,
        "rating_date": str(r.rating_date) if r.rating_date else None,
        "is_current": bool(r.is_current),
        "watch_status": r.watch_status,
        "recovery_rate_pct": r.recovery_rate_pct,
        "rated_by_user_id": r.rated_by_user_id,
        "ai_impact_analysis": r.ai_impact_analysis,
        "created_at": str(r.created_at) if r.created_at else None,
    }


# ── Rating alerts ─────────────────────────────────────────────────────────────

@router.get("/alerts")
async def rating_alerts(
    days: int = Query(default=30, le=365),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """All rating changes in last N days requiring attention.

    Flagged if: watch_status != 'Stable' OR rating changed vs previous entry for same agency.
    """
    from database.models import CreditRating

    cutoff = datetime.utcnow() - timedelta(days=days)
    recent = (
        db.query(CreditRating)
        .filter(CreditRating.created_at >= cutoff)
        .order_by(CreditRating.created_at.desc())
        .all()
    )

    alerts = []
    for r in recent:
        flagged = r.watch_status not in (None, "Stable", "None")

        # Check if rating changed vs the previous entry for same counterparty+agency
        if not flagged:
            previous = (
                db.query(CreditRating)
                .filter(
                    CreditRating.counterparty_id == r.counterparty_id,
                    CreditRating.agency == r.agency,
                    CreditRating.id < r.id,
                )
                .order_by(CreditRating.id.desc())
                .first()
            )
            if previous and previous.rating != r.rating:
                flagged = True

        if flagged:
            d = _rating_to_dict(r)
            d["alert_reason"] = (
                f"Watch status: {r.watch_status}" if r.watch_status not in (None, "Stable", "None")
                else "Rating changed from previous entry"
            )
            alerts.append(d)

    return {"alerts": alerts, "total": len(alerts), "days": days}


# ── Counterparty ratings ──────────────────────────────────────────────────────

@router.get("/counterparty/{counterparty_id}")
async def get_ratings(
    counterparty_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return current ratings and full rating history for a counterparty."""
    from database.models import Counterparty, CreditRating

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    all_ratings = (
        db.query(CreditRating)
        .filter(CreditRating.counterparty_id == counterparty_id)
        .order_by(CreditRating.rating_date.desc())
        .all()
    )

    current = [r for r in all_ratings if r.is_current]
    history = [r for r in all_ratings if not r.is_current]

    return {
        "counterparty_id": counterparty_id,
        "current_ratings": [_rating_to_dict(r) for r in current],
        "history": [_rating_to_dict(r) for r in history],
        "total_history": len(history),
    }


@router.post("/counterparty/{counterparty_id}", status_code=status.HTTP_201_CREATED)
async def add_rating(
    counterparty_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Add a new rating. Sets previous is_current=False for the same agency.
    Writes audit log. Returns the new rating.
    """
    from database.models import Counterparty, CreditRating

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    agency = body.get("agency")

    # Expire previous current ratings for the same agency
    if agency:
        prev_ratings = (
            db.query(CreditRating)
            .filter(
                CreditRating.counterparty_id == counterparty_id,
                CreditRating.agency == agency,
                CreditRating.is_current == True,
            )
            .all()
        )
        for pr in prev_ratings:
            pr.is_current = False

    rating_date_raw = body.get("rating_date")
    if rating_date_raw:
        try:
            rating_date = datetime.fromisoformat(str(rating_date_raw))
        except ValueError:
            rating_date = datetime.utcnow()
    else:
        rating_date = datetime.utcnow()

    new_rating = CreditRating(
        counterparty_id=counterparty_id,
        rating_type=body.get("rating_type", "External"),
        agency=agency,
        rating=body.get("rating"),
        rating_date=rating_date,
        is_current=True,
        watch_status=body.get("watch_status", "Stable"),
        recovery_rate_pct=float(body.get("recovery_rate_pct", 40.0)),
        rated_by_user_id=current_user["id"],
    )
    db.add(new_rating)
    db.flush()

    write_audit_log(
        db=db,
        table_name="credit_ratings",
        record_id=new_rating.id,
        action="Create",
        changed_by_user_id=current_user["id"],
        old_values=None,
        new_values=body,
    )

    db.commit()
    db.refresh(new_rating)
    return _rating_to_dict(new_rating)


@router.post("/bulk-create")
async def bulk_create_ratings(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Bulk create rating rows from JSON data."""
    from database.models import Counterparty, CreditRating

    rows = body.get("rows") or []
    dry_run = bool(body.get("dry_run", False))
    errors = []
    valid_rows = []
    for idx, row in enumerate(rows, start=1):
        cp_id = row.get("counterparty_id")
        if not cp_id or not db.query(Counterparty).filter(Counterparty.id == cp_id).first():
            errors.append({"row": idx, "message": "counterparty_id is invalid"})
            continue
        if not row.get("rating"):
            errors.append({"row": idx, "message": "rating is required"})
            continue
        valid_rows.append(row)

    if dry_run or errors:
        return {"dry_run": True, "valid_rows": len(valid_rows), "errors": errors}

    created = 0
    for row in valid_rows:
        if row.get("agency"):
            prev_ratings = (
                db.query(CreditRating)
                .filter(
                    CreditRating.counterparty_id == row["counterparty_id"],
                    CreditRating.agency == row.get("agency"),
                    CreditRating.is_current == True,
                )
                .all()
            )
            for prev in prev_ratings:
                prev.is_current = False
        db.add(CreditRating(
            counterparty_id=int(row["counterparty_id"]),
            rating_type=row.get("rating_type", "External"),
            agency=row.get("agency"),
            rating=row.get("rating"),
            rating_date=datetime.fromisoformat(str(row.get("rating_date"))) if row.get("rating_date") else datetime.utcnow(),
            is_current=True,
            watch_status=row.get("watch_status", "Stable"),
            recovery_rate_pct=float(row.get("recovery_rate_pct", 40.0)),
            rated_by_user_id=current_user["id"],
        ))
        created += 1
    db.commit()
    return {"created": created, "errors": []}


# ── Scorecard ─────────────────────────────────────────────────────────────────

@router.get("/counterparty/{counterparty_id}/scorecard")
async def get_scorecard(
    counterparty_id: int,
    leverage_ratio: float = Query(default=3.0),
    interest_coverage: float = Query(default=3.0),
    current_ratio: float = Query(default=1.5),
    years_in_business: int = Query(default=10),
    industry: str = Query(default="Unknown"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Compute synthetic rating from scorecard inputs (GET with query params)."""
    from calculators.rating_scorecard import compute_synthetic_rating, propose_limit_from_rating
    from database.models import Counterparty

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    inputs = {
        "leverage_ratio": leverage_ratio,
        "interest_coverage": interest_coverage,
        "current_ratio": current_ratio,
        "years_in_business": years_in_business,
        "industry": industry,
    }
    result = compute_synthetic_rating(inputs, db)
    limit_proposal = propose_limit_from_rating(result["rating"], tenor_days=365, db=db)

    return {
        "counterparty_id": counterparty_id,
        "inputs": inputs,
        "synthetic_rating": result,
        "limit_proposal": limit_proposal,
    }


@router.post("/counterparty/{counterparty_id}/scorecard", status_code=status.HTTP_200_OK)
async def submit_scorecard(
    counterparty_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Submit scorecard inputs and receive synthetic rating.

    Body keys: leverage_ratio, interest_coverage, current_ratio,
               years_in_business, industry, tenor_days (optional)
    """
    from calculators.rating_scorecard import compute_synthetic_rating, propose_limit_from_rating
    from database.models import Counterparty

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    inputs = {
        "leverage_ratio": float(body.get("leverage_ratio", 3.0)),
        "interest_coverage": float(body.get("interest_coverage", 3.0)),
        "current_ratio": float(body.get("current_ratio", 1.5)),
        "years_in_business": int(body.get("years_in_business", 10)),
        "industry": str(body.get("industry", "Unknown")),
    }
    result = compute_synthetic_rating(inputs, db)
    tenor_days = int(body.get("tenor_days", 365))
    limit_proposal = propose_limit_from_rating(result["rating"], tenor_days=tenor_days, db=db)

    return {
        "counterparty_id": counterparty_id,
        "inputs": inputs,
        "synthetic_rating": result,
        "limit_proposal": limit_proposal,
    }


# ── Ratings list ──────────────────────────────────────────────────────────────

@router.get("/")
async def list_ratings(
    is_current: Optional[bool] = Query(default=None),
    agency: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, le=500),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return a paginated list of all credit ratings, optionally filtered."""
    from database.models import CreditRating

    q = db.query(CreditRating)
    if is_current is not None:
        q = q.filter(CreditRating.is_current == is_current)
    if agency:
        q = q.filter(CreditRating.agency == agency)

    total = q.count()
    ratings = q.order_by(CreditRating.rating_date.desc()).offset(skip).limit(limit).all()

    return {
        "ratings": [_rating_to_dict(r) for r in ratings],
        "total": total,
        "skip": skip,
        "limit": limit,
    }
