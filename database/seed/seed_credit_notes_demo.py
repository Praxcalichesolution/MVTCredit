"""
Synthetic demo seed for Credit Notes and approval workflow.

Creates a realistic set of credit notes across multiple statuses so the
Credit Notes workspace has presentation-ready data.
"""
from __future__ import annotations

from datetime import datetime, timedelta


def seed_credit_notes_demo(db) -> dict:
    from database.models import (
        AuditLog,
        Counterparty,
        CreditLimit,
        CreditNote,
        CreditNoteApproval,
        Excess,
        User,
    )

    def get_user(email: str):
        return db.query(User).filter(User.email == email).first()

    def get_counterparty(short_name: str):
        return db.query(Counterparty).filter(Counterparty.short_name == short_name).first()

    def get_limit(counterparty_id: int, *, product_group=None, status=None):
        q = db.query(CreditLimit).filter(CreditLimit.counterparty_id == counterparty_id)
        if product_group is None:
            q = q.filter(CreditLimit.product_group.is_(None))
        else:
            q = q.filter(CreditLimit.product_group == product_group)
        if status is not None:
            q = q.filter(CreditLimit.status == status)
        return q.order_by(CreditLimit.id.asc()).first()

    def get_excess(counterparty_id: int, excess_type: str | None = None):
        q = db.query(Excess).filter(Excess.counterparty_id == counterparty_id)
        if excess_type:
            q = q.filter(Excess.excess_type == excess_type)
        return q.order_by(Excess.id.asc()).first()

    def write_seed_audit(record_id: int, action: str, changed_by_user_id: int | None, old_values, new_values):
        db.add(
            AuditLog(
                table_name="credit_notes",
                record_id=record_id,
                action=action,
                changed_by_user_id=changed_by_user_id,
                old_values=old_values,
                new_values=new_values,
            )
        )

    admin = get_user("admin@company.com")
    sarah = get_user("sarah.jones@company.com")
    mike = get_user("mike.chen@company.com")
    anna = get_user("anna.smith@company.com")

    if not all([admin, sarah, mike, anna]):
        raise RuntimeError("Required demo users are missing; run the base seed first.")

    now = datetime.utcnow()

    note_specs = [
        {
            "title": "Demo CN - Shell umbrella renewal FY26",
            "counterparty_short_name": "SHELL HOLDCO",
            "note_type": "Renewal",
            "recommendation": "Approve",
            "requested_limit_amount": 1_000_000_000.0,
            "requested_tenor_days": 365,
            "currency": "USD",
            "status": "Approved",
            "required_approvals": 2,
            "required_min_seniority": "senior",
            "four_eyes_required": True,
            "summary": "Annual renewal of the Shell group umbrella facility with no structural change to the approved cap.",
            "rationale": "Shell group remains investment grade with diversified liquidity support. Organization exposure monitoring is established and umbrella utilisation remains within appetite.",
            "conditions": "Maintain monthly exposure monitoring and preserve parent-level reporting of all legal entities under the Shell group.",
            "created_by": anna,
            "submitted_by": anna,
            "final_decision_by": sarah,
            "submitted_at": now - timedelta(days=14),
            "final_decision_at": now - timedelta(days=12),
            "expires_at": now + timedelta(days=180),
            "approvals": [
                {"approver": mike, "decision": "Approved", "decision_notes": "Supported subject to continued group roll-up monitoring.", "approval_order": 1, "decided_at": now - timedelta(days=13, hours=20)},
                {"approver": sarah, "decision": "Approved", "decision_notes": "Approved within head office authority.", "approval_order": 2, "decided_at": now - timedelta(days=12, hours=22)},
            ],
        },
        {
            "title": "Demo CN - Mercuria NGL temporary increase",
            "counterparty_short_name": "Mercuria",
            "note_type": "Temporary Increase",
            "recommendation": "Approve",
            "requested_limit_amount": 10_000_000.0,
            "requested_tenor_days": 90,
            "currency": "USD",
            "status": "InReview",
            "required_approvals": 2,
            "required_min_seniority": "senior",
            "four_eyes_required": True,
            "summary": "Temporary uplift requested on the Mercuria NGL sub-limit to accommodate seasonal inventory financing pressure.",
            "rationale": "Current excess is concentrated in the NGL sleeve while global Mercuria exposure remains manageable. Proposal is for a time-bound uplift with closer monitoring.",
            "conditions": "Weekly utilisation reporting and automatic expiry after 90 days unless formally renewed.",
            "created_by": anna,
            "submitted_by": anna,
            "final_decision_by": None,
            "submitted_at": now - timedelta(days=2),
            "final_decision_at": None,
            "expires_at": now + timedelta(days=95),
            "approvals": [
                {"approver": mike, "decision": "Approved", "decision_notes": "First approval recorded pending Head Credit sign-off.", "approval_order": 1, "decided_at": now - timedelta(days=1, hours=6)},
            ],
        },
        {
            "title": "Demo CN - Glencore breach remediation",
            "counterparty_short_name": "Glencore",
            "note_type": "Breach Remediation",
            "recommendation": "Approve",
            "requested_limit_amount": 25_000_000.0,
            "requested_tenor_days": 30,
            "currency": "USD",
            "status": "Submitted",
            "required_approvals": 1,
            "required_min_seniority": "senior",
            "four_eyes_required": False,
            "summary": "Credit note raised to document remediation plan for the current Glencore watchlist breach.",
            "rationale": "Exposure pressure appears MTM-driven rather than structural, but the name remains on watchlist and must stay under tight governance.",
            "conditions": "No new discretionary increase; reduce open positions and re-test covenants before any relaxation.",
            "created_by": mike,
            "submitted_by": mike,
            "final_decision_by": None,
            "submitted_at": now - timedelta(hours=18),
            "final_decision_at": None,
            "expires_at": now + timedelta(days=30),
            "approvals": [],
        },
        {
            "title": "Demo CN - BP annual review package",
            "counterparty_short_name": "BP Oil",
            "note_type": "Annual Review",
            "recommendation": "Approve",
            "requested_limit_amount": 80_000_000.0,
            "requested_tenor_days": 365,
            "currency": "USD",
            "status": "Draft",
            "required_approvals": 1,
            "required_min_seniority": "officer",
            "four_eyes_required": False,
            "summary": "Draft annual review for BP with stable risk posture and no immediate structural changes proposed.",
            "rationale": "Performance remains consistent with prior review cycle. Draft prepared for committee pack completion.",
            "conditions": "Complete updated financial spreading and attach latest public rating package before submission.",
            "created_by": anna,
            "submitted_by": None,
            "final_decision_by": None,
            "submitted_at": None,
            "final_decision_at": None,
            "expires_at": now + timedelta(days=120),
            "approvals": [],
        },
        {
            "title": "Demo CN - Gunvor onboarding request",
            "counterparty_short_name": "Gunvor",
            "note_type": "New Limit",
            "recommendation": "Reject",
            "requested_limit_amount": 7_500_000.0,
            "requested_tenor_days": 180,
            "currency": "USD",
            "status": "Rejected",
            "required_approvals": 1,
            "required_min_seniority": "senior",
            "four_eyes_required": False,
            "summary": "Proposal to onboard a larger Gunvor line was rejected pending stronger credit comfort and clearance status improvement.",
            "rationale": "Counterparty is not credit-cleared and current control posture is not sufficient for the requested expansion.",
            "conditions": "Revisit only after formal clearance, refreshed financial package, and revised structure.",
            "created_by": anna,
            "submitted_by": anna,
            "final_decision_by": sarah,
            "submitted_at": now - timedelta(days=9),
            "final_decision_at": now - timedelta(days=8),
            "expires_at": now + timedelta(days=30),
            "approvals": [
                {"approver": sarah, "decision": "Rejected", "decision_notes": "Rejected pending credit clearance and improved documentation.", "approval_order": 1, "decided_at": now - timedelta(days=8, hours=3)},
            ],
        },
        {
            "title": "Demo CN - Trafigura LNG seasonal extension",
            "counterparty_short_name": "Trafigura",
            "note_type": "Renewal",
            "recommendation": "Approve",
            "requested_limit_amount": 12_000_000.0,
            "requested_tenor_days": 180,
            "currency": "USD",
            "status": "Archived",
            "required_approvals": 1,
            "required_min_seniority": "officer",
            "four_eyes_required": False,
            "summary": "Seasonal LNG extension completed and archived after final decision and implementation.",
            "rationale": "Facility extension was approved for winter season coverage and subsequently archived as a completed decision record.",
            "conditions": "Archive retained for audit trail.",
            "created_by": mike,
            "submitted_by": mike,
            "final_decision_by": sarah,
            "submitted_at": now - timedelta(days=40),
            "final_decision_at": now - timedelta(days=38),
            "expires_at": now - timedelta(days=5),
            "approvals": [
                {"approver": sarah, "decision": "Approved", "decision_notes": "Approved and now retained as closed archive evidence.", "approval_order": 1, "decided_at": now - timedelta(days=38, hours=2)},
            ],
        },
    ]

    created = 0
    skipped = 0

    for spec in note_specs:
        existing = db.query(CreditNote).filter(CreditNote.title == spec["title"]).first()
        if existing:
            skipped += 1
            continue

        cp = get_counterparty(spec["counterparty_short_name"])
        if cp is None:
            raise RuntimeError(f"Counterparty not found for demo note: {spec['counterparty_short_name']}")

        linked_limit = None
        linked_excess = None

        if spec["counterparty_short_name"] == "Mercuria":
            linked_limit = get_limit(cp.id, product_group="NGLs")
            linked_excess = get_excess(cp.id, "LimitBreached")
        elif spec["counterparty_short_name"] == "Glencore":
            linked_limit = get_limit(cp.id, status="Watchlist")
            linked_excess = get_excess(cp.id, "LimitBreached")
        elif spec["counterparty_short_name"] == "SHELL HOLDCO":
            linked_limit = get_limit(cp.id)
        elif spec["counterparty_short_name"] == "BP Oil":
            linked_limit = get_limit(cp.id)
        elif spec["counterparty_short_name"] == "Gunvor":
            linked_limit = get_limit(cp.id)
            linked_excess = get_excess(cp.id)
        elif spec["counterparty_short_name"] == "Trafigura":
            linked_limit = get_limit(cp.id, product_group="LNG")

        note = CreditNote(
            counterparty_id=cp.id,
            linked_limit_id=linked_limit.id if linked_limit else None,
            linked_excess_id=linked_excess.id if linked_excess else None,
            note_type=spec["note_type"],
            title=spec["title"],
            recommendation=spec["recommendation"],
            summary=spec["summary"],
            rationale=spec["rationale"],
            conditions=spec["conditions"],
            requested_limit_amount=spec["requested_limit_amount"],
            requested_tenor_days=spec["requested_tenor_days"],
            currency=spec["currency"],
            status=spec["status"],
            required_approvals=spec["required_approvals"],
            required_min_seniority=spec["required_min_seniority"],
            four_eyes_required=spec["four_eyes_required"],
            created_by_user_id=spec["created_by"].id,
            submitted_by_user_id=spec["submitted_by"].id if spec["submitted_by"] else None,
            final_decision_by_user_id=spec["final_decision_by"].id if spec["final_decision_by"] else None,
            submitted_at=spec["submitted_at"],
            final_decision_at=spec["final_decision_at"],
            expires_at=spec["expires_at"],
            escalation_target_role="head_credit_officer" if spec["required_min_seniority"] in {"senior", "head"} else None,
        )
        db.add(note)
        db.flush()

        write_seed_audit(
            record_id=note.id,
            action="Create",
            changed_by_user_id=spec["created_by"].id,
            old_values=None,
            new_values=f"Demo seed created credit note '{note.title}' with status {note.status}.",
        )

        if spec["submitted_by"]:
            write_seed_audit(
                record_id=note.id,
                action="Update",
                changed_by_user_id=spec["submitted_by"].id,
                old_values="status=Draft",
                new_values=f"status={note.status}; required_approvals={note.required_approvals}",
            )

        for approval_spec in spec["approvals"]:
            approval = CreditNoteApproval(
                credit_note_id=note.id,
                approver_user_id=approval_spec["approver"].id,
                decision=approval_spec["decision"],
                decision_notes=approval_spec["decision_notes"],
                approval_order=approval_spec["approval_order"],
                decided_at=approval_spec["decided_at"],
            )
            db.add(approval)

        created += 1

    db.commit()

    return {
        "created": created,
        "skipped_existing": skipped,
        "total_credit_notes": db.query(CreditNote).count(),
    }


if __name__ == "__main__":
    import os
    import sys

    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    from database.db import SessionLocal, init_db

    init_db()
    db = SessionLocal()
    try:
        result = seed_credit_notes_demo(db)
        print(result)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
