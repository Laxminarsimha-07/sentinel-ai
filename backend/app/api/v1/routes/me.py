from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.schemas.profile import ProfileRead

router = APIRouter(tags=["profile"])


@router.get("/me", response_model=ProfileRead)
async def read_me(user: CurrentUser) -> ProfileRead:
    """Who am I? Also creates your profile on your first call."""
    return ProfileRead.model_validate(user)
