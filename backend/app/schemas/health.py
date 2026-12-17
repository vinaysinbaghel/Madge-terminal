"""Health endpoint response schemas."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.schemas.market import ProviderHealthStatus


class ServiceHealth(BaseModel):
    """Status of an internal infrastructure dependency."""

    ok: bool
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Response payload for GET /api/v1/health."""

    status: str  # ok | degraded
    app: str
    environment: str
    timestamp: datetime
    database: ServiceHealth
    redis: ServiceHealth
    providers: list[ProviderHealthStatus]
