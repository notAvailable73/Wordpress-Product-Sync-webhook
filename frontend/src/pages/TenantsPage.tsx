import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";

import TenantCard from "../components/TenantCard";
import { listTenants } from "../api/tenants";

export default function TenantsPage() {
  const { data, isLoading, isError, error, refetch } = useQuery({
    queryKey: ["tenants"],
    queryFn: listTenants,
    refetchInterval: 15_000,
  });

  return (
    <div>
      <div className="flex items-end justify-between mb-6">
        <div>
          <h1 className="text-2xl font-semibold text-ink-900">Tenants</h1>
          <p className="text-sm text-ink-600 mt-1">
            Connected WooCommerce stores synced by this service.
          </p>
        </div>
        <Link
          to="/onboard"
          className="px-4 py-2 rounded-md bg-ink-900 text-white text-sm font-medium hover:bg-ink-800"
        >
          + Add my store
        </Link>
      </div>

      {isLoading && (
        <div className="text-ink-600 text-sm">Loading tenants…</div>
      )}

      {isError && (
        <div className="rounded-md border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          <div className="font-medium">Couldn't reach the backend.</div>
          <div className="text-xs mt-1">
            {(error as Error)?.message ?? "Unknown error"}
          </div>
          <button
            type="button"
            onClick={() => refetch()}
            className="mt-2 px-3 py-1 rounded bg-white border border-rose-200 text-rose-800"
          >
            Retry
          </button>
        </div>
      )}

      {data && data.length === 0 && (
        <div className="rounded-lg border border-dashed border-ink-200 bg-white p-10 text-center">
          <div className="text-ink-900 font-medium">No tenants yet.</div>
          <p className="text-sm text-ink-600 mt-1">
            Onboard your first WooCommerce store to see it appear here.
          </p>
          <Link
            to="/onboard"
            className="mt-4 inline-block px-4 py-2 rounded-md bg-ink-900 text-white text-sm font-medium hover:bg-ink-800"
          >
            Add my store
          </Link>
        </div>
      )}

      {data && data.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {data.map((t) => (
            <TenantCard key={t.tenant_id} tenant={t} />
          ))}
        </div>
      )}
    </div>
  );
}
