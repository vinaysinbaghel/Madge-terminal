"""Instrument search, detail, latest quote, historical OHLCV, and technical indicators."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.api import (
    HistoricalResponse,
    IndicatorsResponse,
    InstrumentDetail,
    InstrumentSummary,
    QuoteOut,
)
from app.services import indicator_service, market_service

router = APIRouter(prefix="/instruments", tags=["instruments"])


@router.get("", response_model=list[InstrumentSummary])
def search_instruments(
    q: Optional[str] = Query(default=None, description="Search symbol or company name"),
    asset_type: Optional[str] = Query(default=None, description="equity, index, commodity, forex"),
    exchange: Optional[str] = Query(default=None, description="NSE, BSE, NASDAQ, COMMODITIES, FOREX"),
    has_history: bool = Query(default=False, description="Only return instruments with stored OHLCV data"),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[InstrumentSummary]:
    """Search and filter tracked instruments."""
    return market_service.list_instruments(
        db,
        q=q,
        asset_type=asset_type,
        exchange=exchange,
        has_history=has_history,
        limit=limit,
    )


@router.get("/{instrument_id}", response_model=InstrumentDetail)
def get_instrument(instrument_id: int, db: Session = Depends(get_db)) -> InstrumentDetail:
    """Return full details for a single instrument."""
    detail = market_service.get_instrument_detail(db, instrument_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Instrument not found")
    return detail


@router.get("/{instrument_id}/quote", response_model=QuoteOut)
def get_instrument_quote(instrument_id: int, db: Session = Depends(get_db)) -> QuoteOut:
    """Return latest stored quote for an instrument, or 404 if unavailable."""
    quote = market_service.get_instrument_quote(db, instrument_id)
    if quote is None:
        raise HTTPException(status_code=404, detail="No quote available for instrument")
    return quote


@router.get("/{instrument_id}/history", response_model=HistoricalResponse)
def get_instrument_history(
    instrument_id: int,
    limit: int = Query(default=180, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> HistoricalResponse:
    """Return historical OHLCV bars for charting."""
    hist = market_service.get_instrument_history(db, instrument_id, limit=limit)
    if hist is None:
        raise HTTPException(status_code=404, detail="Instrument not found")
    return hist


@router.get("/{instrument_id}/indicators", response_model=IndicatorsResponse)
def get_instrument_indicators(
    instrument_id: int,
    limit: int = Query(default=180, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> IndicatorsResponse:
    """Compute SMA, EMA, RSI, and MACD from locally stored historical OHLCV data."""
    hist = market_service.get_instrument_history(db, instrument_id, limit=limit)
    if hist is None:
        raise HTTPException(status_code=404, detail="Instrument not found")
    bars = [
        {"timestamp": b.timestamp, "close": b.close}
        for b in hist.bars
    ]
    computed = indicator_service.compute_indicators(bars)
    return IndicatorsResponse(
        instrument_id=hist.instrument_id,
        symbol=hist.symbol,
        count=computed["count"],
        latest=computed["latest"],
        series=computed["series"],
    )
