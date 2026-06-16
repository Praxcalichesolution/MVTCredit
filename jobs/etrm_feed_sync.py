"""
jobs/etrm_feed_sync.py — APScheduler job wrapper for ETRM feed simulation.
Registered by main.py scheduler every 30 seconds.
"""
import asyncio
import logging

log = logging.getLogger("mvt_credit.jobs")


def run_etrm_feed_sync():
    """Synchronous entry point called by APScheduler."""
    try:
        from feeds.etrm_feed import simulate_etrm_updates
        asyncio.get_event_loop().run_until_complete(simulate_etrm_updates())
    except RuntimeError:
        # If no event loop (e.g. in a thread), create one
        loop = asyncio.new_event_loop()
        try:
            from feeds.etrm_feed import simulate_etrm_updates
            loop.run_until_complete(simulate_etrm_updates())
        finally:
            loop.close()
    except Exception as exc:
        log.error("etrm_feed_sync job failed: %s", exc)
