"""
api/manual_trades.py - Manual trade, MTM override, and hypothetical trade endpoints.
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from api.auth import get_current_credit_officer, get_current_user
from api.audit import write_audit_log
from calculators.exposure import get_group_umbrella_status, sync_group_umbrella_limit_used_amount
from calculators.limit_utilisation import update_limit_used_amount
from database.db import get_db

router = APIRouter()


def _time_bucket(end_date: datetime) -> str:
    days = max((end_date.date() - datetime.utcnow().date()).days, 0)
    if days < 30:
        return "<1M"
    if days < 90:
        return "1-3M"
    if days < 180:
        return "3-6M"
    if days < 365:
        return "6M-1Y"
    return ">1Y"


def _trade_to_dict(trade) -> dict:
    return {
        "id": trade.id,
        "external_trade_ref": trade.external_trade_ref,
        "counterparty_id": trade.counterparty_id,
        "counterparty_name": trade.counterparty.legal_name if trade.counterparty else None,
        "internal_entity": trade.internal_entity,
        "trade_type": trade.trade_type,
        "product": trade.product,
        "direction": trade.direction,
        "notional_volume": float(trade.notional_volume or 0),
        "volume_unit": trade.volume_unit,
        "trade_date": str(trade.trade_date) if trade.trade_date else None,
        "delivery_start": str(trade.delivery_start) if trade.delivery_start else None,
        "delivery_end": str(trade.delivery_end) if trade.delivery_end else None,
        "price_type": trade.price_type,
        "fixed_price": trade.fixed_price,
        "index_formula": trade.index_formula,
        "trade_currency": trade.trade_currency,
        "mtm_source": trade.mtm_source,
        "current_mtm": float(trade.current_mtm or 0),
        "override_reason": trade.override_reason,
        "override_expiry": str(trade.override_expiry) if trade.override_expiry else None,
        "hypothetical_flag": bool(trade.hypothetical_flag),
        "linked_agreement": trade.linked_agreement,
        "status": trade.status,
        "created_at": str(trade.created_at) if trade.created_at else None,
        "updated_at": str(trade.updated_at) if trade.updated_at else None,
    }


def _parse_dt(value, fallback: datetime | None = None) -> datetime | None:
    if value in (None, ""):
        return fallback
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _limit_supports_manual_trade_recalc(limit, *, internal_entity: str | None) -> bool:
    if limit.status != "Open":
        return False
    if (limit.limit_type or "MAR") != "MAR":
        return False
    if limit.internal_entity and limit.internal_entity != internal_entity:
        return False
    if limit.product or limit.product_group or limit.country:
        return False
    return True


def _recompute_impacted_limits(db: Session, *, counterparty_id: int | None, internal_entity: str | None) -> None:
    from database.models import CreditLimit

    if not counterparty_id:
        return

    limits = (
        db.query(CreditLimit)
        .filter(CreditLimit.counterparty_id == counterparty_id)
        .all()
    )
    for limit in limits:
        if _limit_supports_manual_trade_recalc(limit, internal_entity=internal_entity):
            update_limit_used_amount(limit.id, db)


def _sync_trade_exposure(trade, db: Session, prior_scope: dict | None = None) -> None:
    from database.models import Exposure

    source_key = f"ManualTrade:{trade.id}"
    existing = db.query(Exposure).filter(Exposure.source == source_key).all()
    prior_counterparty_id = (prior_scope or {}).get("counterparty_id")
    prior_internal_entity = (prior_scope or {}).get("internal_entity")

    if bool(trade.hypothetical_flag) or trade.status != "Active":
        for row in existing:
            db.delete(row)
        db.flush()
    else:
        bucket = _time_bucket(trade.delivery_end)
        exposure = existing[0] if existing else Exposure(source=source_key)
        exposure.counterparty_id = trade.counterparty_id
        exposure.internal_entity = trade.internal_entity
        exposure.time_bucket = bucket
        exposure.bucket_date = trade.delivery_end
        exposure.gross_mtm = float(trade.current_mtm or 0)
        exposure.net_mtm = float(trade.current_mtm or 0)
        exposure.total_gross_exposure = float(trade.current_mtm or 0)
        exposure.total_net_exposure = float(trade.current_mtm or 0)
        exposure.currency = trade.trade_currency or "USD"
        exposure.as_of_datetime = datetime.utcnow()
        if not existing:
            db.add(exposure)
        for row in existing[1:]:
            db.delete(row)
        db.flush()

    impacted_scopes = {(trade.counterparty_id, trade.internal_entity)}
    if prior_counterparty_id is not None:
        impacted_scopes.add((prior_counterparty_id, prior_internal_entity))
    for counterparty_id, internal_entity in impacted_scopes:
        _recompute_impacted_limits(
            db,
            counterparty_id=counterparty_id,
            internal_entity=internal_entity,
        )
        sync_group_umbrella_limit_used_amount(counterparty_id, db)


def _validate_trade_row(row: dict, db: Session) -> list[str]:
    from database.models import Counterparty

    issues = []
    cp_id = row.get("counterparty_id")
    cp = db.query(Counterparty).filter(Counterparty.id == cp_id).first() if cp_id else None
    if not cp:
        issues.append("counterparty_id is invalid")
    else:
        if not cp.credit_cleared:
            issues.append("counterparty is not credit cleared")
        if cp.status != "Active":
            issues.append(f"counterparty status is {cp.status}")

    try:
        start = _parse_dt(row.get("delivery_start"))
        end = _parse_dt(row.get("delivery_end"))
        if start and end and start > end:
            issues.append("delivery_start must be before delivery_end")
    except Exception:
        issues.append("delivery_start or delivery_end is invalid")

    if row.get("mtm_source") == "Override" and not row.get("override_reason"):
        issues.append("override_reason is required when mtm_source is Override")
    return issues


def _effective_trade_exposure(payload) -> float:
    if isinstance(payload, dict):
        status_value = payload.get("status", "Active")
        hypothetical = bool(payload.get("hypothetical_flag", False))
        mtm = float(payload.get("current_mtm", 0) or 0)
    else:
        status_value = getattr(payload, "status", "Active")
        hypothetical = bool(getattr(payload, "hypothetical_flag", False))
        mtm = float(getattr(payload, "current_mtm", 0) or 0)

    if hypothetical or status_value != "Active":
        return 0.0
    return mtm


def _enforce_group_umbrella_limit(counterparty_id: int | None, projected_delta_net: float, db: Session) -> None:
    if not counterparty_id or projected_delta_net <= 0:
        return

    status = get_group_umbrella_status(int(counterparty_id), db, projected_delta_net=projected_delta_net)
    if status.get("applicable") and not status.get("allowed"):
        raise HTTPException(status_code=403, detail=status["reason"])


@router.get("/")
async def list_manual_trades(
    counterparty_id: int | None = None,
    status_filter: str | None = Query(None, alias="status"),
    hypothetical: bool | None = None,
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import ManualTrade

    q = db.query(ManualTrade).options(joinedload(ManualTrade.counterparty))
    if counterparty_id is not None:
        q = q.filter(ManualTrade.counterparty_id == counterparty_id)
    if status_filter:
        q = q.filter(ManualTrade.status == status_filter)
    if hypothetical is not None:
        q = q.filter(ManualTrade.hypothetical_flag == hypothetical)
    total = q.count()
    rows = q.order_by(ManualTrade.trade_date.desc(), ManualTrade.id.desc()).offset(offset).limit(limit).all()
    return {"items": [_trade_to_dict(row) for row in rows], "total": total}


@router.get("/summary")
async def manual_trade_summary(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import ManualTrade

    rows = db.query(ManualTrade).all()
    active = [row for row in rows if row.status == "Active" and not row.hypothetical_flag]
    hypothetical = [row for row in rows if row.hypothetical_flag]
    overrides = [row for row in rows if row.mtm_source == "Override"]
    return {
        "active_trade_count": len(active),
        "hypothetical_trade_count": len(hypothetical),
        "override_count": len(overrides),
        "active_mtm_total": round(sum(float(row.current_mtm or 0) for row in active), 2),
    }


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_manual_trade(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    from database.models import ManualTrade

    issues = _validate_trade_row(body, db)
    if issues:
        raise HTTPException(status_code=400, detail="; ".join(issues))

    _enforce_group_umbrella_limit(
        counterparty_id=body.get("counterparty_id"),
        projected_delta_net=_effective_trade_exposure(body),
        db=db,
    )

    trade = ManualTrade(
        external_trade_ref=body.get("external_trade_ref"),
        counterparty_id=int(body["counterparty_id"]),
        internal_entity=body.get("internal_entity"),
        trade_type=body.get("trade_type"),
        product=body.get("product"),
        direction=body.get("direction", "Buy"),
        notional_volume=float(body.get("notional_volume", 0)),
        volume_unit=body.get("volume_unit"),
        trade_date=_parse_dt(body.get("trade_date"), datetime.utcnow()),
        delivery_start=_parse_dt(body.get("delivery_start"), datetime.utcnow()),
        delivery_end=_parse_dt(body.get("delivery_end"), datetime.utcnow()),
        price_type=body.get("price_type", "Fixed"),
        fixed_price=float(body["fixed_price"]) if body.get("fixed_price") not in (None, "") else None,
        index_formula=body.get("index_formula"),
        trade_currency=body.get("trade_currency", "USD"),
        mtm_source=body.get("mtm_source", "Manual"),
        current_mtm=float(body.get("current_mtm", 0)),
        override_reason=body.get("override_reason"),
        override_expiry=_parse_dt(body.get("override_expiry")),
        hypothetical_flag=bool(body.get("hypothetical_flag", False)),
        linked_agreement=body.get("linked_agreement"),
        status=body.get("status", "Active"),
        created_by_user_id=current_user["id"],
        updated_by_user_id=current_user["id"],
    )
    db.add(trade)
    db.flush()
    _sync_trade_exposure(trade, db)
    write_audit_log(
        db=db,
        table_name="manual_trades",
        record_id=trade.id,
        action="Create",
        changed_by_user_id=current_user["id"],
        old_values=None,
        new_values=body,
    )
    db.commit()
    db.refresh(trade)
    return {"item": _trade_to_dict(trade)}


@router.put("/{trade_id}")
async def update_manual_trade(
    trade_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    from database.models import ManualTrade

    trade = (
        db.query(ManualTrade)
        .options(joinedload(ManualTrade.counterparty))
        .filter(ManualTrade.id == trade_id)
        .first()
    )
    if not trade:
        raise HTTPException(status_code=404, detail="Manual trade not found")

    prior_scope = {
        "counterparty_id": trade.counterparty_id,
        "internal_entity": trade.internal_entity,
    }
    merged = _trade_to_dict(trade)
    merged.update(body)
    issues = _validate_trade_row(merged, db)
    if issues:
        raise HTTPException(status_code=400, detail="; ".join(issues))

    old_effective = _effective_trade_exposure(trade)
    new_effective = _effective_trade_exposure(merged)
    merged_counterparty_id = int(merged.get("counterparty_id") or trade.counterparty_id)
    if merged_counterparty_id == int(trade.counterparty_id):
        _enforce_group_umbrella_limit(
            counterparty_id=merged_counterparty_id,
            projected_delta_net=new_effective - old_effective,
            db=db,
        )
    else:
        _enforce_group_umbrella_limit(
            counterparty_id=merged_counterparty_id,
            projected_delta_net=new_effective,
            db=db,
        )

    updatable = [
        "external_trade_ref",
        "counterparty_id",
        "internal_entity",
        "trade_type",
        "product",
        "direction",
        "notional_volume",
        "volume_unit",
        "price_type",
        "index_formula",
        "trade_currency",
        "mtm_source",
        "current_mtm",
        "override_reason",
        "hypothetical_flag",
        "linked_agreement",
        "status",
    ]
    old_values = {}
    for field in updatable:
        if field in body:
            old_values[field] = getattr(trade, field)
            value = body[field]
            if field in {"counterparty_id"} and value not in (None, ""):
                value = int(value)
            if field in {"notional_volume", "current_mtm"} and value not in (None, ""):
                value = float(value)
            if field == "hypothetical_flag":
                value = bool(value)
            setattr(trade, field, value)
    if "fixed_price" in body:
        old_values["fixed_price"] = trade.fixed_price
        trade.fixed_price = float(body["fixed_price"]) if body.get("fixed_price") not in (None, "") else None
    if "trade_date" in body:
        old_values["trade_date"] = str(trade.trade_date) if trade.trade_date else None
        trade.trade_date = _parse_dt(body.get("trade_date"), trade.trade_date)
    if "delivery_start" in body:
        old_values["delivery_start"] = str(trade.delivery_start) if trade.delivery_start else None
        trade.delivery_start = _parse_dt(body.get("delivery_start"), trade.delivery_start)
    if "delivery_end" in body:
        old_values["delivery_end"] = str(trade.delivery_end) if trade.delivery_end else None
        trade.delivery_end = _parse_dt(body.get("delivery_end"), trade.delivery_end)
    if "override_expiry" in body:
        old_values["override_expiry"] = str(trade.override_expiry) if trade.override_expiry else None
        trade.override_expiry = _parse_dt(body.get("override_expiry"))
    trade.updated_by_user_id = current_user["id"]

    _sync_trade_exposure(trade, db, prior_scope=prior_scope)
    write_audit_log(
        db=db,
        table_name="manual_trades",
        record_id=trade_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values=old_values,
        new_values=body,
    )
    db.commit()
    db.refresh(trade)
    return {"item": _trade_to_dict(trade)}


@router.post("/bulk-upsert")
async def bulk_upsert_manual_trades(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    from database.models import ManualTrade

    rows = body.get("rows") or []
    dry_run = bool(body.get("dry_run", False))
    errors = []
    valid_rows = []

    for idx, row in enumerate(rows, start=1):
        issues = _validate_trade_row(row, db)
        if issues:
            errors.append({"row": idx, "message": "; ".join(issues)})
            continue
        valid_rows.append((idx, row))

    if dry_run or errors:
        return {"dry_run": True, "valid_rows": len(valid_rows), "errors": errors}

    created = 0
    updated = 0
    for _, row in valid_rows:
        trade = None
        external_ref = row.get("external_trade_ref")
        if row.get("id"):
            trade = db.query(ManualTrade).filter(ManualTrade.id == int(row["id"])).first()
        elif external_ref:
            trade = db.query(ManualTrade).filter(ManualTrade.external_trade_ref == external_ref).first()
        if trade:
            old_effective = _effective_trade_exposure(trade)
            new_effective = _effective_trade_exposure(row)
            target_counterparty_id = int(row.get("counterparty_id") or trade.counterparty_id)
            if target_counterparty_id == int(trade.counterparty_id):
                _enforce_group_umbrella_limit(
                    counterparty_id=target_counterparty_id,
                    projected_delta_net=new_effective - old_effective,
                    db=db,
                )
            else:
                _enforce_group_umbrella_limit(
                    counterparty_id=target_counterparty_id,
                    projected_delta_net=new_effective,
                    db=db,
                )
            prior_scope = {
                "counterparty_id": trade.counterparty_id,
                "internal_entity": trade.internal_entity,
            }
            for field, value in row.items():
                if not hasattr(trade, field):
                    continue
                if field in {"counterparty_id"} and value not in (None, ""):
                    value = int(value)
                if field in {"notional_volume", "fixed_price", "current_mtm"} and value not in (None, ""):
                    value = float(value)
                if field in {"trade_date", "delivery_start", "delivery_end", "override_expiry"} and value not in (None, ""):
                    value = _parse_dt(value)
                if field == "hypothetical_flag":
                    value = bool(value)
                setattr(trade, field, value)
            trade.updated_by_user_id = current_user["id"]
            _sync_trade_exposure(trade, db, prior_scope=prior_scope)
            updated += 1
        else:
            _enforce_group_umbrella_limit(
                counterparty_id=row.get("counterparty_id"),
                projected_delta_net=_effective_trade_exposure(row),
                db=db,
            )
            trade = ManualTrade(
                external_trade_ref=row.get("external_trade_ref"),
                counterparty_id=int(row["counterparty_id"]),
                internal_entity=row.get("internal_entity"),
                trade_type=row.get("trade_type"),
                product=row.get("product"),
                direction=row.get("direction", "Buy"),
                notional_volume=float(row.get("notional_volume", 0)),
                volume_unit=row.get("volume_unit"),
                trade_date=_parse_dt(row.get("trade_date"), datetime.utcnow()),
                delivery_start=_parse_dt(row.get("delivery_start"), datetime.utcnow()),
                delivery_end=_parse_dt(row.get("delivery_end"), datetime.utcnow()),
                price_type=row.get("price_type", "Fixed"),
                fixed_price=float(row["fixed_price"]) if row.get("fixed_price") not in (None, "") else None,
                index_formula=row.get("index_formula"),
                trade_currency=row.get("trade_currency", "USD"),
                mtm_source=row.get("mtm_source", "Manual"),
                current_mtm=float(row.get("current_mtm", 0)),
                override_reason=row.get("override_reason"),
                override_expiry=_parse_dt(row.get("override_expiry")),
                hypothetical_flag=bool(row.get("hypothetical_flag", False)),
                linked_agreement=row.get("linked_agreement"),
                status=row.get("status", "Active"),
                created_by_user_id=current_user["id"],
                updated_by_user_id=current_user["id"],
            )
            db.add(trade)
            db.flush()
            _sync_trade_exposure(trade, db)
            created += 1

    db.commit()
    return {"created": created, "updated": updated, "errors": []}
