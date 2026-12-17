"""APScheduler background jobs respecting free-tier API quotas."""

from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import get_settings
from app.services.ingestion_service import (
    refresh_forex_and_commodities,
    refresh_global_and_bse_history,
    refresh_news_feeds,
    refresh_nse_historical,
    refresh_nse_market,
    refresh_us_market,
)

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


def start_scheduler() -> None:
    """Start background market data & news jobs if SCHEDULER_ENABLED=true."""
    global _scheduler
    settings = get_settings()
    if not settings.scheduler_enabled:
        logger.info("APScheduler disabled via SCHEDULER_ENABLED=false")
        return
    if _scheduler is not None and _scheduler.running:
        return

    _scheduler = AsyncIOScheduler(timezone="UTC")
    _scheduler.add_job(refresh_nse_market, "interval", seconds=120, id="nse_market", max_instances=1)
    _scheduler.add_job(refresh_us_market, "interval", seconds=120, id="us_market", max_instances=1)
    _scheduler.add_job(
        refresh_forex_and_commodities,
        "interval",
        minutes=45,
        id="forex_commodities",
        max_instances=1,
    )
    _scheduler.add_job(refresh_news_feeds, "interval", minutes=15, id="news_feeds", max_instances=1)
    _scheduler.add_job(
        refresh_nse_historical,
        "interval",
        hours=12,
        id="nse_historical",
        max_instances=1,
    )
    _scheduler.add_job(
        refresh_global_and_bse_history,
        "interval",
        hours=6,
        id="global_bse_historical",
        max_instances=1,
    )
    _scheduler.start()
    logger.info("APScheduler started with 5 Phase 1 ingestion jobs")


def stop_scheduler() -> None:
    """Shut down APScheduler cleanly on application exit."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None
        logger.info("APScheduler stopped")
