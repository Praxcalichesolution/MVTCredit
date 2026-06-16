"""
Main chat handler for MVT Credit AI Copilot.
Streaming SSE generator. AI narrates; Python calculates everything.
"""
from typing import AsyncGenerator, List, Optional

from sqlalchemy.orm import Session

from ai.agent_runtime import compose_agent_prompts
from ai.client import ai_client
from ai.context_builder import build_context


async def answer_question(
    db: Session,
    question: str,
    user: dict,
    screen_context: str = "dashboard",
    record_context: Optional[dict] = None,
    history: Optional[List[dict]] = None,
    agent_key: str = "chat_copilot",
    extra_context: str = "",
) -> AsyncGenerator[str, None]:
    """Streaming generator yielding text chunks for SSE response."""
    live_context = build_context(screen_context, record_context or {}, db, user)
    if extra_context:
        live_context = f"{live_context}\n\n{extra_context}".strip()

    messages = list(history or [])
    messages.append({"role": "user", "content": question})
    history_text = "\n".join(
        f"[{m['role'].upper()}]: {m['content']}" for m in messages
    )

    prompts = compose_agent_prompts(
        db,
        agent_key,
        user,
        live_context=live_context,
        question=question,
        history_text=history_text,
        screen_context=screen_context,
        record_context=record_context or {},
    )

    async for chunk in ai_client.generate(
        prompts.system_prompt,
        prompts.user_prompt,
        model=prompts.model_override,
        temperature=prompts.temperature,
        max_tokens=prompts.max_tokens,
    ):
        yield chunk
