import { API_BASE_URL, apiFetch } from "./client";
import type { WebhookEvent } from "../types";

export interface ListEventsParams {
  limit?: number;
  since?: string;
}

export function listEvents(
  tenantId: string,
  params: ListEventsParams = {},
): Promise<WebhookEvent[]> {
  const search = new URLSearchParams();
  if (params.limit !== undefined) search.set("limit", String(params.limit));
  if (params.since) search.set("since", params.since);
  const qs = search.toString();
  return apiFetch<WebhookEvent[]>(
    `/tenants/${encodeURIComponent(tenantId)}/events${qs ? `?${qs}` : ""}`,
  );
}

export interface SubscribeOptions {
  lastId?: string | null;
  onEvent: (event: WebhookEvent) => void;
  onError?: (err: Event) => void;
  onOpen?: () => void;
}

export function subscribeEvents(
  tenantId: string,
  options: SubscribeOptions,
): () => void {
  const params = new URLSearchParams();
  if (options.lastId) params.set("last_id", options.lastId);
  const qs = params.toString();
  const url = `${API_BASE_URL}/tenants/${encodeURIComponent(tenantId)}/events/stream${qs ? `?${qs}` : ""}`;

  const es = new EventSource(url);
  es.onmessage = (msg) => {
    try {
      const parsed = JSON.parse(msg.data) as WebhookEvent;
      options.onEvent(parsed);
    } catch (err) {
      console.error("Failed to parse SSE event", err, msg.data);
    }
  };
  if (options.onOpen) {
    es.onopen = () => options.onOpen?.();
  }
  if (options.onError) {
    es.onerror = (err) => options.onError?.(err);
  }

  return () => es.close();
}
