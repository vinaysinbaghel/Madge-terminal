import { useEffect, useRef } from "react";
import { ColorType, createChart, type Time } from "lightweight-charts";
import type { IndicatorPointOut, OHLCVBarOut } from "@/types/market";

interface CandlestickChartProps {
  bars: OHLCVBarOut[];
  indicators?: IndicatorPointOut[];
  showSma20?: boolean;
  showSma50?: boolean;
}

export function CandlestickChart({
  bars,
  indicators = [],
  showSma20 = true,
  showSma50 = true,
}: CandlestickChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || bars.length === 0) return;

    const chart = createChart(el, {
      layout: {
        background: { type: ColorType.Solid, color: "#0b0f17" },
        textColor: "#94a3b8",
      },
      grid: {
        vertLines: { color: "#1e293b" },
        horzLines: { color: "#1e293b" },
      },
      width: el.clientWidth,
      height: 360,
      timeScale: {
        borderColor: "#334155",
      },
      rightPriceScale: {
        borderColor: "#334155",
      },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#22c55e",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#22c55e",
      wickDownColor: "#ef4444",
    });

    const toTime = (iso: string): Time => iso.slice(0, 10) as Time;

    candleSeries.setData(
      bars.map((b) => ({
        time: toTime(b.timestamp),
        open: b.open,
        high: b.high,
        low: b.low,
        close: b.close,
      }))
    );

    if (showSma20 && indicators.length > 0) {
      const sma20Series = chart.addLineSeries({
        color: "#38bdf8",
        lineWidth: 1.5 as unknown as 1,
        title: "SMA 20",
      });
      sma20Series.setData(
        indicators
          .filter((p) => p.sma_20 !== null)
          .map((p) => ({ time: toTime(p.timestamp), value: p.sma_20 as number }))
      );
    }

    if (showSma50 && indicators.length > 0) {
      const sma50Series = chart.addLineSeries({
        color: "#f59e0b",
        lineWidth: 1.5 as unknown as 1,
        title: "SMA 50",
      });
      sma50Series.setData(
        indicators
          .filter((p) => p.sma_50 !== null)
          .map((p) => ({ time: toTime(p.timestamp), value: p.sma_50 as number }))
      );
    }

    chart.timeScale().fitContent();

    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        chart.applyOptions({ width: entry.contentRect.width });
      }
    });
    observer.observe(el);

    return () => {
      observer.disconnect();
      chart.remove();
    };
  }, [bars, indicators, showSma20, showSma50]);

  if (bars.length === 0) {
    return (
      <div className="flex h-[360px] items-center justify-center rounded-lg border border-terminal-border bg-terminal-bg text-sm text-slate-400">
        Historical OHLCV bars are unavailable for this instrument on the current free-tier data source.
      </div>
    );
  }

  return <div ref={containerRef} className="w-full rounded-lg overflow-hidden border border-terminal-border" />;
}
