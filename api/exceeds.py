"""
api/exceeds.py — Breach / Excess lifecycle management endpoints.
MVT Credit System — Phase 4.

Endpoints:
  GET  /                   List all breaches (filterable by status, counterparty_id, excess_type)
  GET  /stats              Aggregate stats
  GET  /open-count         Lightweight count for topbar polling
  GET  /{id}               Full detail
  POST /{id}/acknowledge   Set status=Acknowledged
  POST /{id}/approve       Set status=Approved (credit_officer or admin only)
  POST /{id}/reject        Set status=Rejected
  POST /{id}/escalate      Set status=Escalated, optionally reassign
  POST /{id}/assign        Assign to a user
"""
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from database.db import get_db
from api.auth import get_current_user
from api.audit import write_audit_log

log = logging.getLogger(__name__)
router = APIRouter()


# ── Serialisers ───────────────────────────────────────────────────────────────

def _excess_to_dict(exc, include_full: bool = False, include_related: bool = True) -> dict:
    d = {
        "id": exc.id,
        "limit_id": exc.limit_id,
        "counterparty_id": exc.counterparty_id,
        "excess_type": exc.excess_type,
        "trade_ref": exc.trade_ref,
        "trader_id": exc.trader_id,
        "excess_amount": float(exc.excess_amount or 0.0),
        "excess_at_datetime": str(exc.excess_at_datetime) if exc.excess_at_datetime else None,
        "status": exc.status,
        "assigned_to_user_id": exc.assigned_to_user_id,
        "notification_sent": bool(exc.notification_sent),
        "resolved_at": str(exc.resolved_at) if exc.resolved_at else None,
        "notes": exc.notes,
    }
    if include_full:
        d["ai_triage_note"] = exc.ai_triage_note

    # Enrich with related names if loaded
    if include_related and exc.counterparty:
        d["counterparty_name"] = exc.counterparty.legal_name
        d["counterparty_status"] = exc.counterparty.status
    else:
        d["counterparty_name"] = None
        d["counterparty_status"] = None

    if include_related and exc.limit:
        d["limit_type"] = exc.limit.limit_type
        d["limit_kind"] = exc.limit.limit_kind
        d["limit_amount"] = float(exc.limit.limit_amount or 0.0)
        d["limit_status"] = exc.limit.status
    else:
        d["limit_type"] = None
        d["limit_kind"] = None
        d["limit_amount"] = None
        d["limit_status"] = None

    if exc.assigned_to:
        d["assigned_to_name"] = exc.assigned_to.full_name
    else:
        d["assigned_to_name"] = None

    if include_related and exc.trader:
        d["trader_name"] = exc.trader.full_name
    else:
        d["trader_name"] = None

    return d


def _get_excess_or_404(excess_id: int, db: Session):
    from database.models import Excess
    from sqlalchemy.orm import joinedload

    exc = (
        db.query(Excess)
        .options(
            joinedload(Excess.counterparty),
            joinedload(Excess.limit),
            joinedload(Excess.assigned_to),
            joinedload(Excess.trader),
        )
        .filter(Excess.id == excess_id)
        .first()
    )
    if not exc:
        raise HTTPException(status_code=404, detail=f"Excess #{excess_id} not found.")
    return exc


# ── GET / — list all breaches ─────────────────────────────────────────────────

