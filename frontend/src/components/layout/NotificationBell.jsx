import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { notifApi } from "@/api/endpoints";
import { HopMark } from "@/components/common/Logo";
import TimeAgo from "@/components/common/TimeAgo";

import { bellQuery } from "./bellQuery";

const EAR_ALERTS = new Set(["ImportantMail", "NegativeMail"]);

// A bell with two small rabbit ears. `twitchKey` changes when a new important
// or negative alert arrives; re-mounting with that key flicks the ears once.
function EaredBell({ twitchKey }) {
  return (
    <svg
      key={twitchKey}
      viewBox="0 -4 24 28"
      className={`bell-ears h-5 w-5 overflow-visible ${twitchKey ? "hm-twitch-once" : ""}`}
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <g className="hm-ear-l">
        <path d="M9.3 2.6 C8.2 0.8 8.2 -1.4 8.9 -3 C10.3 -1.8 10.9 0.4 10.8 2.2" />
      </g>
      <g className="hm-ear-r">
        <path d="M14.7 2.6 C15.8 0.8 15.8 -1.4 15.1 -3 C13.7 -1.8 13.1 0.4 13.2 2.2" />
      </g>
      <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
      <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
    </svg>
  );
}

export default function NotificationBell() {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef(null);
  const buttonRef = useRef(null);
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const { data } = useQuery(bellQuery);

  const unread = data?.unread || 0;

  // Flick the bell's ears once for each new unread important/negative alert.
  // The first load only records what is already there.
  const newestSeen = useRef(null);
  const [twitchKey, setTwitchKey] = useState(0);
  useEffect(() => {
    const items = data?.items;
    if (!items) return;
    const newest = items.reduce((max, item) => Math.max(max, item.id), 0);
    if (newestSeen.current === null) {
      newestSeen.current = newest;
      return;
    }
    const fresh = items.some(
      (item) =>
        item.id > newestSeen.current && !item.is_read && EAR_ALERTS.has(item.type),
    );
    newestSeen.current = Math.max(newestSeen.current, newest);
    if (fresh) setTwitchKey((key) => key + 1);
  }, [data]);

  // While the menu is open, a click outside it or the Esc key closes it.
  useEffect(() => {
    if (!open) return undefined;

    const onPointerDown = (event) => {
      if (wrapRef.current && !wrapRef.current.contains(event.target)) {
        setOpen(false);
      }
    };
    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };

    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("touchstart", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("touchstart", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const openItem = async (notification) => {
    setOpen(false);

    if (!notification.is_read) {
      await notifApi.read(notification.id);
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    }

    if (notification.link) {
      navigate(notification.link);
    }
  };

  const readAll = async () => {
    await notifApi.readAll();
    queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };

  return (
    <div className="relative" ref={wrapRef}>
      <button
        ref={buttonRef}
        onClick={() => setOpen((current) => !current)}
        className="relative rounded-md p-2 hover:bg-surface"
        aria-label="Notifications"
        aria-expanded={open}
      >
        <EaredBell twitchKey={twitchKey} />
        {unread > 0 && (
          <span className="absolute -right-0.5 -top-0.5 min-w-4 rounded-full bg-red-500 px-1 text-center text-[10px] text-white">
            {unread}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 z-40 mt-2 w-80 rounded-xl border border-border bg-bg shadow-xl">
          <div className="flex items-center justify-between border-b border-border px-3 py-2 text-sm">
            <b>Notifications</b>
            {unread > 0 && (
              <button
                onClick={readAll}
                className="text-xs text-muted hover:text-text"
              >
                Mark all read
              </button>
            )}
          </div>

          <div className="max-h-80 overflow-y-auto">
            {!data?.items?.length && (
              <div className="flex items-center gap-3 p-4 text-sm text-muted">
                <HopMark pose="droop" className="h-9 w-9" />
                No notifications yet.
              </div>
            )}

            {data?.items?.map((notification) => (
              <button
                key={notification.id}
                onClick={() => openItem(notification)}
                className="block w-full border-b border-border px-3 py-2 text-left hover:bg-surface"
              >
                <p
                  className={
                    notification.is_read
                      ? "text-sm text-muted"
                      : "text-sm font-medium"
                  }
                >
                  {notification.title}
                </p>
                <p className="text-xs text-muted">
                  {notification.body} - <TimeAgo value={notification.created_at} />
                </p>
              </button>
            ))}
          </div>

          <Link
            to="/notifications"
            onClick={() => setOpen(false)}
            className="block px-3 py-2 text-center text-xs text-muted hover:text-text"
          >
            See all
          </Link>
        </div>
      )}
    </div>
  );
}