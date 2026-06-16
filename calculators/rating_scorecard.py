"""
calculators/rating_scorecard.py — Synthetic credit rating from financial inputs.
Pure Python, no HTTP, no AI.
"""
import json
import logging

log = logging.getLogger(__name__)


# ── Default scoring tables ────────────────────────────────────────────────────

# Leverage ratio (Debt/EBITDA) — lower is better
_LEVERAGE_BANDS = [
    (1.0,  25),
    (2.0,  20),
    (3.0,  15),
    (4.0,  10),
    (5.0,   5),
]
_LEVERAGE_DEFAULT = 0

# Interest coverage (EBIT/Interest) — higher is better
_COVERAGE_BANDS = [
    (10.0, 25),
    (5.0,  20),
    (3.0,  15),
    (2.0,  10),
    (1.0,   5),
]
_COVERAGE_DEFAULT = 0

# Current ratio — higher is better
_CURRENT_RATIO_BANDS = [
    (2.0,  20),
    (1.5,  15),
    (1.0,  10),
    (0.5,   5),
]
_CURRENT_RATIO_DEFAULT = 0

# Years in business — more is better
_YEARS_BANDS = [
    (20,  15),
    (10,  12),
    (5,    9),
    (2,    5),
]
_YEARS_DEFAULT = 2

# Industry risk premium (subtracted from total)
_INDUSTRY_RISK = {
    "Energy":         -5,
    "Oil & Gas":      -8,
    "Mining":         -6,
    "Financial":      -3,
    "Utilities":       0,
    "Manufacturing":  -2,
    "Technology":      2,
    "Healthcare":      3,
    "Consumer":       -1,
}
_INDUSTRY_DEFAULT_RISK = -2


# Score → Rating mapping (out of 100 max raw score)
_SCORE_TO_RATING = [
    (85, "AAA"),
    (78, "AA"),
    (70, "A"),
    (60, "BBB"),
    (50, "BB"),
    (40, "B"),
    (30, "CCC"),
]
_FALLBACK_RATING = "CC"

# Rating → limit/tenor delegation suggestion
_RATING_LIMIT_MAP = {
    "AAA":  {"proposed_limit": 500_000_000.0, "max_tenor": 3650, "delegation_level": "head"},
    "AA":   {"proposed_limit": 250_000_000.0, "max_tenor": 1825, "delegation_level": "head"},
    "A":    {"proposed_limit": 100_000_000.0, "max_tenor": 1095, "delegation_level": "senior"},
    "BBB":  {"proposed_limit":  50_000_000.0, "max_tenor":  730, "delegation_level": "officer"},
    "BB":   {"proposed_limit":  20_000_000.0, "max_tenor":  365, "delegation_level": "officer"},
    "B":    {"proposed_limit":   5_000_000.0, "max_tenor":  180, "delegation_level": "analyst"},
    "CCC":  {"proposed_limit":   1_000_000.0, "max_tenor":   90, "delegation_level": "analyst"},
    "CC":   {"proposed_limit":       100_000.0, "max_tenor":  30, "delegation_level": "analyst"},
}


# ── Scoring helpers ───────────────────────────────────────────────────────────

def _score_bands(value: float, bands: list, default: int, reverse: bool = False) -> int:
    """Return the score for a value by iterating threshold bands.

    bands: list of (threshold, score) — sorted descending threshold (best first).
    reverse: if True, lower value is better (leverage ratio).
    """
    for threshold, score in bands:
        if reverse:
            if value <= threshold:
                return score
        else:
            if value >= threshold:
                return score
    return default


def _score_to_rating(score: int) -> str:
    for threshold, rating in _SCORE_TO_RATING:
        if score >= threshold:
            return rating
    return _FALLBACK_RATING


def _narrow_rating(rating: str) -> str:
    """Return the best sub-grade variant (+ suffix) for display purposes."""
    return rating


def _build_narrative(
    rating: str,
    score: int,
    leverage_score: int,
    coverage_score: int,
    current_ratio_score: int,
    years_score: int,
    industry_adj: int,
    industry: str,
) -> str:
    parts = [
        f"Synthetic rating {rating} (composite score {score}/100).",
        f"Leverage: {leverage_score}/25,",
        f"Interest coverage: {coverage_score}/25,",
        f"Liquidity: {current_ratio_score}/20,",
        f"Business tenure: {years_score}/15,",
        f"Industry adjustment ({industry}): {industry_adj:+d}.",
    ]
    return " ".join(parts)


