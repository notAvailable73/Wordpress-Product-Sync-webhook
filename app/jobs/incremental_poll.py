"""Incremental poller — the webhook-independent source of truth.

Webhooks are an optimisation: they reduce the latency between a change on
the WooCommerce store and the moment we see it. But they aren't reliable
enough to be the only mechanism — they depend on the customer's WP-cron
running, Action Scheduler draining, REST routes being loaded during
delivery, and the public delivery URL being reachable. Any of those can
break without the customer noticing.

This job sidesteps every one of those by periodically asking each
tenant's store, via the same REST credentials we use for initial sync,
"anything changed since I last looked?". Webhooks still fire when they
work (and arrive faster), but correctness no longer depends on them.

Behaviour:
- Runs every `poll_interval_seconds` (default 60s).
- For each active tenant, GETs products modified since `last_polled_at`
  and upserts each one. The product upsert is idempotent so overlap
  with webhook deliveries is harmless.
- Advances `last_polled_at` to the moment the poll started (not when it
  finished), so we don't skip changes made during the poll itself.
- On first run for a tenant (no `last_polled_at` recorded), looks
  back `poll_interval_seconds * 2` to bound the catch-up window.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.config import get_settings
from app.db import credentials as credentials_db
from app.db import products as products_db
from app.utils.encryption import decrypt
from app.utils.logging import get_logger
from app.woocommerce.client import WooClient

log = get_logger("jobs.incremental_poll")

# Bound how much we'll pull in one tick even if a long backlog exists,
# so a tenant that was offline for a while doesn't blow the request out.
_MAX_PER_PAGE = 100


def _iso(when: datetime) -> str:
    # WC REST API accepts ISO 8601; force UTC + drop microseconds for
    # cleaner logs and to match what WC's own modified_at strings look like.
    return when.astimezone(timezone.utc).replace(microsecond=0).isoformat()


async def _poll_tenant(cred: dict[str, Any], settings_poll_interval: int) -> None:
    tenant_id = cred["tenant_id"]

    now = datetime.now(timezone.utc)
    last_polled = cred.get("last_polled_at")
    if last_polled is None:
        # New tenant or first-ever poll — only look slightly back so we
        # don't accidentally re-sync the whole catalog (initial_sync
        # already handled that at connect time).
        cutoff = now - timedelta(seconds=settings_poll_interval * 2)
    else:
        if last_polled.tzinfo is None:
            last_polled = last_polled.replace(tzinfo=timezone.utc)
        cutoff = last_polled

    consumer_key = decrypt(cred["consumer_key_encrypted"])
    consumer_secret = decrypt(cred["consumer_secret_encrypted"])

    total = 0
    async with WooClient(cred["store_url"], consumer_key, consumer_secret) as woo:
        page = 1
        while True:
            response = await woo.get(
                "products",
                params={
                    "per_page": _MAX_PER_PAGE,
                    "page": page,
                    "modified_after": _iso(cutoff),
                    "orderby": "modified",
                    "order": "asc",
                    "status": "any",
                },
            )
            batch = response.json() or []
            for product in batch:
                await products_db.upsert_product(tenant_id, product)
            total += len(batch)
            if len(batch) < _MAX_PER_PAGE:
                break
            page += 1

    await credentials_db.set_last_polled(tenant_id, now)

    if total:
        log.info(
            "poll picked up changes",
            extra={"tenant_id": tenant_id, "products": total, "since": _iso(cutoff)},
        )


async def run_incremental_poll() -> None:
    settings = get_settings()
    tenants = await credentials_db.list_active()
    for cred in tenants:
        try:
            await _poll_tenant(cred, settings.poll_interval_seconds)
        except Exception as exc:
            log.warning(
                "poll failed for tenant",
                extra={"tenant_id": cred.get("tenant_id"), "error": str(exc)},
            )


def register(scheduler: AsyncIOScheduler) -> None:
    settings = get_settings()
    scheduler.add_job(
        run_incremental_poll,
        trigger=IntervalTrigger(seconds=settings.poll_interval_seconds),
        id="incremental_poll",
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    log.info(
        "incremental poller scheduled",
        extra={"interval_seconds": settings.poll_interval_seconds},
    )
