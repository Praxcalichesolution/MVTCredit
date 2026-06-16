"""
On-demand AI summaries (non-streaming, single-shot).
Python pulls all data; AI narrates through AI Studio agent prompts.
"""
from __future__ import annotations

from typing import AsyncGenerator, Optional

from ai.agent_runtime import compose_agent_prompts
from ai.client import ai_client
from ai.observability import log_agent_execution, timer_ms
import time


def _fallback_user(user: Optional[dict]) -> dict:
    return user or {
        "id": None,
        "full_name": "Credit User",
        "role": "credit_officer",
        "seniority_level": "officer",
        "desk": "MVT Credit",
        "title": "Credit Officer",
    }


def _agent_request(
    agent_key: str,
    *,
    live_context: str,
    task_context: str,
    question: str,
    screen_context: str,
    record_context: dict,
) -> dict:
    return {
        "agent_key": agent_key,
        "live_context": live_context,
        "task_context": task_context,
        "question": question,
        "screen_context": screen_context,
        "record_context": record_context,
    }


async def _run_agent_request(db, user: Optional[dict], request: dict) -> str:
    started_at = time.perf_counter()
    prompts = compose_agent_prompts(
        db,
        request["agent_key"],
        _fallback_user(user),
        live_context=request["live_context"],
        task_context=request["task_context"],
        question=request["question"],
        screen_context=request["screen_context"],
        record_context=request["record_context"],
    )
    response = await ai_client.generate_full(
        prompts.system_prompt,
        prompts.user_prompt,
        model=prompts.model_override,
        temperature=prompts.temperature,
        max_tokens=prompts.max_tokens,
    )
    log_agent_execution(
        db,
        agent_key=request["agent_key"],
        feature_key=request["agent_key"],
        entrypoint=f"summariser:{request['agent_key']}",
        user=_fallback_user(user),
        screen_context=request["screen_context"],
        record_context=request["record_context"],
        prompt_version=prompts.version,
        input_excerpt=request["question"],
        output_excerpt=response,
        latency_ms=timer_ms(started_at),
        success=True,
    )
    return response


async def stream_agent_request(
    db,
    user: Optional[dict],
    request: dict,
) -> AsyncGenerator[str, None]:
    if request.get("plain_text"):
        yield request["plain_text"]
        return

    started_at = time.perf_counter()
    prompts = compose_agent_prompts(
        db,
        request["agent_key"],
        _fallback_user(user),
        live_context=request["live_context"],
        task_context=request["task_context"],
        question=request["question"],
        screen_context=request["screen_context"],
        record_context=request["record_context"],
    )
    response_parts = []
    try:
        async for chunk in ai_client.generate(
            prompts.system_prompt,
            prompts.user_prompt,
            stream=True,
            model=prompts.model_override,
            temperature=prompts.temperature,
            max_tokens=prompts.max_tokens,
        ):
            response_parts.append(chunk)
            yield chunk
        response = "".join(response_parts)
        log_agent_execution(
            db,
            agent_key=request["agent_key"],
            feature_key=request["agent_key"],
            entrypoint=f"summariser:{request['agent_key']}:stream",
            user=_fallback_user(user),
            screen_context=request["screen_context"],
            record_context=request["record_context"],
            prompt_version=prompts.version,
            input_excerpt=request["question"],
            output_excerpt=response,
            latency_ms=timer_ms(started_at),
            success=True,
        )
    except Exception as exc:
        log_agent_execution(
            db,
            agent_key=request["agent_key"],
            feature_key=request["agent_key"],
            entrypoint=f"summariser:{request['agent_key']}:stream",
            user=_fallback_user(user),
            screen_context=request["screen_context"],
            record_context=request["record_context"],
            prompt_version=prompts.version,
            input_excerpt=request["question"],
            output_excerpt="",
            latency_ms=timer_ms(started_at),
            success=False,
            error_message=str(exc),
        )
        raise


def prepare_counterparty_brief_request(counterparty_id: int, db) -> dict:
    from database.models import Counterparty, CreditLimit, CreditRating, Excess

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if not cp:
        return {"plain_text": f"Counterparty {counterparty_id} not found."}

    limits = db.query(CreditLimit).filter(CreditLimit.counterparty_id == counterparty_id).all()
    ratings = db.query(CreditRating).filter(
        CreditRating.counterparty_id == counterparty_id,
        CreditRating.is_current == True,
    ).all()
    open_excesses = db.query(Excess).filter(
        Excess.counterparty_id == counterparty_id,
        Excess.status == "Open",
    ).all()
    all_excesses = db.query(Excess).filter(Excess.counterparty_id == counterparty_id).count()

    lines = [
        f"COUNTERPARTY: {cp.legal_name} (ID: {cp.id})",
        f"Status: {cp.status} | Credit Cleared: {cp.credit_cleared} | ISDA: {cp.isda_signed}",
        f"Netting Type: {cp.netting_type} | Industry: {cp.industry}",
        f"Health Score: {cp.credit_health_score}",
        f"Last Review: {cp.last_review_date} | Next Review: {cp.next_review_date}",
        "",
        "CREDIT RATINGS:",
    ]
    for r in ratings:
        lines.append(f"  {r.agency}: {r.rating} (Watch: {r.watch_status})")
    lines += ["", "CREDIT LIMITS:"]
    for lim in limits:
        amt = float(lim.limit_amount or 0.0)
        used = float(lim.used_amount or 0.0)
        pct = round((used / amt * 100.0) if amt > 0 else 0.0, 1)
        lines.append(
            f"  [{lim.limit_type}/{lim.limit_kind}] {lim.currency} {amt:,.0f} | "
            f"Used: {used:,.0f} ({pct}%) | Status: {lim.status}"
        )
    lines += ["", f"BREACH HISTORY: {all_excesses} total | {len(open_excesses)} open"]
    context = "\n".join(lines)
    return _agent_request(
        "counterparty_analyst",
        live_context=context,
        task_context=context,
        question="Write the credit brief for this counterparty.",
        screen_context="counterparty-detail",
        record_context={"id": counterparty_id},
    )


