"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Typed application settings for MarketPulse backend."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / "Madge.env"), str(ROOT_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = Field(default="MarketPulse")
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")

    # Security / JWT
    jwt_secret_key: str = Field(default="change-me-in-local-env-minimum-32-chars")
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_expire_minutes: int = Field(default=1440)

    # PostgreSQL & Redis
    database_url: str = Field(
        default="postgresql+psycopg://marketpulse:marketpulse_dev@localhost:5432/marketpulse"
    )
    redis_url: str = Field(default="redis://localhost:6379/0")

    # External Providers (kept strictly backend-side)
    finnhub_api_key: str = Field(default="")
    alpha_vantage_api_key: str = Field(default="")
    ecb_endpoint: str = Field(default="https://data-api.ecb.europa.eu/service/data")
    nse_mcp_cm_url: str = Field(default="https://mcp.nseindia.in/cmmkt/mcp")
    nse_mcp_bhavcopy_url: str = Field(default="https://mcp.nseindia.in/bhavcopy/cm/mcp")
    gdelt_doc_url: str = Field(default="https://api.gdeltproject.org/api/v2/doc/doc")

    # Scheduler
    scheduler_enabled: bool = Field(default=True)

    # HTTP Client defaults
    http_timeout_seconds: float = Field(default=15.0)
    http_max_retries: int = Field(default=3)

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
