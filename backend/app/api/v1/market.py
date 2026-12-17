"""Market overview, indices, movers, commodities, and forex endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.api import InstrumentSummary, MarketOverviewResponse, MoversResponse
from app.services import market_service
from app.services.ingestion_service import run_full_refresh

router = APIRouter(tags=["market"])


@router.get("/market/overview", response_model=MarketOverviewResponse)
def get_market_overview(db: Session = Depends(get_db)) -> MarketOverviewResponse:
    """Return consolidated global market dashboard data."""
    return market_service.get_market_overview(db)


@router.get("/market/indices", response_model=list[InstrumentSummary])
def get_market_indices(db: Session = Depends(get_db)) -> list[InstrumentSummary]:
    """Return tracked market indices with latest quote and freshness status."""
    return market_service.list_instruments(db, asset_type="index", limit=50)


@router.get("/market/movers", response_model=MoversResponse)
def get_market_movers(
    limit: int = Query(default=15, ge=1, le=50),
    db: Session = Depends(get_db),
) -> MoversResponse:
    """Return top market gainers and losers."""
    return market_service.get_movers(db, limit=limit)


@router.get("/commodities", response_model=list[InstrumentSummary])
def get_commodities(db: Session = Depends(get_db)) -> list[InstrumentSummary]:
    """Return tracked commodities (Gold, Silver, WTI, Brent)."""
    return market_service.list_instruments(db, asset_type="commodity", limit=20)


@router.get("/forex", response_model=list[InstrumentSummary])
def get_forex(db: Session = Depends(get_db)) -> list[InstrumentSummary]:
    """Return tracked foreign exchange pairs."""
    return market_service.list_instruments(db, asset_type="forex", limit=20)


@router.post("/market/refresh")
async def trigger_market_refresh() -> dict[str, int]:
    """Trigger an on-demand data ingestion cycle across configured providers."""
    return await run_full_refresh()
