"""Official NSE MCP provider connector (cm-market and nse-bhavcopy)."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Optional
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.providers.base import BaseProvider, ProviderError
from app.schemas.market import NormalizedMover, NormalizedOHLCV, NormalizedQuote

IST = ZoneInfo("Asia/Kolkata")


def _parse_nse_timestamp(ts_str: Optional[str], fallback_iso: Optional[str] = None) -> datetime:
    """Parse NSE IST timestamp strings or ISO timestamps into UTC."""
    if ts_str:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M"):
            try:
                naive = datetime.strptime(ts_str.strip(), fmt)
                return naive.replace(tzinfo=IST).astimezone(timezone.utc)
            except ValueError:
                continue
    if fallback_iso:
        try:
            normalized = fallback_iso.replace("Z", "+00:00")
            # Truncate sub-microsecond nanoseconds if present
            if "." in normalized and "+" in normalized:
                head, tail = normalized.split("+", 1)
                sec, frac = head.split(".", 1)
                normalized = f"{sec}.{frac[:6]}+{tail}"
            return datetime.fromisoformat(normalized).astimezone(timezone.utc)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def _to_decimal(val: Any) -> Optional[Decimal]:
    if val is None or val == "":
        return None
    return Decimal(str(val))


class NseMcpProvider(BaseProvider):
    """Client for NSE's official Streamable HTTP MCP endpoints.

    Note: Per NSE disclosure, intraday quotes are delayed by ~1-3 minutes and
    are restricted to informational, educational, and research purposes.
    """

    name = "nse_mcp"

    def __init__(self) -> None:
        super().__init__()
        settings = get_settings()
        self.cm_url = settings.nse_mcp_cm_url
        self.bhavcopy_url = settings.nse_mcp_bhavcopy_url

    def is_configured(self) -> bool:
        return bool(self.cm_url and self.bhavcopy_url)

    def quota_note(self) -> str:
        return (
            "Free public NSE MCP servers (no API key). Intraday delayed 1-3 minutes; "
            "Bhavcopy EOD covers ~5 years. Informational/educational use only."
        )

    async def _call_tool(self, url: str, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Initialize MCP session if needed and invoke an MCP tool over JSON-RPC."""
        mcp_headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        init_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "MarketPulse", "version": "0.1.0"},
            },
        }
        await self._request_with_backoff(
            "POST",
            url,
            json_body=init_payload,
            headers=mcp_headers,
            endpoint_label=f"initialize:{tool_name}",
        )

        call_payload = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }
        resp = await self._request_with_backoff(
            "POST",
            url,
            json_body=call_payload,
            headers=mcp_headers,
            endpoint_label=tool_name,
        )
        rpc_data = resp.json()
        if "error" in rpc_data:
            raise ProviderError(self.name, f"MCP error in {tool_name}: {rpc_data['error']}")

        result = rpc_data.get("result", {})
        if result.get("isError"):
            raise ProviderError(self.name, f"MCP tool {tool_name} returned isError=True")

        content = result.get("content", [])
        if not content or "text" not in content[0]:
            raise ProviderError(self.name, f"MCP tool {tool_name} returned empty content")

        parsed = json.loads(content[0]["text"])
        if isinstance(parsed, dict) and "error" in parsed:
            raise ProviderError(self.name, f"{tool_name}: {parsed['error']}")
        return parsed

    async def get_stock_quote(self, symbol: str) -> NormalizedQuote:
        """Fetch near-real-time (1-3m delayed) equity quote from NSE cm-market."""
        data = await self._call_tool(self.cm_url, "cm_get_stock_quote", {"symbol": symbol.upper()})
        stock = data.get("stock")
        if not stock or stock.get("lastTradedPrice") is None:
            raise ProviderError(self.name, f"No quote data for NSE symbol {symbol}")

        ts = _parse_nse_timestamp(stock.get("latestTimestamp"), data.get("updatedAt"))
        return NormalizedQuote(
            symbol=stock.get("symbol", symbol.upper()),
            exchange="NSE",
            asset_type="equity",
            currency="INR",
            price=Decimal(str(stock["lastTradedPrice"])),
            change=_to_decimal(stock.get("change")),
            change_percent=_to_decimal(stock.get("perChange")),
            open_price=_to_decimal(stock.get("openPrice")),
            high_price=_to_decimal(stock.get("highPrice")),
            low_price=_to_decimal(stock.get("lowPrice")),
            previous_close=_to_decimal(stock.get("preClosePrice")),
            volume=int(stock["volume"]) if stock.get("volume") is not None else None,
            source=self.name,
            is_delayed=True,
            delay_minutes=3,
            timestamp=ts,
        )

    async def get_live_indices(self, name_filter: str = "") -> list[NormalizedQuote]:
        """Fetch NSE index quotes (e.g., NIFTY 50, NIFTY BANK, INDIA VIX)."""
        data = await self._call_tool(
            self.cm_url,
            "cm_get_live_indices",
            {"group": "", "nameFilter": name_filter},
        )
        nse_ts = data.get("nseTimestamp")
        updated_at = data.get("updatedAt")
        indices_groups = data.get("indices", {})

        seen: set[str] = set()
        quotes: list[NormalizedQuote] = []
        for group_items in indices_groups.values():
            if not isinstance(group_items, list):
                continue
            for item in group_items:
                idx_name = item.get("indexName")
                if not idx_name or idx_name in seen or item.get("last") is None:
                    continue
                seen.add(idx_name)
                quotes.append(
                    NormalizedQuote(
                        symbol=idx_name.upper(),
                        exchange="NSE",
                        asset_type="index",
                        currency="INR",
                        price=Decimal(str(item["last"])),
                        change=_to_decimal(item.get("change")),
                        change_percent=_to_decimal(item.get("percChange")),
                        open_price=_to_decimal(item.get("open")),
                        high_price=_to_decimal(item.get("high")),
                        low_price=_to_decimal(item.get("low")),
                        previous_close=_to_decimal(item.get("previousClose")),
                        volume=None,
                        source=self.name,
                        is_delayed=True,
                        delay_minutes=3,
                        timestamp=_parse_nse_timestamp(item.get("timeVal") or nse_ts, updated_at),
                    )
                )
        return quotes

    async def get_movers(self, direction: str = "gain", limit: int = 10) -> list[NormalizedMover]:
        """Fetch top NSE gainers or losers using cm_get_live_gainers / cm_get_live_losers.

        Note: nse_get_gainers currently raises an upstream Java cast error on NSE's server,
        so we use cm_get_live_gainers / cm_get_live_losers (NIFTY + allSec segments).
        """
        tool = "cm_get_live_gainers" if direction == "gain" else "cm_get_live_losers"
        raw = await self._call_tool(self.cm_url, tool, {})
        ts = _parse_nse_timestamp(None, raw.get("updatedAt"))
        segments = raw.get("data", {})
        rows = segments.get("allSec", {}).get("data") or segments.get("NIFTY", {}).get("data") or []

        movers: list[NormalizedMover] = []
        for item in rows[:limit]:
            ltp = _to_decimal(item.get("ltp"))
            prev = _to_decimal(item.get("prev_price"))
            pct = _to_decimal(item.get("net_price"))
            if ltp is None or pct is None:
                continue
            change_val = (ltp - prev) if prev is not None else None
            movers.append(
                NormalizedMover(
                    symbol=str(item["symbol"]).upper(),
                    exchange="NSE",
                    price=ltp,
                    change=change_val,
                    change_percent=pct,
                    direction="gain" if direction == "gain" else "loss",
                    source=self.name,
                    timestamp=ts,
                )
            )
        return movers

    async def get_stock_history(
        self, symbol: str, months: int = 3, end_date: Optional[date] = None
    ) -> list[NormalizedOHLCV]:
        """Fetch daily EOD OHLCV history for an NSE equity from nse-bhavcopy."""
        end_str = (end_date or datetime.now(IST).date()).strftime("%Y-%m-%d")
        data = await self._call_tool(
            self.bhavcopy_url,
            "get_stock_history",
            {"symbol": symbol.upper(), "months": months, "endDate": end_str},
        )
        bars: list[NormalizedOHLCV] = []
        for row in data.get("data", []):
            dt = datetime.strptime(row["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            bars.append(
                NormalizedOHLCV(
                    symbol=symbol.upper(),
                    exchange="NSE",
                    open=Decimal(str(row["open"])),
                    high=Decimal(str(row["high"])),
                    low=Decimal(str(row["low"])),
                    close=Decimal(str(row["close"])),
                    volume=int(row["volume"]) if row.get("volume") is not None else None,
                    source=self.name,
                    timestamp=dt,
                )
            )
        return bars

    async def get_index_history(
        self, index_name: str, months: int = 3, end_date: Optional[date] = None
    ) -> list[NormalizedOHLCV]:
        """Fetch daily EOD OHLCV history for an NSE index from nse-bhavcopy."""
        end_str = (end_date or datetime.now(IST).date()).strftime("%Y-%m-%d")
        data = await self._call_tool(
            self.bhavcopy_url,
            "get_index_history",
            {"indexName": index_name, "months": months, "endDate": end_str},
        )
        bars: list[NormalizedOHLCV] = []
        for row in data.get("data", []):
            dt = datetime.strptime(row["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
            bars.append(
                NormalizedOHLCV(
                    symbol=index_name.upper(),
                    exchange="NSE",
                    open=Decimal(str(row["open"])),
                    high=Decimal(str(row["high"])),
                    low=Decimal(str(row["low"])),
                    close=Decimal(str(row["close"])),
                    volume=int(row["volume"]) if row.get("volume") is not None else None,
                    source=self.name,
                    timestamp=dt,
                )
            )
        return bars

    async def health_check(self) -> dict[str, Any]:
        """Lightweight health check against NSE cm-market data status."""
        return await self._call_tool(self.cm_url, "cm_get_data_status", {})
