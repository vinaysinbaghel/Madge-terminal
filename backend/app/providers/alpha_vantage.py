"""Alpha Vantage provider connector for precious metals, crude oil, and forex."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from app.core.config import get_settings
from app.providers.base import (
    BaseProvider,
    ProviderError,
    ProviderNotConfiguredError,
    ProviderRateLimitError,
)
from app.schemas.market import NormalizedOHLCV, NormalizedQuote


class AlphaVantageProvider(BaseProvider):
    """Connector for Alpha Vantage REST API (Free tier: 25 req/day, 5 req/min)."""

    name = "alpha_vantage"
    base_url = "https://www.alphavantage.co/query"

    def __init__(self) -> None:
        super().__init__()
        self.api_key = get_settings().alpha_vantage_api_key.strip()

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def quota_note(self) -> str:
        return (
            "Free tier: strictly 25 requests/day and 5 requests/minute shared across all "
            "functions. Aggressive caching required."
        )

    def _require_key(self) -> None:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                self.name, "ALPHA_VANTAGE_API_KEY is not configured in environment"
            )

    def _check_error_payload(self, data: dict[str, Any], function: str) -> None:
        if "Information" in data or "Note" in data:
            msg = data.get("Information") or data.get("Note") or "Quota or rate limit reached"
            raise ProviderRateLimitError(self.name, f"{function}: {msg}")
        if "Error Message" in data:
            raise ProviderError(self.name, f"{function}: {data['Error Message']}")

    async def get_precious_metal_spot(self, symbol: str = "GOLD") -> NormalizedQuote:
        """Fetch GOLD or SILVER spot price via GOLD_SILVER_SPOT."""
        self._require_key()
        sym = symbol.upper()
        resp = await self._request_with_backoff(
            "GET",
            self.base_url,
            params={"function": "GOLD_SILVER_SPOT", "symbol": sym, "apikey": self.api_key},
            endpoint_label=f"GOLD_SILVER_SPOT:{sym}",
        )
        data = resp.json()
        self._check_error_payload(data, "GOLD_SILVER_SPOT")

        # Handle documented variations of spot price field names
        price_val = data.get("price") or data.get("spot_price") or data.get("value")
        if price_val is None and isinstance(data.get("data"), list) and data["data"]:
            latest = data["data"][0]
            price_val = latest.get("price") or latest.get("value")
            ts_raw = latest.get("date") or latest.get("timestamp")
        else:
            ts_raw = data.get("timestamp") or data.get("last_updated")

        if price_val is None:
            raise ProviderError(self.name, f"Unexpected GOLD_SILVER_SPOT payload for {sym}: {data}")

        ts = datetime.now(timezone.utc)
        if ts_raw:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    ts = datetime.strptime(str(ts_raw), fmt).replace(tzinfo=timezone.utc)
                    break
                except ValueError:
                    continue

        return NormalizedQuote(
            symbol=sym,
            exchange="COMMODITIES",
            asset_type="commodity",
            currency="USD",
            price=Decimal(str(price_val)),
            source=self.name,
            is_delayed=True,
            delay_minutes=30,
            timestamp=ts,
        )

    async def get_commodity_series(self, function: str = "WTI") -> list[NormalizedOHLCV]:
        """Fetch daily commodity series (WTI or BRENT)."""
        self._require_key()
        fn = function.upper()
        resp = await self._request_with_backoff(
            "GET",
            self.base_url,
            params={"function": fn, "interval": "daily", "apikey": self.api_key},
            endpoint_label=f"{fn}:daily",
        )
        data = resp.json()
        self._check_error_payload(data, fn)

        rows = data.get("data", [])
        bars: list[NormalizedOHLCV] = []
        for row in rows[:90]:
            val_str = row.get("value")
            if not val_str or val_str == ".":
                continue
            price = Decimal(str(val_str))
            dt = datetime.strptime(row["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            bars.append(
                NormalizedOHLCV(
                    symbol=fn,
                    exchange="COMMODITIES",
                    open=price,
                    high=price,
                    low=price,
                    close=price,
                    volume=None,
                    source=self.name,
                    timestamp=dt,
                )
            )
        return bars

    async def get_forex_rate(self, from_currency: str, to_currency: str) -> NormalizedQuote:
        """Fetch currency exchange rate via CURRENCY_EXCHANGE_RATE."""
        self._require_key()
        from_c = from_currency.upper()
        to_c = to_currency.upper()
        resp = await self._request_with_backoff(
            "GET",
            self.base_url,
            params={
                "function": "CURRENCY_EXCHANGE_RATE",
                "from_currency": from_c,
                "to_currency": to_c,
                "apikey": self.api_key,
            },
            endpoint_label=f"CURRENCY_EXCHANGE_RATE:{from_c}/{to_c}",
        )
        data = resp.json()
        self._check_error_payload(data, "CURRENCY_EXCHANGE_RATE")

        rate_obj = data.get("Realtime Currency Exchange Rate")
        if not rate_obj or "5. Exchange Rate" not in rate_obj:
            raise ProviderError(
                self.name, f"Missing exchange rate for {from_c}/{to_c}: {data}"
            )

        ts_str = rate_obj.get("6. Last Refreshed", "")
        ts = datetime.now(timezone.utc)
        if ts_str:
            try:
                ts = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            except ValueError:
                pass

        return NormalizedQuote(
            symbol=f"{from_c}/{to_c}",
            exchange="FOREX",
            asset_type="forex",
            currency=to_c,
            price=Decimal(str(rate_obj["5. Exchange Rate"])),
            source=self.name,
            is_delayed=True,
            delay_minutes=30,
            timestamp=ts,
        )
