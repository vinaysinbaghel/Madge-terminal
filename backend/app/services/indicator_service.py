"""Technical indicator calculations (SMA, EMA, RSI, MACD) over stored OHLCV bars."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd


def compute_indicators(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute SMA(20, 50), EMA(12, 26), RSI(14), and MACD(12, 26, 9) from OHLCV bars.

    Input rows must be chronological (oldest -> newest) dicts with 'timestamp' and 'close'.
    Returns empty series and null latest summaries when insufficient data is present.
    """
    if not rows:
        return {
            "count": 0,
            "latest": {
                "sma_20": None,
                "sma_50": None,
                "ema_12": None,
                "ema_26": None,
                "rsi_14": None,
                "macd": None,
                "macd_signal": None,
                "macd_histogram": None,
            },
            "series": [],
        }

    df = pd.DataFrame(rows)
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df = df.dropna(subset=["close"]).reset_index(drop=True)

    closes = df["close"]
    df["sma_20"] = closes.rolling(window=20, min_periods=20).mean()
    df["sma_50"] = closes.rolling(window=50, min_periods=50).mean()
    df["ema_12"] = closes.ewm(span=12, adjust=False, min_periods=12).mean()
    df["ema_26"] = closes.ewm(span=26, adjust=False, min_periods=26).mean()

    # Wilder's RSI(14)
    delta = closes.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    df["rsi_14"] = 100.0 - (100.0 / (1.0 + rs))
    # Handle pure-gain streaks where avg_loss == 0 and avg_gain > 0 -> RSI = 100
    df.loc[(avg_loss == 0) & (avg_gain > 0), "rsi_14"] = 100.0
    df.loc[(avg_gain == 0) & (avg_loss == 0), "rsi_14"] = 50.0

    # MACD (12, 26, 9)
    ema12_full = closes.ewm(span=12, adjust=False, min_periods=12).mean()
    ema26_full = closes.ewm(span=26, adjust=False, min_periods=26).mean()
    df["macd"] = ema12_full - ema26_full
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False, min_periods=9).mean()
    df["macd_histogram"] = df["macd"] - df["macd_signal"]

    def _clean(val: Any) -> float | None:
        if val is None or pd.isna(val) or not np.isfinite(val):
            return None
        return round(float(val), 4)

    series: list[dict[str, Any]] = []
    for _, row in df.iterrows():
        ts = row["timestamp"]
        ts_iso = ts.isoformat() if isinstance(ts, datetime) else str(ts)
        series.append(
            {
                "timestamp": ts_iso,
                "close": round(float(row["close"]), 4),
                "sma_20": _clean(row["sma_20"]),
                "sma_50": _clean(row["sma_50"]),
                "ema_12": _clean(row["ema_12"]),
                "ema_26": _clean(row["ema_26"]),
                "rsi_14": _clean(row["rsi_14"]),
                "macd": _clean(row["macd"]),
                "macd_signal": _clean(row["macd_signal"]),
                "macd_histogram": _clean(row["macd_histogram"]),
            }
        )

    last = series[-1] if series else {}
    return {
        "count": len(series),
        "latest": {
            "sma_20": last.get("sma_20"),
            "sma_50": last.get("sma_50"),
            "ema_12": last.get("ema_12"),
            "ema_26": last.get("ema_26"),
            "rsi_14": last.get("rsi_14"),
            "macd": last.get("macd"),
            "macd_signal": last.get("macd_signal"),
            "macd_histogram": last.get("macd_histogram"),
        },
        "series": series,
    }
