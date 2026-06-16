"""
AI provider management and runtime status for MVT Credit.
"""
import json
import logging
import os
import time
from datetime import datetime
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from api.auth import get_current_user
from ai.client import SUPPORTED_PROVIDERS, ai_client
from database.db import get_db
from database.models import AppConfig, ExternalConnector

router = APIRouter()
logger = logging.getLogger("mvt_credit.api.ai_settings")

PROVIDER_DEFAULTS = {
    "claude": {
        "name": "Anthropic Claude",
        "host_url": os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1"),
        "model": os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6"),
        "api_key": os.getenv("ANTHROPIC_API_KEY", ""),
        "data_egress": "Cloud - Anthropic API",
        "requires_key": True,
    },
    "openai": {
        "name": "OpenAI",
        "host_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        "model": os.getenv("OPENAI_MODEL", "gpt-4.1"),
        "api_key": os.getenv("OPENAI_API_KEY", ""),
        "data_egress": "Cloud - OpenAI API",
        "requires_key": True,
    },
    "local": {
        "name": "Local LLM",
        "host_url": os.getenv("LOCAL_LLM_URL", "http://localhost:1234/v1"),
        "model": os.getenv("LOCAL_LLM_MODEL", "llama-3.1-8b-instruct"),
        "api_key": os.getenv("LOCAL_LLM_API_KEY", ""),
        "data_egress": "Zero - on-premise only",
        "requires_key": False,
    },
}

AI_FEATURES = [
    {
        "key": "chat_copilot",
        "label": "Chat copilot",
        "description": "Screen-aware assistant with streaming answers and session memory.",
    },
    {
        "key": "counterparty_brief",
        "label": "Counterparty brief",
        "description": "Summarises ratings, ownership, documentation, and review posture.",
    },
    {
        "key": "breach_triage",
        "label": "Breach triage",
        "description": "Explains probable cause, urgency, and escalation path for excess events.",
    },
    {
        "key": "exposure_narrative",
        "label": "Exposure narrative",
        "description": "Turns computed exposure metrics into portfolio commentary.",
    },
    {
        "key": "limit_recommendation",
        "label": "Limit recommendation",
        "description": "Supports limit sizing commentary around credit posture and usage.",
    },
    {
        "key": "risk_scan",
        "label": "Risk scan",
        "description": "Produces morning brief and watchlist-style portfolio callouts.",
    },
]

AI_OPPORTUNITIES = [
    {
        "title": "Collateral and CSA copilot",
        "value": "Auto-explain margin calls, dispute drivers, and collateral concentration risk.",
    },
    {
        "title": "Deal structuring assistant",
        "value": "Suggest tenor, product carve-outs, and mitigation clauses before approval.",
    },
    {
        "title": "Early warning monitor",
        "value": "Fuse ratings, news, utilisation, and missed settlements into forward signals.",
    },
    {
        "title": "Document extraction pipeline",
        "value": "Pull covenant, guarantee, and netting details from credit packs and ISDAs.",
    },
]


class AIProviderUpdate(BaseModel):
    provider: str


class AIConnectorUpdate(BaseModel):
    name: Optional[str] = None
    host_url: Optional[str] = None
    api_key: Optional[str] = None
    clear_api_key: bool = False
    model: Optional[str] = None
    temperature: Optional[float] = Field(default=None, ge=0, le=2)
    max_tokens: Optional[int] = Field(default=None, ge=1, le=32000)
    is_active: Optional[bool] = True
    make_active: bool = False


class AITestRequest(BaseModel):
    provider: Optional[str] = None
    prompt: str = "Reply with exactly: MVT CREDIT ONLINE"


def _validate_provider(provider: str) -> str:
    normalized = (provider or "").lower().strip()
    if normalized not in SUPPORTED_PROVIDERS:
        raise HTTPException(
            status_code=400,
            detail=f"Provider must be one of: {', '.join(SUPPORTED_PROVIDERS)}",
        )
    return normalized


def _get_provider(db: Session) -> str:
    try:
        row = db.get(AppConfig, "ai_provider")
        if row and row.value:
            return _validate_provider(row.value)
    except HTTPException:
        pass
    except Exception:
        pass
    return "claude"


def _upsert_app_config(db: Session, key: str, value: str, description: str = ""):
    row = db.query(AppConfig).filter(AppConfig.key == key).first()
    if row:
        row.value = value
        if description:
            row.description = description
    else:
        db.add(AppConfig(key=key, value=value, description=description))


def _set_provider(db: Session, provider: str):
    provider = _validate_provider(provider)
    _upsert_app_config(
        db,
        "ai_provider",
        provider,
        "Active AI provider (claude | openai | local)",
    )
    db.commit()
    ai_client.set_provider(provider)


