"""
delegation.py - Delegation matrix resolution helpers.
Deterministic policy logic only; no HTTP and no AI calls.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import Optional


DEFAULT_AMOUNT_LIMITS = {
    "analyst": 5_000_000.0,
    "officer": 25_000_000.0,
    "senior": 100_000_000.0,
    "head": 1_000_000_000.0,
}

DEFAULT_TENOR_LIMITS = {
    "analyst": 90,
    "officer": 365,
    "senior": 1095,
    "head": 3650,
}

DEFAULT_RATING_RANKS = {
    "AAA": 1,
    "AA+": 2,
    "AA": 3,
    "AA-": 4,
    "A+": 5,
    "A": 6,
    "A-": 7,
    "BBB+": 8,
    "BBB": 9,
    "BBB-": 10,
    "BB+": 11,
    "BB": 12,
    "BB-": 13,
    "B+": 14,
    "B": 15,
    "B-": 16,
    "CCC": 17,
    "CC": 18,
    "C": 19,
    "D": 20,
}


def _get_config_value(db, key: str, default):
    from database.models import AppConfig

    row = db.query(AppConfig).filter(AppConfig.key == key).first()
    if not row or row.value in (None, ""):
        return default
    return row.value


def _get_first_config_value(db, keys: list[str], default):
    for key in keys:
        value = _get_config_value(db, key, None)
        if value not in (None, ""):
            return value
    return default


def _load_rating_rank_map(db) -> dict[str, int]:
    from database.models import AppConfig

    rows = db.query(AppConfig).filter(AppConfig.key.like("ratings.scale.%")).all()
    if not rows:
        return dict(DEFAULT_RATING_RANKS)

    rank_map: dict[str, int] = {}
    for row in rows:
        key = row.key.split(".", 2)[-1]
        try:
            rank_map[key] = int(float(row.value))
        except Exception:
            continue
    return rank_map or dict(DEFAULT_RATING_RANKS)


def resolve_counterparty_rating_rank(counterparty_id: int, db) -> Optional[int]:
    from database.models import CreditRating

    rating = (
        db.query(CreditRating)
        .filter(
            CreditRating.counterparty_id == counterparty_id,
            CreditRating.is_current == True,
        )
        .order_by(CreditRating.rating_date.desc(), CreditRating.id.desc())
        .first()
    )
    if not rating or not rating.rating:
        return None

    rank_map = _load_rating_rank_map(db)
    return rank_map.get(str(rating.rating).strip())


def _resolve_fallback_amount_limit(db, seniority: str) -> float:
    raw = _get_first_config_value(
        db,
        [
            f"delegation_max_{seniority}_amount",
            f"delegation.{seniority}.max_limit",
        ],
        DEFAULT_AMOUNT_LIMITS.get(seniority, 5_000_000.0),
    )
    return float(raw)


def _resolve_fallback_tenor_limit(db, seniority: str) -> int:
    raw = _get_first_config_value(
        db,
        [
            f"delegation_max_{seniority}_tenor",
            f"delegation.{seniority}.max_tenor_days",
        ],
        DEFAULT_TENOR_LIMITS.get(seniority, 90),
    )
    return int(float(raw))


def evaluate_delegation(
    limit_amount: float,
    tenor_days: int,
    seniority_level: str,
    db,
    *,
    counterparty_id: Optional[int] = None,
    limit_type: Optional[str] = None,
    rating_rank: Optional[int] = None,
) -> dict:
    """Resolve approval authority using DelegationRule rows when present.

    Falls back to AppConfig/default thresholds when no rules match.
    """
    from database.models import DelegationRule

    seniority = (seniority_level or "analyst").lower().strip()
    as_of = datetime.utcnow()

    if rating_rank is None and counterparty_id is not None:
        rating_rank = resolve_counterparty_rating_rank(counterparty_id, db)

    rules = (
        db.query(DelegationRule)
        .filter(
            DelegationRule.seniority_level == seniority,
            DelegationRule.status == "Active",
        )
        .order_by(DelegationRule.max_approval_amount.asc(), DelegationRule.max_approval_tenor_days.asc())
        .all()
    )

    applicable_rules = []
    for rule in rules:
        if rule.effective_from and rule.effective_from > as_of:
            continue
        if rule.effective_to and rule.effective_to < as_of:
            continue
        if rating_rank is not None:
            if rule.rating_min_rank is not None and rating_rank < rule.rating_min_rank:
                continue
            if rule.rating_max_rank is not None and rating_rank > rule.rating_max_rank:
                continue
        if limit_type and rule.limit_types_json:
            try:
                limit_types = json.loads(rule.limit_types_json)
            except Exception:
                limit_types = []
            if limit_types and limit_type not in limit_types:
                continue

        applicable_rules.append(rule)

    for rule in applicable_rules:
        amount_limit = float(rule.max_approval_amount or 0)
        tenor_limit = int(rule.max_approval_tenor_days or 0)
        if limit_amount > amount_limit or tenor_days > tenor_limit:
            continue
        return {
            "allowed": True,
            "reason": f"Within delegation rule #{rule.id}.",
            "max_allowed": amount_limit,
            "max_tenor": tenor_limit,
            "matched_rule_id": rule.id,
            "four_eyes_required": bool(rule.four_eyes_required),
            "four_eyes_min_level": rule.four_eyes_min_level,
            "escalation_target_role": rule.escalation_target_role,
            "rating_rank": rating_rank,
        }

    if applicable_rules:
        best_rule = max(
            applicable_rules,
            key=lambda rule: (
                float(rule.max_approval_amount or 0),
                int(rule.max_approval_tenor_days or 0),
            ),
        )
        max_allowed = float(best_rule.max_approval_amount or 0)
        max_tenor = int(best_rule.max_approval_tenor_days or 0)
        issues = []
        if limit_amount > max_allowed:
            issues.append(
                f"Limit amount {limit_amount:,.0f} exceeds rule maximum {max_allowed:,.0f} "
                f"for seniority '{seniority}'."
            )
        if tenor_days > max_tenor:
            issues.append(
                f"Tenor {tenor_days} days exceeds rule maximum {max_tenor} days "
                f"for seniority '{seniority}'."
            )
        return {
            "allowed": False,
            "reason": " ".join(issues) if issues else f"No active delegation rule matched for '{seniority}'.",
            "max_allowed": max_allowed,
            "max_tenor": max_tenor,
            "matched_rule_id": best_rule.id,
            "four_eyes_required": bool(best_rule.four_eyes_required),
            "four_eyes_min_level": best_rule.four_eyes_min_level,
            "escalation_target_role": best_rule.escalation_target_role,
            "rating_rank": rating_rank,
        }

    max_allowed = _resolve_fallback_amount_limit(db, seniority)
    max_tenor = _resolve_fallback_tenor_limit(db, seniority)

    issues = []
    if limit_amount > max_allowed:
        issues.append(
            f"Limit amount {limit_amount:,.0f} exceeds delegation maximum {max_allowed:,.0f} "
            f"for seniority '{seniority}'."
        )
    if tenor_days > max_tenor:
        issues.append(
            f"Tenor {tenor_days} days exceeds delegation maximum {max_tenor} days "
            f"for seniority '{seniority}'."
        )

    return {
        "allowed": len(issues) == 0,
        "reason": " ".join(issues) if issues else f"Within fallback delegation authority for '{seniority}'.",
        "max_allowed": max_allowed,
        "max_tenor": max_tenor,
        "matched_rule_id": None,
        "four_eyes_required": False,
        "four_eyes_min_level": None,
        "escalation_target_role": None,
        "rating_rank": rating_rank,
    }
