"""Import every model here so Alembic and the app see all tables."""

from app.models.base import Base
from app.models.tables import (
    Attack,
    Campaign,
    CampaignResult,
    DefenseConfig,
    GuardApiKey,
    Profile,
    Target,
)

__all__ = [
    "Base",
    "Attack",
    "Campaign",
    "CampaignResult",
    "DefenseConfig",
    "GuardApiKey",
    "Profile",
    "Target",
]
