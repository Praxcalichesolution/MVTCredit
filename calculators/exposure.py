"""
calculators/exposure.py — Pure Python exposure calculations.
No HTTP, no AI. All amounts as float.
"""
import logging
from typing import Dict, Iterable, List, Optional

log = logging.getLogger("mvt_credit.calculators")


def calc_gross_exposure(counterparty_id: int, db) -> float:
    """Sum all positive gross_mtm across all exposure rows for this counterparty."""
    from database.models import Exposure

    rows = db.query(Exposure).filter(Exposure.counterparty_id == counterparty_id).all()
    total = sum(float(r.gross_mtm or 0.0) for r in rows if (r.gross_mtm or 0.0) > 0)
    return round(total, 2)


def calc_net_exposure(counterparty_id: int, db) -> float:
    """Net exposure: gross_mtm minus netting benefit if counterparty has ISDA and netting_type != 'None'.

    For domestic counterparties: full netting if netting_type='Domestic'
    For international: full netting if netting_type='International'
    In practice we just sum net_mtm from the exposure rows (already computed per row).
    """
    from database.models import Exposure, Counterparty

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    rows = db.query(Exposure).filter(Exposure.counterparty_id == counterparty_id).all()

    if cp and cp.isda_signed and cp.netting_type not in (None, "None", ""):
        # Use pre-computed net_mtm
        total = sum(float(r.net_mtm or 0.0) for r in rows)
    else:
        # No netting benefit — net equals gross
        total = sum(float(r.gross_mtm or 0.0) for r in rows)

    return round(total, 2)


def calc_country_risk(country: str, basis: str, db) -> float:
    """Sum net exposure for all counterparties matching the country on the given basis.

    basis='domicile' -> country_domicile = country
    basis='risk'     -> country_risk = country
    basis='ppob'     -> country_ppob = country
    """
    from database.models import Counterparty

    query = db.query(Counterparty)
    if basis == "domicile":
        query = query.filter(Counterparty.country_domicile == country)
    elif basis == "risk":
        query = query.filter(Counterparty.country_risk == country)
    elif basis == "ppob":
        query = query.filter(Counterparty.country_ppob == country)
    else:
        query = query.filter(Counterparty.country_risk == country)

    cps = query.all()
    total = sum(calc_net_exposure(cp.id, db) for cp in cps)
    return round(total, 2)


def calc_total_exposure_summary(db) -> List[dict]:
    """Returns list of {counterparty_id, legal_name, gross_mtm, net_mtm,
    total_gross_exposure, total_net_exposure, pct_of_total} for all counterparties.
    Sorted by total_net_exposure descending.
    """
    from database.models import Counterparty, Exposure
    from sqlalchemy import func as sqlfunc

    aggregate_rows = (
        db.query(
            Counterparty.id.label("counterparty_id"),
            Counterparty.legal_name,
            Counterparty.short_name,
            Counterparty.country_domicile,
            Counterparty.country_risk,
            Counterparty.country_ppob,
            Counterparty.industry,
            Counterparty.group_id,
            Counterparty.parent_id,
            sqlfunc.coalesce(sqlfunc.sum(Exposure.gross_mtm), 0.0).label("gross_mtm"),
            sqlfunc.coalesce(sqlfunc.sum(Exposure.net_mtm), 0.0).label("net_mtm"),
            sqlfunc.coalesce(sqlfunc.sum(Exposure.total_gross_exposure), 0.0).label("total_gross_exposure"),
            sqlfunc.coalesce(sqlfunc.sum(Exposure.total_net_exposure), 0.0).label("total_net_exposure"),
        )
        .join(Exposure, Exposure.counterparty_id == Counterparty.id)
        .group_by(
            Counterparty.id,
            Counterparty.legal_name,
            Counterparty.short_name,
            Counterparty.country_domicile,
            Counterparty.country_risk,
            Counterparty.country_ppob,
            Counterparty.industry,
            Counterparty.group_id,
            Counterparty.parent_id,
        )
        .all()
    )

    rows = []
    grand_total_net = 0.0

    for row in aggregate_rows:
        total_net = float(row.total_net_exposure or 0.0)
        grand_total_net += total_net
        rows.append({
            "counterparty_id": row.counterparty_id,
            "legal_name": row.legal_name,
            "short_name": row.short_name,
            "country_domicile": row.country_domicile,
            "country_risk": row.country_risk,
            "country_ppob": row.country_ppob,
            "industry": row.industry,
            "group_id": row.group_id,
            "parent_id": row.parent_id,
            "gross_mtm": round(float(row.gross_mtm or 0.0), 2),
            "net_mtm": round(float(row.net_mtm or 0.0), 2),
            "total_gross_exposure": round(float(row.total_gross_exposure or 0.0), 2),
            "total_net_exposure": round(total_net, 2),
            "pct_of_total": 0.0,
        })

    # Fill pct_of_total
    for r in rows:
        r["pct_of_total"] = round(
            (r["total_net_exposure"] / grand_total_net * 100.0) if grand_total_net else 0.0, 2
        )

    rows.sort(key=lambda x: x["total_net_exposure"], reverse=True)
    return rows


