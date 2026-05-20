"""CRUD for the `products` collection.

Keyed by (tenant_id, product_id) where product_id is the WooCommerce numeric id.
All writes go through `upsert_product` so out-of-order webhooks are safe.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.db.client import get_db

COLLECTION = "products"

# WooCommerce product fields we project from the raw payload.
_PROJECTED_FIELDS = (
    "name",
    "slug",
    "sku",
    "price",
    "regular_price",
    "sale_price",
    "stock_quantity",
    "stock_status",
    "manage_stock",
    "description",
    "short_description",
    "categories",
    "images",
    "permalink",
    "status",
    "type",
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _project(payload: dict[str, Any]) -> dict[str, Any]:
    return {key: payload.get(key) for key in _PROJECTED_FIELDS}


async def upsert_product(tenant_id: str, payload: dict[str, Any]) -> None:
    product_id = payload.get("id")
    if product_id is None:
        raise ValueError("WooCommerce product payload missing `id`")

    now = _now()
    projected = _project(payload)

    await get_db()[COLLECTION].update_one(
        {"tenant_id": tenant_id, "product_id": product_id},
        {
            "$set": {
                **projected,
                "raw_payload": payload,
                "synced_at": now,
                "updated_at": now,
            },
            "$setOnInsert": {
                "tenant_id": tenant_id,
                "product_id": product_id,
                "created_at": now,
            },
        },
        upsert=True,
    )


async def delete_product(tenant_id: str, product_id: int) -> int:
    result = await get_db()[COLLECTION].delete_one(
        {"tenant_id": tenant_id, "product_id": product_id}
    )
    return result.deleted_count


async def count_for_tenant(tenant_id: str) -> int:
    return await get_db()[COLLECTION].count_documents({"tenant_id": tenant_id})


async def list_for_tenant(
    tenant_id: str,
    limit: int = 50,
    skip: int = 0,
    q: str | None = None,
) -> tuple[int, list[dict[str, Any]]]:
    """Return (total, items) for the tenant. If `q` is provided, use the text index."""
    coll = get_db()[COLLECTION]
    filt: dict[str, Any] = {"tenant_id": tenant_id}
    if q:
        filt["$text"] = {"$search": q}

    total = await coll.count_documents(filt)

    cursor = coll.find(filt).skip(skip).limit(limit)
    if q:
        cursor = cursor.sort([("score", {"$meta": "textScore"})])
    else:
        cursor = cursor.sort("updated_at", -1)

    items = [doc async for doc in cursor]
    return total, items
