"""Redis client and connectivity helper."""

from typing import Optional

import redis

from app.core.config import get_settings

_redis_client: Optional[redis.Redis] = None


def get_redis_client() -> redis.Redis:
    """Return a shared Redis client configured from REDIS_URL."""
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = redis.Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=1.5,
            socket_timeout=1.5,
        )
    return _redis_client


def check_redis_health() -> tuple[bool, str | None]:
    """Ping Redis and return connectivity status and any error string."""
    try:
        client = get_redis_client()
        ok = bool(client.ping())
        return ok, None if ok else "PING returned False"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
