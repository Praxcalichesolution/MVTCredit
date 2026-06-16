"""
ai/pre_deal_advisor.py — AI advisor for pre-deal check results.

Provides streaming explanations of why a pre-deal check blocked,
and suggests alternatives (lower notionals, shorter tenors, etc.).
"""
import logging
from typing import AsyncGenerator

from ai.client import ai_client

log = logging.getLogger("mvt_credit.ai")


async def explain_block(check_result: dict, db) -> str:
    """
    Non-streaming: explain why the pre-deal check blocked and what alternatives exist.

    Args:
        check_result: Dict returned by pre_deal_check (contains counterparty_id,
                      limit_id, block_reason, excess_amount, etc.)
        db: SQLAlchemy Session
    Returns:
        Explanation string (under 200 words).
    """
    context = _build_check_context(check_result, db)

    system_prompt = (
        "You are the MVT Credit AI advising a trader on a blocked pre-deal check. "
        "You NEVER recalculate numbers — only narrate pre-computed data. "
        "Explain the block clearly and suggest concrete next steps. "
        "Be direct and under 200 words."
    )
    user_prompt = (
        f"Pre-deal check was blocked. Explain why and suggest next steps:\n\n"
        f"{context}\n\n"
        "Format: 1) Why it was blocked, 2) What alternatives exist, "
        "3) Recommended action."
    )

    return await ai_client.generate_full(system_prompt, user_prompt)


async def explain_block_stream(check_result: dict, db) -> AsyncGenerator[str, None]:
    """
    Streaming version of explain_block. Yields text chunks.
    """
    context = _build_check_context(check_result, db)

    system_prompt = (
        "You are the MVT Credit AI advising a trader on a blocked pre-deal check. "
        "You NEVER recalculate numbers — only narrate pre-computed data. "
        "Explain the block clearly and suggest concrete next steps. "
        "Be direct and under 200 words."
    )
    user_prompt = (
        f"Pre-deal check was blocked. Explain why and suggest next steps:\n\n"
        f"{context}\n\n"
        "Format: 1) Why it was blocked, 2) What alternatives exist, "
        "3) Recommended action."
    )

    async for chunk in ai_client.generate(system_prompt, user_prompt, stream=True):
        yield chunk


async def suggest_alternatives(check_result: dict, db) -> str:
    """
    Non-streaming: suggest trade modifications that would pass the credit check.
    Tries lower notionals, shorter tenors, explains which would pass.

    Args:
        check_result: Dict from pre_deal_check.
        db: SQLAlchemy Session
    Returns:
        Alternatives string (under 250 words).
    """
    context = _build_check_context(check_result, db)

    # Enrich with limit headroom if possible
    headroom_info = ""
    limit_id = check_result.get("limit_id")
    if limit_id:
        try:
            from calculators.limit_utilisation import get_utilisation
            util = get_utilisation(limit_id, db)
            headroom_info = (
                f"\nLimit Headroom: {util['available']:,.0f} {util['currency']} available "
                f"({util['pct']:.1f}% utilised of {util['limit_amount']:,.0f})"
            )
        except Exception:
            pass

    system_prompt = (
        "You are the MVT Credit AI. Help a trader find the maximum trade size "
        "that would pass credit checks. You NEVER calculate — only narrate data. "
        "Be specific and practical. Under 250 words."
    )
    user_prompt = (
        f"The following trade failed credit checks. Suggest the largest trade "
        f"that WOULD pass, and explain what changes are needed:\n\n"
        f"{context}{headroom_info}\n\n"
        "Provide: 1) Maximum passable notional/volume, 2) Tenor adjustments, "
        "3) Alternative structuring options."
    )

    return await ai_client.generate_full(system_prompt, user_prompt)


async def suggest_alternatives_stream(check_result: dict, db) -> AsyncGenerator[str, None]:
    """Streaming version of suggest_alternatives."""
    context = _build_check_context(check_result, db)

    system_prompt = (
        "You are the MVT Credit AI. Help a trader find the maximum trade size "
        "that would pass credit checks. You NEVER calculate — only narrate data. "
        "Be specific and practical. Under 250 words."
    )
    user_prompt = (
        f"The following trade failed credit checks. Suggest the largest trade "
        f"that WOULD pass, and explain what changes are needed:\n\n"
        f"{context}\n\n"
        "Provide: 1) Maximum passable notional/volume, 2) Tenor adjustments, "
        "3) Alternative structuring options."
    )

    async for chunk in ai_client.generate(system_prompt, user_prompt, stream=True):
        yield chunk


# ── Context builder ───────────────────────────────────────────────────────────

def _build_check_context(check_result: dict, db) -> str:
    """Build a text context block from a check_result dict and DB lookups."""
    from database.models import Counterparty, CreditLimit

    lines = []

    cp_id = check_result.get("counterparty_id")
    if cp_id:
        cp = db.query(Counterparty).filter(Counterparty.id == cp_id).first()
        if cp:
            lines.append(
                f"Counterparty: {cp.legal_name} | Status: {cp.status} | "
                f"Health Score: {cp.credit_health_score} | ISDA: {cp.isda_signed}"
            )

    limit_id = check_result.get("limit_id")
    if limit_id:
        lim = db.query(CreditLimit).filter(CreditLimit.id == limit_id).first()
        if lim:
            amt = float(lim.limit_amount or 0.0)
            used = float(lim.used_amount or 0.0)
            pct = round((used / amt * 100.0) if amt > 0 else 0.0, 1)
            lines.append(
                f"Credit Limit: {lim.limit_type}/{lim.limit_kind} — "
                f"{lim.currency} {amt:,.0f} | Used: {used:,.0f} ({pct}%) | "
                f"Status: {lim.status}"
            )

    for key in ("block_reason", "excess_amount", "requested_amount",
                "requested_tenor_days", "product", "trade_type"):
        if key in check_result and check_result[key] is not None:
            label = key.replace("_", " ").title()
            lines.append(f"{label}: {check_result[key]}")

    return "\n".join(lines) if lines else str(check_result)
