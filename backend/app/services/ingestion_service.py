"""Data validation, normalization persistence, and provider ingestion orchestration."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.market import Exchange, HistoricalPrice, Instrument, MarketQuote
from app.models.news import NewsArticle, NewsInstrument
from app.models.provider_log import ApiProviderLog
from app.providers import (
    AlphaVantageProvider,
    BaseProvider,
    EcbProvider,
    FinnhubProvider,
    GdeltProvider,
    NseMcpProvider,
    ProviderError,
    TejBazaarProvider,
    YFinanceProvider,
)
from app.providers.base import ProviderCallMeta
from app.schemas.market import (
    NormalizedMover,
    NormalizedNewsItem,
    NormalizedOHLCV,
    NormalizedQuote,
)
from app.services.cache_service import CacheService
from app.services.seed_service import seed_master_data

logger = logging.getLogger(__name__)


def _record_provider_meta(db: Session, meta: Optional[ProviderCallMeta]) -> None:
    if meta is None:
        return
    db.add(
        ApiProviderLog(
            provider=meta.provider,
            status=meta.status,
            endpoint=meta.endpoint[:255],
            response_time=meta.response_time,
            http_status=meta.http_status,
            error=meta.error,
            checked_at=meta.checked_at,
        )
    )


def _log_provider_failure(db: Session, provider: BaseProvider, endpoint: str, exc: Exception) -> None:
    if provider.last_telemetry is not None:
        _record_provider_meta(db, provider.last_telemetry)
    else:
        db.add(
            ApiProviderLog(
                provider=provider.name,
                status="error",
                endpoint=endpoint[:255],
                response_time=0.0,
                error=str(exc)[:1000],
                checked_at=datetime.now(timezone.utc),
            )
        )
    db.commit()


def _get_or_create_instrument(
    db: Session,
    *,
    symbol: str,
    exchange_code: str,
    asset_type: str,
    currency: str,
    name: Optional[str] = None,
) -> Optional[Instrument]:
    exchange = db.scalar(select(Exchange).where(Exchange.code == exchange_code))
    if exchange is None:
        return None
    inst = db.scalar(
        select(Instrument).where(
            Instrument.symbol == symbol.upper(),
            Instrument.exchange_id == exchange.id,
        )
    )
    if inst is None:
        inst = Instrument(
            symbol=symbol.upper(),
            name=name or symbol.upper(),
            asset_type=asset_type,
            exchange_id=exchange.id,
            currency=currency,
            is_active=True,
        )
        db.add(inst)
        db.flush()
    return inst


def _validate_quote(q: NormalizedQuote) -> bool:
    if q.price is None or not q.price.is_finite() or q.price <= Decimal("0"):
        return False
    return True


def _validate_ohlcv(bar: NormalizedOHLCV) -> bool:
    for field in (bar.open, bar.high, bar.low, bar.close):
        if field is None or not field.is_finite() or field <= Decimal("0"):
            return False
    if bar.high < bar.low:
        return False
    return True


def persist_quotes(db: Session, quotes: list[NormalizedQuote]) -> int:
    """Validate and insert quote snapshots into PostgreSQL + update Redis cache."""
    saved = 0
    for q in quotes:
        if not _validate_quote(q):
            logger.warning("Rejected invalid quote for %s from %s", q.symbol, q.source)
            continue
        inst = _get_or_create_instrument(
            db,
            symbol=q.symbol,
            exchange_code=q.exchange,
            asset_type=q.asset_type,
            currency=q.currency,
        )
        if inst is None:
            continue
        row = MarketQuote(
            instrument_id=inst.id,
            price=q.price,
            change=q.change,
            change_percent=q.change_percent,
            open_price=q.open_price,
            high_price=q.high_price,
            low_price=q.low_price,
            previous_close=q.previous_close,
            volume=q.volume,
            source=q.source,
            is_delayed=q.is_delayed,
            delay_minutes=q.delay_minutes,
            timestamp=q.timestamp,
            ingested_at=datetime.now(timezone.utc),
        )
        db.add(row)
        CacheService.set_json(
            f"quote:{inst.id}",
            q.model_dump(mode="json"),
            ttl_seconds=300 if q.asset_type in ("equity", "index") else 3600,
        )
        saved += 1
    db.commit()
    return saved


def persist_historical_bars(db: Session, bars: list[NormalizedOHLCV]) -> int:
    """Validate and idempotently insert historical OHLCV bars without overwriting existing bars."""
    if not bars:
        return 0
    saved = 0
    for bar in bars:
        if not _validate_ohlcv(bar):
            continue
        asset_type = (
            "index"
            if bar.symbol in ("NIFTY 50", "NIFTY BANK", "NIFTY NEXT 50", "NIFTY IT", "INDIA VIX", "SENSEX", "IXIC", "SPX")
            else ("commodity" if bar.exchange == "COMMODITIES" else "equity")
        )
        currency = "INR" if bar.exchange in ("NSE", "BSE") else "USD"
        inst = _get_or_create_instrument(
            db,
            symbol=bar.symbol,
            exchange_code=bar.exchange,
            asset_type=asset_type,
            currency=currency,
        )
        if inst is None:
            continue
        stmt = (
            pg_insert(HistoricalPrice)
            .values(
                instrument_id=inst.id,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
                source=bar.source,
                timestamp=bar.timestamp,
                ingested_at=datetime.now(timezone.utc),
            )
            .on_conflict_do_nothing(constraint="uq_historical_instrument_ts")
        )
        res = db.execute(stmt)
        if res.rowcount and res.rowcount > 0:
            saved += int(res.rowcount)
    db.commit()
    return saved


def persist_news(db: Session, items: list[NormalizedNewsItem]) -> int:
    """Deduplicate by URL and persist normalized news articles + instrument links."""
    if not items:
        return 0

    all_instruments = db.scalars(select(Instrument)).all()
    sym_to_id = {inst.symbol.upper(): inst.id for inst in all_instruments}

    saved = 0
    for item in items:
        if not item.url or not item.title:
            continue
        existing = db.scalar(select(NewsArticle).where(NewsArticle.url == item.url))
        if existing is not None:
            continue
        article = NewsArticle(
            title=item.title,
            source=item.source,
            provider=item.provider,
            url=item.url,
            summary=item.summary,
            category=item.category,
            language=item.language,
            published_at=item.published_at,
            ingested_at=datetime.now(timezone.utc),
        )
        db.add(article)
        db.flush()

        linked_ids: set[int] = set()
        for sym in item.related_symbols:
            inst_id = sym_to_id.get(sym.upper())
            if inst_id and inst_id not in linked_ids:
                db.add(NewsInstrument(news_id=article.id, instrument_id=inst_id))
                linked_ids.add(inst_id)

        # Also infer mentions by matching tracked symbol tokens in title
        upper_title = item.title.upper()
        for sym, inst_id in sym_to_id.items():
            if len(sym) >= 4 and sym in upper_title and inst_id not in linked_ids:
                db.add(NewsInstrument(news_id=article.id, instrument_id=inst_id))
                linked_ids.add(inst_id)

        saved += 1
    db.commit()
    return saved


async def refresh_nse_market() -> dict[str, int]:
    """Fetch live NSE indices, tracked equities, and gainers/losers."""
    nse = NseMcpProvider()
    db = SessionLocal()
    quotes_saved = 0
    movers_cached = 0
    try:
        # Indices
        try:
            indices = await nse.get_live_indices()
            _record_provider_meta(db, nse.last_telemetry)
            key_names = {"NIFTY 50", "NIFTY BANK", "NIFTY NEXT 50", "NIFTY IT", "INDIA VIX"}
            selected = [q for q in indices if q.symbol in key_names] or indices[:10]
            quotes_saved += persist_quotes(db, selected)
        except ProviderError as exc:
            _log_provider_failure(db, nse, "cm_get_live_indices", exc)

        # Tracked NSE Equities
        nse_equities = db.scalars(
            select(Instrument)
            .join(Exchange)
            .where(Exchange.code == "NSE", Instrument.asset_type == "equity", Instrument.is_active.is_(True))
        ).all()
        for inst in nse_equities[:10]:
            try:
                q = await nse.get_stock_quote(inst.symbol)
                _record_provider_meta(db, nse.last_telemetry)
                quotes_saved += persist_quotes(db, [q])
            except ProviderError as exc:
                _log_provider_failure(db, nse, f"cm_get_stock_quote:{inst.symbol}", exc)

        # Gainers & Losers cached in Redis
        gainers: list[NormalizedMover] = []
        losers: list[NormalizedMover] = []
        try:
            gainers = await nse.get_movers("gain", limit=15)
            _record_provider_meta(db, nse.last_telemetry)
        except ProviderError as exc:
            _log_provider_failure(db, nse, "cm_get_live_gainers", exc)
        try:
            losers = await nse.get_movers("loss", limit=15)
            _record_provider_meta(db, nse.last_telemetry)
        except ProviderError as exc:
            _log_provider_failure(db, nse, "cm_get_live_losers", exc)

        if gainers or losers:
            CacheService.set_json(
                "movers:NSE",
                {
                    "exchange": "NSE",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "gainers": [m.model_dump(mode="json") for m in gainers],
                    "losers": [m.model_dump(mode="json") for m in losers],
                },
                ttl_seconds=300,
            )
            movers_cached = len(gainers) + len(losers)
        db.commit()
    finally:
        db.close()
    return {"nse_quotes_saved": quotes_saved, "nse_movers_cached": movers_cached}


async def refresh_us_market() -> dict[str, int]:
    """Fetch US equity quotes from Finnhub."""
    finnhub = FinnhubProvider()
    if not finnhub.is_configured():
        return {"us_quotes_saved": 0}

    db = SessionLocal()
    saved = 0
    try:
        us_equities = db.scalars(
            select(Instrument)
            .join(Exchange)
            .where(Exchange.code == "NASDAQ", Instrument.asset_type == "equity")
        ).all()
        for inst in us_equities:
            try:
                q = await finnhub.get_quote(inst.symbol)
                _record_provider_meta(db, finnhub.last_telemetry)
                saved += persist_quotes(db, [q])
            except ProviderError as exc:
                _log_provider_failure(db, finnhub, f"/quote:{inst.symbol}", exc)
        db.commit()
    finally:
        db.close()
    return {"us_quotes_saved": saved}


async def refresh_forex_and_commodities() -> dict[str, int]:
    """Fetch forex via ECB (zero quota) and precious metals/oil via Alpha Vantage (quota-guarded)."""
    db = SessionLocal()
    saved = 0
    try:
        # 1. ECB Forex (free, no daily quota) with Alpha Vantage fallback
        ecb = EcbProvider()
        fx_saved = 0
        try:
            fx_quotes = await ecb.get_forex_rates()
            _record_provider_meta(db, ecb.last_telemetry)
            fx_saved = persist_quotes(db, fx_quotes)
            saved += fx_saved
        except ProviderError as exc:
            _log_provider_failure(db, ecb, "EXR:daily", exc)

        av = AlphaVantageProvider()
        if fx_saved == 0 and av.is_configured():
            for from_c, to_c in (("USD", "INR"), ("EUR", "USD")):
                allowed, _ = CacheService.increment_daily_quota("alpha_vantage", limit=18)
                if not allowed:
                    break
                try:
                    q = await av.get_forex_rate(from_c, to_c)
                    _record_provider_meta(db, av.last_telemetry)
                    saved += persist_quotes(db, [q])
                except ProviderError as exc:
                    _log_provider_failure(db, av, f"CURRENCY_EXCHANGE_RATE:{from_c}/{to_c}", exc)

        # 2. ECB Euro area inflation macro cache
        try:
            hicp = await ecb.get_euro_inflation()
            _record_provider_meta(db, ecb.last_telemetry)
            CacheService.set_json("macro:ecb_hicp", hicp, ttl_seconds=86400)
        except ProviderError as exc:
            _log_provider_failure(db, ecb, "ICP:hicp_anr", exc)

        # 3. Alpha Vantage Commodities (strictly guarded <= 18 calls/day to preserve 25/day limit)
        if av.is_configured():
            for metal in ("GOLD", "SILVER"):
                allowed, _ = CacheService.increment_daily_quota("alpha_vantage", limit=18)
                if not allowed:
                    logger.warning("Alpha Vantage daily quota guard reached; skipping %s", metal)
                    break
                try:
                    q = await av.get_precious_metal_spot(metal)
                    _record_provider_meta(db, av.last_telemetry)
                    saved += persist_quotes(db, [q])
                except ProviderError as exc:
                    _log_provider_failure(db, av, f"GOLD_SILVER_SPOT:{metal}", exc)

            for oil_fn in ("WTI", "BRENT"):
                if CacheService.get_json(f"av_oil_done:{oil_fn}"):
                    continue
                allowed, _ = CacheService.increment_daily_quota("alpha_vantage", limit=18)
                if not allowed:
                    break
                try:
                    bars = await av.get_commodity_series(oil_fn)
                    _record_provider_meta(db, av.last_telemetry)
                    persist_historical_bars(db, bars)
                    if bars:
                        latest = bars[0]
                        prev = bars[1] if len(bars) > 1 else None
                        chg = (latest.close - prev.close) if prev else None
                        pct = (
                            ((chg / prev.close) * Decimal("100"))
                            if chg is not None and prev
                            else None
                        )
                        saved += persist_quotes(
                            db,
                            [
                                NormalizedQuote(
                                    symbol=oil_fn,
                                    exchange="COMMODITIES",
                                    asset_type="commodity",
                                    currency="USD",
                                    price=latest.close,
                                    change=chg,
                                    change_percent=pct,
                                    source=av.name,
                                    is_delayed=True,
                                    delay_minutes=1440,
                                    timestamp=latest.timestamp,
                                )
                            ],
                        )
                    CacheService.set_json(f"av_oil_done:{oil_fn}", True, ttl_seconds=43200)
                except ProviderError as exc:
                    _log_provider_failure(db, av, f"{oil_fn}:daily", exc)
        db.commit()
    finally:
        db.close()
    return {"fx_commodities_saved": saved}


async def refresh_news_feeds() -> dict[str, int]:
    """Fetch financial news from Finnhub and GDELT with deduplication."""
    db = SessionLocal()
    saved = 0
    try:
        finnhub = FinnhubProvider()
        if finnhub.is_configured():
            try:
                fh_news = await finnhub.get_market_news(category="general", limit=25)
                _record_provider_meta(db, finnhub.last_telemetry)
                saved += persist_news(db, fh_news)
            except ProviderError as exc:
                _log_provider_failure(db, finnhub, "/news", exc)

        gdelt = GdeltProvider()
        queries = [
            ("india", "(NIFTY OR Sensex OR \"NSE India\" OR RBI) sourcelang:english"),
            ("us", "(Nasdaq OR \"Wall Street\" OR \"Federal Reserve\") sourcelang:english"),
            ("commodities", "(\"gold price\" OR \"crude oil\" OR OPEC OR silver) sourcelang:english"),
            ("global", "(\"stock market\" OR \"central bank\" OR inflation) sourcelang:english"),
        ]
        for category, query in queries:
            try:
                arts = await gdelt.fetch_articles(query, category=category, max_records=15)
                _record_provider_meta(db, gdelt.last_telemetry)
                saved += persist_news(db, arts)
            except ProviderError as exc:
                _log_provider_failure(db, gdelt, f"doc:{category}", exc)
        db.commit()
    finally:
        db.close()
    return {"news_saved": saved}


async def refresh_nse_historical() -> dict[str, int]:
    """Backfill/refresh 6-month daily OHLCV history for tracked NSE stocks and indices."""
    nse = NseMcpProvider()
    db = SessionLocal()
    bars_saved = 0
    try:
        nse_instruments = db.scalars(
            select(Instrument)
            .join(Exchange)
            .where(Exchange.code == "NSE", Instrument.is_active.is_(True))
        ).all()
        for inst in nse_instruments:
            try:
                if inst.asset_type == "index":
                    if inst.symbol == "INDIA VIX":
                        continue
                    bars = await nse.get_index_history(inst.symbol, months=6)
                else:
                    bars = await nse.get_stock_history(inst.symbol, months=6)
                _record_provider_meta(db, nse.last_telemetry)
                bars_saved += persist_historical_bars(db, bars)
            except ProviderError as exc:
                _log_provider_failure(db, nse, f"history:{inst.symbol}", exc)
        db.commit()
    finally:
        db.close()
    return {"historical_bars_saved": bars_saved}


async def refresh_global_and_bse_history() -> dict[str, int]:
    """Fetch US/Global/Commodity OHLCV & BSE data via yfinance and tej-bazaar."""
    yf_prov = YFinanceProvider()
    tej = TejBazaarProvider()
    db = SessionLocal()
    bars_saved = 0
    quotes_saved = 0
    try:
        # 1. tej-bazaar: official BSE Bhavcopy Parquet EOD bars
        for sym in ("RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"):
            try:
                bars = await tej.get_equity_history(sym, exchange="BSE", limit=180)
                _record_provider_meta(db, tej.last_telemetry)
                bars_saved += persist_historical_bars(db, bars)
            except ProviderError as exc:
                _log_provider_failure(db, tej, f"parquet:BSE:{sym}", exc)

        # 2. yfinance: US stocks OHLCV (AAPL, MSFT, NVDA, AMZN, GOOGL, TSLA, META)
        for sym in ("AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "TSLA", "META"):
            try:
                bars = await yf_prov.get_history(sym, symbol=sym, exchange="NASDAQ", period="6mo")
                _record_provider_meta(db, yf_prov.last_telemetry)
                bars_saved += persist_historical_bars(db, bars)
            except ProviderError as exc:
                _log_provider_failure(db, yf_prov, f"history:{sym}", exc)

        # 3. yfinance: Global & BSE indices (quotes + OHLCV)
        index_map = [
            ("^BSESN", "SENSEX", "BSE", "INR"),
            ("^IXIC", "IXIC", "NASDAQ", "USD"),
            ("^GSPC", "SPX", "NASDAQ", "USD"),
        ]
        for yf_sym, sym, ex, ccy in index_map:
            try:
                bars = await yf_prov.get_history(yf_sym, symbol=sym, exchange=ex, period="6mo")
                _record_provider_meta(db, yf_prov.last_telemetry)
                bars_saved += persist_historical_bars(db, bars)
                q = await yf_prov.get_quote_from_history(
                    yf_sym, symbol=sym, exchange=ex, asset_type="index", currency=ccy
                )
                quotes_saved += persist_quotes(db, [q])
            except ProviderError as exc:
                _log_provider_failure(db, yf_prov, f"index:{yf_sym}", exc)

        # 4. yfinance: BSE recent quotes + OHLCV tail
        for sym in ("RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK"):
            yf_sym = f"{sym}.BO"
            try:
                bars = await yf_prov.get_history(yf_sym, symbol=sym, exchange="BSE", period="3mo")
                _record_provider_meta(db, yf_prov.last_telemetry)
                bars_saved += persist_historical_bars(db, bars)
                q = await yf_prov.get_quote_from_history(
                    yf_sym, symbol=sym, exchange="BSE", asset_type="equity", currency="INR"
                )
                quotes_saved += persist_quotes(db, [q])
            except ProviderError as exc:
                _log_provider_failure(db, yf_prov, f"bse:{yf_sym}", exc)

        # 5. yfinance: Commodities OHLCV + WTI/BRENT quote fallback
        commodity_map = [
            ("GC=F", "GOLD"),
            ("SI=F", "SILVER"),
            ("CL=F", "WTI"),
            ("BZ=F", "BRENT"),
        ]
        for yf_sym, sym in commodity_map:
            try:
                bars = await yf_prov.get_history(
                    yf_sym, symbol=sym, exchange="COMMODITIES", period="6mo"
                )
                _record_provider_meta(db, yf_prov.last_telemetry)
                bars_saved += persist_historical_bars(db, bars)
                if sym == "WTI":
                    q = await yf_prov.get_quote_from_history(
                        yf_sym,
                        symbol=sym,
                        exchange="COMMODITIES",
                        asset_type="commodity",
                        currency="USD",
                    )
                    quotes_saved += persist_quotes(db, [q])
            except ProviderError as exc:
                _log_provider_failure(db, yf_prov, f"commodity:{yf_sym}", exc)

        db.commit()
    finally:
        db.close()
    return {"global_bse_bars_saved": bars_saved, "global_bse_quotes_saved": quotes_saved}


async def run_full_refresh() -> dict[str, int]:
    """Ensure master instruments exist and execute a full multi-provider refresh."""
    db = SessionLocal()
    try:
        seed_master_data(db)
    finally:
        db.close()

    res: dict[str, int] = {}
    res.update(await refresh_nse_market())
    res.update(await refresh_us_market())
    res.update(await refresh_forex_and_commodities())
    res.update(await refresh_nse_historical())
    res.update(await refresh_global_and_bse_history())
    res.update(await refresh_news_feeds())
    return res