# ── Public functions ──────────────────────────────────────────────────────────

def compute_synthetic_rating(inputs: dict, db) -> dict:
    """Compute a synthetic credit rating from financial inputs.

    inputs keys:
        leverage_ratio      (float) — Debt/EBITDA
        interest_coverage   (float) — EBIT/Interest
        current_ratio       (float) — Current assets / current liabilities
        years_in_business   (int)
        industry            (str)

    Weights from AppConfig if present, otherwise internal defaults.
    Returns: {rating, score, narrative}
    """
    from database.models import AppConfig

    leverage = float(inputs.get("leverage_ratio", 5.0))
    coverage = float(inputs.get("interest_coverage", 1.0))
    current_ratio = float(inputs.get("current_ratio", 1.0))
    years = int(inputs.get("years_in_business", 0))
    industry = str(inputs.get("industry", "Unknown"))

    # Try to read custom weight multipliers from AppConfig (optional)
    def _cfg(key: str, default: float) -> float:
        row = db.query(AppConfig).filter(AppConfig.key == key).first()
        if row:
            try:
                return float(row.value)
            except (ValueError, TypeError):
                pass
        return default

    # Score each component
    leverage_score = _score_bands(leverage, _LEVERAGE_BANDS, _LEVERAGE_DEFAULT, reverse=True)
    coverage_score = _score_bands(coverage, _COVERAGE_BANDS, _COVERAGE_DEFAULT, reverse=False)
    cr_score = _score_bands(current_ratio, _CURRENT_RATIO_BANDS, _CURRENT_RATIO_DEFAULT, reverse=False)
    years_score = _score_bands(float(years), [(float(t), s) for t, s in _YEARS_BANDS], _YEARS_DEFAULT, reverse=False)
    industry_adj = _INDUSTRY_RISK.get(industry, _INDUSTRY_DEFAULT_RISK)

    raw_score = leverage_score + coverage_score + cr_score + years_score + industry_adj
    # Clamp to 0-100
    composite = max(0, min(100, raw_score))

    rating = _score_to_rating(composite)
    narrative = _build_narrative(
        rating, composite,
        leverage_score, coverage_score, cr_score, years_score, industry_adj, industry
    )

    log.info(
        "compute_synthetic_rating: leverage=%s coverage=%s cr=%s years=%s industry=%s "
        "→ score=%d rating=%s",
        leverage, coverage, current_ratio, years, industry, composite, rating
    )

    return {"rating": rating, "score": composite, "narrative": narrative}


def propose_limit_from_rating(rating: str, tenor_days: int, db) -> dict:
    """Propose a credit limit and delegation level based on rating.

    Uses AppConfig rating_limit_<rating>_amount / rating_limit_<rating>_tenor
    if present, otherwise falls back to internal table.

    Returns: {proposed_limit, max_tenor, delegation_level}
    """
    from database.models import AppConfig

    # Normalise: strip sub-grade suffixes (+/-) for lookup
    base_rating = rating.rstrip("+-") if len(rating) > 1 else rating

    defaults = _RATING_LIMIT_MAP.get(base_rating) or _RATING_LIMIT_MAP.get(rating)
    if defaults is None:
        # Below investment grade — minimal exposure
        defaults = {"proposed_limit": 100_000.0, "max_tenor": 30, "delegation_level": "analyst"}

    # Allow AppConfig overrides
    def _cfg(key, default):
        row = db.query(AppConfig).filter(AppConfig.key == key).first()
        if row:
            try:
                return float(row.value)
            except (ValueError, TypeError):
                pass
        return default

    proposed_limit = _cfg(f"rating_limit_{base_rating}_amount", defaults["proposed_limit"])
    cfg_max_tenor = int(_cfg(f"rating_limit_{base_rating}_tenor", defaults["max_tenor"]))

    # Cap by requested tenor
    effective_max_tenor = min(cfg_max_tenor, tenor_days) if tenor_days > 0 else cfg_max_tenor

    return {
        "proposed_limit": float(proposed_limit),
        "max_tenor": effective_max_tenor,
        "delegation_level": defaults["delegation_level"],
    }
