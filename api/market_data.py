"""
api/market_data.py - Manual market data maintenance endpoints.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import and_
from sqlalchemy.orm import Session

from api.auth import get_current_credit_officer, get_current_user
from api.audit import write_audit_log
from database.db import get_db

router = APIRouter()


def _parse_dt(value, fallback: datetime | None = None) -> datetime | None:
    if value in (None, ""):
        return fallback
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _row_to_dict(row) -> dict:
    return {
        "id": row.id,
        "price_type": row.price_type,
        "instrument_key": row.instrument_key,
        "as_of_datetime": str(row.as_of_datetime) if row.as_of_datetime else None,
        "tenor_label": row.tenor_label,
        "strike": row.strike,
        "value": float(row.value or 0),
        "quote_currency": row.quote_currency,
        "unit": row.unit,
        "source": row.source,
        "source_reference": row.source_reference,
        "override_reason": row.override_reason,
        "status": row.status,
        "confidence_flag": row.confidence_flag,
        "created_at": str(row.created_at) if row.created_at else None,
        "updated_at": str(row.updated_at) if row.updated_at else None,
    }


def _validate_row(row: dict) -> list[str]:
    issues = []
    if not row.get("price_type"):
        issues.append("price_type is required")
    if not row.get("instrument_key"):
        issues.append("instrument_key is required")
    if not row.get("as_of_datetime"):
        issues.append("as_of_datetime is required")
    else:
        try:
            _parse_dt(row.get("as_of_datetime"))
        except Exception:
            issues.append("as_of_datetime is invalid")
    if row.get("value") in (None, ""):
        issues.append("value is required")
    else:
        try:
            float(row.get("value"))
        except Exception:
            issues.append("value is invalid")
    if row.get("strike") not in (None, ""):
        try:
            float(row.get("strike"))
        except Exception:
            issues.append("strike is invalid")
    if row.get("source") == "Override" and not row.get("override_reason"):
        issues.append("override_reason is required when source is Override")
    return issues


@router.get("/")
async def list_market_data(
    price_type: str | None = None,
    instrument_key: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    limit: int = Query(250, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import MarketDataPoint

    q = db.query(MarketDataPoint)
    if price_type:
        q = q.filter(MarketDataPoint.price_type == price_type)
    if instrument_key:
        q = q.filter(MarketDataPoint.instrument_key == instrument_key)
    if status_filter:
        q = q.filter(MarketDataPoint.status == status_filter)
    total = q.count()
    rows = q.order_by(MarketDataPoint.as_of_datetime.desc(), MarketDataPoint.id.desc()).offset(offset).limit(limit).all()
    return {"items": [_row_to_dict(row) for row in rows], "total": total}


@router.get("/summary")
async def market_data_summary(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import MarketDataPoint

    rows = db.query(MarketDataPoint).all()
    stale_cutoff = datetime.utcnow() - timedelta(days=2)
    stale = [row for row in rows if row.as_of_datetime and row.as_of_datetime < stale_cutoff and row.status == "Active"]
    overrides = [row for row in rows if row.source == "Override" and row.status == "Active"]
    latest = max((row.as_of_datetime for row in rows if row.as_of_datetime), default=None)
    return {
        "point_count": len(rows),
        "stale_count": len(stale),
        "override_count": len(overrides),
        "latest_as_of": str(latest) if latest else None,
    }


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_market_data_point(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    from database.models import MarketDataPoint

    issues = _validate_row(body)
    if issues:
        raise HTTPException(status_code=400, detail="; ".join(issues))

    row = MarketDataPoint(
        price_type=body.get("price_type"),
        instrument_key=body.get("instrument_key"),
        as_of_datetime=_parse_dt(body.get("as_of_datetime")),
        tenor_label=body.get("tenor_label"),
        strike=float(body["strike"]) if body.get("strike") not in (None, "") else None,
        value=float(body.get("value", 0)),
        quote_currency=body.get("quote_currency", "USD"),
        unit=body.get("unit"),
        source=body.get("source", "Manual"),
        source_reference=body.get("source_reference"),
        override_reason=body.get("override_reason"),
        status=body.get("status", "Active"),
        confidence_flag=body.get("confidence_flag"),
        created_by_user_id=current_user["id"],
    )
    db.add(row)
    db.flush()
    write_audit_log(
        db=db,
        table_name="market_data_points",
        record_id=row.id,
        action="Create",
        changed_by_user_id=current_user["id"],
        old_values=None,
        new_values=body,
    )
    db.commit()
    db.refresh(row)
    return {"item": _row_to_dict(row)}


@router.put("/{point_id}")
async def update_market_data_point(
    point_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    from database.models import MarketDataPoint

    row = db.query(MarketDataPoint).filter(MarketDataPoint.id == point_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Market data point not found")

    merged = _row_to_dict(row)
    merged.update(body)
    issues = _validate_row(merged)
    if issues:
        raise HTTPException(status_code=400, detail="; ".join(issues))

    old_values = {}
    for field in (
        "price_type",
        "instrument_key",
        "tenor_label",
        "quote_currency",
        "unit",
        "source",
        "source_reference",
        "override_reason",
        "status",
        "confidence_flag",
    ):
        if field in body:
            old_values[field] = getattr(row, field)
            setattr(row, field, body[field])
    if "value" in body:
        old_values["value"] = row.value
        row.value = float(body["value"])
    if "strike" in body:
        old_values["strike"] = row.strike
        row.strike = float(body["strike"]) if body.get("strike") not in (None, "") else None
    if "as_of_datetime" in body:
        old_values["as_of_datetime"] = str(row.as_of_datetime) if row.as_of_datetime else None
        row.as_of_datetime = _parse_dt(body.get("as_of_datetime"), row.as_of_datetime)

    write_audit_log(
        db=db,
        table_name="market_data_points",
        record_id=point_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values=old_values,
        new_values=body,
    )
    db.commit()
    db.refresh(row)
    return {"item": _row_to_dict(row)}


@router.post("/bulk-upsert")
async def bulk_upsert_market_data(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    from database.models import MarketDataPoint

    rows = body.get("rows") or []
    dry_run = bool(body.get("dry_run", False))
    errors = []
    valid_rows = []

    for idx, row in enumerate(rows, start=1):
        issues = _validate_row(row)
        if issues:
            errors.append({"row": idx, "message": "; ".join(issues)})
            continue
        valid_rows.append(row)

    if dry_run or errors:
        return {"dry_run": True, "valid_rows": len(valid_rows), "errors": errors}

    created = 0
    updated = 0
    for row in valid_rows:
        existing = None
        as_of_datetime = _parse_dt(row.get("as_of_datetime"))
        strike = float(row["strike"]) if row.get("strike") not in (None, "") else None
        if row.get("id"):
            existing = db.query(MarketDataPoint).filter(MarketDataPoint.id == int(row["id"])).first()
        if not existing:
            filters = [
                MarketDataPoint.price_type == row.get("price_type"),
                MarketDataPoint.instrument_key == row.get("instrument_key"),
                MarketDataPoint.as_of_datetime == as_of_datetime,
                MarketDataPoint.tenor_label == row.get("tenor_label"),
            ]
            if strike is None:
                filters.append(MarketDataPoint.strike.is_(None))
            else:
                filters.append(MarketDataPoint.strike == strike)
            existing = db.query(MarketDataPoint).filter(and_(*filters)).first()
        if existing:
            existing.value = float(row.get("value", existing.value or 0))
            existing.quote_currency = row.get("quote_currency", existing.quote_currency)
            existing.unit = row.get("unit", existing.unit)
            existing.source = row.get("source", existing.source)
            existing.source_reference = row.get("source_reference", existing.source_reference)
            existing.override_reason = row.get("override_reason", existing.override_reason)
            existing.status = row.get("status", existing.status)
            existing.confidence_flag = row.get("confidence_flag", existing.confidence_flag)
            existing.strike = strike
            updated += 1
        else:
            created += 1
            db.add(MarketDataPoint(
                price_type=row.get("price_type"),
                instrument_key=row.get("instrument_key"),
                as_of_datetime=as_of_datetime,
                tenor_label=row.get("tenor_label"),
                strike=strike,
                value=float(row.get("value", 0)),
                quote_currency=row.get("quote_currency", "USD"),
                unit=row.get("unit"),
                source=row.get("source", "Manual"),
                source_reference=row.get("source_reference"),
                override_reason=row.get("override_reason"),
                status=row.get("status", "Active"),
                confidence_flag=row.get("confidence_flag"),
                created_by_user_id=current_user["id"],
            ))

    db.commit()
    return {"created": created, "updated": updated, "errors": []}
