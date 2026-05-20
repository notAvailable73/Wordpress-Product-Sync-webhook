"""One-time script to create indexes on the new collections.

Run with:
    uv run python -m app.scripts.create_indexes
"""

from __future__ import annotations

import asyncio

from pymongo import ASCENDING, DESCENDING, IndexModel, TEXT
from pymongo.errors import CollectionInvalid

from app.db.client import get_db
from app.utils.logging import get_logger

log = get_logger("scripts.create_indexes")


async def main() -> None:
    db = get_db()

    cred_indexes = await db.woocommerce_credentials.create_indexes([
        IndexModel([("tenant_id", ASCENDING)], unique=True, name="uniq_tenant_id"),
    ])
    log.info("created woocommerce_credentials indexes", extra={"indexes": cred_indexes})

    product_indexes = await db.products.create_indexes([
        IndexModel(
            [("tenant_id", ASCENDING), ("product_id", ASCENDING)],
            unique=True,
            name="uniq_tenant_product",
        ),
        IndexModel([("tenant_id", ASCENDING)], name="tenant_id"),
        IndexModel([("name", TEXT)], name="name_text"),
    ])
    log.info("created products indexes", extra={"indexes": product_indexes})

    # Capped collection for webhook events — self-truncating, tailable.
    try:
        await db.create_collection(
            "webhook_events",
            capped=True,
            size=10_000_000,  # ~10MB
            max=10_000,
        )
        log.info("created capped webhook_events collection")
    except CollectionInvalid:
        # An uncapped collection can be silently created by the first insert
        # (e.g. record_event running before this script). Tailable cursors
        # require the collection to actually be capped — verify it is.
        stats = await db.command("collStats", "webhook_events")
        if not stats.get("capped"):
            raise RuntimeError(
                "webhook_events exists but is not capped. Drop it (data loss) "
                "or run convertToCapped, then re-run this script."
            )
        log.info("webhook_events collection already exists and is capped; skipping create")

    event_indexes = await db.webhook_events.create_indexes([
        IndexModel(
            [("tenant_id", ASCENDING), ("received_at", DESCENDING)],
            name="tenant_received_at",
        ),
    ])
    log.info("created webhook_events indexes", extra={"indexes": event_indexes})


if __name__ == "__main__":
    asyncio.run(main())
