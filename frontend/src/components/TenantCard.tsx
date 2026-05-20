import { Link } from "react-router-dom";
import type { Tenant } from "../types";
import StatusPill from "./StatusPill";

interface Props {
  tenant: Tenant;
}

function formatDate(iso: string | null): string {
  if (!iso) return "Never";
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export default function TenantCard({ tenant }: Props) {
  return (
    <Link
      to={`/tenants/${encodeURIComponent(tenant.tenant_id)}`}
      className="block rounded-lg border border-ink-200 bg-white p-5 hover:border-ink-400 hover:shadow-sm transition"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="font-semibold text-ink-900">{tenant.name}</div>
          <div className="text-xs text-ink-600">{tenant.tenant_id}</div>
        </div>
        <StatusPill connected={tenant.is_connected} />
      </div>
      {tenant.store_url && (
        <div
          className="mt-3 text-xs text-ink-600 truncate"
          title={tenant.store_url}
        >
          {tenant.store_url}
        </div>
      )}
      <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
        <div>
          <div className="text-xs text-ink-600">Products</div>
          <div className="font-semibold text-ink-900">
            {tenant.product_count.toLocaleString()}
          </div>
        </div>
        <div>
          <div className="text-xs text-ink-600">Last sync</div>
          <div className="font-medium text-ink-800 text-xs">
            {formatDate(tenant.last_full_sync_at)}
          </div>
        </div>
      </div>
    </Link>
  );
}
