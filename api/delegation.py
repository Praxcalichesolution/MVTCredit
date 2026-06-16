"""
api/delegation.py - Delegation matrix and simulator endpoints.
"""
from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from api.auth import get_current_admin, get_current_user
from api.audit import write_audit_log
from calculators.delegation import evaluate_delegation
from database.db import get_db

router = APIRouter()


def _rule_to_dict(rule) -> dict:
    try:
        limit_types = json.loads(rule.limit_types_json) if rule.limit_types_json else []
    except Exception:
        limit_types = []
    return {
        "id": rule.id,
        "seniority_level": rule.seniority_level,
        "rating_min_rank": rule.rating_min_rank,
        "rating_max_rank": rule.rating_max_rank,
        "max_approval_amount": float(rule.max_approval_amount or 0),
        "max_approval_tenor_days": int(rule.max_approval_tenor_days or 0),
        "limit_types": limit_types,
        "four_eyes_required": bool(rule.four_eyes_required),
        "four_eyes_min_level": rule.four_eyes_min_level,
        "escalation_target_role": rule.escalation_target_role,
        "escalation_trigger": rule.escalation_trigger,
        "effective_from": str(rule.effective_from) if rule.effective_from else None,
        "effective_to": str(rule.effective_to) if rule.effective_to else None,
        "status": rule.status,
        "created_at": str(rule.created_at) if rule.created_at else None,
        "updated_at": str(rule.updated_at) if rule.updated_at else None,
    }


@router.get("/rules")
async def list_rules(
    seniority_level: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import DelegationRule

    q = db.query(DelegationRule)
    if seniority_level:
        q = q.filter(DelegationRule.seniority_level == seniority_level)
    if status_filter:
        q = q.filter(DelegationRule.status == status_filter)
    rows = q.order_by(
        DelegationRule.seniority_level,
        DelegationRule.rating_min_rank,
        DelegationRule.max_approval_amount,
    ).all()
    return {"rules": [_rule_to_dict(row) for row in rows], "total": len(rows)}


@router.post("/rules", status_code=status.HTTP_201_CREATED)
async def create_rule(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    from database.models import DelegationRule

    rule = DelegationRule(
        seniority_level=(body.get("seniority_level") or "analyst").lower(),
        rating_min_rank=body.get("rating_min_rank"),
        rating_max_rank=body.get("rating_max_rank"),
        max_approval_amount=float(body.get("max_approval_amount", 0)),
        max_approval_tenor_days=int(body.get("max_approval_tenor_days", 0)),
        limit_types_json=json.dumps(body.get("limit_types") or []),
        four_eyes_required=bool(body.get("four_eyes_required", False)),
        four_eyes_min_level=body.get("four_eyes_min_level"),
        escalation_target_role=body.get("escalation_target_role"),
        escalation_trigger=body.get("escalation_trigger"),
        status=body.get("status", "Active"),
    )
    if body.get("effective_from"):
        rule.effective_from = datetime.fromisoformat(str(body["effective_from"]))
    if body.get("effective_to"):
        rule.effective_to = datetime.fromisoformat(str(body["effective_to"]))

    db.add(rule)
    db.flush()
    write_audit_log(
        db=db,
        table_name="delegation_rules",
        record_id=rule.id,
        action="Create",
        changed_by_user_id=current_user["id"],
        old_values=None,
        new_values=body,
    )
    db.commit()
    db.refresh(rule)
    return {"rule": _rule_to_dict(rule)}


@router.put("/rules/{rule_id}")
async def update_rule(
    rule_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    from database.models import DelegationRule

    rule = db.query(DelegationRule).filter(DelegationRule.id == rule_id).first()
    if not rule:
        raise HTTPException(status_code=404, detail="Delegation rule not found")

    fields = [
        "seniority_level",
        "rating_min_rank",
        "rating_max_rank",
        "max_approval_amount",
        "max_approval_tenor_days",
        "four_eyes_required",
        "four_eyes_min_level",
        "escalation_target_role",
        "escalation_trigger",
        "status",
    ]
    old_values = {}
    for field in fields:
        if field not in body:
            continue
        old_values[field] = getattr(rule, field)
        value = body[field]
        if field == "seniority_level" and value is not None:
            value = str(value).lower()
        if field in {"max_approval_amount"} and value is not None:
            value = float(value)
        if field in {"max_approval_tenor_days", "rating_min_rank", "rating_max_rank"} and value not in (None, ""):
            value = int(value)
        setattr(rule, field, value)

    if "limit_types" in body:
        old_values["limit_types"] = rule.limit_types_json
        rule.limit_types_json = json.dumps(body.get("limit_types") or [])
    if "effective_from" in body:
        old_values["effective_from"] = str(rule.effective_from) if rule.effective_from else None
        rule.effective_from = datetime.fromisoformat(str(body["effective_from"])) if body.get("effective_from") else None
    if "effective_to" in body:
        old_values["effective_to"] = str(rule.effective_to) if rule.effective_to else None
        rule.effective_to = datetime.fromisoformat(str(body["effective_to"])) if body.get("effective_to") else None

    write_audit_log(
        db=db,
        table_name="delegation_rules",
        record_id=rule_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values=old_values,
        new_values=body,
    )
    db.commit()
    db.refresh(rule)
    return {"rule": _rule_to_dict(rule)}


@router.post("/simulate")
async def simulate_rule(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    result = evaluate_delegation(
        limit_amount=float(body.get("amount", 0)),
        tenor_days=int(body.get("tenor_days", 0)),
        seniority_level=body.get("seniority_level") or current_user.get("seniority_level") or "analyst",
        db=db,
        counterparty_id=body.get("counterparty_id"),
        limit_type=body.get("limit_type"),
        rating_rank=body.get("rating_rank"),
    )
    return {"simulation": result}
