"""APScheduler job — re-run initial_sync for every active tenant at 3 AM."""

from __future__ import annotations

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import get_settings
from app.db import credentials as credentials_db
from app.jobs import incremental_poll
from app.utils.logging import get_logger
from app.woocommerce.initial_sync import run_initial_sync

log = get_logger("jobs.daily_sync")

_scheduler: AsyncIOScheduler | None = None


async def run_daily_safety_sync() -> None:
    tenants = await credentials_db.list_active()
    log.info("daily sync starting", extra={"tenants": len(tenants)})
    for cred in tenants:
        tenant_id = cred["tenant_id"]
        try:
            total = await run_initial_sync(tenant_id)
            log.info(
                "daily sync ok",
                extra={"tenant_id": tenant_id, "products": total},
            )
        except Exception as exc:
            log.error(
                "daily sync failed for tenant",
                extra={"tenant_id": tenant_id, "error": str(exc)},
            )


def start_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    settings = get_settings()
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        run_daily_safety_sync,
        trigger=CronTrigger(
            hour=settings.daily_sync_hour,
            minute=settings.daily_sync_minute,
        ),
        id="daily_safety_sync",
        replace_existing=True,
    )
    incremental_poll.register(scheduler)
    scheduler.start()
    _scheduler = scheduler
    log.info(
        "scheduler started",
        extra={"hour": settings.daily_sync_hour, "minute": settings.daily_sync_minute},
    )
    return scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
