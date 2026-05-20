"""READ-ONLY access to the `tenants` collection (the plan's `tenant_info`).

Tenant IDs are string slugs stored as `_id` (e.g. "solestyle", "errumbd").
This module must never insert, update, or delete documents here.
"""

from __future__ import annotations

from typing import Any

from app.db.client import get_db

COLLECTION = "tenants"


async def get_tenant(tenant_id: str) -> dict[str, Any] | None:
    return await get_db()[COLLECTION].find_one({"_id": tenant_id})


async def tenant_exists(tenant_id: str) -> bool:
    return await get_db()[COLLECTION].count_documents({"_id": tenant_id}, limit=1) > 0


async def list_tenants() -> list[dict[str, Any]]:
    cursor = get_db()[COLLECTION].find({}, projection={"_id": 1, "name": 1, "created_at": 1})
    return [doc async for doc in cursor]
