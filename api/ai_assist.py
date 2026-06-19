"""
api/ai_assist.py - On-demand AI assist endpoints (single-shot, streaming SSE).
All endpoints stream results as text/event-stream.
"""
import json
import logging
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from api.auth import get_current_user
from database.db import get_db

router = APIRouter()
logger = logging.getLogger("mvt_credit.api.ai_assist")


async def _stream_text(text: str):
    """Yield a pre-computed string as SSE chunks."""
    chunk_size = 40
    for i in range(0, len(text), chunk_size):
        chunk = text[i:i + chunk_size]
        yield f"data: {json.dumps({'chunk': chunk})}\n\n"
    yield f"data: {json.dumps({'done': True})}\n\n"


async def _stream_generate(
    system_prompt: str,
    user_prompt: str,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
):
    """Stream AI generation as SSE chunks."""
    from ai.client import ai_client

    try:
        async for chunk in ai_client.generate(
            system_prompt,
            user_prompt,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        ):
            yield f"data: {json.dumps({'chunk': chunk})}\n\n"
    except Exception as exc:
        logger.error("AI generation error: %s", exc)
        yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:100]}]'})}\n\n"

    yield f"data: {json.dumps({'done': True})}\n\n"


async def _stream_text_chunks(chunks):
    async for chunk in chunks:
        yield f"data: {json.dumps({'chunk': chunk})}\n\n"
    yield f"data: {json.dumps({'done': True})}\n\n"


_SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",
}


class LimitRecommendationBody(BaseModel):
    limit_id: Optional[int] = None
    counterparty_id: Optional[int] = None
    limit_type: Optional[str] = "MAR"
    tenor_days: Optional[int] = 365
    force_refresh: Optional[bool] = False


class ManualTradeReviewBody(BaseModel):
    counterparty_id: Optional[int] = None
    internal_entity: Optional[str] = None
    trade_type: Optional[str] = None
    product: Optional[str] = None
    direction: Optional[str] = None
    notional_volume: Optional[float] = None
    volume_unit: Optional[str] = None
    trade_date: Optional[str] = None
    delivery_start: Optional[str] = None
    delivery_end: Optional[str] = None
    price_type: Optional[str] = None
    fixed_price: Optional[float] = None
    current_mtm: Optional[float] = None
    trade_currency: Optional[str] = "USD"
    mtm_source: Optional[str] = "Manual"
    hypothetical_flag: Optional[bool] = False
    status: Optional[str] = "Active"


class PreDealAdviceBody(BaseModel):
    check_result: dict
    ask_for_fix: Optional[bool] = False


@router.post("/counterparty-brief/{counterparty_id}")
async def counterparty_brief(
    counterparty_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Generate a credit brief narrative for this counterparty (streaming)."""
    from ai.summariser import prepare_counterparty_brief_request, stream_agent_request

    async def generate():
        try:
            request = prepare_counterparty_brief_request(counterparty_id, db)
            async for event in _stream_text_chunks(stream_agent_request(db, current_user, request)):
                yield event
        except Exception as exc:
            logger.error("counterparty_brief cp=%d error: %s", counterparty_id, exc)
            yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:150]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.post("/breach-triage/{excess_id}")
async def breach_triage(
    excess_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Generate triage note for a breach (streaming)."""
    from ai.summariser import prepare_breach_triage_request, stream_agent_request

    async def generate():
        try:
            request = prepare_breach_triage_request(excess_id, db)
            async for event in _stream_text_chunks(stream_agent_request(db, current_user, request)):
                yield event
        except Exception as exc:
            logger.error("breach_triage excess=%d error: %s", excess_id, exc)
            yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:150]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.post("/exposure-narrative")