@router.get("/", summary="List all breaches")
async def list_exceeds(
    status_filter: Optional[str] = Query(None, alias="status"),
    counterparty_id: Optional[int] = Query(None),
    excess_type: Optional[str] = Query(None),
    include_total: bool = Query(True),
    limit: int = Query(100, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import Excess
    from sqlalchemy.orm import joinedload

    q = db.query(Excess)
    if include_total:
        q = q.options(
            joinedload(Excess.counterparty),
            joinedload(Excess.limit),
            joinedload(Excess.assigned_to),
            joinedload(Excess.trader),
        )
    else:
        q = q.options(joinedload(Excess.assigned_to))

    if status_filter:
        q = q.filter(Excess.status == status_filter)
    if counterparty_id:
        q = q.filter(Excess.counterparty_id == counterparty_id)
    if excess_type:
        q = q.filter(Excess.excess_type == excess_type)

    total = q.count() if include_total else None
    rows = q.order_by(Excess.excess_at_datetime.desc()).offset(offset).limit(limit).all()

    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": [_excess_to_dict(r, include_related=include_total) for r in rows],
    }


# ── GET /stats ────────────────────────────────────────────────────────────────

@router.get("/stats", summary="Breach aggregate statistics")
async def get_stats(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import Excess
    from sqlalchemy import case

    rows = db.query(Excess).all()

    status_counts: dict = {}
    type_counts: dict = {}
    resolution_hours: list = []
    open_datetimes: list = []

    now = datetime.utcnow()

    for r in rows:
        s = r.status or "Open"
        status_counts[s] = status_counts.get(s, 0) + 1

        t = r.excess_type or "Unknown"
        type_counts[t] = type_counts.get(t, 0) + 1

        if r.resolved_at and r.excess_at_datetime:
            delta = (r.resolved_at - r.excess_at_datetime).total_seconds() / 3600.0
            resolution_hours.append(delta)

        if r.status == "Open" and r.excess_at_datetime:
            age_h = (now - r.excess_at_datetime).total_seconds() / 3600.0
            open_datetimes.append(age_h)

    avg_resolution = round(sum(resolution_hours) / len(resolution_hours), 1) if resolution_hours else 0.0
    oldest_open = round(max(open_datetimes), 1) if open_datetimes else 0.0

    return {
        "open": status_counts.get("Open", 0),
        "acknowledged": status_counts.get("Acknowledged", 0),
        "approved": status_counts.get("Approved", 0),
        "rejected": status_counts.get("Rejected", 0),
        "escalated": status_counts.get("Escalated", 0),
        "by_type": type_counts,
        "avg_resolution_hours": avg_resolution,
        "oldest_open_hours": oldest_open,
    }


# ── GET /open-count ───────────────────────────────────────────────────────────

@router.get("/open-count", summary="Open breach count for topbar polling")
async def open_count(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import Excess

    count = db.query(Excess).filter(Excess.status == "Open").count()
    return {"count": count}


# ── GET /{id} — full detail ───────────────────────────────────────────────────

@router.get("/{excess_id}", summary="Full breach detail")
async def get_excess(
    excess_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    exc = _get_excess_or_404(excess_id, db)
    return _excess_to_dict(exc, include_full=True)


# ── POST /{id}/acknowledge ────────────────────────────────────────────────────

@router.post("/{excess_id}/acknowledge", summary="Acknowledge a breach")
async def acknowledge_excess(
    excess_id: int,
    body: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    exc = _get_excess_or_404(excess_id, db)

    if exc.status not in ("Open",):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot acknowledge a breach with status '{exc.status}'.",
        )

    old_status = exc.status
    note = body.get("notes", "")
    user_note = f"[Acknowledged by {current_user['full_name']} at {datetime.utcnow().isoformat()}]"
    if note:
        user_note += f" {note}"

    exc.status = "Acknowledged"
    exc.notes = (exc.notes or "") + "\n" + user_note if exc.notes else user_note

    db.commit()

    write_audit_log(
        db,
        table_name="excesses",
        record_id=excess_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values={"status": old_status},
        new_values={"status": "Acknowledged"},
    )

    log.info("Excess #%d acknowledged by user #%d", excess_id, current_user["id"])
    return {"id": excess_id, "status": "Acknowledged", "message": "Breach acknowledged."}


# ── POST /{id}/approve ────────────────────────────────────────────────────────

@router.post("/{excess_id}/approve", summary="Approve a breach (credit officer or admin only)")
async def approve_excess(
    excess_id: int,
    body: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    if current_user.get("role") not in ("credit_officer", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only credit officers or admins can approve breaches.",
        )

    exc = _get_excess_or_404(excess_id, db)

    if exc.status not in ("Open", "Acknowledged", "Escalated"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot approve a breach with status '{exc.status}'.",
        )

    old_status = exc.status
    note = body.get("notes", "")
    user_note = f"[Approved by {current_user['full_name']} at {datetime.utcnow().isoformat()}]"
    if note:
        user_note += f" {note}"

    exc.status = "Approved"
    exc.resolved_at = datetime.utcnow()
    exc.notes = (exc.notes or "") + "\n" + user_note if exc.notes else user_note

    db.commit()

    write_audit_log(
        db,
        table_name="excesses",
        record_id=excess_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values={"status": old_status},
        new_values={"status": "Approved"},
    )

    log.info("Excess #%d approved by user #%d", excess_id, current_user["id"])
    return {"id": excess_id, "status": "Approved", "message": "Breach approved."}


# ── POST /{id}/reject ─────────────────────────────────────────────────────────

@router.post("/{excess_id}/reject", summary="Reject a breach")
async def reject_excess(
    excess_id: int,
    body: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    exc = _get_excess_or_404(excess_id, db)

    if exc.status in ("Approved", "Rejected"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot reject a breach with status '{exc.status}'.",
        )

    old_status = exc.status
    note = body.get("notes", "")
    user_note = f"[Rejected by {current_user['full_name']} at {datetime.utcnow().isoformat()}]"
    if note:
        user_note += f" {note}"

    exc.status = "Rejected"
    exc.resolved_at = datetime.utcnow()
    exc.notes = (exc.notes or "") + "\n" + user_note if exc.notes else user_note

    db.commit()

    write_audit_log(
        db,
        table_name="excesses",
        record_id=excess_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values={"status": old_status},
        new_values={"status": "Rejected"},
    )

    log.info("Excess #%d rejected by user #%d", excess_id, current_user["id"])
    return {"id": excess_id, "status": "Rejected", "message": "Breach rejected."}


# ── POST /{id}/escalate ───────────────────────────────────────────────────────

@router.post("/{excess_id}/escalate", summary="Escalate a breach")
async def escalate_excess(
    excess_id: int,
    body: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    exc = _get_excess_or_404(excess_id, db)

    if exc.status in ("Approved", "Rejected"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot escalate a breach with status '{exc.status}'.",
        )

    old_values = {"status": exc.status, "assigned_to_user_id": exc.assigned_to_user_id}

    note = body.get("notes", "")
    escalate_to = body.get("escalate_to_user_id")

    user_note = f"[Escalated by {current_user['full_name']} at {datetime.utcnow().isoformat()}]"
    if note:
        user_note += f" {note}"
    if escalate_to:
        user_note += f" Escalated to user #{escalate_to}."

    exc.status = "Escalated"
    exc.notes = (exc.notes or "") + "\n" + user_note if exc.notes else user_note

    if escalate_to:
        exc.assigned_to_user_id = int(escalate_to)

    db.commit()

    new_values = {"status": "Escalated", "assigned_to_user_id": exc.assigned_to_user_id}
    write_audit_log(
        db,
        table_name="excesses",
        record_id=excess_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values=old_values,
        new_values=new_values,
    )

    log.info("Excess #%d escalated by user #%d", excess_id, current_user["id"])
    return {"id": excess_id, "status": "Escalated", "message": "Breach escalated."}


# ── POST /{id}/assign ─────────────────────────────────────────────────────────

@router.post("/{excess_id}/assign", summary="Assign breach to a user")
async def assign_excess(
    excess_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    user_id = body.get("user_id")
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required.")

    exc = _get_excess_or_404(excess_id, db)

    old_assigned = exc.assigned_to_user_id
    exc.assigned_to_user_id = int(user_id)

    db.commit()

    write_audit_log(
        db,
        table_name="excesses",
        record_id=excess_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values={"assigned_to_user_id": old_assigned},
        new_values={"assigned_to_user_id": int(user_id)},
    )

    log.info("Excess #%d assigned to user #%d by user #%d", excess_id, user_id, current_user["id"])
    return {"id": excess_id, "assigned_to_user_id": int(user_id), "message": "Assigned."}
