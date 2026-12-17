import { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Globe,
  Newspaper,
  Star,
  TrendingUp,
} from "lucide-react";
import { api } from "@/services/api";
import { AnalysisPage } from "@/pages/AnalysisPage";
import { MoversPage } from "@/pages/MoversPage";
import { NewsPage } from "@/pages/NewsPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { WatchlistPage } from "@/pages/WatchlistPage";
import type { HealthResponse, MarketOverviewResponse } from "@/types/market";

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
      setError(err instanceof Error ? err.message : "Failed to load MarketPulse API");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDashboard();
  }, []);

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
      <header className="sticky top-0 z-20 border-b border-terminal-border bg-terminal-panel/95 backdrop-blur">
        <div className="mx-auto max-w-7xl px-4 py-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <Activity className="h-5 w-5 text-terminal-accent" />
            <div>
              <div className="text-sm font-bold tracking-tight">MarketPulse</div>
              <div className="text-[10px] text-slate-400">
                Unified Market Terminal • NSE / NASDAQ / Commodities / FX / News
              </div>
            </div>
          </div>

          <nav className="flex flex-wrap items-center gap-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setTab(item.id)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? "bg-sky-600 text-white"
                      : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {item.label}
                </button>
              );
            })}
          </nav>

          <div className="flex items-center gap-2 text-[11px] font-mono">
            <span
              className={`h-2 w-2 rounded-full ${
                health?.status === "ok" ? "bg-terminal-up" : "bg-terminal-warn"
              }`}
            />
            <span className="text-slate-300">
              {health ? `SYS:${health.status.toUpperCase()}` : "SYS:..."}
            </span>
          </div>
        </div>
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

      <footer className="border-t border-terminal-border bg-terminal-panel/60 px-6 py-3 text-[11px] text-slate-400">
        <div className="mx-auto max-w-7xl flex flex-wrap items-center justify-between gap-2">
          <span>
            Educational & informational use only. NSE MCP quotes delayed 1–3 min; yfinance delayed ~15 min.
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
