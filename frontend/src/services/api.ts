import type {
  HealthResponse,
  HistoricalResponse,
  IndicatorsResponse,
  InstrumentDetail,
  InstrumentSummary,
  MarketOverviewResponse,
  MoversResponse,
  NewsListResponse,
  TokenResponse,
  UserOut,
  WatchlistOut,
} from "@/types/market";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";
const TOKEN_STORAGE_KEY = "madge_jwt";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY) || localStorage.getItem("marketpulse_jwt");
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.removeItem("marketpulse_jwt");
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  const token = getStoredToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore non-json errors
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<HealthResponse>("/api/v1/health"),
  getOverview: () => request<MarketOverviewResponse>("/api/v1/market/overview"),
  getMovers: (limit = 20) => request<MoversResponse>(`/api/v1/market/movers?limit=${limit}`),
  triggerRefresh: () =>
    request<Record<string, number>>("/api/v1/market/refresh", { method: "POST" }),

  searchInstruments: (
    params: { q?: string; asset_type?: string; exchange?: string; has_history?: boolean; limit?: number } = {}
  ) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.asset_type) qs.set("asset_type", params.asset_type);
    if (params.exchange) qs.set("exchange", params.exchange);
    if (params.has_history) qs.set("has_history", "true");
    if (params.limit) qs.set("limit", String(params.limit));
    return request<InstrumentSummary[]>(`/api/v1/instruments?${qs.toString()}`);
  },
  getInstrument: (id: number) => request<InstrumentDetail>(`/api/v1/instruments/${id}`),
  getHistory: (id: number, limit = 180) =>
    request<HistoricalResponse>(`/api/v1/instruments/${id}/history?limit=${limit}`),
  getIndicators: (id: number, limit = 180) =>
    request<IndicatorsResponse>(`/api/v1/instruments/${id}/indicators?limit=${limit}`),

  getNews: (params: { category?: string; q?: string; instrument_id?: number; limit?: number; offset?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.category && params.category !== "all") qs.set("category", params.category);
    if (params.q) qs.set("q", params.q);
    if (params.instrument_id !== undefined) qs.set("instrument_id", String(params.instrument_id));
    if (params.limit) qs.set("limit", String(params.limit));
    if (params.offset) qs.set("offset", String(params.offset));
    return request<NewsListResponse>(`/api/v1/news?${qs.toString()}`);
  },

  register: (name: string, email: string, password: string) =>
    request<TokenResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password }),
    }),
  login: (email: string, password: string) =>
    request<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<UserOut>("/api/v1/auth/me"),

  getWatchlists: () => request<WatchlistOut[]>("/api/v1/watchlists"),
  createWatchlist: (name: string) =>
    request<WatchlistOut>("/api/v1/watchlists", {
      method: "POST",
      body: JSON.stringify({ name }),
    }),
  addWatchlistItem: (watchlistId: number, instrumentId: number) =>
    request<WatchlistOut>(`/api/v1/watchlists/${watchlistId}/items`, {
      method: "POST",
      body: JSON.stringify({ instrument_id: instrumentId }),
    }),
  removeWatchlistItem: (watchlistId: number, instrumentId: number) =>
    request<WatchlistOut>(`/api/v1/watchlists/${watchlistId}/items/${instrumentId}`, {
      method: "DELETE",
    }),
};
