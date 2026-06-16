"""
feeds/etrm_feed.py — Simulates ETRM pushing live MTM updates.
Called by APScheduler every 30 seconds (via jobs/etrm_feed_sync.py).
"""
import random
import logging
from datetime import datetime
from collections import defaultdict

log = logging.getLogger("mvt_credit.feeds")


async def simulate_etrm_updates():
    """Update exposure rows with small random MTM changes (+/-5% noise).
    Also recalculates limit used_amount from exposures.
    """
    from database.db import SessionLocal
    from database.models import Exposure, Counterparty, CreditLimit

    db = SessionLocal()
    try:
        exposure_rows = (
            db.query(
                Exposure.id,
                Exposure.counterparty_id,
                Exposure.internal_entity,
                Exposure.gross_mtm,
                Exposure.settlement_receivable,
                Exposure.settlement_payable,
            )
            .all()
        )
        exposures = exposure_rows
        if not exposures:
            log.debug("ETRM feed: no exposure rows to update.")
            return

        counterparty_flags = {
            cp_id: bool(isda_signed)
            for cp_id, isda_signed in db.query(Counterparty.id, Counterparty.isda_signed).all()
        }

        used_by_counterparty = defaultdict(float)
        used_by_scope = defaultdict(float)

        exposure_updates = []
        for exp in exposures:
            # Add small random noise to simulate live MTM
            noise = random.uniform(-0.05, 0.05)
            current_gross = float(exp.gross_mtm or 0.0)
            gross_mtm = max(0.0, current_gross * (1 + noise))

            # Compute net: if counterparty has ISDA, net = gross * 0.6 (simplified netting)
            if counterparty_flags.get(exp.counterparty_id):
                net_mtm = gross_mtm * 0.6
            else:
                net_mtm = gross_mtm

            rcv = float(exp.settlement_receivable or 0.0)
            pay = float(exp.settlement_payable or 0.0)
            total_gross_exposure = gross_mtm + rcv
            total_net_exposure = net_mtm + rcv - pay
            as_of_datetime = datetime.utcnow()

            exposure_updates.append({
                "id": exp.id,
                "gross_mtm": gross_mtm,
                "net_mtm": net_mtm,
                "total_gross_exposure": total_gross_exposure,
                "total_net_exposure": total_net_exposure,
                "as_of_datetime": as_of_datetime,
            })

            net_total = float(total_net_exposure or 0.0)
            used_by_counterparty[exp.counterparty_id] += net_total
            if exp.internal_entity:
                used_by_scope[(exp.counterparty_id, exp.internal_entity)] += net_total

        db.bulk_update_mappings(Exposure, exposure_updates)

        # Update limit used_amounts from the already-loaded exposure set so we do not
        # keep re-querying the same data for every limit row.
        limits = (
            db.query(CreditLimit.id, CreditLimit.counterparty_id, CreditLimit.internal_entity)
            .filter(CreditLimit.status == "Open")
            .all()
        )
        limit_updates = []
        for lim in limits:
            if lim.internal_entity:
                new_used = used_by_scope.get((lim.counterparty_id, lim.internal_entity), 0.0)
            else:
                new_used = used_by_counterparty.get(lim.counterparty_id, 0.0)
            limit_updates.append({
                "id": lim.id,
                "used_amount": round(new_used, 2),
                "updated_at": datetime.utcnow(),
            })
        if limit_updates:
            db.bulk_update_mappings(CreditLimit, limit_updates)
        db.commit()

        log.debug(
            "ETRM feed: updated %d exposures and %d open limits.",
            len(exposures),
            len(limits),
        )

    except Exception as exc:
        log.error("ETRM feed error: %s", exc)
        db.rollback()
    finally:
        db.close()
