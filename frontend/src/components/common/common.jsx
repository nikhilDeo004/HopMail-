import { cn, daysAgo, SENTIMENT_STYLE, today } from "@/lib/utils";


export const SentimentBadge = ({ value }) =>
  value ? (
    <span
      className={cn(
        "inline-block rounded-full border px-2 py-0.5 text-xs",
        SENTIMENT_STYLE[value],
      )}
    >
      {value}
    </span>
  ) : (
    <span className="text-xs text-muted">pending</span>
  );


export const ImportanceBadge = ({ level }) =>
  level ? (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-border px-2 py-0.5 text-xs">
      <i
        className="h-2 w-2 rounded-full"
        style={{ background: level.color }}
      />
      {level.name}
    </span>
  ) : (
    <span className="text-xs text-muted">pending</span>
  );


const STATUS = {
  Active: "text-emerald-500",
  Pending: "text-amber-500",
  Denied: "text-red-500",
  Suspended: "text-red-500",
  Sent: "text-emerald-500",
  General: "text-amber-500",
  Failed: "text-red-500",
};


export const StatusText = ({ value }) => (
  <span className={cn("text-xs font-medium", STATUS[value] || "text-muted")}>
    {value}
  </span>
);


export const StatCard = ({ label, value, hint, tone }) => (
  <div className="rounded-xl border border-border bg-surface p-4">
    <p className="text-xs uppercase tracking-wide text-muted">{label}</p>
    <p className={cn("mt-1 text-2xl font-semibold", tone)}>
      {value ?? "-"}
    </p>
    {hint && <p className="mt-0.5 text-xs text-muted">{hint}</p>}
  </div>
);


export const PageHeader = ({ title, text, children }) => (
  <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
    <div>
      <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
      {text && <p className="mt-1 text-sm text-muted">{text}</p>}
    </div>
    <div className="flex items-center gap-2">{children}</div>
  </div>
);


// Date range with quick presets. onChange receives { date_from, date_to }.
export function DateRangeBar({ value, onChange }) {
  const presets = [
    ["Today", 0],
    ["7 days", 6],
    ["30 days", 29],
    ["90 days", 89],
  ];

  const setPreset = (days) =>
    onChange({ date_from: daysAgo(days), date_to: today() });

  const inputClass =
    "rounded-md border border-border bg-bg px-2 py-1.5 text-sm";

  return (
    <div className="flex flex-wrap items-center gap-2">
      {presets.map(([label, days]) => (
        <button
          key={label}
          onClick={() => setPreset(days)}
          className="rounded-md border border-border px-2.5 py-1.5 text-xs hover:bg-surface"
        >
          {label}
        </button>
      ))}

      <input
        type="date"
        className={inputClass}
        value={value.date_from}
        onChange={(event) =>
          onChange({ ...value, date_from: event.target.value })
        }
        aria-label="From"
      />

      <input
        type="date"
        className={inputClass}
        value={value.date_to}
        onChange={(event) =>
          onChange({ ...value, date_to: event.target.value })
        }
        aria-label="To"
      />
    </div>
  );
}