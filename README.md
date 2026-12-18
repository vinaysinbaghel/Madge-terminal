# Madge Terminal(Phase 1)

Unified global financial market intelligence terminal consolidating NSE equities/indices, US stocks, commodities (Gold, Silver, WTI, Brent), forex (`USD/INR`, `EUR/USD`), and financial news.

> **Disclaimer:** Educational and informational final-year project. External free-tier feeds (including NSE MCP, delayed 1–3 minutes) are not licensed for commercial redistribution or investment advice.

## Current Progress (Tasks 1–3 Foundation)

- FastAPI backend scaffold with `/api/v1/health` and CORS
- React + Vite + TypeScript + Tailwind frontend scaffold
- Docker Compose configuration for PostgreSQL 16, Redis 7, backend, and frontend
- Full 11-table PostgreSQL schema + Alembic migration (`0001_initial_schema`) + master instrument seed
- Verified P0 provider connectors:
  - `nse_mcp` (official NSE `cm-market` + `nse-bhavcopy` MCP endpoints)
  - `finnhub` (US equity quotes & news)
  - `alpha_vantage` (Gold/Silver spot, WTI/Brent, Forex)
  - `gdelt` (Global/India/US/Commodity news with pacing & deduplication)

## Local Setup

1. Copy `.env.example` to `.env` and add your free API keys (`FINNHUB_API_KEY`, `ALPHA_VANTAGE_API_KEY`).
2. Start Docker Desktop, then launch PostgreSQL and Redis:
   ```powershell
   docker compose up -d postgres redis
   ```
3. Run database migrations from `backend/`:
   ```powershell
   cd backend
   .venv\Scripts\python.exe -m alembic upgrade head
   ```
4. Verify providers independently:
   ```powershell
   .venv\Scripts\python.exe -m scripts.verify_providers
   ```
5. Start backend & frontend locally:
   ```powershell
   # Terminal 1 (backend/)
   .venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

   # Terminal 2 (frontend/)
   npm run dev
   ```
