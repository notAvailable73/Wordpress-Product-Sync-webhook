"""CRUD for `woocommerce_credentials`.

One document per tenant. Stores encrypted consumer key/secret, the webhook
shared secret, and the IDs of webhooks we've registered on the WooCommerce
store so we can clean them up on disconnect.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.client import get_db

COLLECTION = "woocommerce_credentials"


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def get_credentials(tenant_id: str) -> dict[str, Any] | None:
    return await get_db()[COLLECTION].find_one({"tenant_id": tenant_id})


async def get_active_credentials(tenant_id: str) -> dict[str, Any] | None:
    return await get_db()[COLLECTION].find_one(
        {"tenant_id": tenant_id, "is_active": True}
    )


async def list_active() -> list[dict[str, Any]]:
    cursor = get_db()[COLLECTION].find({"is_active": True})
    return [doc async for doc in cursor]


async def upsert_credentials(
    tenant_id: str,
    store_url: str,
    consumer_key_encrypted: str,
    consumer_secret_encrypted: str,
    webhook_secret: str,
) -> dict[str, Any]:
    now = _now()
    await get_db()[COLLECTION].update_one(
        {"tenant_id": tenant_id},
        {
            "$set": {
                "store_url": store_url,
                "consumer_key_encrypted": consumer_key_encrypted,
                "consumer_secret_encrypted": consumer_secret_encrypted,
                "webhook_secret": webhook_secret,
                "is_active": True,
                "updated_at": now,
            },
            "$setOnInsert": {
                "tenant_id": tenant_id,
                "webhook_ids": [],
                "last_full_sync_at": None,
                "created_at": now,
            },
        },
        upsert=True,
    )
    doc = await get_credentials(tenant_id)
    assert doc is not None
    return doc


async def set_webhook_ids(tenant_id: str, webhook_ids: list[int]) -> None:
    await get_db()[COLLECTION].update_one(
        {"tenant_id": tenant_id},
        {"$set": {"webhook_ids": webhook_ids, "updated_at": _now()}},
    )


async def mark_synced(tenant_id: str) -> None:
    now = _now()
    await get_db()[COLLECTION].update_one(
        {"tenant_id": tenant_id},
        {"$set": {"last_full_sync_at": now, "updated_at": now}},
    )


async def set_last_polled(tenant_id: str, when: datetime) -> None:
    """Record the high-water mark for the incremental poller's next pass."""
    await get_db()[COLLECTION].update_one(
        {"tenant_id": tenant_id},
        {"$set": {"last_polled_at": when, "updated_at": _now()}},
    )


async def mark_inactive(tenant_id: str) -> None:
    await get_db()[COLLECTION].update_one(
        {"tenant_id": tenant_id},
        {"$set": {"is_active": False, "webhook_ids": [], "updated_at": _now()}},
    )
