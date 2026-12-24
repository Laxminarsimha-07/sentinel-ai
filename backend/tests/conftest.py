"""Shared test setup.

Tests are hermetic: they NEVER use the values in your backend/.env.
- Unit tests need nothing at all.
- Tests marked `db` need a throwaway Postgres database. Set TEST_DATABASE_URL to run them;
  otherwise they are skipped. Never point TEST_DATABASE_URL at a database you care about:
  the tests delete all rows in it.
"""

import os
import time
import uuid

# ---- Test settings (set BEFORE the app is imported) --------------------------------------
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")
TEST_SUPABASE_URL = "https://test-project.supabase.co"
TEST_JWT_SECRET = "test-jwt-secret-that-is-long-enough-for-hs256"

os.environ["DATABASE_URL"] = TEST_DATABASE_URL or "postgresql+asyncpg://test:test@localhost:5432/test"
os.environ["SUPABASE_URL"] = TEST_SUPABASE_URL
os.environ["SUPABASE_JWT_SECRET"] = TEST_JWT_SECRET
os.environ["SUPABASE_PUBLISHABLE_KEY"] = ""
os.environ["ENCRYPTION_KEY"] = "yxwPNXu6c0fRfYcrWDRvjXHU_CIB2Tva1493FRMtgsk="
os.environ["ALLOW_PRIVATE_TARGETS"] = "false"
os.environ["GROQ_API_KEY"] = "server-groq-key-for-tests"
os.environ["GEMINI_API_KEY"] = ""
os.environ["RUN_WORKER_IN_API"] = "false"
os.environ["WORKER_CONCURRENCY"] = "3"
os.environ["LLM_RPM_LIMIT"] = "100000"  # rate limiting has its own tests

import jwt  # noqa: E402
import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db.session import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402


# ---- Helpers -----------------------------------------------------------------------------
def make_token(
    user_id: uuid.UUID | str | None = None,
    email: str = "user@example.com",
    *,
    expires_in: int = 3600,
    audience: str = "authenticated",
    issuer: str = f"{TEST_SUPABASE_URL}/auth/v1",
    secret: str = TEST_JWT_SECRET,
) -> str:
    """Create a token shaped like the ones Supabase issues (HS256 variant)."""
    now = int(time.time())
    claims = {
        "sub": str(user_id or uuid.uuid4()),
        "email": email,
        "aud": audience,
        "iss": issuer,
        "iat": now,
        "exp": now + expires_in,
        "role": "authenticated",
    }
    return jwt.encode(claims, secret, algorithm="HS256")


def auth_header(user_id: uuid.UUID, email: str = "user@example.com") -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(user_id, email)}"}


# ---- Fixtures ----------------------------------------------------------------------------
@pytest.fixture
async def client():
    """An HTTP client that calls the app in-process (no real server needed)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture(scope="session")
async def _schema():
    """Create all tables once per test run in the throwaway database."""
    if not TEST_DATABASE_URL:
        pytest.skip("Set TEST_DATABASE_URL to run database tests")
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
async def db_clean(_schema):
    """Empty every table before a database test so tests don't affect each other."""
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    async with engine.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    yield


@pytest.fixture
def user_a() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def user_b() -> uuid.UUID:
    return uuid.uuid4()
