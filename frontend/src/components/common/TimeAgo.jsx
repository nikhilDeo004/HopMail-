import { fmtAgo, fmtDateTime } from "@/lib/utils";

// "3 hours ago", with the exact date and time shown when you point at it.
export default function TimeAgo({ value, className }) {
  if (!value) return <span className={className}>-</span>;

  return (
    <time dateTime={String(value)} title={fmtDateTime(value)} className={className}>
      {fmtAgo(value)}
    </time>
  );
}
