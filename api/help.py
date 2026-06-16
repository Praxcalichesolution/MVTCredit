"""
API for in-app help center content.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.auth import get_current_user
from ai.help_catalog import get_help_article, get_help_catalog, search_help
from database.db import get_db

router = APIRouter()


@router.get("/catalog")
async def help_catalog(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return {"items": get_help_catalog(), "total": len(get_help_catalog())}


@router.get("/search")
async def help_search(
    q: str = Query(""),
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    items = search_help(q, limit=limit) if q else get_help_catalog()[:limit]
    return {"items": items, "total": len(items), "query": q}


@router.get("/article/{article_id}")
async def help_article(
    article_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    item = get_help_article(article_id)
    return {"item": item}
