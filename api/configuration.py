"""
api/configuration.py — System Configuration endpoints
MVT-Credit ETRM Credit Management System
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database.db import get_db
from database.models import AppConfig
from api.auth import get_current_user
from pydantic import BaseModel
from typing import Dict
from database.seed.seed_config import DEFAULT_CONFIG

router = APIRouter()

DEFAULT_CONFIG_MAP = {
    key: {"value": value, "description": description}
    for key, value, description in DEFAULT_CONFIG
}


def _config_rows_to_payload(rows) -> list[dict]:
    return [
        {"key": row.key, "value": row.value, "description": row.description}
        for row in rows
    ]


def _merged_config_payload(db: Session, prefix: str | None = None) -> list[dict]:
    defaults = {
        key: {"key": key, **meta}
        for key, meta in DEFAULT_CONFIG_MAP.items()
        if prefix is None or key.startswith(prefix)
    }

    query = db.query(AppConfig)
    if prefix:
        query = query.filter(AppConfig.key.like(f"{prefix}%"))
    rows = query.order_by(AppConfig.key).all()

    for row in rows:
        defaults[row.key] = {
            "key": row.key,
            "value": row.value,
            "description": row.description or DEFAULT_CONFIG_MAP.get(row.key, {}).get("description", ""),
        }

    return [defaults[key] for key in sorted(defaults)]


@router.get("/ui-settings")
async def list_public_ui_settings(
    db: Session = Depends(get_db),
):
    """Return merged UI configuration for typography, theme, and colours without authentication."""
    return {"configs": _merged_config_payload(db, prefix="ui.")}


@router.get("/")
async def list_config(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Return all configuration key/value pairs."""
    return {"configs": _merged_config_payload(db)}


@router.get("/{key}")
async def get_config(
    key: str,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Return a single configuration value by key."""
    row = db.query(AppConfig).filter(AppConfig.key == key).first()
    if not row:
        default_meta = DEFAULT_CONFIG_MAP.get(key, {})
        return {
            "key": key,
            "value": default_meta.get("value"),
            "description": default_meta.get("description"),
        }
    return {"key": row.key, "value": row.value}


@router.put("/{key}")
async def set_config(
    key: str,
    body: dict,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Set a single configuration value by key (upsert)."""
    row = db.query(AppConfig).filter(AppConfig.key == key).first()
    description = body.get("description")
    if not description:
        description = DEFAULT_CONFIG_MAP.get(key, {}).get("description", "")
    if row:
        row.value = body.get("value", "")
        if description and not row.description:
            row.description = description
    else:
        db.add(AppConfig(
            key=key,
            value=body.get("value", ""),
            description=description,
        ))
    db.commit()
    return {"key": key, "value": body.get("value")}


class BulkUpdate(BaseModel):
    configs: Dict[str, str]


@router.post("/bulk-update")
async def bulk_update(
    body: BulkUpdate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Upsert multiple configuration values in a single request."""
    updated = 0
    for key, value in body.configs.items():
        row = db.query(AppConfig).filter(AppConfig.key == key).first()
        if row:
            row.value = str(value)
            if not row.description and key in DEFAULT_CONFIG_MAP:
                row.description = DEFAULT_CONFIG_MAP[key]["description"]
        else:
            db.add(AppConfig(
                key=key,
                value=str(value),
                description=DEFAULT_CONFIG_MAP.get(key, {}).get("description", ""),
            ))
        updated += 1
    db.commit()
    return {"updated": updated}
