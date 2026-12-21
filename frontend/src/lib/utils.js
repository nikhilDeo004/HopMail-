import { format, formatDistanceToNowStrict } from "date-fns";

export const cn = (...parts) => parts.filter(Boolean).join(" ");

// API timestamps are UTC but may omit "Z"; append it so the browser shows local time.
export const toDate = (value) =>
  value
    ? new Date(/Z$|[+-]\d\d:?\d\d$/.test(value) ? value : `${value}Z`)
    : null;

export const fmtDateTime = (value) =>
  value ? format(toDate(value), "dd MMM yyyy, HH:mm") : "-";

export const fmtAgo = (value) =>
  value
    ? formatDistanceToNowStrict(toDate(value), { addSuffix: true })
    : "-";

export const iso = (date) => date.toISOString().slice(0, 10);
export const daysAgo = (count) => iso(new Date(Date.now() - count * 86400000));
export const today = () => iso(new Date());

export const SENTIMENT_STYLE = {
  Positive: "bg-emerald-500/15 text-emerald-500 border-emerald-500/30",
  Negative: "bg-red-500/15 text-red-500 border-red-500/30",
  Neutral: "bg-zinc-500/15 text-zinc-400 border-zinc-500/30",
};

export const SENTIMENT_HEX = {
  Positive: "#22c55e",
  Negative: "#ef4444",
  Neutral: "#9ca3af",
};

export function saveBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}