"""Application settings, loaded from environment variables or backend/.env."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "SentinelAI API"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = Field(..., description="SQLAlchemy async URL (postgresql+asyncpg://...)")

    # Stored as a plain comma-separated string so it is easy to set in any host's dashboard.
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them (cached)."""
    return Settings()
