"""
feeds/breach_monitor.py — APScheduler job that runs every 60 seconds.

1. Calls breach_detector.detect_all(db) to find new breaches.
2. For each new breach (notification_sent=False):
   a. Generates AI triage note via ai.summariser.generate_breach_triage(excess_id, db)
   b. Saves triage note to excess.ai_triage_note
   c. Marks notification_sent=True
   d. Sends email notification (if SMTP configured, else logs a warning)
"""
import logging
import os

logger = logging.getLogger("mvt_credit.breach_monitor")


async def run_breach_monitor():
    """Main entry point called by APScheduler every 60 seconds."""
    from database.db import SessionLocal
    from calculators.breach_detector import detect_all
    from database.models import Excess

    db = SessionLocal()
    try:
        # ── Step 1: detect new breaches ──────────────────────────────────────
        result = detect_all(db)
        logger.info(
            "Breach check: %d new breaches from %d checks",
            result["new_breaches"],
            result["checks_run"],
        )

        # ── Step 2: process notifications for unnotified breaches ─────────────
        unnotified = (
            db.query(Excess)
            .filter(Excess.notification_sent == False)  # noqa: E712
            .all()
        )

        for excess in unnotified:
            await _process_excess_notification(excess, db)

    except Exception as e:
        logger.error("Breach monitor error: %s", e)
        db.rollback()
    finally:
        db.close()


async def _process_excess_notification(excess, db) -> None:
    """Generate AI triage, mark notification_sent, send email."""
    from database.models import Excess

    try:
        # Generate AI triage note
        from ai.summariser import generate_breach_triage

        triage = await generate_breach_triage(excess.id, db)
        excess.ai_triage_note = triage
        excess.notification_sent = True
        db.commit()
        logger.info("Triage note generated for excess #%d", excess.id)

    except Exception as e:
        logger.warning("Triage failed for excess #%d: %s", excess.id, e)
        # Don't retry — mark as notified anyway so we don't loop forever
        excess.notification_sent = True
        db.commit()
        return

    # ── Send email notification ──────────────────────────────────────────────
    try:
        await _send_breach_email(excess, db)
    except Exception as e:
        logger.warning("Email notification failed for excess #%d: %s", excess.id, e)


async def _send_breach_email(excess, db) -> None:
    """Send email alert if SMTP is configured."""
    smtp_host = os.getenv("SMTP_HOST", "")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_pass = os.getenv("SMTP_PASS", "") or os.getenv("SMTP_PASSWORD", "")
    alert_recipients = (
        os.getenv("BREACH_ALERT_EMAILS", "")
        or os.getenv("BREACH_ALERT_RECIPIENTS", "")
    )

    if not smtp_host or not alert_recipients:
        logger.warning(
            "SMTP not configured — skipping email for excess #%d "
            "(set SMTP_HOST, SMTP_USER, SMTP_PASS or SMTP_PASSWORD, "
            "and BREACH_ALERT_EMAILS or BREACH_ALERT_RECIPIENTS).",
            excess.id,
        )
        return

    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart

    cp_name = (
        excess.counterparty.legal_name
        if excess.counterparty
        else f"Counterparty #{excess.counterparty_id}"
    )

    subject = (
        f"[MVT Credit] Breach Alert #{excess.id}: "
        f"{excess.excess_type} — {cp_name}"
    )

    triage_note = excess.ai_triage_note or "(AI triage not available)"

    body = (
        f"Credit Breach Alert\n"
        f"===================\n\n"
        f"Breach ID   : #{excess.id}\n"
        f"Type        : {excess.excess_type}\n"
        f"Counterparty: {cp_name}\n"
        f"Amount      : ${float(excess.excess_amount or 0):,.2f}\n"
        f"Status      : {excess.status}\n"
        f"Detected    : {excess.excess_at_datetime}\n"
        f"Trade Ref   : {excess.trade_ref or 'N/A'}\n\n"
        f"AI Triage Note\n"
        f"--------------\n"
        f"{triage_note}\n\n"
        f"---\nThis is an automated alert from MVT Credit System."
    )

    msg = MIMEMultipart()
    msg["From"] = smtp_user
    msg["To"] = alert_recipients
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.starttls()
        if smtp_user and smtp_pass:
            server.login(smtp_user, smtp_pass)
        server.sendmail(smtp_user, alert_recipients.split(","), msg.as_string())

    logger.info("Email sent for excess #%d to %s", excess.id, alert_recipients)
