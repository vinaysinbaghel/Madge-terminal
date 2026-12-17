"""Market data query services combining PostgreSQL persistence and Redis cache."""

from __future__ import annotations

from datetime import datetime, time, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from sqlalchemy import desc, exists, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.market import Exchange, HistoricalPrice, Instrument, MarketQuote
from app.schemas.api import (
    HistoricalResponse,
    InstrumentDetail,
    InstrumentSummary,
    MarketOverviewResponse,
    MarketStatusOut,
    MoverOut,
    MoversResponse,
    OHLCVBarOut,
    QuoteOut,
)
from app.services.cache_service import CacheService


def _quote_to_out(q: MarketQuote, asset_type: str) -> QuoteOut:
    now = datetime.now(timezone.utc)
    max_age = timedelta(hours=24) if asset_type in ("commodity", "forex") else timedelta(hours=18)
    is_stale = (now - q.timestamp) > max_age
    if is_stale:
        data_status = "stale"
    elif q.is_delayed:
        data_status = "delayed"
    else:
        data_status = "live"

    return QuoteOut(
        price=float(q.price),
        change=float(q.change) if q.change is not None else None,
        change_percent=float(q.change_percent) if q.change_percent is not None else None,
        open_price=float(q.open_price) if q.open_price is not None else None,
        high_price=float(q.high_price) if q.high_price is not None else None,
        low_price=float(q.low_price) if q.low_price is not None else None,
        previous_close=float(q.previous_close) if q.previous_close is not None else None,
        volume=int(q.volume) if q.volume is not None else None,
        source=q.source,
        is_delayed=q.is_delayed,
        delay_minutes=q.delay_minutes,
        timestamp=q.timestamp,
        ingested_at=q.ingested_at,
        is_stale=is_stale,
        data_status=data_status,
    )


def _latest_quotes_map(db: Session, instrument_ids: list[int]) -> dict[int, MarketQuote]:
    if not instrument_ids:
        return {}
    subq = (
        select(
            MarketQuote.instrument_id,
            func.max(MarketQuote.id).label("max_id"),
        )
        .where(MarketQuote.instrument_id.in_(instrument_ids))
        .group_by(MarketQuote.instrument_id)
        .subquery()
    )
    rows = db.scalars(
        select(MarketQuote).join(subq, MarketQuote.id == subq.c.max_id)
    ).all()
    return {row.instrument_id: row for row in rows}


def build_instrument_summaries(db: Session, instruments: list[Instrument]) -> list[InstrumentSummary]:
    """Attach latest quote and freshness state to each Instrument."""
    quotes_map = _latest_quotes_map(db, [i.id for i in instruments])
    results: list[InstrumentSummary] = []
    for inst in instruments:
        q = quotes_map.get(inst.id)
        q_out = _quote_to_out(q, inst.asset_type) if q else None
        results.append(
            InstrumentSummary(
                id=inst.id,
                symbol=inst.symbol,
                name=inst.name,
                asset_type=inst.asset_type,
                exchange=inst.exchange.code,
                country=inst.exchange.country,
                currency=inst.currency,
                latest_quote=q_out,
                data_status=q_out.data_status if q_out else "unavailable",
            )
        )
    return results


def get_market_status_list() -> list[MarketStatusOut]:
    """Compute current NSE and NASDAQ session open/closed status in exchange timezones."""
    sessions = [
        ("NSE", "Asia/Kolkata", time(9, 15), time(15, 30)),
        ("BSE", "Asia/Kolkata", time(9, 15), time(15, 30)),
        ("NASDAQ", "America/New_York", time(9, 30), time(16, 0)),
    ]
    out: list[MarketStatusOut] = []
    for ex, tz_name, open_t, close_t in sessions:
        local_now = datetime.now(ZoneInfo(tz_name))
        is_weekday = local_now.weekday() < 5
        is_open = is_weekday and (open_t <= local_now.time() <= close_t)
        out.append(
            MarketStatusOut(
                exchange=ex,
                timezone=tz_name,
                status="open" if is_open else "closed",
                local_time=local_now.strftime("%Y-%m-%d %H:%M %Z"),
            )
        )
    return out


def list_instruments(
    db: Session,
    *,
    q: Optional[str] = None,
    asset_type: Optional[str] = None,
    exchange: Optional[str] = None,
    has_history: bool = False,
    limit: int = 50,
) -> list[InstrumentSummary]:
    stmt = (
        select(Instrument)
        .join(Exchange)
        .options(joinedload(Instrument.exchange))
        .where(Instrument.is_active.is_(True))
    )
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(Instrument.symbol.ilike(pattern), Instrument.name.ilike(pattern)))
    if asset_type:
        stmt = stmt.where(Instrument.asset_type == asset_type.lower())
    if exchange:
        stmt = stmt.where(Exchange.code == exchange.upper())
    if has_history:
        stmt = stmt.where(
            exists(select(HistoricalPrice.id).where(HistoricalPrice.instrument_id == Instrument.id))
        )

    stmt = stmt.order_by(Instrument.asset_type, Instrument.symbol).limit(limit)
    instruments = db.scalars(stmt).unique().all()
    return build_instrument_summaries(db, list(instruments))


