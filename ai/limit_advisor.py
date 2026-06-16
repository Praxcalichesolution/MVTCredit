"""
ai/limit_advisor.py — AI-driven credit limit size recommendations.

Recommends limit sizes based on counterparty rating, utilisation history,
and industry benchmarks.
"""
import logging

from ai.client import ai_client

log = logging.getLogger("mvt_credit.ai")


async def recommend_limit(
    counterparty_id: int,
    limit_type: str,
    tenor_days: int,
    db,
) -> str:
    """
    Returns a limit size recommendation based on rating, utilisation history,
    and industry.

    Args:
        counterparty_id:  Counterparty ID
        limit_type:       e.g. 'MAR', 'PFE', 'DeliveryVolume'
        tenor_days:       Requested tenor in days
        db:               SQLAlchemy Session
    Returns:
        Recommendation string (under 200 words).
    """
    from database.models import Counterparty, CreditLimit, CreditRating, Excess

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if not cp:
        return f"Counterparty #{counterparty_id} not found."

    ratings = (
        db.query(CreditRating)
        .filter(
            CreditRating.counterparty_id == counterparty_id,
            CreditRating.is_current == True,  # noqa: E712
        )
        .all()
    )

    existing_limits = (
        db.query(CreditLimit)
        .filter(CreditLimit.counterparty_id == counterparty_id)
        .all()
    )

    breach_count = (
        db.query(Excess)
        .filter(Excess.counterparty_id == counterparty_id)
        .count()
    )

    open_breaches = (
        db.query(Excess)
        .filter(
            Excess.counterparty_id == counterparty_id,
            Excess.status == "Open",
        )
        .count()
    )

    lines = [
        f"COUNTERPARTY: {cp.legal_name}",
        f"Industry: {cp.industry} | Status: {cp.status}",
        f"Health Score: {cp.credit_health_score} | ISDA: {cp.isda_signed} | "
        f"Netting: {cp.netting_type}",
        f"Breach History: {breach_count} total | {open_breaches} open",
        "",
        "CURRENT RATINGS:",
    ]

    if ratings:
        for r in ratings:
            lines.append(
                f"  {r.agency}: {r.rating} | Watch: {r.watch_status} | "
                f"Recovery Rate: {r.recovery_rate_pct}%"
            )
    else:
        lines.append("  No current ratings on file.")

    lines += ["", "EXISTING LIMITS:"]
    if existing_limits:
        for lim in existing_limits:
            amt = float(lim.limit_amount or 0.0)
            used = float(lim.used_amount or 0.0)
            pct = round((used / amt * 100.0) if amt > 0 else 0.0, 1)
            lines.append(
                f"  [{lim.limit_type}/{lim.limit_kind}] {lim.currency} "
                f"{amt:,.0f} | Used: {used:,.0f} ({pct}%) | "
                f"Status: {lim.status} | Tenor: {lim.max_tenor_buy_days}d buy / "
                f"{lim.max_tenor_sell_days}d sell"
            )
    else:
        lines.append("  No existing limits — new relationship.")

    lines += [
        "",
        f"REQUESTED: New {limit_type} limit | Tenor: {tenor_days} days",
    ]

    context = "\n".join(lines)

    system_prompt = (
        "You are the MVT Credit AI acting as a credit limit advisor. "
        "You NEVER calculate numbers yourself — only recommend based on pre-computed data. "
        "Give a specific recommended limit amount (or range) with clear justification. "
        "Be direct and under 200 words."
    )
    user_prompt = (
        f"Recommend a {limit_type} credit limit for {tenor_days} days tenor:\n\n"
        f"{context}\n\n"
        "State: 1) Recommended limit amount (specific figure), "
        "2) Rationale (rating, utilisation, industry), "
        "3) Any conditions or covenants to attach, "
        "4) Review frequency recommendation."
    )

    return await ai_client.generate_full(system_prompt, user_prompt)
