"""API request/response Pydantic schemas for MarketPulse REST endpoints."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class QuoteOut(BaseModel):
    price: float
    change: Optional[float] = None
    change_percent: Optional[float] = None
    open_price: Optional[float] = None
    high_price: Optional[float] = None
    low_price: Optional[float] = None
    previous_close: Optional[float] = None
    volume: Optional[int] = None
    source: str
    is_delayed: bool
    delay_minutes: Optional[int] = None
    timestamp: datetime
    ingested_at: datetime
    is_stale: bool
    data_status: str  # live | delayed | stale


class InstrumentSummary(BaseModel):
    id: int
    symbol: str
    name: str
    asset_type: str
    exchange: str
    country: str
    currency: str
    latest_quote: Optional[QuoteOut] = None
    data_status: str  # live | delayed | stale | unavailable


class InstrumentDetail(InstrumentSummary):
    timezone: str
    historical_count: int


class OHLCVBarOut(BaseModel):
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: Optional[int] = None
    source: str


class HistoricalResponse(BaseModel):
    instrument_id: int
    symbol: str
    exchange: str
    currency: str
    count: int
    bars: list[OHLCVBarOut]


class IndicatorLatestOut(BaseModel):
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    ema_12: Optional[float] = None
    ema_26: Optional[float] = None
    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_histogram: Optional[float] = None


class IndicatorPointOut(IndicatorLatestOut):
    timestamp: str
    close: float


class IndicatorsResponse(BaseModel):
    instrument_id: int
    symbol: str
    count: int
    latest: IndicatorLatestOut
    series: list[IndicatorPointOut]


class MoverOut(BaseModel):
    symbol: str
    name: Optional[str] = None
    exchange: str
    price: float
    change: Optional[float] = None
    change_percent: float
    volume: Optional[int] = None
    direction: str
    source: str
    timestamp: datetime


class MoversResponse(BaseModel):
    exchange: str
    updated_at: Optional[datetime] = None
    gainers: list[MoverOut]
    losers: list[MoverOut]


class MarketStatusOut(BaseModel):
    exchange: str
    timezone: str
    status: str  # open | closed
    local_time: str


class MarketOverviewResponse(BaseModel):
    generated_at: datetime
    market_status: list[MarketStatusOut]
    indices: list[InstrumentSummary]
    india_equities: list[InstrumentSummary]
    us_equities: list[InstrumentSummary]
    commodities: list[InstrumentSummary]
    forex: list[InstrumentSummary]
    movers: MoversResponse
    macro: Optional[dict] = None


class NewsArticleOut(BaseModel):
    id: int
    title: str
    source: str
    provider: str
    url: str
    summary: Optional[str] = None
    category: str
    language: Optional[str] = None
    published_at: datetime
    ingested_at: datetime
    related_symbols: list[str] = Field(default_factory=list)


class NewsListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[NewsArticleOut]


class UserRegister(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class WatchlistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class WatchlistItemCreate(BaseModel):
    instrument_id: int


class WatchlistOut(BaseModel):
    id: int
    name: str
    created_at: datetime
    items: list[InstrumentSummary]
