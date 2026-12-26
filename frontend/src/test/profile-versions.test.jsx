import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const { profileApi } = vi.hoisted(() => ({
  profileApi: {
    get: vi.fn(),
    defaults: vi.fn(),
    limits: vi.fn(),
    versions: vi.fn(),
    restore: vi.fn(),
    save: vi.fn(),
    test: vi.fn(),
    departmentAccuracy: vi.fn(),
    applyCalibration: vi.fn(),
    reanalyze: vi.fn(),
    reanalysisStatus: vi.fn(),
  },
}));

vi.mock("@/api/endpoints", () => ({ profileApi }));
vi.mock("react-hot-toast", () => ({ default: { success: vi.fn(), error: vi.fn() } }));
vi.mock("@/lib/utils", () => ({ fmtDateTime: () => "Nov 14, 2026" }));
vi.mock("@/components/common/common", () => ({ PageHeader: ({ title }) => <h1>{title}</h1> }));
vi.mock("@/components/ui/ui", () => ({
  Button: ({ children, loading, ...props }) => <button {...props}>{children}</button>,
  Card: ({ children }) => <section>{children}</section>,
  ErrorBox: () => null,
  Input: ({ label, hint, ...props }) => <label>{label}<input {...props} /></label>,
  Spinner: () => <div>Loading</div>,
  Textarea: ({ label, hint, ...props }) => <label>{label}<textarea {...props} /></label>,
}));

import ClassificationProfile from "@/pages/client/ClassificationProfile";

const level = (name) => ({ name, description: `${name} level description text.`, color: "#9ca3af", notify: false, is_default: false });

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("profile version history", () => {
  it("lists versions and restores an older one", async () => {
    profileApi.get.mockResolvedValue({ data: {
      version: 2, positive_desc: "Thanks and compliments from happy customers.",
      negative_desc: "Complaints, delays and unhappy customers.", neutral_desc: "Ordinary questions and information.",
      levels: [level("Urgent"), level("Normal")],
    } });
    profileApi.limits.mockResolvedValue({ data: { max_importance_levels: 6 } });
    profileApi.departmentAccuracy.mockResolvedValue({ data: null });
    profileApi.versions.mockResolvedValue({ data: [
      { id: 12, version: 2, is_active: true, change_note: "Added Urgent", created_at: "2026-11-14T08:00:00" },
      { id: 11, version: 1, is_active: false, change_note: null, created_at: "2026-11-10T08:00:00" },
    ] });
    profileApi.restore.mockResolvedValue({ data: { version: 3 } });

    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <ClassificationProfile />
      </QueryClientProvider>,
    );

    expect(await screen.findByText("Version 2")).toBeInTheDocument();
    expect(screen.getByText("Added Urgent · Nov 14, 2026")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Restore" })).toHaveLength(1);   // not for the active one

    fireEvent.click(screen.getByRole("button", { name: "Restore" }));
    await waitFor(() => expect(profileApi.restore).toHaveBeenCalledWith(1));
  });
});
