"""DELETE /tenants/{tenant_id}/disconnect — tear down WooCommerce wiring."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Path, status

from app.utils.logging import get_logger
from app.woocommerce.unregister import disconnect_tenant

log = get_logger("api.disconnect")

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.delete("/{tenant_id}/disconnect", status_code=status.HTTP_200_OK)
async def disconnect(tenant_id: str = Path(...)) -> dict[str, str]:
    ok = await disconnect_tenant(tenant_id)
    if not ok:
        raise HTTPException(status_code=404, detail="tenant has no active credentials")
    log.info("tenant disconnected", extra={"tenant_id": tenant_id})
    return {"status": "disconnected", "tenant_id": tenant_id}
