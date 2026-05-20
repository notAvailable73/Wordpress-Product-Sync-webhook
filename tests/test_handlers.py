"""Handler-level tests against an in-memory mongomock db."""

from __future__ import annotations

import pytest

from app.db import products as products_db
from app.webhooks.handlers import (
    handle_product_created,
    handle_product_deleted,
    handle_product_updated,
)


SAMPLE = {
    "id": 245,
    "name": "Blue T-Shirt",
    "slug": "blue-t-shirt",
    "sku": "TS-BLUE-01",
    "price": "500.00",
    "regular_price": "600.00",
    "sale_price": "500.00",
    "stock_quantity": 12,
    "stock_status": "instock",
    "status": "publish",
}


@pytest.mark.asyncio
async def test_product_created_upserts(mock_db):
    await handle_product_created("solestyle", SAMPLE)
    assert await products_db.count_for_tenant("solestyle") == 1


@pytest.mark.asyncio
async def test_product_updated_inserts_when_missing(mock_db):
    await handle_product_updated("solestyle", SAMPLE)
    doc = await mock_db["products"].find_one(
        {"tenant_id": "solestyle", "product_id": 245}
    )
    assert doc is not None
    assert doc["name"] == "Blue T-Shirt"


@pytest.mark.asyncio
async def test_product_updated_overwrites_fields(mock_db):
    await handle_product_created("solestyle", SAMPLE)
    updated = {**SAMPLE, "name": "Red T-Shirt", "stock_quantity": 0}
    await handle_product_updated("solestyle", updated)

    doc = await mock_db["products"].find_one(
        {"tenant_id": "solestyle", "product_id": 245}
    )
    assert doc["name"] == "Red T-Shirt"
    assert doc["stock_quantity"] == 0


@pytest.mark.asyncio
async def test_product_deleted_removes_doc(mock_db):
    await handle_product_created("solestyle", SAMPLE)
    await handle_product_deleted("solestyle", {"id": 245})
    assert await products_db.count_for_tenant("solestyle") == 0


@pytest.mark.asyncio
async def test_product_is_tenant_scoped(mock_db):
    await handle_product_created("solestyle", SAMPLE)
    await handle_product_created("errumbd", SAMPLE)
    assert await products_db.count_for_tenant("solestyle") == 1
    assert await products_db.count_for_tenant("errumbd") == 1
