"""
AI observability helpers for execution logging and usage registry.
"""
from __future__ import annotations

import time
from typing import Any

from ai.client import ai_client


AGENT_USAGE_CATALOG = [
    {
        "agent_key": "chat_copilot",
        "feature_label": "Screen-aware chat copilot",
        "entrypoint": "/api/chat",
        "screens": "dashboard,counterparties,limits,pre-deal,exposures,breaches,ratings,config",
        "description": "Primary assistant embedded in the app shell and aware of the active screen context.",
    },
    {
        "agent_key": "daily_briefing",
        "feature_label": "Morning brief and daily portfolio narrative",
        "entrypoint": "/api/ai-assist/morning-brief",
        "screens": "dashboard,exposures",
        "description": "Generates the start-of-day briefing and portfolio risk posture summary.",
    },
    {
        "agent_key": "counterparty_analyst",
        "feature_label": "Counterparty credit brief",
        "entrypoint": "/api/ai-assist/counterparty-brief/{id}",
        "screens": "counterparties,counterparty-detail",
        "description": "Writes AI credit commentary for a specific counterparty based on current profile data.",
    },
    {
        "agent_key": "breach_resolution",
        "feature_label": "Breach triage note",
        "entrypoint": "/api/ai-assist/breach-triage/{id}",
        "screens": "breaches,breach-detail",
        "description": "Explains severity, probable cause, and next actions for an open excess event.",
    },
    {
        "agent_key": "exposure_narrative",
        "feature_label": "Exposure narrative",
        "entrypoint": "/api/ai-assist/exposure-narrative",
        "screens": "dashboard,exposures",
        "description": "Converts exposure calculations into a concentration and utilisation story.",
    },
    {
        "agent_key": "limit_recommendation",
        "feature_label": "Limit recommendation",
        "entrypoint": "/api/ai-assist/limit-recommendation",
        "screens": "limits,counterparty-detail,pre-deal",
        "description": "Supports commentary around proposed limit sizing, conditions, and tenor posture.",
    },
    {
        "agent_key": "risk_scan",
        "feature_label": "Portfolio risk scan",
        "entrypoint": "/api/ai-assist/risk-scan",
        "screens": "dashboard,exposures,breaches",
        "description": "Ranks cross-portfolio issues by urgency using live portfolio context.",
    },
]


def usage_catalog_by_agent() -> dict[str, dict[str, Any]]:
    return {item["agent_key"]: dict(item) for item in AGENT_USAGE_CATALOG}


def get_ai_runtime_truth() -> dict[str, Any]:
    status = ai_client.get_status()
    provider = status.get("provider", "claude")
    has_key = bool(status.get("has_api_key"))
    is_live_ai = provider == "local" or has_key
    execution_mode = "live_ai" if is_live_ai else "demo_fallback"
    return {
        "provider": provider,
        "model": status.get("model", ""),
        "endpoint": status.get("endpoint", ""),
        "has_api_key": has_key,
        "data_egress": status.get("data_egress", ""),
        "is_live_ai": is_live_ai,
        "execution_mode": execution_mode,
    }


def detect_delivery_mode(runtime_truth: dict[str, Any], response_text: str = "", error_message: str = "") -> tuple[str, bool]:
    text = " ".join([response_text or "", error_message or ""]).lower()
    if "demo mode" in text or "not configured" in text:
        return "demo_fallback", False
    if "authentication error" in text or "[openai error:" in text or "[claude error:" in text:
        return "error", False
    if runtime_truth.get("is_live_ai"):
        return "live_ai", True
    return runtime_truth.get("execution_mode", "demo_fallback"), bool(runtime_truth.get("is_live_ai"))


def log_agent_execution(
    db,
    *,
    agent_key: str,
    feature_key: str,
    entrypoint: str,
    user: dict | None,
    screen_context: str | None,
    record_context: Any = None,
    prompt_version: int | None = None,
    input_excerpt: str = "",
    output_excerpt: str = "",
    latency_ms: int | None = None,
    success: bool = True,
    error_message: str = "",
) -> None:
    from database.models import AIAgentExecutionLog

    raw_user_id = (user or {}).get("id")
    try:
        normalized_user_id = int(raw_user_id) if raw_user_id is not None else None
    except (TypeError, ValueError):
        normalized_user_id = None
    if normalized_user_id is not None and normalized_user_id <= 0:
        normalized_user_id = None

    runtime_truth = get_ai_runtime_truth()
    execution_mode, is_live_ai = detect_delivery_mode(
        runtime_truth,
        response_text=output_excerpt,
        error_message=error_message,
    )
    row = AIAgentExecutionLog(
        agent_key=agent_key,
        feature_key=feature_key,
        entrypoint=entrypoint,
        screen_context=screen_context,
        record_context=str(record_context)[:1000] if record_context is not None else None,
        user_id=normalized_user_id,
        provider=runtime_truth.get("provider"),
        model=runtime_truth.get("model"),
        execution_mode=execution_mode,
        is_live_ai=1 if is_live_ai else 0,
        success=1 if success else 0,
        latency_ms=latency_ms,
        prompt_version=prompt_version,
        input_excerpt=(input_excerpt or "")[:2000],
        output_excerpt=(output_excerpt or "")[:2000],
        error_message=(error_message or "")[:1000] if error_message else None,
    )
    try:
        db.add(row)
        db.commit()
    except Exception:
        db.rollback()


def timer_ms(started_at: float) -> int:
    return int((time.perf_counter() - started_at) * 1000)
