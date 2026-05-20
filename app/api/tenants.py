"""Read endpoints used by the frontend prototype.

- GET /tenants                          — list tenants + connection status
- GET /tenants/{id}/products            — paginated product catalog
- GET /tenants/{id}/events              — recent webhook events
- GET /tenants/{id}/events/stream       — live SSE stream of new events
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Path, Query
from fastapi.responses import StreamingResponse

from app.db import credentials as credentials_db
from app.db import events as events_db
from app.db import products as products_db
from app.db import tenants as tenants_db
from app.utils.logging import get_logger

log = get_logger("api.tenants")

router = APIRouter(prefix="/tenants", tags=["tenants"])


def _isoformat(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    return None


def _first_image(images: Any) -> str | None:
    if isinstance(images, list) and images:
        first = images[0]
        if isinstance(first, dict):
            src = first.get("src")
            if isinstance(src, str):
                return src
    return None


@router.get("")
async def list_tenants() -> list[dict[str, Any]]:
    tenant_docs = await tenants_db.list_tenants()
    result: list[dict[str, Any]] = []
    for tdoc in tenant_docs:
        tenant_id = tdoc["_id"]
        creds = await credentials_db.get_credentials(tenant_id)
        product_count = await products_db.count_for_tenant(tenant_id)
        result.append(
            {
                "tenant_id": tenant_id,
                "name": tdoc.get("name") or tenant_id,
                "is_connected": bool(creds and creds.get("is_active")),
                "store_url": (creds or {}).get("store_url"),
                "product_count": product_count,
                "last_full_sync_at": _isoformat((creds or {}).get("last_full_sync_at")),
            }
        )
    return result


@router.get("/{tenant_id}/products")
async def list_products(
    tenant_id: str = Path(...),
    limit: int = Query(default=50, ge=1, le=200),
    skip: int = Query(default=0, ge=0),
    q: str | None = Query(default=None),
) -> dict[str, Any]:
    if not await tenants_db.tenant_exists(tenant_id):
        raise HTTPException(status_code=404, detail="tenant not found")

    total, docs = await products_db.list_for_tenant(tenant_id, limit=limit, skip=skip, q=q)
    items = [
        {
            "product_id": d.get("product_id"),
            "name": d.get("name"),
            "sku": d.get("sku"),
            "price": d.get("price"),
            "stock_status": d.get("stock_status"),
            "stock_quantity": d.get("stock_quantity"),
            "status": d.get("status"),
            "permalink": d.get("permalink"),
            "image": _first_image(d.get("images")),
            "updated_at": _isoformat(d.get("updated_at")),
        }
        for d in docs
    ]
    return {"tenant_id": tenant_id, "total": total, "items": items}


def _serialize_event(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": str(doc["_id"]) if "_id" in doc else None,
        "tenant_id": doc.get("tenant_id"),
        "topic": doc.get("topic"),
        "resource_id": doc.get("resource_id"),
        "resource_name": doc.get("resource_name"),
        "action": doc.get("action"),
        "status": doc.get("status"),
        "error": doc.get("error"),
        "received_at": _isoformat(doc.get("received_at")),
    }


@router.get("/{tenant_id}/events")
async def list_events(
    tenant_id: str = Path(...),
    limit: int = Query(default=50, ge=1, le=500),
    since: datetime | None = Query(default=None),
) -> list[dict[str, Any]]:
    if not await tenants_db.tenant_exists(tenant_id):
        raise HTTPException(status_code=404, detail="tenant not found")
    docs = await events_db.list_events(tenant_id, limit=limit, since=since)
    return [_serialize_event(d) for d in docs]


@router.get("/{tenant_id}/events/stream")
async def stream_events(
    tenant_id: str = Path(...),
    last_id: str | None = Query(default=None),
) -> StreamingResponse:
    if not await tenants_db.tenant_exists(tenant_id):
        raise HTTPException(status_code=404, detail="tenant not found")

    start_after: ObjectId | None = None
    if last_id:
        try:
            start_after = ObjectId(last_id)
        except Exception as exc:
            raise HTTPException(status_code=400, detail="invalid last_id") from exc

    async def event_generator():
        keepalive_interval = 15.0
        tail = events_db.tail_events(tenant_id, last_id=start_after).__aiter__()
        next_task: asyncio.Task | None = None

        try:
            while True:
                if next_task is None:
                    next_task = asyncio.create_task(tail.__anext__())
                done, _pending = await asyncio.wait(
                    {next_task},
                    timeout=keepalive_interval,
                )
                if not done:
                    # Keepalive: the pending task is preserved across ticks —
                    # creating a second __anext__() concurrently would raise
                    # "asynchronous generator is already running".
                    yield ": keepalive\n\n"
                    continue
                try:
                    doc = next_task.result()
                except StopAsyncIteration:
                    next_task = None
                    break
                next_task = None
                payload = json.dumps(_serialize_event(doc), default=str)
                yield f"data: {payload}\n\n"
        finally:
            if next_task is not None and not next_task.done():
                next_task.cancel()
                try:
                    await next_task
                except (asyncio.CancelledError, StopAsyncIteration, Exception):
                    pass
            await tail.aclose()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
