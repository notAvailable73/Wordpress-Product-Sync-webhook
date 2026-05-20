"""One handler per WooCommerce webhook topic."""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from app.db import products as products_db
from app.utils.logging import get_logger

log = get_logger("webhooks.handlers")


async def handle_product_created(tenant_id: str, payload: dict[str, Any]) -> None:
    if payload.get("id") is None:
        # WooCommerce's webhook activation ping has no product id — ignore so
        # we return 200 and WC marks the webhook as healthy.
        log.info("product.created ping (no id) — ignored", extra={"tenant_id": tenant_id})
        return
    await products_db.upsert_product(tenant_id, payload)
    log.info(
        "product.created",
        extra={"tenant_id": tenant_id, "product_id": payload.get("id")},
    )


async def handle_product_updated(tenant_id: str, payload: dict[str, Any]) -> None:
    if payload.get("id") is None:
        log.info("product.updated ping (no id) — ignored", extra={"tenant_id": tenant_id})
        return
    await products_db.upsert_product(tenant_id, payload)
    log.info(
        "product.updated",
        extra={"tenant_id": tenant_id, "product_id": payload.get("id")},
    )


async def handle_product_deleted(tenant_id: str, payload: dict[str, Any]) -> None:
    product_id = payload.get("id")
    if product_id is None:
        log.warning(
            "product.deleted payload missing id",
            extra={"tenant_id": tenant_id},
        )
        return
    deleted = await products_db.delete_product(tenant_id, product_id)
    log.info(
        "product.deleted",
        extra={"tenant_id": tenant_id, "product_id": product_id, "deleted": deleted},
    )


async def handle_order_created(tenant_id: str, payload: dict[str, Any]) -> None:
    # Orders are not persisted (out of scope for this service); just log so
    # downstream consumers can verify deliveries are flowing.
    log.info(
        "order.created",
        extra={"tenant_id": tenant_id, "order_id": payload.get("id")},
    )


Handler = Callable[[str, dict[str, Any]], Awaitable[None]]

HANDLERS: dict[str, Handler] = {
    "product.created": handle_product_created,
    "product.updated": handle_product_updated,
    "product.deleted": handle_product_deleted,
    "order.created": handle_order_created,
}


def get_handler(topic: str) -> Handler | None:
    return HANDLERS.get(topic)
