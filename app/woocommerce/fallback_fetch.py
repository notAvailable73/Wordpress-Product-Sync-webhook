"""Recover from WC webhook bodies that are `rest_no_route` errors.

Background: WC's webhook delivery builds its payload by calling its own
REST API in-process via `WP_REST_Server::dispatch()`. In contexts where
`rest_api_init` hasn't fired (Action Scheduler workers, frontend
checkout requests, etc.), the dispatch returns a 404 `rest_no_route`
JSON object instead of the resource. WC ships that error body as the
webhook payload.

We can't fix this from outside WP, and the error body doesn't contain
the resource id. But the webhook headers (`X-WC-Webhook-Topic` /
`-Resource`) still tell us *what kind* of thing changed, and we have
working REST credentials on file. So when we detect a rest_no_route
body, we fall back to fetching the recently-changed resources directly
and feeding them through the normal handlers. The product upsert is
idempotent, so re-processing the same id is safe.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.db import credentials as credentials_db
from app.db import products as products_db
from app.utils.encryption import decrypt
from app.utils.logging import get_logger
from app.woocommerce.client import WooClient

log = get_logger("woocommerce.fallback_fetch")

# How far back to look when scanning for recently-modified resources.
# Webhook delivery latency from WC is usually < 10s; 5 minutes gives
# generous slack for Action Scheduler backlogs and ngrok hiccups.
_RECENT_WINDOW = timedelta(minutes=5)

# Cap on items we'll process in one fallback call, to bound work even
# if the modified_after window happens to catch a big batch.
_MAX_ITEMS = 50


def _modified_after_iso() -> str:
    return (datetime.now(timezone.utc) - _RECENT_WINDOW).isoformat()


async def recover_from_rest_no_route(tenant_id: str, topic: str | None) -> dict[str, Any]:
    """Re-fetch recent resources for the given topic; return a summary."""
    if topic is None:
        return {"ok": False, "reason": "no_topic"}

    creds = await credentials_db.get_active_credentials(tenant_id)
    if not creds:
        return {"ok": False, "reason": "no_credentials"}

    consumer_key = decrypt(creds["consumer_key_encrypted"])
    consumer_secret = decrypt(creds["consumer_secret_encrypted"])

    resource = topic.split(".", 1)[0]  # "product.updated" → "product"
    event = topic.split(".", 1)[1] if "." in topic else ""

    async with WooClient(creds["store_url"], consumer_key, consumer_secret) as woo:
        if resource == "product":
            return await _recover_products(woo, tenant_id, event)
        if resource == "order":
            return await _recover_orders(woo, tenant_id, event)

    return {"ok": False, "reason": f"unsupported_resource:{resource}"}


async def _recover_products(woo: WooClient, tenant_id: str, event: str) -> dict[str, Any]:
    """Re-fetch products modified inside the recent window and upsert them.

    For `deleted` we can't recover the id from a rest_no_route body, so we
    only log and let the daily safety sync reconcile.
    """
    if event == "deleted":
        log.warning(
            "product.deleted fallback skipped (no id available)",
            extra={"tenant_id": tenant_id},
        )
        return {"ok": False, "reason": "deleted_needs_id"}

    response = await woo.get(
        "products",
        params={
            "per_page": _MAX_ITEMS,
            "modified_after": _modified_after_iso(),
            "orderby": "modified",
            "order": "desc",
            "status": "any",
        },
    )
    items = response.json() or []
    for product in items:
        await products_db.upsert_product(tenant_id, product)

    log.info(
        "fallback re-fetched products",
        extra={"tenant_id": tenant_id, "event": event, "count": len(items)},
    )
    return {"ok": True, "resource": "product", "count": len(items)}


async def _recover_orders(woo: WooClient, tenant_id: str, event: str) -> dict[str, Any]:
    """Re-fetch recent orders.

    The order handler doesn't persist anything today (logging only), so
    this currently just confirms the orders are readable and logs the
    recovered ids. Once an order handler that does real work lands, it
    should be called from here.
    """
    response = await woo.get(
        "orders",
        params={
            "per_page": _MAX_ITEMS,
            "after": _modified_after_iso(),
            "orderby": "date",
            "order": "desc",
            "status": "any",
        },
    )
    items = response.json() or []
    ids = [o.get("id") for o in items]
    log.info(
        "fallback re-fetched orders",
        extra={"tenant_id": tenant_id, "event": event, "count": len(items), "ids": ids},
    )
    return {"ok": True, "resource": "order", "count": len(items), "ids": ids}