def _colour_band(pct: float) -> str:
    if pct > 100.0:
        return "exceeded"
    if pct > 90.0:
        return "breach"
    if pct >= 75.0:
        return "warn"
    return "safe"


def _counterparty_exposure_totals(counterparty_id: int, db) -> dict:
    from database.models import Counterparty, Exposure

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    rows = db.query(Exposure).filter(Exposure.counterparty_id == counterparty_id).all()

    gross_mtm = sum(float(r.gross_mtm or 0.0) for r in rows)
    if cp and cp.isda_signed and cp.netting_type not in (None, "None", ""):
        net_mtm = sum(float(r.net_mtm or 0.0) for r in rows)
    else:
        net_mtm = gross_mtm

    total_gross = sum(float(r.total_gross_exposure or 0.0) for r in rows)
    total_net = sum(float(r.total_net_exposure or 0.0) for r in rows)

    return {
        "gross_mtm": round(gross_mtm, 2),
        "net_mtm": round(net_mtm, 2),
        "total_gross_exposure": round(total_gross, 2),
        "total_net_exposure": round(total_net, 2),
    }


def _counterparty_limit_lines(counterparty_id: int, db) -> list[dict]:
    from database.models import CreditLimit

    rows = (
        db.query(CreditLimit)
        .filter(CreditLimit.counterparty_id == counterparty_id)
        .order_by(CreditLimit.parent_limit_id.asc(), CreditLimit.created_at.asc())
        .all()
    )
    return [
        {
            "limit_id": row.id,
            "parent_limit_id": row.parent_limit_id,
            "limit_type": row.limit_type,
            "limit_kind": row.limit_kind,
            "status": row.status,
            "currency": row.currency or "USD",
            "limit_amount": round(float(row.limit_amount or 0.0), 2),
            "used_amount": round(float(row.used_amount or 0.0), 2),
            "product": row.product,
            "product_group": row.product_group,
            "country": row.country,
            "internal_entity": row.internal_entity,
        }
        for row in rows
    ]


def _counterparty_open_limit_total(counterparty_id: int, db) -> float:
    from database.models import CreditLimit

    rows = (
        db.query(CreditLimit)
        .filter(
            CreditLimit.counterparty_id == counterparty_id,
            CreditLimit.status == "Open",
        )
        .all()
    )
    return round(sum(float(row.limit_amount or 0.0) for row in rows), 2)


