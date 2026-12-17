"""European Central Bank (ECB) SDMX Data API connector for FX reference rates & macro data."""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from app.core.config import get_settings
from app.providers.base import BaseProvider, ProviderError
from app.schemas.market import NormalizedQuote


class EcbProvider(BaseProvider):
    """Connector for the free ECB Data Portal SDMX REST API (no API key required)."""

    name = "ecb"

    def __init__(self) -> None:
        super().__init__()
        self.base_url = get_settings().ecb_endpoint.rstrip("/")

    def is_configured(self) -> bool:
        return bool(self.base_url)

    def quota_note(self) -> str:
        return (
            "Free public ECB SDMX REST API (no key). Daily FX reference rates updated around "
            "16:00 CET on TARGET business days; monthly HICP inflation series available."
        )

    async def get_forex_rates(self) -> list[NormalizedQuote]:
        """Fetch latest daily EUR reference rates and derive EUR/USD, USD/INR, EUR/INR, GBP/USD."""
        url = f"{self.base_url}/EXR/D.USD+INR+GBP+JPY.EUR.SP00.A"
        resp = await self._request_with_backoff(
            "GET",
            url,
            params={"lastNObservations": 2, "format": "csvdata"},
            endpoint_label="EXR:daily",
        )
        rows = list(csv.DictReader(io.StringIO(resp.text)))
        if not rows:
            raise ProviderError(self.name, "ECB EXR returned empty CSV response")

        # Group observations by currency sorted by TIME_PERIOD
        by_ccy: dict[str, list[tuple[str, Decimal]]] = {}
        for row in rows:
            ccy = (row.get("CURRENCY") or "").strip().upper()
            period = (row.get("TIME_PERIOD") or "").strip()
            val_str = (row.get("OBS_VALUE") or "").strip()
            if not ccy or not period or not val_str:
                continue
            try:
                by_ccy.setdefault(ccy, []).append((period, Decimal(val_str)))
            except Exception:  # noqa: BLE001
                continue

        for ccy in by_ccy:
            by_ccy[ccy].sort(key=lambda item: item[0])

        def _latest_and_prev(ccy: str) -> tuple[str, Decimal, Decimal | None] | None:
            pts = by_ccy.get(ccy)
            if not pts:
                return None
            latest_dt, latest_val = pts[-1]
            prev_val = pts[-2][1] if len(pts) >= 2 else None
            return latest_dt, latest_val, prev_val

        def _parse_date(date_str: str) -> datetime:
            return datetime.strptime(date_str, "%Y-%m-%d").replace(
                hour=15, minute=0, tzinfo=timezone.utc
            )

        quotes: list[NormalizedQuote] = []

        usd_info = _latest_and_prev("USD")
        inr_info = _latest_and_prev("INR")
        gbp_info = _latest_and_prev("GBP")
        jpy_info = _latest_and_prev("JPY")

        if usd_info:
            dt_str, eur_usd, prev_eur_usd = usd_info
            chg = (eur_usd - prev_eur_usd) if prev_eur_usd else None
            pct = (
                ((chg / prev_eur_usd) * Decimal("100")).quantize(Decimal("0.0001"))
                if chg is not None and prev_eur_usd
                else None
            )
            quotes.append(
                NormalizedQuote(
                    symbol="EUR/USD",
                    exchange="FOREX",
                    asset_type="forex",
                    currency="USD",
                    price=eur_usd.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
                    change=chg.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP) if chg is not None else None,
                    change_percent=pct,
                    previous_close=prev_eur_usd,
                    source=self.name,
                    is_delayed=True,
                    delay_minutes=60,
                    timestamp=_parse_date(dt_str),
                )
            )

        if usd_info and inr_info:
            dt_str = min(usd_info[0], inr_info[0])
            usd_inr = (inr_info[1] / usd_info[1]).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            prev_usd_inr = (
                (inr_info[2] / usd_info[2]).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
                if inr_info[2] and usd_info[2]
                else None
            )
            chg = (usd_inr - prev_usd_inr) if prev_usd_inr else None
            pct = (
                ((chg / prev_usd_inr) * Decimal("100")).quantize(Decimal("0.0001"))
                if chg is not None and prev_usd_inr
                else None
            )
            quotes.append(
                NormalizedQuote(
                    symbol="USD/INR",
                    exchange="FOREX",
                    asset_type="forex",
                    currency="INR",
                    price=usd_inr,
                    change=chg,
                    change_percent=pct,
                    previous_close=prev_usd_inr,
                    source=self.name,
                    is_delayed=True,
                    delay_minutes=60,
                    timestamp=_parse_date(dt_str),
                )
            )

        if usd_info and gbp_info:
            dt_str = min(usd_info[0], gbp_info[0])
            gbp_usd = (usd_info[1] / gbp_info[1]).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            prev_gbp_usd = (
                (usd_info[2] / gbp_info[2]).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
                if usd_info[2] and gbp_info[2]
                else None
            )
            chg = (gbp_usd - prev_gbp_usd) if prev_gbp_usd else None
            pct = (
                ((chg / prev_gbp_usd) * Decimal("100")).quantize(Decimal("0.0001"))
                if chg is not None and prev_gbp_usd
                else None
            )
            quotes.append(
                NormalizedQuote(
                    symbol="GBP/USD",
                    exchange="FOREX",
                    asset_type="forex",
                    currency="USD",
                    price=gbp_usd,
                    change=chg,
                    change_percent=pct,
                    previous_close=prev_gbp_usd,
                    source=self.name,
                    is_delayed=True,
                    delay_minutes=60,
                    timestamp=_parse_date(dt_str),
                )
            )

        if usd_info and jpy_info:
            dt_str = min(usd_info[0], jpy_info[0])
            usd_jpy = (jpy_info[1] / usd_info[1]).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            prev_usd_jpy = (
                (jpy_info[2] / usd_info[2]).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
                if jpy_info[2] and usd_info[2]
                else None
            )
            chg = (usd_jpy - prev_usd_jpy) if prev_usd_jpy else None
            pct = (
                ((chg / prev_usd_jpy) * Decimal("100")).quantize(Decimal("0.0001"))
                if chg is not None and prev_usd_jpy
                else None
            )
            quotes.append(
                NormalizedQuote(
                    symbol="USD/JPY",
                    exchange="FOREX",
                    asset_type="forex",
                    currency="JPY",
                    price=usd_jpy,
                    change=chg,
                    change_percent=pct,
                    previous_close=prev_usd_jpy,
                    source=self.name,
                    is_delayed=True,
                    delay_minutes=60,
                    timestamp=_parse_date(dt_str),
                )
            )

        return quotes

    async def get_euro_inflation(self) -> dict[str, Any]:
        """Fetch latest Euro area HICP annual inflation rate."""
        url = f"{self.base_url}/ICP/M.U2.N.000000.4.ANR"
        resp = await self._request_with_backoff(
            "GET",
            url,
            params={"lastNObservations": 2, "format": "csvdata"},
            endpoint_label="ICP:hicp_anr",
        )
        rows = list(csv.DictReader(io.StringIO(resp.text)))
        if not rows:
            raise ProviderError(self.name, "ECB ICP inflation returned empty CSV")
        latest = sorted(rows, key=lambda r: r.get("TIME_PERIOD", ""))[-1]
        return {
            "period": latest.get("TIME_PERIOD"),
            "value": float(latest["OBS_VALUE"]),
            "unit": "YoY %",
            "title": latest.get("TITLE") or "Euro area HICP annual rate of change",
            "source": self.name,
        }
