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

    # --- Supabase Auth ---
    # Project URL, e.g. https://abcd.supabase.co (used to find the token signing keys).
    supabase_url: str = Field(..., description="Supabase project URL")
    # Only for older projects that sign tokens with a shared secret (HS256). Leave empty otherwise.
    supabase_jwt_secret: str = ""
    # Public "publishable"/anon key. Only used by scripts/get_token.py, never for verification.
    supabase_publishable_key: str = ""

    # --- Secrets at rest ---
    # Fernet key used to encrypt target API keys before they are stored in the database.
    encryption_key: str = Field(..., description="Fernet key (base64, 32 bytes)")

    # --- Target URL safety ---
    # Allow targets on localhost / private networks (e.g. Ollama on your laptop). Never in production.
    allow_private_targets: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def supabase_issuer(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1"

    @property
    def supabase_jwks_url(self) -> str:
        return f"{self.supabase_issuer}/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    """Read settings once and reuse them (cached)."""
    return Settings()
