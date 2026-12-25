import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import toast from "react-hot-toast";

import { adminApi } from "@/api/endpoints";
import { PageHeader } from "@/components/common/common";
import { Button, Card, ErrorBox, Spinner } from "@/components/ui/ui";


function formatDate(value) {
  if (!value) return "—";

  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}


export default function NotificationEmails() {
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: ["admin-failed-notification-emails"],
    queryFn: async () =>
      (
        await adminApi.failedNotificationEmails({
          size: 100,
        })
      ).data,
  });

  const retryMutation = useMutation({
    mutationFn: (id) => adminApi.retryNotificationEmail(id),
    onSuccess: async () => {
      toast.success("Alert email queued for retry");
      await queryClient.invalidateQueries({
        queryKey: ["admin-failed-notification-emails"],
      });
    },
    onError: (error) => {
      toast.error(
        error.response?.data?.detail || "Could not retry the alert email",
      );
    },
  });

  if (query.isLoading) return <Spinner />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Failed alert emails"
        text="Review alert emails that could not be delivered and retry them."
      />

      <ErrorBox error={query.error || retryMutation.error} />

      {!query.data?.length ? (
        <Card>
          <p className="text-sm text-muted">
            No failed alert emails. Failed deliveries will appear here.
          </p>
        </Card>
      ) : (
        <div className="space-y-3">
          {query.data.map((item) => (
            <Card key={item.id} className="space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="font-medium">{item.title}</h2>
                  <p className="mt-1 break-all text-sm text-muted">
                    To: {item.recipient}
                  </p>
                  <p className="text-sm text-muted">
                    {item.company_name || "Platform"} ·{" "}
                    {item.attempts} attempt{item.attempts === 1 ? "" : "s"}
                  </p>
                </div>

                <Button
                  type="button"
                  loading={
                    retryMutation.isPending &&
                    retryMutation.variables === item.id
                  }
                  onClick={() => retryMutation.mutate(item.id)}
                >
                  <RefreshCw className="mr-2 h-4 w-4" />
                  Retry
                </Button>
              </div>

              <div className="rounded-md border border-border p-3 text-sm">
                <p>
                  <span className="font-medium">Last error:</span>{" "}
                  {item.last_error || "No error details recorded"}
                </p>
                <p className="mt-1 text-muted">
                  Created: {formatDate(item.created_at)}
                </p>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}