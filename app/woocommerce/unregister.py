"""High-level disconnect: delete remote webhooks and mark credentials inactive."""

from __future__ import annotations

from app.db import credentials as credentials_db
from app.utils.encryption import decrypt
from app.utils.logging import get_logger
from app.woocommerce.client import WooClient
from app.woocommerce.registration import unregister_webhooks

log = get_logger("woocommerce.unregister")


async def disconnect_tenant(tenant_id: str) -> bool:
    creds = await credentials_db.get_active_credentials(tenant_id)
    if not creds:
        return False

    consumer_key = decrypt(creds["consumer_key_encrypted"])
    consumer_secret = decrypt(creds["consumer_secret_encrypted"])

    try:
        async with WooClient(creds["store_url"], consumer_key, consumer_secret) as woo:
            await unregister_webhooks(woo, tenant_id, creds.get("webhook_ids", []))
    except Exception as exc:
        # WooCommerce store may be unreachable; log and continue so we still
        # mark the local record inactive.
        log.warning(
            "remote unregister failed; marking inactive anyway",
            extra={"tenant_id": tenant_id, "error": str(exc)},
        )

    await credentials_db.mark_inactive(tenant_id)
    return True
