"""Yahoo Finance (yfinance) provider connector for historical OHLCV and global quotes."""

from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
import time
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

import certifi

from app.providers.base import BaseProvider, ProviderCallMeta, ProviderError
from app.schemas.market import NormalizedOHLCV, NormalizedQuote


def _ensure_ascii_ca_bundle() -> None:
    """Copy certifi CA bundle to an ASCII temp path so libcurl/curl_cffi works on non-ASCII Windows paths."""
    src = certifi.where()
    dst = os.path.join(tempfile.gettempdir(), "marketpulse_cacert.pem")
    if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
        shutil.copy2(src, dst)
    os.environ["CURL_CA_BUNDLE"] = dst
    os.environ["SSL_CERT_FILE"] = dst


class YFinanceProvider(BaseProvider):
    """Connector wrapping ranaroussi/yfinance for US/Global/BSE OHLCV & commodity history.

    Intended strictly for personal research and educational purposes.
    """

    name = "yfinance"
    _last_call_monotonic: float = 0.0
    _min_spacing_seconds: float = 0.5

    def is_configured(self) -> bool:
        return True

    def quota_note(self) -> str:
        return (
            "Unofficial Yahoo Finance wrapper (no key; educational/personal research only). "
            "Throttled locally (~0.5s spacing) and cached in PostgreSQL to avoid 429 blocks."
        )

    async def _throttle(self) -> None:
        now = time.monotonic()
        elapsed = now - YFinanceProvider._last_call_monotonic
        if YFinanceProvider._last_call_monotonic > 0 and elapsed < self._min_spacing_seconds:
            await asyncio.sleep(self._min_spacing_seconds - elapsed)
        YFinanceProvider._last_call_monotonic = time.monotonic()

    async def get_history(
        self,
        yf_symbol: str,
        *,
        symbol: str,
        exchange: str,
        period: str = "6mo",
    ) -> list[NormalizedOHLCV]:
        """Fetch daily historical OHLCV bars via yfinance."""
        await self._throttle()
        started = time.perf_counter()

        def _fetch_sync():
            _ensure_ascii_ca_bundle()
            import yfinance as yf

            return yf.Ticker(yf_symbol).history(period=period, interval="1d", auto_adjust=False)

        try:
            df = await asyncio.to_thread(_fetch_sync)
            elapsed = round(time.perf_counter() - started, 4)
            if df is None or df.empty:
                self.last_telemetry = ProviderCallMeta(
                    provider=self.name,
                    endpoint=f"history:{yf_symbol}",
                    status="error",
                    response_time=elapsed,
                    error=f"Empty history for {yf_symbol}",
                    checked_at=datetime.now(timezone.utc),
                )
                raise ProviderError(self.name, f"yfinance returned empty history for {yf_symbol}")

            bars: list[NormalizedOHLCV] = []
            for idx, row in df.iterrows():
                o, h, l, c = row.get("Open"), row.get("High"), row.get("Low"), row.get("Close")
                if any(v is None or v != v or float(v) <= 0 for v in (o, h, l, c)):
                    continue
                ts = idx.to_pydatetime() if hasattr(idx, "to_pydatetime") else datetime.now(timezone.utc)
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                else:
                    ts = ts.astimezone(timezone.utc)
                # Normalize daily bar timestamp to midnight UTC to align with historical_prices uniqueness
                day_ts = datetime(ts.year, ts.month, ts.day, tzinfo=timezone.utc)
                vol_val = row.get("Volume")
                vol_int: Optional[int] = (
                    int(vol_val) if vol_val is not None and vol_val == vol_val and vol_val >= 0 else None
                )
                bars.append(
                    NormalizedOHLCV(
                        symbol=symbol.upper(),
                        exchange=exchange.upper(),
                        open=Decimal(str(round(float(o), 6))),
                        high=Decimal(str(round(float(h), 6))),
                        low=Decimal(str(round(float(l), 6))),
                        close=Decimal(str(round(float(c), 6))),
                        volume=vol_int,
                        source=self.name,
                        timestamp=day_ts,
                    )
                )

            self.last_telemetry = ProviderCallMeta(
                provider=self.name,
                endpoint=f"history:{yf_symbol}",
                status="ok",
                response_time=elapsed,
                http_status=200,
                checked_at=datetime.now(timezone.utc),
            )
            return bars
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001
            elapsed = round(time.perf_counter() - started, 4)
            self.last_telemetry = ProviderCallMeta(
                provider=self.name,
                endpoint=f"history:{yf_symbol}",
                status="error",
                response_time=elapsed,
                error=str(exc)[:500],
                checked_at=datetime.now(timezone.utc),
            )
            raise ProviderError(self.name, f"yfinance failed for {yf_symbol}: {exc}") from exc

    async def get_quote_from_history(
        self,
        yf_symbol: str,
        *,
        symbol: str,
        exchange: str,
        asset_type: str,
        currency: str,
    ) -> NormalizedQuote:
        """Derive latest delayed quote from the 5-day yfinance daily bars."""
        bars = await self.get_history(
            yf_symbol, symbol=symbol, exchange=exchange, period="5d"
        )
        if not bars:
            raise ProviderError(self.name, f"No bars available for {yf_symbol}")
        latest = bars[-1]
        prev = bars[-2] if len(bars) >= 2 else None
        chg = (latest.close - prev.close) if prev else None
        pct = (
            ((chg / prev.close) * Decimal("100")).quantize(Decimal("0.0001"))
            if chg is not None and prev and prev.close > 0
            else None
        )
        return NormalizedQuote(
            symbol=symbol.upper(),
            exchange=exchange.upper(),
            asset_type=asset_type,
            currency=currency,
            price=latest.close,
            change=chg,
            change_percent=pct,
            open_price=latest.open,
            high_price=latest.high,
            low_price=latest.low,
            previous_close=prev.close if prev else None,
            volume=latest.volume,
            source=self.name,
            is_delayed=True,
            delay_minutes=15,
            timestamp=latest.timestamp,
        )
