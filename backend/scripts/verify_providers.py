"""Independent live smoke-test runner for Phase 1 external data providers.

Run from backend/:
    .venv/Scripts/python.exe -m scripts.verify_providers
"""

from __future__ import annotations

import asyncio
import json

from app.providers import (
    AlphaVantageProvider,
    EcbProvider,
    FinnhubProvider,
    GdeltProvider,
    NseMcpProvider,
    ProviderError,
)


async def main() -> None:
    print("=== MarketPulse Phase 1 Provider Verification ===\n")

    # 1. NSE MCP
    nse = NseMcpProvider()
    print(f"[NSE MCP] configured={nse.is_configured()} | {nse.quota_note()}")
    try:
        idx = await nse.get_live_indices(name_filter="NIFTY 50")
        quote = await nse.get_stock_quote("RELIANCE")
        hist = await nse.get_stock_history("RELIANCE", months=1)
        gainers = await nse.get_movers("gain", limit=3)
        print(
            f"  OK: indices={len(idx)}, RELIANCE={quote.price} INR (delayed={quote.is_delayed}), "
            f"history_bars={len(hist)}, top_gainer={gainers[0].symbol if gainers else 'none'}"
        )
    except ProviderError as exc:
        print(f"  FAILED: {exc}")

    # 2. Finnhub
    finnhub = FinnhubProvider()
    print(f"\n[Finnhub] configured={finnhub.is_configured()} | {finnhub.quota_note()}")
    if finnhub.is_configured():
        try:
            q = await finnhub.get_quote("AAPL")
            news = await finnhub.get_market_news(limit=3)
            print(f"  OK: AAPL={q.price} USD, general_news={len(news)}")
        except ProviderError as exc:
            print(f"  FAILED: {exc}")
    else:
        print("  SKIPPED: Set FINNHUB_API_KEY in .env to verify live US quotes & news.")

    # 3. Alpha Vantage
    av = AlphaVantageProvider()
    print(f"\n[Alpha Vantage] configured={av.is_configured()} | {av.quota_note()}")
    if av.is_configured():
        try:
            fx = await av.get_forex_rate("USD", "INR")
            gold = await av.get_precious_metal_spot("GOLD")
            print(f"  OK: USD/INR={fx.price}, GOLD={gold.price} USD")
        except ProviderError as exc:
            print(f"  FAILED: {exc}")
    else:
        print("  SKIPPED: Set ALPHA_VANTAGE_API_KEY in .env to verify commodities & forex.")

    # 4. GDELT
    gdelt = GdeltProvider()
    print(f"\n[GDELT] configured={gdelt.is_configured()} | {gdelt.quota_note()}")
    try:
        articles = await gdelt.fetch_articles("stock market", category="global", max_records=3)
        print(
            f"  OK: articles={len(articles)}, sample={json.dumps(articles[0].model_dump(mode='json'))[:180] if articles else 'empty'}"
        )
    except ProviderError as exc:
        print(f"  FAILED: {exc}")


    # 5. ECB
    ecb = EcbProvider()
    print(f"\n[ECB] configured={ecb.is_configured()} | {ecb.quota_note()}")
    try:
        fx_quotes = await ecb.get_forex_rates()
        print("  OK:", ", ".join(f"{q.symbol}={q.price}" for q in fx_quotes))
    except ProviderError as exc:
        print(f"  FAILED: {exc}")


if __name__ == "__main__":
    asyncio.run(main())
