import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";

import { adminApi } from "@/api/endpoints";
import { DateRangeBar, PageHeader, StatCard } from "@/components/common/common";
import { SimpleBars } from "@/components/charts/Charts";
import { Card, ErrorBox, Spinner } from "@/components/ui/ui";
import { useRange } from "@/hooks/useRange";


function formatDate(value) {
  if (!value) return "No recent poll recorded";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "No recent poll recorded" : date.toLocaleString();
}


function Section({ title, description, action, children }) {
  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-semibold">{title}</h2>
          {description && <p className="mt-1 text-sm text-muted">{description}</p>}
        </div>
        {action}
      </div>
      {children}
    </Card>
  );
}


function EmptyState({ children }) {
  return <p className="rounded-lg border border-border px-4 py-6 text-center text-sm text-muted">{children}</p>;
}


export default function AdminAnalytics() {
  const [range, setRange] = useRange();
  const [activeSection, setActiveSection] = useState("overview");
  const query = useQuery({
    queryKey: ["admin-operations-analytics", range],
    queryFn: async () => (await adminApi.analytics(range)).data,
    refetchInterval: 30000,
  });

  const data = query.data;
  const health = data?.health;
  const routing = data?.routing;
  const ai = data?.ai_quality;
  const notifications = data?.notifications;
  const usage = data?.usage;
  const sections = [
    {
      key: "health",
      title: "Platform health",
      description: "Inbox connections, worker activity, and processing backlog.",
      summary: `${health?.stale_inboxes ?? 0} stale inboxes · ${health?.polling_errors ?? 0} polling errors`,
    },
    {
      key: "routing",
      title: "Routing reliability",
      description: "Forwarding outcomes, retries, and clients with failures.",
      summary: `${routing?.failed ?? 0} forwarding failures · ${routing?.success_percent ?? "—"}% success`,
    },
    {
      key: "ai",
      title: "AI quality",
      description: "Uncertain classifications, human corrections, and model health.",
      summary: `${ai?.uncertain ?? 0} need review · ${ai?.human_corrections ?? 0} corrections`,
    },
    {
      key: "notifications",
      title: "Notification delivery",
      description: "Sent, pending, and failed email alerts.",
      summary: `${notifications?.failed ?? 0} failed alerts · ${notifications?.pending ?? 0} pending`,
    },
    {
      key: "usage",
      title: "Platform usage",
      description: "Active clients and users, with mail activity over time.",
      summary: `${usage?.active_users ?? 0} active users · ${usage?.messages_received ?? 0} messages`,
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Platform operations"
        text="Monitor HopMail health, routing, AI quality, alerts and adoption."
      >
        <DateRangeBar value={range} onChange={setRange} />
      </PageHeader>

      <ErrorBox error={query.error} />
      {query.isLoading && <Spinner />}

      {data && (
        <div className="space-y-4">
          {activeSection === "overview" ? (
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {sections.map((section) => (
                <Card key={section.key} className="flex min-h-40 flex-col justify-between gap-4">
                  <div>
                    <h2 className="font-semibold">{section.title}</h2>
                    <p className="mt-1 text-sm text-muted">{section.description}</p>
                    <p className="mt-3 text-sm font-medium">{section.summary}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setActiveSection(section.key)}
                    className="self-start rounded-md border border-border px-3 py-2 text-sm font-medium hover:bg-bg"
                  >
                    Open {section.title}
                  </button>
                </Card>
              ))}
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setActiveSection("overview")}
                className="rounded-md border border-border px-3 py-2 text-sm font-medium hover:bg-surface"
              >
                ← All sections
              </button>
              {sections.map((section) => (
                <button
                  key={section.key}
                  type="button"
                  aria-pressed={activeSection === section.key}
                  onClick={() => setActiveSection(section.key)}
                  className={`rounded-md border px-3 py-2 text-sm transition ${
                    activeSection === section.key
                      ? "border-brand bg-brand text-brand-text"
                      : "border-border hover:bg-surface"
                  }`}
                >
                  {section.title}
                </button>
              ))}
            </div>
          )}

          {activeSection === "health" && (
          <Section
            title="Platform health"
            description="Current mailbox and processing status. Polling activity is used as the worker health signal."
            action={
              <div className="flex gap-3">
                <Link to="/admin/error-logs?source=worker" className="text-sm text-brand hover:underline">
                  Worker errors
                </Link>
                <Link to="/admin/error-logs" className="text-sm text-brand hover:underline">
                  All error logs
                </Link>
              </div>
            }
          >
            <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
              <StatCard label="Active clients" value={health.active_clients} />
              <StatCard label="Connected inboxes" value={health.connected_inboxes} />
              <StatCard label="Stale inboxes" value={health.stale_inboxes} />
              <StatCard label="Polling errors" value={health.polling_errors} />
              <StatCard
                label="Worker activity"
                value={health.worker_status}
                hint={`Last poll: ${formatDate(health.last_poll_at)}`}
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <StatCard label="Mail awaiting analysis" value={health.pending_analysis} />
              <StatCard label="Reanalysis jobs queued or running" value={health.queued_reanalysis_jobs} />
              <StatCard label="Failed reanalysis jobs" value={health.failed_reanalysis_jobs} />
            </div>

            <div>
              <div className="mb-2 flex items-center justify-between gap-3">
                <h3 className="text-sm font-medium">Clients needing attention</h3>
                <Link to="/admin/clients" className="text-sm text-brand hover:underline">
                  Manage clients
                </Link>
              </div>
              {!health.attention_clients?.length ? (
                <EmptyState>All active client inboxes look healthy.</EmptyState>
              ) : (
                <div className="overflow-x-auto rounded-lg border border-border">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-bg text-xs uppercase text-muted">
                      <tr>
                        <th className="px-3 py-2">Client</th>
                        <th className="px-3 py-2">Issue</th>
                        <th className="px-3 py-2">Last poll</th>
                        <th className="px-3 py-2">Follow-up</th>
                      </tr>
                    </thead>
                    <tbody>
                      {health.attention_clients.map((client) => (
                        <tr key={client.id} className="border-t border-border">
                          <td className="px-3 py-2 font-medium">
                            <Link to={`/admin/clients#client-${client.id}`} className="text-brand hover:underline">
                              {client.company_name}
                            </Link>
                          </td>
                          <td className="px-3 py-2 text-amber-500">{client.issues.join(" · ")}</td>
                          <td className="px-3 py-2 text-muted">{formatDate(client.last_polled_at)}</td>
                          <td className="px-3 py-2">
                            <Link to={`/admin/error-logs?client_id=${client.id}`} className="text-brand hover:underline">
                              Client logs
                            </Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {health.attention_clients_total > health.attention_clients.length && (
                    <p className="border-t border-border px-3 py-2 text-xs text-muted">
                      Showing {health.attention_clients.length} of {health.attention_clients_total} clients needing attention.
                    </p>
                  )}
                </div>
              )}
            </div>
          </Section>
          )}

          {activeSection === "routing" && (
          <Section
            title="Routing reliability"
            description="Forwarding outcomes for the selected period. Retry requests are tracked from this release onward."
          >
            <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
              <StatCard label="Messages received" value={routing.received} />
              <StatCard label="Forwarded" value={routing.forwarded} />
              <StatCard label="Forwarding failures" value={routing.failed} />
              <StatCard label="Manual retry requests" value={routing.retry_requests} />
              <StatCard
                label="Forward success rate"
                value={routing.success_percent == null ? "—" : `${routing.success_percent}%`}
                hint="Forwarded ÷ (forwarded + failed)"
              />
            </div>
            <p className="text-xs text-muted">
              {routing.general} messages stayed in the client’s General inbox and were not forwarded to a department.
            </p>
            {routing.clients_with_failures?.length > 0 && (
              <div>
                <h3 className="mb-2 text-sm font-medium">Clients with forwarding failures</h3>
                <div className="overflow-x-auto rounded-lg border border-border">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-bg text-xs uppercase text-muted">
                      <tr>
                        <th className="px-3 py-2">Client</th>
                        <th className="px-3 py-2">Failures</th>
                        <th className="px-3 py-2">Follow-up</th>
                      </tr>
                    </thead>
                    <tbody>
                      {routing.clients_with_failures.map((client) => (
                        <tr key={client.id} className="border-t border-border">
                          <td className="px-3 py-2 font-medium">
                            <Link to={`/admin/clients#client-${client.id}`} className="text-brand hover:underline">
                              {client.company_name}
                            </Link>
                          </td>
                          <td className="px-3 py-2 text-red-500">{client.failure_count}</td>
                          <td className="px-3 py-2">
                            <Link to={`/admin/error-logs?client_id=${client.id}`} className="text-brand hover:underline">
                              Client logs
                            </Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </Section>
          )}

          {activeSection === "ai" && (
          <Section
            title="AI quality"
            description="Aggregate signals from reviewed classifications, uncertainty and model calls; no message content is shown."
            action={
              <Link to="/admin/error-logs?source=llm" className="text-sm text-brand hover:underline">
                View AI error logs
              </Link>
            }
          >
            <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
              <StatCard label="Analyzed messages" value={ai.analyzed} />
              <StatCard label="Needs review" value={ai.uncertain} />
              <StatCard label="Human corrections" value={ai.human_corrections} />
              <StatCard
                label="Reviewed department accuracy"
                value={ai.reviewed_accuracy_percent == null ? "—" : `${ai.reviewed_accuracy_percent}%`}
                hint={`${ai.reviewed_accuracy_sample_size} human-reviewed messages`}
              />
              <StatCard label="AI call failures" value={ai.llm_failures} />
              <StatCard
                label="Average AI response"
                value={ai.avg_llm_latency_ms == null ? "—" : `${Math.round(ai.avg_llm_latency_ms)} ms`}
              />
            </div>
            <div>
              <h3 className="mb-2 text-sm font-medium">Reviewed department accuracy over time</h3>
              <p className="mb-2 text-xs text-muted">
                Accuracy is calculated only for messages with a human-reviewed department label.
              </p>
              {ai.department_accuracy_trend?.length ? (
                <SimpleBars
                  data={ai.department_accuracy_trend}
                  x="date"
                  y="accuracy_percent"
                  color="#34d399"
                  height={220}
                />
              ) : (
                <EmptyState>No human-reviewed department labels in this period yet.</EmptyState>
              )}
            </div>
            {ai.clients_needing_review?.length > 0 && (
              <div>
                <h3 className="mb-2 text-sm font-medium">Clients with classifications needing review</h3>
                <div className="overflow-x-auto rounded-lg border border-border">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-bg text-xs uppercase text-muted">
                      <tr>
                        <th className="px-3 py-2">Client</th>
                        <th className="px-3 py-2">Messages to review</th>
                        <th className="px-3 py-2">Follow-up</th>
                      </tr>
                    </thead>
                    <tbody>
                      {ai.clients_needing_review.map((client) => (
                        <tr key={client.id} className="border-t border-border">
                          <td className="px-3 py-2 font-medium">
                            <Link to={`/admin/clients#client-${client.id}`} className="text-brand hover:underline">
                              {client.company_name}
                            </Link>
                          </td>
                          <td className="px-3 py-2 text-amber-500">{client.review_count}</td>
                          <td className="px-3 py-2">
                            <Link to={`/admin/error-logs?client_id=${client.id}`} className="text-brand hover:underline">
                              Client logs
                            </Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </Section>
          )}

          {activeSection === "notifications" && (
          <Section
            title="Notification delivery"
            description="Email alerts created during the selected period."
            action={
              <Link to="/admin/notification-emails" className="text-sm text-brand hover:underline">
                Review failed alerts
              </Link>
            }
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <StatCard label="Delivered" value={notifications.sent} />
              <StatCard label="Failed" value={notifications.failed} />
              <StatCard label="Pending" value={notifications.pending} />
            </div>
          </Section>
          )}

          {activeSection === "usage" && (
          <Section
            title="Platform usage"
            description="Adoption and mail volume across all client accounts for the selected period."
          >
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <StatCard label="Active clients" value={usage.active_clients} hint="Current client accounts" />
              <StatCard label="Clients with mail" value={usage.clients_with_mail} />
              <StatCard label="Active users" value={usage.active_users} hint="Signed in during this period" />
              <StatCard label="Messages received" value={usage.messages_received} />
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <div>
                <h3 className="mb-2 text-sm font-medium">Mail volume by day</h3>
                <SimpleBars
                  data={usage.by_day || []}
                  x="date"
                  y="messages"
                  color="#8ab4ff"
                  height={220}
                />
              </div>
              <div>
                <h3 className="mb-2 text-sm font-medium">Clients receiving mail by day</h3>
                <SimpleBars
                  data={usage.by_day || []}
                  x="date"
                  y="clients"
                  color="#a78bfa"
                  height={220}
                />
              </div>
              <div>
                <h3 className="mb-2 text-sm font-medium">Users last signed in by day</h3>
                <SimpleBars
                  data={usage.users_by_day || []}
                  x="date"
                  y="users"
                  color="#34d399"
                  height={220}
                />
              </div>
            </div>
          </Section>
          )}
        </div>
      )}
    </div>
  );
}
