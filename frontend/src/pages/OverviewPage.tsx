import { ArrowDownRight, ArrowUpRight, Globe2, RefreshCw } from "lucide-react";
import { formatNumber, formatUtcShort, StatusBadge } from "@/components/StatusBadge";
import type { InstrumentSummary, MarketOverviewResponse } from "@/types/market";

interface OverviewPageProps {
  overview: MarketOverviewResponse | null;
  loading: boolean;
  syncing: boolean;
  onSyncNow: () => void;
  onSelectInstrument: (id: number) => void;
}

function AssetCard({
  item,
  onClick,
}: {
  item: InstrumentSummary;
  onClick: () => void;
}) {
  const q = item.latest_quote;
  const pct = q?.change_percent ?? null;
  const isUp = pct !== null && pct >= 0;

  return (
    <button
      onClick={onClick}
      className="text-left rounded-lg border border-terminal-border bg-terminal-panel p-3.5 hover:border-amber-500/50 hover:bg-terminal-elevated transition-all"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="font-mono text-sm font-semibold text-slate-100 truncate">
            {item.symbol}
          </div>
          <div className="text-[11px] text-slate-400 truncate">{item.name}</div>
        </div>
        <span className="rounded bg-slate-800/80 px-1.5 py-0.5 font-mono text-[10px] text-slate-300">
          {item.currency}
        </span>
      </div>

      <div className="mt-3 flex items-baseline justify-between gap-2">
        <span className="font-mono text-lg font-semibold text-slate-100">
          {q ? formatNumber(q.price, item.asset_type === "forex" ? 4 : 2) : "—"}
        </span>
        {pct !== null ? (
          <span
            className={`inline-flex items-center font-mono text-xs font-medium ${
              isUp ? "text-terminal-up" : "text-terminal-down"
            }`}
          >
            {isUp ? (
              <ArrowUpRight className="h-3.5 w-3.5" />
            ) : (
              <ArrowDownRight className="h-3.5 w-3.5" />
            )}
            {pct >= 0 ? "+" : ""}
            {pct.toFixed(2)}%
          </span>
        ) : (
          <span className="font-mono text-xs text-slate-500">N/A</span>
        )}
      </div>

      <div className="mt-2.5 flex items-center justify-between gap-2 border-t border-slate-800/80 pt-2">
        <StatusBadge
          status={item.data_status}
          source={q?.source}
          delayMinutes={q?.delay_minutes}
        />
        <span className="text-[10px] text-slate-500">{formatUtcShort(q?.timestamp)}</span>
      </div>
    </button>
  );
}

