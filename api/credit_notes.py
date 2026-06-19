"""
api/credit_notes.py - Credit note management and approval workflow.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from api.audit import write_audit_log
from api.auth import get_current_user
from calculators.delegation import evaluate_delegation
from database.db import get_db
from database.models import CreditNoteApproval

router = APIRouter()

READ_ROLES = {"credit_officer", "risk", "admin", "executive"}
MANAGE_ROLES = {"credit_officer", "risk", "admin"}
APPROVER_ROLES = {"credit_officer", "risk", "admin"}
SENIORITY_RANK = {
    "analyst": 1,
    "officer": 2,
    "senior": 3,
    "head": 4,
}


def _require_read_role(current_user: dict) -> None:
    if current_user.get("role") not in READ_ROLES:
        raise HTTPException(status_code=403, detail="Credit notes require an approved read role")


def _require_manage_role(current_user: dict) -> None:
    if current_user.get("role") not in MANAGE_ROLES:
        raise HTTPException(status_code=403, detail="Credit notes require credit_officer, risk, or admin role")


def _require_approver_role(current_user: dict) -> None:
    if current_user.get("role") not in APPROVER_ROLES:
        raise HTTPException(status_code=403, detail="Only credit approvers can approve or reject credit notes")


def _seniority_rank(value: Optional[str]) -> int:
    return SENIORITY_RANK.get(str(value or "").lower(), 0)


def _next_seniority(value: Optional[str]) -> str:
    normalized = str(value or "analyst").lower()
    ordered = ["analyst", "officer", "senior", "head"]
    try:
        idx = ordered.index(normalized)
    except ValueError:
        return "officer"
    return ordered[min(idx + 1, len(ordered) - 1)]


def _map_role_to_seniority(role: Optional[str], fallback: str) -> str:
    mapping = {
        "admin": "head",
        "risk": "senior",
        "credit_officer": "officer",
        "head_credit_officer": "head",
        "senior_credit_officer": "senior",
    }
    return mapping.get(str(role or "").lower(), fallback)


def _parse_dt(value):
    if value in (None, ""):
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid datetime value: {value}") from exc


def _serialize_credit_note(note, *, include_full: bool = False) -> dict:
    approvals = sorted(note.approvals or [], key=lambda row: (row.approval_order or 0, row.id or 0))
    approval_items = [
        {
            "id": row.id,
            "approver_user_id": row.approver_user_id,
            "approver_name": row.approver.full_name if getattr(row, "approver", None) else None,
            "decision": row.decision,
            "decision_notes": row.decision_notes,
            "approval_order": row.approval_order,
            "decided_at": str(row.decided_at) if row.decided_at else None,
        }
        for row in approvals
    ]
    approved_count = len([row for row in approval_items if row["decision"] == "Approved"])
    payload = {
        "id": note.id,
        "counterparty_id": note.counterparty_id,
        "counterparty_name": note.counterparty.legal_name if getattr(note, "counterparty", None) else None,
        "linked_limit_id": note.linked_limit_id,
        "linked_excess_id": note.linked_excess_id,
        "note_type": note.note_type,
        "title": note.title,
        "recommendation": note.recommendation,
        "requested_limit_amount": float(note.requested_limit_amount or 0) if note.requested_limit_amount is not None else None,
        "requested_tenor_days": note.requested_tenor_days,
        "currency": note.currency,
        "status": note.status,
        "required_approvals": int(note.required_approvals or 1),
        "approved_count": approved_count,
        "approval_progress": f"{approved_count}/{int(note.required_approvals or 1)}",
        "required_min_seniority": note.required_min_seniority,
        "four_eyes_required": bool(note.four_eyes_required),
        "escalation_target_role": note.escalation_target_role,
        "created_by_user_id": note.created_by_user_id,
        "created_by_name": note.created_by.full_name if getattr(note, "created_by", None) else None,
        "submitted_by_user_id": note.submitted_by_user_id,
        "submitted_by_name": note.submitted_by.full_name if getattr(note, "submitted_by", None) else None,
        "final_decision_by_user_id": note.final_decision_by_user_id,
        "final_decision_by_name": note.final_decision_by.full_name if getattr(note, "final_decision_by", None) else None,
        "submitted_at": str(note.submitted_at) if note.submitted_at else None,
        "final_decision_at": str(note.final_decision_at) if note.final_decision_at else None,
        "expires_at": str(note.expires_at) if note.expires_at else None,
        "created_at": str(note.created_at) if note.created_at else None,
        "updated_at": str(note.updated_at) if note.updated_at else None,
    }
    if include_full:
        payload.update(
            {
                "summary": note.summary,
                "rationale": note.rationale,
                "conditions": note.conditions,
                "linked_limit": {
                    "id": note.linked_limit.id,
                    "limit_type": note.linked_limit.limit_type,
                    "limit_kind": note.linked_limit.limit_kind,
                    "counterparty_id": note.linked_limit.counterparty_id,
                    "limit_amount": float(note.linked_limit.limit_amount or 0),
                    "currency": note.linked_limit.currency,
                    "status": note.linked_limit.status,
                } if getattr(note, "linked_limit", None) else None,
                "linked_excess": {
                    "id": note.linked_excess.id,
                    "excess_type": note.linked_excess.excess_type,
                    "status": note.linked_excess.status,
                    "excess_amount": float(note.linked_excess.excess_amount or 0),
                } if getattr(note, "linked_excess", None) else None,
                "approvals": approval_items,
            }
        )
    return payload


def _get_credit_note_or_404(note_id: int, db: Session):
    from database.models import CreditNote

    note = (
        db.query(CreditNote)
        .options(
            joinedload(CreditNote.counterparty),
            joinedload(CreditNote.linked_limit),
            joinedload(CreditNote.linked_excess),
            joinedload(CreditNote.created_by),
            joinedload(CreditNote.submitted_by),
            joinedload(CreditNote.final_decision_by),
            joinedload(CreditNote.approvals).joinedload(CreditNoteApproval.approver),
        )
        .filter(CreditNote.id == note_id)
        .first()
    )
    if not note:
        raise HTTPException(status_code=404, detail="Credit note not found")
    return note


def _resolve_dual_approval(db: Session, amount: Optional[float]) -> bool:
    from database.models import AppConfig

    if amount in (None, 0, 0.0):
        return False

    require_row = db.query(AppConfig).filter(AppConfig.key == "delegation.require_dual_approval").first()
    threshold_row = db.query(AppConfig).filter(AppConfig.key == "delegation.dual_approval_threshold").first()
    require_dual = str(require_row.value).lower() == "true" if require_row and require_row.value is not None else False
    try:
        threshold = float(threshold_row.value) if threshold_row and threshold_row.value not in (None, "") else 0.0
    except Exception:
        threshold = 0.0
    return require_dual and float(amount or 0) >= threshold > 0


def _resolve_approval_requirements(note, current_user: dict, db: Session) -> dict:
    amount = note.requested_limit_amount
    tenor_days = note.requested_tenor_days or 0
    limit_type = None

    if getattr(note, "linked_limit", None):
        if amount is None:
            amount = float(note.linked_limit.limit_amount or 0)
        if not tenor_days:
            tenor_days = int(note.linked_limit.max_tenor_buy_days or note.linked_limit.max_tenor_sell_days or 0)
        limit_type = note.linked_limit.limit_type

    seniority = current_user.get("seniority_level") or "analyst"
    delegation = None
    if amount not in (None, 0, 0.0) or tenor_days or limit_type:
        delegation = evaluate_delegation(
            float(amount or 0),
            int(tenor_days or 0),
            seniority,
            db,
            counterparty_id=note.counterparty_id,
            limit_type=limit_type,
        )

    required_approvals = 1
    required_min_seniority = seniority
    escalation_target_role = delegation.get("escalation_target_role") if delegation else None
    four_eyes_required = bool(delegation.get("four_eyes_required")) if delegation else False

    if delegation:
        if four_eyes_required:
            required_approvals = 2
            required_min_seniority = delegation.get("four_eyes_min_level") or seniority
        if not delegation.get("allowed", True):
            required_min_seniority = _map_role_to_seniority(escalation_target_role, _next_seniority(seniority))
        elif delegation.get("four_eyes_min_level"):
            required_min_seniority = delegation.get("four_eyes_min_level") or required_min_seniority

    if _resolve_dual_approval(db, amount):
        required_approvals = max(required_approvals, 2)
        four_eyes_required = True
        required_min_seniority = required_min_seniority or seniority

    return {
        "required_approvals": required_approvals,
        "required_min_seniority": required_min_seniority,
        "four_eyes_required": four_eyes_required,
        "escalation_target_role": escalation_target_role,
        "delegation_result": delegation,
    }


@router.get("/summary")
async def credit_note_summary(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import CreditNote

    _require_read_role(current_user)
    rows = db.query(CreditNote.status).all()
    counts: dict[str, int] = {}
    for (status_value,) in rows:
        key = status_value or "Unknown"
        counts[key] = counts.get(key, 0) + 1
    return {
        "total": len(rows),
        "draft": counts.get("Draft", 0),
        "submitted": counts.get("Submitted", 0),
        "in_review": counts.get("InReview", 0),
        "approved": counts.get("Approved", 0),
        "rejected": counts.get("Rejected", 0),
        "archived": counts.get("Archived", 0),
    }


@router.get("/")
async def list_credit_notes(
    counterparty_id: Optional[int] = None,
    status_filter: Optional[str] = Query(None, alias="status"),
    note_type: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import Counterparty, CreditNote

    _require_read_role(current_user)
    q = (
        db.query(CreditNote)
        .options(
            joinedload(CreditNote.counterparty),
            joinedload(CreditNote.created_by),
            joinedload(CreditNote.submitted_by),
            joinedload(CreditNote.final_decision_by),
            joinedload(CreditNote.approvals),
        )
        .join(Counterparty, CreditNote.counterparty_id == Counterparty.id)
    )
    if counterparty_id is not None:
        q = q.filter(CreditNote.counterparty_id == counterparty_id)
    if status_filter:
        q = q.filter(CreditNote.status == status_filter)
    if note_type:
        q = q.filter(CreditNote.note_type == note_type)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((CreditNote.title.ilike(like)) | (Counterparty.legal_name.ilike(like)))
    total = q.count()
    rows = q.order_by(CreditNote.created_at.desc(), CreditNote.id.desc()).offset(offset).limit(limit).all()
    return {
        "items": [_serialize_credit_note(row) for row in rows],
        "total": total,
        "offset": offset,
        "limit": limit,
    }


@router.get("/{note_id}")
async def get_credit_note(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_read_role(current_user)
    note = _get_credit_note_or_404(note_id, db)
    return _serialize_credit_note(note, include_full=True)


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_credit_note(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import Counterparty, CreditLimit, CreditNote, Excess

    _require_manage_role(current_user)

    counterparty_id = body.get("counterparty_id")
    title = str(body.get("title") or "").strip()
    if not counterparty_id:
        raise HTTPException(status_code=400, detail="counterparty_id is required")
    if not title:
        raise HTTPException(status_code=400, detail="title is required")

    counterparty = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if not counterparty:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    linked_limit_id = body.get("linked_limit_id")
    linked_excess_id = body.get("linked_excess_id")
    if linked_limit_id:
        linked_limit = db.query(CreditLimit).filter(CreditLimit.id == linked_limit_id).first()
        if not linked_limit:
            raise HTTPException(status_code=404, detail="Linked limit not found")
    if linked_excess_id:
        linked_excess = db.query(Excess).filter(Excess.id == linked_excess_id).first()
        if not linked_excess:
            raise HTTPException(status_code=404, detail="Linked breach not found")

    note = CreditNote(
        counterparty_id=int(counterparty_id),
        linked_limit_id=int(linked_limit_id) if linked_limit_id not in (None, "") else None,
        linked_excess_id=int(linked_excess_id) if linked_excess_id not in (None, "") else None,
        note_type=body.get("note_type", "Annual Review"),
        title=title,
        recommendation=body.get("recommendation", "Approve"),
        summary=body.get("summary"),
        rationale=body.get("rationale"),
        conditions=body.get("conditions"),
        requested_limit_amount=float(body["requested_limit_amount"]) if body.get("requested_limit_amount") not in (None, "") else None,
        requested_tenor_days=int(body["requested_tenor_days"]) if body.get("requested_tenor_days") not in (None, "") else None,
        currency=body.get("currency", "USD"),
        status=body.get("status", "Draft"),
        created_by_user_id=current_user["id"],
        expires_at=_parse_dt(body.get("expires_at")),
    )
    db.add(note)
    db.flush()

    write_audit_log(
        db=db,
        table_name="credit_notes",
        record_id=note.id,
        action="Create",
        changed_by_user_id=current_user["id"],
        old_values=None,
        new_values=body,
    )
    db.commit()
    return _serialize_credit_note(_get_credit_note_or_404(note.id, db), include_full=True)


@router.put("/{note_id}")
async def update_credit_note(
    note_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    note = _get_credit_note_or_404(note_id, db)
    _require_manage_role(current_user)

    if note.status != "Draft":
        raise HTTPException(status_code=400, detail="Only Draft credit notes can be edited")
    if current_user.get("role") != "admin" and int(note.created_by_user_id or 0) != int(current_user["id"]):
        raise HTTPException(status_code=403, detail="Only the author or admin can edit this draft")

    updatable = [
        "counterparty_id",
        "linked_limit_id",
        "linked_excess_id",
        "note_type",
        "title",
        "recommendation",
        "summary",
        "rationale",
        "conditions",
        "requested_limit_amount",
        "requested_tenor_days",
        "currency",
        "expires_at",
    ]
    old_values = {}
    for field in updatable:
        if field not in body:
            continue
        old_values[field] = getattr(note, field)
        value = body[field]
        if field in {"counterparty_id", "linked_limit_id", "linked_excess_id", "requested_tenor_days"} and value not in (None, ""):
            value = int(value)
        if field in {"requested_limit_amount"} and value not in (None, ""):
            value = float(value)
        if field == "expires_at":
            value = _parse_dt(value)
        setattr(note, field, value if value != "" else None)

    write_audit_log(
        db=db,
        table_name="credit_notes",
        record_id=note_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values=old_values,
        new_values=body,
    )
    db.commit()
    return _serialize_credit_note(_get_credit_note_or_404(note_id, db), include_full=True)


@router.post("/{note_id}/submit")
async def submit_credit_note(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    note = _get_credit_note_or_404(note_id, db)
    _require_manage_role(current_user)

    if note.status != "Draft":
        raise HTTPException(status_code=400, detail="Only Draft credit notes can be submitted")
    if current_user.get("role") != "admin" and int(note.created_by_user_id or 0) != int(current_user["id"]):
        raise HTTPException(status_code=403, detail="Only the author or admin can submit this note")

    requirement = _resolve_approval_requirements(note, current_user, db)
    old_values = {
        "status": note.status,
        "required_approvals": note.required_approvals,
        "required_min_seniority": note.required_min_seniority,
    }
    note.status = "Submitted"
    note.required_approvals = requirement["required_approvals"]
    note.required_min_seniority = requirement["required_min_seniority"]
    note.four_eyes_required = requirement["four_eyes_required"]
    note.escalation_target_role = requirement["escalation_target_role"]
    note.submitted_by_user_id = current_user["id"]
    note.submitted_at = datetime.utcnow()
    note.final_decision_by_user_id = None
    note.final_decision_at = None

    write_audit_log(
        db=db,
        table_name="credit_notes",
        record_id=note_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values=old_values,
        new_values={
            "status": note.status,
            "required_approvals": note.required_approvals,
            "required_min_seniority": note.required_min_seniority,
            "four_eyes_required": note.four_eyes_required,
            "escalation_target_role": note.escalation_target_role,
        },
    )
    db.commit()
    return _serialize_credit_note(_get_credit_note_or_404(note_id, db), include_full=True)


@router.post("/{note_id}/approve")
async def approve_credit_note(
    note_id: int,
    body: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_approver_role(current_user)
    note = _get_credit_note_or_404(note_id, db)

    if note.status not in {"Submitted", "InReview"}:
        raise HTTPException(status_code=400, detail=f"Cannot approve a credit note with status '{note.status}'")
    if current_user.get("role") != "admin":
        required_rank = _seniority_rank(note.required_min_seniority)
        if required_rank and _seniority_rank(current_user.get("seniority_level")) < required_rank:
            raise HTTPException(status_code=403, detail="Your seniority does not meet the required approval level")
        if note.required_approvals > 1 and int(note.created_by_user_id or 0) == int(current_user["id"]):
            raise HTTPException(status_code=403, detail="Dual approval requires a separate approver from the author")

    existing = [row for row in (note.approvals or []) if int(row.approver_user_id or 0) == int(current_user["id"])]
    if existing:
        raise HTTPException(status_code=400, detail="You have already acted on this credit note")

    approved_so_far = len([row for row in (note.approvals or []) if row.decision == "Approved"])
    approval = CreditNoteApproval(
        credit_note_id=note.id,
        approver_user_id=current_user["id"],
        decision="Approved",
        decision_notes=body.get("notes"),
        approval_order=approved_so_far + 1,
    )
    db.add(approval)

    old_status = note.status
    if approved_so_far + 1 >= int(note.required_approvals or 1):
        note.status = "Approved"
        note.final_decision_by_user_id = current_user["id"]
        note.final_decision_at = datetime.utcnow()
    else:
        note.status = "InReview"

    write_audit_log(
        db=db,
        table_name="credit_notes",
        record_id=note.id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values={"status": old_status},
        new_values={"status": note.status},
    )
    db.commit()
    return _serialize_credit_note(_get_credit_note_or_404(note_id, db), include_full=True)


@router.post("/{note_id}/reject")
async def reject_credit_note(
    note_id: int,
    body: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_approver_role(current_user)
    note = _get_credit_note_or_404(note_id, db)

    if note.status not in {"Submitted", "InReview"}:
        raise HTTPException(status_code=400, detail=f"Cannot reject a credit note with status '{note.status}'")

    existing = [row for row in (note.approvals or []) if int(row.approver_user_id or 0) == int(current_user["id"])]
    if existing:
        raise HTTPException(status_code=400, detail="You have already acted on this credit note")

    approval = CreditNoteApproval(
        credit_note_id=note.id,
        approver_user_id=current_user["id"],
        decision="Rejected",
        decision_notes=body.get("notes"),
        approval_order=len(note.approvals or []) + 1,
    )
    db.add(approval)

    old_status = note.status
    note.status = "Rejected"
    note.final_decision_by_user_id = current_user["id"]
    note.final_decision_at = datetime.utcnow()

    write_audit_log(
        db=db,
        table_name="credit_notes",
        record_id=note.id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values={"status": old_status},
        new_values={"status": note.status},
    )
    db.commit()
    return _serialize_credit_note(_get_credit_note_or_404(note_id, db), include_full=True)


@router.post("/{note_id}/archive")
async def archive_credit_note(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    _require_manage_role(current_user)
    note = _get_credit_note_or_404(note_id, db)
    if note.status not in {"Draft", "Approved", "Rejected"}:
        raise HTTPException(status_code=400, detail="Only Draft, Approved, or Rejected notes can be archived")
    old_status = note.status
    note.status = "Archived"
    write_audit_log(
        db=db,
        table_name="credit_notes",
        record_id=note.id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values={"status": old_status},
        new_values={"status": note.status},
    )
    db.commit()
    return _serialize_credit_note(_get_credit_note_or_404(note_id, db), include_full=True)
