"""
Refresh non-dashboard application snapshots used by slower workspaces.
"""
from __future__ import annotations

import logging

from api.credit_limits import refresh_limit_snapshot
from api.exposures import refresh_organization_tree_snapshot
from database.db import SessionLocal

logger = logging.getLogger(__name__)


def run_application_snapshot_refresh():
    db = SessionLocal()
    try:
        limits_payload = refresh_limit_snapshot(db)
        organization_payload = refresh_organization_tree_snapshot(db)
        logger.info(
            "Application snapshots refreshed: limits=%s organizations=%s",
            len(limits_payload.get("limits") or []),
            organization_payload.get("count", 0),
        )
        return {
            "limits": limits_payload,
            "organizations": organization_payload,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
