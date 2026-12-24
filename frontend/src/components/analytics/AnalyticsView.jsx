import { useQuery } from "@tanstack/react-query";
import { useRef } from "react";

import {
  ImportanceBars,
  SentimentByDepartment,
  SentimentDonut,
  SentimentTrend,
  SimpleBars,
  StackedByDept,
  VolumeTrend,
} from "@/components/charts/Charts";
import {
  DateRangeBar,
  PageHeader,
  StatCard,
} from "@/components/common/common";
import { Card, ErrorBox, Spinner } from "@/components/ui/ui";
import { useRange } from "@/hooks/useRange";
import DownloadMenu from "./DownloadMenu";

function trailingSentimentDays(data) {
  const from = data?.range?.from;
  const to = data?.range?.to;
  if (!from || !to) return [];

  const rangeStart = new Date(`${from}T00:00:00Z`);
  const rangeEnd = new Date(`${to}T00:00:00Z`);
  if (Number.isNaN(rangeStart.getTime()) || Number.isNaN(rangeEnd.getTime())) {
    return [];
  }

  const trailingStart = new Date(rangeEnd);
  trailingStart.setUTCDate(trailingStart.getUTCDate() - 4);
  const firstDay = new Date(
    Math.max(rangeStart.getTime(), trailingStart.getTime()),
  );
  if (firstDay > rangeEnd) return [];

  const byDate = new Map(
    (data.sentiment_trend || []).map((row) => [row.date, row]),
  );
  const days = [];
  for (
    const day = new Date(firstDay);
    day <= rangeEnd;
    day.setUTCDate(day.getUTCDate() + 1)
  ) {
    const date = day.toISOString().slice(0, 10);
    const counts = byDate.get(date) || {};
    days.push({
      date,
      Positive: counts.Positive || 0,
      Negative: counts.Negative || 0,
      Neutral: counts.Neutral || 0,
    });
  }
  return days;
}

export default function AnalyticsView({
  title,
  text,
  queryFn,
  reportFn,
  extra = {},
  keyBase = "analytics",
}) {
  const [range, setRange] = useRange();
  const reportRef = useRef(null);
  const params = { ...range, ...(extra.params || {}) };

  const query = useQuery({
    queryKey: [keyBase, params],
    queryFn: async () => (await queryFn(params)).data,
  });

  const data = query.data;
  const kpis = data?.kpis;
  const reportFrom = data?.range?.from || range.date_from;
  const reportTo = data?.range?.to || range.date_to;
  const reportName = `HopMail_Analytics_Report_${reportFrom}_to_${reportTo}`;
  const recentSentimentTrend = trailingSentimentDays(data);

  return (
    <>
      <PageHeader title={title} text={text}>
        {extra.element}
        <DateRangeBar value={range} onChange={setRange} />
        <DownloadMenu
          targetRef={reportRef}
          reportFn={reportFn}
          params={params}
          name={reportName}
        />
      </PageHeader>

      <ErrorBox error={query.error} />

      {query.isLoading && <Spinner />}

      {data && kpis && (
        <div ref={reportRef} className="space-y-4 bg-bg p-1">
          <p className="text-xs text-muted">
            Report period: {data.range?.from} to {data.range?.to}
            {" · "}Filters: {data.filters || "All departments"}
            {" · "}Timezone: {data.timezone || "UTC"}
          </p>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            <StatCard label="Received" value={kpis.received} />
            <StatCard label="Routed" value={kpis.routed} />
            <StatCard label="General" value={kpis.general} />
            <StatCard label="Failed" value={kpis.failed} />
            <StatCard label="Important" value={kpis.important} />
            <StatCard label="Needs review" value={kpis.needs_review} />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="Mail by department">
              <SimpleBars
                data={data.by_department || []}
                x="name"
                y="received"
              />
            </Card>

            <Card title="Mail volume by day">
              <VolumeTrend data={data.volume?.by_day || []} />
            </Card>

            <Card title="Importance">
              <ImportanceBars data={data.importance || []} />
            </Card>

            <Card title="Importance by department">
              <StackedByDept data={data.importance_by_department || []} />
            </Card>

            <Card title="Sentiment">
              <SentimentDonut data={data.sentiment || {}} />
            </Card>

            <Card title="Sentiment over time">
              <SentimentTrend data={recentSentimentTrend} />
            </Card>

            <Card title="Sentiment by department">
              <SentimentByDepartment
                data={data.sentiment_by_department || []}
              />
            </Card>

            <Card title="Top senders">
              {data.top_senders?.length ? (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr>
                        <th className="py-2 pr-4">Sender</th>
                        <th className="py-2 text-right">Messages</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.top_senders.map((sender) => (
                        <tr
                          key={sender.sender}
                          className="border-t border-border"
                        >
                          <td className="py-2 pr-4">{sender.sender}</td>
                          <td className="py-2 text-right">{sender.count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="text-sm text-muted">
                  No sender data for this period.
                </p>
              )}
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
