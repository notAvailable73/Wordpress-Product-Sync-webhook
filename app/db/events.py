"""CRUD + tail for the capped `webhook_events` collection.

Capped collection so it self-truncates; tailable-await cursors let us push
new events to SSE clients in near real time.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any, AsyncIterator

from bson import ObjectId
from pymongo.cursor import CursorType

from app.db.client import get_db

COLLECTION = "webhook_events"


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def record_event(
    tenant_id: str,
    topic: str | None,
    *,
    resource_id: Any = None,
    resource_name: str | None = None,
    action: str | None = None,
    status: str = "ok",
    error: str | None = None,
) -> None:
    doc = {
        "tenant_id": tenant_id,
        "topic": topic,
        "resource_id": resource_id,
        "resource_name": resource_name,
        "action": action,
        "status": status,
        "error": error,
        "received_at": _now(),
    }
    await get_db()[COLLECTION].insert_one(doc)


async def list_events(
    tenant_id: str,
    limit: int = 50,
    since: datetime | None = None,
) -> list[dict[str, Any]]:
    filt: dict[str, Any] = {"tenant_id": tenant_id}
    if since is not None:
        filt["received_at"] = {"$gt": since}
    cursor = (
        get_db()[COLLECTION]
        .find(filt)
        .sort("received_at", -1)
        .limit(limit)
    )
    return [doc async for doc in cursor]


async def tail_events(
    tenant_id: str,
    last_id: ObjectId | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Yield new events for the tenant as they arrive (tailable-await cursor).

    The capped collection must already exist; see `app.scripts.create_indexes`.
    """
    coll = get_db()[COLLECTION]
    filt: dict[str, Any] = {"tenant_id": tenant_id}
    if last_id is not None:
        filt["_id"] = {"$gt": last_id}

    while True:
        cursor = coll.find(filt, cursor_type=CursorType.TAILABLE_AWAIT)
        try:
            async for doc in cursor:
                yield doc
                filt["_id"] = {"$gt": doc["_id"]}
        finally:
            await cursor.close()
        # If the cursor died (collection was empty when opened, or got killed),
        # back off briefly and retry. Cancellation from the SSE generator
        # closing will surface here as CancelledError and propagate.
        await asyncio.sleep(1)
