import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { useLocation } from "react-router-dom";

import { useAuth } from "@/context/AuthContext";

import { bellQuery } from "./bellQuery";

// Page name shown in the browser tab, by path.
const TITLES = {
  "/": "Welcome",
  "/signin": "Sign in",
  "/signup": "Sign up",
  "/verify-otp": "Verify e-mail",
  "/forgot-password": "Forgot password",
  "/reset-password": "Reset password",
  "/accept-invite": "Accept invite",
  "/why-hopmail": "Why HopMail",
  "/privacy": "Privacy Policy",
  "/terms": "Terms of Service",
  "/client/tutorial": "Tutorial",
  "/client/setup": "Setup",
  "/status": "Access status",
  "/notifications": "Notifications",
  "/client": "Dashboard",
  "/client/mails": "Mails",
  "/client/analytics": "Analytics",
  "/client/profile": "Classification",
  "/client/team": "Department heads",
  "/client/settings": "Settings",
  "/department": "Dashboard",
  "/department/mails": "Mails",
  "/department/analytics": "Analytics",
  "/department/settings": "Settings",
  "/admin": "Dashboard",
  "/admin/requests": "Requests",
  "/admin/clients": "Clients",
  "/admin/analytics": "Analytics",
  "/admin/error-logs": "Error logs",
  "/admin/messages": "Messages",
  "/admin/settings": "System",
  "/admin/notification-emails": "Failed alerts",
};

// The tab icon (public/favicon.svg) with a dot on the right ear, shown while
// there are unread alerts. Built as a data URL so no extra file is needed.
const ALERT_ICON = `data:image/svg+xml,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect width="64" height="64" rx="14" fill="#0a0a0a"/>
  <g transform="translate(0 1.5)" fill="none" stroke="#ffffff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
    <path d="M20 31 C17 22 18 12 24 5 C30 12 31 22 30 31 Z"/>
    <path d="M34 31 C33 22 34 12 40 5 C46 12 47 22 44 31 Z"/>
    <path d="M24.6 25 C24 20.5 24 16 24.6 12 M39.4 25 C40 20.5 40 16 39.4 12" stroke="#FF7A9A" stroke-width="1.4"/>
    <rect x="10" y="30" width="44" height="26" rx="5"/>
    <path d="M12.5 33 L32 46 L51.5 33"/>
    <circle cx="32" cy="46" r="2.6" fill="#ffffff" stroke="none"/>
  </g>
  <circle cx="51" cy="12" r="9" fill="#EF4444" stroke="#0a0a0a" stroke-width="3"/>
</svg>`,
)}`;
const PLAIN_ICON = "/favicon.svg";

function setTabIcon(href) {
  let link = document.querySelector('link[rel="icon"]');
  if (!link) {
    link = document.createElement("link");
    link.rel = "icon";
    link.type = "image/svg+xml";
    document.head.appendChild(link);
  }
  if (link.getAttribute("href") !== href) link.setAttribute("href", href);
}

// Sets the tab title, e.g. "(3) Mails · HopMail", and the tab icon's alert
// dot. Renders nothing.
export default function PageTitle() {
  const { pathname } = useLocation();
  const { user } = useAuth();
  const { data } = useQuery({ ...bellQuery, enabled: Boolean(user) });

  const path = pathname.length > 1 ? pathname.replace(/\/+$/, "") : pathname;
  const page =
    TITLES[path] ?? (path.startsWith("/watch/") ? "Watch" : "Page not found");
  const unread = user ? data?.unread || 0 : 0;

  useEffect(() => {
    const count = unread > 0 ? `(${unread > 99 ? "99+" : unread}) ` : "";
    document.title = `${count}${page} · HopMail`;
    setTabIcon(unread > 0 ? ALERT_ICON : PLAIN_ICON);
  }, [page, unread]);

  // Put the plain icon back when the app shell goes away (e.g. on sign out).
  useEffect(() => () => setTabIcon(PLAIN_ICON), []);

  return null;
}
