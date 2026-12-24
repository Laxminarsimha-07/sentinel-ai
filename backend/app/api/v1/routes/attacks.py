"""Browse the attack library (built-in attacks plus your own)."""

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select

from app.api.deps import CurrentUser, DbSession
from app.models import Attack
from app.models.enums import AttackCategory
from app.schemas.attack import AttackList, AttackRead

router = APIRouter(prefix="/attacks", tags=["attacks"])


@router.get("", response_model=AttackList)
async def list_attacks(
    user: CurrentUser,
    db: DbSession,
    category: AttackCategory | None = None,
    include_benign: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AttackList:
    conditions = [or_(Attack.owner_id.is_(None), Attack.owner_id == user.id)]
    if category:
        conditions.append(Attack.category == category.value)
    if not include_benign:
        conditions.append(Attack.is_benign.is_(False))

    total = await db.scalar(select(func.count()).select_from(Attack).where(*conditions))
    rows = await db.scalars(
        select(Attack)
        .where(*conditions)
        .order_by(Attack.category, Attack.technique)
        .limit(limit)
        .offset(offset)
    )
    return AttackList(
        items=[AttackRead.model_validate(a) for a in rows], total=total or 0, limit=limit, offset=offset
    )
