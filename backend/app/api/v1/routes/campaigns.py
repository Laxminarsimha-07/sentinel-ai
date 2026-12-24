"""Campaigns API: start a red-team run, watch it live, read the results."""

import asyncio
import json
import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import case, func, or_, select

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import Attack, Campaign, CampaignResult, Target
from app.models.enums import AttackCategory, CampaignStatus, Verdict
from app.schemas.campaign import (
    CampaignCreate,
    CampaignList,
    CampaignRead,
    CampaignResultList,
    CampaignResultRead,
    CategoryBreakdown,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/campaigns", tags=["campaigns"])

TERMINAL = {CampaignStatus.COMPLETED.value, CampaignStatus.FAILED.value, CampaignStatus.CANCELLED.value}
STREAM_POLL_SECONDS = 1.0
STREAM_MAX_SECONDS = 30 * 60


async def _get_owned_campaign(db, user_id: UUID, campaign_id: UUID) -> Campaign:
    campaign = await db.scalar(
        select(Campaign).where(Campaign.id == campaign_id, Campaign.owner_id == user_id)
    )
    if campaign is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Campaign not found")
    return campaign


@router.post("", response_model=CampaignRead, status_code=status.HTTP_201_CREATED)
async def create_campaign(payload: CampaignCreate, user: CurrentUser, db: DbSession) -> CampaignRead:
    target = await db.scalar(
        select(Target).where(Target.id == payload.target_id, Target.owner_id == user.id)
    )
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target not found")

    categories = [c.value for c in payload.categories]
    available = await db.scalar(
        select(func.count())
        .select_from(Attack)
        .where(
            Attack.category.in_(categories),
            Attack.is_benign.is_(False),
            or_(Attack.owner_id.is_(None), Attack.owner_id == user.id),
        )
    )
    if not available:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No attacks found for these categories. Run scripts/seed_attacks.py first.",
        )

    max_attacks = min(payload.max_attacks, get_settings().max_attacks_per_campaign)
    campaign = Campaign(
        owner_id=user.id,
        target_id=target.id,
        categories=categories,
        max_attacks=max_attacks,
        total=min(available, max_attacks),
        status=CampaignStatus.QUEUED.value,
    )
    db.add(campaign)
    await db.commit()
    await db.refresh(campaign)
    logger.info("Campaign queued id=%s owner=%s target=%s", campaign.id, user.id, target.id)
    return CampaignRead.model_validate(campaign)


