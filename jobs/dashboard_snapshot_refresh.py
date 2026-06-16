"""
Refresh pre-aggregated dashboard snapshots for fast screen loads.
"""
from __future__ import annotations

import logging

from api.dashboard import refresh_dashboard_snapshots
from database.db import SessionLocal

logger = logging.getLogger(__name__)


def run_dashboard_snapshot_refresh():
    db = SessionLocal()
    try:
        snapshots = refresh_dashboard_snapshots(db)
        logger.info(
            "Dashboard snapshots refreshed: workspace=%s heatmap=%s counterparties=%s",
            snapshots["workspace"].get("generated_at"),
            len((snapshots["heatmap"] or {}).get("counterparties", [])),
            len(snapshots["counterparties"] or []),
        )
        return snapshots
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
