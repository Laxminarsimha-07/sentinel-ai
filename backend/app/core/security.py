"""Verifying Supabase login tokens (JWTs).

When a user logs in, Supabase gives the browser a signed token. Every API request
sends it in the header:  Authorization: Bearer <token>

We check three things before trusting it:
1. The signature is valid (it was really issued by our Supabase project).
2. It has not expired.
3. It was issued for logged-in users (audience "authenticated") by our project (issuer).

Supabase projects sign tokens in one of two ways:
- Asymmetric keys (ES256/RS256, the default for new projects): we fetch the public keys
  from the project's JWKS endpoint and verify with them. No shared secret needed.
- Legacy shared secret (HS256): verified with SUPABASE_JWT_SECRET.
"""

from dataclasses import dataclass
from functools import lru_cache
from uuid import UUID

import jwt
from anyio import to_thread

from app.core.config import get_settings

ASYMMETRIC_ALGORITHMS = ["ES256", "RS256"]
AUDIENCE = "authenticated"


class InvalidTokenError(Exception):
    """Raised for any token problem. The message is safe to show to the client."""


@dataclass(frozen=True)
class TokenUser:
    id: UUID
    email: str


@lru_cache
def _jwks_client() -> jwt.PyJWKClient:
    # Keys are cached in memory, so Supabase is contacted rarely, not on every request.
    return jwt.PyJWKClient(get_settings().supabase_jwks_url, cache_keys=True, lifespan=3600)


def _decode(token: str) -> dict:
    settings = get_settings()
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Malformed token") from exc

    algorithm = header.get("alg")
    options = {"require": ["exp", "sub", "aud", "iss"]}

    try:
        if algorithm == "HS256":
            if not settings.supabase_jwt_secret:
                raise InvalidTokenError("Unsupported token signing method")
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience=AUDIENCE,
                issuer=settings.supabase_issuer,
                options=options,
            )
        if algorithm in ASYMMETRIC_ALGORITHMS:
            signing_key = _jwks_client().get_signing_key_from_jwt(token)
            return jwt.decode(
                token,
                signing_key.key,
                algorithms=ASYMMETRIC_ALGORITHMS,
                audience=AUDIENCE,
                issuer=settings.supabase_issuer,
                options=options,
            )
    except jwt.ExpiredSignatureError as exc:
        raise InvalidTokenError("Token has expired") from exc
    except jwt.PyJWKClientError as exc:
        raise InvalidTokenError("Could not verify token signing key") from exc
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Invalid token") from exc

    raise InvalidTokenError("Unsupported token signing method")


async def verify_token(token: str) -> TokenUser:
    """Verify a Supabase access token and return who it belongs to."""
    # Fetching JWKS uses blocking network I/O, so run it in a worker thread.
    claims = await to_thread.run_sync(_decode, token)
    try:
        user_id = UUID(claims["sub"])
    except (KeyError, ValueError) as exc:
        raise InvalidTokenError("Invalid token subject") from exc
    email = claims.get("email") or ""
    if not email:
        raise InvalidTokenError("Token has no email")
    return TokenUser(id=user_id, email=email)
