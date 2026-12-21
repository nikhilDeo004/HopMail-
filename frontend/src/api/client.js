import axios from "axios";

const BASE = import.meta.env.VITE_API_URL;

export const tokens = {
  get access() {
    return localStorage.getItem("access_token");
  },
  get refresh() {
    return localStorage.getItem("refresh_token");
  },
  set(accessToken, refreshToken) {
    if (accessToken) localStorage.setItem("access_token", accessToken);
    if (refreshToken) localStorage.setItem("refresh_token", refreshToken);
  },
  clear() {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
  },
};

const api = axios.create({ baseURL: BASE });

api.interceptors.request.use((config) => {
  if (tokens.access) {
    config.headers = config.headers || {};
    config.headers.Authorization = `Bearer ${tokens.access}`;
  }
  return config;
});

const PUBLIC_AUTH_ENDPOINTS = new Set([
  "signup",
  "verify-otp",
  "resend-otp",
  "login",
  "refresh",
  "logout",
  "forgot-password",
  "reset-password",
  "invite-info",
  "accept-invite",
]);

function isPublicAuthRequest(url) {
  const path = `/${String(url || "")
    .split("?")[0]
    .replace(/^\/+/, "")}`;
  const match = path.match(/\/auth\/([^/]+)$/);
  return Boolean(match && PUBLIC_AUTH_ENDPOINTS.has(match[1]));
}

let refreshing = null;

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const status = error.response?.status;

    if (
      status !== 401 ||
      !original ||
      original._retry ||
      isPublicAuthRequest(original.url)
    ) {
      return Promise.reject(error);
    }

    if (!tokens.refresh) {
      if (tokens.access) {
        tokens.clear();
        window.location.href = "/signin";
      }
      return Promise.reject(error);
    }

    original._retry = true;

    try {
      if (!refreshing) {
        const refreshUrl = `${BASE.replace(/\/+$/, "")}/auth/refresh`;

        refreshing = axios
          .post(refreshUrl, {
            refresh_token: tokens.refresh,
          })
          .finally(() => {
            refreshing = null;
          });
      }

      const { data } = await refreshing;
      tokens.set(data.access_token, data.refresh_token);

      original.headers = original.headers || {};
      original.headers.Authorization = `Bearer ${data.access_token}`;

      return api(original);
    } catch (refreshError) {
      // The server answered "no" (expired, revoked): the session is over.
      // No answer at all (network error): keep the tokens and just fail this request.
      if (refreshError.response) {
        tokens.clear();
        window.location.href = "/signin";
      }
      return Promise.reject(refreshError);
    }
  },
);

// Turns API errors into one readable sentence for toasts and forms.
export function errorMessage(error, fallback = "Something went wrong") {
  const detail = error?.response?.data?.detail;

  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((item) => item.msg).join(", ");

  return error?.message || fallback;
}

export default api;