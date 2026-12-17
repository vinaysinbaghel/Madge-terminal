# MarketPulse — Database Schema (Phase 1)

PostgreSQL 16 schema managed via SQLAlchemy 2.0 and Alembic (`backend/migrations/`).

## Design Rules

- All monetary prices use `NUMERIC(18, 6)` to avoid floating-point rounding errors.
- All timestamps are stored timezone-aware in **UTC** (`DateTime(timezone=True)`).
- `market_quotes` stores both provider `timestamp` and ingestion `ingested_at`, plus `source`, `is_delayed`, and `delay_minutes`.
- `historical_prices` is strictly isolated from `market_quotes` with a unique constraint on `(instrument_id, timestamp)` so OHLCV bars are never overwritten by quote snapshots.
- `news_articles` enforces a unique constraint on `url` to prevent duplicate news ingestion.

## Tables

| Table | Purpose | Key Constraints / Indexes |
| --- | --- | --- |
| `users` | Authenticated platform users | Unique `email` |
| `exchanges` | Market venues (`NSE`, `NASDAQ`, `COMMODITIES`, `FOREX`) | Unique `code`, `name` |
| `instruments` | Master list of equities, indices, commodities, forex pairs | Unique `(symbol, exchange_id)`, indexed `symbol`, `asset_type` |
| `market_quotes` | Point-in-time quotes with attribution & delay flags | Indexed `(instrument_id, timestamp)` |
| `historical_prices` | Daily OHLCV bars for charts & technical indicators | Unique `(instrument_id, timestamp)` |
| `news_articles` | Deduplicated news articles from GDELT & Finnhub | Unique `url`, indexed `published_at`, `category` |
| `news_instruments` | Join table linking articles to instruments | Composite PK `(news_id, instrument_id)` |
| `market_events` | Corporate actions & market calendar events | Indexed `event_date` |
| `watchlists` | User-owned watchlists | Unique `(user_id, name)` |
| `watchlist_items` | Instruments saved inside a watchlist | Unique `(watchlist_id, instrument_id)` |
| `api_provider_logs` | Telemetry & error audit log for external API calls | Indexed `(provider, checked_at)` |