def _bulk_exposure_totals(counterparty_ids: list[int], db) -> dict[int, dict]:
    from database.models import Exposure
    from sqlalchemy import func as sqlfunc

    if not counterparty_ids:
      return {}

    rows = (
        db.query(
            Exposure.counterparty_id.label("counterparty_id"),
            sqlfunc.coalesce(sqlfunc.sum(Exposure.gross_mtm), 0.0).label("gross_mtm"),
            sqlfunc.coalesce(sqlfunc.sum(Exposure.net_mtm), 0.0).label("net_mtm"),
            sqlfunc.coalesce(sqlfunc.sum(Exposure.total_gross_exposure), 0.0).label("total_gross_exposure"),
            sqlfunc.coalesce(sqlfunc.sum(Exposure.total_net_exposure), 0.0).label("total_net_exposure"),
        )
        .filter(Exposure.counterparty_id.in_(counterparty_ids))
        .group_by(Exposure.counterparty_id)
        .all()
    )

    totals = {
        int(row.counterparty_id): {
            "gross_mtm": round(float(row.gross_mtm or 0.0), 2),
            "net_mtm": round(float(row.net_mtm or 0.0), 2),
            "total_gross_exposure": round(float(row.total_gross_exposure or 0.0), 2),
            "total_net_exposure": round(float(row.total_net_exposure or 0.0), 2),
        }
        for row in rows
    }
    for counterparty_id in counterparty_ids:
        totals.setdefault(counterparty_id, {
            "gross_mtm": 0.0,
            "net_mtm": 0.0,
            "total_gross_exposure": 0.0,
            "total_net_exposure": 0.0,
        })
    return totals


def _bulk_limit_maps(counterparty_ids: list[int], db) -> tuple[dict[int, list[dict]], dict[int, float], dict[int, float]]:
    from database.models import CreditLimit

    if not counterparty_ids:
        return {}, {}, {}

    rows = (
        db.query(CreditLimit)
        .filter(CreditLimit.counterparty_id.in_(counterparty_ids))
        .order_by(CreditLimit.counterparty_id.asc(), CreditLimit.parent_limit_id.asc(), CreditLimit.created_at.asc())
        .all()
    )

    limit_lines_map: dict[int, list[dict]] = {}
    open_limit_map: dict[int, float] = {}
    umbrella_candidate_map: dict[int, list] = {}

    for row in rows:
        counterparty_id = int(row.counterparty_id)
        limit_lines_map.setdefault(counterparty_id, []).append({
            "limit_id": row.id,
            "parent_limit_id": row.parent_limit_id,
            "limit_type": row.limit_type,
            "limit_kind": row.limit_kind,
            "status": row.status,
            "currency": row.currency or "USD",
            "limit_amount": round(float(row.limit_amount or 0.0), 2),
            "used_amount": round(float(row.used_amount or 0.0), 2),
            "product": row.product,
            "product_group": row.product_group,
            "country": row.country,
            "internal_entity": row.internal_entity,
        })

        if row.status == "Open":
            open_limit_map[counterparty_id] = round(open_limit_map.get(counterparty_id, 0.0) + float(row.limit_amount or 0.0), 2)
            if (row.limit_type or "MAR") == "MAR" and not row.product and not row.product_group and not row.country and row.parent_limit_id is None:
                umbrella_candidate_map.setdefault(counterparty_id, []).append(row)

    umbrella_limit_map: dict[int, float] = {}
    for counterparty_id in counterparty_ids:
        candidates = umbrella_candidate_map.get(counterparty_id, [])
        if candidates:
            umbrella_limit_map[counterparty_id] = round(sum(float(row.limit_amount or 0.0) for row in candidates), 2)
        else:
            umbrella_limit_map[counterparty_id] = round(open_limit_map.get(counterparty_id, 0.0), 2)
        limit_lines_map.setdefault(counterparty_id, [])
        open_limit_map.setdefault(counterparty_id, 0.0)

    return limit_lines_map, open_limit_map, umbrella_limit_map


def _counterparty_umbrella_limit_total(counterparty_id: int, db) -> float:
    from database.models import CreditLimit

    rows = (
        db.query(CreditLimit)
        .filter(
            CreditLimit.counterparty_id == counterparty_id,
            CreditLimit.status == "Open",
            CreditLimit.parent_limit_id == None,
        )
        .all()
    )
    umbrella_candidates = [
        row for row in rows
        if (row.limit_type or "MAR") == "MAR"
        and not row.product
        and not row.product_group
        and not row.country
    ]
    target_rows = umbrella_candidates or rows
    return round(sum(float(row.limit_amount or 0.0) for row in target_rows), 2)


def _serialise_counterparty(cp) -> dict:
    return {
        "counterparty_id": cp.id,
        "legal_name": cp.legal_name,
        "short_name": cp.short_name,
        "status": cp.status,
        "credit_cleared": bool(cp.credit_cleared),
        "country_domicile": cp.country_domicile,
        "country_risk": cp.country_risk,
        "country_ppob": cp.country_ppob,
        "industry": cp.industry,
        "group_id": cp.group_id,
        "parent_id": cp.parent_id,
    }


