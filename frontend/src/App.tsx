import { useEffect, useMemo, useState } from "react";
import {
  BarChart3,
  CheckCircle2,
  Globe,
  Newspaper,
  Server,
  Star,
  TrendingUp,
  X,
} from "lucide-react";
import { formatNumber } from "@/components/StatusBadge";
import { AnalysisPage } from "@/pages/AnalysisPage";
import { MoversPage } from "@/pages/MoversPage";
import { NewsPage } from "@/pages/NewsPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { WatchlistPage } from "@/pages/WatchlistPage";
import { api } from "@/services/api";
import type { HealthResponse, InstrumentSummary, MarketOverviewResponse } from "@/types/market";

type ScreenTab = "overview" | "analysis" | "news" | "movers" | "watchlist";

const NAV_ITEMS: { id: ScreenTab; label: string; icon: typeof Globe }[] = [
  { id: "overview", label: "Global Overview", icon: Globe },
  { id: "analysis", label: "Asset Analysis", icon: BarChart3 },
  { id: "news", label: "News Centre", icon: Newspaper },
  { id: "movers", label: "Market Movers", icon: TrendingUp },
  { id: "watchlist", label: "Watchlist", icon: Star },
];

export function App() {
  const [tab, setTab] = useState<ScreenTab>("overview");
  const [selectedInstrumentId, setSelectedInstrumentId] = useState<number | null>(null);
  const [overview, setOverview] = useState<MarketOverviewResponse | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [showHealthModal, setShowHealthModal] = useState(false);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDashboard = async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, hl] = await Promise.all([api.getOverview(), api.getHealth()]);
      setOverview(ov);
      setHealth(hl);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Madge API");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDashboard();
  }, []);

  const tickerItems = useMemo<InstrumentSummary[]>(() => {
    if (!overview) return [];
    const pick = [
      ...overview.indices.filter((i) => ["NIFTY 50", "SENSEX", "IXIC", "SPX"].includes(i.symbol)),
      ...overview.commodities.filter((c) => ["GOLD", "WTI"].includes(c.symbol)),
      ...overview.forex.filter((f) => ["USD/INR", "EUR/USD"].includes(f.symbol)),
    ];
    return pick.filter((item) => item.latest_quote !== null);
  }, [overview]);

  const handleSyncNow = async () => {
    setSyncing(true);
    try {
      await api.triggerRefresh();
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Provider refresh failed");
    } finally {
      setSyncing(false);
    }
  };

  const handleSelectInstrument = (id: number) => {
    setSelectedInstrumentId(id);
    setTab("analysis");
  };

  return (
    <div className="min-h-screen bg-terminal-bg text-slate-100 flex flex-col">
      {/* Top Navigation Terminal Bar */}
      <header className="sticky top-0 z-30 border-b border-terminal-border bg-terminal-panel/95 backdrop-blur">
        <div className="mx-auto max-w-7xl px-4 py-2.5 flex flex-wrap items-center justify-between gap-4">
          <button
            onClick={() => setTab("overview")}
            className="flex items-center gap-2.5 text-left group"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-amber-500/30 bg-terminal-bg/90 p-1 shadow-sm group-hover:border-amber-400/60 transition-colors">
              <img
                src="/madge-logo.png"
                alt="Madge Terminal Logo"
                className="h-full w-full object-contain"
              />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="text-sm font-bold tracking-wider uppercase text-slate-100 group-hover:text-amber-300 transition-colors">
                  Madge
                </span>
                <span className="rounded border border-amber-500/40 bg-amber-500/10 px-1.5 py-0.2 font-mono text-[9px] font-semibold uppercase tracking-widest text-amber-300">
                  Terminal
                </span>
              </div>
              <div className="text-[10px] text-slate-400">
                NSE • BSE • NASDAQ • Commodities • FX • News
              </div>
            </div>
          </button>

          <nav className="flex flex-wrap items-center gap-1 rounded-lg border border-terminal-border bg-terminal-bg/70 p-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-all ${
                    active
                      ? "bg-amber-500 text-slate-950 font-semibold shadow-sm"
                      : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {item.label}
                </button>
              );
            })}
          </nav>

          <button
            onClick={() => setShowHealthModal(true)}
            title="Inspect system & provider health"
            className="inline-flex items-center gap-2 rounded-md border border-terminal-border bg-terminal-bg px-2.5 py-1.5 text-[11px] font-mono hover:border-slate-500 transition-colors"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                health?.status === "ok" ? "bg-terminal-up" : "bg-terminal-warn"
              }`}
            />
            <span className="text-slate-200">
              {health ? `SYS:${health.status.toUpperCase()}` : "SYS:..."}
            </span>
          </button>
        </div>

        {/* Live Market Tape Strip */}
        {tickerItems.length > 0 && (
          <div className="border-t border-terminal-border/80 bg-terminal-bg/90">
            <div className="mx-auto max-w-7xl px-4 py-1.5 flex items-center gap-5 overflow-x-auto text-[11px] font-mono whitespace-nowrap">
              {tickerItems.map((item) => {
                const q = item.latest_quote!;
                const pct = q.change_percent;
                return (
                  <button
                    key={item.id}
                    onClick={() => {
                      if (item.asset_type !== "forex") handleSelectInstrument(item.id);
                    }}
                    className="inline-flex items-center gap-2 hover:text-amber-300 transition-colors"
                  >
                    <span className="font-semibold text-slate-300">{item.symbol}</span>
                    <span className="text-slate-100">
                      {formatNumber(q.price, item.asset_type === "forex" ? 4 : 2)}
                    </span>
                    {pct !== null && (
                      <span className={pct >= 0 ? "text-terminal-up" : "text-terminal-down"}>
                        {pct >= 0 ? "+" : ""}
                        {pct.toFixed(2)}%
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        )}
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 space-y-4">
        {error && (
          <div className="rounded-lg border border-red-800/70 bg-red-950/40 px-4 py-3 text-xs text-red-300">
            {error}
          </div>
        )}

        {tab === "overview" && (
          <OverviewPage
            overview={overview}
            loading={loading}
            syncing={syncing}
            onSyncNow={() => void handleSyncNow()}
            onSelectInstrument={handleSelectInstrument}
          />
        )}
        {tab === "analysis" && (
          <AnalysisPage
            selectedInstrumentId={selectedInstrumentId}
            onSelectInstrument={setSelectedInstrumentId}
          />
        )}
        {tab === "news" && <NewsPage />}
        {tab === "movers" && <MoversPage />}
        {tab === "watchlist" && <WatchlistPage onSelectInstrument={handleSelectInstrument} />}
      </main>

      {/* Provider & System Health Drawer Modal */}
      {showHealthModal && health && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-2xl rounded-xl border border-terminal-border bg-terminal-panel p-5 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-terminal-border pb-3">
              <div className="flex items-center gap-2">
                <Server className="h-4 w-4 text-amber-400" />
                <h3 className="text-sm font-semibold text-slate-100">
                  Madge Terminal — System & Provider Status
                </h3>
              </div>
              <button
                onClick={() => setShowHealthModal(false)}
                className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg border border-terminal-border bg-terminal-bg p-3 flex items-center justify-between">
                <span className="text-slate-400">PostgreSQL 16</span>
                <span className="inline-flex items-center gap-1 font-mono text-terminal-up">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {health.database.ok ? "CONNECTED" : "OFFLINE"}
                </span>
              </div>
              <div className="rounded-lg border border-terminal-border bg-terminal-bg p-3 flex items-center justify-between">
                <span className="text-slate-400">Redis 7 Cache</span>
                <span className="inline-flex items-center gap-1 font-mono text-terminal-up">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {health.redis.ok ? "CONNECTED" : "OFFLINE"}
                </span>
              </div>
            </div>

            <div className="max-h-72 overflow-y-auto divide-y divide-terminal-border rounded-lg border border-terminal-border bg-terminal-bg px-3">
              {health.providers.map((p) => (
                <div key={p.provider} className="py-2.5 flex items-start justify-between gap-3 text-xs">
                  <div>
                    <div className="font-mono font-semibold text-slate-200">{p.provider}</div>
                    <p className="text-[11px] text-slate-400 mt-0.5">{p.quota_note}</p>
                    {p.last_error && (
                      <p className="text-[11px] text-red-400 mt-0.5">Last error: {p.last_error}</p>
                    )}
                  </div>
                  <span
                    className={`shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] uppercase ${
                      p.status === "healthy"
                        ? "bg-emerald-950 text-emerald-300 border border-emerald-800/70"
                        : "bg-amber-950 text-amber-300 border border-amber-800/70"
                    }`}
                  >
                    {p.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      <footer className="border-t border-terminal-border bg-terminal-panel/60 px-6 py-3 text-[11px] text-slate-400">
        <div className="mx-auto max-w-7xl flex flex-wrap items-center justify-between gap-2">
          <span>
            Madge Terminal — Educational & informational use only. NSE MCP delayed 1–3m; yfinance delayed ~15m.
          </span>
          <span>
            Providers: NSE MCP • Finnhub • Alpha Vantage • GDELT • ECB • Tej-Bazaar • yfinance
          </span>
        </div>
      </footer>
    </div>
  );
}

export default App;
