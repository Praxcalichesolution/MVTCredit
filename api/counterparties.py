"""
api/counterparties.py — Counterparty management endpoints.
MVT Credit System — Phase 2.
"""
import asyncio
import base64
import logging
from datetime import datetime, date, timedelta
from typing import Optional

from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import case, func
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, joinedload

from database.db import get_db
from api.auth import get_current_user, get_current_credit_officer, get_current_admin
from api.audit import write_audit_log

log = logging.getLogger(__name__)
router = APIRouter()
_COUNTERPARTY_LIST_RETRY_DELAYS_SECONDS = (0.25, 0.75)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _cp_to_dict(cp, open_excess_count: int = 0, total_limit: Optional[float] = 0.0, avg_util: Optional[float] = 0.0) -> dict:
    """Serialise a Counterparty ORM row to a plain dict."""
    today = date.today()
    next_review = cp.next_review_date
    review_overdue = False
    if next_review is not None:
        nd = next_review.date() if hasattr(next_review, "date") else next_review
        review_overdue = nd < today

    owner_name = None
    if cp.relationship_owner:
        owner_name = cp.relationship_owner.full_name

    return {
        "id": cp.id,
        "legal_name": cp.legal_name,
        "short_name": cp.short_name,
        "status": cp.status,
        "credit_cleared": bool(cp.credit_cleared),
        "country_domicile": cp.country_domicile,
        "country_risk": cp.country_risk,
        "country_ppob": cp.country_ppob,
        "industry": cp.industry,
        "group_id": cp.group_id,
        "parent_id": cp.parent_id,
        "relationship_owner_id": cp.relationship_owner_id,
        "relationship_owner_name": owner_name,
        "isda_signed": bool(cp.isda_signed),
        "netting_type": cp.netting_type,
        "review_frequency": cp.review_frequency,
        "last_review_date": str(cp.last_review_date) if cp.last_review_date else None,
        "next_review_date": str(cp.next_review_date) if cp.next_review_date else None,
        "review_overdue": review_overdue,
        "credit_health_score": cp.credit_health_score,
        "health_score_updated_at": str(cp.health_score_updated_at) if cp.health_score_updated_at else None,
        "ai_credit_brief": cp.ai_credit_brief,
        "ai_brief_updated_at": str(cp.ai_brief_updated_at) if cp.ai_brief_updated_at else None,
        "open_excess_count": open_excess_count,
        "total_limit_amount": round(total_limit, 2) if total_limit is not None else None,
        "avg_utilisation_pct": round(avg_util, 2) if avg_util is not None else None,
        "created_at": str(cp.created_at) if cp.created_at else None,
        "updated_at": str(cp.updated_at) if cp.updated_at else None,
    }


def _review_frequency_days(freq: str) -> int:
    """Convert review frequency string to days."""
    mapping = {
        "Monthly": 30,
        "Quarterly": 91,
        "Semi-Annual": 182,
        "Annual": 365,
        "Bi-Annual": 730,
    }
    return mapping.get(freq, 91)


def _compute_limit_summary(counterparty_id: int, db: Session) -> tuple:
    """Return (count, total_amount, avg_utilisation_pct) for a counterparty's open limits."""
    from database.models import CreditLimit
    limits = (
        db.query(CreditLimit)
        .filter(CreditLimit.counterparty_id == counterparty_id, CreditLimit.status == "Open")
        .all()
    )
    if not limits:
        return 0, 0.0, 0.0
    total = sum(float(l.limit_amount or 0) for l in limits)
    pcts = []
    for l in limits:
        la = float(l.limit_amount or 0)
        used = float(l.used_amount or 0)
        pcts.append((used / la * 100) if la > 0 else 0.0)
    avg_util = sum(pcts) / len(pcts) if pcts else 0.0
    return len(limits), total, avg_util


def _open_excess_count(counterparty_id: int, db: Session) -> int:
    from database.models import Excess
    return db.query(Excess).filter(
        Excess.counterparty_id == counterparty_id,
        Excess.status == "Open",
    ).count()


