"""Normalized internal data transfer objects across all market and news providers."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class NormalizedQuote(BaseModel):
    """Unified quote snapshot returned by any market data provider."""

    symbol: str
    exchange: str
    asset_type: str  # equity, index, commodity, forex
    currency: str
    price: Decimal
    change: Optional[Decimal] = None
    change_percent: Optional[Decimal] = None
    open_price: Optional[Decimal] = None
    high_price: Optional[Decimal] = None
    low_price: Optional[Decimal] = None
    previous_close: Optional[Decimal] = None
    volume: Optional[int] = None
    source: str
    is_delayed: bool = True
    delay_minutes: Optional[int] = None
    timestamp: datetime


class NormalizedOHLCV(BaseModel):
    """Unified OHLCV bar returned by any historical market provider."""

    symbol: str
    exchange: str
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Optional[int] = None
    source: str
    timestamp: datetime


class NormalizedMover(BaseModel):
    """Unified market gainer/loser entry."""

    symbol: str
    name: Optional[str] = None
    exchange: str
    price: Decimal
    change: Optional[Decimal] = None
    change_percent: Decimal
    volume: Optional[int] = None
    direction: str  # gain | loss
    source: str
    timestamp: datetime


class NormalizedNewsItem(BaseModel):
    """Unified financial news article across news providers."""

    title: str
    url: str
    source: str
    provider: str
    summary: Optional[str] = None
    category: str = "global"
    language: Optional[str] = None
    related_symbols: list[str] = Field(default_factory=list)
    published_at: datetime


class ProviderHealthStatus(BaseModel):
    """Current runtime status for a single external provider."""

    provider: str
    configured: bool
    status: str  # healthy, degraded, unavailable, unconfigured
    last_checked_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    last_error: Optional[str] = None
    quota_note: str
