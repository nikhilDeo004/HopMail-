import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, waitFor } from "@testing-library/react";

const me = vi.fn();
vi.mock("@/api/endpoints", () => ({ authApi: { me: (...args) => me(...args), logout: vi.fn() } }));
vi.mock("@/lib/theme", () => ({ useTheme: { getState: () => ({ setPreference: () => {} }) } }));

import { AuthProvider, useAuth } from "@/context/AuthContext";

function Probe({ onState }) {
  onState(useAuth());
  return null;
}

async function loadWith(error) {
  localStorage.setItem("access_token", "old-access");
  localStorage.setItem("refresh_token", "old-refresh");
  me.mockRejectedValueOnce(error);
  let state;
  render(<AuthProvider><Probe onState={(value) => { state = value; }} /></AuthProvider>);
  await waitFor(() => expect(state.loading).toBe(false));
  return state;
}

afterEach(() => {
  cleanup();
  localStorage.clear();
  me.mockReset();
});

describe("loading the session on page load", () => {
  it("keeps the saved session when the API can't be reached", async () => {
    const state = await loadWith(Object.assign(new Error("Network Error"), { code: "ERR_NETWORK" }));

    expect(state.user).toBeNull();
    expect(localStorage.getItem("refresh_token")).toBe("old-refresh");
  });

  it("ends the session when the server rejects it", async () => {
    await loadWith(Object.assign(new Error("Unauthorized"), { response: { status: 401 } }));

    expect(localStorage.getItem("access_token")).toBeNull();
    expect(localStorage.getItem("refresh_token")).toBeNull();
  });
});
