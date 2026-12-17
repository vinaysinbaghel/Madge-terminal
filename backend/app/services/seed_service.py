"""Idempotent master data seeding for exchanges and baseline instruments.

Contains ONLY instrument metadata (symbol, name, exchange, currency).
Never seeds hardcoded market prices or fake quotes.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.market import Exchange, Instrument

EXCHANGES_MASTER = [
    {
        "code": "NSE",
        "name": "National Stock Exchange of India",
        "country": "India",
        "timezone": "Asia/Kolkata",
    },
    {
        "code": "BSE",
        "name": "Bombay Stock Exchange",
        "country": "India",
        "timezone": "Asia/Kolkata",
    },
    {
        "code": "NASDAQ",
        "name": "NASDAQ Stock Market",
        "country": "United States",
        "timezone": "America/New_York",
    },
    {
        "code": "COMMODITIES",
        "name": "Global Spot Commodities",
        "country": "Global",
        "timezone": "UTC",
    },
    {
        "code": "FOREX",
        "name": "Global Foreign Exchange",
        "country": "Global",
        "timezone": "UTC",
    },
]

INSTRUMENTS_MASTER = [
    # Indices (NSE, BSE, US)
    ("NIFTY 50", "Nifty 50 Index", "index", "NSE", "INR"),
    ("NIFTY BANK", "Nifty Bank Index", "index", "NSE", "INR"),
    ("NIFTY NEXT 50", "Nifty Next 50 Index", "index", "NSE", "INR"),
    ("NIFTY IT", "Nifty IT Index", "index", "NSE", "INR"),
    ("INDIA VIX", "India VIX Volatility Index", "index", "NSE", "INR"),
    ("SENSEX", "BSE SENSEX Index", "index", "BSE", "INR"),
    ("IXIC", "NASDAQ Composite Index", "index", "NASDAQ", "USD"),
    ("SPX", "S&P 500 Index", "index", "NASDAQ", "USD"),
    # BSE Equities (tej-bazaar + yfinance)
    ("RELIANCE", "Reliance Industries Limited (BSE)", "equity", "BSE", "INR"),
    ("TCS", "Tata Consultancy Services Limited (BSE)", "equity", "BSE", "INR"),
    ("HDFCBANK", "HDFC Bank Limited (BSE)", "equity", "BSE", "INR"),
    ("INFY", "Infosys Limited (BSE)", "equity", "BSE", "INR"),
    ("ICICIBANK", "ICICI Bank Limited (BSE)", "equity", "BSE", "INR"),
    # NSE Equities
    ("RELIANCE", "Reliance Industries Limited", "equity", "NSE", "INR"),
    ("TCS", "Tata Consultancy Services Limited", "equity", "NSE", "INR"),
    ("HDFCBANK", "HDFC Bank Limited", "equity", "NSE", "INR"),
    ("INFY", "Infosys Limited", "equity", "NSE", "INR"),
    ("ICICIBANK", "ICICI Bank Limited", "equity", "NSE", "INR"),
    ("SBIN", "State Bank of India", "equity", "NSE", "INR"),
    ("BHARTIARTL", "Bharti Airtel Limited", "equity", "NSE", "INR"),
    ("ITC", "ITC Limited", "equity", "NSE", "INR"),
    ("LT", "Larsen & Toubro Limited", "equity", "NSE", "INR"),
    ("HINDUNILVR", "Hindustan Unilever Limited", "equity", "NSE", "INR"),
    # US Equities (Finnhub free tier)
    ("AAPL", "Apple Inc.", "equity", "NASDAQ", "USD"),
    ("MSFT", "Microsoft Corporation", "equity", "NASDAQ", "USD"),
    ("NVDA", "NVIDIA Corporation", "equity", "NASDAQ", "USD"),
    ("AMZN", "Amazon.com, Inc.", "equity", "NASDAQ", "USD"),
    ("GOOGL", "Alphabet Inc.", "equity", "NASDAQ", "USD"),
    ("TSLA", "Tesla, Inc.", "equity", "NASDAQ", "USD"),
    ("META", "Meta Platforms, Inc.", "equity", "NASDAQ", "USD"),
    # Commodities (Alpha Vantage)
    ("GOLD", "Gold Spot (USD/oz)", "commodity", "COMMODITIES", "USD"),
    ("SILVER", "Silver Spot (USD/oz)", "commodity", "COMMODITIES", "USD"),
    ("WTI", "WTI Crude Oil", "commodity", "COMMODITIES", "USD"),
    ("BRENT", "Brent Crude Oil", "commodity", "COMMODITIES", "USD"),
    # Forex (ECB + Alpha Vantage)
    ("USD/INR", "US Dollar / Indian Rupee", "forex", "FOREX", "INR"),
    ("EUR/USD", "Euro / US Dollar", "forex", "FOREX", "USD"),
    ("GBP/USD", "British Pound / US Dollar", "forex", "FOREX", "USD"),
    ("USD/JPY", "US Dollar / Japanese Yen", "forex", "FOREX", "JPY"),
]


def seed_master_data(db: Session) -> dict[str, int]:
    """Insert missing exchanges and instruments idempotently."""
    exchanges_created = 0
    instruments_created = 0

    exchange_map: dict[str, Exchange] = {}
    for ex_data in EXCHANGES_MASTER:
        existing = db.scalar(select(Exchange).where(Exchange.code == ex_data["code"]))
        if existing is None:
            existing = Exchange(**ex_data)
            db.add(existing)
            db.flush()
            exchanges_created += 1
        exchange_map[ex_data["code"]] = existing

    for symbol, name, asset_type, exchange_code, currency in INSTRUMENTS_MASTER:
        exchange = exchange_map[exchange_code]
        existing_inst = db.scalar(
            select(Instrument).where(
                Instrument.symbol == symbol,
                Instrument.exchange_id == exchange.id,
            )
        )
        if existing_inst is None:
            db.add(
                Instrument(
                    symbol=symbol,
                    name=name,
                    asset_type=asset_type,
                    exchange_id=exchange.id,
                    currency=currency,
                    is_active=True,
                )
            )
            instruments_created += 1

    db.commit()
    return {
        "exchanges_created": exchanges_created,
        "instruments_created": instruments_created,
    }
