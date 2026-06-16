"""
api/reference_data.py - Reference data and admin master endpoints.
"""
from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.auth import get_current_admin, get_current_user
from api.audit import write_audit_log
from database.db import get_db

router = APIRouter()


def _parse_effective_dt(value):
    if value in (None, ""):
        return None
    return datetime.fromisoformat(str(value))


def _validate_item_payload(body: dict, *, existing_item_id: int | None = None, db: Session) -> tuple[list[str], dict]:
    from database.models import ReferenceDataItem

    data_type = str(body.get("data_type") or "").strip()
    code = str(body.get("code") or "").strip()
    display_name = str(body.get("display_name") or "").strip()

    issues = []
    if not data_type:
        issues.append("data_type is required")
    if not code:
        issues.append("code is required")
    if not display_name:
        issues.append("display_name is required")

    effective_from = None
    effective_to = None
    try:
        effective_from = _parse_effective_dt(body.get("effective_from"))
    except Exception:
        issues.append("effective_from is invalid")
    try:
        effective_to = _parse_effective_dt(body.get("effective_to"))
    except Exception:
        issues.append("effective_to is invalid")
    if effective_from and effective_to and effective_from > effective_to:
        issues.append("effective_from must be before effective_to")

    if data_type and code:
        q = db.query(ReferenceDataItem).filter(
            ReferenceDataItem.data_type == data_type,
            ReferenceDataItem.code == code,
        )
        if existing_item_id is not None:
            q = q.filter(ReferenceDataItem.id != existing_item_id)
        if q.first():
            issues.append("data_type and code must be unique")

    normalized = {
        "data_type": data_type,
        "code": code,
        "display_name": display_name,
        "description": body.get("description"),
        "attributes_json": json.dumps(body.get("attributes") or {}),
        "status": body.get("status", "Active"),
        "effective_from": effective_from,
        "effective_to": effective_to,
    }
    return issues, normalized


def _item_to_dict(item) -> dict:
    try:
        attributes = json.loads(item.attributes_json) if item.attributes_json else {}
    except Exception:
        attributes = {}
    return {
        "id": item.id,
        "data_type": item.data_type,
        "code": item.code,
        "display_name": item.display_name,
        "description": item.description,
        "attributes": attributes,
        "effective_from": str(item.effective_from) if item.effective_from else None,
        "effective_to": str(item.effective_to) if item.effective_to else None,
        "status": item.status,
        "created_at": str(item.created_at) if item.created_at else None,
        "updated_at": str(item.updated_at) if item.updated_at else None,
    }