async def exposure_narrative(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Generate morning exposure narrative (streaming)."""
    from ai.summariser import prepare_exposure_narrative_request, stream_agent_request

    async def generate():
        try:
            request = prepare_exposure_narrative_request(db)
            async for event in _stream_text_chunks(stream_agent_request(db, current_user, request)):
                yield event
        except Exception as exc:
            logger.error("exposure_narrative error: %s", exc)
            yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:150]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.post("/limit-recommendation")
async def limit_recommendation(
    body: LimitRecommendationBody,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Recommend a limit size (streaming). Resolves counterparty from limit_id if needed."""
    from ai.summariser import prepare_limit_recommendation_request, stream_agent_request
    from database.models import CreditLimit

    cp_id = body.counterparty_id
    limit_row = None
    if not cp_id and body.limit_id:
        limit_row = db.query(CreditLimit).filter(CreditLimit.id == body.limit_id).first()
        if limit_row:
            cp_id = limit_row.counterparty_id

    if not cp_id:
        raise HTTPException(status_code=400, detail="Provide counterparty_id or limit_id")

    if limit_row and limit_row.ai_recommendation and not body.force_refresh:
        return StreamingResponse(
            _stream_text(limit_row.ai_recommendation),
            media_type="text/event-stream",
            headers=_SSE_HEADERS,
        )

    async def generate():
        try:
            request = prepare_limit_recommendation_request(
                cp_id,
                body.limit_type or "MAR",
                body.tenor_days or 365,
                db,
            )
            parts = []
            async for chunk in stream_agent_request(db, current_user, request):
                parts.append(chunk)
                yield f"data: {json.dumps({'chunk': chunk})}\n\n"
            recommendation = "".join(parts)
            if limit_row is not None:
                limit_row.ai_recommendation = recommendation
                db.commit()
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as exc:
            logger.error("limit_recommendation error: %s", exc)
            yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:150]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.post("/manual-trade-review")
async def manual_trade_review(
    body: ManualTradeReviewBody,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from ai.summariser import prepare_manual_trade_review_request, stream_agent_request

    async def generate():
        try:
            request = prepare_manual_trade_review_request(body.model_dump())
            async for event in _stream_text_chunks(stream_agent_request(db, current_user, request)):
                yield event
        except Exception as exc:
            logger.error("manual_trade_review error: %s", exc)
            yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:150]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.post("/market-data-summary")
async def market_data_summary(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from ai.summariser import prepare_market_data_summary_request, stream_agent_request

    async def generate():
        try:
            request = prepare_market_data_summary_request(db)
            async for event in _stream_text_chunks(stream_agent_request(db, current_user, request)):
                yield event
        except Exception as exc:
            logger.error("market_data_summary error: %s", exc)
            yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:150]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.post("/pre-deal-advice")
async def pre_deal_advice(
    body: PreDealAdviceBody,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from ai.pre_deal_advisor import explain_block, suggest_alternatives

    async def generate():
        try:
            if body.ask_for_fix:
                response = await suggest_alternatives(body.check_result, db)
            else:
                response = await explain_block(body.check_result, db)
            async for event in _stream_text(response):
                yield event
        except Exception as exc:
            logger.error("pre_deal_advice error: %s", exc)
            yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:150]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.post("/review-advice/{counterparty_id}")
async def review_advice(
    counterparty_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    from ai.summariser import prepare_counterparty_brief_request, stream_agent_request

    async def generate():
        try:
            request = prepare_counterparty_brief_request(counterparty_id, db)
            async for event in _stream_text_chunks(stream_agent_request(db, current_user, request)):
                yield event
        except Exception as exc:
            logger.error("review_advice error: %s", exc)
            yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:150]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.post("/risk-scan")
