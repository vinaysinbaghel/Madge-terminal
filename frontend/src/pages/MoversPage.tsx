import { useEffect, useMemo, useState } from "react";
import { ArrowDownRight, ArrowUpRight, ArrowUpDown, Search } from "lucide-react";
import { formatNumber, formatUtcShort } from "@/components/StatusBadge";
import { api } from "@/services/api";
import type { MoverOut, MoversResponse } from "@/types/market";

type SortKey = "change_percent" | "price" | "symbol";

export function MoversPage() {
  const [data, setData] = useState<MoversResponse | null>(null);
  const [tab, setTab] = useState<"gainers" | "losers">("gainers");
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("change_percent");
  const [sortAsc, setSortAsc] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .getMovers(25)
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  const rows = useMemo(() => {
    const list: MoverOut[] =
      tab === "gainers" ? (data?.gainers ?? []) : (data?.losers ?? []);
    const filtered = query
      ? list.filter((m) =>
          m.symbol.toLowerCase().includes(query.trim().toLowerCase())
        )
      : list;

    return [...filtered].sort((a, b) => {
      let cmp = 0;
      if (sortKey === "symbol") cmp = a.symbol.localeCompare(b.symbol);
      else if (sortKey === "price") cmp = a.price - b.price;
      else cmp = Math.abs(a.change_percent) - Math.abs(b.change_percent);
      return sortAsc ? cmp : -cmp;
    });
  }, [data, tab, query, sortKey, sortAsc]);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setSortAsc(!sortAsc);
    else {
      setSortKey(key);
      setSortAsc(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-terminal-border bg-terminal-panel p-4">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setTab("gainers")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
              tab === "gainers"
                ? "bg-emerald-700 text-white"
                : "bg-slate-900 text-slate-300 border border-terminal-border"
            }`}
          >
            <ArrowUpRight className="h-3.5 w-3.5" />
            Top Gainers ({data?.gainers.length ?? 0})
          </button>
          <button
            onClick={() => setTab("losers")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
              tab === "losers"
                ? "bg-red-700 text-white"
                : "bg-slate-900 text-slate-300 border border-terminal-border"
            }`}
          >
            <ArrowDownRight className="h-3.5 w-3.5" />
            Top Losers ({data?.losers.length ?? 0})
          </button>
        </div>

        <div className="flex items-center gap-3">
          <span className="text-[11px] text-slate-400">
            Source: {data?.exchange ?? "—"} • Updated {formatUtcShort(data?.updated_at)}
          </span>
          <div className="relative w-52">
            <Search className="absolute left-2.5 top-2 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Filter symbol..."
              className="w-full rounded-md border border-terminal-border bg-terminal-bg pl-8 pr-3 py-1.5 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
            />
          </div>
        </div>
      </div>

      <div className="rounded-lg border border-terminal-border bg-terminal-panel overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-400">Loading market movers...</div>
        ) : rows.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-400">
            No movers available yet. Trigger Sync Providers from Global Overview.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-terminal-border bg-slate-900/60 text-slate-400">
                <tr>
                  <th className="px-4 py-2.5">
                    <button
                      onClick={() => toggleSort("symbol")}
                      className="inline-flex items-center gap-1 hover:text-slate-200"
                    >
                      Symbol <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-4 py-2.5">Exchange</th>
                  <th className="px-4 py-2.5 text-right">
                    <button
                      onClick={() => toggleSort("price")}
                      className="inline-flex items-center gap-1 hover:text-slate-200"
                    >
                      Last Price <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-4 py-2.5 text-right">Change</th>
                  <th className="px-4 py-2.5 text-right">
                    <button
                      onClick={() => toggleSort("change_percent")}
                      className="inline-flex items-center gap-1 hover:text-slate-200"
                    >
                      % Change <ArrowUpDown className="h-3 w-3" />
                    </button>
                  </th>
                  <th className="px-4 py-2.5">Provider</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {rows.map((m) => (
                  <tr key={`${m.exchange}-${m.symbol}`} className="hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-mono font-semibold text-slate-100">
                      {m.symbol}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-slate-400">{m.exchange}</td>
                    <td className="px-4 py-2.5 text-right font-mono text-slate-100">
                      {formatNumber(m.price)}
                    </td>
                    <td
                      className={`px-4 py-2.5 text-right font-mono ${
                        m.change_percent >= 0 ? "text-terminal-up" : "text-terminal-down"
                      }`}
                    >
                      {m.change !== null
                        ? `${m.change >= 0 ? "+" : ""}${formatNumber(m.change)}`
                        : "—"}
                    </td>
                    <td
                      className={`px-4 py-2.5 text-right font-mono font-semibold ${
                        m.change_percent >= 0 ? "text-terminal-up" : "text-terminal-down"
                      }`}
                    >
                      {m.change_percent >= 0 ? "+" : ""}
                      {m.change_percent.toFixed(2)}%
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] text-slate-400">
                      {m.source}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
