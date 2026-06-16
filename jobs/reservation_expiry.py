"""
jobs/reservation_expiry.py — APScheduler job wrapper for reservation expiry.
Registered by main.py scheduler every 60 seconds.
"""
import asyncio
import logging

log = logging.getLogger("mvt_credit.jobs")


def run_reservation_expiry():
    """Synchronous entry point called by APScheduler."""
    try:
        from feeds.reservation_expiry import expire_reservations
        asyncio.get_event_loop().run_until_complete(expire_reservations())
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            from feeds.reservation_expiry import expire_reservations
            loop.run_until_complete(expire_reservations())
        finally:
            loop.close()
    except Exception as exc:
        log.error("reservation_expiry job failed: %s", exc)
