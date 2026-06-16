"""
api/audit.py — Shared audit log writer.
Call from any mutating endpoint to create an AuditLog row.
"""
import json
import logging
from datetime import datetime

log = logging.getLogger(__name__)


def write_audit_log(
    db,
    table_name: str,
    record_id: int,
    action: str,
    changed_by_user_id: int,
    old_values: dict = None,
    new_values: dict = None,
) -> None:
    """Insert an AuditLog row.

    Args:
        db:                   SQLAlchemy Session
        table_name:           Name of the table being modified
        record_id:            Primary key of the changed row
        action:               'Create' | 'Update' | 'Delete'
        changed_by_user_id:   User performing the change
        old_values:           Dict of previous column values (optional)
        new_values:           Dict of new column values (optional)
    """
    from database.models import AuditLog

    def _serialise(d: dict) -> str:
        if d is None:
            return None
        try:
            return json.dumps(d, default=str)
        except (TypeError, ValueError) as exc:
            log.warning("write_audit_log serialise error: %s", exc)
            return str(d)

    entry = AuditLog(
        table_name=table_name,
        record_id=record_id,
        action=action,
        changed_by_user_id=changed_by_user_id,
        changed_at=datetime.utcnow(),
        old_values=_serialise(old_values),
        new_values=_serialise(new_values),
    )
    db.add(entry)
    # Caller is responsible for db.commit() — we do not commit here so that
    # the audit log is always part of the same transaction as the main change.
    log.info(
        "audit: %s %s#%s by user %s",
        action, table_name, record_id, changed_by_user_id
    )