def prepare_breach_triage_request(excess_id: int, db) -> dict:
    from database.models import Excess, Counterparty, CreditLimit

    excess = db.query(Excess).filter(Excess.id == excess_id).first()
    if not excess:
        return {"plain_text": "Breach record not found."}

    cp = db.query(Counterparty).filter(Counterparty.id == excess.counterparty_id).first()
    lim = db.query(CreditLimit).filter(CreditLimit.id == excess.limit_id).first() if excess.limit_id else None
    lim_amount = float(lim.limit_amount or 0.0) if lim else 0.0
    lim_used = float(lim.used_amount or 0.0) if lim else 0.0
    util_str = (
        f"{lim.limit_type}/{lim.limit_kind} - ${lim_amount:,.0f} | Used: ${lim_used:,.0f} | "
        f"Utilisation: {(lim_used / lim_amount * 100):.0f}%"
        if lim and lim_amount > 0
        else "No limit"
    )
    context = (
        f"Breach #{excess_id}:\n"
        f"Type: {excess.excess_type}\n"
        f"Counterparty: {cp.legal_name if cp else 'Unknown'} | "
        f"Status: {cp.status if cp else 'N/A'} | "
        f"Rating Health: {cp.credit_health_score if cp else 'N/A'}\n"
        f"Excess Amount: ${float(excess.excess_amount or 0):,.0f}\n"
        f"Limit: {util_str}\n"
        f"Trade Ref: {excess.trade_ref or 'N/A'}"
    )
    return _agent_request(
        "breach_resolution",
        live_context=context,
        task_context=context,
        question="Explain and triage this breach.",
        screen_context="breach-detail",
        record_context={"id": excess_id},
    )


def prepare_exposure_narrative_request(db) -> dict:
    from calculators.exposure import calc_total_exposure_summary
    from database.models import Counterparty, Excess, CreditLimit

    summary = calc_total_exposure_summary(db)
    total_net = sum(r["total_net_exposure"] for r in summary)
    total_gross = sum(r["total_gross_exposure"] for r in summary)
    open_breaches = db.query(Excess).filter(Excess.status == "Open").count()
    watchlist = db.query(Counterparty).filter(Counterparty.status == "Watchlist").count()
    limits = db.query(CreditLimit).filter(CreditLimit.status == "Open", CreditLimit.limit_amount > 0).all()
    high_util = [
        lim for lim in limits
        if (float(lim.used_amount or 0) / float(lim.limit_amount) * 100) > 75
    ]
    lines = [
        "EXPOSURE OVERVIEW",
        f"Total Gross: {total_gross:,.0f} USD | Total Net: {total_net:,.0f} USD",
        f"Open Breaches: {open_breaches} | Watchlist CPs: {watchlist}",
        f"Limits >75% utilised: {len(high_util)}",
        "",
        "TOP 5 COUNTERPARTIES BY NET EXPOSURE:",
    ]
    for r in summary[:5]:
        lines.append(
            f"  {r['legal_name']}: {r['total_net_exposure']:,.0f} USD "
            f"({r['pct_of_total']:.1f}% of portfolio)"
        )
    context = "\n".join(lines)
    return _agent_request(
        "daily_briefing",
        live_context=context,
        task_context=context,
        question="Generate the daily exposure briefing.",
        screen_context="dashboard",
        record_context={},
    )


