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
