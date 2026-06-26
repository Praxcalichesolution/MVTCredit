"""
Map-ready Atlas Credit calculations.

The current Credit schema has live exposure, limit, counterparty, and manual
trade data, but it does not yet store canonical Atlas delivery point IDs on
exposure rows. These helpers keep financial values live where available and
label the deterministic location mapping as demo-backed.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session


ATLAS_LOCATIONS = [
    {
        "location_id": "loc_hsc",
        "location_name": "Houston Ship Channel",
        "region_id": "gulf_coast",
        "region_name": "Gulf Coast",
        "lat": 29.735,
        "lon": -95.265,
        "products": ["Natural Gas", "Gas", "Power"],
    },
    {
        "location_id": "loc_henry_hub",
        "location_name": "Henry Hub",
        "region_id": "gulf_coast",
        "region_name": "Gulf Coast",
        "lat": 29.86,
        "lon": -91.05,
        "products": ["Natural Gas", "Gas"],
    },
    {
        "location_id": "loc_cushing",
        "location_name": "Cushing",
        "region_id": "midcontinent",
        "region_name": "Midcontinent",
        "lat": 35.985,
        "lon": -96.766,
        "products": ["Crude", "Oil", "NGL"],
    },
    {
        "location_id": "loc_chicago",
        "location_name": "Chicago Citygate",
        "region_id": "midwest",
        "region_name": "Midwest",
        "lat": 41.878,
        "lon": -87.63,
        "products": ["Power", "Natural Gas", "Gas"],
    },
    {
        "location_id": "loc_transco_z6",
        "location_name": "Transco Zone 6",
        "region_id": "northeast",
        "region_name": "Northeast",
        "lat": 40.7128,
        "lon": -74.006,
        "products": ["Power", "Natural Gas", "Gas"],
    },
    {
        "location_id": "loc_waha",
        "location_name": "Waha",
        "region_id": "west_texas",
        "region_name": "West Texas",
        "lat": 31.22,
        "lon": -103.58,
        "products": ["Natural Gas", "Gas"],
    },
    {
        "location_id": "loc_aeco",
        "location_name": "AECO",
        "region_id": "canada",
        "region_name": "Canada",
        "lat": 51.05,
        "lon": -114.07,
        "products": ["Natural Gas", "Gas", "Power"],
    },
    {
        "location_id": "loc_rotterdam",
        "location_name": "Rotterdam",
        "region_id": "europe",
        "region_name": "Europe",
        "lat": 51.924,
        "lon": 4.477,
        "products": ["Crude", "Oil", "Natural Gas", "Power"],
    },
    {
        "location_id": "loc_singapore",
        "location_name": "Singapore Jurong",
        "region_id": "asia_pacific",
        "region_name": "Asia Pacific",
        "lat": 1.333,
        "lon": 103.72,
        "products": ["LNG", "Natural Gas", "Oil", "Power"],
    },
]

COUNTRY_REGION = {
    "US": "gulf_coast",
    "USA": "gulf_coast",
    "CA": "canada",
    "CAN": "canada",
    "MX": "gulf_coast",
    "GB": "europe",
    "UK": "europe",
    "NL": "europe",
    "DE": "europe",
    "FR": "europe",
    "BE": "europe",
    "ES": "europe",
    "IT": "europe",
    "SG": "asia_pacific",
    "CN": "asia_pacific",
    "JP": "asia_pacific",
    "AU": "asia_pacific",
}

DEMO_SOURCE_NOTE = (
    "Live Credit exposure/limit values are mapped to deterministic demo Atlas "
    "locations because credit exposure rows do not yet store physical delivery "
    "or receipt point identifiers."
)


def _now() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _float(value: Any) -> float:
    try:
        return float(value or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _status(utilisation_pct: float, concentration_pct: float = 0.0) -> tuple[str, str]:
    if utilisation_pct >= 100 or concentration_pct >= 40:
        return "breach", "high"
    if utilisation_pct >= 75 or concentration_pct >= 25:
        return "watch", "medium"
    return "healthy", "low"


def _location_for(country: str | None = None, product: str | None = None, seed: int = 0) -> dict[str, Any]:
    normalized_country = (country or "").upper()
    region_id = COUNTRY_REGION.get(normalized_country)
    product_text = (product or "").lower()
    candidates = ATLAS_LOCATIONS
    if region_id:
        candidates = [loc for loc in candidates if loc["region_id"] == region_id] or ATLAS_LOCATIONS
    if product_text:
        product_candidates = [
            loc for loc in candidates
            if any(token.lower() in product_text or product_text in token.lower() for token in loc["products"])
        ]
        if product_candidates:
            candidates = product_candidates
    return candidates[seed % len(candidates)]


def _limit_map(db: Session) -> dict[int, float]:
    from database.models import CreditLimit

    rows = (
        db.query(
            CreditLimit.counterparty_id,
            func.coalesce(func.sum(CreditLimit.limit_amount), 0.0).label("limit_amount"),
        )
        .filter(CreditLimit.status == "Open")
        .group_by(CreditLimit.counterparty_id)
        .all()
    )
    return {int(row.counterparty_id): _float(row.limit_amount) for row in rows}


def _exposure_rows(db: Session) -> list[Any]:
    from database.models import Counterparty, Exposure

    return (
        db.query(
            Counterparty.id.label("counterparty_id"),
            Counterparty.legal_name.label("counterparty_name"),
            Counterparty.short_name.label("short_name"),
            Counterparty.country_risk.label("country_risk"),
            Counterparty.country_domicile.label("country_domicile"),
            Counterparty.country_ppob.label("country_ppob"),
            Counterparty.status.label("counterparty_status"),
            func.coalesce(func.sum(Exposure.total_net_exposure), 0.0).label("exposure"),
            func.coalesce(func.sum(Exposure.total_gross_exposure), 0.0).label("gross_exposure"),
            func.max(Exposure.as_of_datetime).label("as_of_datetime"),
            func.count(Exposure.id).label("exposure_rows"),
        )
        .join(Exposure, Exposure.counterparty_id == Counterparty.id)
        .group_by(
            Counterparty.id,
            Counterparty.legal_name,
            Counterparty.short_name,
            Counterparty.country_risk,
            Counterparty.country_domicile,
            Counterparty.country_ppob,
            Counterparty.status,
        )
        .all()
    )


def _manual_trade_rows(db: Session) -> list[Any]:
    from database.models import Counterparty, ManualTrade

    return (
        db.query(ManualTrade, Counterparty)
        .join(Counterparty, ManualTrade.counterparty_id == Counterparty.id)
        .filter(ManualTrade.status == "Active")
        .order_by(ManualTrade.trade_date.desc(), ManualTrade.id.desc())
        .all()
    )


def _demo_counterparty_records(limit_map: dict[int, float]) -> list[dict[str, Any]]:
    samples = [
        (1, "Northstar Utilities", "Power", "US", 14200000, 20000000),
        (2, "GulfLink Energy", "Natural Gas", "US", 18800000, 18000000),
        (3, "Rotterdam Trading BV", "Crude", "NL", 9200000, 16000000),
        (4, "Pacific LNG Supply", "LNG", "SG", 7600000, 12000000),
    ]
    rows = []
    total = sum(item[4] for item in samples)
    for idx, name, product, country, exposure, default_limit in samples:
        loc = _location_for(country, product, idx)
        limit_amount = limit_map.get(idx, default_limit)
        util = exposure / limit_amount * 100 if limit_amount else 0.0
        conc = exposure / total * 100 if total else 0.0
        status, severity = _status(util, conc)
        rows.append(_base_record(
            id=f"demo_cp_{idx}",
            feature_id="F-02",
            layer_key="credit_counterparty_heat",
            object_type="counterparty",
            name=name,
            counterparty_id=idx,
            counterparty_name=name,
            location=loc,
            exposure=exposure,
            limit_amount=limit_amount,
            utilisation_pct=util,
            concentration_pct=conc,
            status=status,
            severity=severity,
            is_demo=True,
            detail={
                "product": product,
                "deal_count": 2 + idx,
                "demo_reason": "No live exposure rows were available, so seeded Atlas Credit sample records are returned.",
            },
        ))
    return rows


def _base_record(
    *,
    id: str,
    feature_id: str,
    layer_key: str,
    object_type: str,
    name: str,
    location: dict[str, Any],
    exposure: float,
    limit_amount: float,
    utilisation_pct: float,
    concentration_pct: float = 0.0,
    status: str,
    severity: str,
    is_demo: bool,
    counterparty_id: int | None = None,
    counterparty_name: str | None = None,
    detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "id": id,
        "feature_id": feature_id,
        "layer_key": layer_key,
        "object_type": object_type,
        "name": name,
        "counterparty_id": counterparty_id,
        "counterparty_name": counterparty_name,
        "location_id": location["location_id"],
        "location_name": location["location_name"],
        "region_id": location["region_id"],
        "region_name": location["region_name"],
        "lat": location.get("lat"),
        "lon": location.get("lon"),
        "exposure": round(_float(exposure), 2),
        "limit_amount": round(_float(limit_amount), 2),
        "utilisation_pct": round(_float(utilisation_pct), 2),
        "concentration_pct": round(_float(concentration_pct), 2),
        "status": status,
        "severity": severity,
        "source_system": "MVT Credit + Atlas demo location mapping",
        "source_timestamp": _now(),
        "is_demo": bool(is_demo),
        "detail": detail or {},
    }


def get_counterparty_heat(db: Session) -> dict[str, Any]:
    limit_map = _limit_map(db)
    rows = _exposure_rows(db)
    total_exposure = sum(abs(_float(row.exposure)) for row in rows)
    records: list[dict[str, Any]] = []

    for index, row in enumerate(rows):
        country = row.country_risk or row.country_domicile or row.country_ppob
        loc = _location_for(country=country, seed=int(row.counterparty_id or index))
        exposure = abs(_float(row.exposure))
        limit_amount = limit_map.get(int(row.counterparty_id), 0.0)
        utilisation = exposure / limit_amount * 100 if limit_amount else 0.0
        concentration = exposure / total_exposure * 100 if total_exposure else 0.0
        status, severity = _status(utilisation, concentration)
        records.append(_base_record(
            id=f"cp_{row.counterparty_id}_{loc['location_id']}",
            feature_id="F-02",
            layer_key="credit_counterparty_heat",
            object_type="counterparty",
            name=row.short_name or row.counterparty_name,
            counterparty_id=int(row.counterparty_id),
            counterparty_name=row.counterparty_name,
            location=loc,
            exposure=exposure,
            limit_amount=limit_amount,
            utilisation_pct=utilisation,
            concentration_pct=concentration,
            status=status,
            severity=severity,
            is_demo=True,
            detail={
                "country_risk": country,
                "counterparty_status": row.counterparty_status,
                "exposure_rows": int(row.exposure_rows or 0),
                "gross_exposure": round(_float(row.gross_exposure), 2),
                "mapping_note": DEMO_SOURCE_NOTE,
            },
        ))

    if not records:
        records = _demo_counterparty_records(limit_map)

    records.sort(key=lambda item: item["exposure"], reverse=True)
    return {
        "feature_id": "F-02",
        "layer_key": "credit_counterparty_heat",
        "source_timestamp": _now(),
        "is_demo": True,
        "mapping_note": DEMO_SOURCE_NOTE,
        "items": records,
        "count": len(records),
    }


def get_obligation_exposure(db: Session) -> dict[str, Any]:
    from database.models import Exposure

    limit_map = _limit_map(db)
    records: list[dict[str, Any]] = []
    source_exposures = {
        str(source): _float(amount)
        for source, amount in db.query(
            Exposure.source,
            func.coalesce(func.sum(Exposure.total_net_exposure), 0.0),
        )
        .filter(Exposure.source.like("ManualTrade:%"))
        .group_by(Exposure.source)
        .all()
    }

    for trade, counterparty in _manual_trade_rows(db):
        source_key = f"ManualTrade:{trade.id}"
        exposure = abs(source_exposures.get(source_key, _float(trade.current_mtm)))
        country = counterparty.country_risk or counterparty.country_domicile or counterparty.country_ppob
        loc = _location_for(country=country, product=trade.product, seed=int(trade.id or 0))
        limit_amount = limit_map.get(int(trade.counterparty_id), 0.0)
        utilisation = exposure / limit_amount * 100 if limit_amount else 0.0
        status, severity = _status(utilisation)
        obligation_id = trade.external_trade_ref or f"ManualTrade:{trade.id}"
        records.append(_base_record(
            id=f"obligation_{trade.id}_{loc['location_id']}",
            feature_id="F-21",
            layer_key="credit_obligation_exposure",
            object_type="obligation",
            name=obligation_id,
            counterparty_id=int(trade.counterparty_id),
            counterparty_name=counterparty.legal_name,
            location=loc,
            exposure=exposure,
            limit_amount=limit_amount,
            utilisation_pct=utilisation,
            concentration_pct=0,
            status=status,
            severity=severity,
            is_demo=True,
            detail={
                "physical_obligation_ids": [obligation_id],
                "trade_id": trade.id,
                "trade_type": trade.trade_type,
                "direction": trade.direction,
                "product": trade.product,
                "notional_volume": _float(trade.notional_volume),
                "volume_unit": trade.volume_unit,
                "delivery_start": trade.delivery_start.isoformat() if trade.delivery_start else None,
                "delivery_end": trade.delivery_end.isoformat() if trade.delivery_end else None,
                "mapping_note": DEMO_SOURCE_NOTE,
            },
        ))

    if not records:
        for index, item in enumerate(get_counterparty_heat(db)["items"][:6]):
            obligation_id = f"DEMO-OBL-{index + 1:03d}"
            detail = dict(item.get("detail") or {})
            detail.update({
                "physical_obligation_ids": [obligation_id],
                "product": detail.get("product") or "Power",
                "delivery_start": None,
                "delivery_end": None,
                "demo_reason": "No active manual trades were available to link, so demo obligation IDs are provided.",
                "mapping_note": DEMO_SOURCE_NOTE,
            })
            clone = dict(item)
            clone.update({
                "id": f"demo_obligation_{index + 1}",
                "feature_id": "F-21",
                "layer_key": "credit_obligation_exposure",
                "object_type": "obligation",
                "name": obligation_id,
                "detail": detail,
            })
            records.append(clone)

    records.sort(key=lambda item: item["exposure"], reverse=True)
    return {
        "feature_id": "F-21",
        "layer_key": "credit_obligation_exposure",
        "source_timestamp": _now(),
        "is_demo": True,
        "mapping_note": DEMO_SOURCE_NOTE,
        "items": records,
        "count": len(records),
    }


def get_limit_utilization(db: Session) -> dict[str, Any]:
    aggregates: dict[str, dict[str, Any]] = {}
    source_items = get_counterparty_heat(db)["items"]
    obligation_lookup: dict[str, list[str]] = defaultdict(list)
    for item in get_obligation_exposure(db)["items"]:
        obligation_lookup[item["location_id"]].extend(item.get("detail", {}).get("physical_obligation_ids") or [])

    for item in source_items:
        location_id = item["location_id"]
        if location_id not in aggregates:
            aggregates[location_id] = {
                "location": {
                    "location_id": item["location_id"],
                    "location_name": item["location_name"],
                    "region_id": item["region_id"],
                    "region_name": item["region_name"],
                    "lat": item["lat"],
                    "lon": item["lon"],
                },
                "exposure": 0.0,
                "limit": 0.0,
                "counterparties": [],
            }
        bucket = aggregates[location_id]
        bucket["exposure"] += _float(item["exposure"])
        bucket["limit"] += _float(item["limit_amount"])
        bucket["counterparties"].append({
            "counterparty_id": item.get("counterparty_id"),
            "counterparty_name": item.get("counterparty_name") or item.get("name"),
            "exposure": item.get("exposure"),
            "status": item.get("status"),
        })

    records = []
    total_exposure = sum(_float(item["exposure"]) for item in aggregates.values())
    for location_id, bucket in aggregates.items():
        loc = bucket["location"]
        exposure = bucket["exposure"]
        limit_amount = bucket["limit"]
        utilisation = exposure / limit_amount * 100 if limit_amount else 0.0
        concentration = exposure / total_exposure * 100 if total_exposure else 0.0
        status, severity = _status(utilisation, concentration)
        records.append(_base_record(
            id=f"point_{location_id}",
            feature_id="F-22",
            layer_key="credit_limit_utilization_points",
            object_type="point",
            name=loc["location_name"],
            location=loc,
            exposure=exposure,
            limit_amount=limit_amount,
            utilisation_pct=utilisation,
            concentration_pct=concentration,
            status=status,
            severity=severity,
            is_demo=True,
            detail={
                "related_counterparties": bucket["counterparties"],
                "physical_obligation_ids": sorted(set(obligation_lookup.get(location_id, []))),
                "gauge_label": f"{round(utilisation, 1)}% utilized",
                "mapping_note": DEMO_SOURCE_NOTE,
            },
        ))

    records.sort(key=lambda item: item["utilisation_pct"], reverse=True)
    return {
        "feature_id": "F-22",
        "layer_key": "credit_limit_utilization_points",
        "source_timestamp": _now(),
        "is_demo": True,
        "mapping_note": DEMO_SOURCE_NOTE,
        "items": records,
        "count": len(records),
    }


def get_regional_concentration(db: Session) -> dict[str, Any]:
    point_items = get_limit_utilization(db)["items"]
    aggregates: dict[str, dict[str, Any]] = {}
    for item in point_items:
        region_id = item["region_id"]
        if region_id not in aggregates:
            aggregates[region_id] = {
                "region_id": region_id,
                "region_name": item["region_name"],
                "exposure": 0.0,
                "limit": 0.0,
                "points": [],
                "counterparties": [],
            }
        bucket = aggregates[region_id]
        bucket["exposure"] += _float(item["exposure"])
        bucket["limit"] += _float(item["limit_amount"])
        bucket["points"].append({
            "location_id": item["location_id"],
            "location_name": item["location_name"],
            "utilisation_pct": item["utilisation_pct"],
            "status": item["status"],
        })
        bucket["counterparties"].extend(item.get("detail", {}).get("related_counterparties") or [])

    total_exposure = sum(_float(row["exposure"]) for row in aggregates.values())
    records = []
    for index, bucket in enumerate(aggregates.values()):
        loc = next((l for l in ATLAS_LOCATIONS if l["region_id"] == bucket["region_id"]), ATLAS_LOCATIONS[index % len(ATLAS_LOCATIONS)])
        exposure = bucket["exposure"]
        limit_amount = bucket["limit"]
        utilisation = exposure / limit_amount * 100 if limit_amount else 0.0
        concentration = exposure / total_exposure * 100 if total_exposure else 0.0
        status, severity = _status(utilisation, concentration)
        records.append(_base_record(
            id=f"region_{bucket['region_id']}",
            feature_id="F-23",
            layer_key="credit_regional_concentration",
            object_type="region",
            name=bucket["region_name"],
            location={**loc, "location_id": bucket["region_id"], "location_name": bucket["region_name"]},
            exposure=exposure,
            limit_amount=limit_amount,
            utilisation_pct=utilisation,
            concentration_pct=concentration,
            status=status,
            severity=severity,
            is_demo=True,
            detail={
                "thresholds": {
                    "healthy": "Utilization below 75% and concentration below 25%",
                    "watch": "Utilization at/above 75% or concentration at/above 25%",
                    "breach": "Utilization at/above 100% or concentration at/above 40%",
                },
                "points": bucket["points"],
                "related_counterparties": bucket["counterparties"],
                "mapping_note": DEMO_SOURCE_NOTE,
            },
        ))

    records.sort(key=lambda item: (item["status"] != "breach", item["status"] != "watch", -item["concentration_pct"]))
    return {
        "feature_id": "F-23",
        "layer_key": "credit_regional_concentration",
        "source_timestamp": _now(),
        "is_demo": True,
        "mapping_note": DEMO_SOURCE_NOTE,
        "items": records,
        "count": len(records),
    }


def get_atlas_credit_summary(db: Session) -> dict[str, Any]:
    counterparty_heat = get_counterparty_heat(db)
    obligations = get_obligation_exposure(db)
    point_utilization = get_limit_utilization(db)
    regional = get_regional_concentration(db)

    points = point_utilization["items"]
    regions = regional["items"]
    total_exposure = sum(_float(item["exposure"]) for item in points)
    total_limit = sum(_float(item["limit_amount"]) for item in points)
    utilisation = total_exposure / total_limit * 100 if total_limit else 0.0
    obligation_linked = sum(_float(item["exposure"]) for item in obligations["items"])
    breached = [item for item in points + counterparty_heat["items"] if item["status"] == "breach"]
    watch_regions = [item for item in regions if item["status"] == "watch"]

    return {
        "feature_ids": ["F-02", "F-21", "F-22", "F-23"],
        "layer_key": "atlas_credit_summary",
        "source_timestamp": _now(),
        "source_system": "MVT Credit",
        "is_demo": True,
        "data_state": "mixed",
        "mapping_note": DEMO_SOURCE_NOTE,
        "summary": {
            "total_exposure": round(total_exposure, 2),
            "total_limit": round(total_limit, 2),
            "weighted_utilisation_pct": round(utilisation, 2),
            "watch_regions": len(watch_regions),
            "breached_counterparties_or_points": len(breached),
            "obligation_linked_exposure": round(obligation_linked, 2),
            "region_count": len(regions),
            "point_count": len(points),
            "counterparty_count": len(counterparty_heat["items"]),
        },
        "counterparty_heat": counterparty_heat["items"],
        "obligation_exposure": obligations["items"],
        "limit_utilization": points,
        "regional_concentration": regions,
    }
