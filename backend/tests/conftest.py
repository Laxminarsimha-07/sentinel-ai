"""Shared test fixtures."""

import os

# Tests never connect to a real database. This placeholder only satisfies the
# settings check, so tests run anywhere (your laptop, GitHub Actions) without a .env file.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture
async def client() -> AsyncClient:
    """An HTTP client that calls the app in-process (no real server needed)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
