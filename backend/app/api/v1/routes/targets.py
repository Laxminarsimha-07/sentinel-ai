"""Targets API: create, list, read, update and delete the LLM endpoints a user tests.

Security rules applied here:
- Every query is filtered by owner_id, so users only ever see their own targets.
  Someone else's target returns 404 (we don't even reveal that it exists).
- API keys are encrypted before saving and never returned.
- base_url must pass the SSRF check.
"""

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.crypto import encrypt_secret
from app.core.ssrf import UnsafeURLError, validate_target_url
from app.models import Target
from app.models.enums import Provider
from app.schemas.target import (
    TargetCreate,
    TargetList,
    TargetRead,
    TargetUpdate,
    check_base_url,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/targets", tags=["targets"])


def _unprocessable(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=detail)


async def _safe_base_url(url: str | None) -> str | None:
    if url is None:
        return None
    try:
        return await validate_target_url(url, allow_private=get_settings().allow_private_targets)
    except UnsafeURLError as exc:
        raise _unprocessable(f"base_url rejected: {exc}") from exc


async def _get_owned_target(db: DbSession, user_id: UUID, target_id: UUID) -> Target:
    target = await db.scalar(
        select(Target).where(Target.id == target_id, Target.owner_id == user_id)
    )
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target not found")
    return target


@router.post("", response_model=TargetRead, status_code=status.HTTP_201_CREATED)
async def create_target(payload: TargetCreate, user: CurrentUser, db: DbSession) -> TargetRead:
    base_url = await _safe_base_url(str(payload.base_url) if payload.base_url else None)
    target = Target(
        owner_id=user.id,
        name=payload.name.strip(),
        provider=payload.provider.value,
        model=payload.model.strip(),
        base_url=base_url,
        system_prompt=payload.system_prompt,
        encrypted_api_key=(
            encrypt_secret(payload.api_key.get_secret_value()) if payload.api_key else None
        ),
    )
    db.add(target)
    await db.commit()
    await db.refresh(target)
    logger.info("Target created id=%s owner=%s provider=%s", target.id, user.id, target.provider)
    return TargetRead.model_validate(target)


@router.get("", response_model=TargetList)
async def list_targets(
    user: CurrentUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TargetList:
    owned = Target.owner_id == user.id
    total = await db.scalar(select(func.count()).select_from(Target).where(owned))
    rows = await db.scalars(
        select(Target).where(owned).order_by(Target.created_at.desc()).limit(limit).offset(offset)
    )
    return TargetList(
        items=[TargetRead.model_validate(t) for t in rows],
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.get("/{target_id}", response_model=TargetRead)
async def get_target(target_id: UUID, user: CurrentUser, db: DbSession) -> TargetRead:
    return TargetRead.model_validate(await _get_owned_target(db, user.id, target_id))


@router.patch("/{target_id}", response_model=TargetRead)
async def update_target(
    target_id: UUID, payload: TargetUpdate, user: CurrentUser, db: DbSession
) -> TargetRead:
    target = await _get_owned_target(db, user.id, target_id)
    sent = payload.model_fields_set  # only the fields the client actually sent

    for field in ("name", "model"):
        if field in sent:
            value = getattr(payload, field)
            if value is None:
                raise _unprocessable(f"{field} cannot be null")
            setattr(target, field, value.strip())
    if "system_prompt" in sent:
        target.system_prompt = payload.system_prompt or ""
    if "provider" in sent:
        if payload.provider is None:
            raise _unprocessable("provider cannot be null")
        target.provider = payload.provider.value
    if "base_url" in sent:
        target.base_url = await _safe_base_url(str(payload.base_url) if payload.base_url else None)

    # Re-check provider/base_url rules on the final combination.
    try:
        check_base_url(Provider(target.provider), target.base_url)
    except ValueError as exc:
        raise _unprocessable(str(exc)) from exc

    if "api_key" in sent:
        key = payload.api_key.get_secret_value() if payload.api_key else ""
        target.encrypted_api_key = encrypt_secret(key) if key else None

    await db.commit()
    await db.refresh(target)
    return TargetRead.model_validate(target)


@router.delete("/{target_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_target(target_id: UUID, user: CurrentUser, db: DbSession) -> Response:
    target = await _get_owned_target(db, user.id, target_id)
    await db.delete(target)
    await db.commit()
    logger.info("Target deleted id=%s owner=%s", target_id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
