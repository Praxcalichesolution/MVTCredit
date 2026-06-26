"""
api/dashboard.py - Dashboard KPI, workspace, and configuration endpoints.
"""
import copy
import json
import logging
import os
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from api.auth import get_current_credit_officer, get_current_user
from database.db import get_db

router = APIRouter()
logger = logging.getLogger("mvt_credit.api.dashboard")
_KPI_CACHE = {"expires_at": None, "payload": None}
_WORKSPACE_CACHE = {"expires_at": None, "payload": None}
_HEATMAP_CACHE = {"expires_at": None, "payload": None}
_COUNTERPARTY_CACHE = {"expires_at": None, "payload": None}
_EXECUTIVE_WORKSPACE_CACHE = {"expires_at": None, "payload": None}

DASHBOARD_WORKSPACE_CACHE_KEY = "cache.dashboard.workspace.v1"
DASHBOARD_HEATMAP_CACHE_KEY = "cache.dashboard.heatmap.v1"
DASHBOARD_COUNTERPARTIES_CACHE_KEY = "cache.dashboard.counterparties.v1"
EXECUTIVE_WORKSPACE_CACHE_KEY = "cache.dashboard.executive_workspace.v1"
DASHBOARD_SNAPSHOT_TTL_SECONDS = int(os.getenv("DASHBOARD_SNAPSHOT_TTL_SECONDS", "900"))


DEFAULT_DASHBOARD_CONFIG = {
    "version": 1,
    "default_mode": "tabbed",
    "modes": ["tabbed", "long"],
    "preferences": {
        "density": "comfortable",
        "refresh_seconds": 300,
        "show_kpi_definitions": True,
    },
    "views": {
        "long": {
            "type": "long",
            "columns": 12,
            "row_height": 72,
            "layout": [
                {"widget_id": "kpi_strip", "x": 0, "y": 0, "w": 12, "h": 2, "settings": {"variant": "primary"}},
                {"widget_id": "reviews_due", "x": 0, "y": 2, "w": 6, "h": 5, "settings": {"include_overdue_only": False, "limit": 8}},
                {"widget_id": "expiring_limits", "x": 6, "y": 2, "w": 6, "h": 5, "settings": {"days": 30, "limit": 8}},
                {"widget_id": "breach_mix", "x": 0, "y": 7, "w": 4, "h": 5, "settings": {"status_scope": "open"}},
                {"widget_id": "country_exposure", "x": 4, "y": 7, "w": 4, "h": 5, "settings": {"limit": 8, "metric": "total_net_exposure"}},
                {"widget_id": "top_exposures", "x": 8, "y": 7, "w": 4, "h": 5, "settings": {"limit": 10}},
                {"widget_id": "ratings_alerts", "x": 0, "y": 12, "w": 6, "h": 5, "settings": {"stale_after_days": 365, "limit": 8}},
                {"widget_id": "reservation_expiries", "x": 6, "y": 12, "w": 6, "h": 5, "settings": {"days": 7, "limit": 8}},
                {"widget_id": "breach_timeline", "x": 0, "y": 17, "w": 6, "h": 5, "settings": {"days": 30}},
                {"widget_id": "utilisation_hotspots", "x": 6, "y": 17, "w": 6, "h": 5, "settings": {"limit": 10}},
            ],
        },
        "tabbed": {
            "type": "tabbed",
            "active_tab": "overview",
            "tabs": [
                {
                    "id": "overview",
                    "label": "Overview",
                    "layout": [
                        {"widget_id": "kpi_strip", "x": 0, "y": 0, "w": 12, "h": 2, "settings": {"variant": "primary"}},
                        {"widget_id": "reviews_due", "x": 0, "y": 2, "w": 6, "h": 5, "settings": {"include_overdue_only": False, "limit": 8}},
                        {"widget_id": "expiring_limits", "x": 6, "y": 2, "w": 6, "h": 5, "settings": {"days": 30, "limit": 8}},
                        {"widget_id": "breach_mix", "x": 0, "y": 7, "w": 6, "h": 5, "settings": {"status_scope": "open"}},
                        {"widget_id": "ratings_alerts", "x": 6, "y": 7, "w": 6, "h": 5, "settings": {"stale_after_days": 365, "limit": 8}},
                    ],
                },
                {
                    "id": "exposure",
                    "label": "Exposure",
                    "layout": [
                        {"widget_id": "country_exposure", "x": 0, "y": 0, "w": 6, "h": 6, "settings": {"limit": 10, "metric": "total_net_exposure"}},
                        {"widget_id": "top_exposures", "x": 6, "y": 0, "w": 6, "h": 6, "settings": {"limit": 10}},
                        {"widget_id": "utilisation_hotspots", "x": 0, "y": 6, "w": 12, "h": 6, "settings": {"limit": 10}},
                    ],
                },
                {
                    "id": "breaches",
                    "label": "Breaches",
                    "layout": [
                        {"widget_id": "breach_timeline", "x": 0, "y": 0, "w": 7, "h": 6, "settings": {"days": 30}},
                        {"widget_id": "reservation_expiries", "x": 7, "y": 0, "w": 5, "h": 6, "settings": {"days": 7, "limit": 8}},
                        {"widget_id": "open_breach_feed", "x": 0, "y": 6, "w": 12, "h": 6, "settings": {"limit": 12}},
                    ],
                },
            ],
        },
    },
    "widget_defaults": {
        "kpi_strip": {"title": "Portfolio KPIs"},
        "reviews_due": {"title": "Reviews Due", "days": 30},
        "expiring_limits": {"title": "Expiring Limits", "days": 30},
        "breach_mix": {"title": "Breach Mix"},
        "country_exposure": {"title": "Country Exposure", "metric": "total_net_exposure"},
        "top_exposures": {"title": "Top Exposures", "metric": "total_net_exposure"},
        "ratings_alerts": {"title": "Ratings Alerts", "stale_after_days": 365},
        "reservation_expiries": {"title": "Reservation Expiries", "days": 7},
        "breach_timeline": {"title": "Breach Timeline", "days": 30},
        "utilisation_hotspots": {"title": "Utilisation Hotspots", "limit": 10},
        "open_breach_feed": {"title": "Open Breach Feed", "limit": 12},
    },
}


