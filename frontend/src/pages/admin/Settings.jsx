import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useNavigate } from "react-router-dom";

import { adminApi, authApi } from "@/api/endpoints";
import { PageHeader } from "@/components/common/common";
import { Button, Card, ErrorBox, Input, Select, Spinner } from "@/components/ui/ui";
import { useAuth } from "@/context/AuthContext";
import ThemePreferenceCard from "@/components/common/ThemePreferenceCard";
import { emailValidationError } from "@/lib/emailValidation";
import { nameValidationError } from "@/lib/nameValidation";

const SETTINGS_FIELDS = [
  {
    key: "dept_confidence_limit",
    label: "Department confidence limit",
    type: "number",
    step: "0.01",
    min: "0",
    max: "1",
  },
  { key: "llm_provider", label: "AI provider", type: "text" },
  { key: "llm_model", label: "AI model", type: "text" },
  {
    key: "llm_timeout_seconds",
    label: "AI timeout (seconds)",
    type: "number",
    min: "1",
  },
  {
    key: "analysis_min_confidence",
    label: "Minimum analysis confidence",
    type: "number",
    step: "0.01",
    min: "0",
    max: "1",
  },
  {
    key: "poll_interval_seconds",
    label: "Mail polling interval (seconds)",
    type: "number",
    min: "1",
  },
  {
    key: "max_body_chars",
    label: "Maximum mail body characters",
    type: "number",
    min: "1",
  },
  {
    key: "max_importance_levels",
    label: "Maximum importance levels",
    type: "number",
    min: "2",
    max: "6",
  },
  {
    key: "retry_forward_times",
    label: "Forward retry attempts",
    type: "number",
    min: "0",
  },
];

const emptyAdminForm = {
  name: "",
  email: "",
  password: "",
};

const emptyPasswordForm = {
  old_password: "",
  new_password: "",
  confirm_password: "",
};