def _build_children_map(counterparties: Iterable) -> dict[int, list]:
    children_map: dict[int, list] = {}
    for cp in counterparties:
        children_map.setdefault(cp.parent_id or 0, []).append(cp)
    for children in children_map.values():
        children.sort(key=lambda row: (row.legal_name or "").lower())
    return children_map


def _build_counterparty_org_node(cp, children_map: dict[int, list], db) -> dict:
    own_exp = _counterparty_exposure_totals(cp.id, db)
    own_limit_total = _counterparty_open_limit_total(cp.id, db)
    umbrella_limit_total = _counterparty_umbrella_limit_total(cp.id, db)
    children = [
        _build_counterparty_org_node(child, children_map, db)
        for child in children_map.get(cp.id, [])
    ]

    rolled_up_gross = own_exp["total_gross_exposure"] + sum(child["rolled_up_gross_exposure"] for child in children)
    rolled_up_net = own_exp["total_net_exposure"] + sum(child["rolled_up_net_exposure"] for child in children)
    descendant_count = sum(child["descendant_count"] + 1 for child in children)

    limit_basis = umbrella_limit_total if umbrella_limit_total > 0 else own_limit_total
    headroom = round(limit_basis - rolled_up_net if umbrella_limit_total > 0 else own_limit_total - own_exp["total_net_exposure"], 2)
    utilisation_pct = round((rolled_up_net / limit_basis * 100.0) if limit_basis > 0 else 0.0, 2)

    return {
        "node_key": f"counterparty:{cp.id}",
        "node_type": "counterparty",
        "label": cp.legal_name,
        "short_name": cp.short_name,
        "status": cp.status,
        "credit_cleared": bool(cp.credit_cleared),
        "country_risk": cp.country_risk,
        "industry": cp.industry,
        "counterparty": _serialise_counterparty(cp),
        "own_gross_exposure": own_exp["total_gross_exposure"],
        "own_net_exposure": own_exp["total_net_exposure"],
        "rolled_up_gross_exposure": round(rolled_up_gross, 2),
        "rolled_up_net_exposure": round(rolled_up_net, 2),
        "own_limit_amount": own_limit_total,
        "umbrella_limit_amount": umbrella_limit_total,
        "headroom": round(headroom, 2),
        "utilisation_pct": utilisation_pct,
        "risk_band": _colour_band(utilisation_pct),
        "limit_lines": _counterparty_limit_lines(cp.id, db),
        "child_count": len(children),
        "descendant_count": descendant_count,
        "children": children,
    }


def _build_counterparty_org_node_cached(
    cp,
    children_map: dict[int, list],
    exposure_totals_map: dict[int, dict],
    limit_lines_map: dict[int, list[dict]],
    open_limit_map: dict[int, float],
    umbrella_limit_map: dict[int, float],
) -> dict:
    own_exp = exposure_totals_map.get(cp.id, {
        "gross_mtm": 0.0,
        "net_mtm": 0.0,
        "total_gross_exposure": 0.0,
        "total_net_exposure": 0.0,
    })
    own_limit_total = float(open_limit_map.get(cp.id, 0.0))
    umbrella_limit_total = float(umbrella_limit_map.get(cp.id, 0.0))
    children = [
        _build_counterparty_org_node_cached(
            child,
            children_map,
            exposure_totals_map,
            limit_lines_map,
            open_limit_map,
            umbrella_limit_map,
        )
        for child in children_map.get(cp.id, [])
    ]

    rolled_up_gross = own_exp["total_gross_exposure"] + sum(child["rolled_up_gross_exposure"] for child in children)
    rolled_up_net = own_exp["total_net_exposure"] + sum(child["rolled_up_net_exposure"] for child in children)
    descendant_count = sum(child["descendant_count"] + 1 for child in children)

    limit_basis = umbrella_limit_total if umbrella_limit_total > 0 else own_limit_total
    headroom = round(limit_basis - rolled_up_net if umbrella_limit_total > 0 else own_limit_total - own_exp["total_net_exposure"], 2)
    utilisation_pct = round((rolled_up_net / limit_basis * 100.0) if limit_basis > 0 else 0.0, 2)

    return {
        "node_key": f"counterparty:{cp.id}",
        "node_type": "counterparty",
        "label": cp.legal_name,
        "short_name": cp.short_name,
        "status": cp.status,
        "credit_cleared": bool(cp.credit_cleared),
        "country_risk": cp.country_risk,
        "industry": cp.industry,
        "counterparty": _serialise_counterparty(cp),
        "own_gross_exposure": own_exp["total_gross_exposure"],
        "own_net_exposure": own_exp["total_net_exposure"],
        "rolled_up_gross_exposure": round(rolled_up_gross, 2),
        "rolled_up_net_exposure": round(rolled_up_net, 2),
        "own_limit_amount": round(own_limit_total, 2),
        "umbrella_limit_amount": round(umbrella_limit_total, 2),
        "headroom": round(headroom, 2),
        "utilisation_pct": utilisation_pct,
        "risk_band": _colour_band(utilisation_pct),
        "limit_lines": limit_lines_map.get(cp.id, []),
        "child_count": len(children),
        "descendant_count": descendant_count,
        "children": children,
    }


