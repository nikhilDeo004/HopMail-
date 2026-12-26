import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";

const { mocks } = vi.hoisted(() => ({
  mocks: {
    auth: { user: null, loading: false },
    mailApi: { get: vi.fn(), state: vi.fn(), feedback: vi.fn(), retryForward: vi.fn() },
    notifApi: { list: vi.fn(), read: vi.fn(), readAll: vi.fn() },
    analyticsQuery: vi.fn(),
    clientApi: { me: vi.fn(), putDepartments: vi.fn() },
    teamApi: { list: vi.fn(), invite: vi.fn(), createDepartmentAndInvite: vi.fn() },
  },
}));

vi.mock("@/context/AuthContext", async (importOriginal) => {
  const actual = await importOriginal();
  return { ...actual, useAuth: () => mocks.auth };
});
vi.mock("@/api/endpoints", () => ({
  mailApi: mocks.mailApi,
  notifApi: mocks.notifApi,
  clientApi: mocks.clientApi,
  teamApi: mocks.teamApi,
}));
vi.mock("@/api/client", () => ({ errorMessage: (error) => error?.message || "Request failed" }));
vi.mock("react-hot-toast", () => ({ default: { success: vi.fn(), error: vi.fn() } }));
vi.mock("@/lib/utils", () => ({
  fmtDateTime: () => "Nov 11, 2026",
  fmtAgo: () => "just now",
  daysAgo: () => "2026-10-13",
  today: () => "2026-11-11",
}));
vi.mock("@/components/common/common", () => ({
  ImportanceBadge: ({ level }) => <span>{level?.name || "No importance"}</span>,
  SentimentBadge: ({ value }) => <span>{value}</span>,
  StatusText: ({ value }) => <span>{value}</span>,
  PageHeader: ({ title, children }) => <header><h1>{title}</h1>{children}</header>,
  DateRangeBar: () => <div>Date range</div>,
  StatCard: ({ label, value }) => <div><span>{label}</span><strong>{value}</strong></div>,
}));
vi.mock("@/components/ui/ui", () => ({
  Button: ({ children, loading, ...props }) => <button {...props}>{children}</button>,
  Input: ({ label, ...props }) => <label>{label}<input {...props} /></label>,
  Textarea: ({ label, hint, ...props }) => <label>{label}<textarea {...props} /></label>,
  Drawer: ({ open, title, children }) => open ? <section><h2>{title}</h2>{children}</section> : null,
  ErrorBox: () => null,
  Select: ({ label, children, ...props }) => <label>{label}<select {...props}>{children}</select></label>,
  Spinner: () => <div>Loading</div>,
  Card: ({ title, children }) => <section><h2>{title}</h2>{children}</section>,
}));
vi.mock("@/components/mails/OpenInGmailButton", () => ({ default: () => <button>Open Gmail</button> }));
vi.mock("@/components/analytics/DownloadMenu", () => ({ default: () => <button>Download</button> }));
vi.mock("@/components/charts/Charts", () => ({
  ImportanceBars: () => null,
  SentimentDonut: () => null,
  SentimentTrend: () => null,
  SimpleBars: () => null,
  StackedByDept: () => null,
}));

import { homeFor } from "@/context/AuthContext";
import ProtectedRoute from "@/routes/ProtectedRoute";
import MailDrawer from "@/components/mails/MailDrawer";
import NotificationBell from "@/components/layout/NotificationBell";
import AnalyticsView from "@/components/analytics/AnalyticsView";
import Team from "@/pages/client/Team";

function renderWithProviders(ui, { route = "/", queryClient } = {}) {
  const client = queryClient || new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  mocks.auth = { user: null, loading: false };
  mocks.mailApi.state.mockResolvedValue({ data: {} });
  mocks.mailApi.feedback.mockResolvedValue({ data: { routing_status: "Sent" } });
  mocks.mailApi.retryForward.mockResolvedValue({ data: {} });
  mocks.notifApi.list.mockResolvedValue({ data: { unread: 1, items: [
    { id: 7, title: "Important mail", body: "From customer", is_read: false, link: "/client/mails?open=7", created_at: "2026-11-11T00:00:00Z" },
  ] } });
  mocks.notifApi.read.mockResolvedValue({ data: {} });
  mocks.notifApi.readAll.mockResolvedValue({ data: {} });
  mocks.clientApi.me.mockResolvedValue({ data: { departments: [
    { id: 11, name: "Sales", dept_mail: "sales-old@example.com", description: null },
    { id: 12, name: "HR", dept_mail: "hr-old@example.com", description: null },
    { id: 13, name: "Finance", dept_mail: "finance-old@example.com", description: null },
    { id: 14, name: "Support", dept_mail: "support-old@example.com", description: null },
  ] } });
  mocks.clientApi.putDepartments.mockResolvedValue({ data: {} });
  mocks.teamApi.list.mockResolvedValue({ data: { heads: [], invites: [] } });
});
afterEach(cleanup);

describe("role-based routing", () => {
  it("sends each account type to its correct landing page", () => {
    expect(homeFor(null)).toBe("/signin");
    expect(homeFor({ role: "Admin" })).toBe("/admin");
    expect(homeFor({ role: "ClientHead", client_status: "SetupRequired", tutorial_seen: false })).toBe("/client/tutorial");
    expect(homeFor({ role: "ClientHead", client_status: "Pending" })).toBe("/status");
    expect(homeFor({ role: "DeptHead", client_status: "Active" })).toBe("/department");
  });

  it("redirects signed-out users from protected pages to sign in", () => {
    function Location() { const location = useLocation(); return <p>{location.pathname}</p>; }
    renderWithProviders(
      <Routes>
        <Route element={<ProtectedRoute roles={["Admin"]} />}><Route path="/private" element={<p>Secret page</p>} /></Route>
        <Route path="/signin" element={<Location />} />
      </Routes>,
      { route: "/private" },
    );
    expect(screen.getByText("/signin")).toBeInTheDocument();
    expect(screen.queryByText("Secret page")).not.toBeInTheDocument();
  });
});

