"""WooCommerce OAuth 1.0a one-legged request signing (HMAC-SHA256).

Used when the store is reached over plain HTTP — WooCommerce refuses Basic
Auth in that case. See:
    https://woocommerce.github.io/woocommerce-rest-api-docs/#authentication-over-http

Rules we implement:
- Single-legged: no token, signing key is `{consumer_secret}&` with empty token secret.
- All URL query parameters are included in the signature base string.
- JSON request bodies are NOT included (only form-encoded params would be).
- Each value goes through RFC-3986 percent-encoding.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from urllib.parse import quote


def _q(value: str) -> str:
    return quote(str(value), safe="~")


def sign_params(
    method: str,
    url: str,
    params: dict[str, str | int | float | bool] | None,
    consumer_key: str,
    consumer_secret: str,
) -> dict[str, str]:
    """Return params merged with OAuth 1.0a fields including `oauth_signature`."""
    base_params: dict[str, str] = {
        str(k): str(v) for k, v in (params or {}).items()
    }
    oauth_params: dict[str, str] = {
        "oauth_consumer_key": consumer_key,
        "oauth_timestamp": str(int(time.time())),
        "oauth_nonce": secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA256",
        "oauth_version": "1.0",
    }
    combined = {**base_params, **oauth_params}

    param_string = "&".join(
        f"{_q(k)}={_q(v)}" for k, v in sorted(combined.items())
    )
    base_string = "&".join([method.upper(), _q(url), _q(param_string)])
    signing_key = f"{_q(consumer_secret)}&"

    digest = hmac.new(signing_key.encode(), base_string.encode(), hashlib.sha256).digest()
    oauth_params["oauth_signature"] = base64.b64encode(digest).decode()

    return {**base_params, **oauth_params}