def _root_counterparties_for_group(group_id: int, db) -> list:
    from database.models import Counterparty

    group_counterparties = (
        db.query(Counterparty)
        .filter(Counterparty.group_id == group_id)
        .all()
    )
    return _root_counterparties_from_group_counterparties(group_counterparties)


def _root_counterparties_from_group_counterparties(group_counterparties: list) -> list:
    if not group_counterparties:
        return []

    group_ids = {cp.id for cp in group_counterparties}
    roots = [cp for cp in group_counterparties if cp.parent_id not in group_ids]
    return sorted(roots or group_counterparties, key=lambda row: (row.legal_name or "").lower())


def _empty_group_tree(group) -> dict:
    return {
        "node_key": f"group:{group.id}",
        "node_type": "group",
        "group_id": group.id,
        "label": group.name,
        "description": group.description,
        "own_gross_exposure": 0.0,
        "own_net_exposure": 0.0,
        "rolled_up_gross_exposure": 0.0,
        "rolled_up_net_exposure": 0.0,
        "own_limit_amount": 0.0,
        "umbrella_limit_amount": 0.0,
        "headroom": 0.0,
        "utilisation_pct": 0.0,
        "risk_band": "safe",
        "child_count": 0,
        "descendant_count": 0,
        "children": [],
        "counterparty_count": 0,
    }


def _build_group_tree_from_context(
    group,
    group_counterparties: list,
    exposure_totals_map: dict[int, dict],
    limit_lines_map: dict[int, list[dict]],
    open_limit_map: dict[int, float],
    umbrella_limit_map: dict[int, float],
) -> dict:
    if not group_counterparties:
        return _empty_group_tree(group)

    children_map = _build_children_map(group_counterparties)
    roots = _root_counterparties_from_group_counterparties(group_counterparties)
    child_nodes = [
        _build_counterparty_org_node_cached(
            root,
            children_map,
            exposure_totals_map,
            limit_lines_map,
            open_limit_map,
            umbrella_limit_map,
        )
        for root in roots
    ]

    umbrella_limit_total = round(sum(child["umbrella_limit_amount"] for child in child_nodes), 2)
    rolled_up_gross = round(sum(child["rolled_up_gross_exposure"] for child in child_nodes), 2)
    rolled_up_net = round(sum(child["rolled_up_net_exposure"] for child in child_nodes), 2)
    headroom = round(umbrella_limit_total - rolled_up_net, 2)
    utilisation_pct = round((rolled_up_net / umbrella_limit_total * 100.0) if umbrella_limit_total > 0 else 0.0, 2)

    return {
        "node_key": f"group:{group.id}",
        "node_type": "group",
        "group_id": group.id,
        "label": group.name,
        "description": group.description,
        "own_gross_exposure": 0.0,
        "own_net_exposure": 0.0,
        "rolled_up_gross_exposure": rolled_up_gross,
        "rolled_up_net_exposure": rolled_up_net,
        "own_limit_amount": 0.0,
        "umbrella_limit_amount": umbrella_limit_total,
        "headroom": headroom,
        "utilisation_pct": utilisation_pct,
        "risk_band": _colour_band(utilisation_pct),
        "child_count": len(child_nodes),
        "descendant_count": len(group_counterparties),
        "children": child_nodes,
        "counterparty_count": len(group_counterparties),
    }


