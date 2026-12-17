# MarketPulse — Internal REST API Documentation (Phase 1)

Base URL: `http://127.0.0.1:8000/api/v1`

All provider responses are normalized on the backend. Provider keys and upstream schemas never leak into frontend components.

---

## Health & System

- `GET /api/v1/health`
  - Returns overall status (`ok` / `degraded`), PostgreSQL and Redis connection states, and last-known status + quota notes for all 5 providers (`nse_mcp`, `finnhub`, `alpha_vantage`, `gdelt`, `ecb`).

---

## Market Overview, Indices, Commodities, Forex & Movers

- `GET /api/v1/market/overview`
  - Consolidated dashboard payload: exchange market status (`NSE`, `NASDAQ`), indices, India & US equities, commodities, forex, top gainers/losers, and ECB Euro inflation macro indicator.
- `GET /api/v1/market/indices`
  - Returns tracked indices (`NIFTY 50`, `NIFTY BANK`, `NIFTY NEXT 50`, `NIFTY IT`, `INDIA VIX`).
- `GET /api/v1/market/movers?limit=15`
  - Returns top gainers and top losers (from NSE MCP cache or stored equity snapshots).
- `GET /api/v1/commodities`
  - Returns `GOLD`, `SILVER`, `WTI`, and `BRENT`.
- `GET /api/v1/forex`
  - Returns `USD/INR`, `EUR/USD`, `GBP/USD`, and `USD/JPY`.
- `POST /api/v1/market/refresh`
  - Triggers an immediate multi-provider ingestion run.

---

## Instruments, Historical OHLCV & Technical Indicators

- `GET /api/v1/instruments?q=&asset_type=&exchange=&limit=50`
  - Search and filter instruments across NSE, NASDAQ, COMMODITIES, and FOREX.
- `GET /api/v1/instruments/{id}`
  - Detailed instrument metadata, exchange timezone, stored bar count, and latest quote.
- `GET /api/v1/instruments/{id}/quote`
  - Latest quote with `source`, `is_delayed`, `delay_minutes`, `is_stale`, `data_status`, `timestamp`, and `ingested_at`.
- `GET /api/v1/instruments/{id}/history?limit=180`
  - Chronological daily OHLCV bars from `historical_prices`.
- `GET /api/v1/instruments/{id}/indicators?limit=180`
  - Computes `SMA(20)`, `SMA(50)`, `EMA(12)`, `EMA(26)`, `RSI(14)`, and `MACD(12, 26, 9)` from locally stored historical OHLCV bars using Pandas/NumPy.

---

## Consolidated News

- `GET /api/v1/news?category=&q=&instrument_id=&limit=30&offset=0`
  - Paginated, URL-deduplicated articles across `global`, `india`, `us`, and `commodities`.
- `GET /api/v1/news/{id}`
  - Full news record and linked instrument symbols.

---

## Authentication & Watchlists (JWT)

- `POST /api/v1/auth/register` — Register user, initialize `Primary Watchlist`, return Bearer JWT.
- `POST /api/v1/auth/login` — Authenticate user and return Bearer JWT.
- `GET /api/v1/auth/me` — Return current authenticated user.
- `GET /api/v1/watchlists` — List authenticated user's watchlists and latest instrument quotes.
- `POST /api/v1/watchlists` — Create a named watchlist.
- `POST /api/v1/watchlists/{id}/items` — Add `instrument_id` to watchlist.
- `DELETE /api/v1/watchlists/{id}/items/{instrument_id}` — Remove instrument from watchlist.
