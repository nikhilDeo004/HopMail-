import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";

import { adminApi } from "@/api/endpoints";
import { PageHeader, StatCard } from "@/components/common/common";
import { Card, ErrorBox, Spinner } from "@/components/ui/ui";

export default function AdminDashboard() {
  const dashboardQuery = useQuery({
    queryKey: ["admin-dashboard"],
    queryFn: async () => (await adminApi.dashboard()).data,
  });

  const requestsQuery = useQuery({
    queryKey: ["admin-requests", "Pending"],
    queryFn: async () => (await adminApi.requests("Pending")).data,
  });

  if (dashboardQuery.isLoading || requestsQuery.isLoading) {
    return <Spinner />;
  }

  const data = dashboardQuery.data || {};
  const stats = data.stats || data;
  const requests = Array.isArray(requestsQuery.data)
    ? requestsQuery.data
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Admin dashboard"
        text="Review account requests and monitor HopMail."
      />

      <ErrorBox error={dashboardQuery.error || requestsQuery.error} />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatCard label="Pending requests" value={requests.length} />
        <StatCard
          label="Active clients"
          value={stats.active_clients ?? stats.clients_active ?? "—"}
        />
        <StatCard
          label="Total clients"
          value={stats.total_clients ?? stats.clients ?? "—"}
        />
        <StatCard
          label="Total users"
          value={stats.total_users ?? stats.users ?? "—"}
        />
      </div>

      <Card className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          <div>
            <h2 className="font-medium">Pending access requests</h2>
            <p className="text-sm text-muted">
              Review client setup requests waiting for a decision.
            </p>
          </div>

          <Link
            to="/admin/requests"
            className="text-sm font-medium text-brand hover:underline"
          >
            View all
          </Link>
        </div>

        {requests.length === 0 ? (
          <p className="text-sm text-muted">No pending requests.</p>
        ) : (
          <div className="space-y-2">
            {requests.slice(0, 5).map((request) => (
              <div
                key={request.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-border p-3"
              >
                <div>
                  <p className="font-medium">{request.company_name}</p>
                  <p className="text-sm text-muted">{request.main_mail}</p>
                </div>
                <span className="rounded-full border border-border px-2.5 py-1 text-xs">
                  {request.status}
                </span>
              </div>
            ))}
          </div>
        )}
      </Card>

    </div>
  );
}