"""Provider abstraction, HTTP retry/backoff client, and error types."""

from __future__ import annotations

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ProviderError(Exception):
    """Base error for external provider failures."""

    def __init__(
        self,
        provider: str,
        message: str,
        *,
        status_code: Optional[int] = None,
        is_rate_limit: bool = False,
        is_unavailable: bool = False,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.message = message
        self.status_code = status_code
        self.is_rate_limit = is_rate_limit
        self.is_unavailable = is_unavailable


class ProviderRateLimitError(ProviderError):
    """Raised when an external provider returns HTTP 429 or quota exhaustion."""

    def __init__(self, provider: str, message: str, status_code: int = 429) -> None:
        super().__init__(provider, message, status_code=status_code, is_rate_limit=True)


class ProviderNotConfiguredError(ProviderError):
    """Raised when required provider credentials are missing."""

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(provider, message, is_unavailable=True)


@dataclass
class ProviderCallMeta:
    """Telemetry captured for every outbound provider HTTP call."""

    provider: str
    endpoint: str
    status: str  # ok, rate_limited, error
    response_time: float
    http_status: Optional[int] = None
    error: Optional[str] = None
    checked_at: datetime = datetime.now(timezone.utc)


class BaseProvider(ABC):
    """Abstract base class with shared httpx timeout, retry, and backoff logic."""

    name: str = "base"

    def __init__(self, timeout_seconds: Optional[float] = None, max_retries: Optional[int] = None):
        settings = get_settings()
        self.timeout_seconds = timeout_seconds or settings.http_timeout_seconds
        self.max_retries = max_retries if max_retries is not None else settings.http_max_retries
        self.last_telemetry: Optional[ProviderCallMeta] = None

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if the provider has the credentials/config needed to execute."""

    @abstractmethod
    def quota_note(self) -> str:
        """Human-readable note describing provider quota and data-usage constraints."""

    async def _request_with_backoff(
        self,
        method: str,
        url: str,
        *,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
        endpoint_label: Optional[str] = None,
    ) -> httpx.Response:
        """Execute an HTTP request with timeouts, exponential backoff, and rate-limit detection."""
        merged_headers = {"User-Agent": "MarketPulse/1.0 (+educational-research)"}
        if headers:
            merged_headers.update(headers)

        endpoint_name = endpoint_label or url
        last_exc: Optional[Exception] = None

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            for attempt in range(self.max_retries):
                started = time.perf_counter()
                try:
                    resp = await client.request(
                        method=method,
                        url=url,
                        params=params,
                        json=json_body,
                        headers=merged_headers,
                    )
                    elapsed = round(time.perf_counter() - started, 4)

                    if resp.status_code == 429:
                        retry_after = resp.headers.get("Retry-After")
                        wait_s = (
                            float(retry_after)
                            if retry_after and retry_after.isdigit()
                            else (2.0 * (2**attempt))
                        )
                        self.last_telemetry = ProviderCallMeta(
                            provider=self.name,
                            endpoint=endpoint_name,
                            status="rate_limited",
                            response_time=elapsed,
                            http_status=429,
                            error=f"HTTP 429 rate limited (attempt {attempt + 1}/{self.max_retries})",
                            checked_at=datetime.now(timezone.utc),
                        )
                        if attempt < self.max_retries - 1:
                            await asyncio.sleep(min(wait_s, 15.0))
                            continue
                        raise ProviderRateLimitError(
                            self.name,
                            f"{self.name} rate limited (HTTP 429) on {endpoint_name}",
                        )

                    if resp.status_code >= 500:
                        self.last_telemetry = ProviderCallMeta(
                            provider=self.name,
                            endpoint=endpoint_name,
                            status="error",
                            response_time=elapsed,
                            http_status=resp.status_code,
                            error=f"HTTP {resp.status_code}",
                            checked_at=datetime.now(timezone.utc),
                        )
                        if attempt < self.max_retries - 1:
                            await asyncio.sleep(1.5 * (2**attempt))
                            continue
                        raise ProviderError(
                            self.name,
                            f"{self.name} server error HTTP {resp.status_code} on {endpoint_name}",
                            status_code=resp.status_code,
                        )

                    if resp.status_code >= 400:
                        body_preview = resp.text[:250]
                        self.last_telemetry = ProviderCallMeta(
                            provider=self.name,
                            endpoint=endpoint_name,
                            status="error",
                            response_time=elapsed,
                            http_status=resp.status_code,
                            error=body_preview,
                            checked_at=datetime.now(timezone.utc),
                        )
                        raise ProviderError(
                            self.name,
                            f"{self.name} HTTP {resp.status_code}: {body_preview}",
                            status_code=resp.status_code,
                        )

                    self.last_telemetry = ProviderCallMeta(
                        provider=self.name,
                        endpoint=endpoint_name,
                        status="ok",
                        response_time=elapsed,
                        http_status=resp.status_code,
                        checked_at=datetime.now(timezone.utc),
                    )
                    return resp

                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    elapsed = round(time.perf_counter() - started, 4)
                    last_exc = exc
                    self.last_telemetry = ProviderCallMeta(
                        provider=self.name,
                        endpoint=endpoint_name,
                        status="error",
                        response_time=elapsed,
                        error=str(exc),
                        checked_at=datetime.now(timezone.utc),
                    )
                    logger.warning(
                        "Provider %s transport error on %s (attempt %s/%s): %s",
                        self.name,
                        endpoint_name,
                        attempt + 1,
                        self.max_retries,
                        exc,
                    )
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(1.5 * (2**attempt))
                        continue
                    raise ProviderError(
                        self.name,
                        f"{self.name} connection failure on {endpoint_name}: {exc}",
                        is_unavailable=True,
                    ) from exc

        raise ProviderError(
            self.name,
            f"{self.name} exhausted retries on {endpoint_name}: {last_exc}",
            is_unavailable=True,
        )
