"""Provider health and request telemetry logs."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.market import utc_now


class ApiProviderLog(Base):
    """Audit log of external API calls for health monitoring and quota diagnostics."""

    __tablename__ = "api_provider_logs"
    __table_args__ = (
        Index("ix_api_provider_logs_provider_ts", "provider", "checked_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # ok, rate_limited, error
    endpoint: Mapped[str] = mapped_column(String(255), nullable=False)
    response_time: Mapped[float] = mapped_column(Float, nullable=False)
    http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
