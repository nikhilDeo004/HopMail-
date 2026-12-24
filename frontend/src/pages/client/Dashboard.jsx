import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { statsApi } from "@/api/endpoints";
import {
  ImportanceBars,
  SentimentDonut,
  SentimentTrend,
} from "@/components/charts/Charts";
import {
  DateRangeBar,
  ImportanceBadge,
  PageHeader,
  SentimentBadge,
  StatCard,
} from "@/components/common/common";
import { Card, Empty, ErrorBox, Spinner } from "@/components/ui/ui";
import { useAuth } from "@/context/AuthContext";
import { useRange } from "@/hooks/useRange";
import TimeAgo from "@/components/common/TimeAgo";
import { HopMark } from "@/components/common/Logo";
import { WatchButton } from "@/components/common/VideoPlayer";
import { today } from "@/lib/utils";
import { tourFor } from "@/lib/videos";


function greeting(date = new Date()) {
  const hour = date.getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

// Today's mail at a glance, always for today whatever range is picked below.
function WelcomeCard({ name, role }) {
  const day = today();
  const todayQuery = useQuery({
    queryKey: ["dashboard", { date_from: day, date_to: day }],
    queryFn: async () =>
      (await statsApi.dashboard({ date_from: day, date_to: day })).data,
    refetchInterval: 30000,
  });
  const kpis = todayQuery.data?.kpis;
  const received = kpis?.received ?? 0;
  const attention = (kpis?.important ?? 0) + (kpis?.negative ?? 0);
  const firstName = (name || "").trim().split(/\s+/)[0];

  return (
    <div className="mb-6 flex items-center gap-4 rounded-xl border border-border bg-surface p-4">
      <HopMark
        pose={received ? "idle" : "droop"}
        className="h-12 w-12"
        fill="var(--surface)"
      />
      <div className="min-w-0 flex-1">
        <p className="text-lg font-semibold tracking-tight">
          {greeting()}
          {firstName ? `, ${firstName}` : ""}
        </p>
        <p className="text-sm text-muted">
          {todayQuery.isLoading
            ? "Counting today's mail…"
            : received
              ? `${received} ${received === 1 ? "mail" : "mails"} hopped in today${
                  attention ? ` · ${attention} need${attention === 1 ? "s" : ""} attention` : ""
                }.`
              : "No mail has hopped in yet today."}
        </p>
      </div>
      <WatchButton
        video={tourFor(role)}
        label="Tour"
        variant="ghost"
        className="hidden shrink-0 sm:inline-flex"
      />
    </div>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const base = user.role === "DeptHead" ? "/department" : "/client";
  const [range, setRange] = useRange();

  const query = useQuery({
    queryKey: ["dashboard", range],
    queryFn: async () => (await statsApi.dashboard(range)).data,
    refetchInterval: 30000,
  });

  if (query.isLoading) return <Spinner />;
  if (query.error) return <ErrorBox error={query.error} />;

  const {
    kpis,
    by_department: departments,
    sentiment,
    importance,
    sentiment_trend: trend,
    attention,
  } = query.data;

  return (
    <>
      <WelcomeCard name={user.name} role={user.role} />

      <PageHeader
        title={
          user.role === "DeptHead"
            ? `${user.department_name} dashboard`
            : "Dashboard"
        }
        text="Live numbers from your mail."
      >
        <DateRangeBar value={range} onChange={setRange} />
      </PageHeader>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
        <StatCard label="Received" value={kpis.received} />
        <StatCard label="Routed" value={kpis.routed} />
        <StatCard
          label="General"
          value={kpis.general}
          hint="Unsure mail"
        />
        <StatCard
          label="Failed"
          value={kpis.failed}
          tone={kpis.failed ? "text-red-500" : ""}
        />
        <StatCard
          label="Important"
          value={kpis.important}
          tone="text-amber-500"
        />
        <StatCard
          label="Negative"
          value={kpis.negative}
          tone="text-red-500"
        />
      </div>

      <h2 className="mb-3 mt-8 text-sm font-medium text-muted">
        Departments
      </h2>

      {!departments.length ? (
        <Empty title="No departments" />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {departments.map((department) => (
            <Link
              key={department.id ?? "general"}
              to={`${base}/mails${
                department.id
                  ? `?department_id=${department.id}`
                  : "?department_id=0"
              }`}
            >
              <Card className="transition hover:border-brand">
                <p className="font-medium">{department.name}</p>
                <div className="mt-3 grid grid-cols-4 gap-2 text-center text-xs">
                  {[
                    ["Received", department.received],
                    ["Routed", department.routed],
                    ["Important", department.important],
                    ["Negative", department.negative],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <p className="text-lg font-semibold">{value}</p>
                      <p className="text-muted">{label}</p>
                    </div>
                  ))}
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}

      <div className="mt-8 grid gap-4 lg:grid-cols-3">
        <Card>
          <h3 className="mb-2 text-sm font-medium">Sentiment</h3>
          <SentimentDonut data={sentiment} />
        </Card>

        <Card>
          <h3 className="mb-2 text-sm font-medium">Importance</h3>
          <ImportanceBars data={importance} />
        </Card>

        <Card>
          <h3 className="mb-2 text-sm font-medium">Sentiment over time</h3>
          <SentimentTrend data={trend} />
        </Card>
      </div>

      <h2 className="mb-3 mt-8 text-sm font-medium text-muted">
        Needs attention (Important or Negative)
      </h2>

      {!attention.length ? (
        <Empty title="Nothing needs attention" />
      ) : (
        <div className="divide-y divide-border rounded-xl border border-border">
          {attention.map((mail) => (
            <Link
              key={mail.id}
              to={`${base}/mails?open=${mail.id}`}
              className="flex flex-wrap items-center justify-between gap-2 p-3 hover:bg-surface"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-medium">
                  {mail.subject || "(no subject)"}
                </p>
                <p className="text-xs text-muted">
                  {mail.department || "General"} · <TimeAgo value={mail.received_at} />
                </p>
              </div>

              <div className="flex gap-2">
                <SentimentBadge value={mail.sentiment} />
                <ImportanceBadge
                  level={
                    mail.importance
                      ? { name: mail.importance, color: mail.color }
                      : null
                  }
                />
              </div>
            </Link>
          ))}
        </div>
      )}
    </>
  );
}