"""
feeds/reservation_expiry.py — Expires stale LimitReservations.
Called by APScheduler every 60 seconds (via jobs/reservation_expiry.py).
"""
import logging

log = logging.getLogger("mvt_credit.feeds")


async def expire_reservations():
    """Sets expired LimitReservations (status='Active', expires_at <= now) to status='Expired'."""
    from datetime import datetime
    from database.db import SessionLocal
    from database.models import LimitReservation

    db = SessionLocal()
    try:
        now = datetime.utcnow()
        expired = (
            db.query(LimitReservation)
            .filter(
                LimitReservation.status == "Active",
                LimitReservation.expires_at <= now,
            )
            .all()
        )
        for r in expired:
            r.status = "Expired"
        db.commit()
        if expired:
            log.info("Expired %d LimitReservation(s).", len(expired))
    except Exception as exc:
        log.error("reservation_expiry error: %s", exc)
        db.rollback()
    finally:
        db.close()
