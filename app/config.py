"""Application settings loaded from environment / .env."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # MongoDB
    mongodb_uri: str = Field(alias="MONGODB_URI")
    mongodb_db_name: str = Field(default="customer_support", alias="MONGODB_DB_NAME")

    # Encryption
    encryption_key: str = Field(alias="ENCRYPTION_KEY")

    # Server
    public_base_url: str = Field(alias="PUBLIC_BASE_URL")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")

    # Daily safety sync
    daily_sync_hour: int = Field(default=3, alias="DAILY_SYNC_HOUR")
    daily_sync_minute: int = Field(default=0, alias="DAILY_SYNC_MINUTE")

    # Incremental poller — drains WC changes via REST as a webhook-independent
    # source of truth. 60s matches what mature commercial Woo syncs use.
    poll_interval_seconds: int = Field(default=60, alias="POLL_INTERVAL_SECONDS")

    # Logging
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # Frontend / dev endpoints
    frontend_origins: str = Field(default="http://localhost:5173", alias="FRONTEND_ORIGINS")
    enable_dev_endpoints: bool = Field(default=False, alias="ENABLE_DEV_ENDPOINTS")

    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
