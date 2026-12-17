"""Tej-Bazaar (tejhq/indian-markets) provider for official NSE & BSE Bhavcopy Parquet EOD data."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Optional

import duckdb
import httpx

from app.providers.base import BaseProvider, ProviderCallMeta, ProviderError
from app.schemas.market import NormalizedOHLCV

CACHE_DIR = Path(__file__).resolve().parents[2] / ".cache" / "tej_bazaar"
HF_BASE_URL = "https://huggingface.co/datasets/tejhq/indian-markets/resolve/main"


class TejBazaarProvider(BaseProvider):
    """Connector reading tejhq/tej-bazaar official NSE & BSE Bhavcopy Parquet datasets.

    Data is built from official exchange Bhavcopy files and published on HuggingFace.
    Note: The public Parquet dataset trails current trading days by ~1 month (up to end
    of the month before last); MarketPulse pairs it with live/recent providers.
    """

    name = "tej_bazaar"

    def is_configured(self) -> bool:
        return True

    def quota_note(self) -> str:
        return (
            "Free open Parquet dataset (tejhq/indian-markets, no key) built from official "
            "NSE & BSE Bhavcopy. Covers NSE (2010+) and BSE (2024-07+); trails current month."
        )

    async def _ensure_year_parquet(self, exchange: str, year: int) -> Path:
        """Download and cache the yearly raw Bhavcopy Parquet file locally (24h TTL)."""
        ex = exchange.lower()
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        local_path = CACHE_DIR / f"{ex}_{year}.parquet"

        if local_path.exists():
            age_seconds = time.time() - local_path.stat().st_mtime
            if age_seconds < 86400 and local_path.stat().st_size > 1000:
                return local_path

        url = f"{HF_BASE_URL}/{ex}/year={year}/{ex}_{year}.parquet"
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=45.0, follow_redirects=True) as client:
                async with client.stream("GET", url, headers={"User-Agent": "MarketPulse/1.0"}) as resp:
                    if resp.status_code != 200:
                        raise ProviderError(
                            self.name,
                            f"HTTP {resp.status_code} fetching {url}",
                            status_code=resp.status_code,
                        )
                    tmp_path = local_path.with_suffix(".tmp")
                    with open(tmp_path, "wb") as f:
                        async for chunk in resp.aiter_bytes():
                            f.write(chunk)
                    tmp_path.replace(local_path)

            elapsed = round(time.perf_counter() - started, 4)
            self.last_telemetry = ProviderCallMeta(
                provider=self.name,
                endpoint=f"parquet:{ex}_{year}",
                status="ok",
                response_time=elapsed,
                http_status=200,
                checked_at=datetime.now(timezone.utc),
            )
            return local_path
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001
            elapsed = round(time.perf_counter() - started, 4)
            self.last_telemetry = ProviderCallMeta(
                provider=self.name,
                endpoint=f"parquet:{ex}_{year}",
                status="error",
                response_time=elapsed,
                error=str(exc)[:500],
                checked_at=datetime.now(timezone.utc),
            )
            raise ProviderError(self.name, f"Failed downloading {url}: {exc}") from exc

    async def get_equity_history(
        self,
        symbol: str,
        *,
        exchange: str = "BSE",
        year: Optional[int] = None,
        limit: int = 180,
    ) -> list[NormalizedOHLCV]:
        """Query daily OHLCV bars for an NSE or BSE symbol from tej-bazaar Parquet."""
        target_year = year or datetime.now(timezone.utc).year
        parquet_path = await self._ensure_year_parquet(exchange, target_year)
        sym = symbol.upper()
        ex = exchange.upper()

        started = time.perf_counter()

        def _query_sync():
            con = duckdb.connect()
            try:
                rows = con.execute(
                    """
                    SELECT date, open, high, low, close, volume
                    FROM read_parquet(?)
                    WHERE UPPER(symbol) = ?
                      AND series IN ('EQ', 'A', 'B')
                    ORDER BY date DESC
                    LIMIT ?
                    """,
                    [str(parquet_path), sym, limit],
                ).fetchall()
                return list(reversed(rows))
            finally:
                con.close()

        rows = await asyncio.to_thread(_query_sync)
        elapsed = round(time.perf_counter() - started, 4)
        self.last_telemetry = ProviderCallMeta(
            provider=self.name,
            endpoint=f"query:{ex}:{sym}",
            status="ok",
            response_time=elapsed,
            http_status=200,
            checked_at=datetime.now(timezone.utc),
        )

        bars: list[NormalizedOHLCV] = []
        for dt_val, o, h, l, c, vol in rows:
            if any(v is None or float(v) <= 0 for v in (o, h, l, c)):
                continue
            ts = datetime(dt_val.year, dt_val.month, dt_val.day, tzinfo=timezone.utc)
            bars.append(
                NormalizedOHLCV(
                    symbol=sym,
                    exchange=ex,
                    open=Decimal(str(round(float(o), 6))),
                    high=Decimal(str(round(float(h), 6))),
                    low=Decimal(str(round(float(l), 6))),
                    close=Decimal(str(round(float(c), 6))),
                    volume=int(vol) if vol is not None else None,
                    source=self.name,
                    timestamp=ts,
                )
            )
        return bars
