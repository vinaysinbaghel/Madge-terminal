import { useEffect, useState } from "react";
import { ExternalLink, Search } from "lucide-react";
import { CandlestickChart } from "@/components/CandlestickChart";
import { formatNumber, formatUtcShort, StatusBadge } from "@/components/StatusBadge";
import { api } from "@/services/api";
import type {
  HistoricalResponse,
  IndicatorsResponse,
  InstrumentDetail,
  InstrumentSummary,
  NewsArticleOut,
} from "@/types/market";

interface AnalysisPageProps {
  selectedInstrumentId: number | null;
  onSelectInstrument: (id: number) => void;
}

export function AnalysisPage({ selectedInstrumentId, onSelectInstrument }: AnalysisPageProps) {
  const [query, setQuery] = useState("");
  const [instruments, setInstruments] = useState<InstrumentSummary[]>([]);
  const [detail, setDetail] = useState<InstrumentDetail | null>(null);
  const [history, setHistory] = useState<HistoricalResponse | null>(null);
  const [indicators, setIndicators] = useState<IndicatorsResponse | null>(null);
  const [news, setNews] = useState<NewsArticleOut[]>([]);
  const [showSma20, setShowSma20] = useState(true);
  const [showSma50, setShowSma50] = useState(true);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      void api
        .searchInstruments({ q: query || undefined, has_history: true, limit: 80 })
        .then((list) => {
          setInstruments(list);
          if (list.length > 0 && (!selectedInstrumentId || !list.some((i) => i.id === selectedInstrumentId))) {
            const preferred = list.find((i) => i.symbol === "RELIANCE") || list[0];
            onSelectInstrument(preferred.id);
          }
        });
    }, 150);
    return () => clearTimeout(timer);
  }, [query, selectedInstrumentId, onSelectInstrument]);

  useEffect(() => {
    if (!selectedInstrumentId) return;
    setLoading(true);
    Promise.all([
      api.getInstrument(selectedInstrumentId),
      api.getHistory(selectedInstrumentId, 180),
      api.getIndicators(selectedInstrumentId, 180),
      api.getNews({ instrument_id: selectedInstrumentId, limit: 10 }),
    ])
      .then(([d, h, ind, n]) => {
        setDetail(d);
        setHistory(h);
        setIndicators(ind);
        setNews(n.items);
      })
      .finally(() => setLoading(false));
  }, [selectedInstrumentId]);

  const q = detail?.latest_quote;
  const ind = indicators?.latest;

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Left Sidebar: Searchable Instrument Selector */}
      <aside className="lg:col-span-3 rounded-lg border border-terminal-border bg-terminal-panel p-3 flex flex-col max-h-[760px]">
        <div className="relative mb-2">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search OHLCV assets..."
            className="w-full rounded-md border border-terminal-border bg-terminal-bg pl-8 pr-3 py-1.5 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
          />
        </div>
        <div className="mb-2 px-1 text-[10px] text-slate-400">
          Showing {instruments.length} assets with stored OHLCV history
        </div>

        <div className="overflow-y-auto divide-y divide-slate-800/70 pr-1">
          {instruments.map((inst) => {
            const active = inst.id === selectedInstrumentId;
            const pct = inst.latest_quote?.change_percent ?? null;
            return (
              <button
                key={inst.id}
                onClick={() => onSelectInstrument(inst.id)}
                className={`w-full text-left px-2.5 py-2 rounded transition-colors ${
                  active ? "bg-sky-950/60 border border-sky-700/60" : "hover:bg-slate-800/40"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-semibold text-slate-100">
                    {inst.symbol}
                  </span>
                  <span className="font-mono text-[11px] text-slate-300">
                    {inst.latest_quote ? formatNumber(inst.latest_quote.price) : "—"}
                  </span>
                </div>
                <div className="flex items-center justify-between mt-0.5 text-[10px]">
                  <span className="text-slate-400 truncate max-w-[140px]">
                    {inst.exchange} • {inst.name}
                  </span>
                  {pct !== null && (
                    <span className={pct >= 0 ? "text-terminal-up" : "text-terminal-down"}>
                      {pct >= 0 ? "+" : ""}
                      {pct.toFixed(2)}%
                    </span>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      </aside>

      {/* Main Analysis Pane */}
      <main className="lg:col-span-9 space-y-5">
        {detail && (
          <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2.5">
                  <h2 className="font-mono text-xl font-bold text-slate-100">{detail.symbol}</h2>
                  <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs text-slate-300">
                    {detail.exchange} • {detail.asset_type.toUpperCase()}
                  </span>
                  <StatusBadge
                    status={detail.data_status}
                    source={q?.source}
                    delayMinutes={q?.delay_minutes}
                  />
                </div>
                <p className="mt-1 text-xs text-slate-400">
                  {detail.name} • Currency: {detail.currency} • Last Quote:{" "}
                  {formatUtcShort(q?.timestamp)}
                </p>
              </div>

              <div className="text-right">
                <div className="font-mono text-2xl font-bold text-slate-100">
                  {q ? `${formatNumber(q.price, detail.asset_type === "forex" ? 4 : 2)} ${detail.currency}` : "Unavailable"}
                </div>
                {q?.change_percent !== null && q?.change_percent !== undefined && (
                  <div
                    className={`font-mono text-xs font-semibold ${
                      q.change_percent >= 0 ? "text-terminal-up" : "text-terminal-down"
                    }`}
                  >
                    {q.change !== null ? `${q.change >= 0 ? "+" : ""}${formatNumber(q.change)} ` : ""}
                    ({q.change_percent >= 0 ? "+" : ""}
                    {q.change_percent.toFixed(2)}%)
                  </div>
                )}
              </div>
            </div>

            {q && (
              <div className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-3 border-t border-slate-800 pt-3 text-xs">
                <div>
                  <span className="text-slate-400">Open: </span>
                  <span className="font-mono text-slate-200">{formatNumber(q.open_price)}</span>
                </div>
                <div>
                  <span className="text-slate-400">High: </span>
                  <span className="font-mono text-slate-200">{formatNumber(q.high_price)}</span>
                </div>
                <div>
                  <span className="text-slate-400">Low: </span>
                  <span className="font-mono text-slate-200">{formatNumber(q.low_price)}</span>
                </div>
                <div>
                  <span className="text-slate-400">Prev Close: </span>
                  <span className="font-mono text-slate-200">{formatNumber(q.previous_close)}</span>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Chart Controls + TradingView Lightweight Chart */}
        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-200">
              Historical OHLC Chart ({history?.count ?? 0} daily bars)
            </h3>
            <div className="flex items-center gap-4 text-xs">
              <label className="inline-flex items-center gap-1.5 cursor-pointer text-sky-300">
                <input
                  type="checkbox"
                  checked={showSma20}
                  onChange={(e) => setShowSma20(e.target.checked)}
                />
                SMA 20
              </label>
              <label className="inline-flex items-center gap-1.5 cursor-pointer text-amber-300">
                <input
                  type="checkbox"
                  checked={showSma50}
                  onChange={(e) => setShowSma50(e.target.checked)}
                />
                SMA 50
              </label>
            </div>
          </div>

          {loading ? (
            <div className="h-[360px] flex items-center justify-center text-sm text-slate-400">
              Loading chart & technical indicators...
            </div>
          ) : (
            <CandlestickChart
              bars={history?.bars ?? []}
              indicators={indicators?.series ?? []}
              showSma20={showSma20}
              showSma50={showSma50}
            />
          )}
        </div>

        {/* Technical Indicators Grid */}
        <div className="grid gap-3 sm:grid-cols-4">
          <div className="rounded-lg border border-terminal-border bg-terminal-panel p-3.5">
            <div className="text-[11px] text-slate-400">RSI (14)</div>
            <div className="mt-1 font-mono text-lg font-semibold text-slate-100">
              {ind?.rsi_14 !== null && ind?.rsi_14 !== undefined ? ind.rsi_14.toFixed(2) : "—"}
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">
              {ind?.rsi_14 === null || ind?.rsi_14 === undefined
                ? "Insufficient bars"
                : ind.rsi_14 >= 70
                  ? "Overbought (>=70)"
                  : ind.rsi_14 <= 30
                    ? "Oversold (<=30)"
                    : "Neutral (30-70)"}
            </div>
          </div>

          <div className="rounded-lg border border-terminal-border bg-terminal-panel p-3.5">
            <div className="text-[11px] text-slate-400">SMA (20 / 50)</div>
            <div className="mt-1 font-mono text-sm font-semibold text-slate-100">
              {ind?.sma_20 !== null && ind?.sma_20 !== undefined ? formatNumber(ind.sma_20) : "—"} /{" "}
              {ind?.sma_50 !== null && ind?.sma_50 !== undefined ? formatNumber(ind.sma_50) : "—"}
            </div>
            <div className="text-[11px] text-slate-400 mt-1">Simple Moving Averages</div>
          </div>

          <div className="rounded-lg border border-terminal-border bg-terminal-panel p-3.5">
            <div className="text-[11px] text-slate-400">EMA (12 / 26)</div>
            <div className="mt-1 font-mono text-sm font-semibold text-slate-100">
              {ind?.ema_12 !== null && ind?.ema_12 !== undefined ? formatNumber(ind.ema_12) : "—"} /{" "}
              {ind?.ema_26 !== null && ind?.ema_26 !== undefined ? formatNumber(ind.ema_26) : "—"}
            </div>
            <div className="text-[11px] text-slate-400 mt-1">Exponential Moving Averages</div>
          </div>

          <div className="rounded-lg border border-terminal-border bg-terminal-panel p-3.5">
            <div className="text-[11px] text-slate-400">MACD (12, 26, 9)</div>
            <div className="mt-1 font-mono text-sm font-semibold text-slate-100">
              {ind?.macd !== null && ind?.macd !== undefined ? ind.macd.toFixed(2) : "—"}
              <span className="text-slate-400 text-xs ml-1.5">
                (Sig: {ind?.macd_signal !== null && ind?.macd_signal !== undefined ? ind.macd_signal.toFixed(2) : "—"})
              </span>
            </div>
            <div className="text-[11px] text-slate-400 mt-1">
              Hist:{" "}
              {ind?.macd_histogram !== null && ind?.macd_histogram !== undefined
                ? ind.macd_histogram.toFixed(2)
                : "—"}
            </div>
          </div>
        </div>

        {/* Instrument-Related News */}
        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
          <h3 className="text-sm font-semibold text-slate-200 mb-3">
            Related News ({detail?.symbol})
          </h3>
          {news.length === 0 ? (
            <p className="text-xs text-slate-400">
              No symbol-linked articles found yet for {detail?.symbol}.
            </p>
          ) : (
            <div className="divide-y divide-slate-800/70">
              {news.map((art) => (
                <a
                  key={art.id}
                  href={art.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="block py-2.5 hover:bg-slate-800/30 rounded px-2 -mx-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-xs font-medium text-slate-100">{art.title}</span>
                    <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-400 mt-0.5" />
                  </div>
                  <div className="mt-1 text-[11px] text-slate-400">
                    {art.source} • {art.provider} • {formatUtcShort(art.published_at)}
                  </div>
                </a>
              ))}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
