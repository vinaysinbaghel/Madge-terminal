# MarketPulse — External Data Provider Limitations, Quotas & Data Rights

Last verified: 2026-12-14

This document records the free-tier quotas, endpoint availability, latency, and redistribution constraints verified during Phase 1 Task 3.

---

## 1. NSE Official MCP Servers (`nse_mcp`)

- **Official URL:** https://www.nse.in/nse-mcp
- **Endpoints:**
  - `cm-market`: `https://mcp.nseindia.in/cmmkt/mcp` (18 tools — live equity, indices, gainers/losers, market status)
  - `nse-bhavcopy`: `https://mcp.nseindia.in/bhavcopy/cm/mcp` (25 tools — 5 years of EOD historical OHLCV, breadth, corporate actions)
- **Authentication:** None required (public Streamable HTTP MCP JSON-RPC). Requires `Accept: application/json, text/event-stream` and an `initialize` handshake before `tools/call`.
- **Latency & Coverage:**
  - Near real-time cash market quotes are delayed by **1–3 minutes** per NSE disclosure (`is_delayed=True`).
  - No tick-by-tick or Level 2 order book data.
  - Bhavcopy covers ~3,500–5,000 NSE-listed equities with daily EOD OHLCV for up to 5 years.
- **Observed Upstream Quirk (2026-12-14):**
  - `nse_get_gainers` currently returns a server-side Java cast exception (`ArrayList cannot be cast to Map`). MarketPulse uses `cm_get_live_gainers` and `cm_get_live_losers` (or `get_top_movers` for EOD) instead.
- **Data Rights & Attribution:**
  - NSE restricts this MCP service strictly to **informational, educational, and research purposes** — not commercial products, redistribution, AI model training, or automated trading advice.

---

## 2. Finnhub (`finnhub`)

- **Documentation:** https://finnhub.io/docs/api
- **Free Tier Quota:** **60 API calls/minute**, **30 API calls/second** burst cap (HTTP `429` when exceeded).
- **Available on Free Tier:**
  - `GET /quote` (US stocks, forex, crypto quotes)
  - `GET /stock/profile2` (company metadata)
  - `GET /news?category=general` (general financial news)
  - `GET /company-news` (up to ~1 year of US company news)
  - `GET /stock/symbol?exchange=US` (symbol directory)
- **Restricted / Unavailable on Free Tier:**
  - `GET /stock/candle` (historical stock OHLCV candles) requires a paid plan. MarketPulse does **not** depend on Finnhub stock candles for Phase 1.
  - International exchange real-time data requires Enterprise access.
- **Data Rights:** Personal, non-commercial use only on the free tier.

---

## 3. Alpha Vantage (`alpha_vantage`)

- **Documentation:** https://www.alphavantage.co/documentation/
- **Free Tier Quota:** Strictly **25 requests/day** and **5 requests/minute**, shared across all functions.
- **Functions Used in Phase 1:**
  - `GOLD_SILVER_SPOT` (`symbol=GOLD`, `SILVER`)
  - `WTI`, `BRENT` (`interval=daily`)
  - `CURRENCY_EXCHANGE_RATE` (`USD/INR`, `EUR/USD`)
- **Engineering Controls:**
  - Aggressive Redis caching (30–60 minute TTLs for spot/forex, daily for oil series) so normal dashboard usage stays well below 25 calls/day.
  - JSON `"Information"` and `"Note"` payloads are treated as rate-limit events (`ProviderRateLimitError`) and logged without overwriting valid cached quotes.

---

## 4. GDELT DOC 2.0 API (`gdelt`)

- **Endpoint:** `https://api.gdeltproject.org/api/v2/doc/doc`
- **Authentication:** None required.
- **Quota & Pacing:** GDELT enforces IP-based throttling (`HTTP 429 Too Many Requests` when burst requests occur within a few seconds). MarketPulse enforces a **5.5-second minimum spacing** between requests, uses exponential backoff, caches results, and deduplicates articles by unique `url`.

---

## 5. European Central Bank SDMX API (`ecb`)

- **Base URL:** `https://data-api.ecb.europa.eu/service/data`
- **Authentication:** None required.
- **Coverage Used:**
  - `EXR/D.USD+INR+GBP+JPY.EUR.SP00.A` (daily EUR reference rates, published ~16:00 CET on TARGET business days; used to derive `EUR/USD`, `USD/INR`, `GBP/USD`, `USD/JPY` without consuming Alpha Vantage's 25/day quota).
  - `ICP/M.U2.N.000000.4.ANR` (Euro area HICP annual inflation rate).
- **Resilience:** When ECB experiences transient network timeouts, MarketPulse falls back to Alpha Vantage `CURRENCY_EXCHANGE_RATE` (within daily quota guard).

---

## 6. Tej-Bazaar (`tej_bazaar`) — Official NSE & BSE Bhavcopy Parquet

- **Repository & Dataset:** https://github.com/tejhq/tej-bazaar and https://huggingface.co/datasets/tejhq/indian-markets
- **Authentication:** None required (MIT pipeline code; exchange-published Bhavcopy data).
- **Coverage Used:** Official BSE (`A`, `B`) and NSE (`EQ`, `BE`) daily EOD OHLCV Parquet datasets (`bse/year=YYYY/bse_YYYY.parquet`), queried via DuckDB and cached locally for 24h.
- **Limitation:** The public HuggingFace Parquet snapshot runs up to the end of the month before last (trailing ~1 month behind current trading dates). MarketPulse supplements recent BSE trading days via `yfinance` (`*.BO`, `^BSESN`).

---

## 7. Yahoo Finance (`yfinance`)

- **Repository:** https://github.com/ranaroussi/yfinance
- **Authentication:** None required.
- **Coverage Used:** Daily historical OHLCV and delayed (~15m) snapshots for US equities (`AAPL`, `MSFT`, `NVDA`, `AMZN`, `GOOGL`, `TSLA`, `META`), US/BSE indices (`^IXIC`, `^GSPC`, `^BSESN`), commodities (`GC=F`, `SI=F`, `CL=F`, `BZ=F`), and BSE recent equity bars (`*.BO`).
- **Disclaimer & Rate Limits:** Unofficial wrapper intended strictly for personal research and educational purposes, not commercial redistribution. Throttled locally (`0.5s` minimum spacing) and persisted in PostgreSQL to avoid HTTP `429` blocks.

---

## 8. BSE (Bombay Stock Exchange) — Phase 1 Coverage Note

- **Status:** Partial EOD & delayed index/equity coverage added via `tej_bazaar` (official BSE Bhavcopy Parquet) and `yfinance` (`^BSESN`, `*.BO` delayed ~15m). Full real-time BSE feed remains deferred to Phase 2.
