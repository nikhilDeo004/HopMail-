import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import toast from "react-hot-toast";

import { adminApi } from "@/api/endpoints";
import { PageHeader } from "@/components/common/common";
import { Button, Card, ErrorBox, Spinner, Textarea } from "@/components/ui/ui";

export default function AdminRequests() {
  const queryClient = useQueryClient();
  const [notes, setNotes] = useState({});

  const requestsQuery = useQuery({
    queryKey: ["admin-requests", "Pending"],
    queryFn: async () => (await adminApi.requests("Pending")).data,
  });

  const decisionMutation = useMutation({
    mutationFn: ({ id, decision, note }) =>
      decision === "approve"
        ? adminApi.approve(id, note)
        : adminApi.reject(id, note),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["admin-requests"] });
      await queryClient.invalidateQueries({ queryKey: ["admin-dashboard"] });
      toast.success("Request updated");
    },
    onError: () => toast.error("Could not update the request"),
  });

  if (requestsQuery.isLoading) return <Spinner />;

  const requests = Array.isArray(requestsQuery.data)
    ? requestsQuery.data
    : [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Access requests"
        text="Review client setup requests and approve or reject access."
      />

      <ErrorBox error={requestsQuery.error || decisionMutation.error} />

      {requests.length === 0 ? (
        <Card>
          <p className="text-sm text-muted">No pending requests.</p>
        </Card>
      ) : (
        <div className="space-y-4">
          {requests.map((request) => (
            <Card key={request.id} className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="font-medium">{request.company_name}</h2>
                  <p className="text-sm text-muted">
                    Main account: {request.main_mail}
                  </p>
                  <p className="text-sm text-muted">
                    General mail: {request.general_mail || "Not provided"}
                  </p>
                  <p className="text-sm text-muted">
                    Provider: {request.mail_provider || "Not provided"}
                  </p>
                </div>

                <span className="rounded-full border border-border px-2.5 py-1 text-xs">
                  {request.status}
                </span>
              </div>

              {request.departments?.length > 0 && (
                <div>
                  <h3 className="mb-2 text-sm font-medium">Departments</h3>
                  <ul className="space-y-1 text-sm text-muted">
                    {request.departments.map((department, index) => (
                      <li key={`${department.name}-${index}`}>
                        {department.name} · {department.dept_mail}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <Textarea
                label="Decision note (optional)"
                value={notes[request.id] || ""}
                onChange={(event) =>
                  setNotes((current) => ({
                    ...current,
                    [request.id]: event.target.value,
                  }))
                }
                rows={2}
              />

              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  loading={decisionMutation.isPending}
                  onClick={() =>
                    decisionMutation.mutate({
                      id: request.id,
                      decision: "approve",
                      note: notes[request.id] || "",
                    })
                  }
                >
                  Approve
                </Button>

                <Button
                  type="button"
                  variant="outline"
                  loading={decisionMutation.isPending}
                  onClick={() =>
                    decisionMutation.mutate({
                      id: request.id,
                      decision: "reject",
                      note: notes[request.id] || "",
                    })
                  }
                >
                  Reject
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}