def _bulk_counterparty_summaries(counterparty_ids: list[int], db: Session) -> tuple[dict[int, tuple[float, float]], dict[int, int]]:
    """Return grouped limit/utilisation and open-excess summaries for many counterparties."""
    from database.models import CreditLimit, Excess

    if not counterparty_ids:
        return {}, {}

    utilisation_expr = case(
        (CreditLimit.limit_amount > 0, (CreditLimit.used_amount / CreditLimit.limit_amount) * 100.0),
        else_=0.0,
    )

    limit_rows = (
        db.query(
            CreditLimit.counterparty_id,
            func.coalesce(func.sum(CreditLimit.limit_amount), 0.0),
            func.coalesce(func.avg(utilisation_expr), 0.0),
        )
        .filter(
            CreditLimit.counterparty_id.in_(counterparty_ids),
            CreditLimit.status == "Open",
        )
        .group_by(CreditLimit.counterparty_id)
        .all()
    )
    limit_summary = {
        counterparty_id: (float(total_limit or 0.0), float(avg_util or 0.0))
        for counterparty_id, total_limit, avg_util in limit_rows
    }

    excess_rows = (
        db.query(Excess.counterparty_id, func.count(Excess.id))
        .filter(
            Excess.counterparty_id.in_(counterparty_ids),
            Excess.status == "Open",
        )
        .group_by(Excess.counterparty_id)
        .all()
    )
    excess_summary = {
        counterparty_id: int(open_count or 0)
        for counterparty_id, open_count in excess_rows
    }

    return limit_summary, excess_summary


def _is_retryable_sqlserver_deadlock(exc: Exception) -> bool:
    """Return True when SQL Server chose this request as a deadlock victim."""
    if not isinstance(exc, DBAPIError):
        return False

    message_parts = [str(exc)]
    if getattr(exc, "orig", None) is not None:
        message_parts.append(str(exc.orig))
        orig_args = getattr(exc.orig, "args", ())
        message_parts.extend(str(arg) for arg in orig_args)

    message = " ".join(message_parts).lower()
    return "deadlock victim" in message or "transaction (process id" in message or "(1205)" in message


# ── List / Create ─────────────────────────────────────────────────────────────

