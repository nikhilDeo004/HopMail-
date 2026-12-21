import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";

import { tokens } from "@/api/client";
import { authApi } from "@/api/endpoints";
import { useTheme } from "@/lib/theme";


const Ctx = createContext(null);

export const useAuth = () => useContext(Ctx);

function applyAccountTheme(user) {
  const savedPreference =
    user?.theme_preference || localStorage.getItem("theme_preference") || "auto";
  useTheme.getState().setPreference(
    savedPreference,
    user?.company_theme_default || "auto",
  );
}


export function homeFor(user) {
  if (!user) return "/signin";
  if (user.role === "Admin") return "/admin";

  if (user.client_status === "SetupRequired") {
    return user.tutorial_seen ? "/client/setup" : "/client/tutorial";
  }

  if (["Pending", "Denied", "Suspended"].includes(user.client_status)) {
    return "/status";
  }

  return user.role === "DeptHead" ? "/department" : "/client";
}


export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(tokens.access));

  const refreshUser = useCallback(async () => {
    try {
      const { data } = await authApi.me();
      applyAccountTheme(data);
      setUser(data);
      return data;
    } catch (error) {
      // Only a server that rejects the session ends it. If the API simply
      // can't be reached (restarting, offline), keep the tokens so the next
      // page load signs the user straight back in.
      if (error?.response?.status === 401) {
        tokens.clear();
      }
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (tokens.access) {
      refreshUser();
    } else {
      setLoading(false);
    }
  }, [refreshUser]);

  // data is the response from /auth/login or /auth/accept-invite.
  const startSession = (data) => {
    tokens.set(data.access_token, data.refresh_token);
    applyAccountTheme(data.user);
    setUser(data.user);
    return data.user;
  };

  const login = async (email, password) => {
    const { data } = await authApi.login({ email, password });
    return startSession(data);
  };

  const logout = async () => {
    try {
      await authApi.logout({ refresh_token: tokens.refresh });
    } catch {
      // Clear the local session even if the API logout request fails.
    }

    tokens.clear();
    setUser(null);
  };

  return (
    <Ctx.Provider
      value={{
        user,
        loading,
        login,
        logout,
        startSession,
        refreshUser,
      }}
    >
      {children}
    </Ctx.Provider>
  );
}