const failedMail = {
  id: 7, subject: "Invoice question", sender: "buyer@example.com", received_at: "2026-11-10T12:00:00Z",
  department: { id: 2, name: "Sales" }, routing_status: "Failed", forwarded: false,
  sentiment: "Neutral", importance: { id: 1, name: "Normal" }, analysis_status: "Done",
  dept_confidence: 0.8,
};

describe("mail correction and recovery", () => {
  beforeEach(() => {
    mocks.auth = { user: { role: "ClientHead" }, loading: false };
    mocks.mailApi.get.mockResolvedValue({ data: failedMail });
  });

  it("submits a changed department with the correction", async () => {
    renderWithProviders(<MailDrawer mailId={7} departments={[{ id: 2, name: "Sales" }, { id: 3, name: "Finance" }]} />);
    fireEvent.change(await screen.findByLabelText("Route to department"), { target: { value: "3" } });
    fireEvent.click(screen.getByRole("button", { name: "Save correction" }));
    await waitFor(() => expect(mocks.mailApi.feedback).toHaveBeenCalledWith(7, { department_id: 3 }));
  });

  it("offers a retry for failed forwarding and calls the retry endpoint", async () => {
    renderWithProviders(<MailDrawer mailId={7} />);
    fireEvent.click(await screen.findByRole("button", { name: "Retry forwarding" }));
    await waitFor(() => expect(mocks.mailApi.retryForward).toHaveBeenCalledWith(7));
  });
});

describe("real department mailbox setup", () => {
  it("saves only the departments kept active for routing", async () => {
    renderWithProviders(<Team />);
    const checkboxes = await screen.findAllByRole("checkbox");
    fireEvent.click(checkboxes[2]);
    fireEvent.click(checkboxes[3]);
    fireEvent.click(screen.getByRole("button", { name: "Save routing mailboxes" }));
    await waitFor(() => expect(mocks.clientApi.putDepartments).toHaveBeenCalledWith([
      { id: 11, name: "Sales", dept_mail: "sales-old@example.com", description: null },
      { id: 12, name: "HR", dept_mail: "hr-old@example.com", description: null },
    ]));
  });
});

describe("notifications", () => {
  it("marks an opened notification read and follows its link", async () => {
    function Location() { const location = useLocation(); return <p>{location.pathname}{location.search}</p>; }
    renderWithProviders(
      <><NotificationBell /><Routes><Route path="/client/mails" element={<Location />} /></Routes></>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Notifications" }));
    fireEvent.click(await screen.findByRole("button", { name: /Important mail/ }));
    await waitFor(() => expect(mocks.notifApi.read).toHaveBeenCalledWith(7));
    expect(await screen.findByText("/client/mails?open=7")).toBeInTheDocument();
  });

  it("closes the menu on a click outside it and on Esc", async () => {
    renderWithProviders(<><NotificationBell /><p>Elsewhere</p></>);
    const bell = screen.getByRole("button", { name: "Notifications" });

    fireEvent.click(bell);
    expect(await screen.findByText("Important mail")).toBeInTheDocument();
    fireEvent.mouseDown(screen.getByText("Elsewhere"));
    expect(screen.queryByText("Important mail")).not.toBeInTheDocument();

    fireEvent.click(bell);
    expect(await screen.findByText("Important mail")).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByText("Important mail")).not.toBeInTheDocument();
    expect(bell).toHaveFocus();
  });

  it("shows the exact time when pointing at a relative time", async () => {
    renderWithProviders(<NotificationBell />);
    fireEvent.click(screen.getByRole("button", { name: "Notifications" }));
    expect(await screen.findByTitle("Nov 11, 2026")).toHaveTextContent("just now");
  });
});

describe("browser tab title", () => {
  it("names the page and shows the unread count", async () => {
    const { default: PageTitle } = await import("@/components/layout/PageTitle");
    mocks.auth = { user: { role: "ClientHead" }, loading: false };
    renderWithProviders(<PageTitle />, { route: "/client/mails" });
    await waitFor(() => expect(document.title).toBe("(1) Mails · HopMail"));
  });

  it("has no count when signed out", async () => {
    const { default: PageTitle } = await import("@/components/layout/PageTitle");
    renderWithProviders(<PageTitle />, { route: "/signin" });
    await waitFor(() => expect(document.title).toBe("Sign in · HopMail"));
  });
});

describe("analytics", () => {
  it("renders KPI values returned from the selected analytics query", async () => {
    mocks.analyticsQuery.mockResolvedValue({ data: {
      kpis: { received: 14, routed: 10, general: 3, failed: 1, important: 2, needs_review: 1 },
      by_department: [], sentiment: {}, sentiment_trend: [], importance: [],
      importance_by_department: [], volume: { by_day: [], by_hour: [] }, top_senders: [],
    } });
    renderWithProviders(<AnalyticsView title="Platform analytics" queryFn={mocks.analyticsQuery} reportFn={vi.fn()} />);
    expect(await screen.findByText("14")).toBeInTheDocument();
    expect(screen.getByText("Received")).toBeInTheDocument();
    expect(mocks.analyticsQuery).toHaveBeenCalledWith(expect.objectContaining({ date_from: expect.any(String), date_to: expect.any(String) }));
  });
});