@router.get("/groups")
async def list_groups(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """List all counterparty groups."""
    from database.models import CounterpartyGroup
    groups = db.query(CounterpartyGroup).order_by(CounterpartyGroup.name).all()
    return {
        "groups": [
            {
                "id": g.id,
                "name": g.name,
                "description": g.description,
                "created_at": str(g.created_at) if g.created_at else None,
            }
            for g in groups
        ],
        "total": len(groups),
    }


@router.post("/groups", status_code=status.HTTP_201_CREATED)
async def create_group(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    """Create a new counterparty group (admin only)."""
    from database.models import CounterpartyGroup
    grp = CounterpartyGroup(
        name=body.get("name"),
        description=body.get("description"),
    )
    db.add(grp)
    db.commit()
    db.refresh(grp)
    return {
        "id": grp.id,
        "name": grp.name,
        "description": grp.description,
        "created_at": str(grp.created_at) if grp.created_at else None,
    }


@router.get("/")
async def list_counterparties(
    status_filter: Optional[str] = Query(None, alias="status"),
    country: Optional[str] = None,
    group_id: Optional[int] = None,
    credit_cleared: Optional[bool] = None,
    search: Optional[str] = None,
    include_limit_summary: bool = Query(default=True),
    limit: int = Query(default=50, le=500),
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """List counterparties with optional filtering and pagination."""
    from database.models import Counterparty
    attempts = len(_COUNTERPARTY_LIST_RETRY_DELAYS_SECONDS) + 1
    for attempt in range(1, attempts + 1):
        try:
            q = db.query(Counterparty).options(joinedload(Counterparty.relationship_owner))

            if status_filter:
                q = q.filter(Counterparty.status == status_filter)
            if country:
                q = q.filter(Counterparty.country_domicile == country)
            if group_id is not None:
                q = q.filter(Counterparty.group_id == group_id)
            if credit_cleared is not None:
                q = q.filter(Counterparty.credit_cleared == credit_cleared)
            if search:
                q = q.filter(Counterparty.legal_name.ilike(f"%{search}%"))

            counterparties = q.order_by(Counterparty.legal_name).offset(offset).limit(limit).all()
            counterparty_ids = [cp.id for cp in counterparties]
            limit_summary = {}
            excess_summary = {}
            if include_limit_summary:
                limit_summary, excess_summary = _bulk_counterparty_summaries(counterparty_ids, db)
            else:
                from database.models import Excess

                excess_rows = (
                    db.query(Excess.counterparty_id, func.count(Excess.id))
                    .filter(
                        Excess.counterparty_id.in_(counterparty_ids),
                        Excess.status == "Open",
                    )
                    .group_by(Excess.counterparty_id)
                    .all()
                )
                excess_summary = {
                    counterparty_id: int(open_count or 0)
                    for counterparty_id, open_count in excess_rows
                }

            result = []
            for cp in counterparties:
                total_lim, avg_util = limit_summary.get(cp.id, (None, None) if not include_limit_summary else (0.0, 0.0))
                excess_count = excess_summary.get(cp.id, 0)
                result.append(_cp_to_dict(cp, open_excess_count=excess_count, total_limit=total_lim, avg_util=avg_util))

            return result
        except Exception as exc:
            db.rollback()
            try:
                db.expire_all()
            except Exception:
                pass

            if not _is_retryable_sqlserver_deadlock(exc) or attempt >= attempts:
                raise

            delay = _COUNTERPARTY_LIST_RETRY_DELAYS_SECONDS[attempt - 1]
            log.warning(
                "Retrying counterparty list after SQL Server deadlock "
                "(attempt %d/%d, sleep %.2fs).",
                attempt + 1,
                attempts,
                delay,
            )
            await asyncio.sleep(delay)


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_counterparty(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Create a new counterparty. Requires credit_officer or admin."""
    from database.models import Counterparty
    cp = Counterparty(
        legal_name=body.get("legal_name"),
        short_name=body.get("short_name"),
        parent_id=body.get("parent_id"),
        country_domicile=body.get("country_domicile"),
        country_risk=body.get("country_risk"),
        country_ppob=body.get("country_ppob"),
        industry=body.get("industry"),
        group_id=body.get("group_id"),
        credit_cleared=body.get("credit_cleared", False),
        status=body.get("status", "Active"),
        relationship_owner_id=body.get("relationship_owner_id"),
        review_frequency=body.get("review_frequency", "Quarterly"),
        isda_signed=body.get("isda_signed", False),
        netting_type=body.get("netting_type", "None"),
    )
    db.add(cp)
    db.flush()  # get id before commit

    write_audit_log(
        db=db,
        table_name="counterparties",
        record_id=cp.id,
        action="Create",
        changed_by_user_id=current_user["id"],
        old_values=None,
        new_values=body,
    )

    db.commit()
    db.refresh(cp)
    return _cp_to_dict(cp)


@router.post("/bulk-upsert")
async def bulk_upsert_counterparties(
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Bulk create/update counterparties from JSON rows."""
    from database.models import Counterparty

    rows = body.get("rows") or []
    dry_run = bool(body.get("dry_run", False))
    errors = []
    valid_rows = []

    for idx, row in enumerate(rows, start=1):
        if not row.get("legal_name"):
            errors.append({"row": idx, "message": "legal_name is required"})
            continue
        valid_rows.append(row)

    if dry_run or errors:
        return {"dry_run": True, "valid_rows": len(valid_rows), "errors": errors}

    created = 0
    updated = 0
    for row in valid_rows:
        cp = None
        if row.get("id"):
            cp = db.query(Counterparty).filter(Counterparty.id == int(row["id"])).first()
        if not cp:
            cp = (
                db.query(Counterparty)
                .filter(
                    Counterparty.legal_name == row.get("legal_name"),
                    Counterparty.country_domicile == row.get("country_domicile"),
                )
                .first()
            )
        if cp:
            for field in (
                "legal_name",
                "short_name",
                "parent_id",
                "country_domicile",
                "country_risk",
                "country_ppob",
                "industry",
                "group_id",
                "credit_cleared",
                "status",
                "relationship_owner_id",
                "review_frequency",
                "isda_signed",
                "netting_type",
            ):
                if field in row:
                    setattr(cp, field, row[field])
            updated += 1
        else:
            db.add(Counterparty(
                legal_name=row.get("legal_name"),
                short_name=row.get("short_name"),
                parent_id=row.get("parent_id"),
                country_domicile=row.get("country_domicile"),
                country_risk=row.get("country_risk"),
                country_ppob=row.get("country_ppob"),
                industry=row.get("industry"),
                group_id=row.get("group_id"),
                credit_cleared=bool(row.get("credit_cleared", False)),
                status=row.get("status", "Active"),
                relationship_owner_id=row.get("relationship_owner_id"),
                review_frequency=row.get("review_frequency", "Quarterly"),
                isda_signed=bool(row.get("isda_signed", False)),
                netting_type=row.get("netting_type", "None"),
            ))
            created += 1

    db.commit()
    return {"created": created, "updated": updated, "errors": []}


# ── Detail / Update ───────────────────────────────────────────────────────────

@router.get("/{cp_id}")
async def get_counterparty(
    cp_id: int,
    light: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Full counterparty detail with nested summaries."""
    from database.models import Counterparty, CreditLimit, CreditRating, Exposure, Excess

    cp = (
        db.query(Counterparty)
        .options(
            joinedload(Counterparty.relationship_owner),
            joinedload(Counterparty.parent),
            joinedload(Counterparty.children),
        )
        .filter(Counterparty.id == cp_id)
        .first()
    )
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    total_lim = None if light else 0.0
    avg_util = None if light else 0.0
    limits_summary = {
        "count": None if light else 0,
        "total_amount": round(total_lim, 2) if total_lim is not None else None,
        "avg_utilisation_pct": round(avg_util, 2) if avg_util is not None else None,
        "deferred": bool(light),
    }
    if not light:
        limits = (
            db.query(CreditLimit)
            .filter(CreditLimit.counterparty_id == cp_id, CreditLimit.status == "Open")
            .all()
        )
        total_lim = sum(float(l.limit_amount or 0) for l in limits)
        pcts = []
        for l in limits:
            la = float(l.limit_amount or 0)
            used = float(l.used_amount or 0)
            pcts.append((used / la * 100) if la > 0 else 0.0)
        avg_util = sum(pcts) / len(pcts) if pcts else 0.0
        limits_summary = {
            "count": len(limits),
            "total_amount": round(total_lim, 2),
            "avg_utilisation_pct": round(avg_util, 2),
            "deferred": False,
        }

    # Current ratings (one per agency)
    ratings = (
        db.query(CreditRating)
        .filter(CreditRating.counterparty_id == cp_id, CreditRating.is_current == True)
        .all()
    )
    current_ratings = [
        {
            "id": r.id,
            "agency": r.agency,
            "rating": r.rating,
            "rating_type": r.rating_type,
            "rating_date": str(r.rating_date) if r.rating_date else None,
            "watch_status": r.watch_status,
            "recovery_rate_pct": r.recovery_rate_pct,
        }
        for r in ratings
    ]

    # Exposure summary
    exposures = db.query(Exposure).filter(Exposure.counterparty_id == cp_id).all()
    total_gross = sum(float(e.total_gross_exposure or 0) for e in exposures)
    total_net = sum(float(e.total_net_exposure or 0) for e in exposures)
    exposure_summary = {
        "total_gross": round(total_gross, 2),
        "total_net": round(total_net, 2),
    }

    # Open excess count
    open_excess = db.query(Excess).filter(
        Excess.counterparty_id == cp_id, Excess.status == "Open"
    ).count()

    # Children
    children_list = [
        {"id": ch.id, "legal_name": ch.legal_name, "status": ch.status}
        for ch in (cp.children or [])
    ]

    # Parent
    parent_info = None
    if cp.parent:
        parent_info = {"id": cp.parent.id, "legal_name": cp.parent.legal_name, "status": cp.parent.status}

    data = _cp_to_dict(cp, open_excess_count=open_excess, total_limit=total_lim, avg_util=avg_util)
    data["limits_summary"] = limits_summary
    data["current_ratings"] = current_ratings
    data["exposure_summary"] = exposure_summary
    data["children"] = children_list
    data["parent"] = parent_info
    data["light_mode"] = light

    return data


@router.put("/{cp_id}")
async def update_counterparty(
    cp_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Update a counterparty. Requires credit_officer or admin. Writes audit log."""
    from database.models import Counterparty

    cp = db.query(Counterparty).filter(Counterparty.id == cp_id).first()
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    updatable = [
        "legal_name", "short_name", "parent_id", "country_domicile", "country_risk",
        "country_ppob", "industry", "group_id", "credit_cleared", "status",
        "relationship_owner_id", "review_frequency", "isda_signed", "netting_type",
        "ai_credit_brief",
    ]
    old_values = {k: getattr(cp, k, None) for k in updatable if k in body}
    for k in updatable:
        if k in body:
            setattr(cp, k, body[k])

    write_audit_log(
        db=db,
        table_name="counterparties",
        record_id=cp_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values=old_values,
        new_values={k: body[k] for k in updatable if k in body},
    )

    db.commit()
    db.refresh(cp)
    return _cp_to_dict(cp)


# ── Hierarchy ─────────────────────────────────────────────────────────────────

def _build_hierarchy_node(cp, db, depth: int = 0, max_depth: int = 10) -> dict:
    """Recursively build hierarchy node."""
    from database.models import Counterparty
    node = {
        "id": cp.id,
        "legal_name": cp.legal_name,
        "short_name": cp.short_name,
        "status": cp.status,
        "credit_health_score": cp.credit_health_score,
        "children": [],
    }
    if depth < max_depth:
        children = db.query(Counterparty).filter(Counterparty.parent_id == cp.id).all()
        for ch in children:
            node["children"].append(_build_hierarchy_node(ch, db, depth + 1, max_depth))
    return node


@router.get("/{cp_id}/hierarchy")
async def get_hierarchy(
    cp_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return full parent+children tree as nested JSON."""
    from database.models import Counterparty

    cp = db.query(Counterparty).filter(Counterparty.id == cp_id).first()
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    # Walk up to root
    root = cp
    while root.parent_id is not None:
        parent = db.query(Counterparty).filter(Counterparty.id == root.parent_id).first()
        if parent is None:
            break
        root = parent

    return {"hierarchy": _build_hierarchy_node(root, db)}


# ── Documents ─────────────────────────────────────────────────────────────────

@router.get("/{cp_id}/documents")
async def list_documents(
    cp_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """List attached documents for a counterparty (metadata only)."""
    from database.models import Counterparty, CounterpartyDocument
    cp = db.query(Counterparty).filter(Counterparty.id == cp_id).first()
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    docs = (
        db.query(CounterpartyDocument)
        .filter(CounterpartyDocument.counterparty_id == cp_id)
        .options(joinedload(CounterpartyDocument.uploaded_by))
        .order_by(CounterpartyDocument.uploaded_at.desc())
        .all()
    )
    result = []
    for d in docs:
        result.append({
            "id": d.id,
            "filename": d.filename,
            "original_filename": d.original_filename,
            "content_type": d.content_type,
            "file_size": d.file_size,
            "uploaded_by_user_id": d.uploaded_by_user_id,
            "uploaded_by_name": d.uploaded_by.full_name if d.uploaded_by else None,
            "uploaded_at": str(d.uploaded_at) if d.uploaded_at else None,
            "ai_extracted_content": d.ai_extracted_content,
        })
    return {"documents": result, "total": len(result)}


@router.post("/{cp_id}/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(
    cp_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Upload a document for a counterparty. File content stored as base64."""
    from database.models import Counterparty, CounterpartyDocument

    cp = db.query(Counterparty).filter(Counterparty.id == cp_id).first()
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    content = await file.read()
    encoded = base64.b64encode(content).decode("utf-8")
    safe_filename = f"cp_{cp_id}_{int(datetime.utcnow().timestamp())}_{file.filename}"

    doc = CounterpartyDocument(
        counterparty_id=cp_id,
        filename=safe_filename,
        original_filename=file.filename,
        content_type=file.content_type,
        file_size=len(content),
        uploaded_by_user_id=current_user["id"],
        uploaded_at=datetime.utcnow(),
        file_content=encoded,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "original_filename": doc.original_filename,
        "content_type": doc.content_type,
        "file_size": doc.file_size,
        "uploaded_at": str(doc.uploaded_at),
    }


@router.get("/{cp_id}/documents/{doc_id}/download")
async def download_document(
    cp_id: int,
    doc_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return file as a binary response."""
    from database.models import CounterpartyDocument

    doc = db.query(CounterpartyDocument).filter(
        CounterpartyDocument.id == doc_id,
        CounterpartyDocument.counterparty_id == cp_id,
    ).first()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    file_content_attr = getattr(doc, "file_content", None)
    if not file_content_attr:
        raise HTTPException(status_code=404, detail="File content not stored")

    try:
        raw = base64.b64decode(file_content_attr)
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to decode file content")

    return Response(
        content=raw,
        media_type=doc.content_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{doc.original_filename}"',
            "Content-Length": str(len(raw)),
        },
    )


# ── Audit log ─────────────────────────────────────────────────────────────────

@router.get("/{cp_id}/audit")
async def get_audit_log(
    cp_id: int,
    limit: int = Query(default=100, le=500),
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return audit log entries for this counterparty, newest first."""
    from database.models import AuditLog, Counterparty

    cp = db.query(Counterparty).filter(Counterparty.id == cp_id).first()
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    entries = (
        db.query(AuditLog)
        .filter(AuditLog.table_name == "counterparties", AuditLog.record_id == cp_id)
        .order_by(AuditLog.changed_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "audit_log": [
            {
                "id": e.id,
                "action": e.action,
                "changed_by_user_id": e.changed_by_user_id,
                "changed_by_name": e.changed_by.full_name if getattr(e, "changed_by", None) else None,
                "changed_at": str(e.changed_at) if e.changed_at else None,
                "old_values": e.old_values,
                "new_values": e.new_values,
            }
            for e in entries
        ],
        "total": len(entries),
    }


# ── Review ────────────────────────────────────────────────────────────────────

@router.post("/{cp_id}/review")
async def process_review(
    cp_id: int,
    body: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_credit_officer),
):
    """Process a credit review for a counterparty.

    Body: {outcome: str, notes: str}
    Sets last_review_date = today, computes next_review_date, writes audit log.
    """
    from database.models import Counterparty

    cp = db.query(Counterparty).filter(Counterparty.id == cp_id).first()
    if cp is None:
        raise HTTPException(status_code=404, detail="Counterparty not found")

    today = datetime.utcnow()
    freq_days = _review_frequency_days(cp.review_frequency or "Quarterly")
    next_review = today + timedelta(days=freq_days)

    old_values = {
        "last_review_date": str(cp.last_review_date) if cp.last_review_date else None,
        "next_review_date": str(cp.next_review_date) if cp.next_review_date else None,
    }

    cp.last_review_date = today
    cp.next_review_date = next_review

    new_values = {
        "last_review_date": str(today),
        "next_review_date": str(next_review),
        "outcome": body.get("outcome"),
        "notes": body.get("notes"),
    }

    write_audit_log(
        db=db,
        table_name="counterparties",
        record_id=cp_id,
        action="Update",
        changed_by_user_id=current_user["id"],
        old_values=old_values,
        new_values=new_values,
    )

    db.commit()
    db.refresh(cp)

    count, total_lim, avg_util = _compute_limit_summary(cp_id, db)
    excess_count = _open_excess_count(cp_id, db)
    return _cp_to_dict(cp, open_excess_count=excess_count, total_limit=total_lim, avg_util=avg_util)
