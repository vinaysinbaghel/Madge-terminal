"""Core market ORM models: exchanges, instruments, quotes, historical OHLCV, and events."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utc_now() -> datetime:
    """Return current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Exchange(Base):
    """Supported financial exchange or market venue."""

    __tablename__ = "exchanges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    country: Mapped[str] = mapped_column(String(64), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)

    instruments: Mapped[list["Instrument"]] = relationship(
        back_populates="exchange", cascade="all, delete-orphan"
    )


class Instrument(Base):
    """Normalized tradable or tracked financial instrument."""

    __tablename__ = "instruments"
    __table_args__ = (
        UniqueConstraint("symbol", "exchange_id", name="uq_instrument_symbol_exchange"),
        Index("ix_instruments_symbol_asset_type", "symbol", "asset_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    asset_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # equity, index, commodity, forex
    exchange_id: Mapped[int] = mapped_column(
        ForeignKey("exchanges.id", ondelete="RESTRICT"), nullable=False
    )
    currency: Mapped[str] = mapped_column(String(12), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    exchange: Mapped["Exchange"] = relationship(back_populates="instruments")
    quotes: Mapped[list["MarketQuote"]] = relationship(
        back_populates="instrument", cascade="all, delete-orphan"
    )
    historical_prices: Mapped[list["HistoricalPrice"]] = relationship(
        back_populates="instrument", cascade="all, delete-orphan"
    )


class MarketQuote(Base):
    """Point-in-time market quote snapshot with explicit source attribution and timestamps."""

    __tablename__ = "market_quotes"
    __table_args__ = (
        Index("ix_market_quotes_instrument_ts", "instrument_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    price: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    change: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    change_percent: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    open_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    high_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    low_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    previous_close: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    volume: Mapped[Optional[int]] = mapped_column(Numeric(20, 0), nullable=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    is_delayed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    delay_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    instrument: Mapped["Instrument"] = relationship(back_populates="quotes")


class HistoricalPrice(Base):
    """Historical OHLCV bar, kept strictly separate from live quote snapshots."""

    __tablename__ = "historical_prices"
    __table_args__ = (
        UniqueConstraint("instrument_id", "timestamp", name="uq_historical_instrument_ts"),
        Index("ix_historical_prices_instrument_ts", "instrument_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[int] = mapped_column(
        ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
    )
    open: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    high: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    low: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    close: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    volume: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 0), nullable=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )

    instrument: Mapped["Instrument"] = relationship(back_populates="historical_prices")


class MarketEvent(Base):
    """Corporate actions, economic calendar events, and exchange milestones."""

    __tablename__ = "market_events"
    __table_args__ = (Index("ix_market_events_date", "event_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("instruments.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    event_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
