interface Props {
  connected: boolean;
}

export default function StatusPill({ connected }: Props) {
  return connected ? (
    <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-100 text-emerald-800">
      <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
      Connected
    </span>
  ) : (
    <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-medium bg-ink-200 text-ink-800">
      <span className="h-1.5 w-1.5 rounded-full bg-ink-400" />
      Not connected
    </span>
  );
}
