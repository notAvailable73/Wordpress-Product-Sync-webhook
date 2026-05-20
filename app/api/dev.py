"""Dev-only endpoints. Mounted only when ENABLE_DEV_ENDPOINTS=true.

These relax the read-only-`tenants` rule that the rest of the service follows,
so the frontend prototype can seed tenants for self-onboarding. Do NOT enable
in production.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app.db.client import get_db
from app.utils.logging import get_logger

log = get_logger("api.dev")

router = APIRouter(prefix="/dev", tags=["dev"])


class SeedTenantRequest(BaseModel):
    tenant_id: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9_-]*$")
    name: str | None = Field(default=None, max_length=128)


@router.post("/tenants", status_code=status.HTTP_201_CREATED)
async def seed_tenant(payload: SeedTenantRequest) -> dict[str, str]:
    coll = get_db()["tenants"]
    existing = await coll.find_one({"_id": payload.tenant_id})
    if existing is not None:
        raise HTTPException(status_code=409, detail="tenant already exists")

    now = datetime.now(timezone.utc)
    await coll.insert_one(
        {
            "_id": payload.tenant_id,
            "name": payload.name or payload.tenant_id,
            "created_at": now,
        }
    )
    log.info("dev: tenant seeded", extra={"tenant_id": payload.tenant_id})
    return {"tenant_id": payload.tenant_id, "name": payload.name or payload.tenant_id}
