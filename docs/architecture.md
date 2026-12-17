# MarketPulse — Phase 1 Architecture

## Overview

MarketPulse uses a decoupled frontend/backend architecture so external API keys, rate-limit handling, caching, and normalization stay strictly on the server:

```text
[NSE MCP / Finnhub / Alpha Vantage / GDELT]
                  │
                  ▼  (httpx + timeouts + exponential backoff)
      [Provider Connectors (app/providers)]
                  │
                  ▼  (NormalizedQuote / NormalizedOHLCV / NormalizedNewsItem)
     [Validation & Persistence Services]
          │                       │
          ▼                       ▼
   [PostgreSQL 16]           [Redis 7 Cache]
          │                       │
          └───────────┬───────────┘
                      ▼
          [FastAPI REST API (/api/v1)]
                      │
                      ▼
     [React + Vite + TypeScript Terminal]
```

## Directory Layout

- `backend/app/core/`: Settings, SQLAlchemy engine, Redis client, JWT/bcrypt helpers.
- `backend/app/models/`: SQLAlchemy ORM models for all 11 PostgreSQL tables.
- `backend/app/schemas/`: Normalized internal DTOs and API response schemas.
- `backend/app/providers/`: Provider-specific connectors implementing `BaseProvider`.
- `backend/app/services/`: Seed, market, news, indicator, and cache services.
- `backend/migrations/`: Alembic schema migrations.
- `frontend/src/`: React + TypeScript + Tailwind + TradingView Lightweight Charts UI.
