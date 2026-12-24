"""A job queue built on Postgres (no Redis needed).

How it works:
- Creating a campaign inserts a row with status='queued'. That row IS the job.
- A worker claims the oldest queued campaign with:
      SELECT ... FOR UPDATE SKIP LOCKED
  FOR UPDATE locks the row; SKIP LOCKED makes other workers skip rows that are
  already locked instead of waiting. So two workers can never grab the same campaign,
  and you can run as many workers as you like.
- Claiming and switching to status='running' happen in one atomic statement.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Campaign
from app.models.enums import CampaignStatus


async def claim_next_campaign(db: AsyncSession) -> UUID | None:
    oldest_queued = (
        select(Campaign.id)
        .where(Campaign.status == CampaignStatus.QUEUED.value)
        .order_by(Campaign.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    claimed = await db.scalar(
        update(Campaign)
        .where(Campaign.id == oldest_queued)
        .values(status=CampaignStatus.RUNNING.value, started_at=func.now())  # database clock, like created_at
        .returning(Campaign.id)
    )
    await db.commit()
    return claimed


async def fail_stale_campaigns(db: AsyncSession, older_than_minutes: int) -> int:
    """Mark campaigns stuck in 'running' (e.g. the worker crashed) as failed."""
    cutoff = datetime.now(UTC) - timedelta(minutes=older_than_minutes)
    result = await db.execute(
        update(Campaign)
        .where(Campaign.status == CampaignStatus.RUNNING.value, Campaign.started_at < cutoff)
        .values(
            status=CampaignStatus.FAILED.value,
            error="Interrupted: the worker stopped before this campaign finished",
            finished_at=datetime.now(UTC),
        )
    )
    await db.commit()
    return result.rowcount or 0
