"""
feeds/rating_alerts.py — APScheduler job that runs every 5 minutes.

Checks for CreditRating rows where is_current=True but ai_impact_analysis is None.
Generates AI analysis for up to 5 new ratings per run.
"""
import logging

logger = logging.getLogger("mvt_credit.rating_alerts")


async def check_rating_changes():
    """Runs every 5 minutes. Generates AI analysis for new current ratings
    that have no ai_impact_analysis yet."""
    from database.db import SessionLocal
    from database.models import CreditRating

    db = SessionLocal()
    try:
        new_ratings = (
            db.query(CreditRating)
            .filter(
                CreditRating.is_current == True,   # noqa: E712
                CreditRating.ai_impact_analysis == None,  # noqa: E711
            )
            .limit(5)
            .all()
        )

        if not new_ratings:
            logger.debug("Rating alerts: no new ratings needing analysis.")
            return

        logger.info("Rating alerts: analysing %d new ratings.", len(new_ratings))

        for rating in new_ratings:
            try:
                from ai.client import ai_client

                prompt = (
                    f"New credit rating update:\n"
                    f"Agency: {rating.agency}\n"
                    f"Rating: {rating.rating}\n"
                    f"Watch Status: {rating.watch_status}\n"
                    f"Counterparty ID: {rating.counterparty_id}\n"
                    f"Rating Date: {rating.rating_date}\n\n"
                    f"What does this rating mean for credit limits and exposure management? "
                    f"Be specific about: (1) creditworthiness implications, "
                    f"(2) impact on existing credit limits, "
                    f"(3) recommended actions for the credit officer."
                )
                analysis = await ai_client.generate_full(
                    "You are a senior credit analyst specialising in energy commodities trading. "
                    "Be concise and actionable (under 200 words).",
                    prompt,
                )
                rating.ai_impact_analysis = analysis[:2000]
                db.commit()
                logger.info(
                    "Rating analysis generated for rating #%d (counterparty #%d %s %s).",
                    rating.id, rating.counterparty_id, rating.agency, rating.rating,
                )

            except Exception as e:
                logger.warning(
                    "Rating analysis failed for rating #%d: %s", rating.id, e
                )
                db.rollback()

    except Exception as e:
        logger.error("Rating alerts job error: %s", e)
        db.rollback()
    finally:
        db.close()
