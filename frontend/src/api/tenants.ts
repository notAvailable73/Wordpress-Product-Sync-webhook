import { apiFetch } from "./client";
import type { ConnectResponse, ProductList, Tenant } from "../types";

export function listTenants(): Promise<Tenant[]> {
  return apiFetch<Tenant[]>("/tenants");
}

export interface ListProductsParams {
  limit?: number;
  skip?: number;
  q?: string;
}

export function listProducts(
  tenantId: string,
  params: ListProductsParams = {},
): Promise<ProductList> {
  const search = new URLSearchParams();
  if (params.limit !== undefined) search.set("limit", String(params.limit));
  if (params.skip !== undefined) search.set("skip", String(params.skip));
  if (params.q) search.set("q", params.q);
  const qs = search.toString();
  return apiFetch<ProductList>(
    `/tenants/${encodeURIComponent(tenantId)}/products${qs ? `?${qs}` : ""}`,
  );
}

export interface ConnectRequest {
  store_url: string;
  consumer_key: string;
  consumer_secret: string;
}

export function connectTenant(
  tenantId: string,
  body: ConnectRequest,
): Promise<ConnectResponse> {
  return apiFetch<ConnectResponse>(
    `/tenants/${encodeURIComponent(tenantId)}/connect`,
    {
      method: "POST",
      body: JSON.stringify(body),
    },
  );
}

export function disconnectTenant(
  tenantId: string,
): Promise<{ status: string; tenant_id: string }> {
  return apiFetch(`/tenants/${encodeURIComponent(tenantId)}/disconnect`, {
    method: "DELETE",
  });
}

export interface SeedTenantRequest {
  tenant_id: string;
  name?: string;
}

export function seedTenant(
  body: SeedTenantRequest,
): Promise<{ tenant_id: string; name: string }> {
  return apiFetch("/dev/tenants", {
    method: "POST",
    body: JSON.stringify(body),
  });
}