function EquityTable({
  title,
  items,
  onSelect,
}: {
  title: string;
  items: InstrumentSummary[];
  onSelect: (id: number) => void;
}) {
  return (
    <div className="rounded-lg border border-terminal-border bg-terminal-panel overflow-hidden">
      <div className="border-b border-terminal-border px-4 py-2.5 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-200">{title}</h3>
        <span className="text-[11px] text-slate-400">{items.length} tracked</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-terminal-border bg-slate-900/50 text-slate-400">
            <tr>
              <th className="px-4 py-2 font-medium">Symbol</th>
              <th className="px-4 py-2 font-medium text-right">Price</th>
              <th className="px-4 py-2 font-medium text-right">Change %</th>
              <th className="px-4 py-2 font-medium">Status & Source</th>
              <th className="px-4 py-2 font-medium text-right">Updated</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {items.map((item) => {
              const q = item.latest_quote;
              const pct = q?.change_percent ?? null;
              return (
                <tr
                  key={item.id}
                  onClick={() => onSelect(item.id)}
                  className="cursor-pointer hover:bg-slate-800/40"
                >
                  <td className="px-4 py-2.5">
                    <div className="font-mono font-semibold text-slate-100">{item.symbol}</div>
                    <div className="text-[11px] text-slate-400 truncate max-w-[180px]">
                      {item.name}
                    </div>
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-slate-100">
                    {q ? `${formatNumber(q.price)} ${item.currency}` : "—"}
                  </td>
                  <td
                    className={`px-4 py-2.5 text-right font-mono font-medium ${
                      pct === null
                        ? "text-slate-500"
                        : pct >= 0
                          ? "text-terminal-up"
                          : "text-terminal-down"
                    }`}
                  >
                    {pct !== null ? `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%` : "—"}
                  </td>
                  <td className="px-4 py-2.5">
                    <StatusBadge
                      status={item.data_status}
                      source={q?.source}
                      delayMinutes={q?.delay_minutes}
                    />
                  </td>
                  <td className="px-4 py-2.5 text-right text-[11px] text-slate-400">
                    {formatUtcShort(q?.timestamp)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function OverviewPage({
  overview,
  loading,
  syncing,
  onSyncNow,
  onSelectInstrument,
}: OverviewPageProps) {
  if (loading && !overview) {
    return (
      <div className="rounded-lg border border-terminal-border bg-terminal-panel p-8 text-center text-sm text-slate-400">
        Loading global market overview...
      </div>
    );
  }

  if (!overview) {
    return (
      <div className="rounded-lg border border-terminal-border bg-terminal-panel p-8 text-center space-y-3">
        <p className="text-sm text-slate-300">No market overview data loaded yet.</p>
        <button
          onClick={onSyncNow}
          disabled={syncing}
          className="inline-flex items-center gap-2 rounded-md bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
          Sync Market Data Now
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Market Status & Sync Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-terminal-border bg-terminal-panel px-4 py-3">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-300">
            <Globe2 className="h-4 w-4 text-terminal-accent" />
            <span>Market Sessions:</span>
          </div>
          {overview.market_status.map((m) => (
            <div key={m.exchange} className="flex items-center gap-2 text-xs">
              <span className="font-mono font-semibold text-slate-200">{m.exchange}</span>
              <span
                className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                  m.status === "open"
                    ? "bg-emerald-950 text-emerald-300 border border-emerald-800/70"
                    : "bg-slate-800 text-slate-300 border border-slate-700"
                }`}
              >
                {m.status}
              </span>
              <span className="text-[11px] text-slate-400">{m.local_time}</span>
            </div>
          ))}
          {overview.macro && overview.macro.value !== undefined && (
            <div className="text-xs text-slate-300 border-l border-terminal-border pl-4">
              <span className="text-slate-400">Euro Inflation ({overview.macro.period}): </span>
              <span className="font-mono font-semibold text-sky-300">
                {overview.macro.value}% {overview.macro.unit}
              </span>
              <span className="ml-1 text-[10px] text-slate-500">({overview.macro.source})</span>
            </div>
          )}
        </div>

        <button
          onClick={onSyncNow}
          disabled={syncing}
          className="inline-flex items-center gap-1.5 rounded-md border border-terminal-border bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-slate-500 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${syncing ? "animate-spin" : ""}`} />
          {syncing ? "Syncing Providers..." : "Sync Providers"}
        </button>
      </div>

      {/* Indices */}
      <section className="space-y-2.5">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
          Global & Indian Indices
        </h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {overview.indices.map((item) => (
            <AssetCard key={item.id} item={item} onClick={() => onSelectInstrument(item.id)} />
          ))}
        </div>
      </section>

      {/* Commodities & Forex */}
      <section className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-2.5">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
            Commodities (Gold, Silver, Crude)
          </h2>
          <div className="grid gap-3 sm:grid-cols-2">
            {overview.commodities.map((item) => (
              <AssetCard key={item.id} item={item} onClick={() => onSelectInstrument(item.id)} />
            ))}
          </div>
        </div>
        <div className="space-y-2.5">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-400">
            Foreign Exchange
          </h2>
          <div className="grid gap-3 sm:grid-cols-2">
            {overview.forex.map((item) => (
              <AssetCard key={item.id} item={item} onClick={() => onSelectInstrument(item.id)} />
            ))}
          </div>
        </div>
      </section>

      {/* India & US Market Tables */}
      <section className="grid gap-6 lg:grid-cols-2">
        <EquityTable
          title="Indian Equities (NSE & BSE)"
          items={overview.india_equities}
          onSelect={onSelectInstrument}
        />
        <EquityTable
          title="US Market Equities (NASDAQ)"
          items={overview.us_equities}
          onSelect={onSelectInstrument}
        />
      </section>

      {/* Movers Preview */}
      <section className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
          <h3 className="text-sm font-semibold text-terminal-up mb-3">Top Gainers</h3>
          {overview.movers.gainers.length === 0 ? (
            <p className="text-xs text-slate-400">No gainer data available yet. Click Sync Providers.</p>
          ) : (
            <div className="divide-y divide-slate-800/70">
              {overview.movers.gainers.slice(0, 5).map((m) => (
                <div key={`${m.exchange}-${m.symbol}`} className="py-2 flex items-center justify-between text-xs">
                  <div>
                    <span className="font-mono font-semibold text-slate-100">{m.symbol}</span>
                    <span className="ml-2 text-[10px] text-slate-500">{m.exchange}</span>
                  </div>
                  <div className="flex items-center gap-3 font-mono">
                    <span className="text-slate-300">{formatNumber(m.price)}</span>
                    <span className="text-terminal-up font-semibold">+{m.change_percent.toFixed(2)}%</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4">
          <h3 className="text-sm font-semibold text-terminal-down mb-3">Top Losers</h3>
          {overview.movers.losers.length === 0 ? (
            <p className="text-xs text-slate-400">No loser data available yet. Click Sync Providers.</p>
          ) : (
            <div className="divide-y divide-slate-800/70">
              {overview.movers.losers.slice(0, 5).map((m) => (
                <div key={`${m.exchange}-${m.symbol}`} className="py-2 flex items-center justify-between text-xs">
                  <div>
                    <span className="font-mono font-semibold text-slate-100">{m.symbol}</span>
                    <span className="ml-2 text-[10px] text-slate-500">{m.exchange}</span>
                  </div>
                  <div className="flex items-center gap-3 font-mono">
                    <span className="text-slate-300">{formatNumber(m.price)}</span>
                    <span className="text-terminal-down font-semibold">{m.change_percent.toFixed(2)}%</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
