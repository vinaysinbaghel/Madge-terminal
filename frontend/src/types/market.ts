export interface ServiceHealth {
  ok: boolean;
  error: string | null;
}

export interface ProviderHealthStatus {
  provider: string;
  configured: boolean;
  status: string;
  last_checked_at: string | null;
  last_success_at: string | null;
  last_error: string | null;
  quota_note: string;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  app: string;
  environment: string;
  timestamp: string;
  database: ServiceHealth;
  redis: ServiceHealth;
  providers: ProviderHealthStatus[];
}

export type DataStatus = "live" | "delayed" | "stale" | "unavailable";

export interface QuoteOut {
  price: number;
  change: number | null;
  change_percent: number | null;
  open_price: number | null;
  high_price: number | null;
  low_price: number | null;
  previous_close: number | null;
  volume: number | null;
  source: string;
  is_delayed: boolean;
  delay_minutes: number | null;
  timestamp: string;
  ingested_at: string;
  is_stale: boolean;
  data_status: Exclude<DataStatus, "unavailable">;
}

export interface InstrumentSummary {
  id: number;
  symbol: string;
  name: string;
  asset_type: "equity" | "index" | "commodity" | "forex" | string;
  exchange: string;
  country: string;
  currency: string;
  latest_quote: QuoteOut | null;
  data_status: DataStatus;
}

export interface InstrumentDetail extends InstrumentSummary {
  timezone: string;
  historical_count: number;
}

export interface OHLCVBarOut {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number | null;
  source: string;
}

export interface HistoricalResponse {
  instrument_id: number;
  symbol: string;
  exchange: string;
  currency: string;
  count: number;
  bars: OHLCVBarOut[];
}

export interface IndicatorLatestOut {
  sma_20: number | null;
  sma_50: number | null;
  ema_12: number | null;
  ema_26: number | null;
  rsi_14: number | null;
  macd: number | null;
  macd_signal: number | null;
  macd_histogram: number | null;
}

export interface IndicatorPointOut extends IndicatorLatestOut {
  timestamp: string;
  close: number;
}

export interface IndicatorsResponse {
  instrument_id: number;
  symbol: string;
  count: number;
  latest: IndicatorLatestOut;
  series: IndicatorPointOut[];
}

export interface MoverOut {
  symbol: string;
  name: string | null;
  exchange: string;
  price: number;
  change: number | null;
  change_percent: number;
  volume: number | null;
  direction: "gain" | "loss";
  source: string;
  timestamp: string;
}

export interface MoversResponse {
  exchange: string;
  updated_at: string | null;
  gainers: MoverOut[];
  losers: MoverOut[];
}

export interface MarketStatusOut {
  exchange: string;
  timezone: string;
  status: "open" | "closed";
  local_time: string;
}

export interface MarketOverviewResponse {
  generated_at: string;
  market_status: MarketStatusOut[];
  indices: InstrumentSummary[];
  india_equities: InstrumentSummary[];
  us_equities: InstrumentSummary[];
  commodities: InstrumentSummary[];
  forex: InstrumentSummary[];
  movers: MoversResponse;
  macro: {
    period?: string;
    value?: number;
    unit?: string;
    title?: string;
    source?: string;
  } | null;
}

export interface NewsArticleOut {
  id: number;
  title: string;
  source: string;
  provider: string;
  url: string;
  summary: string | null;
  category: string;
  language: string | null;
  published_at: string;
  ingested_at: string;
  related_symbols: string[];
}

export interface NewsListResponse {
  total: number;
  limit: number;
  offset: number;
  items: NewsArticleOut[];
}

export interface UserOut {
  id: number;
  name: string;
  email: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: UserOut;
}

export interface WatchlistOut {
  id: number;
  name: string;
  created_at: string;
  items: InstrumentSummary[];
}
