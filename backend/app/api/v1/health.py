"""Health check endpoint reporting DB, Redis, and external provider status."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import check_database_health, get_db
from app.core.redis_client import check_redis_health
from app.models.provider_log import ApiProviderLog
from app.providers import (
    AlphaVantageProvider,
    EcbProvider,
    FinnhubProvider,
    GdeltProvider,
    NseMcpProvider,
    TejBazaarProvider,
    YFinanceProvider,
)
from app.schemas.health import HealthResponse, ServiceHealth
from app.schemas.market import ProviderHealthStatus

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def get_health(db: Session = Depends(get_db)) -> HealthResponse:
    """Report application, database, Redis, and provider health."""
    settings = get_settings()
    db_ok, db_err = check_database_health()
    redis_ok, redis_err = check_redis_health()

    providers = [
        NseMcpProvider(),
        FinnhubProvider(),
        AlphaVantageProvider(),
        GdeltProvider(),
        EcbProvider(),
        TejBazaarProvider(),
        YFinanceProvider(),
    ]

    provider_statuses: list[ProviderHealthStatus] = []
    for prov in providers:
        configured = prov.is_configured()
        status = "unconfigured" if not configured else "unknown"
        last_checked = None
        last_success = None
        last_error = None

        if db_ok:
            try:
                latest_log = db.scalar(
                    select(ApiProviderLog)
                    .where(ApiProviderLog.provider == prov.name)
                    .order_by(desc(ApiProviderLog.checked_at))
                    .limit(1)
                )
                latest_ok = db.scalar(
                    select(ApiProviderLog)
                    .where(ApiProviderLog.provider == prov.name, ApiProviderLog.status == "ok")
                    .order_by(desc(ApiProviderLog.checked_at))
                    .limit(1)
                )
                if latest_log is not None:
                    last_checked = latest_log.checked_at
                    last_error = latest_log.error
                    status = "healthy" if latest_log.status == "ok" else "degraded"
                if latest_ok is not None:
                    last_success = latest_ok.checked_at
            except Exception:  # noqa: BLE001
                # Table may not exist yet before Alembic upgrade
                pass

        provider_statuses.append(
            ProviderHealthStatus(
                provider=prov.name,
                configured=configured,
                status=status,
                last_checked_at=last_checked,
                last_success_at=last_success,
                last_error=last_error,
                quota_note=prov.quota_note(),
            )
        )

    overall = "ok" if (db_ok and redis_ok) else "degraded"
    return HealthResponse(
        status=overall,
        app=settings.app_name,
        environment=settings.app_env,
        timestamp=datetime.now(timezone.utc),
        database=ServiceHealth(ok=db_ok, error=db_err),
        redis=ServiceHealth(ok=redis_ok, error=redis_err),
        providers=provider_statuses,
    )
