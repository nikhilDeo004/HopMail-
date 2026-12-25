import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { Archive, ArchiveRestore, Mail, MailOpen, Newspaper, Reply } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";

import { errorMessage } from "@/api/client";
import { adminApi } from "@/api/endpoints";
import { PageHeader } from "@/components/common/common";
import { Button, Card, Empty, ErrorBox, Select, Spinner } from "@/components/ui/ui";
import { cn, fmtAgo, fmtDateTime } from "@/lib/utils";

// Messages sent from the public website: the "Talk to us" contact form and
// newsletter sign-ups. Admins read, reply (by e-mail) and archive them here.

const PAGE_SIZE = 25;

const BOXES = [
  ["inbox", "Inbox"],
  ["new", "Unread"],
  ["archived", "Archived"],
];

const formatDate = (value) => (value ? fmtDateTime(value) : "—");

function replyLink(item) {
  const subject =
    item.kind === "newsletter"
      ? "Welcome to the HopMail newsletter"
      : "Re: your message to HopMail";
  const quoted = item.message
    .split("\n")
    .map((line) => `> ${line}`)
    .join("\n");
  const body = `Hi ${item.name},\n\n\n\n—\nOn ${formatDate(item.created_at)} you wrote:\n${quoted}`;
  return `mailto:${encodeURIComponent(item.email)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}

function MessageRow({ item, open, onToggle, onStatus, busy }) {
  const ref = useRef(null);
  const isNew = item.status === "New";
  const archived = item.status === "Archived";
  const newsletter = item.kind === "newsletter";

  useEffect(() => {
    if (open) ref.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [open]);

  return (
    <article
      ref={ref}
      className={cn(
        "rounded-lg border transition",
        open ? "border-brand/40 bg-bg" : "border-border hover:bg-bg",
      )}
    >
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex w-full items-start gap-3 p-4 text-left"
      >
        <span
          className={cn(
            "mt-1.5 h-2 w-2 shrink-0 rounded-full",
            isNew ? "bg-brand" : "bg-transparent",
          )}
          aria-label={isNew ? "Unread" : undefined}
        />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className={cn("text-sm", isNew ? "font-semibold" : "font-medium")}>
              {item.name}
            </span>
            <span className="truncate text-xs text-muted">{item.email}</span>
            <span className="inline-flex items-center gap-1 rounded-full border border-border px-2 py-0.5 text-[11px] text-muted">
              {newsletter ? <Newspaper className="h-3 w-3" /> : <Mail className="h-3 w-3" />}
              {newsletter ? "Newsletter" : "Contact form"}
            </span>
            {archived && (
              <span className="rounded-full border border-border px-2 py-0.5 text-[11px] text-muted">
                Archived
              </span>
            )}
          </div>
          <p
            className={cn(
              "mt-1 text-sm",
              open ? "whitespace-pre-wrap break-words" : "truncate text-muted",
            )}
          >
            {item.message}
          </p>
        </div>
        <time className="shrink-0 text-xs text-muted" dateTime={item.created_at} title={formatDate(item.created_at)}>
          {fmtAgo(item.created_at)}
        </time>
      </button>

      {open && (
        <div className="flex flex-wrap items-center gap-2 border-t border-border px-4 py-3 pl-9">
          <a
            href={replyLink(item)}
            className="inline-flex items-center gap-2 rounded-md bg-brand px-3.5 py-2 text-sm font-medium text-brand-text hover:opacity-85"
          >
            <Reply className="h-4 w-4" />
            Reply by e-mail
          </a>
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => onStatus(isNew ? "Read" : "New")}
          >
            {isNew ? <MailOpen className="h-4 w-4" /> : <Mail className="h-4 w-4" />}
            {isNew ? "Mark as read" : "Mark as unread"}
          </Button>
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => onStatus(archived ? "Read" : "Archived")}
          >
            {archived ? <ArchiveRestore className="h-4 w-4" /> : <Archive className="h-4 w-4" />}
            {archived ? "Move to inbox" : "Archive"}
          </Button>
          {item.read_at && (
            <span className="ml-auto text-xs text-muted">Read {formatDate(item.read_at)}</span>
          )}
        </div>
      )}
    </article>
  );
}

export default function AdminMessages() {
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const [page, setPage] = useState(1);
  const box = searchParams.get("box") || "inbox";
  const kind = searchParams.get("kind") || "";
  const openParam = Number(searchParams.get("open")) || null;
  const [openId, setOpenId] = useState(openParam);

  useEffect(() => setPage(1), [box, kind]);
  useEffect(() => {
    if (openParam) setOpenId(openParam);
  }, [openParam]);

  const query = useQuery({
    queryKey: ["admin-messages", box, kind, page],
    queryFn: async () =>
      (
        await adminApi.messages({
          box,
          page,
          size: PAGE_SIZE,
          ...(kind ? { kind } : {}),
        })
      ).data,
    placeholderData: keepPreviousData,
    refetchInterval: 60_000,
  });

  const status = useMutation({
    mutationFn: ({ id, value }) => adminApi.setMessageStatus(id, value),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-messages"] });
      queryClient.invalidateQueries({ queryKey: ["admin-messages-unread"] });
    },
    onError: (error) => toast.error(errorMessage(error, "Could not update the message")),
  });

  const items = query.data?.items || [];
  const counts = query.data?.counts || { new: 0, inbox: 0, archived: 0 };
  const total = query.data?.total || 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  // Opening an unread message marks it as read.
  const open = (item) => {
    const next = openId === item.id ? null : item.id;
    setOpenId(next);
    if (next && item.status === "New") status.mutate({ id: item.id, value: "Read" });
    if (searchParams.has("open")) {
      const params = new URLSearchParams(searchParams);
      params.delete("open");
      setSearchParams(params, { replace: true });
    }
  };

  useEffect(() => {
    if (!openParam) return;
    const item = items.find((entry) => entry.id === openParam);
    if (item?.status === "New") status.mutate({ id: item.id, value: "Read" });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [openParam, items.length]);

  const setParam = (key, value) => {
    const params = new URLSearchParams(searchParams);
    if (value) params.set(key, value);
    else params.delete(key);
    params.delete("open");
    setSearchParams(params);
  };

  const boxCount = { inbox: counts.inbox, new: counts.new, archived: counts.archived };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Messages"
        text="Messages from the website's contact form and newsletter sign-ups. Only admins can see them."
      />

      <ErrorBox error={query.error} />

      <Card className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="inline-flex rounded-lg border border-border p-1" role="tablist">
            {BOXES.map(([value, label]) => (
              <button
                key={value}
                type="button"
                role="tab"
                aria-selected={box === value}
                onClick={() => setParam("box", value === "inbox" ? "" : value)}
                className={cn(
                  "inline-flex items-center gap-2 rounded-md px-3 py-1.5 text-sm",
                  box === value ? "bg-bg font-medium shadow-sm" : "text-muted hover:text-text",
                )}
              >
                {label}
                <span className="rounded-full bg-surface px-1.5 text-xs tabular-nums text-muted">
                  {boxCount[value]}
                </span>
              </button>
            ))}
          </div>
          <div className="w-full sm:w-52">
            <Select
              label="Type"
              value={kind}
              onChange={(event) => setParam("kind", event.target.value)}
            >
              <option value="">All messages</option>
              <option value="contact">Contact form</option>
              <option value="newsletter">Newsletter sign-ups</option>
            </Select>
          </div>
        </div>

        {query.isLoading ? (
          <div className="flex justify-center py-8"><Spinner /></div>
        ) : items.length === 0 ? (
          <Empty
            title={box === "archived" ? "No archived messages" : box === "new" ? "You're all caught up" : "No messages yet"}
            text="Messages sent through the website's Contact us form appear here."
          />
        ) : (
          <div className="space-y-2">
            {items.map((item) => (
              <MessageRow
                key={item.id}
                item={item}
                open={openId === item.id}
                onToggle={() => open(item)}
                busy={status.isPending}
                onStatus={(value) => status.mutate({ id: item.id, value })}
              />
            ))}
          </div>
        )}

        {total > PAGE_SIZE && (
          <div className="flex items-center justify-between border-t border-border pt-3">
            <span className="text-sm text-muted">
              Page {page} of {pages}
            </span>
            <div className="flex gap-2">
              <Button
                variant="outline"
                disabled={page <= 1 || query.isFetching}
                onClick={() => setPage((current) => Math.max(1, current - 1))}
              >
                Previous
              </Button>
              <Button
                variant="outline"
                disabled={page >= pages || query.isFetching}
                onClick={() => setPage((current) => current + 1)}
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
