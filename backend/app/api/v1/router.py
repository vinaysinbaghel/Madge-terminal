"""API v1 router aggregating all Phase 1 endpoints."""

from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.health import router as health_router
from app.api.v1.instruments import router as instruments_router
from app.api.v1.market import router as market_router
from app.api.v1.news import router as news_router
from app.api.v1.watchlists import router as watchlists_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(market_router)
api_router.include_router(instruments_router)
api_router.include_router(news_router)
api_router.include_router(auth_router)
api_router.include_router(watchlists_router)
