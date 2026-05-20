"""Register the 4 WooCommerce webhooks we care about on a tenant's store."""

from __future__ import annotations

import secrets

from app.config import get_settings
from app.utils.logging import get_logger
from app.woocommerce.client import WooClient

log = get_logger("woocommerce.registration")

WEBHOOK_TOPICS = (
    "product.created",
    "product.updated",
    "product.deleted",
    "order.created",
)

NAME_PREFIX = "woosync"


def generate_webhook_secret() -> str:
    return secrets.token_urlsafe(32)


def _delivery_url(tenant_id: str) -> str:
    base = get_settings().public_base_url.rstrip("/")
    return f"{base}/webhooks/woocommerce/{tenant_id}"


def _tenant_name_prefix(tenant_id: str) -> str:
    return f"{NAME_PREFIX}:{tenant_id}:"


async def _delete_existing_for_tenant(woo: WooClient, tenant_id: str) -> list[int]:
    """Delete every webhook on the store whose name marks it as ours.

    Old webhooks created before `api_version=wp_api_v3` landed are stuck on
    legacy_v3 and now ship `rest_no_route` error bodies (WC 9.0+ removed
    the Legacy REST API from core). Re-registering on top of them also
    leaves orphans with stale secrets that cause signature-mismatch 401s.
    We clean both cases by matching on our naming prefix.
    """
    prefix = _tenant_name_prefix(tenant_id)
    deleted: list[int] = []
    page = 1
    while True:
        response = await woo.get("webhooks", params={"per_page": 100, "page": page})
        items = response.json()
        if not isinstance(items, list) or not items:
            break
        for hook in items:
            hook_name = hook.get("name") or ""
            if not hook_name.startswith(prefix):
                continue
            wh_id = hook.get("id")
            if wh_id is None:
                continue
            try:
                await woo.delete(f"webhooks/{wh_id}", params={"force": "true"})
                deleted.append(int(wh_id))
                # `name` collides with LogRecord's built-in attribute, so use
                # `webhook_name` here to avoid a KeyError inside logging.
                log.info(
                    "deleted stale webhook",
                    extra={
                        "tenant_id": tenant_id,
                        "webhook_id": wh_id,
                        "webhook_name": hook_name,
                        "api_version": hook.get("api_version"),
                    },
                )
            except Exception as exc:
                log.warning(
                    "failed to delete stale webhook",
                    extra={"tenant_id": tenant_id, "webhook_id": wh_id, "error": str(exc)},
                )
        if len(items) < 100:
            break
        page += 1
    return deleted


async def register_webhooks_for_tenant(
    woo: WooClient,
    tenant_id: str,
    webhook_secret: str,
) -> list[int]:
    """Reconcile then create one webhook per topic; return their WC IDs.

    Reconciliation first deletes any webhooks on the store whose name
    matches our prefix for this tenant, so repeat connects / refreshes
    self-heal: no legacy_v3 leftovers, no orphan webhooks holding old
    secrets.
    """
    await _delete_existing_for_tenant(woo, tenant_id)

    delivery_url = _delivery_url(tenant_id)
    webhook_ids: list[int] = []

    for topic in WEBHOOK_TOPICS:
        payload = {
            "name": f"{_tenant_name_prefix(tenant_id)}{topic}",
            "topic": topic,
            "delivery_url": delivery_url,
            "secret": webhook_secret,
            "status": "active",
            # Force the modern WP REST API. WC 9.0+ removed the legacy REST
            # API from core, so any webhook left on `legacy_v3` ships a
            # rest_no_route error body as its payload.
            "api_version": "wp_api_v3",
        }
        response = await woo.post("webhooks", json=payload)
        body = response.json()
        webhook_ids.append(body["id"])
        log.info(
            "registered webhook",
            extra={"tenant_id": tenant_id, "topic": topic, "webhook_id": body["id"]},
        )

    return webhook_ids


async def unregister_webhooks(
    woo: WooClient,
    tenant_id: str,
    webhook_ids: list[int],
) -> None:
    """Best-effort: delete every webhook id; failures are logged, not raised."""
    for wh_id in webhook_ids:
        try:
            await woo.delete(f"webhooks/{wh_id}", params={"force": "true"})
            log.info(
                "deleted webhook",
                extra={"tenant_id": tenant_id, "webhook_id": wh_id},
            )
        except Exception as exc:
            log.warning(
                "failed to delete webhook",
                extra={
                    "tenant_id": tenant_id,
                    "webhook_id": wh_id,
                    "error": str(exc),
                },
            )
