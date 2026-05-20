"""Initial sync iterates pages and upserts products.

Uses a fake WooClient so no HTTP call is made.
"""

from __future__ import annotations

import pytest

from app.db import credentials as credentials_db
from app.db import products as products_db
from app.utils.encryption import encrypt
from app.woocommerce import initial_sync as initial_sync_module


class _FakeResponse:
    def __init__(self, body: list[dict]):
        self._body = body

    def json(self) -> list[dict]:
        return self._body


class _FakeWooClient:
    """Records calls and returns canned pages."""

    def __init__(self, store_url: str, key: str, secret: str, pages: list[list[dict]]):
        self.pages = pages
        self.calls: list[tuple[str, dict | None]] = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        pass

    async def get(self, path: str, params=None):
        self.calls.append((path, params))
        page = (params or {}).get("page", 1) - 1
        body = self.pages[page] if 0 <= page < len(self.pages) else []
        return _FakeResponse(body)


@pytest.mark.asyncio
async def test_run_initial_sync_paginates_and_upserts(mock_db, monkeypatch):
    await credentials_db.upsert_credentials(
        tenant_id="solestyle",
        store_url="https://solestyle.example.com",
        consumer_key_encrypted=encrypt("ck_test"),
        consumer_secret_encrypted=encrypt("cs_test"),
        webhook_secret="wh_secret",
    )

    page_one = [{"id": i, "name": f"P{i}"} for i in range(1, 101)]  # full page
    page_two = [{"id": i, "name": f"P{i}"} for i in range(101, 110)]  # short -> end
    pages = [page_one, page_two]

    def _factory(store_url, ck, cs):
        return _FakeWooClient(store_url, ck, cs, pages)

    monkeypatch.setattr(initial_sync_module, "WooClient", _factory)

    total = await initial_sync_module.run_initial_sync("solestyle")
    assert total == 109
    assert await products_db.count_for_tenant("solestyle") == 109

    creds = await credentials_db.get_credentials("solestyle")
    assert creds["last_full_sync_at"] is not None


@pytest.mark.asyncio
async def test_run_initial_sync_no_credentials(mock_db):
    total = await initial_sync_module.run_initial_sync("nobody")
    assert total == 0
