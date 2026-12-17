"""Redis caching and daily quota guard service with safe fallback when Redis is offline."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from app.core.redis_client import get_redis_client

logger = logging.getLogger(__name__)


class CacheService:
    """Thin wrapper over Redis JSON caching and provider daily quota counters."""

    @staticmethod
    def get_json(key: str) -> Optional[Any]:
        """Fetch and decode a JSON payload from Redis, returning None on miss or error."""
        try:
            raw = get_redis_client().get(key)
            if not raw:
                return None
            return json.loads(raw)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Redis get_json failed for %s: %s", key, exc)
            return None

    @staticmethod
    def set_json(key: str, value: Any, ttl_seconds: int) -> bool:
        """Serialize a payload to JSON and store with TTL in Redis."""
        try:
            payload = json.dumps(value, default=str)
            get_redis_client().setex(key, ttl_seconds, payload)
            return True
        except Exception as exc:  # noqa: BLE001
            logger.debug("Redis set_json failed for %s: %s", key, exc)
            return False

    @staticmethod
    def delete(key: str) -> None:
        """Delete a cached key if present."""
        try:
            get_redis_client().delete(key)
        except Exception:  # noqa: BLE001
            pass

    @staticmethod
    def increment_daily_quota(provider: str, limit: int) -> tuple[bool, int]:
        """Increment today's UTC call counter for a quota-limited provider.

        Returns (allowed, new_count). Fails open if Redis is offline so manual
        verification still works, while strictly enforcing limit when Redis is up.
        """
        day_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        key = f"quota:{provider}:{day_str}"
        try:
            client = get_redis_client()
            current = int(client.get(key) or 0)
            if current >= limit:
                return False, current
            new_val = int(client.incr(key))
            if new_val == 1:
                client.expire(key, 86400)
            return True, new_val
        except Exception as exc:  # noqa: BLE001
            logger.debug("Redis quota check fallback for %s: %s", provider, exc)
            return True, 0
