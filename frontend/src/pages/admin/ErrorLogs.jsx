import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { adminApi } from "@/api/endpoints";
import DownloadMenu from "@/components/analytics/DownloadMenu";
import { PageHeader } from "@/components/common/common";
import { Button, Card, ErrorBox, Select, Spinner } from "@/components/ui/ui";
import { fmtDateTime } from "@/lib/utils";

const PAGE_SIZE = 50;

// Server times are UTC without "Z"; fmtDateTime shows them in local time,
// the same times as in the CSV / Excel download.
const formatDate = (value) => (value ? fmtDateTime(value) : "—");

export default function AdminErrorLogs() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [page, setPage] = useState(1);
  const clientId = searchParams.get("client_id") || "";
  const source = searchParams.get("source") || "";
  const filters = {
    ...(clientId ? { client_id: clientId } : {}),
    ...(source ? { source } : {}),
    size: PAGE_SIZE,
  };

  useEffect(() => setPage(1), [clientId, source]);

  const query = useQuery({
    queryKey: ["admin-error-logs", page, clientId, source],
    queryFn: async () => (await adminApi.errors(page, filters)).data,
    placeholderData: keepPreviousData,
  });

  const logs = Array.isArray(query.data) ? query.data : [];

  const updateFilter = (key, value) => {
    const next = new URLSearchParams(searchParams);
    if (value) next.set(key, value);
    else next.delete(key);
    setSearchParams(next);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Error logs"
        text="Platform and client errors from today and yesterday. Older errors are deleted automatically."
      >
        <DownloadMenu
          reportFn={adminApi.errorsExport}
          params={{
            ...(clientId ? { client_id: clientId } : {}),
            ...(source ? { source } : {}),
          }}
          formats={["csv", "xlsx"]}
          heading="Error logs"
          name="error-logs"
          note="Today and yesterday, with the filters below."
        />
      </PageHeader>

      <ErrorBox error={query.error} />

      <Card className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <Select
            label="Error source"
            value={source}
            onChange={(event) => updateFilter("source", event.target.value)}
          >
            <option value="">All sources</option>
            <option value="api">API</option>
            <option value="worker">Worker</option>
            <option value="llm">AI / LLM</option>
            <option value="mailer">Mailer</option>
            <option value="oauth">OAuth</option>
          </Select>
          {clientId ? (
            <div className="space-y-1">
              <span className="text-sm font-medium">Client filter</span>
              <div className="flex h-10 items-center justify-between rounded-md border border-border px-3 text-sm">
                <span>Client #{clientId}</span>
                <button
                  type="button"
                  className="text-brand hover:underline"
                  onClick={() => updateFilter("client_id", "")}
                >
                  Clear
                </button>
              </div>
            </div>
          ) : (
            <div className="flex items-end text-sm text-muted">
              Showing errors from all clients and platform services.
            </div>
          )}
        </div>

        {query.isLoading ? (
          <div className="flex justify-center py-8"><Spinner /></div>
        ) : logs.length === 0 ? (
          <p className="rounded-lg border border-border px-4 py-8 text-center text-sm text-muted">
            No error logs match these filters.
          </p>
        ) : (
          <div className="space-y-3">
            {logs.map((item) => (
              <article key={item.id} className="rounded-lg border border-border p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full border border-border px-2 py-0.5 text-xs font-medium uppercase">
                      {item.level}
                    </span>
                    <span className="text-xs text-muted">{item.source}</span>
                    {item.client_id != null && (
                      <Link
                        to={`/admin/clients#client-${item.client_id}`}
                        className="text-xs text-brand hover:underline"
                      >
                        Client #{item.client_id}
                      </Link>
                    )}
                  </div>
                  <time className="text-xs text-muted">{formatDate(item.created_at)}</time>
                </div>
                <p className="mt-3 whitespace-pre-wrap break-words text-sm">{item.message}</p>
              </article>
            ))}
          </div>
        )}

        <div className="flex items-center justify-between border-t border-border pt-3">
          <span className="text-sm text-muted">Page {page}</span>
          <div className="flex gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={page <= 1 || query.isFetching}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              Previous
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={logs.length < PAGE_SIZE || query.isFetching}
              onClick={() => setPage((current) => current + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      </Card>
    </div>
  );
}
