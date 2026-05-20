import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import EventLog from "../components/EventLog";
import ProductTable from "../components/ProductTable";
import StatusPill from "../components/StatusPill";
import { listEvents, subscribeEvents } from "../api/events";
import {
  disconnectTenant,
  listProducts,
  listTenants,
} from "../api/tenants";
import type { WebhookEvent } from "../types";

const PAGE_SIZE = 25;
const MAX_EVENTS = 200;
const FLASH_WINDOW_MS = 5_000;

export default function TenantDetailPage() {
  const { tenantId = "" } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [page, setPage] = useState(0);
  const [queryInput, setQueryInput] = useState("");
  const [query, setQuery] = useState("");
  const [events, setEvents] = useState<WebhookEvent[]>([]);
  const [streamConnected, setStreamConnected] = useState(false);
  const [recentlyChanged, setRecentlyChanged] = useState<
    Map<number, number>
  >(new Map());

  // Debounce search input.
  useEffect(() => {
    const t = setTimeout(() => {
      setQuery(queryInput);
      setPage(0);
    }, 300);
    return () => clearTimeout(t);
  }, [queryInput]);

  const tenantsQuery = useQuery({
    queryKey: ["tenants"],
    queryFn: listTenants,
  });
  const tenant = tenantsQuery.data?.find((t) => t.tenant_id === tenantId);

  const productsQuery = useQuery({
    queryKey: ["products", tenantId, { page, query }],
    queryFn: () =>
      listProducts(tenantId, {
        limit: PAGE_SIZE,
        skip: page * PAGE_SIZE,
        q: query || undefined,
      }),
    placeholderData: keepPreviousData,
    enabled: Boolean(tenantId),
  });

  const eventsQuery = useQuery({
    queryKey: ["events", tenantId],
    queryFn: () => listEvents(tenantId, { limit: 50 }),
    enabled: Boolean(tenantId),
  });

  useEffect(() => {
    if (eventsQuery.data) {
      setEvents(eventsQuery.data);
    }
  }, [eventsQuery.data]);

  const lastEventIdRef = useRef<string | null>(null);
  useEffect(() => {
    if (!tenantId) return;
    lastEventIdRef.current = eventsQuery.data?.[0]?.id ?? null;

    const stop = subscribeEvents(tenantId, {
      lastId: lastEventIdRef.current,
      onOpen: () => setStreamConnected(true),
      onError: () => setStreamConnected(false),
      onEvent: (evt) => {
        setStreamConnected(true);
        setEvents((prev) => {
          if (evt.id && prev.some((p) => p.id === evt.id)) return prev;
          return [evt, ...prev].slice(0, MAX_EVENTS);
        });
        if (
          evt.status === "ok" &&
          evt.topic?.startsWith("product.") &&
          evt.resource_id != null
        ) {
          const rid = evt.resource_id;
          setRecentlyChanged((prev) => {
            const next = new Map(prev);
            next.set(rid, Date.now());
            return next;
          });
          queryClient.invalidateQueries({
            queryKey: ["products", tenantId],
          });
          queryClient.invalidateQueries({ queryKey: ["tenants"] });
        }
        if (evt.topic === "order.created") {
          queryClient.invalidateQueries({ queryKey: ["tenants"] });
        }
      },
    });
    return () => {
      stop();
      setStreamConnected(false);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenantId]);

  // Sweep stale flash entries.
  useEffect(() => {
    if (recentlyChanged.size === 0) return;
    const id = setInterval(() => {
      const now = Date.now();
      setRecentlyChanged((prev) => {
        let changed = false;
        const next = new Map(prev);
        for (const [k, ts] of next) {
          if (now - ts > FLASH_WINDOW_MS) {
            next.delete(k);
            changed = true;
          }
        }
        return changed ? next : prev;
      });
    }, 1_000);
    return () => clearInterval(id);
  }, [recentlyChanged.size]);

  const flashSet = useMemo(
    () => new Set(recentlyChanged.keys()),
    [recentlyChanged],
  );

  const disconnect = useMutation({
    mutationFn: () => disconnectTenant(tenantId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tenants"] });
      navigate("/");
    },
  });

  if (tenantsQuery.isLoading) {
    return <div className="text-sm text-ink-600">Loading…</div>;
  }

  if (!tenant) {
    return (
      <div className="rounded-md border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        Tenant <span className="font-mono">{tenantId}</span> not found.
        <div className="mt-2">
          <Link to="/" className="underline">
            Back to tenants
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="mb-4">
        <Link to="/" className="text-sm text-ink-600 hover:text-ink-900">
          ← All tenants
        </Link>
      </div>
      <div className="flex items-start justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold text-ink-900">
              {tenant.name}
            </h1>
            <StatusPill connected={tenant.is_connected} />
          </div>
          <div className="text-sm text-ink-600 mt-1 flex flex-wrap gap-x-3 gap-y-1">
            <span className="font-mono">{tenant.tenant_id}</span>
            {tenant.store_url && (
              <a
                href={tenant.store_url}
                target="_blank"
                rel="noreferrer"
                className="hover:text-ink-900"
              >
                {tenant.store_url} ↗
              </a>
            )}
            {tenant.last_full_sync_at && (
              <span>
                Last sync:{" "}
                {new Date(tenant.last_full_sync_at).toLocaleString()}
              </span>
            )}
          </div>
        </div>
        {tenant.is_connected && (
          <button
            type="button"
            onClick={() => {
              if (
                confirm(
                  `Disconnect ${tenant.name}? This deletes the webhooks on your WooCommerce store and disables sync.`,
                )
              ) {
                disconnect.mutate();
              }
            }}
            disabled={disconnect.isPending}
            className="px-4 py-2 rounded-md border border-rose-200 text-rose-700 text-sm font-medium hover:bg-rose-50 disabled:opacity-50"
          >
            {disconnect.isPending ? "Disconnecting…" : "Disconnect"}
          </button>
        )}
      </div>

      {disconnect.isError && (
        <div className="mb-4 rounded-md border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          Disconnect failed: {(disconnect.error as Error).message}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2">
          <ProductTable
            items={productsQuery.data?.items ?? []}
            total={productsQuery.data?.total ?? 0}
            page={page}
            pageSize={PAGE_SIZE}
            loading={productsQuery.isLoading || productsQuery.isFetching}
            recentlyChanged={flashSet}
            onPageChange={setPage}
            query={queryInput}
            onQueryChange={setQueryInput}
          />
        </div>
        <div>
          <EventLog events={events} connected={streamConnected} />
        </div>
      </div>
    </div>
  );
}