def prepare_limit_recommendation_request(
    counterparty_id: int,
    limit_type: str,
    tenor_days: int,
    db,
) -> dict:
    from database.models import Counterparty, CreditLimit, CreditRating, Excess

    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if not cp:
        return {"plain_text": f"Counterparty {counterparty_id} not found."}

    ratings = db.query(CreditRating).filter(
        CreditRating.counterparty_id == counterparty_id,
        CreditRating.is_current == True,
    ).all()
    existing_limits = db.query(CreditLimit).filter(CreditLimit.counterparty_id == counterparty_id).all()
    breach_count = db.query(Excess).filter(Excess.counterparty_id == counterparty_id).count()
    lines = [
        f"COUNTERPARTY: {cp.legal_name} | Industry: {cp.industry}",
        f"Status: {cp.status} | Health Score: {cp.credit_health_score}",
        f"ISDA: {cp.isda_signed} | Breach History: {breach_count} total breaches",
        "",
        "CURRENT RATINGS:",
    ]
    for r in ratings:
        lines.append(f"  {r.agency}: {r.rating} | Watch: {r.watch_status}")
    lines += ["", "EXISTING LIMITS:"]
    for lim in existing_limits:
        amt = float(lim.limit_amount or 0.0)
        used = float(lim.used_amount or 0.0)
        pct = round((used / amt * 100.0) if amt > 0 else 0.0, 1)
        lines.append(
            f"  {lim.limit_type}/{lim.limit_kind}: {lim.currency} {amt:,.0f} | "
            f"Used: {used:,.0f} ({pct}%)"
        )
    lines += ["", f"REQUESTED: New {limit_type} limit | Tenor: {tenor_days} days"]
    context = "\n".join(lines)
    return _agent_request(
        "limit_recommendation",
        live_context=context,
        task_context=context,
        question=f"Recommend a {limit_type} credit limit for {tenor_days} days tenor.",
        screen_context="limits",
        record_context={"id": counterparty_id},
    )


def prepare_manual_trade_review_request(trade_payload: dict) -> dict:
    context = "\n".join([
        "MANUAL TRADE REVIEW",
        f"Counterparty ID: {trade_payload.get('counterparty_id')}",
        f"Internal Entity: {trade_payload.get('internal_entity')}",
        f"Trade Type: {trade_payload.get('trade_type')}",
        f"Product: {trade_payload.get('product')}",
        f"Direction: {trade_payload.get('direction')}",
        f"Notional Volume: {trade_payload.get('notional_volume')} {trade_payload.get('volume_unit')}",
        f"Trade Date: {trade_payload.get('trade_date')}",
        f"Delivery Window: {trade_payload.get('delivery_start')} to {trade_payload.get('delivery_end')}",
        f"Price Type: {trade_payload.get('price_type')}",
        f"Fixed Price: {trade_payload.get('fixed_price')}",
        f"Current MTM: {trade_payload.get('current_mtm')} {trade_payload.get('trade_currency')}",
        f"MTM Source: {trade_payload.get('mtm_source')}",
        f"Hypothetical: {trade_payload.get('hypothetical_flag')}",
        f"Status: {trade_payload.get('status')}",
    ])
    return _agent_request(
        "counterparty_analyst",
        live_context=context,
        task_context=context,
        question="Review this manual trade capture for credit risk, data quality, and likely approval considerations.",
        screen_context="manual-trades",
        record_context=trade_payload,
    )


def prepare_market_data_summary_request(db) -> dict:
    from database.models import MarketDataPoint

    rows = db.query(MarketDataPoint).order_by(MarketDataPoint.as_of_datetime.desc()).limit(40).all()
    if not rows:
        return {"plain_text": "No market data points are loaded yet."}

    lines = ["MARKET DATA SNAPSHOT"]
    for row in rows[:15]:
        lines.append(
            f"{row.price_type} | {row.instrument_key} | {row.value} {row.quote_currency} "
            f"| Source={row.source} | AsOf={row.as_of_datetime}"
        )
    context = "\n".join(lines)
    return _agent_request(
        "daily_briefing",
        live_context=context,
        task_context=context,
        question="Summarize the market data posture, stale risks, overrides, and operational follow-ups.",
        screen_context="market-data",
        record_context={},
    )


async def generate_counterparty_brief(counterparty_id: int, db, user: Optional[dict] = None) -> str:
    request = prepare_counterparty_brief_request(counterparty_id, db)
    if request.get("plain_text"):
        return request["plain_text"]
    return await _run_agent_request(db, user, request)


async def generate_breach_triage(excess_id: int, db, user: Optional[dict] = None) -> str:
    request = prepare_breach_triage_request(excess_id, db)
    if request.get("plain_text"):
        return request["plain_text"]
    try:
        return await _run_agent_request(db, user, request)
    except Exception as exc:
        return f"[AI triage unavailable: {exc}]"


async def generate_exposure_narrative(db, user: Optional[dict] = None) -> str:
    request = prepare_exposure_narrative_request(db)
    if request.get("plain_text"):
        return request["plain_text"]
    return await _run_agent_request(db, user, request)


async def generate_limit_recommendation(
    counterparty_id: int,
    limit_type: str,
    tenor_days: int,
    db,
    user: Optional[dict] = None,
) -> str:
    request = prepare_limit_recommendation_request(counterparty_id, limit_type, tenor_days, db)
    if request.get("plain_text"):
        return request["plain_text"]
    return await _run_agent_request(db, user, request)


async def generate_manual_trade_review(trade_payload: dict, db, user: Optional[dict] = None) -> str:
    request = prepare_manual_trade_review_request(trade_payload)
    return await _run_agent_request(db, user, request)


async def generate_market_data_summary(db, user: Optional[dict] = None) -> str:
    request = prepare_market_data_summary_request(db)
    if request.get("plain_text"):
        return request["plain_text"]
    return await _run_agent_request(db, user, request)