@router.get("/types")
async def list_types(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import ReferenceDataItem

    rows = (
        db.query(
            ReferenceDataItem.data_type,
            func.count(ReferenceDataItem.id).label("item_count"),
        )
        .group_by(ReferenceDataItem.data_type)
        .order_by(ReferenceDataItem.data_type)
        .all()
    )
    return {
        "types": [
            {"data_type": row.data_type, "item_count": int(row.item_count or 0)}
            for row in rows
        ]
    }


@router.get("/items")
async def list_items(
    data_type: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    search: str | None = None,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import ReferenceDataItem

    q = db.query(ReferenceDataItem)
    if data_type:
        q = q.filter(ReferenceDataItem.data_type == data_type)
    if status_filter:
        q = q.filter(ReferenceDataItem.status == status_filter)
    if search:
        pattern = f"%{search}%"
        q = q.filter(
            (ReferenceDataItem.code.ilike(pattern)) |
            (ReferenceDataItem.display_name.ilike(pattern))
        )

    total = q.count()
    rows = (
        q.order_by(ReferenceDataItem.data_type, ReferenceDataItem.display_name)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {"items": [_item_to_dict(row) for row in rows], "total": total}


@router.post("/items", status_code=status.HTTP_201_CREATED)
async def create_item(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    from database.models import ReferenceDataItem

    issues, normalized = _validate_item_payload(body, db=db)
    if issues:
        raise HTTPException(status_code=400, detail="; ".join(issues))

    item = ReferenceDataItem(**normalized)
    db.add(item)
    try:
        db.flush()
        write_audit_log(
            db=db,
            table_name="reference_data_items",
            record_id=item.id,
            action="Create",
            changed_by_user_id=current_user["id"],
            old_values=None,
            new_values=body,
        )
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="data_type and code must be unique")
    return {"item": _item_to_dict(item)}


@router.put("/items/{item_id}")
async def update_item(
    item_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    from database.models import ReferenceDataItem

    item = db.query(ReferenceDataItem).filter(ReferenceDataItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Reference item not found")

    merged = _item_to_dict(item)
    merged.update(body)
    issues, normalized = _validate_item_payload(merged, existing_item_id=item_id, db=db)
    if issues:
        raise HTTPException(status_code=400, detail="; ".join(issues))

    old_values = {}
    for field in ("data_type", "code", "display_name", "description", "status", "effective_from", "effective_to"):
        if field in body:
            old_values[field] = getattr(item, field)
    if "attributes" in body:
        old_values["attributes"] = item.attributes_json

    item.data_type = normalized["data_type"]
    item.code = normalized["code"]
    item.display_name = normalized["display_name"]
    item.description = normalized["description"]
    item.attributes_json = normalized["attributes_json"]
    item.status = normalized["status"]
    item.effective_from = normalized["effective_from"]
    item.effective_to = normalized["effective_to"]

    try:
        write_audit_log(
            db=db,
            table_name="reference_data_items",
            record_id=item_id,
            action="Update",
            changed_by_user_id=current_user["id"],
            old_values=old_values,
            new_values=body,
        )
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="data_type and code must be unique")
    return {"item": _item_to_dict(item)}


@router.post("/bulk-upsert")
async def bulk_upsert_items(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    from database.models import ReferenceDataItem

    rows = body.get("rows") or []
    dry_run = bool(body.get("dry_run", False))
    errors = []
    processed = []
    seen_keys = set()

    for idx, row in enumerate(rows, start=1):
        candidate = dict(row)
        if body.get("data_type") and not candidate.get("data_type"):
            candidate["data_type"] = body.get("data_type")
        issues, normalized = _validate_item_payload(candidate, db=db)
        if issues:
            errors.append({"row": idx, "message": "; ".join(issues)})
            continue
        dedupe_key = (normalized["data_type"], normalized["code"])
        if dedupe_key in seen_keys:
            errors.append({"row": idx, "message": "duplicate data_type/code pair in upload"})
            continue
        seen_keys.add(dedupe_key)
        processed.append((idx, normalized))

    if dry_run or errors:
        return {"dry_run": True, "valid_rows": len(processed), "errors": errors}

    created = 0
    updated = 0
    for _, normalized in processed:
        data_type = normalized["data_type"]
        code = normalized["code"]
        item = (
            db.query(ReferenceDataItem)
            .filter(
                ReferenceDataItem.data_type == data_type,
                ReferenceDataItem.code == code,
            )
            .first()
        )
        if item:
            item.display_name = normalized["display_name"]
            item.description = normalized["description"]
            item.attributes_json = normalized["attributes_json"]
            item.status = normalized["status"]
            item.effective_from = normalized["effective_from"]
            item.effective_to = normalized["effective_to"]
            updated += 1
        else:
            item = ReferenceDataItem(
                data_type=data_type,
                code=code,
                display_name=normalized["display_name"],
                description=normalized["description"],
                attributes_json=normalized["attributes_json"],
                status=normalized["status"],
                effective_from=normalized["effective_from"],
                effective_to=normalized["effective_to"],
            )
            db.add(item)
            created += 1

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="One or more data_type/code pairs already exist")
    return {"created": created, "updated": updated, "errors": []}
