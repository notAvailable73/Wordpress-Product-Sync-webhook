"""Shared test fixtures.

Tests run with dummy env vars and an in-process MongoDB (mongomock) so they
never touch the real cluster.
"""

from __future__ import annotations

import os

import pytest


def _ensure_env() -> None:
    os.environ.setdefault("MONGODB_URI", "mongodb://localhost:27017")
    os.environ.setdefault("MONGODB_DB_NAME", "test_woocommerce_sync")
    os.environ.setdefault(
        # A stable Fernet test key.
        "ENCRYPTION_KEY",
        "M0kJ8gQk5_VV9F3OBYpRl1CqYwxv1qZj3rWvr9R8wjg=",
    )
    os.environ.setdefault("PUBLIC_BASE_URL", "https://test.example.com")


_ensure_env()


@pytest.fixture
def mock_db(monkeypatch):
    """Patch `app.db.client.get_db` to return a mongomock async wrapper."""
    import mongomock
    from app.db import client as client_module
    from app.db import credentials as credentials_module
    from app.db import products as products_module
    from app.db import tenants as tenants_module
    from app.webhooks import router as router_module

    mock_client = mongomock.MongoClient()
    sync_db = mock_client["test_woocommerce_sync"]

    db = _AsyncDatabaseProxy(sync_db)

    monkeypatch.setattr(client_module, "get_db", lambda: db)
    monkeypatch.setattr(credentials_module, "get_db", lambda: db)
    monkeypatch.setattr(products_module, "get_db", lambda: db)
    monkeypatch.setattr(tenants_module, "get_db", lambda: db)
    monkeypatch.setattr(router_module.credentials_db, "get_db", lambda: db)

    return db


class _AsyncCursor:
    def __init__(self, results: list[dict]):
        self._results = results

    def __aiter__(self):
        self._iter = iter(self._results)
        return self

    async def __anext__(self):
        try:
            return next(self._iter)
        except StopIteration:
            raise StopAsyncIteration


class _AsyncCollectionProxy:
    """Thin async-facing shim over a mongomock sync collection."""

    def __init__(self, sync_collection):
        self._c = sync_collection

    async def find_one(self, *args, **kwargs):
        return self._c.find_one(*args, **kwargs)

    def find(self, *args, **kwargs):
        return _AsyncCursor(list(self._c.find(*args, **kwargs)))

    async def count_documents(self, *args, **kwargs):
        return self._c.count_documents(*args, **kwargs)

    async def insert_one(self, *args, **kwargs):
        return self._c.insert_one(*args, **kwargs)

    async def update_one(self, *args, **kwargs):
        return self._c.update_one(*args, **kwargs)

    async def delete_one(self, *args, **kwargs):
        return self._c.delete_one(*args, **kwargs)

    async def create_indexes(self, *args, **kwargs):
        return self._c.create_indexes(*args, **kwargs)


class _AsyncDatabaseProxy:
    def __init__(self, sync_db):
        self._db = sync_db

    def __getattr__(self, name):
        return _AsyncCollectionProxy(self._db[name])

    def __getitem__(self, name):
        return _AsyncCollectionProxy(self._db[name])
