"""Tests for technical indicators (SMA, EMA, RSI, MACD), ECB parsing, and API endpoints."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.providers.ecb import EcbProvider
from app.services.indicator_service import compute_indicators


def test_indicators_match_reference_values():
    """Validate SMA(20), EMA(12), RSI(14), and MACD on deterministic rising series."""
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    # 60 trading days with strictly rising closes: 100, 101, ..., 159
    rows = [
        {"timestamp": start + timedelta(days=i), "close": 100.0 + i}
        for i in range(60)
    ]
    res = compute_indicators(rows)
    assert res["count"] == 60
    latest = res["latest"]

    # Last 20 values are 140..159 -> mean = (140 + 159)/2 = 149.5
    assert latest["sma_20"] == pytest.approx(149.5, abs=1e-4)
    # Last 50 values are 110..159 -> mean = (110 + 159)/2 = 134.5
    assert latest["sma_50"] == pytest.approx(134.5, abs=1e-4)
    # Strictly rising series has zero losses -> RSI(14) = 100.0
    assert latest["rsi_14"] == pytest.approx(100.0, abs=1e-4)
    # Fast EMA > Slow EMA on linear uptrend -> MACD > 0
    assert latest["ema_12"] > latest["ema_26"]
    assert latest["macd"] > 0


def test_indicators_empty_input():
    res = compute_indicators([])
    assert res["count"] == 0
    assert res["latest"]["rsi_14"] is None
    assert res["series"] == []


@pytest.mark.asyncio
async def test_ecb_forex_csv_normalization():
    sample_csv = (
        "KEY,FREQ,CURRENCY,CURRENCY_DENOM,TIME_PERIOD,OBS_VALUE\n"
        "EXR.D.USD.EUR.SP00.A,D,USD,EUR,2026-12-15,1.0500\n"
        "EXR.D.USD.EUR.SP00.A,D,USD,EUR,2026-12-16,1.0600\n"
        "EXR.D.INR.EUR.SP00.A,D,INR,EUR,2026-12-15,94.5000\n"
        "EXR.D.INR.EUR.SP00.A,D,INR,EUR,2026-12-16,95.4000\n"
    )

    class FakeResp:
        text = sample_csv

    prov = EcbProvider()
    with patch.object(prov, "_request_with_backoff", new=AsyncMock(return_value=FakeResp())):
        quotes = await prov.get_forex_rates()

    by_sym = {q.symbol: q for q in quotes}
    assert "EUR/USD" in by_sym
    assert "USD/INR" in by_sym
    assert by_sym["EUR/USD"].price == Decimal("1.0600")
    assert by_sym["USD/INR"].price == Decimal("90.0000")


def test_market_overview_and_instruments_api():
    with TestClient(app) as client:
        ov = client.get("/api/v1/market/overview")
        assert ov.status_code == 200
        body = ov.json()
        assert "market_status" in body
        assert "indices" in body
        assert "commodities" in body
        assert "forex" in body

        insts = client.get("/api/v1/instruments?q=RELIANCE")
        assert insts.status_code == 200
        assert any(i["symbol"] == "RELIANCE" for i in insts.json())

        with_hist = client.get("/api/v1/instruments?has_history=true&limit=100")
        assert with_hist.status_code == 200
        hist_syms = {i["symbol"] for i in with_hist.json()}
        assert "INDIA VIX" not in hist_syms
        assert "EUR/USD" not in hist_syms
