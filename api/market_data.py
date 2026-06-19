"""
api/market_data.py - Manual market data maintenance endpoints.
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timedelta

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import and_
from sqlalchemy.orm import Session, joinedload

from api.auth import get_current_credit_officer, get_current_user
from api.audit import write_audit_log
from database.db import get_db

router = APIRouter()

_LOW_CONFIDENCE_FLAGS = {"low", "review", "needsreview", "stale", "unverified"}
_SEVERITY_ORDER = {
    "high": 0,
    "medium": 1,
    "low": 2,
    "info": 3,
}
_FLAG_SEVERITY = {
    "missing_market_data": "high",
    "curve_reference_missing": "high",
    "fixed_price_mismatch": "high",
    "benchmark_mismatch": "medium",
    "stale_market_data": "medium",
    "exposure_sync_missing": "medium",
    "override_expired": "medium",
    "duplicate_active_market_point": "medium",
    "stale_exposure_snapshot": "medium",
    "low_confidence_market_data": "low",
    "manual_mark_override": "low",
    "override_reason_missing": "low",
}
_FLAG_ACTIONS = {
    "missing_market_data": "Load or map a market point for the trade's product before relying on the mark.",
    "curve_reference_missing": "Add the referenced benchmark or curve key so indexed trades can be independently checked.",
    "fixed_price_mismatch": "Confirm the booked fixed price versus the latest market point and escalate if the trade is intentionally off-market.",
    "benchmark_mismatch": "Review the trade benchmark text and align it to an existing market-data instrument key.",
    "stale_market_data": "Refresh the underlying market data before using the mark in review or exposure discussions.",
    "exposure_sync_missing": "Re-run or investigate manual-trade exposure sync so the trade is represented in downstream exposure views.",
    "override_expired": "Reconfirm the override or replace it with a current mark.",
    "duplicate_active_market_point": "Collapse duplicate active market rows so reviewers are not choosing between competing points.",
    "stale_exposure_snapshot": "Refresh the exposure snapshot tied to this trade before relying on the current MTM.",
    "low_confidence_market_data": "Confirm the source or confidence of the market point before sign-off.",
    "manual_mark_override": "Review whether the manual MTM override is still needed and documented.",
    "override_reason_missing": "Add the missing override rationale or retire the override row.",
}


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


def _normalize_text(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value or "").strip().lower())


def _safe_float(value) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except Exception:
        return None


def _series_key(row) -> tuple:
    return (
        (row.price_type or "").strip().lower(),
        (row.instrument_key or "").strip().lower(),
        (row.tenor_label or "").strip().lower(),
        row.strike,
    )


def _point_time_sort_value(row) -> tuple:
    return (
        row.as_of_datetime or datetime.min,
        row.updated_at or datetime.min,
        row.id or 0,
    )


def _pick_latest_rows(rows) -> list:
    latest_by_series = {}
    for row in rows:
        key = _series_key(row)
        current = latest_by_series.get(key)
        if current is None or _point_time_sort_value(row) > _point_time_sort_value(current):
            latest_by_series[key] = row
    return list(latest_by_series.values())


def _find_market_reference(reference: str | None, rows: list) -> dict:
    normalized_reference = _normalize_text(reference)
    if not normalized_reference:
        return {
            "point": None,
            "match_type": "none",
            "candidate_count": 0,
            "reference": reference,
        }

    exact = [
        row for row in rows
        if _normalize_text(row.instrument_key) == normalized_reference
    ]
    if exact:
        point = max(exact, key=_point_time_sort_value)
        return {
            "point": point,
            "match_type": "exact",
            "candidate_count": len(exact),
            "reference": reference,
        }

    contains = [
        row for row in rows
        if normalized_reference in _normalize_text(row.instrument_key)
        or _normalize_text(row.instrument_key) in normalized_reference
    ]
    if not contains:
        return {
            "point": None,
            "match_type": "none",
            "candidate_count": 0,
            "reference": reference,
        }

    distinct_keys = {_normalize_text(row.instrument_key) for row in contains}
    if len(distinct_keys) == 1:
        point = max(contains, key=_point_time_sort_value)
        return {
            "point": point,
            "match_type": "contains",
            "candidate_count": len(contains),
            "reference": reference,
        }

    return {
        "point": None,
        "match_type": "ambiguous",
        "candidate_count": len(contains),
        "reference": reference,
    }


def _confidence_is_low(value: str | None) -> bool:
    return _normalize_text(value) in _LOW_CONFIDENCE_FLAGS


def _point_is_stale(point, stale_cutoff: datetime) -> bool:
    return bool(point and point.as_of_datetime and point.as_of_datetime < stale_cutoff)


def _review_severity(flags: list[str]) -> str:
    if not flags:
        return "info"
    severities = [_FLAG_SEVERITY.get(flag, "low") for flag in flags]
    if "high" in severities:
        return "high"
    if "medium" in severities:
        return "medium"
    if "low" in severities:
        return "low"
    return "info"


def _primary_flag(flags: list[str]) -> str:
    if not flags:
        return "ok"
    return sorted(flags, key=lambda flag: _SEVERITY_ORDER[_FLAG_SEVERITY.get(flag, "low")])[0]


def _review_action(flags: list[str]) -> str:
    for flag in (
        "missing_market_data",
        "curve_reference_missing",
        "fixed_price_mismatch",
        "benchmark_mismatch",
        "stale_market_data",
        "exposure_sync_missing",
        "override_expired",
        "duplicate_active_market_point",
        "stale_exposure_snapshot",
        "low_confidence_market_data",
        "manual_mark_override",
        "override_reason_missing",
    ):
        if flag in flags:
            return _FLAG_ACTIONS[flag]
    return "No action required."


def _market_point_payload(point, match_details: dict | None = None) -> dict | None:
    if not point:
        return None
    payload = {
        "id": point.id,
        "price_type": point.price_type,
        "instrument_key": point.instrument_key,
        "tenor_label": point.tenor_label,
        "strike": point.strike,
        "value": float(point.value or 0),
        "quote_currency": point.quote_currency,
        "unit": point.unit,
        "source": point.source,
        "status": point.status,
        "confidence_flag": point.confidence_flag,
        "as_of_datetime": str(point.as_of_datetime) if point.as_of_datetime else None,
    }
    if match_details:
        payload["match_type"] = match_details.get("match_type")
        payload["candidate_count"] = match_details.get("candidate_count", 0)
        payload["reference"] = match_details.get("reference")
    return payload


def _trade_review_row(
    trade,
    *,
    latest_market_rows: list,
    exposure_by_source: dict,
    stale_cutoff: datetime,
    fixed_price_pct_threshold: float,
    fixed_price_abs_threshold: float,
    now: datetime,
) -> dict:
    flags: list[str] = []
    reasons: list[str] = []

    price_type_label = (trade.price_type or "").strip()
    price_type_key = _normalize_text(price_type_label)
    is_fixed = price_type_key.startswith("fixed")
    benchmark_reference = trade.product if is_fixed else trade.index_formula
    benchmark_match = _find_market_reference(benchmark_reference, latest_market_rows)
    benchmark_point = benchmark_match["point"]
    product_match = _find_market_reference(trade.product, latest_market_rows)

    if is_fixed:
        if not benchmark_point:
            flags.append("missing_market_data")
            if benchmark_match["match_type"] == "ambiguous":
                reasons.append(
                    f"No unique market point matched product '{trade.product}'; "
                    f"{benchmark_match['candidate_count']} candidates were found."
                )
            else:
                reasons.append(f"No active market point matched product '{trade.product}'.")
        else:
            if _point_is_stale(benchmark_point, stale_cutoff):
                flags.append("stale_market_data")
                reasons.append(
                    f"Matched market point '{benchmark_point.instrument_key}' is stale as of "
                    f"{benchmark_point.as_of_datetime}."
                )
            if _confidence_is_low(benchmark_point.confidence_flag):
                flags.append("low_confidence_market_data")
                reasons.append(
                    f"Matched market point is marked '{benchmark_point.confidence_flag}'."
                )
            fixed_price = _safe_float(trade.fixed_price)
            market_value = _safe_float(benchmark_point.value)
            if fixed_price is not None and market_value is not None:
                abs_diff = abs(fixed_price - market_value)
                pct_diff = abs_diff / abs(market_value) if market_value not in (0.0, -0.0) else None
                if abs_diff >= fixed_price_abs_threshold or (
                    pct_diff is not None and pct_diff >= fixed_price_pct_threshold
                ):
                    flags.append("fixed_price_mismatch")
                    if pct_diff is None:
                        reasons.append(
                            f"Trade fixed price {fixed_price:.4f} differs from market value "
                            f"{market_value:.4f}; percentage comparison is unavailable because the market value is zero."
                        )
                    else:
                        reasons.append(
                            f"Trade fixed price {fixed_price:.4f} differs from market value "
                            f"{market_value:.4f} by {pct_diff * 100:.2f}%."
                        )
    else:
        if not trade.index_formula:
            flags.append("benchmark_mismatch")
            reasons.append("Indexed trade does not carry an index_formula benchmark reference.")
        elif not benchmark_point:
            flags.append("curve_reference_missing")
            if product_match["point"]:
                flags.append("benchmark_mismatch")
                reasons.append(
                    f"Found product market data for '{trade.product}' but no active market point matched "
                    f"index_formula '{trade.index_formula}'."
                )
            elif benchmark_match["match_type"] == "ambiguous":
                reasons.append(
                    f"No unique market point matched index_formula '{trade.index_formula}'; "
                    f"{benchmark_match['candidate_count']} candidates were found."
                )
            else:
                reasons.append(
                    f"No active market point matched index_formula '{trade.index_formula}'."
                )
        else:
            if _point_is_stale(benchmark_point, stale_cutoff):
                flags.append("stale_market_data")
                reasons.append(
                    f"Matched benchmark '{benchmark_point.instrument_key}' is stale as of "
                    f"{benchmark_point.as_of_datetime}."
                )
            if _confidence_is_low(benchmark_point.confidence_flag):
                flags.append("low_confidence_market_data")
                reasons.append(
                    f"Matched benchmark is marked '{benchmark_point.confidence_flag}'."
                )

    if trade.mtm_source == "Override":
        flags.append("manual_mark_override")
        reasons.append("Trade is using an MTM override rather than a standard market-fed mark.")
        if trade.override_expiry and trade.override_expiry < now:
            flags.append("override_expired")
            reasons.append(f"Override expired at {trade.override_expiry}.")

    exposure = exposure_by_source.get(f"ManualTrade:{trade.id}")
    if not exposure:
        flags.append("exposure_sync_missing")
        reasons.append("No exposure row was found for this active manual trade.")
    elif exposure.as_of_datetime and exposure.as_of_datetime < stale_cutoff:
        flags.append("stale_exposure_snapshot")
        reasons.append(
            f"Trade-linked exposure snapshot is stale as of {exposure.as_of_datetime}."
        )

    severity = _review_severity(flags)
    return {
        "review_type": "manual_trade",
        "review_key": f"manual_trade:{trade.id}",
        "subject_id": trade.id,
        "subject_label": trade.external_trade_ref or f"Trade #{trade.id}",
        "primary_flag": _primary_flag(flags),
        "severity": severity,
        "flags": sorted(flags, key=lambda flag: (_SEVERITY_ORDER[_FLAG_SEVERITY.get(flag, "low")], flag)),
        "action": _review_action(flags),
        "reason": " ".join(reasons) if reasons else "No exception identified by the current heuristic set.",
        "counterparty_id": trade.counterparty_id,
        "counterparty_name": trade.counterparty.legal_name if getattr(trade, "counterparty", None) else None,
        "trade_ref": trade.external_trade_ref,
        "product": trade.product,
        "price_type": trade.price_type,
        "index_formula": trade.index_formula,
        "fixed_price": trade.fixed_price,
        "trade_currency": trade.trade_currency,
        "current_mtm": float(trade.current_mtm or 0),
        "trade_date": str(trade.trade_date) if trade.trade_date else None,
        "delivery_start": str(trade.delivery_start) if trade.delivery_start else None,
        "delivery_end": str(trade.delivery_end) if trade.delivery_end else None,
        "mtm_source": trade.mtm_source,
        "override_expiry": str(trade.override_expiry) if trade.override_expiry else None,
        "market_data_reference": _market_point_payload(benchmark_point, benchmark_match),
        "product_market_reference": (
            _market_point_payload(product_match["point"], product_match)
            if not is_fixed and product_match["point"] and product_match["point"] != benchmark_point
            else None
        ),
        "exposure_reference": {
            "id": exposure.id,
            "source": exposure.source,
            "as_of_datetime": str(exposure.as_of_datetime) if exposure.as_of_datetime else None,
            "currency": exposure.currency,
            "total_net_exposure": float(exposure.total_net_exposure or 0),
        } if exposure else None,
        "matching_logic": (
            "Trade product or index_formula is compared to market_data.instrument_key using "
            "case-insensitive exact matching with a single-key contains fallback."
        ),
        "review_timestamp": str(
            max(
                trade.updated_at or datetime.min,
                trade.trade_date or datetime.min,
            )
        ),
    }


def _market_data_review_row(row, *, duplicate_count: int, stale_cutoff: datetime) -> dict:
    flags: list[str] = []
    reasons: list[str] = []

    if _point_is_stale(row, stale_cutoff):
        flags.append("stale_market_data")
        reasons.append(f"Latest active point in this series is stale as of {row.as_of_datetime}.")
    if duplicate_count > 1:
        flags.append("duplicate_active_market_point")
        reasons.append(
            f"There are {duplicate_count} active rows for the same type/key/as-of/tenor/strike combination."
        )
    if row.source == "Override" and not row.override_reason:
        flags.append("override_reason_missing")
        reasons.append("Override market point does not carry an override_reason.")
    if _confidence_is_low(row.confidence_flag):
        flags.append("low_confidence_market_data")
        reasons.append(f"Point is marked '{row.confidence_flag}'.")

    return {
        "review_type": "market_data",
        "review_key": f"market_data:{row.id}",
        "subject_id": row.id,
        "subject_label": row.instrument_key,
        "primary_flag": _primary_flag(flags),
        "severity": _review_severity(flags),
        "flags": sorted(flags, key=lambda flag: (_SEVERITY_ORDER[_FLAG_SEVERITY.get(flag, "low")], flag)),
        "action": _review_action(flags),
        "reason": " ".join(reasons) if reasons else "No exception identified by the current heuristic set.",
        "market_data_reference": _market_point_payload(row),
        "matching_logic": (
            "Only the latest active point per price_type/instrument_key/tenor_label/strike series is reviewed here."
        ),
        "review_timestamp": str(
            max(
                row.updated_at or datetime.min,
                row.as_of_datetime or datetime.min,
            )
        ),
    }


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


@router.get("/verification-review")
async def market_data_verification_review(
    scope: str = Query("all"),
    include_ok: bool = Query(False),
    stale_after_hours: int = Query(48, ge=1, le=24 * 30),
    fixed_price_pct_threshold: float = Query(0.05, ge=0, le=10),
    fixed_price_abs_threshold: float = Query(1.0, ge=0, le=1_000_000),
    limit: int = Query(250, ge=1, le=1000),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from database.models import Exposure, ManualTrade, MarketDataPoint

    normalized_scope = (scope or "all").strip().lower()
    if normalized_scope not in {"all", "trades", "market-data"}:
        raise HTTPException(status_code=400, detail="scope must be one of: all, trades, market-data")

    now = datetime.utcnow()
    stale_cutoff = now - timedelta(hours=stale_after_hours)

    market_rows = (
        db.query(MarketDataPoint)
        .filter(MarketDataPoint.status == "Active")
        .all()
    )
    latest_market_rows = _pick_latest_rows(market_rows)

    duplicate_counts = Counter(
        (
            (row.price_type or "").strip().lower(),
            (row.instrument_key or "").strip().lower(),
            row.as_of_datetime,
            (row.tenor_label or "").strip().lower(),
            row.strike,
        )
        for row in market_rows
    )

    review_rows = []
    trade_count_checked = 0

    if normalized_scope in {"all", "trades"}:
        trades = (
            db.query(ManualTrade)
            .options(joinedload(ManualTrade.counterparty))
            .filter(
                ManualTrade.status == "Active",
                ManualTrade.hypothetical_flag.is_(False),
            )
            .all()
        )
        trade_count_checked = len(trades)
        exposures = (
            db.query(Exposure)
            .filter(Exposure.source.like("ManualTrade:%"))
            .all()
        )
        exposure_by_source = {row.source: row for row in exposures}

        for trade in trades:
            row = _trade_review_row(
                trade,
                latest_market_rows=latest_market_rows,
                exposure_by_source=exposure_by_source,
                stale_cutoff=stale_cutoff,
                fixed_price_pct_threshold=fixed_price_pct_threshold,
                fixed_price_abs_threshold=fixed_price_abs_threshold,
                now=now,
            )
            if include_ok or row["flags"]:
                review_rows.append(row)

    if normalized_scope in {"all", "market-data"}:
        for row in latest_market_rows:
            duplicate_count = duplicate_counts.get(
                (
                    (row.price_type or "").strip().lower(),
                    (row.instrument_key or "").strip().lower(),
                    row.as_of_datetime,
                    (row.tenor_label or "").strip().lower(),
                    row.strike,
                ),
                0,
            )
            review_row = _market_data_review_row(
                row,
                duplicate_count=duplicate_count,
                stale_cutoff=stale_cutoff,
            )
            if include_ok or review_row["flags"]:
                review_rows.append(review_row)

    review_rows.sort(key=lambda row: row.get("review_timestamp") or "", reverse=True)
    review_rows.sort(key=lambda row: _SEVERITY_ORDER.get(row["severity"], 99))
    all_review_rows = list(review_rows)
    review_rows = all_review_rows[:limit]

    flag_counts = Counter()
    severity_counts = Counter()
    for row in all_review_rows:
        severity_counts[row["severity"]] += 1
        for flag in row["flags"]:
            flag_counts[flag] += 1

    return {
        "generated_at": str(now),
        "parameters": {
            "scope": normalized_scope,
            "include_ok": include_ok,
            "stale_after_hours": stale_after_hours,
            "fixed_price_pct_threshold": fixed_price_pct_threshold,
            "fixed_price_abs_threshold": fixed_price_abs_threshold,
            "limit": limit,
        },
        "summary": {
            "review_row_count": len(all_review_rows),
            "returned_row_count": len(review_rows),
            "flagged_row_count": sum(1 for row in all_review_rows if row["flags"]),
            "trade_count_checked": trade_count_checked,
            "market_series_checked": len(latest_market_rows) if normalized_scope in {"all", "market-data"} else 0,
            "stale_cutoff": str(stale_cutoff),
            "severity_counts": dict(severity_counts),
            "flag_counts": dict(flag_counts),
        },
        "rows": review_rows,
        "limitations": [
            "Trade-to-market matching uses case-insensitive product/index_formula to instrument_key comparison with one simple contains fallback; it does not normalize location, calendar, or units.",
            "Fixed-price checks compare the booked trade fixed price to the latest active matched market point only; the endpoint does not rebuild full forward curves or revalue MTM.",
            "Indexed trade checks verify whether a referenced benchmark appears to exist and whether it is fresh; they do not prove the full pricing formula is correct.",
            "Exposure linkage depends on the existing ManualTrade-to-Exposure sync convention where exposure.source is 'ManualTrade:{id}'.",
        ],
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
