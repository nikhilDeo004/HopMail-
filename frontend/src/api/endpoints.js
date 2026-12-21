import api from "./client";

export const authApi = {
  signup: (body) => api.post("/auth/signup", body),
  verifyOtp: (body) => api.post("/auth/verify-otp", body),
  resendOtp: (body) => api.post("/auth/resend-otp", body),
  login: (body) => api.post("/auth/login", body),
  logout: (body) => api.post("/auth/logout", body),
  forgot: (body) => api.post("/auth/forgot-password", body),
  reset: (body) => api.post("/auth/reset-password", body),
  me: () => api.get("/auth/me"),
  changePassword: (body) => api.post("/auth/change-password", body),
  saveThemePreference: (body) => api.put("/auth/theme-preference", body),
  tutorialSeen: () => api.post("/auth/tutorial-seen"),
  inviteInfo: (token) => api.get("/auth/invite-info", { params: { token } }),
  acceptInvite: (body) => api.post("/auth/accept-invite", body),
};

export const clientApi = {
  setup: (body) => api.post("/clients/setup", body),
  me: () => api.get("/clients/me"),
  update: (body) => api.put("/clients/me", body),
  putDepartments: (body) => api.put("/clients/me/departments", body),
  mailAccess: (body) => api.put("/clients/me/mail-access", body),
  googleStart: () => api.get("/oauth/google/start"),
  googleDisconnect: () => api.post("/oauth/google/disconnect"),
  departmentGoogleStatus: () => api.get("/oauth/department/google/status"),
  departmentGoogleStart: () => api.get("/oauth/department/google/start"),
  departmentGoogleDisconnect: () => api.post("/oauth/department/google/disconnect"),
};

export const teamApi = {
  list: () => api.get("/team/dept-heads"),
  invite: (body) => api.post("/team/dept-heads", body),
  createDepartmentAndInvite: (body) => api.post("/team/departments/invite", body),
  update: (id, body) => api.patch(`/team/dept-heads/${id}`, body),
  remove: (id) => api.delete(`/team/dept-heads/${id}`),
  revokeInvite: (id) => api.post(`/team/invites/${id}/revoke`),
};

export const profileApi = {
  get: () => api.get("/profile"),
  defaults: () => api.get("/profile/default"),
  limits: () => api.get("/profile/limits"),
  save: (body) => api.put("/profile", body),
  versions: () => api.get("/profile/versions"),
  version: (version) => api.get(`/profile/versions/${version}`),
  restore: (version) => api.post(`/profile/versions/${version}/restore`),
  test: (body) => api.post("/profile/test", body),
  departmentAccuracy: () => api.get("/profile/department-accuracy"),
  applyCalibration: () => api.post("/profile/calibration/apply"),
  reanalyze: (body) => api.post("/profile/reanalyze", body),
  reanalysisStatus: (jobId) => api.get(`/profile/reanalyze/${jobId}`),
};

export const mailApi = {
  list: (params) => api.get("/mails", { params }),
  get: (id) => api.get(`/mails/${id}`),
  feedback: (id, body) => api.patch(`/mails/${id}/feedback`, body),
  confirmDepartment: (id) => api.post(`/mails/${id}/confirm-department`),
  state: (id, body) => api.patch(`/mails/${id}/state`, body),
  gmailLink: (id) => api.get(`/mails/${id}/gmail-link`),
  retryForward: (id) => api.post(`/mails/${id}/retry-forward`),
};

export const statsApi = {
  dashboard: (params) => api.get("/dashboard", { params }),
  analytics: (params) => api.get("/analytics", { params }),
  report: (params) =>
    api.get("/analytics/report", { params, responseType: "blob" }),
};

export const notifApi = {
  list: (params) => api.get("/notifications", { params }),
  read: (id) => api.post(`/notifications/${id}/read`),
  readAll: () => api.post("/notifications/read-all"),
  prefs: () => api.get("/notifications/preferences"),
  savePrefs: (body) => api.put("/notifications/preferences", body),
};

export const adminApi = {
  dashboard: () => api.get("/admin/dashboard"),
  requests: (status) => api.get("/admin/requests", { params: { status } }),
  approve: (id, note) => api.post(`/admin/requests/${id}/approve`, { note }),
  reject: (id, note) => api.post(`/admin/requests/${id}/reject`, { note }),
  client: (id) => api.get(`/admin/clients/${id}`),
  setAccess: (id, status) =>
    api.patch(`/admin/clients/${id}/access`, { status }),
  removeClient: (id) => api.delete(`/admin/clients/${id}`),
  analytics: (params) => api.get("/admin/analytics", { params }),
  report: (params) =>
    api.get("/admin/report", { params, responseType: "blob" }),
  settings: () => api.get("/admin/settings"),
  saveSettings: (body) => api.put("/admin/settings", body),
  errors: (page = 1, filters = {}) =>
    api.get("/admin/error-logs", { params: { page, ...filters } }),
  errorsExport: (params) =>
    api.get("/admin/error-logs/export", { params, responseType: "blob" }),
  audit: (page = 1) => api.get("/admin/audit-logs", { params: { page } }),
  llmUsage: () => api.get("/admin/llm-usage"),
  users: () => api.get("/admin/users"),
  addUser: (body) => api.post("/admin/users", body),
  removeUser: (id) => api.delete(`/admin/users/${id}`),
    failedNotificationEmails: (params) =>
    api.get("/admin/notification-emails/failed", { params }),
  retryNotificationEmail: (id) =>
    api.post(`/admin/notification-emails/${id}/retry`),
    emailDeliveryStatus: () => api.get("/admin/email-delivery-status"),
    testSmtp: () => api.post("/admin/test-smtp"),
    clients: () => api.get("/admin/clients"),
  messages: (params) => api.get("/admin/messages", { params }),
  messagesUnread: () => api.get("/admin/messages/unread-count"),
  setMessageStatus: (id, status) =>
    api.patch(`/admin/messages/${id}`, { status }),
};

export const publicApi = {
  contact: (body) => api.post("/public/contact", body),
};