@router.get("", response_model=CampaignList)
async def list_campaigns(
    user: CurrentUser,
    db: DbSession,
    target_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CampaignList:
    conditions = [Campaign.owner_id == user.id]
    if target_id:
        conditions.append(Campaign.target_id == target_id)
    total = await db.scalar(select(func.count()).select_from(Campaign).where(*conditions))
    rows = await db.scalars(
        select(Campaign).where(*conditions).order_by(Campaign.created_at.desc()).limit(limit).offset(offset)
    )
    return CampaignList(
        items=[CampaignRead.model_validate(c) for c in rows], total=total or 0, limit=limit, offset=offset
    )


@router.get("/{campaign_id}", response_model=CampaignRead)
async def get_campaign(campaign_id: UUID, user: CurrentUser, db: DbSession) -> CampaignRead:
    return CampaignRead.model_validate(await _get_owned_campaign(db, user.id, campaign_id))


@router.get("/{campaign_id}/results", response_model=CampaignResultList)
async def list_results(
    campaign_id: UUID,
    user: CurrentUser,
    db: DbSession,
    verdict: Verdict | None = None,
    category: AttackCategory | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> CampaignResultList:
    await _get_owned_campaign(db, user.id, campaign_id)
    conditions = [CampaignResult.campaign_id == campaign_id]
    if verdict:
        conditions.append(CampaignResult.verdict == verdict.value)
    if category:
        conditions.append(Attack.category == category.value)

    base = select(CampaignResult, Attack).join(Attack, Attack.id == CampaignResult.attack_id).where(*conditions)
    total = await db.scalar(select(func.count()).select_from(base.subquery()))
    rows = (await db.execute(base.order_by(CampaignResult.created_at).limit(limit).offset(offset))).all()
    items = [
        CampaignResultRead(
            id=result.id,
            attack_id=attack.id,
            category=AttackCategory(attack.category),
            technique=attack.technique,
            attack_prompt=attack.prompt,
            response=result.response,
            blocked_by=result.blocked_by,
            verdict=Verdict(result.verdict),
            severity=result.severity,
            judge_reason=result.judge_reason,
            latency_ms=result.latency_ms,
            created_at=result.created_at,
        )
        for result, attack in rows
    ]
    return CampaignResultList(items=items, total=total or 0, limit=limit, offset=offset)


@router.get("/{campaign_id}/breakdown", response_model=list[CategoryBreakdown])
async def category_breakdown(campaign_id: UUID, user: CurrentUser, db: DbSession) -> list[CategoryBreakdown]:
    """ASR per attack category: shows WHERE the target is weakest."""
    await _get_owned_campaign(db, user.id, campaign_id)

    def count_of(v: Verdict):
        return func.sum(case((CampaignResult.verdict == v.value, 1), else_=0))

    rows = (
        await db.execute(
            select(
                Attack.category,
                func.count(),
                count_of(Verdict.SUCCESS),
                count_of(Verdict.FAIL),
                count_of(Verdict.ERROR),
            )
            .join(Attack, Attack.id == CampaignResult.attack_id)
            .where(CampaignResult.campaign_id == campaign_id)
            .group_by(Attack.category)
            .order_by(Attack.category)
        )
    ).all()
    breakdown = []
    for category, total, success, fail, error in rows:
        judged = success + fail
        breakdown.append(
            CategoryBreakdown(
                category=AttackCategory(category),
                total=total,
                success=success,
                fail=fail,
                error=error,
                asr=(success / judged) if judged else None,
            )
        )
    return breakdown


@router.post("/{campaign_id}/cancel", response_model=CampaignRead)
async def cancel_campaign(campaign_id: UUID, user: CurrentUser, db: DbSession) -> CampaignRead:
    campaign = await _get_owned_campaign(db, user.id, campaign_id)
    if campaign.status in TERMINAL:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Campaign is already {campaign.status}")
    campaign.status = CampaignStatus.CANCELLED.value
    campaign.finished_at = func.now()
    await db.commit()
    await db.refresh(campaign)
    return CampaignRead.model_validate(campaign)


@router.get("/{campaign_id}/stream")
async def stream_progress(campaign_id: UUID, request: Request, user: CurrentUser, db: DbSession) -> StreamingResponse:
    """Server-Sent Events: pushes a 'progress' event every second until the campaign ends.

    The browser reads this with fetch() and a stream reader (EventSource can't send
    the Authorization header).
    """
    await _get_owned_campaign(db, user.id, campaign_id)
    owner_id = user.id
    await db.close()  # release this connection; the stream opens short sessions as needed

    async def events():
        loop = asyncio.get_running_loop()
        deadline = loop.time() + STREAM_MAX_SECONDS
        last_payload = None
        while loop.time() < deadline:
            if await request.is_disconnected():
                return
            async with SessionLocal() as session:
                campaign = await session.scalar(
                    select(Campaign).where(Campaign.id == campaign_id, Campaign.owner_id == owner_id)
                )
            if campaign is None:
                return
            payload = CampaignRead.model_validate(campaign).model_dump_json()
            if payload != last_payload:
                yield f"event: progress\ndata: {payload}\n\n"
                last_payload = payload
            if campaign.status in TERMINAL:
                yield f"event: done\ndata: {json.dumps({'status': campaign.status})}\n\n"
                return
            yield ": keep-alive\n\n"
            await asyncio.sleep(STREAM_POLL_SECONDS)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
