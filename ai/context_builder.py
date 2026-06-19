"""
ai/context_builder.py — Screen-specific live DB context for AI prompts.
Builds a formatted string of live data relevant to the current screen.
Called by credit_copilot before every AI response.
"""
import logging
from typing import Any, Dict

from sqlalchemy.orm import Session

log = logging.getLogger("mvt_credit.ai")


def build_context(screen: str, record_context: Dict[str, Any], db: Session, user: dict) -> str:
    """
    Returns a formatted string of live DB data relevant to the current screen.
    All numbers are Python-computed. AI only narrates.
    """
    ctx_parts = []

    # ── Always-present: system-wide credit health ──────────────────────────────
    try:
        from database.models import Excess, CreditLimit, Counterparty

        open_breaches = db.query(Excess).filter(Excess.status == "Open").count()
        watchlist = db.query(Counterparty).filter(Counterparty.status == "Watchlist").count()
        ctx_parts.append(
            f"SYSTEM: Open breaches={open_breaches}, Watchlist CPs={watchlist}"
        )
    except Exception:
        pass

    screen_lower = (screen or "").lower()

    # ── Counterparty screen ────────────────────────────────────────────────────
    if "counterparty" in screen_lower and record_context.get("id"):
        cp_id = record_context["id"]
        try:
            from database.models import Counterparty, CreditLimit, CreditRating, Excess

            cp = db.query(Counterparty).filter(Counterparty.id == cp_id).first()
            if cp:
                ctx_parts.append(
                    f"\nCURRENT COUNTERPARTY: {cp.legal_name} | Status: {cp.status} "
                    f"| Cleared: {cp.credit_cleared} | ISDA: {cp.isda_signed}"
                )
                ctx_parts.append(
                    f"Health Score: {cp.credit_health_score} "
                    f"| Next Review: {cp.next_review_date}"
                )

                limits = (
                    db.query(CreditLimit)
                    .filter(CreditLimit.counterparty_id == cp_id)
                    .all()
                )
                ctx_parts.append(f"Limits: {len(limits)} total")
                for lim in limits[:5]:
                    limit_amount = float(lim.limit_amount or 0.0)
                    used = float(lim.used_amount or 0.0)
                    pct = round((used / limit_amount * 100.0) if limit_amount > 0 else 0.0, 0)
                    ctx_parts.append(
                        f"  - {lim.limit_type}/{lim.limit_kind}: "
                        f"{lim.currency} {limit_amount:,.0f} | "
                        f"Used: {used:,.0f} ({pct:.0f}%) | Status: {lim.status}"
                    )

                ratings = (
                    db.query(CreditRating)
                    .filter(
                        CreditRating.counterparty_id == cp_id,
                        CreditRating.is_current == True,
                    )
                    .all()
                )
                for r in ratings:
                    ctx_parts.append(
                        f"Rating: {r.agency} {r.rating} ({r.watch_status})"
                    )

                excesses = (
                    db.query(Excess)
                    .filter(
                        Excess.counterparty_id == cp_id,
                        Excess.status == "Open",
                    )
                    .all()
                )
                ctx_parts.append(f"Open breaches: {len(excesses)}")

        except Exception as exc:
            log.debug("context_builder counterparty block error: %s", exc)

    # ── Limit screen ───────────────────────────────────────────────────────────
    elif "limit" in screen_lower and record_context.get("id"):
        lim_id = record_context["id"]
        try:
            from database.models import CreditLimit

            lim = db.query(CreditLimit).filter(CreditLimit.id == lim_id).first()
            if lim:
                limit_amount = float(lim.limit_amount or 0.0)
                used = float(lim.used_amount or 0.0)
                pct = round((used / limit_amount * 100.0) if limit_amount > 0 else 0.0, 0)
                available = round(limit_amount - used, 2)
                ctx_parts.append(
                    f"\nCURRENT LIMIT: {lim.limit_type}/{lim.limit_kind} | "
                    f"{lim.currency} {limit_amount:,.0f}"
                )
                ctx_parts.append(
                    f"Used: {used:,.0f} ({pct:.0f}%) | "
                    f"Available: {available:,.0f} | Status: {lim.status}"
                )

        except Exception as exc:
            log.debug("context_builder limit block error: %s", exc)

    # ── Excess / breach screen ────────────────────────────────────────────────
    elif "exceeds" in screen_lower or "breach" in screen_lower:
        try:
            from database.models import Excess

            open_ex = db.query(Excess).filter(Excess.status == "Open").all()
            ctx_parts.append(f"\nOPEN BREACHES ({len(open_ex)}):")
            for ex in open_ex[:5]:
                excess_amount = float(ex.excess_amount or 0.0)
                ctx_parts.append(
                    f"  - #{ex.id}: {ex.excess_type} | "
                    f"Amount: {excess_amount:,.0f} | Status: {ex.status}"
                )
                if record_context.get("id") == ex.id:
                    ctx_parts.append(
                        "    (THIS IS THE BREACH CURRENTLY BEING VIEWED)"
                    )

        except Exception as exc:
            log.debug("context_builder breach block error: %s", exc)

    # ── Pre-deal screen ────────────────────────────────────────────────────────
    elif "pre-deal" in screen_lower or "predeal" in screen_lower:
        check_result = record_context.get("check_result")
        if check_result:
            headroom = check_result.get("overall_headroom") or 0.0
            ctx_parts.append(
                f"\nPRE-DEAL CHECK RESULT: {check_result.get('result')} | "
                f"Headroom: {headroom:,.0f}"
            )
            blocking = check_result.get("blocking_reasons") or []
            if blocking:
                ctx_parts.append(f"Blocking: {', '.join(blocking)}")
            warning = check_result.get("warning_reasons") or []
            if warning:
                ctx_parts.append(f"Warnings: {', '.join(warning)}")

    # ── Exposure / dashboard screens: add top exposures ───────────────────────
    if "exposure" in screen_lower or "dashboard" in screen_lower:
        try:
            from calculators.exposure import calc_total_exposure_summary

            summary = calc_total_exposure_summary(db)
            total_net = sum(r["total_net_exposure"] for r in summary)
            ctx_parts.append(
                f"\nEXPOSURE SUMMARY: Total net = {total_net:,.0f} USD | "
                f"{len(summary)} active counterparties"
            )
            ctx_parts.append("Top 5 by net exposure:")
            for r in summary[:5]:
                ctx_parts.append(
                    f"  - {r['legal_name']}: net {r['total_net_exposure']:,.0f} "
                    f"({r['pct_of_total']:.1f}% of total)"
                )
        except Exception as exc:
            log.debug("context_builder exposure summary error: %s", exc)

    if "executive-dashboard" in screen_lower:
        try:
            from database.models import CreditNote

            submitted = db.query(CreditNote).filter(CreditNote.status == "Submitted").count()
            in_review = db.query(CreditNote).filter(CreditNote.status == "InReview").count()
            senior_queue = (
                db.query(CreditNote)
                .filter(
                    CreditNote.status.in_(("Submitted", "InReview")),
                    CreditNote.required_min_seniority.in_(("senior", "head")),
                )
                .count()
            )
            ctx_parts.append(
                f"\nGOVERNANCE QUEUE: Submitted={submitted}, InReview={in_review}, Senior-or-head approvals={senior_queue}"
            )
            ctx_parts.append(
                "EXECUTIVE VIEW: Emphasize material movements, concentrations, escalation themes, and decision points."
            )
        except Exception as exc:
            log.debug("context_builder executive dashboard error: %s", exc)

    return "\n".join(ctx_parts)
