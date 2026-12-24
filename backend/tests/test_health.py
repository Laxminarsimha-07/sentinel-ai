"""Tests for the health endpoints."""

from app.db.session import get_db
from app.main import app


async def test_health_is_ok(client):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_every_response_has_request_id(client):
    response = await client.get("/api/v1/health")
    assert response.headers.get("X-Request-ID")


async def test_readiness_reports_database_down(client):
    """If the database query fails, readiness must return 503, not crash."""

    class BrokenSession:
        async def execute(self, *_args, **_kwargs):
            raise ConnectionError("database unreachable")

    async def broken_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_db
    try:
        response = await client.get("/api/v1/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "error"}


async def test_readiness_with_working_database(client):
    """Uses a fake session that succeeds, so this test needs no real database."""

    class FakeSession:
        async def execute(self, *_args, **_kwargs):
            return None

    async def ok_db():
        yield FakeSession()

    app.dependency_overrides[get_db] = ok_db
    try:
        response = await client.get("/api/v1/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


async def test_server_errors_keep_cors_headers(client):
    """Regression: a crash must still return CORS headers, or the browser reports a
    misleading CORS error and the frontend can't show what actually went wrong."""
    from app.api.deps import get_current_user

    async def crash():
        raise RuntimeError("database exploded")

    app.dependency_overrides[get_current_user] = crash
    try:
        response = await client.get("/api/v1/me", headers={"Origin": "http://localhost:3000"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "database exploded" not in response.text  # never leak internals
