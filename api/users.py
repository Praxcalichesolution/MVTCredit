"""
api/users.py — MVT-Credit User Management API
Roles: credit_officer, trader, risk, admin
Seniority levels: analyst, officer, senior, head
"""
from typing import List, Optional
import json

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from sqlalchemy import text

from database.db import get_db
from api.auth import get_current_user, get_current_admin, get_password_hash

router = APIRouter()

VALID_ROLES = {"credit_officer", "trader", "risk", "admin", "executive"}
VALID_SENIORITY = {"analyst", "officer", "senior", "head"}


# ── Pydantic models ──────────────────────────────────────────────────────────

class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    seniority_level: Optional[str] = None
    desk: Optional[str] = None
    title: Optional[str] = None
    is_active: int

    class Config:
        from_attributes = True


class UserCreate(BaseModel):
    email: str
    password: str
    full_name: str
    role: str
    seniority_level: Optional[str] = None
    desk: Optional[str] = None
    title: Optional[str] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    seniority_level: Optional[str] = None
    desk: Optional[str] = None
    title: Optional[str] = None
    is_active: Optional[int] = None


class SelfUpdate(BaseModel):
    full_name: Optional[str] = None
    password: Optional[str] = None


# ── Helpers ──────────────────────────────────────────────────────────────────

def _row_to_dict(row) -> dict:
    return {
        "id": row.id,
        "email": row.email,
        "full_name": row.full_name,
        "role": row.role,
        "seniority_level": row.seniority_level,
        "desk": row.desk,
        "title": row.title,
        "is_active": row.is_active,
    }


def _fetch_user_or_404(db: Session, user_id: int) -> dict:
    row = db.execute(
        text(
            "SELECT id, email, full_name, role, seniority_level, desk, title, is_active "
            "FROM users WHERE id = :uid"
        ),
        {"uid": user_id}
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return row


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get("/", response_model=List[UserOut])
async def list_users(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    """List all users. Admin only."""
    rows = db.execute(
        text(
            "SELECT id, email, full_name, role, seniority_level, desk, title, is_active "
            "FROM users ORDER BY full_name"
        )
    ).fetchall()
    return [_row_to_dict(r) for r in rows]


@router.post("/", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(
    data: UserCreate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    """Create a new user. Admin only."""
    if data.role not in VALID_ROLES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid role. Must be one of: {', '.join(sorted(VALID_ROLES))}"
        )
    if data.seniority_level and data.seniority_level not in VALID_SENIORITY:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid seniority_level. Must be one of: {', '.join(sorted(VALID_SENIORITY))}"
        )

    existing = db.execute(
        text("SELECT id FROM users WHERE email = :email"),
        {"email": data.email.lower().strip()}
    ).fetchone()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    db.execute(
        text(
            "INSERT INTO users (email, hashed_password, full_name, role, seniority_level, desk, title, is_active) "
            "VALUES (:email, :pw, :full_name, :role, :seniority_level, :desk, :title, 1)"
        ),
        {
            "email": data.email.lower().strip(),
            "pw": get_password_hash(data.password),
            "full_name": data.full_name,
            "role": data.role,
            "seniority_level": data.seniority_level,
            "desk": data.desk,
            "title": data.title,
        }
    )
    db.commit()

    row = db.execute(
        text(
            "SELECT id, email, full_name, role, seniority_level, desk, title, is_active "
            "FROM users WHERE email = :email"
        ),
        {"email": data.email.lower().strip()}
    ).fetchone()
    return _row_to_dict(row)


@router.get("/me", response_model=UserOut)
async def get_me(current_user: dict = Depends(get_current_user)):
    """Return the authenticated user's own profile."""
    return current_user


@router.put("/me", response_model=UserOut)
async def update_me(
    data: SelfUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Update own profile: name and/or password only."""
    updates = {}
    if data.full_name is not None:
        updates["full_name"] = data.full_name
    if data.password is not None:
        updates["hashed_password"] = get_password_hash(data.password)

    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")

    set_clause = ", ".join(f"{k} = :{k}" for k in updates)
    updates["uid"] = current_user["id"]
    db.execute(text(f"UPDATE users SET {set_clause} WHERE id = :uid"), updates)
    db.commit()

    row = _fetch_user_or_404(db, current_user["id"])
    return _row_to_dict(row)


@router.get("/{user_id}", response_model=UserOut)
async def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    """Get a specific user by ID. Admin only."""
    row = _fetch_user_or_404(db, user_id)
    return _row_to_dict(row)


@router.put("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: int,
    data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    """Update a user's details. Admin only."""
    _fetch_user_or_404(db, user_id)  # 404 if not found

    if data.role is not None and data.role not in VALID_ROLES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid role. Must be one of: {', '.join(sorted(VALID_ROLES))}"
        )
    if data.seniority_level is not None and data.seniority_level not in VALID_SENIORITY:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid seniority_level. Must be one of: {', '.join(sorted(VALID_SENIORITY))}"
        )

    updates = {k: v for k, v in data.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No fields to update")

    set_clause = ", ".join(f"{k} = :{k}" for k in updates)
    updates["uid"] = user_id
    db.execute(text(f"UPDATE users SET {set_clause} WHERE id = :uid"), updates)
    db.commit()

    row = _fetch_user_or_404(db, user_id)
    return _row_to_dict(row)


@router.delete("/{user_id}")
async def deactivate_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_admin),
):
    """Soft-delete (deactivate) a user. Admin only."""
    if user_id == current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account"
        )
    row = _fetch_user_or_404(db, user_id)
    db.execute(text("UPDATE users SET is_active = 0 WHERE id = :uid"), {"uid": user_id})
    db.commit()
    return {"message": f"User {row.email} deactivated", "user_id": user_id}


@router.get("/{user_id}/dashboard-layout")
async def get_dashboard_layout(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Return the saved dashboard widget layout for a user."""
    # Users can only read their own layout unless admin
    if current_user["id"] != user_id and current_user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    _fetch_user_or_404(db, user_id)

    row = db.execute(
        text("SELECT dashboard_layout FROM users WHERE id = :uid"),
        {"uid": user_id}
    ).fetchone()

    raw = row.dashboard_layout if row and row.dashboard_layout else None
    layout = json.loads(raw) if raw else {}
    return {"user_id": user_id, "layout": layout}


@router.put("/{user_id}/dashboard-layout")
async def save_dashboard_layout(
    user_id: int,
    layout: dict,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    """Save the dashboard widget layout for a user."""
    # Users can only save their own layout unless admin
    if current_user["id"] != user_id and current_user["role"] != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    _fetch_user_or_404(db, user_id)

    db.execute(
        text("UPDATE users SET dashboard_layout = :layout WHERE id = :uid"),
        {"layout": json.dumps(layout), "uid": user_id}
    )
    db.commit()
    return {"user_id": user_id, "saved": True, "layout": layout}
