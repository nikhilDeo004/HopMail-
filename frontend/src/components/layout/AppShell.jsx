import {
  BarChart3,
  Bell,
  Building2,
  ClipboardCheck,
  FileText,
  Inbox,
  LayoutDashboard,
  LogOut,
  Mail,
  Menu,
  Settings,
  Sliders,
  Users,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";

import { adminApi } from "@/api/endpoints";
import { useAuth } from "@/context/AuthContext";
import { cn } from "@/lib/utils";

import NotificationBell from "./NotificationBell";
import ThemeToggle from "@/components/common/ThemeToggle";
import Logo, { Wordmark } from "@/components/common/Logo";


const MENUS = {
  ClientHead: [
    ["/client", "Dashboard", LayoutDashboard, true],
    ["/client/mails", "Mails", Mail],
    ["/client/analytics", "Analytics", BarChart3],
    ["/client/profile", "Classification", Sliders],
    ["/client/team", "Department heads", Users],
    ["/client/settings", "Settings", Settings],
    ["/notifications", "Notifications", Bell],
  ],
  DeptHead: [
    ["/department", "Dashboard", LayoutDashboard, true],
    ["/department/mails", "Mails", Mail],
    ["/department/analytics", "Analytics", BarChart3],
    ["/department/settings", "Settings", Settings],
    ["/notifications", "Notifications", Bell],
  ],
  Admin: [
    ["/admin", "Dashboard", LayoutDashboard, true],
    ["/admin/requests", "Requests", ClipboardCheck],
    ["/admin/clients", "Clients", Building2],
    ["/admin/messages", "Messages", Inbox],
    ["/admin/analytics", "Analytics", BarChart3],
    ["/admin/error-logs", "Error logs", FileText],
    ["/admin/settings", "System", Settings],
    ["/notifications", "Notifications", Bell],
    ["/admin/notification-emails", "Failed alerts", Mail],
  ],
};


export default function AppShell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  const items = MENUS[user.role] || [];
  const unreadMessages = useQuery({
    queryKey: ["admin-messages-unread"],
    queryFn: async () => (await adminApi.messagesUnread()).data.count,
    enabled: user.role === "Admin",
    refetchInterval: 60_000,
  }).data;
  const subtitle =
    user.role === "Admin"
      ? "Admin"
      : user.role === "DeptHead"
        ? `${user.department_name} head`
        : "Company head";

  const sidebar = (
    <nav className="flex h-full flex-col gap-1 p-3">
      <div className="mb-4 flex items-center gap-2 px-2 pt-1 font-semibold">
        <Logo className="h-6 w-6" />
        <Wordmark />
      </div>

      {items.map(([to, label, Icon, end]) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={() => setMenuOpen(false)}
          className={({ isActive }) =>
            cn(
              "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm",
              isActive
                ? "bg-surface font-medium"
                : "text-muted hover:bg-surface hover:text-text",
            )
          }
        >
          <Icon className="h-4 w-4" />
          {label}
          {to === "/admin/messages" && unreadMessages > 0 && (
            <span className="ml-auto rounded-full bg-brand px-1.5 py-px text-[11px] font-medium leading-4 text-brand-text">
              {unreadMessages > 99 ? "99+" : unreadMessages}
            </span>
          )}
        </NavLink>
      ))}

      <div className="mt-auto rounded-md border border-border p-3 text-xs">
        <p className="truncate font-medium">{user.name}</p>
        <p className="truncate text-muted">
          {user.company_name || "Platform"} · {subtitle}
        </p>
      </div>
    </nav>
  );

  return (
    <div className="flex min-h-screen">
      <aside className="fixed inset-y-0 hidden w-60 border-r border-border bg-bg md:block">
        {sidebar}
      </aside>

      {menuOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 md:hidden"
          onClick={() => setMenuOpen(false)}
        >
          <div
            className="h-full w-60 bg-bg"
            onClick={(event) => event.stopPropagation()}
          >
            {sidebar}
          </div>
        </div>
      )}

      <div className="flex-1 md:pl-60">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-border bg-bg/85 px-4 backdrop-blur">
          <button
            className="md:hidden"
            onClick={() => setMenuOpen(true)}
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>

          <span className="hidden text-sm text-muted md:block">
            {user.company_name}
          </span>

          <div className="flex items-center gap-1">
            <NotificationBell />

            <ThemeToggle persistForAccount />

            <button
              type="button"
              aria-label="Logout"
              onClick={async () => {
                await logout();
                navigate("/");
              }}
              className="logout-button"
            >
              <LogOut className="h-4 w-4" />
              Logout
            </button>
          </div>
        </header>

        <main className="mx-auto max-w-6xl p-5 md:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