def _parse_extra(extra_config: Optional[str]) -> dict[str, Any]:
    if not extra_config:
        return {}
    try:
        return json.loads(extra_config)
    except Exception:
        return {}


def _mask_key(api_key: str) -> str:
    if not api_key:
        return ""
    if len(api_key) <= 8:
        return "*" * len(api_key)
    return f"{api_key[:4]}...{api_key[-4:]}"


def _provider_defaults(provider: str) -> dict[str, Any]:
    base = dict(PROVIDER_DEFAULTS.get(provider, PROVIDER_DEFAULTS["claude"]))
    base.setdefault("temperature", 0.3)
    base.setdefault("max_tokens", 1024)
    return base


def _get_connector(db: Session, provider: str) -> Optional[ExternalConnector]:
    return (
        db.query(ExternalConnector)
        .filter(
            ExternalConnector.connector_type == "ai_model",
            ExternalConnector.provider == provider,
        )
        .order_by(ExternalConnector.updated_at.desc(), ExternalConnector.id.desc())
        .first()
    )


def _serialize_connector(
    db: Session,
    provider: str,
    connector: Optional[ExternalConnector] = None,
) -> dict[str, Any]:
    connector = connector or _get_connector(db, provider)
    defaults = _provider_defaults(provider)
    extra = _parse_extra(connector.extra_config) if connector else {}
    api_key = connector.api_key if connector and connector.api_key else defaults.get("api_key", "")
    active_provider = _get_provider(db)

    return {
        "provider": provider,
        "display_name": defaults["name"],
        "name": connector.name if connector and connector.name else defaults["name"],
        "host_url": (
            connector.host_url if connector and connector.host_url else defaults["host_url"]
        ),
        "model": extra.get("model", defaults["model"]),
        "temperature": extra.get("temperature", defaults.get("temperature", 0.3)),
        "max_tokens": extra.get("max_tokens", defaults.get("max_tokens", 1024)),
        "is_active": bool(connector.is_active) if connector else False,
        "is_selected": provider == active_provider,
        "key_configured": bool(api_key),
        "api_key_masked": _mask_key(api_key),
        "requires_key": defaults["requires_key"],
        "data_egress": defaults["data_egress"],
        "last_status": connector.last_status if connector else "Not tested",
        "last_error": connector.last_error if connector else None,
        "last_connected_at": (
            connector.last_connected_at.isoformat()
            if connector and connector.last_connected_at
            else None
        ),
        "source": "database" if connector else "environment-defaults",
    }


def _upsert_connector(db: Session, provider: str, payload: AIConnectorUpdate) -> ExternalConnector:
    provider = _validate_provider(provider)
    row = _get_connector(db, provider)
    if row is None:
        row = ExternalConnector(
            name=payload.name or PROVIDER_DEFAULTS[provider]["name"],
            connector_type="ai_model",
            provider=provider,
            is_active=1,
            last_status="Saved",
        )
        db.add(row)

    if payload.name is not None:
        row.name = payload.name.strip() or PROVIDER_DEFAULTS[provider]["name"]
    if payload.host_url is not None:
        row.host_url = payload.host_url.strip()
    if payload.clear_api_key:
        row.api_key = ""
    elif payload.api_key is not None and payload.api_key.strip():
        row.api_key = payload.api_key.strip()
    if payload.is_active is not None:
        row.is_active = 1 if payload.is_active else 0

    extra = _parse_extra(row.extra_config)
    if payload.model is not None:
        extra["model"] = payload.model.strip()
    if payload.temperature is not None:
        extra["temperature"] = payload.temperature
    if payload.max_tokens is not None:
        extra["max_tokens"] = payload.max_tokens
    row.extra_config = json.dumps(extra)
    row.updated_at = datetime.utcnow()
    row.last_status = "Saved"
    row.last_error = None

    db.commit()
    db.refresh(row)

    if payload.make_active:
        _set_provider(db, provider)

    return row


async def _test_openai_compatible(provider: str, connector: dict[str, Any], prompt: str) -> dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if connector.get("key_configured"):
        headers["Authorization"] = f"Bearer {connector['api_key']}"

    started = time.perf_counter()
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{connector['host_url'].rstrip('/')}/chat/completions",
            headers=headers,
            json={
                "model": connector["model"],
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
                "max_tokens": min(int(connector.get("max_tokens", 128)), 128),
                "stream": False,
            },
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        if response.status_code >= 400:
            raise HTTPException(status_code=400, detail=response.text[:200])
        data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return {
            "success": True,
            "provider": provider,
            "response": content,
            "latency_ms": latency_ms,
            "endpoint": connector["host_url"],
        }