export default function AdminSettings() {
  const queryClient = useQueryClient();
  const { logout, refreshUser } = useAuth();
  const navigate = useNavigate();

  const [settings, setSettings] = useState({});
  const [adminForm, setAdminForm] = useState(emptyAdminForm);
  const [passwordForm, setPasswordForm] = useState(emptyPasswordForm);
  const [auditPage, setAuditPage] = useState(1);
  const [errorPage, setErrorPage] = useState(1);

  const settingsQuery = useQuery({
    queryKey: ["admin-settings"],
    queryFn: async () => (await adminApi.settings()).data,
  });

  const emailDeliveryQuery = useQuery({
    queryKey: ["admin-email-delivery-status"],
    queryFn: async () => (await adminApi.emailDeliveryStatus()).data,
    refetchInterval: 30000,
  });

  const adminsQuery = useQuery({
    queryKey: ["admin-users"],
    queryFn: async () => (await adminApi.users()).data,
  });

  const auditQuery = useQuery({
    queryKey: ["admin-audit", auditPage],
    queryFn: async () => (await adminApi.audit(auditPage)).data,
  });

  const errorQuery = useQuery({
    queryKey: ["admin-errors", errorPage],
    queryFn: async () => (await adminApi.errors(errorPage)).data,
  });

  useEffect(() => {
    if (settingsQuery.data) {
      setSettings(settingsQuery.data.settings ?? settingsQuery.data);
    }
  }, [settingsQuery.data]);

  const saveMutation = useMutation({
    mutationFn: (values) => adminApi.saveSettings(values),
    onSuccess: async () => {
      setAuditPage(1);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["admin-settings"] }),
        queryClient.invalidateQueries({ queryKey: ["admin-audit"] }),
        refreshUser(),
      ]);
      toast.success("System settings saved");
    },
    onError: () => toast.error("Could not save system settings"),
  });

  const testSmtpMutation = useMutation({
    mutationFn: () => adminApi.testSmtp(),
    onSuccess: async () => {
      toast.success("SMTP connection verified");
      await queryClient.invalidateQueries({
        queryKey: ["admin-email-delivery-status"],
      });
    },
    onError: (error) => {
      const message =
        error.response?.data?.detail || "SMTP connection check failed";
      toast.error(
        typeof message === "string" ? message : "SMTP connection check failed",
      );
    },
  });

  const addAdminMutation = useMutation({
    mutationFn: (body) => adminApi.addUser(body),
    onSuccess: async () => {
      setAdminForm(emptyAdminForm);
      setAuditPage(1);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["admin-users"] }),
        queryClient.invalidateQueries({ queryKey: ["admin-audit"] }),
      ]);
      toast.success("Admin account created");
    },
    onError: (error) => {
      const message =
        error.response?.data?.detail || "Could not create Admin account";
      toast.error(
        typeof message === "string"
          ? message
          : "Could not create Admin account",
      );
    },
  });

  const removeAdminMutation = useMutation({
    mutationFn: (id) => adminApi.removeUser(id),
    onSuccess: async () => {
      setAuditPage(1);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["admin-users"] }),
        queryClient.invalidateQueries({ queryKey: ["admin-audit"] }),
      ]);
      toast.success("Admin account deactivated");
    },
    onError: (error) => {
      const message =
        error.response?.data?.detail || "Could not deactivate Admin account";
      toast.error(
        typeof message === "string"
          ? message
          : "Could not deactivate Admin account",
      );
    },
  });

  const changePasswordMutation = useMutation({
    mutationFn: (body) => authApi.changePassword(body),
    onSuccess: async () => {
      setPasswordForm(emptyPasswordForm);
      toast.success("Password changed. Please sign in again.");
      await logout();
      navigate("/signin", { replace: true });
    },
    onError: (error) => {
      const message =
        error.response?.data?.detail || "Could not change your password";
      toast.error(
        typeof message === "string"
          ? message
          : "Could not change your password",
      );
    },
  });

  function handleAddAdmin(event) {
    event.preventDefault();

    const nameError = nameValidationError(adminForm.name, { maxLength: 100 });
    const validationError = emailValidationError(adminForm.email);
    if (nameError || validationError) {
      toast.error(nameError || validationError);
      return;
    }

    addAdminMutation.mutate({
      name: adminForm.name.trim(),
      email: adminForm.email.trim().toLowerCase(),
      password: adminForm.password,
    });
  }

  function handleRemoveAdmin(admin) {
    const confirmed = window.confirm(
      `Deactivate the Admin account for ${admin.email}?`,
    );

    if (confirmed) {
      removeAdminMutation.mutate(admin.id);
    }
  }

  function handleChangePassword(event) {
    event.preventDefault();

    if (passwordForm.new_password !== passwordForm.confirm_password) {
      toast.error("The new passwords do not match");
      return;
    }

    if (
      passwordForm.new_password.length < 8 ||
      passwordForm.new_password.length > 32 ||
      !/[A-Za-z]/.test(passwordForm.new_password) ||
      !/\d/.test(passwordForm.new_password)
    ) {
      toast.error(
        "New password must be 8 to 32 characters and include a letter and a number",
      );
      return;
    }

    changePasswordMutation.mutate({
      old_password: passwordForm.old_password,
      new_password: passwordForm.new_password,
    });
  }

  if (
    settingsQuery.isLoading ||
    emailDeliveryQuery.isLoading ||
    adminsQuery.isLoading ||
    auditQuery.isLoading ||
    errorQuery.isLoading
  ) {
    return <Spinner />;
  }

  const admins = adminsQuery.data ?? [];
  const auditEntries = auditQuery.data ?? [];
  const errorEntries = errorQuery.data ?? [];
  const emailDelivery = emailDeliveryQuery.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="System settings"
        text="Configure HopMail and manage platform Admin accounts."
      />

      <ThemePreferenceCard />

      <ErrorBox
        error={
          settingsQuery.error ||
          emailDeliveryQuery.error ||
          adminsQuery.error ||
          auditQuery.error ||
          errorQuery.error ||
          saveMutation.error ||
          testSmtpMutation.error ||
          addAdminMutation.error ||
          removeAdminMutation.error
        }
      />

      <Card className="space-y-5">
        <Select
          label="HopMail default theme for accounts using company default"
          value={settings.company_theme_default ?? "auto"}
          onChange={(event) =>
            setSettings((current) => ({
              ...current,
              company_theme_default: event.target.value,
            }))
          }
        >
          <option value="auto">Automatic day/night</option>
          <option value="light">Light</option>
          <option value="dark">Dark</option>
        </Select>
        <p className="-mt-3 text-xs text-muted">
          Users may choose this company default or save a personal theme in their own settings.
        </p>
        <h2 className="text-lg font-semibold">System settings</h2>

        {SETTINGS_FIELDS.map((field) => (
          <Input
            key={field.key}
            label={field.label}
            type={field.type}
            step={field.step}
            min={field.min}
            max={field.max}
            value={settings[field.key] ?? ""}
            onChange={(event) =>
              setSettings((current) => ({
                ...current,
                [field.key]: event.target.value,
              }))
            }
          />
        ))}

        <Button
          type="button"
          loading={saveMutation.isPending}
          onClick={() => saveMutation.mutate(settings)}
        >
          Save system settings
        </Button>
      </Card>

      <Card className="space-y-3">
        <div>
          <h2 className="text-lg font-semibold">Outgoing alert email</h2>
          <p className="mt-1 text-sm text-muted">
            SMTP is used to send HopMail alert emails.
          </p>
        </div>

        <p className="text-sm">
          SMTP configured:{" "}
          <span className="font-medium">
            {emailDelivery?.smtp_configured == null
              ? "Unknown"
              : emailDelivery.smtp_configured
                ? "Yes"
                : "No"}
          </span>
        </p>

        <div className="flex flex-wrap gap-5 text-sm text-muted">
          <span>
            Pending alerts: {emailDelivery?.pending_alert_emails ?? "—"}
          </span>
          <span>
            Failed alerts: {emailDelivery?.failed_alert_emails ?? "—"}
          </span>
        </div>

        <Button
          type="button"
          loading={testSmtpMutation.isPending}
          disabled={!emailDelivery?.smtp_configured}
          onClick={() => testSmtpMutation.mutate()}
        >
          Test SMTP connection
        </Button>
      </Card>

      <Card className="space-y-5">
        <div>
          <h2 className="text-lg font-semibold">Admin accounts</h2>
          <p className="mt-1 text-sm text-muted">
            Create another platform Admin or deactivate an existing account.
          </p>
        </div>

        <form onSubmit={handleAddAdmin} className="space-y-4">
          <Input
            label="Full name"
            type="text"
            required
            minLength={2}
            maxLength={100}
            autoComplete="name"
            value={adminForm.name}
            onChange={(event) =>
              setAdminForm((current) => ({
                ...current,
                name: event.target.value,
              }))
            }
            error={
              adminForm.name
                ? nameValidationError(adminForm.name, { maxLength: 100 })
                : undefined
            }
          />

          <Input
            label="Email"
            type="email"
            required
            maxLength={250}
            autoComplete="email"
            value={adminForm.email}
            onChange={(event) =>
              setAdminForm((current) => ({
                ...current,
                email: event.target.value,
              }))
            }
            error={
              adminForm.email
                ? emailValidationError(adminForm.email)
                : undefined
            }
          />

          <Input
            label="Temporary password"
            type="password"
            required
            minLength={8}
            maxLength={32}
            autoComplete="new-password"
            value={adminForm.password}
            onChange={(event) =>
              setAdminForm((current) => ({
                ...current,
                password: event.target.value,
              }))
            }
          />

          <Button type="submit" loading={addAdminMutation.isPending}>
            Create Admin account
          </Button>
        </form>

        <div className="space-y-3 border-t border-border pt-4">
          <h3 className="font-medium">Existing Admins</h3>

          {admins.length === 0 ? (
            <p className="text-sm text-muted">No Admin accounts found.</p>
          ) : (
            admins.map((admin) => (
              <div
                key={admin.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-border p-3"
              >
                <div>
                  <p className="font-medium">{admin.name}</p>
                  <p className="text-sm text-muted">{admin.email}</p>
                  <p className="text-xs text-muted">
                    {admin.is_active ? "Active" : "Inactive"}
                  </p>
                </div>

                {admin.is_active && (
                  <Button
                    type="button"
                    disabled={removeAdminMutation.isPending}
                    onClick={() => handleRemoveAdmin(admin)}
                  >
                    Deactivate
                  </Button>
                )}
              </div>
            ))
          )}
        </div>
      </Card>

      <Card className="space-y-5">
        <div>
          <h2 className="text-lg font-semibold">Change your password</h2>
          <p className="mt-1 text-sm text-muted">
            Enter your current password and choose a new one.
          </p>
        </div>

        <form onSubmit={handleChangePassword} className="space-y-4">
          <Input
            label="Current password"
            type="password"
            required
            autoComplete="current-password"
            value={passwordForm.old_password}
            onChange={(event) =>
              setPasswordForm((current) => ({
                ...current,
                old_password: event.target.value,
              }))
            }
          />

          <Input
            label="New password"
            type="password"
            required
            minLength={8}
            maxLength={32}
            autoComplete="new-password"
            value={passwordForm.new_password}
            onChange={(event) =>
              setPasswordForm((current) => ({
                ...current,
                new_password: event.target.value,
              }))
            }
          />

          <Input
            label="Confirm new password"
            type="password"
            required
            minLength={8}
            maxLength={32}
            autoComplete="new-password"
            value={passwordForm.confirm_password}
            onChange={(event) =>
              setPasswordForm((current) => ({
                ...current,
                confirm_password: event.target.value,
              }))
            }
          />

          <Button type="submit" loading={changePasswordMutation.isPending}>
            Change password
          </Button>
        </form>
      </Card>

      <Card className="space-y-4">
        <div>
          <h2 className="text-lg font-semibold">Recent audit activity</h2>
          <p className="mt-1 text-sm text-muted">
            Recent account and system changes recorded by HopMail.
          </p>
        </div>

        {auditEntries.length === 0 ? (
          <p className="text-sm text-muted">No audit activity found.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border text-muted">
                <tr>
                  <th className="px-3 py-2 font-medium">Time</th>
                  <th className="px-3 py-2 font-medium">Action</th>
                  <th className="px-3 py-2 font-medium">Actor</th>
                  <th className="px-3 py-2 font-medium">Client ID</th>
                  <th className="px-3 py-2 font-medium">Entity</th>
                </tr>
              </thead>
              <tbody>
                {auditEntries.map((entry) => (
                  <tr
                    key={entry.id}
                    className="border-b border-border last:border-0"
                  >
                    <td className="whitespace-nowrap px-3 py-2">
                      {entry.created_at
                        ? new Date(entry.created_at).toLocaleString()
                        : "—"}
                    </td>
                    <td className="px-3 py-2">{entry.action}</td>
                    <td className="px-3 py-2">
                      <div>
                        {entry.actor_name ||
                          (entry.actor ? `User #${entry.actor}` : "System")}
                      </div>
                      {entry.actor_email && (
                        <div className="text-xs text-muted">
                          {entry.actor_email}
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-2">{entry.client_id ?? "—"}</td>
                    <td className="px-3 py-2">{entry.entity ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex items-center justify-between border-t border-border pt-3">
          <span className="text-sm text-muted">Page {auditPage}</span>
          <div className="flex gap-2">
            <Button
              type="button"
              disabled={auditPage <= 1}
              onClick={() => setAuditPage((page) => Math.max(1, page - 1))}
            >
              Previous
            </Button>
            <Button
              type="button"
              disabled={auditEntries.length < 50}
              onClick={() => setAuditPage((page) => page + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      </Card>

      <Card className="space-y-4">
        <div>
          <h2 className="text-lg font-semibold">Recent error logs</h2>
          <p className="mt-1 text-sm text-muted">
            Backend and worker errors recorded by HopMail.
          </p>
        </div>

        {errorEntries.length === 0 ? (
          <p className="text-sm text-muted">No error logs found.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border text-muted">
                <tr>
                  <th className="px-3 py-2 font-medium">Time</th>
                  <th className="px-3 py-2 font-medium">Level</th>
                  <th className="px-3 py-2 font-medium">Source</th>
                  <th className="px-3 py-2 font-medium">Client ID</th>
                  <th className="px-3 py-2 font-medium">Message</th>
                </tr>
              </thead>
              <tbody>
                {errorEntries.map((entry) => (
                  <tr
                    key={entry.id}
                    className="border-b border-border last:border-0"
                  >
                    <td className="whitespace-nowrap px-3 py-2">
                      {entry.created_at
                        ? new Date(entry.created_at).toLocaleString()
                        : "—"}
                    </td>
                    <td className="px-3 py-2">{entry.level}</td>
                    <td className="px-3 py-2">{entry.source}</td>
                    <td className="px-3 py-2">{entry.client_id ?? "—"}</td>
                    <td className="max-w-md whitespace-normal px-3 py-2">
                      {entry.message}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex items-center justify-between border-t border-border pt-3">
          <span className="text-sm text-muted">Page {errorPage}</span>
          <div className="flex gap-2">
            <Button
              type="button"
              disabled={errorPage <= 1}
              onClick={() => setErrorPage((page) => Math.max(1, page - 1))}
            >
              Previous
            </Button>
            <Button
              type="button"
              disabled={errorEntries.length < 50}
              onClick={() => setErrorPage((page) => page + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      </Card>
    </div>
  );
}
