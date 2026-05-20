interface Props {
  steps: { key: string; label: string }[];
  current: number;
}

export default function Wizard({ steps, current }: Props) {
  return (
    <ol className="flex items-center gap-2 mb-8">
      {steps.map((step, idx) => {
        const state =
          idx < current ? "done" : idx === current ? "active" : "pending";
        return (
          <li key={step.key} className="flex items-center gap-2 flex-1">
            <div
              className={`h-7 w-7 rounded-full grid place-items-center text-xs font-semibold ${
                state === "done"
                  ? "bg-emerald-500 text-white"
                  : state === "active"
                    ? "bg-ink-900 text-white"
                    : "bg-ink-200 text-ink-600"
              }`}
            >
              {state === "done" ? "✓" : idx + 1}
            </div>
            <div
              className={`text-xs font-medium ${
                state === "pending" ? "text-ink-600" : "text-ink-900"
              }`}
            >
              {step.label}
            </div>
            {idx < steps.length - 1 && (
              <div className="flex-1 h-px bg-ink-200 ml-2" />
            )}
          </li>
        );
      })}
    </ol>
  );
}
