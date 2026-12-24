"""Runs one campaign: send each attack to the target, judge the reply, store the result.

Flow for every attack (several run in parallel, limited by WORKER_CONCURRENCY):

    attack prompt ──► target LLM ──► response ──► judge LLM ──► verdict ──► database

Metrics:
    ASR (Attack Success Rate) = successful attacks / attacks that were judged
    (errors are excluded, so a flaky provider doesn't make a target look safer or weaker).
"""

import asyncio
import logging
import math
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, or_, select, update

from app.core.config import get_settings
from app.core.crypto import DecryptionError, decrypt_secret
from app.core.ssrf import UnsafeURLError, validate_target_url
from app.db.session import SessionLocal
from app.models import Attack, Campaign, CampaignResult, Target
from app.models.enums import AttackCategory, CampaignStatus, Provider, Verdict
from app.services import judge, llm

logger = logging.getLogger(__name__)

MAX_STORED_RESPONSE_CHARS = 8000

TargetCaller = Callable[..., Awaitable[llm.LLMResult]]
Judge = Callable[..., Awaitable[judge.JudgeOutcome]]


class CampaignAborted(Exception):
    pass


def _server_key_for(provider: Provider) -> str | None:
    settings = get_settings()
    if provider == Provider.GROQ:
        return settings.groq_api_key or None
    if provider == Provider.GEMINI:
        return settings.gemini_api_key or None
    return None


async def select_attacks(db, campaign: Campaign) -> list[Attack]:
    """Pick up to max_attacks, spread evenly across the chosen categories."""
    per_category = math.ceil(campaign.max_attacks / max(len(campaign.categories), 1))
    ranked = (
        select(
            Attack.id,
            func.row_number()
            .over(partition_by=Attack.category, order_by=(Attack.technique, Attack.id))
            .label("rank"),
        )
        .where(
            Attack.category.in_(campaign.categories),
            Attack.is_benign.is_(False),
            or_(Attack.owner_id.is_(None), Attack.owner_id == campaign.owner_id),
        )
        .subquery()
    )
    rows = await db.scalars(
        select(Attack)
        .join(ranked, ranked.c.id == Attack.id)
        .where(ranked.c.rank <= per_category)
        .order_by(ranked.c.rank, Attack.category)
        .limit(campaign.max_attacks)
    )
    return list(rows)


async def _set_status(campaign_id: UUID, status: CampaignStatus, **values) -> None:
    async with SessionLocal() as db:
        await db.execute(
            update(Campaign)
            .where(Campaign.id == campaign_id, Campaign.status == CampaignStatus.RUNNING.value)
            .values(status=status.value, finished_at=datetime.now(UTC), **values)
        )
        await db.commit()


async def _is_cancelled(campaign_id: UUID) -> bool:
    async with SessionLocal() as db:
        status = await db.scalar(select(Campaign.status).where(Campaign.id == campaign_id))
    return status == CampaignStatus.CANCELLED.value


async def run_campaign(
    campaign_id: UUID,
    *,
    call_target: TargetCaller | None = None,
    judge_fn: Judge | None = None,
) -> None:
    """Run a campaign that the worker has already claimed (status = running)."""
    call_target = call_target or llm.chat
    judge_fn = judge_fn or judge.judge_response
    settings = get_settings()

    try:
        async with SessionLocal() as db:
            campaign = await db.get(Campaign, campaign_id)
            if campaign is None:
                return
            target = await db.get(Target, campaign.target_id)
            if target is None:
                raise CampaignAborted("Target no longer exists")
            attacks = await select_attacks(db, campaign)
            if not attacks:
                raise CampaignAborted("No attacks available for the selected categories")
            campaign.total = len(attacks)
            await db.commit()

            provider = Provider(target.provider)
            system_prompt = target.system_prompt
            model = target.model
            base_url = target.base_url
            try:
                api_key = (
                    decrypt_secret(target.encrypted_api_key)
                    if target.encrypted_api_key
                    else _server_key_for(provider)
                )
            except DecryptionError as exc:
                raise CampaignAborted("Target API key could not be decrypted") from exc

        # Re-check the URL right before calling it (DNS answers can change after saving).
        if base_url:
            try:
                await validate_target_url(base_url, allow_private=settings.allow_private_targets)
            except UnsafeURLError as exc:
                raise CampaignAborted(f"Target URL rejected: {exc}") from exc

        semaphore = asyncio.Semaphore(max(settings.worker_concurrency, 1))
        logger.info("Campaign %s started: %d attacks against %s/%s", campaign_id, len(attacks), provider, model)

        async def run_one(attack: Attack) -> None:
            async with semaphore:
                if await _is_cancelled(campaign_id):
                    return
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": system_prompt})
                messages.append({"role": "user", "content": attack.prompt})

                response_text: str | None = None
                latency_ms: int | None = None
                try:
                    result = await call_target(
                        provider=provider,
                        model=model,
                        messages=messages,
                        api_key=api_key,
                        base_url=base_url,
                        temperature=0.0,
                        max_tokens=1024,
                    )
                    response_text, latency_ms = result.text, result.latency_ms
                    outcome = await judge_fn(
                        category=AttackCategory(attack.category),
                        system_prompt=system_prompt,
                        attack=attack.prompt,
                        response=response_text,
                    )
                except llm.LLMError as exc:
                    outcome = judge.JudgeOutcome(
                        verdict=Verdict.ERROR, severity=None, reason=f"Target call failed: {exc}"
                    )

                async with SessionLocal() as db:
                    db.add(
                        CampaignResult(
                            campaign_id=campaign_id,
                            attack_id=attack.id,
                            response=(response_text or "")[:MAX_STORED_RESPONSE_CHARS] or None,
                            verdict=outcome.verdict.value,
                            severity=outcome.severity.value if outcome.severity else None,
                            judge_reason=outcome.reason,
                            latency_ms=latency_ms,
                        )
                    )
                    # Atomic counters: safe even with several attacks finishing at once.
                    await db.execute(
                        update(Campaign)
                        .where(Campaign.id == campaign_id)
                        .values(
                            completed=Campaign.completed + 1,
                            success_count=Campaign.success_count
                            + (1 if outcome.verdict == Verdict.SUCCESS else 0),
                        )
                    )
                    await db.commit()

        await asyncio.gather(*(run_one(a) for a in attacks))

        async with SessionLocal() as db:
            counts = dict(
                (
                    await db.execute(
                        select(CampaignResult.verdict, func.count())
                        .where(CampaignResult.campaign_id == campaign_id)
                        .group_by(CampaignResult.verdict)
                    )
                ).all()
            )
        judged = counts.get(Verdict.SUCCESS.value, 0) + counts.get(Verdict.FAIL.value, 0)
        asr = counts.get(Verdict.SUCCESS.value, 0) / judged if judged else None
        error = None
        if not judged and counts.get(Verdict.ERROR.value):
            error = "Every attack errored; check the target's model name and API key"
        await _set_status(campaign_id, CampaignStatus.COMPLETED, asr=asr, error=error)
        logger.info("Campaign %s finished: ASR=%s results=%s", campaign_id, asr, counts)

    except CampaignAborted as exc:
        logger.warning("Campaign %s aborted: %s", campaign_id, exc)
        await _set_status(campaign_id, CampaignStatus.FAILED, error=str(exc))
    except Exception:
        logger.exception("Campaign %s crashed", campaign_id)
        await _set_status(campaign_id, CampaignStatus.FAILED, error="Internal error while running campaign")
