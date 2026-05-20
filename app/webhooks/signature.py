"""HMAC SHA256 base64 verification for WooCommerce webhook payloads.

WooCommerce sends the header `X-WC-Webhook-Signature` containing
`base64(hmac_sha256(webhook_secret, raw_body))`.
"""

from __future__ import annotations

import base64
import hashlib
import hmac


def compute_signature(secret: str, body: bytes) -> str:
    digest = hmac.new(secret.encode(), body, hashlib.sha256).digest()
    return base64.b64encode(digest).decode()


def verify_signature(secret: str, body: bytes, provided_signature: str | None) -> bool:
    if not provided_signature:
        return False
    expected = compute_signature(secret, body)
    return hmac.compare_digest(expected, provided_signature)