def _utcnow() -> datetime:
    return datetime.utcnow()


def _get_cached_payload(cache_store: dict):
    now = _utcnow()
    payload = cache_store.get("payload")
    expires_at = cache_store.get("expires_at")
    if payload is not None and expires_at is not None and now < expires_at:
        return payload
    return None


def _set_cached_payload(cache_store: dict, payload, ttl_seconds: int):
    cache_store["payload"] = payload
    cache_store["expires_at"] = _utcnow() + timedelta(seconds=ttl_seconds)
    return payload


def _load_persistent_json_cache(db: Session, key: str, max_age_seconds: int):
    from database.models import AppConfig

    row = db.query(AppConfig).filter(AppConfig.key == key).first()
    if row is None or not row.value:
        return None
    if row.updated_at is None:
        return None
    age_seconds = (_utcnow() - row.updated_at).total_seconds()
    if age_seconds > max_age_seconds:
        return None
    try:
        return json.loads(row.value)
    except (TypeError, ValueError, json.JSONDecodeError):
        return None


def _store_persistent_json_cache(db: Session, key: str, payload, description: str):
    from database.models import AppConfig

    serialised = json.dumps(payload)
    row = db.query(AppConfig).filter(AppConfig.key == key).first()
    if row is None:
        db.add(AppConfig(key=key, value=serialised, description=description))
        return
    row.value = serialised
    if description and not row.description:
        row.description = description


