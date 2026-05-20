import type { Product } from "../types";

interface Props {
  items: Product[];
  total: number;
  page: number;
  pageSize: number;
  loading?: boolean;
  recentlyChanged: Set<number>;
  onPageChange: (next: number) => void;
  query: string;
  onQueryChange: (q: string) => void;
}

function formatPrice(value: number | null): string {
  if (value == null) return "—";
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function stockBadge(p: Product) {
  const label = p.stock_status ?? "unknown";
  const map: Record<string, string> = {
    instock: "bg-emerald-100 text-emerald-800",
    outofstock: "bg-rose-100 text-rose-800",
    onbackorder: "bg-amber-100 text-amber-800",
  };
  const tone = map[label] ?? "bg-ink-200 text-ink-800";
  return (
    <span
      className={`inline-block px-2 py-0.5 rounded-full text-[11px] font-medium ${tone}`}
    >
      {label}
      {p.stock_quantity != null ? ` · ${p.stock_quantity}` : ""}
    </span>
  );
}

export default function ProductTable({
  items,
  total,
  page,
  pageSize,
  loading,
  recentlyChanged,
  onPageChange,
  query,
  onQueryChange,
}: Props) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const start = total === 0 ? 0 : page * pageSize + 1;
  const end = Math.min(total, (page + 1) * pageSize);

  return (
    <div className="rounded-lg border border-ink-200 bg-white">
      <div className="flex items-center gap-3 px-4 py-3 border-b border-ink-200">
        <div className="font-semibold text-ink-900">Products</div>
        <div className="text-xs text-ink-600">
          {total.toLocaleString()} total
        </div>
        <div className="flex-1" />
        <input
          type="search"
          placeholder="Search by name…"
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          className="px-3 py-1.5 rounded-md border border-ink-200 text-sm focus:outline-none focus:ring-2 focus:ring-ink-900/10"
        />
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-ink-50 text-ink-600 text-xs uppercase tracking-wide">
            <tr>
              <th className="text-left font-medium px-4 py-2 w-12"></th>
              <th className="text-left font-medium px-4 py-2">Name</th>
              <th className="text-left font-medium px-4 py-2">SKU</th>
              <th className="text-right font-medium px-4 py-2">Price</th>
              <th className="text-left font-medium px-4 py-2">Stock</th>
              <th className="text-left font-medium px-4 py-2">Status</th>
              <th className="text-left font-medium px-4 py-2 w-12"></th>
            </tr>
          </thead>
          <tbody>
            {loading && items.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-ink-600">
                  Loading products…
                </td>
              </tr>
            )}
            {!loading && items.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-10 text-center text-ink-600">
                  No products yet. The initial sync runs in the background after
                  connecting.
                </td>
              </tr>
            )}
            {items.map((p) => {
              const flash = recentlyChanged.has(p.product_id);
              return (
                <tr
                  key={p.product_id}
                  className={`border-t border-ink-100 ${flash ? "animate-flash" : ""}`}
                >
                  <td className="px-4 py-2">
                    {p.image ? (
                      <img
                        src={p.image}
                        alt=""
                        className="h-8 w-8 rounded object-cover border border-ink-100"
                      />
                    ) : (
                      <div className="h-8 w-8 rounded bg-ink-100" />
                    )}
                  </td>
                  <td className="px-4 py-2">
                    <div className="font-medium text-ink-900">{p.name}</div>
                    <div className="text-xs text-ink-600">#{p.product_id}</div>
                  </td>
                  <td className="px-4 py-2 text-ink-800">{p.sku || "—"}</td>
                  <td className="px-4 py-2 text-right tabular-nums">
                    {formatPrice(p.price)}
                  </td>
                  <td className="px-4 py-2">{stockBadge(p)}</td>
                  <td className="px-4 py-2 text-ink-800">{p.status || "—"}</td>
                  <td className="px-4 py-2">
                    {p.permalink && (
                      <a
                        href={p.permalink}
                        target="_blank"
                        rel="noreferrer"
                        className="text-ink-600 hover:text-ink-900"
                        title="Open in WooCommerce"
                      >
                        ↗
                      </a>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between px-4 py-3 border-t border-ink-200 text-sm">
        <div className="text-ink-600 text-xs">
          {start}–{end} of {total.toLocaleString()}
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onPageChange(Math.max(0, page - 1))}
            disabled={page === 0 || loading}
            className="px-3 py-1 rounded border border-ink-200 text-ink-800 disabled:opacity-40"
          >
            Prev
          </button>
          <div className="text-xs text-ink-600">
            Page {page + 1} / {totalPages}
          </div>
          <button
            type="button"
            onClick={() => onPageChange(Math.min(totalPages - 1, page + 1))}
            disabled={page >= totalPages - 1 || loading}
            className="px-3 py-1 rounded border border-ink-200 text-ink-800 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}
