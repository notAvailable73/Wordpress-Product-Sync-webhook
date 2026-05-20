"""Thin async wrapper around the WooCommerce REST API.

Auth:
- HTTPS store → HTTP Basic with consumer key / consumer secret.
- HTTP store  → OAuth 1.0a one-legged (HMAC-SHA256). WooCommerce rejects Basic
                Auth over plain HTTP, so this is required for local dev stores
                like `http://localhost:8080`.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

import httpx

from app.woocommerce.oauth1 import sign_params

API_PREFIX = "/wp-json/wc/v3"
DEFAULT_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


class WooClient:
    def __init__(self, store_url: str, consumer_key: str, consumer_secret: str) -> None:
        self._base_url = store_url.rstrip("/") + API_PREFIX
        self._consumer_key = consumer_key
        self._consumer_secret = consumer_secret
        self._use_oauth = urlsplit(store_url).scheme.lower() != "https"
        self._client = httpx.AsyncClient(timeout=DEFAULT_TIMEOUT)

    async def __aenter__(self) -> "WooClient":
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get(self, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        return await self._request("GET", path, params=params)

    async def post(self, path: str, json: dict[str, Any]) -> httpx.Response:
        return await self._request("POST", path, json=json)

    async def delete(self, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        return await self._request("DELETE", path, params=params)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> httpx.Response:
        url = f"{self._base_url}/{path.lstrip('/')}"

        if self._use_oauth:
            # JSON bodies are NOT part of the OAuth signature — only URL params.
            signed = sign_params(
                method, url, params, self._consumer_key, self._consumer_secret
            )
            response = await self._client.request(method, url, params=signed, json=json)
        else:
            response = await self._client.request(
                method,
                url,
                params=params,
                json=json,
                auth=(self._consumer_key, self._consumer_secret),
            )

        response.raise_for_status()
        return response