def build_group_organization_tree(group_id: int, db) -> Optional[dict]:
    from database.models import Counterparty, CounterpartyGroup

    group = db.query(CounterpartyGroup).filter(CounterpartyGroup.id == group_id).first()
    if not group:
        return None

    counterparties = (
        db.query(Counterparty)
        .filter(Counterparty.group_id == group_id)
        .all()
    )
    if not counterparties:
        return _empty_group_tree(group)

    counterparty_ids = [cp.id for cp in counterparties]
    exposure_totals_map = _bulk_exposure_totals(counterparty_ids, db)
    limit_lines_map, open_limit_map, umbrella_limit_map = _bulk_limit_maps(counterparty_ids, db)
    return _build_group_tree_from_context(
        group,
        counterparties,
        exposure_totals_map,
        limit_lines_map,
        open_limit_map,
        umbrella_limit_map,
    )


def get_organization_exposure_forest(db) -> list[dict]:
    from database.models import Counterparty, CounterpartyGroup

    groups = db.query(CounterpartyGroup).order_by(CounterpartyGroup.name.asc()).all()
    if not groups:
        return []

    counterparties = (
        db.query(Counterparty)
        .filter(Counterparty.group_id != None)
        .all()
    )
    group_counterparties_map: dict[int, list] = {}
    for cp in counterparties:
        if cp.group_id is None:
            continue
        group_counterparties_map.setdefault(cp.group_id, []).append(cp)

    counterparty_ids = [cp.id for cp in counterparties]
    exposure_totals_map = _bulk_exposure_totals(counterparty_ids, db)
    limit_lines_map, open_limit_map, umbrella_limit_map = _bulk_limit_maps(counterparty_ids, db)

    trees = [
        _build_group_tree_from_context(
            group,
            group_counterparties_map.get(group.id, []),
            exposure_totals_map,
            limit_lines_map,
            open_limit_map,
            umbrella_limit_map,
        )
        for group in groups
    ]
    trees.sort(key=lambda item: item["rolled_up_net_exposure"], reverse=True)
    return trees


def find_top_parent_counterparty(counterparty_id: int, db):
    from database.models import Counterparty

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if not cp:
        return None
    root = cp
    visited = set()
    while root and root.parent_id and root.id not in visited:
        visited.add(root.id)
        parent = db.query(Counterparty).filter(Counterparty.id == root.parent_id).first()
        if not parent:
            break
        root = parent
    return root


def get_group_umbrella_status(counterparty_id: int, db, projected_delta_net: float = 0.0) -> dict:
    from database.models import Counterparty

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if not cp:
        return {
            "applicable": False,
            "allowed": True,
            "reason": "counterparty not found",
        }

    if not cp.group_id:
        return {
            "applicable": False,
            "allowed": True,
            "reason": "counterparty is not assigned to a group",
        }

    tree = build_group_organization_tree(cp.group_id, db)
    if not tree:
        return {
            "applicable": False,
            "allowed": True,
            "reason": "group tree unavailable",
        }

    umbrella_limit = float(tree.get("umbrella_limit_amount") or 0.0)
    if umbrella_limit <= 0:
        return {
            "applicable": False,
            "allowed": True,
            "reason": "no organization umbrella limit is defined",
            "group_id": cp.group_id,
            "group_name": tree.get("label"),
        }

    current_total = float(tree.get("rolled_up_net_exposure") or 0.0)
    projected_total = round(current_total + float(projected_delta_net or 0.0), 2)
    projected_pct = round((projected_total / umbrella_limit * 100.0) if umbrella_limit > 0 else 0.0, 2)
    allowed = projected_total <= umbrella_limit

    root = find_top_parent_counterparty(counterparty_id, db)
    return {
        "applicable": True,
        "allowed": allowed,
        "group_id": cp.group_id,
        "group_name": tree.get("label"),
        "root_counterparty_id": root.id if root else cp.id,
        "root_counterparty_name": root.legal_name if root else cp.legal_name,
        "umbrella_limit_amount": round(umbrella_limit, 2),
        "current_group_net_exposure": round(current_total, 2),
        "projected_group_net_exposure": projected_total,
        "projected_utilisation_pct": projected_pct,
        "headroom_after_change": round(umbrella_limit - projected_total, 2),
        "risk_band": _colour_band(projected_pct),
        "reason": (
            f"Projected organization exposure {projected_total:,.2f} exceeds umbrella limit "
            f"{umbrella_limit:,.2f} for {tree.get('label')}."
            if not allowed else
            f"Projected organization exposure remains within umbrella limit for {tree.get('label')}."
        ),
    }