async def _test_claude(connector: dict[str, Any], prompt: str) -> dict[str, Any]:
    if not connector.get("api_key"):
        return {
            "success": False,
            "provider": "claude",
            "error": "Claude API key is not configured.",
        }

    started = time.perf_counter()
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{connector['host_url'].rstrip('/')}/messages",
            headers={
                "x-api-key": connector["api_key"],
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": connector["model"],
                "max_tokens": min(int(connector.get("max_tokens", 128)), 128),
                "messages": [{"role": "user", "content": prompt}],
            },
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        if response.status_code >= 400:
            raise HTTPException(status_code=400, detail=response.text[:200])
        data = response.json()
        text_parts = []
        for item in data.get("content", []):
            if item.get("type") == "text":
                text_parts.append(item.get("text", ""))
        return {
            "success": True,
            "provider": "claude",
            "response": "".join(text_parts),
            "latency_ms": latency_ms,
            "endpoint": connector["host_url"],
        }


async def _test_provider(db: Session, provider: str, prompt: str) -> dict[str, Any]:
    provider = _validate_provider(provider)
    connector = _serialize_connector(db, provider)
    connector["api_key"] = ""

    row = _get_connector(db, provider)
    defaults = _provider_defaults(provider)
    if row and row.api_key:
        connector["api_key"] = row.api_key
    else:
        connector["api_key"] = defaults.get("api_key", "")

    if provider in ("openai", "local"):
        if provider == "openai" and not connector["api_key"]:
            return {
                "success": False,
                "provider": "openai",
                "error": "OpenAI API key is not configured.",
            }
        result = await _test_openai_compatible(provider, connector, prompt)
    else:
        result = await _test_claude(connector, prompt)

    if row:
        row.last_status = "Online" if result.get("success") else "Error"
        row.last_error = result.get("error")
        if result.get("success"):
            row.last_connected_at = datetime.utcnow()
        db.commit()

    return result


def _build_status_payload(db: Session) -> dict[str, Any]:
    active_provider = _get_provider(db)
    provider_map = {
        provider: _serialize_connector(db, provider)
        for provider in SUPPORTED_PROVIDERS
    }
    active = provider_map[active_provider]

    return {
        "provider": active_provider,
        "active_provider": active_provider,
        "model": active["model"],
        "endpoint": active["host_url"],
        "data_egress": active["data_egress"],
        "key_configured": active["key_configured"],
        "status": active["last_status"],
        "connectors": provider_map,
        "features": [item["key"] for item in AI_FEATURES],
        "ai_footprint": AI_FEATURES,
        "ai_opportunities": AI_OPPORTUNITIES,
        "context_awareness": {
            "enabled": True,
            "source": "screen_context + record_context + conversation history",
            "scope": "Chat answers inherit the active screen and open record payload.",
        },
    }


@router.get("/provider")
async def get_ai_provider(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return {"provider": _get_provider(db)}


@router.put("/provider")
async def set_ai_provider(
    data: AIProviderUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    provider = _validate_provider(data.provider)
    _set_provider(db, provider)
    return {
        "provider": provider,
        "message": f"AI provider set to {provider}",
    }


@router.post("/switch/{provider}")
async def switch_provider(
    provider: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    provider = _validate_provider(provider)
    _set_provider(db, provider)
    active = _serialize_connector(db, provider)
    return {
        "switched_to": provider,
        "status": "ok",
        "model": active["model"],
        "endpoint": active["host_url"],
    }


@router.get("/status")
async def get_ai_status(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return _build_status_payload(db)


@router.get("/connectors")
async def list_connectors(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    payload = _build_status_payload(db)
    return {
        "active_provider": payload["active_provider"],
        "connectors": payload["connectors"],
    }


@router.put("/connectors/{provider}")
async def save_connector(
    provider: str,
    body: AIConnectorUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    provider = _validate_provider(provider)
    row = _upsert_connector(db, provider, body)
    return {
        "message": f"{provider.title()} connector saved",
        "connector": _serialize_connector(db, provider, row),
    }


@router.post("/test")
async def test_connection(
    body: AITestRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    provider = _validate_provider(body.provider or _get_provider(db))
    try:
        return await _test_provider(db, provider, body.prompt)
    except HTTPException as exc:
        row = _get_connector(db, provider)
        if row:
            row.last_status = "Error"
            row.last_error = exc.detail
            db.commit()
        return {"success": False, "provider": provider, "error": exc.detail}
    except Exception as exc:
        logger.error("AI provider test failed for %s: %s", provider, exc)
        row = _get_connector(db, provider)
        if row:
            row.last_status = "Error"
            row.last_error = str(exc)[:200]
            db.commit()
        return {"success": False, "provider": provider, "error": str(exc)[:200]}


@router.get("/test")
async def test_active_connection(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return await test_connection(AITestRequest(), db, current_user)
