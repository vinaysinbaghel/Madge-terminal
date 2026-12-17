"""GDELT DOC 2.0 API provider connector for global, Indian, US, and commodity news."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone

from app.core.config import get_settings
from app.providers.base import BaseProvider, ProviderError
from app.schemas.market import NormalizedNewsItem


class GdeltProvider(BaseProvider):
    """Connector for the free GDELT Project DOC 2.0 API.

    GDELT requests polite pacing (minimum ~5 seconds between queries from the same IP).
    """

    name = "gdelt"
    _last_request_monotonic: float = 0.0
    _min_interval_seconds: float = 5.5

    def __init__(self) -> None:
        super().__init__()
        self.doc_url = get_settings().gdelt_doc_url

    def is_configured(self) -> bool:
        return bool(self.doc_url)

    def quota_note(self) -> str:
        return (
            "Free public API (no key). Enforces strict IP rate limiting (~1 request per 5s). "
            "Poll every 15 minutes with caching and deduplication."
        )

    async def fetch_articles(
        self,
        query: str,
        *,
        category: str = "global",
        timespan: str = "24h",
        max_records: int = 30,
    ) -> list[NormalizedNewsItem]:
        """Query GDELT DOC 2.0 ArtList endpoint and return normalized news items."""
        now_m = time.monotonic()
        elapsed = now_m - GdeltProvider._last_request_monotonic
        if GdeltProvider._last_request_monotonic > 0 and elapsed < self._min_interval_seconds:
            await asyncio.sleep(self._min_interval_seconds - elapsed)

        GdeltProvider._last_request_monotonic = time.monotonic()
        resp = await self._request_with_backoff(
            "GET",
            self.doc_url,
            params={
                "query": query,
                "mode": "ArtList",
                "format": "json",
                "maxrecords": max_records,
                "timespan": timespan,
                "sort": "DateDesc",
            },
            endpoint_label=f"doc:{category}",
        )

        # GDELT occasionally returns plain-text rate limit/error messages with HTTP 200
        text_body = resp.text.strip()
        if not text_body.startswith("{"):
            raise ProviderError(self.name, f"Non-JSON response from GDELT: {text_body[:200]}")

        payload = resp.json()
        articles = payload.get("articles", [])
        seen_urls: set[str] = set()
        results: list[NormalizedNewsItem] = []

        for art in articles:
            url = (art.get("url") or "").strip()
            title = (art.get("title") or "").strip()
            if not url or not title or url in seen_urls:
                continue
            seen_urls.add(url)

            seendate = art.get("seendate", "")
            published_at = datetime.now(timezone.utc)
            if seendate:
                for fmt in ("%Y%m%dT%H%M%SZ", "%Y%m%d%H%M%S"):
                    try:
                        published_at = datetime.strptime(seendate, fmt).replace(
                            tzinfo=timezone.utc
                        )
                        break
                    except ValueError:
                        continue

            results.append(
                NormalizedNewsItem(
                    title=title[:500],
                    url=url[:1024],
                    source=(art.get("domain") or "GDELT")[:160],
                    provider=self.name,
                    summary=None,
                    category=category,
                    language=art.get("language") or None,
                    related_symbols=[],
                    published_at=published_at,
                )
            )
        return results