def get_instrument_detail(db: Session, instrument_id: int) -> Optional[InstrumentDetail]:
    inst = db.scalar(
        select(Instrument)
        .options(joinedload(Instrument.exchange))
        .where(Instrument.id == instrument_id)
    )
    if inst is None:
        return None
    summary = build_instrument_summaries(db, [inst])[0]
    hist_count = db.scalar(
        select(func.count(HistoricalPrice.id)).where(HistoricalPrice.instrument_id == inst.id)
    ) or 0
    return InstrumentDetail(
        **summary.model_dump(),
        timezone=inst.exchange.timezone,
        historical_count=int(hist_count),
    )


def get_instrument_quote(db: Session, instrument_id: int) -> Optional[QuoteOut]:
    inst = db.scalar(select(Instrument).where(Instrument.id == instrument_id))
    if inst is None:
        return None
    q = db.scalar(
        select(MarketQuote)
        .where(MarketQuote.instrument_id == instrument_id)
        .order_by(desc(MarketQuote.id))
        .limit(1)
    )
    if q is None:
        return None
    return _quote_to_out(q, inst.asset_type)


def get_instrument_history(
    db: Session, instrument_id: int, *, limit: int = 180
) -> Optional[HistoricalResponse]:
    inst = db.scalar(
        select(Instrument)
        .options(joinedload(Instrument.exchange))
        .where(Instrument.id == instrument_id)
    )
    if inst is None:
        return None
    bars = db.scalars(
        select(HistoricalPrice)
        .where(HistoricalPrice.instrument_id == instrument_id)
        .order_by(HistoricalPrice.timestamp.asc())
        .limit(limit)
    ).all()
    return HistoricalResponse(
        instrument_id=inst.id,
        symbol=inst.symbol,
        exchange=inst.exchange.code,
        currency=inst.currency,
        count=len(bars),
        bars=[
            OHLCVBarOut(
                timestamp=b.timestamp,
                open=float(b.open),
                high=float(b.high),
                low=float(b.low),
                close=float(b.close),
                volume=int(b.volume) if b.volume is not None else None,
                source=b.source,
            )
            for b in bars
        ],
    )


def get_movers(db: Session, *, limit: int = 15) -> MoversResponse:
    cached = CacheService.get_json("movers:NSE")
    if cached:
        gainers = [MoverOut(**m) for m in cached.get("gainers", [])[:limit]]
        losers = [MoverOut(**m) for m in cached.get("losers", [])[:limit]]
        updated_at = (
            datetime.fromisoformat(cached["updated_at"]) if cached.get("updated_at") else None
        )
        return MoversResponse(
            exchange="NSE", updated_at=updated_at, gainers=gainers, losers=losers
        )

    # Fallback: derive movers from latest stored equity quotes across NSE + NASDAQ
    equities = list_instruments(db, asset_type="equity", limit=100)
    with_pct = [e for e in equities if e.latest_quote and e.latest_quote.change_percent is not None]
    sorted_desc = sorted(
        with_pct, key=lambda x: x.latest_quote.change_percent or 0.0, reverse=True
    )
    gainers = [
        MoverOut(
            symbol=e.symbol,
            name=e.name,
            exchange=e.exchange,
            price=e.latest_quote.price,  # type: ignore[union-attr]
            change=e.latest_quote.change,  # type: ignore[union-attr]
            change_percent=e.latest_quote.change_percent or 0.0,  # type: ignore[union-attr]
            volume=e.latest_quote.volume,  # type: ignore[union-attr]
            direction="gain",
            source=e.latest_quote.source,  # type: ignore[union-attr]
            timestamp=e.latest_quote.timestamp,  # type: ignore[union-attr]
        )
        for e in sorted_desc[:limit]
        if (e.latest_quote.change_percent or 0.0) >= 0  # type: ignore[union-attr]
    ]
    losers = [
        MoverOut(
            symbol=e.symbol,
            name=e.name,
            exchange=e.exchange,
            price=e.latest_quote.price,  # type: ignore[union-attr]
            change=e.latest_quote.change,  # type: ignore[union-attr]
            change_percent=e.latest_quote.change_percent or 0.0,  # type: ignore[union-attr]
            volume=e.latest_quote.volume,  # type: ignore[union-attr]
            direction="loss",
            source=e.latest_quote.source,  # type: ignore[union-attr]
            timestamp=e.latest_quote.timestamp,  # type: ignore[union-attr]
        )
        for e in reversed(sorted_desc)
        if (e.latest_quote.change_percent or 0.0) < 0  # type: ignore[union-attr]
    ][:limit]

    return MoversResponse(
        exchange="ALL",
        updated_at=datetime.now(timezone.utc),
        gainers=gainers,
        losers=losers,
    )


def get_market_overview(db: Session) -> MarketOverviewResponse:
    all_summaries = list_instruments(db, limit=150)
    indices = [s for s in all_summaries if s.asset_type == "index"]
    india_eq = [
        s for s in all_summaries if s.asset_type == "equity" and s.exchange in ("NSE", "BSE")
    ][:15]
    us_eq = [s for s in all_summaries if s.asset_type == "equity" and s.exchange == "NASDAQ"][:10]
    commodities = [s for s in all_summaries if s.asset_type == "commodity"]
    forex = [s for s in all_summaries if s.asset_type == "forex"]

    return MarketOverviewResponse(
        generated_at=datetime.now(timezone.utc),
        market_status=get_market_status_list(),
        indices=indices,
        india_equities=india_eq,
        us_equities=us_eq,
        commodities=commodities,
        forex=forex,
        movers=get_movers(db, limit=8),
        macro=CacheService.get_json("macro:ecb_hicp"),
    )
