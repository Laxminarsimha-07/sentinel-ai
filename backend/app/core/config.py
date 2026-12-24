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

    # --- LLM providers (server-side keys) ---
    # Used for the judge, and for targets that don't have their own key.
    groq_api_key: str = ""
    gemini_api_key: str = ""
    llm_timeout_seconds: float = 45.0
    # Max requests per minute we send to EACH model (per endpoint). Groq's free tier
    # allows about 10 RPM on some models; staying under it avoids 429 errors.
    llm_rpm_limit: int = 10

    # --- Judge ---
    judge_provider: str = "groq"  # groq | gemini | openai_compatible
    judge_model: str = "openai/gpt-oss-120b"
    # Only for judge_provider=openai_compatible: the endpoint and (optional) key to use.
    judge_base_url: str = ""
    judge_api_key: str = ""

    # --- Campaign worker ---
    # Run the background worker inside the API process (simple for local dev).
    # In production, set this to false and run `python -m app.workers.worker` separately.
    run_worker_in_api: bool = True
    worker_poll_seconds: float = 2.0
    # How many attacks run at the same time inside one campaign (keep low on free tiers).
    worker_concurrency: int = 2
    # A campaign "running" longer than this without finishing is considered interrupted.
    campaign_stale_minutes: int = 30
    max_attacks_per_campaign: int = 100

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
