"""
Synthetic showcase seed for the configurable dashboard.

Adds a small number of near-expiry reservations and limit renewals so
dashboard widgets have stronger visuals during demos.
"""
from __future__ import annotations

from datetime import datetime, timedelta


def seed_dashboard_showcase(db) -> dict:
    from database.models import CreditLimit, LimitReservation, User

    now = datetime.utcnow()
    officer = (
        db.query(User)
        .filter(User.email == "anna.smith@company.com")
        .first()
    ) or (
        db.query(User)
        .filter(User.role.in_(["credit_officer", "admin"]))
        .order_by(User.id.asc())
        .first()
    )

    open_limits = (
        db.query(CreditLimit)
        .filter(CreditLimit.status == "Open", CreditLimit.limit_amount > 0)
        .order_by(CreditLimit.used_amount.desc(), CreditLimit.id.asc())
        .all()
    )

    showcase_limits = open_limits[:3]
    updated_limits = 0
    created_reservations = 0

    for index, limit_row in enumerate(showcase_limits, start=1):
        target_expiry = now + timedelta(days=7 * index)
        if limit_row.valid_to is None or limit_row.valid_to > target_expiry:
            limit_row.valid_to = target_expiry
            updated_limits += 1

        reservation_ref = f"DASH-DEMO-{index:03d}"
        reservation = (
            db.query(LimitReservation)
            .filter(LimitReservation.reservation_ref == reservation_ref)
            .first()
        )
        amount = round(min(float(limit_row.limit_amount or 0.0) * 0.12, 7_500_000.0), 2)
        expires_at = now + timedelta(hours=10 + (index * 14))

        if reservation is None:
            reservation = LimitReservation(
                limit_id=limit_row.id,
                reservation_ref=reservation_ref,
                amount=amount,
                reserved_by_user_id=officer.id if officer else None,
                expires_at=expires_at,
                deal_ref=f"SHOWCASE-DEAL-{index:03d}",
                status="Active",
            )
            db.add(reservation)
            created_reservations += 1
        else:
            reservation.limit_id = limit_row.id
            reservation.amount = amount
            reservation.reserved_by_user_id = reservation.reserved_by_user_id or (officer.id if officer else None)
            reservation.expires_at = expires_at
            reservation.deal_ref = reservation.deal_ref or f"SHOWCASE-DEAL-{index:03d}"
            reservation.status = "Active"

    db.commit()

    return {
        "limits_updated": updated_limits,
        "reservations_created": created_reservations,
        "showcase_limit_ids": [row.id for row in showcase_limits],
    }
