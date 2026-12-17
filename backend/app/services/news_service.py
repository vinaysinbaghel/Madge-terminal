"""News query, search, and instrument-linked article retrieval service."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.market import Instrument
from app.models.news import NewsArticle, NewsInstrument
from app.schemas.api import NewsArticleOut, NewsListResponse


def list_news(
    db: Session,
    *,
    category: Optional[str] = None,
    q: Optional[str] = None,
    instrument_id: Optional[int] = None,
    limit: int = 30,
    offset: int = 0,
) -> NewsListResponse:
    """List deduplicated news articles with optional category, keyword, or instrument filter."""
    stmt = select(NewsArticle).options(joinedload(NewsArticle.instrument_links))

    if category and category.lower() != "all":
        stmt = stmt.where(NewsArticle.category == category.lower())
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(NewsArticle.title.ilike(pattern), NewsArticle.source.ilike(pattern))
        )
    if instrument_id is not None:
        stmt = stmt.join(NewsInstrument).where(NewsInstrument.instrument_id == instrument_id)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = int(db.scalar(count_stmt) or 0)

    articles = (
        db.scalars(
            stmt.order_by(desc(NewsArticle.published_at)).offset(offset).limit(limit)
        )
        .unique()
        .all()
    )

    inst_ids = {link.instrument_id for art in articles for link in art.instrument_links}
    id_to_sym: dict[int, str] = {}
    if inst_ids:
        rows = db.scalars(select(Instrument).where(Instrument.id.in_(inst_ids))).all()
        id_to_sym = {r.id: r.symbol for r in rows}

    items = [
        NewsArticleOut(
            id=art.id,
            title=art.title,
            source=art.source,
            provider=art.provider,
            url=art.url,
            summary=art.summary,
            category=art.category,
            language=art.language,
            published_at=art.published_at,
            ingested_at=art.ingested_at,
            related_symbols=[
                id_to_sym[link.instrument_id]
                for link in art.instrument_links
                if link.instrument_id in id_to_sym
            ],
        )
        for art in articles
    ]
    return NewsListResponse(total=total, limit=limit, offset=offset, items=items)


def get_news_detail(db: Session, news_id: int) -> Optional[NewsArticleOut]:
    art = db.scalar(
        select(NewsArticle)
        .options(joinedload(NewsArticle.instrument_links))
        .where(NewsArticle.id == news_id)
    )
    if art is None:
        return None
    inst_ids = [link.instrument_id for link in art.instrument_links]
    syms: list[str] = []
    if inst_ids:
        rows = db.scalars(select(Instrument).where(Instrument.id.in_(inst_ids))).all()
        syms = [r.symbol for r in rows]
    return NewsArticleOut(
        id=art.id,
        title=art.title,
        source=art.source,
        provider=art.provider,
        url=art.url,
        summary=art.summary,
        category=art.category,
        language=art.language,
        published_at=art.published_at,
        ingested_at=art.ingested_at,
        related_symbols=syms,
    )
