"""
calculators/credit_health_score.py — Composite 0-100 credit health score.
Pure Python, no HTTP, no AI.

Components:
  40% — Utilisation (avg across active limits)
  30% — Rating (Moody's / S&P mapped to 0-100)
  20% — Breach count last 12 months
  10% — Review overdue status
"""
import logging
from datetime import datetime, timedelta

log = logging.getLogger(__name__)


# ── Rating mapping ────────────────────────────────────────────────────────────

_RATING_SCORE_MAP: dict = {
    # S&P / Moody's equivalents
    "AAA": 100, "Aaa": 100,
    "AA+": 95,  "Aa1": 95,
    "AA":  92,  "Aa2": 92,
    "AA-": 90,  "Aa3": 90,
    "A+":  85,  "A1":  85,
    "A":   80,  "A2":  80,
    "A-":  75,  "A3":  75,
    "BBB+": 65, "Baa1": 65,
    "BBB":  55, "Baa2": 55,
    "BBB-": 45, "Baa3": 45,
    "BB+":  35, "Ba1":  35,
    "BB":   25, "Ba2":  25,
    "BB-":  15, "Ba3":  15,
}
_DEFAULT_RATING_SCORE = 10  # anything below BB / Ba3


def _map_rating(rating_str: str) -> float:
    """Map a rating string to a 0-100 score."""
    return float(_RATING_SCORE_MAP.get(rating_str, _DEFAULT_RATING_SCORE))


def _utilisation_score(avg_pct: float) -> float:
    """Convert average utilisation % to a 0-100 component score.

    0% utilisation → 100
    75% utilisation → 50
    100%+ utilisation → 0
    Linear interpolation between points.
    """
    if avg_pct <= 0:
        return 100.0
    if avg_pct >= 100.0:
        return 0.0
    if avg_pct <= 75.0:
        # 0→100, 75→50: slope = -50/75
        return round(100.0 - (avg_pct / 75.0) * 50.0, 2)
    # 75→50, 100→0: slope = -50/25
    return round(50.0 - ((avg_pct - 75.0) / 25.0) * 50.0, 2)


def _breach_score(breach_count: int) -> float:
    """Map breach count in last 12 months to a 0-100 component score."""
    if breach_count == 0:
        return 100.0
    if breach_count == 1:
        return 80.0
    if breach_count == 2:
        return 60.0
    if breach_count == 3:
        return 40.0
    return 0.0


def _review_score(next_review_date, review_frequency: str) -> float:
    """Score based on how overdue the next review is.

    On time → 100, 1-30 days overdue → 70, 31-90 → 40, >90 → 0.
    """
    if next_review_date is None:
        return 40.0  # treat missing as moderately overdue

    today = datetime.utcnow().date()
    if hasattr(next_review_date, "date"):
        review_date = next_review_date.date()
    else:
        review_date = next_review_date

    days_overdue = (today - review_date).days

    if days_overdue <= 0:
        return 100.0
    if days_overdue <= 30:
        return 70.0
    if days_overdue <= 90:
        return 40.0
    return 0.0


# ── Public functions ──────────────────────────────────────────────────────────

def compute_score(counterparty_id: int, db) -> float:
    """Compute and persist the 0-100 credit health score for a counterparty.

    Weights:
      40% Utilisation, 30% Rating, 20% Breach, 10% Review
    """
    from database.models import Counterparty, CreditLimit, CreditRating, Excess

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if cp is None:
        log.warning("compute_score: counterparty %d not found", counterparty_id)
        return 0.0

    # ── 1. Utilisation component (40%) ────────────────────────────────────────
    active_limits = (
        db.query(CreditLimit)
        .filter(
            CreditLimit.counterparty_id == counterparty_id,
            CreditLimit.status == "Open",
        )
        .all()
    )
    if active_limits:
        pct_values = []
        for lim in active_limits:
            la = float(lim.limit_amount or 0.0)
            used = float(lim.used_amount or 0.0)
            pct_values.append((used / la * 100.0) if la > 0 else 0.0)
        avg_pct = sum(pct_values) / len(pct_values)
    else:
        avg_pct = 0.0

    util_score = _utilisation_score(avg_pct)

    # ── 2. Rating component (30%) ─────────────────────────────────────────────
    current_ratings = (
        db.query(CreditRating)
        .filter(
            CreditRating.counterparty_id == counterparty_id,
            CreditRating.is_current == True,
        )
        .all()
    )
    if current_ratings:
        rating_scores = [_map_rating(r.rating) for r in current_ratings]
        rating_score = sum(rating_scores) / len(rating_scores)
    else:
        rating_score = _DEFAULT_RATING_SCORE  # no rating = worst case

    # ── 3. Breach component (20%) ─────────────────────────────────────────────
    twelve_months_ago = datetime.utcnow() - timedelta(days=365)
    breach_count = (
        db.query(Excess)
        .filter(
            Excess.counterparty_id == counterparty_id,
            Excess.excess_type == "LimitBreached",
            Excess.excess_at_datetime >= twelve_months_ago,
        )
        .count()
    )
    breach_component = _breach_score(breach_count)

    # ── 4. Review component (10%) ─────────────────────────────────────────────
    review_component = _review_score(cp.next_review_date, cp.review_frequency or "Quarterly")

    # ── Weighted composite ────────────────────────────────────────────────────
    score = round(
        util_score * 0.40
        + rating_score * 0.30
        + breach_component * 0.20
        + review_component * 0.10,
        1,
    )

    # Clamp to [0, 100]
    score = max(0.0, min(100.0, score))

    # Persist
    cp.credit_health_score = score
    cp.health_score_updated_at = datetime.utcnow()
    db.commit()
    db.refresh(cp)

    log.info(
        "compute_score: cp=%d util=%.1f rating=%.1f breach=%.1f review=%.1f → %.1f",
        counterparty_id,
        util_score,
        rating_score,
        breach_component,
        review_component,
        score,
    )
    return score


def get_score_band(score: float) -> dict:
    """Return display metadata for a health score.

    Returns:
        {band: str, colour: str, description: str}
    """
    if score >= 80:
        return {"band": "Healthy", "colour": "green", "description": "Credit profile is strong with low risk indicators."}
    if score >= 60:
        return {"band": "Watch", "colour": "amber", "description": "Some risk indicators require monitoring."}
    if score >= 40:
        return {"band": "Concern", "colour": "red", "description": "Elevated risk — review credit terms and limits."}
    return {"band": "Critical", "colour": "purple", "description": "Severe risk indicators — escalate immediately."}
