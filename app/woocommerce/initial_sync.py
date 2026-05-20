"""Paginate through every product on a tenant's store and upsert it.

Used at connect time and by the daily 3 AM safety sync.
"""

from __future__ import annotations

from app.db import credentials as credentials_db
from app.db import products as products_db
from app.utils.encryption import decrypt
from app.utils.logging import get_logger
from app.woocommerce.client import WooClient

log = get_logger("woocommerce.initial_sync")

PER_PAGE = 100


async def run_initial_sync(tenant_id: str) -> int:
    """Pull every product for the tenant. Returns the number upserted."""
    creds = await credentials_db.get_active_credentials(tenant_id)
    if not creds:
        log.warning("no active credentials for sync", extra={"tenant_id": tenant_id})
        return 0

    consumer_key = decrypt(creds["consumer_key_encrypted"])
    consumer_secret = decrypt(creds["consumer_secret_encrypted"])

    total = 0
    async with WooClient(creds["store_url"], consumer_key, consumer_secret) as woo:
        page = 1
        while True:
            response = await woo.get(
                "products",
                params={"per_page": PER_PAGE, "page": page, "status": "any"},
            )
            batch = response.json()
            if not batch:
                break

            for product in batch:
                await products_db.upsert_product(tenant_id, product)
            total += len(batch)

            log.info(
                "synced page",
                extra={"tenant_id": tenant_id, "page": page, "count": len(batch)},
            )

            if len(batch) < PER_PAGE:
                break
            page += 1

    await credentials_db.mark_synced(tenant_id)
    log.info("initial sync complete", extra={"tenant_id": tenant_id, "total": total})
    return total
