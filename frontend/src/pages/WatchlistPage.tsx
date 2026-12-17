import { useEffect, useState, type FormEvent } from "react";
import { LogOut, Plus, Star, Trash2 } from "lucide-react";
import { formatNumber, formatUtcShort, StatusBadge } from "@/components/StatusBadge";
import { api, getStoredToken, setStoredToken } from "@/services/api";
import type { InstrumentSummary, UserOut, WatchlistOut } from "@/types/market";

interface WatchlistPageProps {
  onSelectInstrument: (id: number) => void;
}

export function WatchlistPage({ onSelectInstrument }: WatchlistPageProps) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);

  const [watchlists, setWatchlists] = useState<WatchlistOut[]>([]);
  const [selectedWlId, setSelectedWlId] = useState<number | null>(null);
  const [newWlName, setNewWlName] = useState("");
  const [allInstruments, setAllInstruments] = useState<InstrumentSummary[]>([]);
  const [addInstId, setAddInstId] = useState<string>("");

  const loadWatchlists = async () => {
    const [wls, insts] = await Promise.all([
      api.getWatchlists(),
      api.searchInstruments({ limit: 100 }),
    ]);
    setWatchlists(wls);
    setAllInstruments(insts);
    if (wls.length > 0 && (!selectedWlId || !wls.some((w) => w.id === selectedWlId))) {
      setSelectedWlId(wls[0].id);
    }
    if (insts.length > 0 && !addInstId) {
      setAddInstId(String(insts[0].id));
    }
  };

  useEffect(() => {
    if (!getStoredToken()) return;
    api
      .me()
      .then((u) => {
        setUser(u);
        return loadWatchlists();
      })
      .catch(() => {
        setStoredToken(null);
        setUser(null);
      });
  }, []);

  const handleAuth = async (e: FormEvent) => {
    e.preventDefault();
    setAuthError(null);
    try {
      const res =
        authMode === "register"
          ? await api.register(name, email, password)
          : await api.login(email, password);
      setStoredToken(res.access_token);
      setUser(res.user);
      await loadWatchlists();
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Authentication failed");
    }
  };

  const handleLogout = () => {
    setStoredToken(null);
    setUser(null);
    setWatchlists([]);
    setSelectedWlId(null);
  };

  const handleCreateWatchlist = async (e: FormEvent) => {
    e.preventDefault();
    if (!newWlName.trim()) return;
    const created = await api.createWatchlist(newWlName.trim());
    setWatchlists((prev) => [...prev, created]);
    setSelectedWlId(created.id);
    setNewWlName("");
  };

  const handleAddInstrument = async () => {
    if (!selectedWlId || !addInstId) return;
    const updated = await api.addWatchlistItem(selectedWlId, Number(addInstId));
    setWatchlists((prev) => prev.map((w) => (w.id === updated.id ? updated : w)));
  };

  const handleRemoveInstrument = async (instrumentId: number) => {
    if (!selectedWlId) return;
    const updated = await api.removeWatchlistItem(selectedWlId, instrumentId);
    setWatchlists((prev) => prev.map((w) => (w.id === updated.id ? updated : w)));
  };

  if (!user) {
    return (
      <div className="mx-auto max-w-md rounded-lg border border-terminal-border bg-terminal-panel p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Star className="h-5 w-5 text-terminal-accent" />
          <h2 className="text-base font-semibold text-slate-100">
            {authMode === "login" ? "Sign in to Watchlists" : "Create MarketPulse Account"}
          </h2>
        </div>
        <p className="text-xs text-slate-400">
          Your watchlists are stored securely in PostgreSQL and authenticated via JWT.
        </p>

        {authError && (
          <div className="rounded border border-red-800/70 bg-red-950/40 px-3 py-2 text-xs text-red-300">
            {authError}
          </div>
        )}

        <form onSubmit={handleAuth} className="space-y-3">
          {authMode === "register" && (
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Full Name"
              className="w-full rounded-md border border-terminal-border bg-terminal-bg px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
            />
          )}
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email Address"
            className="w-full rounded-md border border-terminal-border bg-terminal-bg px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
          />
          <input
            type="password"
            required
            minLength={6}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password (min 6 characters)"
            className="w-full rounded-md border border-terminal-border bg-terminal-bg px-3 py-2 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
          />
          <button
            type="submit"
            className="w-full rounded-md bg-sky-600 py-2 text-xs font-semibold text-white hover:bg-sky-500"
          >
            {authMode === "login" ? "Sign In" : "Register & Create Watchlist"}
          </button>
        </form>

        <button
          onClick={() => {
            setAuthMode(authMode === "login" ? "register" : "login");
            setAuthError(null);
          }}
          className="text-xs text-sky-400 hover:underline"
        >
          {authMode === "login"
            ? "Need an account? Register here"
            : "Already registered? Sign in"}
        </button>
      </div>
    );
  }

  const activeWatchlist = watchlists.find((w) => w.id === selectedWlId) || watchlists[0] || null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-terminal-border bg-terminal-panel px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          {watchlists.map((wl) => (
            <button
              key={wl.id}
              onClick={() => setSelectedWlId(wl.id)}
              className={`rounded-md px-3 py-1.5 text-xs font-medium ${
                wl.id === activeWatchlist?.id
                  ? "bg-sky-600 text-white"
                  : "bg-slate-900 text-slate-300 border border-terminal-border"
              }`}
            >
              {wl.name} ({wl.items.length})
            </button>
          ))}

          <form onSubmit={handleCreateWatchlist} className="flex items-center gap-1.5 ml-2">
            <input
              type="text"
              value={newWlName}
              onChange={(e) => setNewWlName(e.target.value)}
              placeholder="New watchlist..."
              className="w-36 rounded-md border border-terminal-border bg-terminal-bg px-2.5 py-1 text-xs text-slate-100 focus:border-sky-500 focus:outline-none"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1 rounded-md border border-terminal-border bg-slate-900 px-2.5 py-1 text-xs text-slate-200 hover:border-slate-500"
            >
              <Plus className="h-3.5 w-3.5" />
              Create
            </button>
          </form>
        </div>

        <div className="flex items-center gap-3 text-xs">
          <span className="text-slate-400">
            Signed in as <strong className="text-slate-200">{user.name}</strong>
          </span>
          <button
            onClick={handleLogout}
            className="inline-flex items-center gap-1 rounded-md border border-terminal-border px-2.5 py-1 text-xs text-slate-300 hover:border-slate-500"
          >
            <LogOut className="h-3.5 w-3.5" />
            Logout
          </button>
        </div>
      </div>

      {activeWatchlist && (
        <div className="rounded-lg border border-terminal-border bg-terminal-panel p-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-sm font-semibold text-slate-200">{activeWatchlist.name}</h3>
            <div className="flex items-center gap-2">
              <select
                value={addInstId}
                onChange={(e) => setAddInstId(e.target.value)}
                className="rounded-md border border-terminal-border bg-terminal-bg px-2.5 py-1.5 text-xs text-slate-100"
              >
                {allInstruments.map((inst) => (
                  <option key={inst.id} value={inst.id}>
                    {inst.symbol} ({inst.exchange}) — {inst.name}
                  </option>
                ))}
              </select>
              <button
                onClick={() => void handleAddInstrument()}
                className="inline-flex items-center gap-1 rounded-md bg-sky-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-sky-500"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Instrument
              </button>
            </div>
          </div>

          {activeWatchlist.items.length === 0 ? (
            <p className="text-xs text-slate-400 py-4">
              No instruments in this watchlist yet. Pick an instrument above to start tracking.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-terminal-border bg-slate-900/50 text-slate-400">
                  <tr>
                    <th className="px-4 py-2">Symbol</th>
                    <th className="px-4 py-2">Exchange</th>
                    <th className="px-4 py-2 text-right">Last Quote</th>
                    <th className="px-4 py-2 text-right">Change %</th>
                    <th className="px-4 py-2">Freshness & Source</th>
                    <th className="px-4 py-2 text-right">Timestamp</th>
                    <th className="px-4 py-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {activeWatchlist.items.map((item) => {
                    const q = item.latest_quote;
                    const pct = q?.change_percent ?? null;
                    return (
                      <tr key={item.id} className="hover:bg-slate-800/40">
                        <td className="px-4 py-2.5">
                          <button
                            onClick={() => onSelectInstrument(item.id)}
                            className="font-mono font-semibold text-sky-300 hover:underline"
                          >
                            {item.symbol}
                          </button>
                          <div className="text-[11px] text-slate-400">{item.name}</div>
                        </td>
                        <td className="px-4 py-2.5 font-mono text-slate-400">{item.exchange}</td>
                        <td className="px-4 py-2.5 text-right font-mono text-slate-100">
                          {q ? `${formatNumber(q.price, item.asset_type === "forex" ? 4 : 2)} ${item.currency}` : "Unavailable"}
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
                        <td className="px-4 py-2.5 text-right">
                          <button
                            onClick={() => void handleRemoveInstrument(item.id)}
                            title="Remove from watchlist"
                            className="text-slate-400 hover:text-red-400"
                          >
                            <Trash2 className="h-4 w-4 inline" />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
