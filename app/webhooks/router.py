"""FastAPI router for incoming WooCommerce webhook deliveries.

Path: `POST /webhooks/woocommerce/{tenant_id}`

Flow:
    1. Look up active credentials for tenant_id (404 if missing).
    2. Verify `X-WC-Webhook-Signature` against the stored shared secret (401 on mismatch).
    3. Read the topic from `X-WC-Webhook-Topic` and dispatch to the matching handler.
    4. Return 200 quickly so WooCommerce does not retry.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Header, HTTPException, Path, Request, status

from app.db import credentials as credentials_db
from app.db import events as events_db
from app.utils.logging import get_logger
from app.webhooks.handlers import get_handler
from app.webhooks.signature import verify_signature
from app.woocommerce.fallback_fetch import recover_from_rest_no_route


_ACTION_BY_TOPIC = {
    "product.created": "created",
    "product.updated": "updated",
    "product.deleted": "deleted",
    "order.created": "order_placed",
}

# Some WooCommerce setups (and forwarders / plugins) wrap the resource in an
# envelope instead of sending the bare object. Unwrap by looking for a nested
# dict with an `id` field under any of these common keys.
_WRAPPER_KEYS = ("arg", "args", "data", "resource", "object", "payload", "product", "order")


def _unwrap_payload(raw: Any) -> dict[str, Any]:
    """Return the resource dict, unwrapping common envelope shapes."""
    if not isinstance(raw, dict):
        return {}
    if raw.get("id") is not None:
        return raw
    for key in _WRAPPER_KEYS:
        nested = raw.get(key)
        if isinstance(nested, dict) and nested.get("id") is not None:
            return nested
    return raw

log = get_logger("webhooks.router")

router = APIRouter(prefix="/webhooks/woocommerce", tags=["webhooks"])


@router.post("/{tenant_id}", status_code=status.HTTP_200_OK)
async def receive_webhook(
    request: Request,
    tenant_id: str = Path(...),
    x_wc_webhook_topic: str | None = Header(default=None),
    x_wc_webhook_signature: str | None = Header(default=None),
    x_wc_webhook_event: str | None = Header(default=None),
    x_wc_webhook_resource: str | None = Header(default=None),
) -> dict[str, str]:
    body = await request.body()

    creds = await credentials_db.get_active_credentials(tenant_id)
    if not creds:
        log.warning("webhook for unknown tenant", extra={"tenant_id": tenant_id})
        raise HTTPException(status_code=404, detail="tenant not connected")

    if not verify_signature(creds["webhook_secret"], body, x_wc_webhook_signature):
        log.warning(
            "webhook signature mismatch",
            extra={"tenant_id": tenant_id, "topic": x_wc_webhook_topic},
        )
        raise HTTPException(status_code=401, detail="invalid signature")

    # WooCommerce sends topic as e.g. "product.updated" in `X-WC-Webhook-Topic`,
    # but some setups split it across resource + event headers — fall back.
    topic = x_wc_webhook_topic
    if not topic and x_wc_webhook_resource and x_wc_webhook_event:
        topic = f"{x_wc_webhook_resource}.{x_wc_webhook_event}"

    handler = get_handler(topic) if topic else None
    if handler is None:
        log.info(
            "ignoring unsupported topic",
            extra={"tenant_id": tenant_id, "topic": topic},
        )
        await events_db.record_event(
            tenant_id,
            topic,
            action="ignored",
            status="ignored",
        )
        return {"status": "ignored"}

    try:
        raw_payload = json.loads(body) if body else {}
    except json.JSONDecodeError:
        log.warning(
            "invalid json in webhook body",
            extra={"tenant_id": tenant_id, "topic": topic},
        )
        raise HTTPException(status_code=400, detail="invalid json body")

    payload = _unwrap_payload(raw_payload)

    # WC ships its internal REST API's error JSON as the webhook body when
    # the resource fetch fails (e.g. legacy_v3 API on WC 9.0+ → rest_no_route).
    # Treat this as a delivery error so it shows up in the EventLog instead
    # of being silently ignored as a "missing id" ping.
    if (
        isinstance(raw_payload, dict)
        and raw_payload.get("id") is None
        and isinstance(raw_payload.get("code"), str)
        and isinstance(raw_payload.get("message"), str)
        and isinstance(raw_payload.get("data"), dict)
        and isinstance(raw_payload["data"].get("status"), int)
    ):
        wc_code = raw_payload["code"]
        wc_msg = raw_payload["message"]
        wc_status = raw_payload["data"]["status"]
        hint = ""
        if wc_code == "rest_no_route":
            hint = (
                " — WC built the payload via its in-process REST dispatch"
                " before rest_api_init had fired (issue #28363); recovering"
                " by re-fetching recent resources directly"
            )
        log.warning(
            "WC delivered an error body as the webhook payload",
            extra={
                "tenant_id": tenant_id,
                "topic": topic,
                "wc_code": wc_code,
                "wc_status": wc_status,
                "wc_message": wc_msg,
            },
        )

        # Recover by hitting the REST API ourselves. We have working
        # credentials and the topic header, so we can re-fetch the
        # recently-changed resources and process them through the same
        # handlers a real payload would have hit. Idempotent upsert
        # means re-processing the same id is safe.
        try:
            recovery = await recover_from_rest_no_route(tenant_id, topic)
        except Exception as exc:
            await events_db.record_event(
                tenant_id,
                topic,
                action=_ACTION_BY_TOPIC.get(topic or ""),
                status="error",
                error=f"WC error body [{wc_status} {wc_code}]: {wc_msg}{hint}; recovery failed: {exc}",
            )
            return {"status": "wc_error_body", "recovery": "failed"}

        await events_db.record_event(
            tenant_id,
            topic,
            action=_ACTION_BY_TOPIC.get(topic or ""),
            status="ok" if recovery.get("ok") else "error",
            error=None
            if recovery.get("ok")
            else f"WC error body [{wc_status} {wc_code}]: {wc_msg}{hint}; recovery skipped: {recovery.get('reason')}",
        )
        return {"status": "wc_error_body", "recovery": recovery}

    if isinstance(raw_payload, dict) and payload is not raw_payload:
        log.info(
            "unwrapped webhook envelope",
            extra={
                "tenant_id": tenant_id,
                "topic": topic,
                "outer_keys": list(raw_payload.keys()),
            },
        )

    # If we still can't find an id, this is either a real activation ping
    # (body is `{}` or `{"webhook_id": N}`) or an unknown wrapper shape.
    # Log loudly with the keys so we can identify the shape — silently
    # ignoring used to mask real product updates that were never persisted.
    if payload.get("id") is None and body:
        outer_keys = list(raw_payload.keys()) if isinstance(raw_payload, dict) else None
        is_ping = outer_keys is not None and set(outer_keys).issubset(
            {"webhook_id", "webhook_topic", "webhook_resource", "webhook_event"}
        )
        if not is_ping:
            log.warning(
                "webhook payload has no resource id after unwrap — please report shape",
                extra={
                    "tenant_id": tenant_id,
                    "topic": topic,
                    "outer_keys": outer_keys,
                    "body_preview": body[:1000].decode("utf-8", errors="replace"),
                },
            )

    log.info(
        "webhook received",
        extra={"tenant_id": tenant_id, "topic": topic, "resource_id": payload.get("id")},
    )

    try:
        await handler(tenant_id, payload)
    except Exception as exc:
        await events_db.record_event(
            tenant_id,
            topic,
            resource_id=payload.get("id"),
            resource_name=payload.get("name"),
            action=_ACTION_BY_TOPIC.get(topic or ""),
            status="error",
            error=str(exc),
        )
        raise

    await events_db.record_event(
        tenant_id,
        topic,
        resource_id=payload.get("id"),
        resource_name=payload.get("name"),
        action=_ACTION_BY_TOPIC.get(topic or ""),
        status="ok",
    )
    return {"status": "ok"}
