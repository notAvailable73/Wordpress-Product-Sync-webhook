export interface Tenant {
  tenant_id: string;
  name: string;
  is_connected: boolean;
  store_url: string | null;
  product_count: number;
  last_full_sync_at: string | null;
}

export interface Product {
  product_id: number;
  name: string;
  sku: string | null;
  price: number | null;
  stock_status: string | null;
  stock_quantity: number | null;
  status: string | null;
  permalink: string | null;
  image: string | null;
  updated_at: string | null;
}

export interface ProductList {
  tenant_id: string;
  total: number;
  items: Product[];
}

export type EventStatus = "ok" | "ignored" | "error";

export interface WebhookEvent {
  id: string | null;
  tenant_id: string;
  topic: string;
  resource_id: number | null;
  resource_name: string | null;
  action: string | null;
  status: EventStatus;
  error: string | null;
  received_at: string | null;
}

export interface ConnectResponse {
  tenant_id: string;
  store_url: string;
  webhook_ids: number[];
  webhook_delivery_url: string;
  initial_sync: string;
}