async def risk_scan(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Scan all counterparties and generate a risk narrative (streaming)."""
    from ai.agent_runtime import compose_agent_prompts
    from ai.context_builder import build_context
    from ai.observability import log_agent_execution
    from calculators.exposure import calc_total_exposure_summary
    from database.models import Counterparty, CreditLimit, Excess

    async def generate():
        started_at = time.perf_counter()
        try:
            summary = calc_total_exposure_summary(db)
            open_breaches = db.query(Excess).filter(Excess.status == "Open").all()
            watchlist = db.query(Counterparty).filter(Counterparty.status == "Watchlist").all()

            limits = db.query(CreditLimit).filter(
                CreditLimit.status == "Open",
                CreditLimit.limit_amount > 0,
            ).all()
            critical_limits = [
                limit_row for limit_row in limits
                if (float(limit_row.used_amount or 0) / float(limit_row.limit_amount) * 100) > 90
            ]
            warn_limits = [
                limit_row for limit_row in limits
                if 75 <= (float(limit_row.used_amount or 0) / float(limit_row.limit_amount) * 100) <= 90
            ]

            lines = [
                "FULL PORTFOLIO RISK SCAN",
                f"Counterparties: {len(summary)} active",
                f"Open Breaches: {len(open_breaches)}",
                f"Watchlist: {len(watchlist)}",
                f"Limits >90% utilised: {len(critical_limits)}",
                f"Limits 75-90% utilised: {len(warn_limits)}",
                "",
                "TOP EXPOSURES:",
            ]
            for row in summary[:8]:
                lines.append(
                    f"  {row['legal_name']}: net {row['total_net_exposure']:,.0f} USD "
                    f"({row['pct_of_total']:.1f}%)"
                )

            if open_breaches:
                lines += ["", "OPEN BREACHES:"]
                for breach in open_breaches[:5]:
                    lines.append(
                        f"  #{breach.id}: {breach.excess_type} | "
                        f"Amount: {float(breach.excess_amount or 0):,.0f}"
                    )

            prompts = compose_agent_prompts(
                db,
                "risk_scan",
                current_user,
                live_context=build_context("dashboard", {}, db, current_user),
                task_context="\n".join(lines),
                question="Run a portfolio-wide risk scan for the current book.",
                screen_context="dashboard",
                record_context="Portfolio overview",
            )
            async for event in _stream_generate(
                prompts.system_prompt,
                prompts.user_prompt,
                model=prompts.model_override,
                temperature=prompts.temperature,
                max_tokens=prompts.max_tokens,
            ):
                yield event
            log_agent_execution(
                db,
                agent_key=prompts.agent_key,
                feature_key="risk_scan",
                entrypoint="/api/ai-assist/risk-scan",
                user=current_user,
                screen_context="dashboard",
                record_context="Portfolio overview",
                prompt_version=prompts.version,
                input_excerpt="Run a portfolio-wide risk scan for the current book.",
                output_excerpt="Risk scan streamed to client.",
                latency_ms=int((time.perf_counter() - started_at) * 1000),
                success=True,
            )
        except Exception as exc:
            logger.error("risk_scan error: %s", exc)
            log_agent_execution(
                db,
                agent_key="risk_scan",
                feature_key="risk_scan",
                entrypoint="/api/ai-assist/risk-scan",
                user=current_user,
                screen_context="dashboard",
                record_context="Portfolio overview",
                input_excerpt="Run a portfolio-wide risk scan for the current book.",
                output_excerpt="",
                latency_ms=int((time.perf_counter() - started_at) * 1000),
                success=False,
                error_message=str(exc),
            )
            yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:150]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers=_SSE_HEADERS)


@router.get("/morning-brief")
@router.post("/morning-brief")
async def morning_brief(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return cached morning brief or generate fresh (streaming)."""
    from ai.summariser import prepare_exposure_narrative_request, stream_agent_request
    from database.models import AppConfig

    cache_key = f"ai.morning_brief_cache.user_{current_user.get('id', 0)}"

    try:
        row = db.query(AppConfig).filter(AppConfig.key == cache_key).first()
        if row and row.value:
            async def serve_cached():
                async for event in _stream_text(row.value):
                    yield event

            return StreamingResponse(
                serve_cached(),
                media_type="text/event-stream",
                headers=_SSE_HEADERS,
            )
    except Exception:
        pass

    async def generate_fresh():
        try:
            request = prepare_exposure_narrative_request(db)
            parts = []
            async for chunk in stream_agent_request(db, current_user, request):
                parts.append(chunk)
                yield f"data: {json.dumps({'chunk': chunk})}\n\n"
            narrative = "".join(parts)

            try:
                row = db.query(AppConfig).filter(AppConfig.key == cache_key).first()
                if row:
                    row.value = narrative
                else:
                    db.add(
                        AppConfig(
                            key=cache_key,
                            value=narrative,
                            description="AI morning brief cache per user",
                        )
                    )
                db.commit()
            except Exception as cache_exc:
                logger.warning("Failed to cache morning brief: %s", cache_exc)

            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as exc:
            logger.error("morning_brief error: %s", exc)
            yield f"data: {json.dumps({'chunk': f'[Error: {str(exc)[:150]}]'})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(generate_fresh(), media_type="text/event-stream", headers=_SSE_HEADERS)
