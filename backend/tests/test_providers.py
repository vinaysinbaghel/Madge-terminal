"""Unit tests for normalized schemas, provider parsing, and FastAPI health endpoint."""

from datetime import timezone
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.providers.alpha_vantage import AlphaVantageProvider
from app.providers.base import ProviderNotConfiguredError, ProviderRateLimitError
from app.providers.finnhub import FinnhubProvider
from app.providers.gdelt import GdeltProvider
from app.providers.nse_mcp import NseMcpProvider


class FakeResponse:
    def __init__(self, payload, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code
        self.headers = {}
        self.text = str(payload)

    def json(self):
        return self._payload


def test_health_endpoint_responds():
    client = TestClient(app)
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["app"] == "MarketPulse"
    assert body["status"] in ("ok", "degraded")
    assert len(body["providers"]) == 7


@pytest.mark.asyncio
async def test_nse_mcp_quote_normalization():
    provider = NseMcpProvider()
    mock_payload = {
        "updatedAt": "2026-12-14T16:22:26.982504Z",
        "stock": {
            "symbol": "RELIANCE",
            "openPrice": 1285.5,
            "highPrice": 1294.1,
            "lowPrice": 1276.8,
            "preClosePrice": 1284.7,
            "lastTradedPrice": 1283.7,
            "change": -1.0,
            "perChange": -0.08,
            "volume": 8438357,
            "latestTimestamp": "2026-12-14 16:00:27",
        },
    }
    with patch.object(provider, "_call_tool", new=AsyncMock(return_value=mock_payload)):
        quote = await provider.get_stock_quote("RELIANCE")

    assert quote.symbol == "RELIANCE"
    assert quote.exchange == "NSE"
    assert quote.currency == "INR"
    assert quote.price == Decimal("1283.7")
    assert quote.is_delayed is True
    assert quote.timestamp.tzinfo == timezone.utc


@pytest.mark.asyncio
async def test_finnhub_requires_api_key():
    provider = FinnhubProvider()
    provider.api_key = ""
    with pytest.raises(ProviderNotConfiguredError):
        await provider.get_quote("AAPL")


@pytest.mark.asyncio
async def test_finnhub_quote_normalization():
    provider = FinnhubProvider()
    provider.api_key = "test-key"
    mock_resp = FakeResponse(
        {"c": 230.5, "d": 1.25, "dp": 0.545, "h": 231.0, "l": 228.5, "o": 229.0, "pc": 229.25, "t": 1734190000}
    )
    with patch.object(provider, "_request_with_backoff", new=AsyncMock(return_value=mock_resp)):
        quote = await provider.get_quote("AAPL")

    assert quote.symbol == "AAPL"
    assert quote.exchange == "NASDAQ"
    assert quote.currency == "USD"
    assert quote.price == Decimal("230.5")
    assert quote.is_delayed is False


@pytest.mark.asyncio
async def test_alpha_vantage_rate_limit_detection():
    provider = AlphaVantageProvider()
    provider.api_key = "test-key"
    mock_resp = FakeResponse({"Information": "Standard API rate limit is 25 requests per day."})
    with patch.object(provider, "_request_with_backoff", new=AsyncMock(return_value=mock_resp)):
        with pytest.raises(ProviderRateLimitError):
            await provider.get_forex_rate("USD", "INR")


@pytest.mark.asyncio
async def test_gdelt_article_deduplication():
    provider = GdeltProvider()
    mock_resp = FakeResponse(
        {
            "articles": [
                {
                    "url": "https://example.com/a",
                    "title": "Markets rise",
                    "domain": "example.com",
                    "seendate": "20261214T120000Z",
                    "language": "English",
                },
                {
                    "url": "https://example.com/a",
                    "title": "Markets rise duplicate",
                    "domain": "example.com",
                    "seendate": "20261214T120000Z",
                },
            ]
        }
    )
    mock_resp.text = '{"articles": []}'
    # Bypass non-JSON check by setting text starting with '{'
    with patch.object(provider, "_request_with_backoff", new=AsyncMock(return_value=mock_resp)):
        articles = await provider.fetch_articles("markets", category="global")

    assert len(articles) == 1
    assert articles[0].url == "https://example.com/a"
    assert articles[0].provider == "gdelt"
