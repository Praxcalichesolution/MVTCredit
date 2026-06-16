"""
api/chat.py — Streaming SSE chat endpoint for MVT Credit AI Copilot.
CRITICAL RULE: Python calculates ALL financial figures. AI only narrates.
"""
import json
import logging
from datetime import datetime
import time
from typing import Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database.db import get_db
from api.auth import get_current_user

router = APIRouter()
logger = logging.getLogger("mvt_credit.api.chat")


# ── Request model ──────────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    message: str
    screen_context: Optional[str] = "dashboard"
    record_context: Optional[str] = None   # JSON string of open record
    last_action: Optional[str] = None
    session_id: Optional[str] = None
    agent_key: Optional[str] = "chat_copilot"


# ── Helpers ────────────────────────────────────────────────────────────────────

def _get_history(db: Session, user_id: int, session_id: str, limit: int = 10) -> list:
    from database.models import ChatHistory

    messages = (
        db.query(ChatHistory)
        .filter(
            ChatHistory.user_id == user_id,
            ChatHistory.session_id == session_id,
        )
        .order_by(ChatHistory.timestamp.desc())
        .limit(limit)
        .all()
    )
    return list(reversed(messages))


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.post("/")
async def chat(
    msg: ChatMessage,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Streaming SSE copilot endpoint.
    Returns text/event-stream with data: {"chunk": "..."} events.
    Final event: data: {"done": true}.
    """
    from database.models import ChatHistory
    from ai.credit_copilot import answer_question
    from ai.copilot_support import plan_copilot_support
    from ai.observability import log_agent_execution

    user_id = current_user.get("id", 1)
    session_id = (
        msg.session_id or f"session_{user_id}_{datetime.utcnow().date()}"
    )

    # Parse record_context JSON
    record_ctx: dict = {}
    if msg.record_context:
        try:
            record_ctx = json.loads(msg.record_context)
        except Exception:
            record_ctx = {}

    # Retrieve last 10 messages for history
    history_rows = _get_history(db, user_id, session_id)
    history = [{"role": h.role, "content": h.content} for h in history_rows]
    support_plan = plan_copilot_support(msg.message, msg.screen_context or "dashboard")

    # Save user message to DB
    try:
        db.add(ChatHistory(
            user_id=user_id,
            session_id=session_id,
            role="user",
            content=msg.message,
            screen_context=msg.screen_context,
            record_context=msg.record_context,
            last_action=msg.last_action,
        ))
        db.commit()
    except Exception as exc:
        logger.warning("Failed to save user message: %s", exc)
        db.rollback()

    async def generate():
        full_response = ""
        started_at = time.perf_counter()
        try:
            if support_plan.bypass_ai and support_plan.direct_response:
                full_response = support_plan.direct_response
                yield f"data: {json.dumps({'chunk': full_response})}\n\n"
            else:
                async for chunk in answer_question(
                    db=db,
                    question=msg.message,
                    user=current_user,
                    screen_context=msg.screen_context or "dashboard",
                    record_context=record_ctx,
                    history=history,
                    agent_key=msg.agent_key or "chat_copilot",
                    extra_context=support_plan.extra_context,
                ):
                    full_response += chunk
                    yield f"data: {json.dumps({'chunk': chunk})}\n\n"

            yield f"data: {json.dumps({'done': True, 'actions': support_plan.actions, 'help_matches': support_plan.help_matches})}\n\n"

            # Save assistant response
            try:
                db.add(ChatHistory(
                    user_id=user_id,
                    session_id=session_id,
                    role="assistant",
                    content=full_response,
                    screen_context=msg.screen_context,
                    record_context=msg.record_context,
                ))
                db.commit()
            except Exception as exc:
                logger.warning("Failed to save assistant response: %s", exc)
                db.rollback()

            log_agent_execution(
                db,
                agent_key=msg.agent_key or "chat_copilot",
                feature_key="chat_copilot",
                entrypoint="/api/chat",
                user=current_user,
                screen_context=msg.screen_context or "dashboard",
                record_context=record_ctx,
                input_excerpt=msg.message,
                output_excerpt=full_response,
                latency_ms=int((time.perf_counter() - started_at) * 1000),
                success=True,
            )

        except Exception as exc:
            logger.error("Chat stream error: %s", exc)
            log_agent_execution(
                db,
                agent_key=msg.agent_key or "chat_copilot",
                feature_key="chat_copilot",
                entrypoint="/api/chat",
                user=current_user,
                screen_context=msg.screen_context or "dashboard",
                record_context=record_ctx,
                input_excerpt=msg.message,
                output_excerpt=full_response,
                latency_ms=int((time.perf_counter() - started_at) * 1000),
                success=False,
                error_message=str(exc),
            )
            error_msg = f"[AI service error: {str(exc)[:100]}]"
            yield f"data: {json.dumps({'chunk': error_msg})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/message")
async def chat_message(
    msg: ChatMessage,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Alias for POST / — accepts the same body."""
    return await chat(msg, db, current_user)


@router.get("/history")
async def get_history(
    session_id: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return chat history for the current user (optionally filtered by session)."""
    from database.models import ChatHistory

    user_id = current_user.get("id", 1)
    query = db.query(ChatHistory).filter(ChatHistory.user_id == user_id)
    if session_id:
        query = query.filter(ChatHistory.session_id == session_id)
    messages = query.order_by(ChatHistory.timestamp.desc()).limit(limit).all()

    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "screen_context": m.screen_context,
            "session_id": m.session_id,
            "timestamp": str(m.timestamp),
        }
        for m in reversed(messages)
    ]
