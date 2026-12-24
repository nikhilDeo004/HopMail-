import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { Paperclip, Star } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { clientApi, mailApi, profileApi } from "@/api/endpoints";
import {
  ImportanceBadge,
  PageHeader,
  SentimentBadge,
  StatusText,
} from "@/components/common/common";
import MailDrawer from "@/components/mails/MailDrawer";
import OpenInGmailButton from "@/components/mails/OpenInGmailButton";
import { HopMark } from "@/components/common/Logo";
import { Button, Empty, ErrorBox, Spinner } from "@/components/ui/ui";
import { useAuth } from "@/context/AuthContext";
import TimeAgo from "@/components/common/TimeAgo";
import { cn } from "@/lib/utils";

const clean = (values) =>
  Object.fromEntries(
    Object.entries(values).filter(
      ([, value]) =>
        value !== "" &&
        value !== null &&
        value !== undefined &&
        value !== false,
    ),
  );

export default function Mails() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();

  const isClientHead = user?.role === "ClientHead";
  const [filters, setFilters] = useState({
    q: "",
    sentiment: "",
    importance_id: "",
    status: "",
    needs_review: false,
    unread: false,
    date_from: "",
    date_to: "",
  });
  const [page, setPage] = useState(1);

  const departmentId = searchParams.get("department_id");
  const openId = searchParams.get("open");

  const clientQuery = useQuery({
    queryKey: ["client-me"],
    queryFn: async () => (await clientApi.me()).data,
  });

  const profileQuery = useQuery({
    queryKey: ["profile"],
    queryFn: async () => (await profileApi.get()).data,
  });

  const params = clean({
    ...filters,
    department_id: departmentId ?? undefined,
    page,
    size: 25,
  });

  const listQuery = useQuery({
    queryKey: ["mails", params],
    queryFn: async () => (await mailApi.list(params)).data,
    placeholderData: keepPreviousData,
    refetchInterval: 30000,
  });

  const starMutation = useMutation({
    mutationFn: ({ id, value }) => mailApi.state(id, { is_starred: value }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["mails"] }),
  });

  const setFilter = (key, value) => {
    setFilters((current) => ({ ...current, [key]: value }));
    setPage(1);
  };

  const setDepartment = (value) => {
    const next = new URLSearchParams(searchParams);
    if (value === null) next.delete("department_id");
    else next.set("department_id", value);
    next.delete("open");
    setSearchParams(next);
    setPage(1);
  };

  const closeDrawer = () => {
    const next = new URLSearchParams(searchParams);
    next.delete("open");
    setSearchParams(next);
  };

  const openMail = (id) => {
    const next = new URLSearchParams(searchParams);
    next.set("open", String(id));
    setSearchParams(next);
  };

  const tabs = isClientHead
    ? [
        [null, "All"],
        ...(clientQuery.data?.departments || []).map((department) => [
          String(department.id),
          department.name,
        ]),
        ["0", "General"],
      ]
    : [];

  const inputClass =
    "rounded-md border border-border bg-bg px-2.5 py-1.5 text-sm";

  const data = listQuery.data;

  // When an empty list gets its first mail, the drooped ears perk up for a moment.
  const wasEmpty = useRef(null);
  const [justArrived, setJustArrived] = useState(false);
  const itemCount = data?.items?.length;
  useEffect(() => {
    if (itemCount === undefined) return undefined;
    const empty = itemCount === 0;
    const arrived = wasEmpty.current === true && !empty;
    wasEmpty.current = empty;
    if (!arrived) return undefined;
    setJustArrived(true);
    const timer = setTimeout(() => setJustArrived(false), 4000);
    return () => clearTimeout(timer);
  }, [itemCount]);
  const totalPages = data
    ? Math.max(1, Math.ceil(data.total / data.size))
    : 1;

  return (
    <>
      <PageHeader
        title={
          isClientHead ? "Mails" : `${user?.department_name || "Department"} mails`
        }
        text="Browse mail, filter by status, and review its sentiment and importance."
      />

      {isClientHead && (
        <div className="mb-4 flex flex-wrap gap-1.5 border-b border-border pb-3">
          {tabs.map(([value, label]) => (
            <button
              key={label}
              onClick={() => setDepartment(value)}
              className={cn(
                "rounded-md px-3 py-1.5 text-sm",
                (departmentId ?? null) === value
                  ? "bg-brand text-brand-text"
                  : "text-muted hover:bg-surface",
              )}
            >
              {label}
            </button>
          ))}
        </div>
      )}

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <input
          className={cn(inputClass, "w-56")}
          placeholder="Search subject or sender"
          value={filters.q}
          onChange={(event) => setFilter("q", event.target.value)}
        />

        <select
          className={inputClass}
          value={filters.sentiment}
          onChange={(event) => setFilter("sentiment", event.target.value)}
        >
          <option value="">Any sentiment</option>
          <option value="Positive">Positive</option>
          <option value="Negative">Negative</option>
          <option value="Neutral">Neutral</option>
        </select>

        <select
          className={inputClass}
          value={filters.importance_id}
          onChange={(event) =>
            setFilter("importance_id", event.target.value)
          }
        >
          <option value="">Any importance</option>
          {profileQuery.data?.levels?.map((level) => (
            <option key={level.id} value={level.id}>
              {level.name}
            </option>
          ))}
        </select>

        <select
          className={inputClass}
          value={filters.status}
          onChange={(event) => setFilter("status", event.target.value)}
        >
          <option value="">Any status</option>
          <option value="Sent">Sent</option>
          <option value="General">General</option>
          <option value="Failed">Failed</option>
        </select>

        <input
          type="date"
          className={inputClass}
          value={filters.date_from}
          onChange={(event) => setFilter("date_from", event.target.value)}
          aria-label="From"
        />

        <input
          type="date"
          className={inputClass}
          value={filters.date_to}
          onChange={(event) => setFilter("date_to", event.target.value)}
          aria-label="To"
        />

        <label className="flex items-center gap-1.5 text-sm">
          <input
            type="checkbox"
            checked={filters.needs_review}
            onChange={(event) =>
              setFilter("needs_review", event.target.checked)
            }
          />
          Needs review
        </label>

        <label className="flex items-center gap-1.5 text-sm">
          <input
            type="checkbox"
            checked={filters.unread}
            onChange={(event) => setFilter("unread", event.target.checked)}
          />
          Unread
        </label>
      </div>

      <ErrorBox error={listQuery.error} />

      {listQuery.isLoading ? (
        <Spinner />
      ) : !data?.items.length ? (
        <Empty
          title={filters.q ? "No mails match your search" : "No mails here yet"}
          text={
            filters.q
              ? "Try other words or clear the search."
              : "Change the filters or wait for new mail to hop in."
          }
        />
      ) : (
        <>
        {justArrived && (
          <div
            role="status"
            className="mb-3 flex items-center gap-3 rounded-xl border border-border bg-surface px-4 py-2 text-sm"
          >
            <HopMark pose="perk" className="h-8 w-8" fill="var(--surface)" />
            New mail just hopped in.
          </div>
        )}
        <div className="overflow-x-auto rounded-xl border border-border">
          <table className="w-full min-w-[820px] text-left text-sm">
            <thead className="border-b border-border bg-surface text-xs uppercase tracking-wide text-muted">
              <tr>
                <th className="w-8 p-3" />
                <th className="p-3">Subject</th>
                <th className="p-3">Department</th>
                <th className="p-3">Sentiment</th>
                <th className="p-3">Importance</th>
                <th className="p-3">Status</th>
                <th className="p-3">Received</th>
              </tr>
            </thead>

            <tbody>
              {data.items.map((mail) => (
                <tr
                  key={mail.id}
                  onClick={() => openMail(mail.id)}
                  className="cursor-pointer border-b border-border last:border-0 hover:bg-surface"
                >
                  <td className="p-3">
                    <button
                      onClick={(event) => {
                        event.stopPropagation();
                        starMutation.mutate({
                          id: mail.id,
                          value: !mail.is_starred,
                        });
                      }}
                      aria-label={
                        mail.is_starred ? "Unstar mail" : "Star mail"
                      }
                    >
                      <Star
                        className={cn(
                          "h-4 w-4",
                          mail.is_starred
                            ? "fill-amber-400 text-amber-400"
                            : "text-muted",
                        )}
                      />
                    </button>
                  </td>

                  <td className="max-w-md p-3">
                    <div className="flex items-center gap-1.5">
                      {!mail.is_read && (
                        <i className="h-2 w-2 shrink-0 rounded-full bg-sky-500" />
                      )}
                      <span
                        className={cn(
                          "truncate",
                          !mail.is_read && "font-semibold",
                        )}
                      >
                        {mail.subject || "(no subject)"}
                      </span>
                      {(isClientHead || mail.routing_status === "Sent") && (
                        <OpenInGmailButton mailId={mail.id} />
                      )}
                      {mail.has_attachments && (
                        <Paperclip className="h-3.5 w-3.5 text-muted" />
                      )}
                      {mail.needs_review && (
                        <span title="Needs review" className="text-amber-500">
                          !
                        </span>
                      )}
                    </div>
                    <p className="truncate text-xs text-muted">{mail.sender}</p>
                  </td>

                  <td className="p-3">
                    {mail.department?.name || (
                      <span className="text-muted">General</span>
                    )}
                  </td>
                  <td className="p-3">
                    <SentimentBadge value={mail.sentiment} />
                  </td>
                  <td className="p-3">
                    <ImportanceBadge level={mail.importance} />
                  </td>
                  <td className="p-3">
                    <StatusText value={mail.routing_status} />
                  </td>
                  <td className="whitespace-nowrap p-3 text-muted">
                    <TimeAgo value={mail.received_at} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        </>
      )}

      {data && (
        <div className="mt-4 flex items-center justify-between text-sm text-muted">
          <span>{data.total} mails</span>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              disabled={page <= 1}
              onClick={() => setPage((current) => current - 1)}
            >
              Previous
            </Button>
            <span>
              Page {page} of {totalPages}
            </span>
            <Button
              variant="outline"
              disabled={page >= totalPages}
              onClick={() => setPage((current) => current + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}

      <MailDrawer
        mailId={openId ? Number(openId) : null}
        levels={profileQuery.data?.levels || []}
        departments={clientQuery.data?.departments || []}
        onClose={closeDrawer}
      />
    </>
  );
}