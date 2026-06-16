"""
AI Studio endpoints for agent configuration and persistent user AI context.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ai.agent_runtime import (
    compose_agent_prompts,
    ensure_default_ai_studio,
    get_agent_definition,
    get_or_create_user_context_profile,
    serialise_agent,
    serialise_user_context,
)
from ai.context_builder import build_context
from ai.client import ai_client
from ai.observability import log_agent_execution
from api.auth import get_current_user
from database.db import get_db
from database.models import AIAgentDefinition
import time

router = APIRouter()


class AgentUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    task_prompt_template: Optional[str] = None
    output_instructions: Optional[str] = None
    model_override: Optional[str] = None
    temperature: Optional[float] = Field(default=None, ge=0, le=2)
    max_tokens: Optional[int] = Field(default=None, ge=64, le=32000)
    allowed_screens: Optional[str] = None
    allowed_roles: Optional[str] = None
    is_active: Optional[bool] = None
    sort_order: Optional[int] = None


class AgentTestRequest(BaseModel):
    question: str = "Generate a concise test response for this agent."
    screen_context: Optional[str] = "dashboard"
    record_context: Optional[str] = ""
    task_context: Optional[str] = ""


class UserContextUpdate(BaseModel):
    role_profile: Optional[str] = ""
    industries_covered: Optional[str] = ""
    commodities_covered: Optional[str] = ""
    regions_covered: Optional[str] = ""
    preferred_answer_style: Optional[str] = ""
    risk_appetite: Optional[str] = ""
    default_focus_areas: Optional[str] = ""
    analyst_preferences: Optional[str] = ""
    context_notes: Optional[str] = ""


@router.get("/overview")
async def get_overview(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    ensure_default_ai_studio(db)
    agents = (
        db.query(AIAgentDefinition)
        .order_by(AIAgentDefinition.sort_order.asc(), AIAgentDefinition.name.asc())
        .all()
    )
    profile = get_or_create_user_context_profile(db, current_user)
    return {
        "agents": [serialise_agent(agent) for agent in agents],
        "my_context": serialise_user_context(profile, current_user),
        "categories": [
            "desk_copilot",
            "briefing",
            "analysis",
            "controls",
            "structuring",
            "monitoring",
            "specialist",
        ],
        "screen_options": [
            "dashboard",
            "counterparties",
            "counterparty-detail",
            "limits",
            "pre-deal",
            "exposures",
            "breaches",
            "breach-detail",
            "ratings",
            "config",
        ],
    }


@router.get("/agents")
async def list_agents(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    ensure_default_ai_studio(db)
    agents = (
        db.query(AIAgentDefinition)
        .order_by(AIAgentDefinition.sort_order.asc(), AIAgentDefinition.name.asc())
        .all()
    )
    return {"agents": [serialise_agent(agent) for agent in agents]}


@router.get("/agents/{agent_key}")
async def get_agent(
    agent_key: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    ensure_default_ai_studio(db)
    return {"agent": serialise_agent(get_agent_definition(db, agent_key))}


@router.put("/agents/{agent_key}")
async def update_agent(
    agent_key: str,
    body: AgentUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    ensure_default_ai_studio(db)
    agent = get_agent_definition(db, agent_key)
    for field, value in body.model_dump(exclude_unset=True).items():
        if field == "is_active":
            setattr(agent, field, 1 if value else 0)
        elif value is not None:
            setattr(agent, field, value)
    agent.version = int(agent.version or 1) + 1
    db.commit()
    db.refresh(agent)
    return {"message": f"Updated {agent.name}", "agent": serialise_agent(agent)}


@router.post("/agents/{agent_key}/test")
async def test_agent(
    agent_key: str,
    body: AgentTestRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    started_at = time.perf_counter()
    live_context = build_context(
        body.screen_context or "dashboard",
        {},
        db,
        current_user,
    )
    prompts = compose_agent_prompts(
        db,
        agent_key,
        current_user,
        live_context=live_context,
        task_context=body.task_context or "",
        question=body.question,
        screen_context=body.screen_context or "dashboard",
        record_context=body.record_context or "",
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
        agent_key=prompts.agent_key,
        feature_key="ai_studio_test",
        entrypoint="/api/ai-studio/agents/{agent_key}/test",
        user=current_user,
        screen_context=body.screen_context or "dashboard",
        record_context=body.record_context or "",
        prompt_version=prompts.version,
        input_excerpt=body.question,
        output_excerpt=response,
        latency_ms=int((time.perf_counter() - started_at) * 1000),
        success=True,
    )
    return {
        "agent_key": prompts.agent_key,
        "agent_name": prompts.name,
        "version": prompts.version,
        "settings": {
            "model_override": prompts.model_override,
            "temperature": prompts.temperature,
            "max_tokens": prompts.max_tokens,
        },
        "rendered_system_prompt": prompts.system_prompt,
        "rendered_user_prompt": prompts.user_prompt,
        "response": response,
    }


@router.get("/my-context")
async def get_my_context(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    profile = get_or_create_user_context_profile(db, current_user)
    return {"profile": serialise_user_context(profile, current_user)}


@router.put("/my-context")
async def update_my_context(
    body: UserContextUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    profile = get_or_create_user_context_profile(db, current_user)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(profile, field, value or "")
    db.commit()
    db.refresh(profile)
    return {"message": "AI context updated", "profile": serialise_user_context(profile, current_user)}
