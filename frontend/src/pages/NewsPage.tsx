import { useEffect, useState } from "react";
import { ExternalLink, Newspaper, Search } from "lucide-react";
import { formatUtcShort } from "@/components/StatusBadge";
import { api } from "@/services/api";
import type { NewsArticleOut } from "@/types/market";

const CATEGORIES = [
  { key: "all", label: "All Feeds" },
  { key: "india", label: "Indian Market" },
  { key: "us", label: "US Market" },
  { key: "commodities", label: "Commodities" },
  { key: "global", label: "Global Macro" },
];

export function NewsPage() {
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<NewsArticleOut[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const timer = setTimeout(() => {
      setLoading(true);
      api
        .getNews({ category, q: query || undefined, limit: 40 })
        .then((res) => {
          setItems(res.items);
          setTotal(res.total);
        })
        .finally(() => setLoading(false));
    }, 150);
    return () => clearTimeout(timer);
  }, [category, query]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-terminal-border bg-terminal-panel p-4">
        <div className="flex flex-wrap items-center gap-2">
          {CATEGORIES.map((c) => (
            <button
              key={c.key}
              onClick={() => setCategory(c.key)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                category === c.key
                  ? "bg-sky-600 text-white"
                  : "bg-slate-900 text-slate-300 border border-terminal-border hover:border-slate-500"
              }`}
            >
              {c.label}
            </button>
          ))}
        </div>

        <div className="relative w-full sm:w-64">
          <Search className="absolute left-2.5 top-2 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter headlines or publisher..."
            className="w-full rounded-md border border-terminal-border bg-terminal-bg pl-8 pr-3 py-1.5 text-xs text-slate-100 placeholder:text-slate-500 focus:border-sky-500 focus:outline-none"
          />
        </div>
      </div>

      <div className="text-xs text-slate-400 px-1">
        Showing {items.length} of {total} deduplicated articles (GDELT + Finnhub)
      </div>

      {loading ? (
        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-8 text-center text-sm text-slate-400">
          Loading financial news...
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-8 text-center text-sm text-slate-400">
          No articles matched your filter. Run a market sync from Global Overview if the database was just initialized.
        </div>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {items.map((art) => (
            <a
              key={art.id}
              href={art.url}
              target="_blank"
              rel="noopener noreferrer"
              className="group rounded-lg border border-terminal-border bg-terminal-panel p-4 hover:border-slate-500 transition-colors flex flex-col justify-between gap-3"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[10px] font-mono uppercase text-sky-300">
                    <Newspaper className="h-3 w-3" />
                    {art.category} • {art.provider}
                  </span>
                  <ExternalLink className="h-3.5 w-3.5 text-slate-500 group-hover:text-sky-400 shrink-0" />
                </div>
                <h3 className="mt-1.5 text-sm font-medium text-slate-100 group-hover:text-sky-200 leading-snug">
                  {art.title}
                </h3>
                {art.summary && (
                  <p className="mt-1.5 text-xs text-slate-400 line-clamp-2">{art.summary}</p>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 pt-2.5 text-[11px] text-slate-400">
                <span className="font-medium text-slate-300">{art.source}</span>
                <span>{formatUtcShort(art.published_at)}</span>
              </div>
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