def sync_group_umbrella_limit_used_amount(counterparty_id: int, db) -> None:
    from database.models import Counterparty, CreditLimit

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if not cp or not cp.group_id:
        return

    root = find_top_parent_counterparty(counterparty_id, db)
    if not root:
        return

    tree = build_group_organization_tree(cp.group_id, db)
    if not tree:
        return

    group_total = float(tree.get("rolled_up_net_exposure") or 0.0)
    candidates = (
        db.query(CreditLimit)
        .filter(
            CreditLimit.counterparty_id == root.id,
            CreditLimit.status == "Open",
            CreditLimit.parent_limit_id == None,
        )
        .all()
    )

    umbrella_candidates = [
        row for row in candidates
        if (row.limit_type or "MAR") == "MAR"
        and not row.product
        and not row.product_group
        and not row.country
    ]
    for row in umbrella_candidates or []:
        row.used_amount = round(group_total, 2)
    db.flush()


def get_exposure_by_tenor(counterparty_id: int, db) -> List[dict]:
    """Returns list of {time_bucket, gross_mtm, net_mtm, limit_amount, utilisation_pct}
    Joins exposures with credit_limits by counterparty.
    """
    from database.models import Exposure, CreditLimit

    bucket_order = ["<1M", "1-3M", "3-6M", "6M-1Y", ">1Y"]

    exp_rows = db.query(Exposure).filter(Exposure.counterparty_id == counterparty_id).all()
    limits = (
        db.query(CreditLimit)
        .filter(CreditLimit.counterparty_id == counterparty_id, CreditLimit.status == "Open")
        .all()
    )
    total_limit = sum(float(lim.limit_amount or 0.0) for lim in limits)

    # Group exposures by bucket
    bucket_map: dict = {}
    for exp in exp_rows:
        bucket = exp.time_bucket or "Unknown"
        if bucket not in bucket_map:
            bucket_map[bucket] = {"gross_mtm": 0.0, "net_mtm": 0.0}
        bucket_map[bucket]["gross_mtm"] += float(exp.gross_mtm or 0.0)
        bucket_map[bucket]["net_mtm"] += float(exp.net_mtm or 0.0)

    result = []
    seen = set()
    for bucket in bucket_order:
        if bucket in bucket_map:
            gross = round(bucket_map[bucket]["gross_mtm"], 2)
            net = round(bucket_map[bucket]["net_mtm"], 2)
            util_pct = round((net / total_limit * 100.0) if total_limit > 0 else 0.0, 2)
            result.append({
                "time_bucket": bucket,
                "gross_mtm": gross,
                "net_mtm": net,
                "limit_amount": round(total_limit, 2),
                "utilisation_pct": util_pct,
            })
            seen.add(bucket)

    # Any buckets not in standard order
    for bucket, vals in bucket_map.items():
        if bucket not in seen:
            gross = round(vals["gross_mtm"], 2)
            net = round(vals["net_mtm"], 2)
            util_pct = round((net / total_limit * 100.0) if total_limit > 0 else 0.0, 2)
            result.append({
                "time_bucket": bucket,
                "gross_mtm": gross,
                "net_mtm": net,
                "limit_amount": round(total_limit, 2),
                "utilisation_pct": util_pct,
            })

    return result
