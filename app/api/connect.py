"""POST /tenants/{tenant_id}/connect — wire up a tenant's WooCommerce store.

Also exposes POST /tenants/{tenant_id}/webhooks/refresh, which re-registers
the tenant's webhooks on the store using the credentials we already have on
file. Use it after upgrading the registration code (e.g. when older webhooks
were created without `api_version=wp_api_v3` and are now delivering
`rest_no_route` error bodies) without forcing the user to re-enter their
consumer key/secret.
"""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, HTTPException, Path, status
from pydantic import BaseModel, Field, HttpUrl

from app.db import credentials as credentials_db
from app.db import tenants as tenants_db
from app.utils.encryption import decrypt, encrypt
from app.utils.logging import get_logger
from app.woocommerce.client import WooClient
from app.woocommerce.initial_sync import run_initial_sync
from app.woocommerce.registration import (
    generate_webhook_secret,
    register_webhooks_for_tenant,
)

log = get_logger("api.connect")

router = APIRouter(prefix="/tenants", tags=["tenants"])


class ConnectRequest(BaseModel):
    store_url: HttpUrl
    consumer_key: str = Field(min_length=1)
    consumer_secret: str = Field(min_length=1)


class ConnectResponse(BaseModel):
    tenant_id: str
    store_url: str
    webhook_ids: list[int]
    webhook_delivery_url: str
    initial_sync: str


@router.post(
    "/{tenant_id}/connect",
    status_code=status.HTTP_201_CREATED,
    response_model=ConnectResponse,
)
async def connect_tenant(
    payload: ConnectRequest,
    background_tasks: BackgroundTasks,
    tenant_id: str = Path(...),
) -> ConnectResponse:
    if not await tenants_db.tenant_exists(tenant_id):
        raise HTTPException(status_code=404, detail="tenant not found in tenants collection")

    store_url = str(payload.store_url).rstrip("/")
    webhook_secret = generate_webhook_secret()

    await credentials_db.upsert_credentials(
        tenant_id=tenant_id,
        store_url=store_url,
        consumer_key_encrypted=encrypt(payload.consumer_key),
        consumer_secret_encrypted=encrypt(payload.consumer_secret),
        webhook_secret=webhook_secret,
    )

    try:
        async with WooClient(store_url, payload.consumer_key, payload.consumer_secret) as woo:
            webhook_ids = await register_webhooks_for_tenant(woo, tenant_id, webhook_secret)
    except Exception as exc:
        log.error(
            "webhook registration failed",
            extra={"tenant_id": tenant_id, "error": str(exc)},
        )
        await credentials_db.mark_inactive(tenant_id)
        raise HTTPException(
            status_code=502,
            detail=f"failed to register webhooks on store: {exc}",
        ) from exc

    await credentials_db.set_webhook_ids(tenant_id, webhook_ids)

    background_tasks.add_task(run_initial_sync, tenant_id)

    log.info(
        "tenant connected",
        extra={"tenant_id": tenant_id, "webhook_ids": webhook_ids},
    )

    creds = await credentials_db.get_credentials(tenant_id)
    assert creds is not None  # we just upserted it
    return ConnectResponse(
        tenant_id=tenant_id,
        store_url=creds["store_url"],
        webhook_ids=webhook_ids,
        webhook_delivery_url=f"/webhooks/woocommerce/{tenant_id}",
        initial_sync="scheduled",
    )


class RefreshResponse(BaseModel):
    tenant_id: str
    webhook_ids: list[int]


@router.post(
    "/{tenant_id}/webhooks/refresh",
    status_code=status.HTTP_200_OK,
    response_model=RefreshResponse,
)
async def refresh_webhooks(tenant_id: str = Path(...)) -> RefreshResponse:
    creds = await credentials_db.get_active_credentials(tenant_id)
    if not creds:
        raise HTTPException(status_code=404, detail="tenant has no active credentials")

    consumer_key = decrypt(creds["consumer_key_encrypted"])
    consumer_secret = decrypt(creds["consumer_secret_encrypted"])

    try:
        async with WooClient(creds["store_url"], consumer_key, consumer_secret) as woo:
            webhook_ids = await register_webhooks_for_tenant(
                woo, tenant_id, creds["webhook_secret"]
            )
    except Exception as exc:
        log.error(
            "webhook refresh failed",
            extra={"tenant_id": tenant_id, "error": str(exc)},
        )
        raise HTTPException(
            status_code=502,
            detail=f"failed to refresh webhooks on store: {exc}",
        ) from exc

    await credentials_db.set_webhook_ids(tenant_id, webhook_ids)
    log.info(
        "webhooks refreshed",
        extra={"tenant_id": tenant_id, "webhook_ids": webhook_ids},
    )
    return RefreshResponse(tenant_id=tenant_id, webhook_ids=webhook_ids)


