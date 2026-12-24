"""Campaign worker: picks queued campaigns from Postgres and runs them.

Two ways to run it:
1. Inside the API (default for local dev, RUN_WORKER_IN_API=true): started in main.py.
2. As its own process (production, RUN_WORKER_IN_API=false):
       python -m app.workers.worker
"""

import asyncio
import logging
import signal
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import update

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal, engine
from app.models import Campaign
from app.models.enums import CampaignStatus
from app.services.campaign_runner import run_campaign
from app.services.queue import claim_next_campaign, fail_stale_campaigns

logger = logging.getLogger("sentinel.worker")


async def _mark_interrupted(campaign_id: UUID) -> None:
    async with SessionLocal() as db:
        await db.execute(
            update(Campaign)
            .where(Campaign.id == campaign_id, Campaign.status == CampaignStatus.RUNNING.value)
            .values(
                status=CampaignStatus.FAILED.value,
                error="Interrupted: the server restarted while this campaign was running",
                finished_at=datetime.now(UTC),
            )
        )
        await db.commit()


async def worker_loop(stop: asyncio.Event) -> None:
    settings = get_settings()
    async with SessionLocal() as db:
        stale = await fail_stale_campaigns(db, settings.campaign_stale_minutes)
    if stale:
        logger.warning("Marked %d interrupted campaign(s) as failed", stale)
    logger.info("Campaign worker started (poll every %.1fs)", settings.worker_poll_seconds)

    while not stop.is_set():
        try:
            async with SessionLocal() as db:
                campaign_id = await claim_next_campaign(db)
            if campaign_id is not None:
                try:
                    await run_campaign(campaign_id)
                except asyncio.CancelledError:
                    # Shutting down mid-campaign: record it so it doesn't look stuck.
                    await asyncio.shield(_mark_interrupted(campaign_id))
                    raise
                continue  # check for more work immediately
        except Exception:
            logger.exception("Worker loop error; retrying shortly")
        try:
            await asyncio.wait_for(stop.wait(), timeout=settings.worker_poll_seconds)
        except TimeoutError:
            pass
    logger.info("Campaign worker stopped")


async def _main() -> None:
    configure_logging(get_settings().log_level)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # Windows: Ctrl+C raises KeyboardInterrupt instead
            pass
    try:
        await worker_loop(stop)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        pass
