import type { WebhookEvent } from "../types";

interface Props {
  events: WebhookEvent[];
  connected: boolean;
}

function topicTone(event: WebhookEvent): string {
  if (event.status === "error") return "bg-rose-100 text-rose-800";
  if (event.status === "ignored") return "bg-ink-200 text-ink-800";
  switch (event.action) {
    case "created":
      return "bg-emerald-100 text-emerald-800";
    case "updated":
      return "bg-blue-100 text-blue-800";
    case "deleted":
      return "bg-rose-100 text-rose-800";
    case "order_placed":
      return "bg-violet-100 text-violet-800";
    default:
      return "bg-ink-200 text-ink-800";
  }
}

function formatTime(iso: string | null): string {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleTimeString();
  } catch {
    return iso;
  }
}

export default function EventLog({ events, connected }: Props) {
  return (
    <div className="rounded-lg border border-ink-200 bg-white flex flex-col h-[calc(100vh-12rem)] sticky top-6">
      <div className="px-4 py-3 border-b border-ink-200 flex items-center gap-2">
        <div className="font-semibold text-ink-900">Live event log</div>
        <div className="flex-1" />
        <span
          className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-medium ${
            connected
              ? "bg-emerald-100 text-emerald-800"
              : "bg-amber-100 text-amber-800"
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${connected ? "bg-emerald-500 animate-pulse" : "bg-amber-500"}`}
          />
          {connected ? "Live" : "Connecting…"}
        </span>
      </div>
      <div className="flex-1 overflow-y-auto">
        {events.length === 0 ? (
          <div className="p-6 text-sm text-ink-600">
            No events yet. Try editing a product in your WooCommerce admin —
            it'll show up here within ~1s.
          </div>
        ) : (
          <ul className="divide-y divide-ink-100">
            {events.map((evt, idx) => (
              <li key={evt.id ?? idx} className="px-4 py-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`inline-block px-2 py-0.5 rounded-full text-[11px] font-medium ${topicTone(evt)}`}
                  >
                    {evt.topic}
                  </span>
                  <span className="text-[11px] text-ink-600">
                    {formatTime(evt.received_at)}
                  </span>
                </div>
                <div className="mt-1 text-ink-900 text-sm">
                  {evt.resource_name ?? (
                    <span className="text-ink-600 italic">no name</span>
                  )}
                  {evt.resource_id != null && (
                    <span className="text-ink-600 text-xs">
                      {" "}
                      #{evt.resource_id}
                    </span>
                  )}
                </div>
                {evt.status === "error" && evt.error && (
                  <div className="mt-1 text-xs text-rose-700 font-mono">
                    {evt.error}
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