def _safe_float(value) -> float:
    try:
        return float(value or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _iso(value):
    return value.isoformat() if value else None


def _deep_merge(base, override):
    if not isinstance(base, dict):
        return copy.deepcopy(override)
    merged = copy.deepcopy(base)
    if not isinstance(override, dict):
        return merged
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


def _default_dashboard_config() -> dict:
    return copy.deepcopy(DEFAULT_DASHBOARD_CONFIG)


def _load_dashboard_config(raw_layout) -> tuple[dict, bool]:
    default_config = _default_dashboard_config()
    if not raw_layout:
        return default_config, True

    try:
        parsed = json.loads(raw_layout)
    except (TypeError, ValueError, json.JSONDecodeError):
        logger.warning("Invalid dashboard_layout JSON encountered; falling back to default config")
        return default_config, True

    if not isinstance(parsed, dict):
        return default_config, True

    return _deep_merge(default_config, parsed), False


def _fetch_user_layout_row(db: Session, user_id: int):
    from database.models import User

    row = db.query(User).filter(User.id == user_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="User not found")
    return row


def _build_kpis(db: Session) -> dict:
    from database.models import ChatHistory, Counterparty, CreditLimit, Excess, Exposure

    open_breaches = db.query(Excess).filter(Excess.status == "Open").count()
    watchlist_count = db.query(Counterparty).filter(Counterparty.status == "Watchlist").count()

    used_sum, limit_sum = (
        db.query(
            func.coalesce(func.sum(CreditLimit.used_amount), 0.0),
            func.coalesce(func.sum(CreditLimit.limit_amount), 0.0),
        )
        .filter(
            CreditLimit.status == "Open",
            CreditLimit.limit_amount > 0,
        )
        .one()
    )
    avg_utilisation = (
        (float(used_sum or 0.0) / float(limit_sum or 0.0) * 100.0)
        if float(limit_sum or 0.0) > 0
        else 0.0
    )

    now = _utcnow()

    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    predeal_today = (
        db.query(ChatHistory)
        .filter(
            ChatHistory.screen_context == "pre-deal",
            ChatHistory.timestamp >= today_start,
        )
        .count()
    )

    exposure_totals = (
        db.query(
            func.coalesce(func.sum(Exposure.total_gross_exposure), 0.0),
            func.coalesce(func.sum(Exposure.total_net_exposure), 0.0),
        )
        .one()
    )
    total_gross = round(float(exposure_totals[0] or 0.0), 2)
    total_net = round(float(exposure_totals[1] or 0.0), 2)

    review_cutoff = now + timedelta(days=30)
    reviews_due_count = db.query(Counterparty).filter(Counterparty.next_review_date.isnot(None), Counterparty.next_review_date <= now).count()
    reviews_due_soon_count = db.query(Counterparty).filter(
        Counterparty.next_review_date.isnot(None),
        Counterparty.next_review_date > now,
        Counterparty.next_review_date <= review_cutoff,
    ).count()
    credit_health_avg = (
        db.query(func.coalesce(func.avg(Counterparty.credit_health_score), 0.0))
        .filter(Counterparty.credit_health_score.isnot(None))
        .scalar()
        or 0.0
    )

    from database.models import LimitReservation

    reservation_cutoff = now + timedelta(days=7)
    reservations_expiring_7d = (
        db.query(LimitReservation)
        .filter(
            LimitReservation.status == "Active",
            LimitReservation.expires_at >= now,
            LimitReservation.expires_at <= reservation_cutoff,
        )
        .count()
    )

    return {
        "open_breaches": open_breaches,
        "avg_utilisation_pct": round(float(avg_utilisation or 0.0), 2),
        "watchlist_count": watchlist_count,
        "predeal_today": predeal_today,
        "total_gross_exposure": total_gross,
        "total_net_exposure": total_net,
        "credit_health_avg": round(float(credit_health_avg or 0.0), 1),
        "reviews_due_count": reviews_due_count,
        "reviews_due_30d_count": reviews_due_soon_count,
        "reservations_expiring_7d": reservations_expiring_7d,
    }


def _build_breach_timeline_data(db: Session, days: int = 30) -> dict:
    from database.models import Excess

    now = _utcnow()
    since = now - timedelta(days=days)
    excesses = db.query(Excess).filter(Excess.excess_at_datetime >= since).all()

    date_map: dict[str, int] = {}
    for excess in excesses:
        if excess.excess_at_datetime:
            day = excess.excess_at_datetime.date().isoformat()
            date_map[day] = date_map.get(day, 0) + 1

    dates = []
    counts = []
    for offset in range(days, -1, -1):
        day = (now - timedelta(days=offset)).date().isoformat()
        dates.append(day)
        counts.append(date_map.get(day, 0))

    return {"dates": dates, "counts": counts}


def _build_top_utilisation_data(db: Session, limit: int = 10) -> dict:
    from calculators.limit_utilisation import _colour_band
    from database.models import CreditLimit

    open_limits = db.query(CreditLimit).filter(CreditLimit.status == "Open", CreditLimit.limit_amount > 0).all()
    ranked = []
    for limit_row in open_limits:
        limit_amount = _safe_float(limit_row.limit_amount)
        used_amount = _safe_float(limit_row.used_amount)
        utilisation_pct = round((used_amount / limit_amount * 100.0) if limit_amount > 0 else 0.0, 2)
        ranked.append(
            {
                "limit_id": limit_row.id,
                "counterparty_id": limit_row.counterparty_id,
                "counterparty_name": limit_row.counterparty.legal_name if limit_row.counterparty else "",
                "limit_type": limit_row.limit_type,
                "limit_kind": limit_row.limit_kind,
                "currency": limit_row.currency,
                "limit_amount": round(limit_amount, 2),
                "used_amount": round(used_amount, 2),
                "utilisation_pct": utilisation_pct,
                "colour_band": _colour_band(utilisation_pct),
                "valid_to": _iso(limit_row.valid_to),
            }
        )

    ranked.sort(key=lambda row: row["utilisation_pct"], reverse=True)
    return {"top_limits": ranked[:limit]}


def _build_dashboard_counterparty_dataset(db: Session) -> list[dict]:
    from database.models import Counterparty, CreditLimit

    limit_summary = (
        db.query(
            CreditLimit.counterparty_id.label("counterparty_id"),
            func.coalesce(func.sum(CreditLimit.used_amount), 0.0).label("used_sum"),
            func.coalesce(func.sum(CreditLimit.limit_amount), 0.0).label("limit_sum"),
        )
        .filter(CreditLimit.status == "Open")
        .group_by(CreditLimit.counterparty_id)
        .subquery()
    )

    rows = (
        db.query(
            Counterparty.id,
            Counterparty.legal_name,
            Counterparty.short_name,
            Counterparty.status,
            Counterparty.credit_health_score,
            Counterparty.country_domicile,
            Counterparty.country_risk,
            Counterparty.country_ppob,
            Counterparty.next_review_date,
            limit_summary.c.used_sum,
            limit_summary.c.limit_sum,
        )
        .outerjoin(limit_summary, limit_summary.c.counterparty_id == Counterparty.id)
        .filter(Counterparty.status != "Inactive")
        .all()
    )

    items = []
    for row in rows:
        limit_sum = float(row.limit_sum or 0.0)
        used_sum = float(row.used_sum or 0.0)
        items.append(
            {
                "id": row.id,
                "legal_name": row.legal_name,
                "short_name": row.short_name,
                "status": row.status,
                "credit_health_score": row.credit_health_score,
                "country_domicile": row.country_domicile,
                "country_risk": row.country_risk,
                "country_ppob": row.country_ppob,
                "next_review_date": _iso(row.next_review_date),
                "avg_utilisation_pct": round((used_sum / limit_sum * 100.0), 2) if limit_sum > 0 else 0.0,
            }
        )

    items.sort(key=lambda item: item.get("legal_name") or "")
    return items


def _build_heatmap_payload(db: Session) -> dict:
    from calculators.limit_utilisation import _colour_band
    from database.models import CreditLimit

    result_map = {}
    limits = (
        db.query(CreditLimit)
        .options(joinedload(CreditLimit.counterparty))
        .all()
    )
    for limit_row in limits:
        cp = limit_row.counterparty
        if cp is None or cp.status == "Inactive":
            continue

        bucket = result_map.setdefault(
            cp.id,
            {
                "id": cp.id,
                "name": cp.legal_name,
                "short_name": cp.short_name,
                "status": cp.status,
                "credit_health_score": cp.credit_health_score,
                "limits": [],
            },
        )
        limit_amount = _safe_float(limit_row.limit_amount)
        used_amount = _safe_float(limit_row.used_amount)
        pct = round((used_amount / limit_amount * 100.0) if limit_amount > 0 else 0.0, 2)
        bucket["limits"].append(
            {
                "limit_id": limit_row.id,
                "type": limit_row.limit_type,
                "kind": limit_row.limit_kind,
                "utilisation_pct": pct,
                "colour_band": _colour_band(pct),
                "status": limit_row.status,
                "currency": limit_row.currency,
                "limit_amount": round(limit_amount, 2),
                "used_amount": round(used_amount, 2),
            }
        )

    result = list(result_map.values())
    result.sort(key=lambda row: row["name"] or "")
    return {"counterparties": result}


def _build_reviews_due_dataset(db: Session, limit: int = 10) -> dict:
    from database.models import Counterparty

    now = _utcnow()
    soon_cutoff = now + timedelta(days=30)
    overdue = []
    upcoming = []

    counterparties = db.query(Counterparty).filter(Counterparty.status != "Inactive").all()
    for cp in counterparties:
        if not cp.next_review_date:
            continue

        item = {
            "counterparty_id": cp.id,
            "counterparty_name": cp.legal_name,
            "short_name": cp.short_name,
            "status": cp.status,
            "credit_health_score": cp.credit_health_score,
            "relationship_owner": cp.relationship_owner.full_name if cp.relationship_owner else None,
            "last_review_date": _iso(cp.last_review_date),
            "next_review_date": _iso(cp.next_review_date),
            "days_until_review": (cp.next_review_date.date() - now.date()).days,
        }
        if cp.next_review_date <= now:
            overdue.append(item)
        elif cp.next_review_date <= soon_cutoff:
            upcoming.append(item)

    overdue.sort(key=lambda row: (row["days_until_review"], row["counterparty_name"]))
    upcoming.sort(key=lambda row: (row["days_until_review"], row["counterparty_name"]))

    return {
        "counts": {
            "overdue": len(overdue),
            "due_within_30d": len(upcoming),
        },
        "overdue": overdue[:limit],
        "upcoming": upcoming[:limit],
    }


def _build_expiring_limits_dataset(db: Session, limit: int = 10, days: int = 30) -> dict:
    from calculators.limit_utilisation import _colour_band
    from database.models import CreditLimit

    now = _utcnow()
    cutoff = now + timedelta(days=days)
    rows = []
    limits = (
        db.query(CreditLimit)
        .filter(
            CreditLimit.status == "Open",
            CreditLimit.valid_to.isnot(None),
        )
        .all()
    )

    for limit_row in limits:
        if not (now <= limit_row.valid_to <= cutoff):
            continue
        limit_amount = _safe_float(limit_row.limit_amount)
        used_amount = _safe_float(limit_row.used_amount)
        utilisation_pct = round((used_amount / limit_amount * 100.0) if limit_amount > 0 else 0.0, 2)
        rows.append(
            {
                "limit_id": limit_row.id,
                "counterparty_id": limit_row.counterparty_id,
                "counterparty_name": limit_row.counterparty.legal_name if limit_row.counterparty else None,
                "limit_type": limit_row.limit_type,
                "limit_kind": limit_row.limit_kind,
                "internal_entity": limit_row.internal_entity,
                "product": limit_row.product,
                "currency": limit_row.currency or "USD",
                "limit_amount": round(limit_amount, 2),
                "used_amount": round(used_amount, 2),
                "utilisation_pct": utilisation_pct,
                "colour_band": _colour_band(utilisation_pct),
                "valid_from": _iso(limit_row.valid_from),
                "valid_to": _iso(limit_row.valid_to),
                "days_to_expiry": (limit_row.valid_to.date() - now.date()).days,
            }
        )

    rows.sort(key=lambda row: (row["days_to_expiry"], -(row["utilisation_pct"] or 0.0)))
    return {"days": days, "count": len(rows), "items": rows[:limit]}


def _build_breach_mix_dataset(db: Session, limit: int = 12) -> dict:
    from database.models import Excess

    rows = db.query(Excess).all()
    by_type: dict[str, int] = {}
    by_status: dict[str, int] = {}
    open_items = []

    for excess in rows:
        excess_type = excess.excess_type or "Unknown"
        status = excess.status or "Unknown"
        by_type[excess_type] = by_type.get(excess_type, 0) + 1
        by_status[status] = by_status.get(status, 0) + 1

        if status in ("Open", "Acknowledged", "Escalated"):
            open_items.append(
                {
                    "excess_id": excess.id,
                    "counterparty_id": excess.counterparty_id,
                    "counterparty_name": excess.counterparty.legal_name if excess.counterparty else None,
                    "limit_id": excess.limit_id,
                    "excess_type": excess_type,
                    "status": status,
                    "excess_amount": round(_safe_float(excess.excess_amount), 2),
                    "trade_ref": excess.trade_ref,
                    "assigned_to": excess.assigned_to.full_name if excess.assigned_to else None,
                    "excess_at": _iso(excess.excess_at_datetime),
                }
            )

    open_items.sort(key=lambda row: row["excess_at"] or "", reverse=True)

    return {
        "by_type": [{"label": key, "count": value} for key, value in sorted(by_type.items(), key=lambda item: (-item[1], item[0]))],
        "by_status": [{"label": key, "count": value} for key, value in sorted(by_status.items(), key=lambda item: (-item[1], item[0]))],
        "open_items": open_items[:limit],
    }


def _build_country_exposure_dataset(
    db: Session,
    limit: int = 10,
    summary: list[dict] | None = None,
    counterparties: dict | None = None,
) -> dict:
    from calculators.exposure import calc_total_exposure_summary
    from database.models import Counterparty

    summary = summary if summary is not None else calc_total_exposure_summary(db)
    counterparties = counterparties or {cp.id: cp for cp in db.query(Counterparty).all()}

    country_map: dict[str, dict] = {}
    for row in summary:
        cp = counterparties.get(row["counterparty_id"])
        country = None
        if cp:
            country = cp.country_risk or cp.country_domicile or cp.country_ppob
        country = country or "Unknown"
        bucket = country_map.setdefault(
            country,
            {
                "country": country,
                "counterparty_count": 0,
                "total_gross_exposure": 0.0,
                "total_net_exposure": 0.0,
            },
        )
        bucket["counterparty_count"] += 1
        bucket["total_gross_exposure"] += row["total_gross_exposure"]
        bucket["total_net_exposure"] += row["total_net_exposure"]

    rows = []
    for bucket in country_map.values():
        bucket["total_gross_exposure"] = round(bucket["total_gross_exposure"], 2)
        bucket["total_net_exposure"] = round(bucket["total_net_exposure"], 2)
        rows.append(bucket)

    rows.sort(key=lambda row: row["total_net_exposure"], reverse=True)
    return {"items": rows[:limit]}


def _build_top_exposures_dataset(
    db: Session,
    limit: int = 10,
    summary: list[dict] | None = None,
    counterparties: dict | None = None,
) -> dict:
    from calculators.exposure import calc_total_exposure_summary
    from database.models import Counterparty

    summary = summary if summary is not None else calc_total_exposure_summary(db)
    counterparties = counterparties or {cp.id: cp for cp in db.query(Counterparty).all()}

    rows = []
    for row in summary[:limit]:
        cp = counterparties.get(row["counterparty_id"])
        rows.append(
            {
                **row,
                "status": cp.status if cp else None,
                "country_risk": cp.country_risk if cp else None,
                "industry": cp.industry if cp else None,
                "credit_health_score": cp.credit_health_score if cp else None,
            }
        )
    return {"items": rows}


def _build_ratings_alerts_dataset(db: Session, limit: int = 10, stale_after_days: int = 365) -> dict:
    from database.models import CreditRating

    now = _utcnow()
    alerts = []
    ratings = db.query(CreditRating).filter(CreditRating.is_current == True).all()
    for rating in ratings:
        watch_status = (rating.watch_status or "").strip()
        watch_status_lower = watch_status.lower()
        age_days = (now - rating.rating_date).days if rating.rating_date else None
        alert_reason = None
        if watch_status_lower not in ("", "stable", "none"):
            alert_reason = f"watch:{watch_status_lower}"
        elif age_days is not None and age_days >= stale_after_days:
            alert_reason = "stale"

        if not alert_reason:
            continue

        alerts.append(
            {
                "rating_id": rating.id,
                "counterparty_id": rating.counterparty_id,
                "counterparty_name": rating.counterparty.legal_name if rating.counterparty else None,
                "agency": rating.agency,
                "rating_type": rating.rating_type,
                "rating": rating.rating,
                "watch_status": watch_status or "None",
                "rating_date": _iso(rating.rating_date),
                "age_days": age_days,
                "alert_reason": alert_reason,
            }
        )

    alerts.sort(
        key=lambda row: (
            0 if str(row["alert_reason"]).startswith("watch:negative") else 1,
            0 if str(row["alert_reason"]).startswith("watch:") else 1,
            -(row["age_days"] or 0),
            row["counterparty_name"] or "",
        )
    )
    return {"stale_after_days": stale_after_days, "count": len(alerts), "items": alerts[:limit]}


def _rating_exposure_band(rating_value: str | None) -> str:
    rating = str(rating_value or "").upper().strip()
    if not rating:
        return "Unrated"

    if rating.startswith(("AAA", "AA", "A1", "A2", "A3")) or rating.startswith("A"):
        return "A range and above"
    if rating.startswith(("BBB", "BAA")):
        return "BBB range"
    if rating.startswith(("BB", "BA")):
        return "BB range"
    if rating.startswith(("B",)):
        return "B range"
    if rating.startswith(("CCC", "CC", "C", "D", "CAA", "CA")):
        return "CCC and below"
    return rating_value or "Unrated"


def _build_rating_exposure_dataset(
    db: Session,
    summary: list[dict] | None = None,
) -> dict:
    from calculators.exposure import calc_total_exposure_summary
    from database.models import CreditRating

    summary = summary if summary is not None else calc_total_exposure_summary(db)
    current_ratings = (
        db.query(CreditRating)
        .filter(CreditRating.is_current == True)
        .order_by(CreditRating.counterparty_id.asc(), CreditRating.rating_date.desc(), CreditRating.id.desc())
        .all()
    )

    selected_by_counterparty = {}
    for rating in current_ratings:
        current = selected_by_counterparty.get(rating.counterparty_id)
        is_internal = str(rating.rating_type or "").lower() == "internal"
        current_is_internal = str(getattr(current, "rating_type", "") or "").lower() == "internal"
        if current is None or (is_internal and not current_is_internal):
            selected_by_counterparty[rating.counterparty_id] = rating

    buckets: dict[str, dict] = {}
    total_net_exposure = 0.0
    rated_net_exposure = 0.0
    for row in summary:
        net_exposure = _safe_float(row.get("total_net_exposure"))
        total_net_exposure += net_exposure
        rating = selected_by_counterparty.get(row.get("counterparty_id"))
        band = _rating_exposure_band(rating.rating if rating else None)
        bucket = buckets.setdefault(
            band,
            {
                "rating_band": band,
                "total_net_exposure": 0.0,
                "counterparty_count": 0,
                "ratings": {},
            },
        )
        bucket["total_net_exposure"] += net_exposure
        bucket["counterparty_count"] += 1
        if rating:
            rated_net_exposure += net_exposure
            bucket["ratings"][rating.rating] = bucket["ratings"].get(rating.rating, 0) + 1

    rows = []
    for bucket in buckets.values():
        bucket_total = round(bucket["total_net_exposure"], 2)
        rows.append(
            {
                "rating_band": bucket["rating_band"],
                "total_net_exposure": bucket_total,
                "counterparty_count": bucket["counterparty_count"],
                "pct_of_total": round((bucket_total / total_net_exposure * 100.0) if total_net_exposure else 0.0, 2),
                "ratings": [
                    {"rating": rating, "count": count}
                    for rating, count in sorted(bucket["ratings"].items(), key=lambda item: (-item[1], item[0]))
                ],
            }
        )

    rows.sort(key=lambda row: row["total_net_exposure"], reverse=True)
    return {
        "items": rows,
        "total_net_exposure": round(total_net_exposure, 2),
        "rated_net_exposure": round(rated_net_exposure, 2),
        "rated_pct": round((rated_net_exposure / total_net_exposure * 100.0) if total_net_exposure else 0.0, 2),
    }


def _build_reservation_expiries_dataset(db: Session, limit: int = 10, days: int = 7) -> dict:
    from database.models import LimitReservation

    now = _utcnow()
    cutoff = now + timedelta(days=days)
    rows = []
    reservations = (
        db.query(LimitReservation)
        .filter(
            LimitReservation.status == "Active",
            LimitReservation.expires_at.isnot(None),
        )
        .all()
    )

    for reservation in reservations:
        if not (now <= reservation.expires_at <= cutoff):
            continue
        limit_row = reservation.limit
        rows.append(
            {
                "reservation_id": reservation.id,
                "reservation_ref": reservation.reservation_ref,
                "status": reservation.status,
                "deal_ref": reservation.deal_ref,
                "amount": round(_safe_float(reservation.amount), 2),
                "expires_at": _iso(reservation.expires_at),
                "hours_to_expiry": round((reservation.expires_at - now).total_seconds() / 3600.0, 1),
                "reserved_by": reservation.reserved_by.full_name if reservation.reserved_by else None,
                "limit_id": reservation.limit_id,
                "counterparty_id": limit_row.counterparty_id if limit_row else None,
                "counterparty_name": (
                    limit_row.counterparty.legal_name
                    if limit_row and limit_row.counterparty
                    else None
                ),
                "currency": limit_row.currency if limit_row else "USD",
            }
        )

    rows.sort(key=lambda row: row["hours_to_expiry"])
    return {"days": days, "count": len(rows), "items": rows[:limit]}


def _build_pending_approvals_dataset(db: Session, limit: int = 10) -> dict:
    from database.models import Counterparty, CreditNote, CreditNoteApproval

    notes = (
        db.query(CreditNote)
        .options(
            joinedload(CreditNote.counterparty),
            joinedload(CreditNote.submitted_by),
            joinedload(CreditNote.approvals).joinedload(CreditNoteApproval.approver),
        )
        .filter(CreditNote.status.in_(("Submitted", "InReview")))
        .order_by(CreditNote.submitted_at.asc(), CreditNote.id.desc())
        .all()
    )

    now = _utcnow()
    items = []
    escalation_required = 0
    seniority_required = {"senior", "head"}
    for note in notes:
        approvals = note.approvals or []
        approved_count = len([row for row in approvals if row.decision == "Approved"])
        needs_escalation = bool(note.escalation_target_role) or str(note.required_min_seniority or "").lower() in seniority_required
        if needs_escalation:
            escalation_required += 1

        items.append(
            {
                "id": note.id,
                "title": note.title,
                "counterparty_id": note.counterparty_id,
                "counterparty_name": note.counterparty.legal_name if getattr(note, "counterparty", None) else None,
                "note_type": note.note_type,
                "recommendation": note.recommendation,
                "status": note.status,
                "required_approvals": int(note.required_approvals or 1),
                "approved_count": approved_count,
                "approval_progress": f"{approved_count}/{int(note.required_approvals or 1)}",
                "required_min_seniority": note.required_min_seniority,
                "four_eyes_required": bool(note.four_eyes_required),
                "escalation_target_role": note.escalation_target_role,
                "requested_limit_amount": round(_safe_float(note.requested_limit_amount), 2) if note.requested_limit_amount is not None else None,
                "currency": note.currency or "USD",
                "submitted_by_name": note.submitted_by.full_name if getattr(note, "submitted_by", None) else None,
                "submitted_at": _iso(note.submitted_at),
                "age_days": (now.date() - note.submitted_at.date()).days if note.submitted_at else None,
                "needs_escalation": needs_escalation,
            }
        )

    items.sort(
        key=lambda row: (
            0 if row["needs_escalation"] else 1,
            -(row["age_days"] or 0),
            row["counterparty_name"] or "",
        )
    )

    return {
        "count": len(items),
        "submitted_count": len([row for row in items if row["status"] == "Submitted"]),
        "in_review_count": len([row for row in items if row["status"] == "InReview"]),
        "escalation_required_count": escalation_required,
        "items": items[:limit],
    }


def _build_executive_workspace_payload(db: Session) -> dict:
    from calculators.exposure import calc_total_exposure_summary
    from database.models import Counterparty

    exposure_summary = calc_total_exposure_summary(db)
    counterparties = {cp.id: cp for cp in db.query(Counterparty).all()}

    return {
        "generated_at": _iso(_utcnow()),
        "kpis": _build_kpis(db),
        "datasets": {
            "reviews_due": _build_reviews_due_dataset(db, limit=5),
            "expiring_limits": _build_expiring_limits_dataset(db, limit=5, days=45),
            "country_exposure": _build_country_exposure_dataset(
                db,
                limit=5,
                summary=exposure_summary,
                counterparties=counterparties,
            ),
            "top_exposures": _build_top_exposures_dataset(
                db,
                limit=5,
                summary=exposure_summary,
                counterparties=counterparties,
            ),
            "rating_exposure": _build_rating_exposure_dataset(db, summary=exposure_summary),
            "ratings_alerts": _build_ratings_alerts_dataset(db, limit=5),
            "pending_approvals": _build_pending_approvals_dataset(db, limit=6),
        },
    }


def _cache_executive_workspace_payload(db: Session, payload: dict) -> dict:
    _store_persistent_json_cache(
        db,
        EXECUTIVE_WORKSPACE_CACHE_KEY,
        payload,
        "Pre-aggregated executive dashboard workspace snapshot",
    )
    db.commit()
    return _set_cached_payload(_EXECUTIVE_WORKSPACE_CACHE, payload, 120)


def _build_workspace_payload(db: Session) -> dict:
    from calculators.exposure import calc_total_exposure_summary
    from database.models import Counterparty

    exposure_summary = calc_total_exposure_summary(db)
    counterparties = {cp.id: cp for cp in db.query(Counterparty).all()}
    dashboard_counterparties = _build_dashboard_counterparty_dataset(db)
    heatmap_payload = _build_heatmap_payload(db)

    return {
        "generated_at": _iso(_utcnow()),
        "kpis": _build_kpis(db),
        "counterparties": dashboard_counterparties,
        "heatmap": heatmap_payload,
        "datasets": {
            "reviews_due": _build_reviews_due_dataset(db),
            "expiring_limits": _build_expiring_limits_dataset(db),
            "breach_mix": _build_breach_mix_dataset(db),
            "country_exposure": _build_country_exposure_dataset(
                db,
                summary=exposure_summary,
                counterparties=counterparties,
            ),
            "top_exposures": _build_top_exposures_dataset(
                db,
                summary=exposure_summary,
                counterparties=counterparties,
            ),
            "rating_exposure": _build_rating_exposure_dataset(db, summary=exposure_summary),
            "ratings_alerts": _build_ratings_alerts_dataset(db),
            "reservation_expiries": _build_reservation_expiries_dataset(db),
            "breach_timeline": _build_breach_timeline_data(db),
            "utilisation_hotspots": _build_top_utilisation_data(db),
            "pending_approvals": _build_pending_approvals_dataset(db),
        },
        "widget_catalog": [
            {"widget_id": "kpi_strip", "dataset_key": "kpis", "title": "Portfolio KPIs"},
            {"widget_id": "reviews_due", "dataset_key": "reviews_due", "title": "Reviews Due"},
            {"widget_id": "expiring_limits", "dataset_key": "expiring_limits", "title": "Expiring Limits"},
            {"widget_id": "breach_mix", "dataset_key": "breach_mix", "title": "Breach Mix"},
            {"widget_id": "country_exposure", "dataset_key": "country_exposure", "title": "Country Exposure"},
            {"widget_id": "top_exposures", "dataset_key": "top_exposures", "title": "Top Exposures"},
            {"widget_id": "rating_exposure", "dataset_key": "rating_exposure", "title": "Rating Exposure"},
            {"widget_id": "ratings_alerts", "dataset_key": "ratings_alerts", "title": "Ratings Alerts"},
            {"widget_id": "reservation_expiries", "dataset_key": "reservation_expiries", "title": "Reservation Expiries"},
            {"widget_id": "breach_timeline", "dataset_key": "breach_timeline", "title": "Breach Timeline"},
            {"widget_id": "utilisation_hotspots", "dataset_key": "utilisation_hotspots", "title": "Utilisation Hotspots"},
            {"widget_id": "open_breach_feed", "dataset_key": "breach_mix.open_items", "title": "Open Breach Feed"},
            {"widget_id": "pending_approvals", "dataset_key": "pending_approvals", "title": "Pending Approvals"},
        ],
    }


def _with_rating_exposure_dataset(db: Session, payload: dict | None) -> dict | None:
    if not isinstance(payload, dict):
        return payload
    datasets = payload.setdefault("datasets", {})
    if datasets.get("rating_exposure"):
        return payload
    try:
        datasets["rating_exposure"] = _build_rating_exposure_dataset(db)
    except Exception as exc:
        logger.warning("Could not append rating exposure dataset: %s", exc)
    return payload


def refresh_dashboard_snapshots(db: Session) -> dict:
    workspace_payload = _build_workspace_payload(db)
    heatmap_payload = workspace_payload.get("heatmap") or {"counterparties": []}
    counterparties_payload = workspace_payload.get("counterparties") or []

    _store_persistent_json_cache(
        db,
        DASHBOARD_WORKSPACE_CACHE_KEY,
        workspace_payload,
        "Pre-aggregated dashboard workspace snapshot",
    )
    _store_persistent_json_cache(
        db,
        DASHBOARD_HEATMAP_CACHE_KEY,
        heatmap_payload,
        "Pre-aggregated dashboard heatmap snapshot",
    )
    _store_persistent_json_cache(
        db,
        DASHBOARD_COUNTERPARTIES_CACHE_KEY,
        counterparties_payload,
        "Pre-aggregated dashboard counterparty summary snapshot",
    )
    db.commit()

    _set_cached_payload(_WORKSPACE_CACHE, workspace_payload, 60)
    _set_cached_payload(_HEATMAP_CACHE, heatmap_payload, 60)
    _set_cached_payload(_COUNTERPARTY_CACHE, counterparties_payload, 60)

    workspace_kpis = workspace_payload.get("kpis") or {}
    if workspace_kpis:
        _set_cached_payload(
            _KPI_CACHE,
            {
                "open_breaches": workspace_kpis.get("open_breaches"),
                "avg_utilisation_pct": workspace_kpis.get("avg_utilisation_pct"),
                "watchlist_count": workspace_kpis.get("watchlist_count"),
                "predeal_today": workspace_kpis.get("predeal_today"),
                "total_gross_exposure": workspace_kpis.get("total_gross_exposure"),
                "total_net_exposure": workspace_kpis.get("total_net_exposure"),
                "credit_health_avg": workspace_kpis.get("credit_health_avg"),
            },
            60,
        )

    return {
        "workspace": workspace_payload,
        "heatmap": heatmap_payload,
        "counterparties": counterparties_payload,
    }


@router.get("/kpis")
async def get_kpis(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Dashboard KPI summary."""
    try:
        now = _utcnow()
        cached_payload = _KPI_CACHE.get("payload")
        expires_at = _KPI_CACHE.get("expires_at")
        if cached_payload is not None and expires_at is not None and now < expires_at:
            return cached_payload

        cached_workspace = _load_persistent_json_cache(
            db,
            DASHBOARD_WORKSPACE_CACHE_KEY,
            DASHBOARD_SNAPSHOT_TTL_SECONDS,
        )
        if cached_workspace and cached_workspace.get("kpis"):
            workspace_kpis = cached_workspace["kpis"]
            payload = {
                "open_breaches": workspace_kpis.get("open_breaches"),
                "avg_utilisation_pct": workspace_kpis.get("avg_utilisation_pct"),
                "watchlist_count": workspace_kpis.get("watchlist_count"),
                "predeal_today": workspace_kpis.get("predeal_today"),
                "total_gross_exposure": workspace_kpis.get("total_gross_exposure"),
                "total_net_exposure": workspace_kpis.get("total_net_exposure"),
                "credit_health_avg": workspace_kpis.get("credit_health_avg"),
            }
            _KPI_CACHE["payload"] = payload
            _KPI_CACHE["expires_at"] = now + timedelta(seconds=30)
            return payload

        kpis = _build_kpis(db)
        payload = {
            "open_breaches": kpis["open_breaches"],
            "avg_utilisation_pct": kpis["avg_utilisation_pct"],
            "watchlist_count": kpis["watchlist_count"],
            "predeal_today": kpis["predeal_today"],
            "total_gross_exposure": kpis["total_gross_exposure"],
            "total_net_exposure": kpis["total_net_exposure"],
            "credit_health_avg": kpis["credit_health_avg"],
        }
        _KPI_CACHE["payload"] = payload
        _KPI_CACHE["expires_at"] = now + timedelta(seconds=30)
        return payload
    except Exception as exc:
        logger.error("get_kpis error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/heatmap")
async def get_heatmap(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Utilisation heatmap: each counterparty with their limits colour-banded."""
    try:
        cached_payload = _get_cached_payload(_HEATMAP_CACHE)
        if cached_payload is not None:
            return cached_payload
        persistent_payload = _load_persistent_json_cache(
            db,
            DASHBOARD_HEATMAP_CACHE_KEY,
            DASHBOARD_SNAPSHOT_TTL_SECONDS,
        )
        if persistent_payload is not None:
            return _set_cached_payload(_HEATMAP_CACHE, persistent_payload, 60)
        snapshots = refresh_dashboard_snapshots(db)
        return snapshots["heatmap"]
    except Exception as exc:
        logger.error("get_heatmap error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/breach-timeline")
async def breach_timeline(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Last 30 days breach count per day."""
    try:
        return _build_breach_timeline_data(db, days=30)
    except Exception as exc:
        logger.error("breach_timeline error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/top-utilisation")
async def top_utilisation(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Top 10 limits by utilisation percentage."""
    try:
        return _build_top_utilisation_data(db, limit=10)
    except Exception as exc:
        logger.error("top_utilisation error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/workspace")
async def get_dashboard_workspace(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Aggregated configurable-dashboard payload with KPIs and supporting datasets."""
    try:
        cached_payload = _get_cached_payload(_WORKSPACE_CACHE)
        if cached_payload is not None:
            return _with_rating_exposure_dataset(db, cached_payload)
        persistent_payload = _load_persistent_json_cache(
            db,
            DASHBOARD_WORKSPACE_CACHE_KEY,
            DASHBOARD_SNAPSHOT_TTL_SECONDS,
        )
        if persistent_payload is not None:
            return _set_cached_payload(_WORKSPACE_CACHE, _with_rating_exposure_dataset(db, persistent_payload), 60)
        return refresh_dashboard_snapshots(db)["workspace"]
    except Exception as exc:
        logger.error("get_dashboard_workspace error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/executive-workspace")
async def get_executive_dashboard_workspace(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Executive-friendly dashboard payload with lighter oversight datasets."""
    try:
        cached_payload = _get_cached_payload(_EXECUTIVE_WORKSPACE_CACHE)
        if cached_payload is not None:
            return _with_rating_exposure_dataset(db, cached_payload)
        persistent_executive = _load_persistent_json_cache(
            db,
            EXECUTIVE_WORKSPACE_CACHE_KEY,
            DASHBOARD_SNAPSHOT_TTL_SECONDS,
        )
        if persistent_executive is not None:
            return _set_cached_payload(_EXECUTIVE_WORKSPACE_CACHE, _with_rating_exposure_dataset(db, persistent_executive), 120)

        cached_payload = _load_persistent_json_cache(
            db,
            DASHBOARD_WORKSPACE_CACHE_KEY,
            DASHBOARD_SNAPSHOT_TTL_SECONDS,
        )
        if cached_payload:
            payload = {
                "generated_at": cached_payload.get("generated_at"),
                "kpis": cached_payload.get("kpis") or {},
                "datasets": {
                    "reviews_due": (cached_payload.get("datasets") or {}).get("reviews_due") or {},
                    "expiring_limits": (cached_payload.get("datasets") or {}).get("expiring_limits") or {},
                    "country_exposure": (cached_payload.get("datasets") or {}).get("country_exposure") or {},
                    "top_exposures": (cached_payload.get("datasets") or {}).get("top_exposures") or {},
                    "rating_exposure": (cached_payload.get("datasets") or {}).get("rating_exposure") or _build_rating_exposure_dataset(db),
                    "ratings_alerts": (cached_payload.get("datasets") or {}).get("ratings_alerts") or {},
                    "pending_approvals": _build_pending_approvals_dataset(db, limit=6),
                },
            }
            return _cache_executive_workspace_payload(db, payload)
        return _cache_executive_workspace_payload(db, _build_executive_workspace_payload(db))
    except Exception as exc:
        logger.error("get_executive_dashboard_workspace error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/refresh-cache")
async def refresh_dashboard_cache(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Rebuild dashboard pre-aggregated snapshots immediately."""
    try:
        snapshots = refresh_dashboard_snapshots(db)
        return {
            "refreshed": True,
            "generated_at": snapshots["workspace"].get("generated_at"),
            "workspace_bytes": len(json.dumps(snapshots["workspace"])),
            "heatmap_counterparties": len((snapshots["heatmap"] or {}).get("counterparties", [])),
            "counterparties": len(snapshots["counterparties"] or []),
        }
    except Exception as exc:
        db.rollback()
        logger.error("refresh_dashboard_cache error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/config")
async def get_dashboard_config(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return the authenticated user's dashboard workspace config."""
    try:
        user_row = _fetch_user_layout_row(db, current_user["id"])
        config, is_default = _load_dashboard_config(user_row.dashboard_layout)
        return {
            "user_id": current_user["id"],
            "config": config,
            "is_default": is_default,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("get_dashboard_config error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.put("/config")
async def save_dashboard_config(
    layout: dict,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Persist the authenticated user's dashboard workspace config."""
    if not isinstance(layout, dict):
        raise HTTPException(status_code=400, detail="Dashboard config must be a JSON object")

    try:
        user_row = _fetch_user_layout_row(db, current_user["id"])
        merged_layout = _deep_merge(_default_dashboard_config(), layout)
        user_row.dashboard_layout = json.dumps(merged_layout)
        db.commit()
        return {
            "user_id": current_user["id"],
            "saved": True,
            "config": merged_layout,
        }
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        logger.error("save_dashboard_config error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/demo-seed")
async def seed_dashboard_demo(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Seed showcase dashboard data for richer demo visuals."""
    from database.seed.seed_all import run_seed
    from database.seed.seed_dashboard_showcase import seed_dashboard_showcase
    from database.seed.seed_group_umbrella_demo import seed_group_umbrella_demo

    try:
        run_seed(db)
        umbrella_result = seed_group_umbrella_demo(db)
        showcase_result = seed_dashboard_showcase(db)
        return {
            "saved": True,
            "message": "Dashboard showcase data is ready.",
            "umbrella_demo": umbrella_result,
            "showcase": showcase_result,
        }
    except Exception as exc:
        db.rollback()
        logger.error("seed_dashboard_demo error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/morning-brief")
async def morning_brief(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return cached morning brief from app_config, or a fallback message."""
    from database.models import AppConfig

    try:
        row = db.query(AppConfig).filter(AppConfig.key == "ai.morning_brief_cache").first()
        if row and row.value:
            return {
                "brief": row.value,
                "cached": True,
                "updated_at": str(row.updated_at) if row.updated_at else None,
            }
    except Exception as exc:
        logger.warning("morning_brief cache read failed: %s", exc)

    return {
        "brief": (
            "Morning brief not yet generated. "
            "The daily brief is produced at 07:45 UTC by the AI scheduler job. "
            "Use POST /api/ai-assist/morning-brief to generate on demand."
        ),
        "cached": False,
        "updated_at": None,
    }