@router.get(
    "/{tenant_id}/webhooks/inspect",
    status_code=status.HTTP_200_OK,
)
async def inspect_webhooks(tenant_id: str = Path(...)) -> dict[str, object]:
    """Diagnostic: dump every webhook the store has for this tenant's creds.

    Returns all webhooks visible to the stored consumer key (not just ones
    we created), surfacing their api_version, status, delivery_url, and
    name so you can spot stale `legacy_v3` entries or hooks pointing at an
    old tunnel URL.
    """
    creds = await credentials_db.get_active_credentials(tenant_id)
    if not creds:
        raise HTTPException(status_code=404, detail="tenant has no active credentials")

    consumer_key = decrypt(creds["consumer_key_encrypted"])
    consumer_secret = decrypt(creds["consumer_secret_encrypted"])

    hooks: list[dict[str, object]] = []
    try:
        async with WooClient(creds["store_url"], consumer_key, consumer_secret) as woo:
            page = 1
            while True:
                resp = await woo.get("webhooks", params={"per_page": 100, "page": page})
                items = resp.json()
                if not isinstance(items, list) or not items:
                    break
                for h in items:
                    hooks.append(
                        {
                            "id": h.get("id"),
                            "name": h.get("name"),
                            "topic": h.get("topic"),
                            "status": h.get("status"),
                            "api_version": h.get("api_version"),
                            "delivery_url": h.get("delivery_url"),
                        }
                    )
                if len(items) < 100:
                    break
                page += 1
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"store inspection failed: {exc}") from exc

    tracked = creds.get("webhook_ids") or []
    return {
        "tenant_id": tenant_id,
        "store_url": creds["store_url"],
        "tracked_webhook_ids": tracked,
        "total_on_store": len(hooks),
        "webhooks": hooks,
    }


@router.get(
    "/{tenant_id}/webhooks/probe",
    status_code=status.HTTP_200_OK,
)
async def probe_store(tenant_id: str = Path(...)) -> dict[str, object]:
    """Diagnostic: hit /products and /orders directly with stored creds.

    Mirrors the URL WooCommerce builds internally for webhook payloads
    (`/wc/v3/{resource}/{id}` via `RestApiUtil::get_endpoint_data()`).
    If these endpoints return data here but webhook payloads are still
    rest_no_route, the cause is the WP REST routes not being initialised
    in the webhook delivery context (WC issue #28363), not a real
    endpoint problem on the store.
    """
    creds = await credentials_db.get_active_credentials(tenant_id)
    if not creds:
        raise HTTPException(status_code=404, detail="tenant has no active credentials")

    consumer_key = decrypt(creds["consumer_key_encrypted"])
    consumer_secret = decrypt(creds["consumer_secret_encrypted"])

    out: dict[str, object] = {"tenant_id": tenant_id, "store_url": creds["store_url"]}
    async with WooClient(creds["store_url"], consumer_key, consumer_secret) as woo:
        for resource in ("products", "orders"):
            try:
                resp = await woo.get(resource, params={"per_page": 1})
                items = resp.json()
                first_id = items[0].get("id") if isinstance(items, list) and items else None
                detail: dict[str, object] = {
                    "status": resp.status_code,
                    "count": len(items) if isinstance(items, list) else None,
                    "first_id": first_id,
                }
                if first_id is not None:
                    try:
                        single = await woo.get(f"{resource}/{first_id}")
                        body = single.json()
                        detail["single_status"] = single.status_code
                        detail["single_has_id"] = bool(
                            isinstance(body, dict) and body.get("id")
                        )
                    except Exception as exc:
                        detail["single_error"] = str(exc)
                out[resource] = detail
            except Exception as exc:
                out[resource] = {"error": str(exc)}
    return out
