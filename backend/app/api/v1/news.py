"""Consolidated financial news endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.api import NewsArticleOut, NewsListResponse
from app.services import news_service

router = APIRouter(prefix="/news", tags=["news"])


@router.get("", response_model=NewsListResponse)
def get_news(
    category: Optional[str] = Query(default=None, description="all, global, india, us, commodities"),
    q: Optional[str] = Query(default=None, description="Keyword search in headline or source"),
    instrument_id: Optional[int] = Query(default=None, description="Filter by linked instrument ID"),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> NewsListResponse:
    """Return paginated, deduplicated financial news."""
    return news_service.list_news(
        db,
        category=category,
        q=q,
        instrument_id=instrument_id,
        limit=limit,
        offset=offset,
    )


@router.get("/{news_id}", response_model=NewsArticleOut)
def get_news_item(news_id: int, db: Session = Depends(get_db)) -> NewsArticleOut:
    """Return single news article details."""
    article = news_service.get_news_detail(db, news_id)
    if article is None:
        raise HTTPException(status_code=404, detail="News article not found")
    return article
