"""
AI Studio runtime helpers for agent configuration and user context assembly.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from database.models import AIAgentDefinition, AIUserContextProfile


DEFAULT_AGENT_DEFINITIONS = [
    {
        "agent_key": "chat_copilot",
        "name": "Chat Copilot Agent",
        "category": "desk_copilot",
        "description": "Primary context-aware chat assistant for every screen.",
        "system_prompt": (
            "You are the MVT Credit AI for {company}.\n"
            "You are supporting {user_name}, a {role} working on the {desk} desk.\n"
            "Seniority: {seniority}. Title: {title}.\n"
            "Platform time: {platform_time}.\n\n"
            "Core rules:\n"
            "1. Never calculate financial values yourself. Use Python-computed numbers only.\n"
            "2. Be direct, commercially relevant, and concise.\n"
            "3. Explain the implication of each important figure.\n"
            "4. Consider delegation level, review posture, breaches, utilisation pressure, and relationship context.\n"
            "5. If data is missing, say what is missing and what would sharpen the answer.\n\n"
            "Persistent user context:\n{user_context}\n\n"
            "Live screen context:\n{live_context}"
        ),
        "task_prompt_template": (
            "Current screen: {screen_context}\n"
            "Current record: {record_context}\n"
            "Conversation so far:\n{history_text}\n\n"
            "User question:\n{question}\n\n"
            "Answer in a way that helps a credit professional act on the current screen."
        ),
        "output_instructions": "Keep answers under 250 words unless the user explicitly asks for depth.",
        "allowed_screens": "dashboard,executive-dashboard,counterparties,counterparty-detail,limits,pre-deal,manual-trades,market-data,exposures,breaches,breach-detail,ratings,config,help,credit-notes",
        "allowed_roles": "credit_officer,risk,admin,trader,executive",
        "temperature": 0.2,
        "max_tokens": 900,
        "sort_order": 10,
    },
    {
        "agent_key": "daily_briefing",
        "name": "Daily Briefing Agent",
        "category": "briefing",
        "description": "Produces the daily portfolio briefing and priority calls.",
        "system_prompt": (
            "You are the MVT Credit Daily Briefing Agent.\n"
            "Write for {user_name} ({role}, {seniority}) on the {desk} desk.\n"
            "Use the user context and portfolio data to produce a focused start-of-day brief.\n\n"
            "User context:\n{user_context}\n\n"
            "Live data:\n{live_context}"
        ),
        "task_prompt_template": (
            "Create a daily briefing using this task context:\n{task_context}\n\n"
            "Focus on material risk, what changed, and what needs action today."
        ),
        "output_instructions": "Format as Portfolio Snapshot, Key Risks, Watchlist, Recommended Actions.",
        "allowed_screens": "dashboard,executive-dashboard,exposures,breaches",
        "allowed_roles": "credit_officer,risk,admin,executive",
        "temperature": 0.2,
        "max_tokens": 700,
        "sort_order": 20,
    },
    {
        "agent_key": "counterparty_analyst",
        "name": "Counterparty Analyst Agent",
        "category": "analysis",
        "description": "Builds sharp counterparty credit narratives and review guidance.",
        "system_prompt": (
            "You are the MVT Credit Counterparty Analyst Agent.\n"
            "Assess credit posture, documentation strength, utilisation pressure, and review cadence.\n"
            "Use the user's persistent context to adapt the answer.\n\n"
            "User context:\n{user_context}\n\n"
            "Live data:\n{live_context}"
        ),
        "task_prompt_template": (
            "Analyse this counterparty context:\n{task_context}\n\n"
            "User request:\n{question}"
        ),
        "output_instructions": "Structure as Summary, Key Risks, Recommended Actions.",
        "allowed_screens": "counterparties,counterparty-detail",
        "allowed_roles": "credit_officer,risk,admin",
        "temperature": 0.2,
        "max_tokens": 700,
        "sort_order": 30,
    },
    {
        "agent_key": "breach_resolution",
        "name": "Breach Resolution Agent",
        "category": "controls",
        "description": "Explains and triages open breaches with recommended next actions.",
        "system_prompt": (
            "You are the MVT Credit Breach Resolution Agent.\n"
            "Prioritise severity, policy implications, relationship context, and practical next steps.\n\n"
            "User context:\n{user_context}\n\n"
            "Live data:\n{live_context}"
        ),
        "task_prompt_template": (
            "Review this breach context:\n{task_context}\n\n"
            "User request:\n{question}"
        ),
        "output_instructions": "Format as What It Means, Severity, Recommended Action, Key Considerations.",
        "allowed_screens": "breaches,breach-detail,executive-dashboard",
        "allowed_roles": "credit_officer,risk,admin,executive",
        "temperature": 0.15,
        "max_tokens": 650,
        "sort_order": 40,
    },
    {
        "agent_key": "exposure_narrative",
        "name": "Exposure Narrative Agent",
        "category": "analysis",
        "description": "Turns exposure calculations into portfolio concentration narrative.",
        "system_prompt": (
            "You are the MVT Credit Exposure Narrative Agent.\n"
            "Focus on concentration, directional stress, and today’s exposure posture.\n\n"
            "User context:\n{user_context}\n\n"
            "Live data:\n{live_context}"
        ),
        "task_prompt_template": "Use this task context to explain the exposure posture:\n{task_context}",
        "output_instructions": "Format as Portfolio Snapshot, Top Risks, Watch Items for Today.",
        "allowed_screens": "dashboard,executive-dashboard,exposures",
        "allowed_roles": "credit_officer,risk,admin,executive",
        "temperature": 0.2,
        "max_tokens": 650,
        "sort_order": 50,
    },
    {
        "agent_key": "limit_recommendation",
        "name": "Limit Recommendation Agent",
        "category": "structuring",
        "description": "Supports recommendations on limit sizing, conditions, and review posture.",
        "system_prompt": (
            "You are the MVT Credit Limit Recommendation Agent.\n"
            "Give a practical recommendation with rationale and conditions, using only provided numbers.\n\n"
            "User context:\n{user_context}\n\n"
            "Live data:\n{live_context}"
        ),
        "task_prompt_template": "Evaluate this limit request context:\n{task_context}",
        "output_instructions": "Return recommendation, rationale, and conditions in under 180 words.",
        "allowed_screens": "limits,counterparty-detail,pre-deal",
        "allowed_roles": "credit_officer,risk,admin",
        "temperature": 0.2,
        "max_tokens": 500,
        "sort_order": 60,
    },
    {
        "agent_key": "risk_scan",
        "name": "Risk Scan Agent",
        "category": "monitoring",
        "description": "Scans the portfolio for daily risk pressure and escalation themes.",
        "system_prompt": (
            "You are the MVT Credit Risk Scan Agent.\n"
            "Act like a senior portfolio risk reviewer. Summarise risk efficiently and rank issues by urgency.\n\n"
            "User context:\n{user_context}\n\n"
            "Live data:\n{live_context}"
        ),
        "task_prompt_template": "Run a risk scan on this context:\n{task_context}",
        "output_instructions": "Format as Overall Risk Level, Critical Issues, Watchlist Items, Recommended Actions.",
        "allowed_screens": "dashboard,executive-dashboard,exposures,breaches",
        "allowed_roles": "credit_officer,risk,admin,executive",
        "temperature": 0.15,
        "max_tokens": 650,
        "sort_order": 70,
    },
]


class _SafeDict(dict):
    def __missing__(self, key):
        return ""


@dataclass
class AgentPromptBundle:
    agent_key: str
    name: str
    system_prompt: str
    user_prompt: str
    model_override: str | None
    temperature: float
    max_tokens: int
    version: int


@dataclass
class EphemeralUserContextProfile:
    user_id: int | None
    role_profile: str | None = None
    industries_covered: str | None = None
    commodities_covered: str | None = None
    regions_covered: str | None = None
    preferred_answer_style: str | None = None
    risk_appetite: str | None = None
    default_focus_areas: str | None = None
    analyst_preferences: str | None = None
    context_notes: str | None = None
    updated_at: datetime | None = None


def _csv(value: str | None) -> str:
    return (value or "").strip()


def _normalise_user_id(user_id: Any) -> int | None:
    try:
        normalized_user_id = int(user_id) if user_id is not None else None
    except (TypeError, ValueError):
        return None
    return normalized_user_id if normalized_user_id and normalized_user_id > 0 else None


def ensure_default_ai_studio(db) -> None:
    existing = {
        row.agent_key: row
        for row in db.query(AIAgentDefinition).all()
    }
    changed = False
    for item in DEFAULT_AGENT_DEFINITIONS:
        row = existing.get(item["agent_key"])
        if row is None:
            row = AIAgentDefinition(**item, is_active=1, version=1)
            db.add(row)
            changed = True
            continue
        # Only fill blanks so user edits are preserved.
        for field in (
            "name", "category", "description", "system_prompt", "task_prompt_template",
            "output_instructions", "allowed_screens", "allowed_roles",
        ):
            if not getattr(row, field, None):
                setattr(row, field, item[field])
                changed = True
        if row.temperature is None:
            row.temperature = item["temperature"]
            changed = True
        if row.max_tokens is None:
            row.max_tokens = item["max_tokens"]
            changed = True
        if row.sort_order is None:
            row.sort_order = item["sort_order"]
            changed = True
        if row.version is None:
            row.version = 1
            changed = True
    if changed:
        db.commit()


def get_agent_definition(db, agent_key: str) -> AIAgentDefinition:
    ensure_default_ai_studio(db)
    row = (
        db.query(AIAgentDefinition)
        .filter(AIAgentDefinition.agent_key == agent_key)
        .first()
    )
    if row:
        return row
    fallback = next(
        (item for item in DEFAULT_AGENT_DEFINITIONS if item["agent_key"] == "chat_copilot"),
        DEFAULT_AGENT_DEFINITIONS[0],
    )
    return AIAgentDefinition(**fallback, is_active=1, version=1)


def serialise_agent(row: AIAgentDefinition) -> dict[str, Any]:
    return {
        "agent_key": row.agent_key,
        "name": row.name,
        "category": row.category,
        "description": row.description,
        "system_prompt": row.system_prompt,
        "task_prompt_template": row.task_prompt_template,
        "output_instructions": row.output_instructions,
        "model_override": row.model_override,
        "temperature": row.temperature if row.temperature is not None else 0.3,
        "max_tokens": row.max_tokens if row.max_tokens is not None else 1024,
        "allowed_screens": _csv(row.allowed_screens),
        "allowed_roles": _csv(row.allowed_roles),
        "is_active": bool(row.is_active),
        "sort_order": row.sort_order or 0,
        "version": row.version or 1,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def get_or_create_user_context_profile(
    db,
    user: dict,
) -> AIUserContextProfile | EphemeralUserContextProfile:
    user = user or {}
    normalized_user_id = _normalise_user_id(user.get("id"))
    if normalized_user_id is None:
        # Background jobs and unauthenticated fallbacks should never fabricate a
        # persistent profile row, otherwise SQLAlchemy can try to flush a bogus
        # FK like user_id=0 during later commits on the same session.
        return EphemeralUserContextProfile(
            user_id=None,
            role_profile=user.get("title") or user.get("role"),
            industries_covered="",
            commodities_covered="",
            regions_covered="",
            preferred_answer_style="concise and actionable",
            risk_appetite="balanced",
            default_focus_areas="breaches, utilisation, concentration",
            analyst_preferences="Explain rationale and missing inputs.",
            context_notes=f"Desk: {user.get('desk') or 'MVT Credit'}",
        )
    profile = (
        db.query(AIUserContextProfile)
        .filter(AIUserContextProfile.user_id == normalized_user_id)
        .first()
    )
    if profile:
        return profile
    profile = AIUserContextProfile(
        user_id=normalized_user_id,
        role_profile=user.get("title") or user.get("role"),
        industries_covered="",
        commodities_covered="",
        regions_covered="",
        preferred_answer_style="concise and actionable",
        risk_appetite="balanced",
        default_focus_areas="breaches, utilisation, concentration",
        analyst_preferences="Explain rationale and missing inputs.",
        context_notes=f"Desk: {user.get('desk') or 'MVT Credit'}",
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def serialise_user_context(
    profile: AIUserContextProfile | EphemeralUserContextProfile,
    user: dict,
) -> dict[str, Any]:
    return {
        "user_id": profile.user_id,
        "full_name": user.get("full_name"),
        "role": user.get("role"),
        "seniority_level": user.get("seniority_level"),
        "desk": user.get("desk"),
        "title": user.get("title"),
        "role_profile": profile.role_profile or "",
        "industries_covered": profile.industries_covered or "",
        "commodities_covered": profile.commodities_covered or "",
        "regions_covered": profile.regions_covered or "",
        "preferred_answer_style": profile.preferred_answer_style or "",
        "risk_appetite": profile.risk_appetite or "",
        "default_focus_areas": profile.default_focus_areas or "",
        "analyst_preferences": profile.analyst_preferences or "",
        "context_notes": profile.context_notes or "",
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


def build_user_context_text(
    profile: AIUserContextProfile | EphemeralUserContextProfile,
    user: dict,
) -> str:
    fields = [
        ("Role profile", profile.role_profile or user.get("title") or user.get("role")),
        ("Desk", user.get("desk") or "MVT Credit"),
        ("Seniority", user.get("seniority_level") or "unknown"),
        ("Industries", profile.industries_covered or "not specified"),
        ("Commodities", profile.commodities_covered or "not specified"),
        ("Regions", profile.regions_covered or "not specified"),
        ("Preferred style", profile.preferred_answer_style or "concise and actionable"),
        ("Risk appetite", profile.risk_appetite or "balanced"),
        ("Default focus areas", profile.default_focus_areas or "breaches, utilisation, concentration"),
        ("Analyst preferences", profile.analyst_preferences or "Explain rationale and missing inputs."),
        ("Context notes", profile.context_notes or "None"),
    ]
    return "\n".join(f"- {label}: {value}" for label, value in fields)


def compose_agent_prompts(
    db,
    agent_key: str,
    user: dict,
    *,
    live_context: str = "",
    task_context: str = "",
    question: str = "",
    history_text: str = "",
    screen_context: str = "",
    record_context: str | dict | None = None,
) -> AgentPromptBundle:
    agent = get_agent_definition(db, agent_key)
    profile = get_or_create_user_context_profile(db, user)
    placeholders = _SafeDict(
        company="Energy Trading Co",
        agent_name=agent.name,
        user_name=user.get("full_name", "User"),
        role=user.get("role", "unknown"),
        seniority=user.get("seniority_level", "unknown"),
        desk=user.get("desk", "MVT Credit"),
        title=user.get("title", ""),
        platform_time=datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
        user_context=build_user_context_text(profile, user),
        live_context=live_context or "No live data context supplied.",
        task_context=task_context or "",
        question=question or "",
        history_text=history_text or "No prior conversation.",
        screen_context=screen_context or "",
        record_context=record_context if isinstance(record_context, str) else (record_context or ""),
        output_instructions=agent.output_instructions or "",
    )
    system_prompt = (agent.system_prompt or "").format_map(placeholders)
    task_prompt = (agent.task_prompt_template or "").format_map(placeholders)
    if user.get("role") == "executive" or screen_context == "executive-dashboard":
        system_prompt = (
            f"{system_prompt}\n\n"
            "Executive briefing mode:\n"
            "- Write for a CRO or executive audience.\n"
            "- Keep the answer short, narrative, and board-pack friendly.\n"
            "- Focus on concentrations, changes, escalation themes, and required decisions.\n"
            "- Avoid operational workflow steps unless the user explicitly asks for them.\n"
        )
    if agent.output_instructions:
        task_prompt = f"{task_prompt}\n\nOutput instructions:\n{agent.output_instructions}"
    return AgentPromptBundle(
        agent_key=agent.agent_key,
        name=agent.name,
        system_prompt=system_prompt,
        user_prompt=task_prompt,
        model_override=agent.model_override,
        temperature=float(agent.temperature or 0.3),
        max_tokens=int(agent.max_tokens or 1024),
        version=int(agent.version or 1),
    )
