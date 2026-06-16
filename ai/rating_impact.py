"""
ai/rating_impact.py — AI analysis of credit rating changes.

Analyses what a rating change means for existing credit limits and exposure.
"""
import logging

from ai.client import ai_client

log = logging.getLogger("mvt_credit.ai")


async def analyse_impact(
    old_rating: str,
    new_rating: str,
    counterparty_id: int,
    db,
) -> str:
    """
    Returns AI analysis of what a rating change means for existing limits.

    Args:
        old_rating:       Previous rating string (e.g. 'A+', 'Baa2')
        new_rating:       New rating string
        counterparty_id:  Counterparty ID
        db:               SQLAlchemy Session
    Returns:
        Analysis string (under 200 words).
    """
    from database.models import Counterparty, CreditLimit, Excess

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if not cp:
        return f"Counterparty #{counterparty_id} not found."

    limits = (
        db.query(CreditLimit)
        .filter(
            CreditLimit.counterparty_id == counterparty_id,
            CreditLimit.status.in_(["Open", "Watchlist"]),
        )
        .all()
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
        f"RATING CHANGE",
        f"Counterparty: {cp.legal_name} | Status: {cp.status}",
        f"Health Score: {cp.credit_health_score} | ISDA: {cp.isda_signed} | "
        f"Netting: {cp.netting_type}",
        f"Industry: {cp.industry}",
        f"Rating Change: {old_rating} → {new_rating}",
        f"Open Breaches: {open_breaches}",
        "",
        "ACTIVE CREDIT LIMITS:",
    ]

    if limits:
        for lim in limits:
            amt = float(lim.limit_amount or 0.0)
            used = float(lim.used_amount or 0.0)
            pct = round((used / amt * 100.0) if amt > 0 else 0.0, 1)
            lines.append(
                f"  [{lim.limit_type}/{lim.limit_kind}] {lim.currency} "
                f"{amt:,.0f} | Used: {used:,.0f} ({pct}%) | Status: {lim.status}"
            )
    else:
        lines.append("  No active limits.")

    context = "\n".join(lines)

    system_prompt = (
        "You are a senior credit risk analyst in an energy commodities trading firm. "
        "You NEVER recalculate numbers — only interpret pre-computed data. "
        "Be direct, specific, and under 200 words."
    )
    user_prompt = (
        f"Analyse the impact of this rating change:\n\n{context}\n\n"
        "Address: 1) What this rating change signals about creditworthiness, "
        "2) Impact on existing credit limits (should they be reduced/increased/kept?), "
        "3) Exposure risk implications, "
        "4) Recommended immediate actions."
    )

    return await ai_client.generate_full(system_prompt, user_prompt)
