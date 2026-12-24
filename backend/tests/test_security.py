"""Token verification tests (no database needed)."""

import time
import uuid

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app.core import security
from app.core.security import InvalidTokenError, verify_token
from tests.conftest import TEST_SUPABASE_URL, make_token


async def test_valid_hs256_token():
    user_id = uuid.uuid4()
    user = await verify_token(make_token(user_id, "a@example.com"))
    assert user.id == user_id
    assert user.email == "a@example.com"


@pytest.mark.parametrize(
    ("token_kwargs", "message"),
    [
        ({"expires_in": -10}, "Token has expired"),
        ({"audience": "anon"}, "Invalid token"),
        ({"issuer": "https://evil.example.com/auth/v1"}, "Invalid token"),
        ({"secret": "a-different-secret-that-is-also-long-enough"}, "Invalid token"),
    ],
)
async def test_rejected_hs256_tokens(token_kwargs, message):
    with pytest.raises(InvalidTokenError, match=message):
        await verify_token(make_token(**token_kwargs))


async def test_garbage_token_is_rejected():
    with pytest.raises(InvalidTokenError, match="Malformed token"):
        await verify_token("not-a-jwt")


async def test_unsigned_token_is_rejected():
    """The classic 'alg: none' attack must never be accepted."""
    now = int(time.time())
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "email": "x@example.com", "aud": "authenticated",
         "iss": f"{TEST_SUPABASE_URL}/auth/v1", "exp": now + 60},
        key=None,
        algorithm="none",
    )
    with pytest.raises(InvalidTokenError, match="Unsupported token signing method"):
        await verify_token(token)


async def test_es256_token_verified_with_jwks(monkeypatch):
    """New Supabase projects sign with ES256; we verify with the public key from JWKS."""
    private_key = ec.generate_private_key(ec.SECP256R1())

    class FakeSigningKey:
        key = private_key.public_key()

    class FakeJwksClient:
        def get_signing_key_from_jwt(self, _token):
            return FakeSigningKey()

    monkeypatch.setattr(security, "_jwks_client", lambda: FakeJwksClient())

    user_id = uuid.uuid4()
    now = int(time.time())
    token = jwt.encode(
        {"sub": str(user_id), "email": "es@example.com", "aud": "authenticated",
         "iss": f"{TEST_SUPABASE_URL}/auth/v1", "iat": now, "exp": now + 60},
        private_key,
        algorithm="ES256",
        headers={"kid": "test-key"},
    )
    user = await verify_token(token)
    assert user.id == user_id

    # A token signed by a different key must fail.
    other_key = ec.generate_private_key(ec.SECP256R1())
    forged = jwt.encode(
        {"sub": str(user_id), "email": "es@example.com", "aud": "authenticated",
         "iss": f"{TEST_SUPABASE_URL}/auth/v1", "exp": now + 60},
        other_key,
        algorithm="ES256",
        headers={"kid": "test-key"},
    )
    with pytest.raises(InvalidTokenError):
        await verify_token(forged)


async def test_protected_route_without_token_returns_401(client):
    response = await client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"


async def test_protected_route_with_bad_token_returns_401(client):
    response = await client.get("/api/v1/me", headers={"Authorization": "Bearer nope"})
    assert response.status_code == 401
