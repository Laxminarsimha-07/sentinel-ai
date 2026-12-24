"""Reusable FastAPI dependencies: database session and the logged-in user."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import InvalidTokenError, verify_token
from app.db.session import get_db
from app.models import Profile

# auto_error=False lets us return our own clear 401 message instead of a generic 403.
bearer_scheme = HTTPBearer(auto_error=False, description="Supabase access token")

DbSession = Annotated[AsyncSession, Depends(get_db)]


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> Profile:
    """Verify the Bearer token and return the user's profile (created on first login)."""
    if credentials is None:
        raise _unauthorized("Not authenticated")
    try:
        token_user = await verify_token(credentials.credentials)
    except InvalidTokenError as exc:
        raise _unauthorized(str(exc)) from exc

    # Insert the profile the first time we see this user; keep the email in sync afterwards.
    stmt = (
        insert(Profile)
        .values(id=token_user.id, email=token_user.email)
        .on_conflict_do_update(index_elements=[Profile.id], set_={"email": token_user.email})
        .returning(Profile)
    )
    profile = (await db.execute(stmt)).scalar_one()
    await db.commit()
    return profile


CurrentUser = Annotated[Profile, Depends(get_current_user)]
