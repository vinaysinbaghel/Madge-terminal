"""Finnhub provider connector for US equity quotes and financial news."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Optional

from app.core.config import get_settings
from app.providers.base import BaseProvider, ProviderError, ProviderNotConfiguredError
from app.schemas.market import NormalizedNewsItem, NormalizedQuote


class FinnhubProvider(BaseProvider):
    """Connector for Finnhub REST API v1 (Free Tier: 60 req/min, non-commercial)."""

    name = "finnhub"
    base_url = "https://finnhub.io/api/v1"

    def __init__(self) -> None:
        super().__init__()
        self.api_key = get_settings().finnhub_api_key.strip()

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def quota_note(self) -> str:
        return (
            "Free tier: 60 calls/minute (30 calls/sec burst). US quotes and news included; "
            "stock candles excluded (premium). Personal/non-commercial use only."
        )

    def _require_key(self) -> None:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                self.name, "FINNHUB_API_KEY is not configured in environment"
            )

    async def get_quote(self, symbol: str) -> NormalizedQuote:
        """Fetch US equity quote via GET /quote?symbol=SYMBOL."""
        self._require_key()
        sym = symbol.upper()
        resp = await self._request_with_backoff(
            "GET",
            f"{self.base_url}/quote",
            params={"symbol": sym, "token": self.api_key},
            endpoint_label="/quote",
        )
        data = resp.json()
        current = data.get("c")
        ts_epoch = data.get("t") or 0
        if not current or current == 0 or ts_epoch == 0:
            raise ProviderError(self.name, f"Finnhub returned empty quote for {sym}")

        return NormalizedQuote(
            symbol=sym,
            exchange="NASDAQ",
            asset_type="equity",
            currency="USD",
            price=Decimal(str(current)),
            change=Decimal(str(data["d"])) if data.get("d") is not None else None,
            change_percent=Decimal(str(data["dp"])) if data.get("dp") is not None else None,
            open_price=Decimal(str(data["o"])) if data.get("o") is not None else None,
            high_price=Decimal(str(data["h"])) if data.get("h") is not None else None,
            low_price=Decimal(str(data["l"])) if data.get("l") is not None else None,
            previous_close=Decimal(str(data["pc"])) if data.get("pc") is not None else None,
            volume=None,
            source=self.name,
            is_delayed=False,
            delay_minutes=0,
            timestamp=datetime.fromtimestamp(int(ts_epoch), tz=timezone.utc),
        )

    async def get_company_profile(self, symbol: str) -> dict[str, Any]:
        """Fetch company metadata via GET /stock/profile2?symbol=SYMBOL."""
        self._require_key()
        resp = await self._request_with_backoff(
            "GET",
            f"{self.base_url}/stock/profile2",
            params={"symbol": symbol.upper(), "token": self.api_key},
            endpoint_label="/stock/profile2",
        )
        return resp.json()

    async def get_market_news(self, category: str = "general", limit: int = 30) -> list[NormalizedNewsItem]:
        """Fetch general market news via GET /news?category=general."""
        self._require_key()
        resp = await self._request_with_backoff(
            "GET",
            f"{self.base_url}/news",
            params={"category": category, "token": self.api_key},
            endpoint_label="/news",
        )
        items = resp.json()
        if not isinstance(items, list):
            raise ProviderError(self.name, "Unexpected response shape from Finnhub /news")

        normalized: list[NormalizedNewsItem] = []
        for row in items[:limit]:
            url = (row.get("url") or "").strip()
            headline = (row.get("headline") or "").strip()
            if not url or not headline:
                continue
            related = [s.strip().upper() for s in (row.get("related") or "").split(",") if s.strip()]
            normalized.append(
                NormalizedNewsItem(
                    title=headline[:500],
                    url=url[:1024],
                    source=(row.get("source") or "Finnhub")[:160],
                    provider=self.name,
                    summary=row.get("summary") or None,
                    category="us",
                    language="English",
                    related_symbols=related,
                    published_at=datetime.fromtimestamp(int(row["datetime"]), tz=timezone.utc),
                )
            )
        return normalized

    async def get_company_news(
        self,
        symbol: str,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
        limit: int = 20,
    ) -> list[NormalizedNewsItem]:
        """Fetch company-specific news via GET /company-news."""
        self._require_key()
        end = to_date or datetime.now(timezone.utc).date()
        start = from_date or (end - timedelta(days=7))
        sym = symbol.upper()
        resp = await self._request_with_backoff(
            "GET",
            f"{self.base_url}/company-news",
            params={
                "symbol": sym,
                "from": start.strftime("%Y-%m-%d"),
                "to": end.strftime("%Y-%m-%d"),
                "token": self.api_key,
            },
            endpoint_label="/company-news",
        )
        items = resp.json()
        if not isinstance(items, list):
            raise ProviderError(self.name, "Unexpected response shape from Finnhub /company-news")

        normalized: list[NormalizedNewsItem] = []
        for row in items[:limit]:
            url = (row.get("url") or "").strip()
            headline = (row.get("headline") or "").strip()
            if not url or not headline:
                continue
            normalized.append(
                NormalizedNewsItem(
                    title=headline[:500],
                    url=url[:1024],
                    source=(row.get("source") or "Finnhub")[:160],
                    provider=self.name,
                    summary=row.get("summary") or None,
                    category="us",
                    language="English",
                    related_symbols=[sym],
                    published_at=datetime.fromtimestamp(int(row["datetime"]), tz=timezone.utc),
                )
            )
        return normalized
