"""
api/trade_limits.py — Pre-deal trade limit validation endpoint.
MVT Credit System — Phase 2.
"""
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException
from sqlalchemy.orm import Session

from database.db import get_db
from api.auth import get_current_user

log = logging.getLogger(__name__)
router = APIRouter()


@router.post("/validate")
async def validate_trade(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Validate a proposed trade against credit limits.

    Body:
        counterparty_id  int
        product          str
        trade_type       str
        notional         float
        currency         str
        maturity_date    str  (ISO date)
        direction        str  (Buy/Sell)

    Returns: {valid: bool, issues: [str], warnings: [str]}
    """
    from database.models import Counterparty, CreditLimit
    from calculators.limit_utilisation import get_utilisation

    counterparty_id = body.get("counterparty_id")
    product = str(body.get("product", ""))
    notional = float(body.get("notional", 0))
    currency = str(body.get("currency", "USD"))
    direction = str(body.get("direction", "")).lower()

    issues: list = []
    warnings: list = []

    # ── 1. Counterparty exists and is credit-cleared ───────────────────────────
    cp = db.query(Counterparty).filter(Counterparty.id == counterparty_id).first()
    if cp is None:
        return {"valid": False, "issues": ["Counterparty not found"], "warnings": []}

    if not cp.credit_cleared:
        issues.append(f"Counterparty '{cp.legal_name}' is not credit-cleared.")

    if cp.status == "Inactive":
        issues.append(f"Counterparty '{cp.legal_name}' is Inactive.")
    elif cp.status == "Watchlist":
        warnings.append(f"Counterparty '{cp.legal_name}' is on Watchlist — elevated monitoring required.")

    # ── 2. Maturity date parse ────────────────────────────────────────────────
    maturity_date = None
    maturity_raw = body.get("maturity_date")
    if maturity_raw:
        try:
            maturity_date = datetime.fromisoformat(str(maturity_raw))
        except (ValueError, TypeError):
            warnings.append(f"Could not parse maturity_date '{maturity_raw}'.")

    # ── 3. Find matching open credit limits ───────────────────────────────────
    open_limits = (
        db.query(CreditLimit)
        .filter(
            CreditLimit.counterparty_id == counterparty_id,
            CreditLimit.status == "Open",
        )
        .all()
    )

    if not open_limits:
        issues.append("No open credit limits found for this counterparty (NoLine).")
        return {"valid": len(issues) == 0, "issues": issues, "warnings": warnings}

    # Try to find a limit covering the product
    product_limits = [
        l for l in open_limits
        if (l.product is None or l.product.lower() == product.lower()
            or (l.product_group and product.lower() in l.product_group.lower()))
    ]

    if not product_limits:
        issues.append(
            f"Product '{product}' is not covered by any open credit line (ProductNotCovered)."
        )
    else:
        # ── 4. Check maturity against max_maturity_date on matching limits ────
        if maturity_date:
            all_tenor_ok = False
            for l in product_limits:
                if l.max_maturity_date is None:
                    all_tenor_ok = True
                    break
                if maturity_date <= l.max_maturity_date:
                    all_tenor_ok = True
                    break
            if not all_tenor_ok:
                issues.append(
                    f"Trade maturity {maturity_date.date()} exceeds maximum allowed maturity "
                    f"on all matching credit lines (TenorExceeded)."
                )

        # ── 5. Check headroom on matching limits ──────────────────────────────
        max_available = 0.0
        best_limit = None
        for l in product_limits:
            util = get_utilisation(l.id, db)
            if util["available"] > max_available:
                max_available = util["available"]
                best_limit = l

        if best_limit and notional > max_available:
            issues.append(
                f"Notional {notional:,.0f} {currency} exceeds maximum available headroom "
                f"{max_available:,.0f} {currency} across matching limits (LimitBreached)."
            )
        elif best_limit:
            util = get_utilisation(best_limit.id, db)
            if util["pct"] >= 75:
                warnings.append(
                    f"Best matching limit is {util['pct']:.1f}% utilised "
                    f"({util['colour_band']}). Consider requesting a limit increase."
                )

        # ── 6. Tenor direction check ──────────────────────────────────────────
        if direction in ("buy",) and best_limit and best_limit.max_tenor_buy_days:
            if maturity_date:
                days_to_maturity = (maturity_date - datetime.utcnow()).days
                if days_to_maturity > best_limit.max_tenor_buy_days:
                    issues.append(
                        f"Buy tenor {days_to_maturity} days exceeds max buy tenor "
                        f"{best_limit.max_tenor_buy_days} days on limit #{best_limit.id}."
                    )
        elif direction in ("sell",) and best_limit and best_limit.max_tenor_sell_days:
            if maturity_date:
                days_to_maturity = (maturity_date - datetime.utcnow()).days
                if days_to_maturity > best_limit.max_tenor_sell_days:
                    issues.append(
                        f"Sell tenor {days_to_maturity} days exceeds max sell tenor "
                        f"{best_limit.max_tenor_sell_days} days on limit #{best_limit.id}."
                    )

    valid = len(issues) == 0
    return {"valid": valid, "issues": issues, "warnings": warnings}
