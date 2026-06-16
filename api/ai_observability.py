"""
Agent observability and compliance endpoints.
"""
from __future__ import annotations

from collections import defaultdict

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ai.observability import AGENT_USAGE_CATALOG, get_ai_runtime_truth
from api.auth import get_current_user
from database.db import get_db
from database.models import (
    AIAgentDefinition,
    AIAgentExecutionLog,
    AuditLog,
    ExternalConnector,
    Exposure,
)

router = APIRouter()


def _serialize_log(row: AIAgentExecutionLog) -> dict:
    return {
        "id": row.id,
        "agent_key": row.agent_key,
        "feature_key": row.feature_key,
        "entrypoint": row.entrypoint,
        "screen_context": row.screen_context,
        "record_context": row.record_context,
        "user_id": row.user_id,
        "provider": row.provider,
        "model": row.model,
        "execution_mode": row.execution_mode,
        "is_live_ai": bool(row.is_live_ai),
        "success": bool(row.success),
        "latency_ms": row.latency_ms,
        "prompt_version": row.prompt_version,
        "input_excerpt": row.input_excerpt,
        "output_excerpt": row.output_excerpt,
        "error_message": row.error_message,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@router.get("/overview")
async def ai_observability_overview(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    runtime_truth = get_ai_runtime_truth()
    logs = (
        db.query(AIAgentExecutionLog)
        .order_by(AIAgentExecutionLog.created_at.desc(), AIAgentExecutionLog.id.desc())
        .limit(40)
        .all()
    )
    summary = {
        "total_runs": db.query(func.count(AIAgentExecutionLog.id)).scalar() or 0,
        "successful_runs": db.query(func.count(AIAgentExecutionLog.id)).filter(AIAgentExecutionLog.success == 1).scalar() or 0,
        "live_runs": db.query(func.count(AIAgentExecutionLog.id)).filter(AIAgentExecutionLog.is_live_ai == 1).scalar() or 0,
        "demo_runs": db.query(func.count(AIAgentExecutionLog.id)).filter(AIAgentExecutionLog.execution_mode == "demo_fallback").scalar() or 0,
        "avg_latency_ms": int(
            (
                db.query(func.avg(AIAgentExecutionLog.latency_ms))
                .filter(AIAgentExecutionLog.latency_ms.isnot(None))
                .scalar()
            ) or 0
        ),
    }

    usage_counts = defaultdict(lambda: {"runs": 0, "live_runs": 0, "last_run_at": None})
    for row in logs:
        entry = usage_counts[row.agent_key]
        entry["runs"] += 1
        entry["live_runs"] += 1 if row.is_live_ai else 0
        if entry["last_run_at"] is None and row.created_at:
            entry["last_run_at"] = row.created_at.isoformat()

    agents = {
        row.agent_key: row
        for row in db.query(AIAgentDefinition).all()
    }
    usage_map = []
    for item in AGENT_USAGE_CATALOG:
        agent = agents.get(item["agent_key"])
        counts = usage_counts[item["agent_key"]]
        usage_map.append({
            **item,
            "agent_name": agent.name if agent else item["agent_key"],
            "agent_version": int(agent.version or 1) if agent else 1,
            "configured_model": agent.model_override if agent else None,
            "runs_seen": counts["runs"],
            "live_runs_seen": counts["live_runs"],
            "last_run_at": counts["last_run_at"],
        })

    return {
        "runtime_truth": runtime_truth,
        "summary": summary,
        "usage_map": usage_map,
        "recent_logs": [_serialize_log(row) for row in logs],
        "message": (
            "AI outputs are produced by the configured provider when credentials or a local endpoint are available. "
            "If the provider is unconfigured, the system falls back to demo-mode responses and marks those runs accordingly."
        ),
    }


@router.get("/logs")
async def ai_observability_logs(
    agent_key: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    query = db.query(AIAgentExecutionLog)
    if agent_key:
        query = query.filter(AIAgentExecutionLog.agent_key == agent_key)
    rows = query.order_by(AIAgentExecutionLog.created_at.desc(), AIAgentExecutionLog.id.desc()).limit(limit).all()
    return {"logs": [_serialize_log(row) for row in rows]}


@router.get("/compliance")
async def ai_compliance_overview(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    runtime_truth = get_ai_runtime_truth()
    connectors = (
        db.query(ExternalConnector)
        .filter(ExternalConnector.connector_type == "ai_model")
        .order_by(ExternalConnector.updated_at.desc(), ExternalConnector.id.desc())
        .all()
    )
    exposure_sources = (
        db.query(Exposure.source, func.count(Exposure.id))
        .group_by(Exposure.source)
        .all()
    )
    recent_audits = (
        db.query(AuditLog)
        .order_by(AuditLog.changed_at.desc(), AuditLog.id.desc())
        .limit(12)
        .all()
    )
    recent_ai = (
        db.query(AIAgentExecutionLog)
        .order_by(AIAgentExecutionLog.created_at.desc(), AIAgentExecutionLog.id.desc())
        .limit(12)
        .all()
    )
    agent_count = db.query(func.count(AIAgentDefinition.id)).scalar() or 0
    versioned_count = db.query(func.count(AIAgentDefinition.id)).filter(AIAgentDefinition.version >= 1).scalar() or 0

    controls = [
        {
            "control": "Provider execution mode",
            "status": "Live AI" if runtime_truth["is_live_ai"] else "Demo fallback",
            "detail": f"{runtime_truth['provider']} · {runtime_truth['model']}",
        },
        {
            "control": "Prompt versioning",
            "status": "Enabled",
            "detail": f"{versioned_count} agent definitions carry version numbers.",
        },
        {
            "control": "Agent execution logging",
            "status": "Enabled",
            "detail": f"{db.query(func.count(AIAgentExecutionLog.id)).scalar() or 0} AI runs captured.",
        },
        {
            "control": "Human audit trail",
            "status": "Enabled",
            "detail": f"{db.query(func.count(AuditLog.id)).scalar() or 0} business change audit rows captured.",
        },
        {
            "control": "Portfolio data provenance",
            "status": "Mixed",
            "detail": "Exposure rows report their upstream source, which can distinguish simulator versus production-aligned feeds.",
        },
    ]

    return {
        "runtime_truth": runtime_truth,
        "agent_count": agent_count,
        "controls": controls,
        "connectors": [
            {
                "name": row.name,
                "provider": row.provider,
                "host_url": row.host_url,
                "is_active": bool(row.is_active),
                "last_status": row.last_status,
                "last_connected_at": row.last_connected_at.isoformat() if row.last_connected_at else None,
            }
            for row in connectors
        ],
        "exposure_sources": [
            {"source": source or "Unknown", "count": count}
            for source, count in exposure_sources
        ],
        "recent_audits": [
            {
                "table_name": row.table_name,
                "record_id": row.record_id,
                "action": row.action,
                "changed_by_user_id": row.changed_by_user_id,
                "changed_at": row.changed_at.isoformat() if row.changed_at else None,
            }
            for row in recent_audits
        ],
        "recent_ai_logs": [_serialize_log(row) for row in recent_ai],
    }
