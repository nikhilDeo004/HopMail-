import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useSearchParams } from "react-router-dom";

import { authApi, clientApi, notifApi } from "@/api/endpoints";
import { PageHeader } from "@/components/common/common";
import { Button, Card, ErrorBox, Input, Select, Spinner } from "@/components/ui/ui";
import { useAuth } from "@/context/AuthContext";
import { fmtDateTime } from "@/lib/utils";
import ThemePreferenceCard from "@/components/common/ThemePreferenceCard";
import { HopMark } from "@/components/common/Logo";

function preferenceObject(data) {
  return data?.preferences ?? data?.prefs ?? data ?? {};
}

function readableLabel(key) {
  return key
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export default function Settings() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const [preferences, setPreferences] = useState({});
  // Set when Google sends the user back after a successful connection, so the
  // HopMail ears pop up once next to the Gmail status.
  const [justConnected, setJustConnected] = useState(false);
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const prefsQuery = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: async () => (await notifApi.prefs()).data,
  });

  const clientQuery = useQuery({
    queryKey: ["client-me"],
    queryFn: async () => (await clientApi.me()).data,
    enabled: user?.role === "ClientHead",
    refetchInterval: user?.role === "ClientHead" ? 15000 : false,
  });

  const departmentGmailQuery = useQuery({
    queryKey: ["department-gmail-status"],
    queryFn: async () => (await clientApi.departmentGoogleStatus()).data,
    enabled: user?.role === "DeptHead",
  });

  useEffect(() => {
    if (prefsQuery.data) {
      setPreferences(preferenceObject(prefsQuery.data));
    }
  }, [prefsQuery.data]);

  useEffect(() => {
    const result = searchParams.get("gmail");
    if (!result) return;

    if (result === "connected") {
      toast.success("Gmail connected successfully");
      setJustConnected(true);
      queryClient.invalidateQueries({ queryKey: ["client-me"] });
      queryClient.invalidateQueries({ queryKey: ["department-gmail-status"] });
    } else {
      toast.error(
        "Google connection did not complete. Check the OAuth setup and try again.",
      );
    }

    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete("gmail");
    setSearchParams(nextParams, { replace: true });
  }, [queryClient, searchParams, setSearchParams]);

  const prefsMutation = useMutation({
    mutationFn: (body) => notifApi.savePrefs(body),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["notification-preferences"] }),
        // The bell follows "In-app notifications" at once, not after its 30 s refresh.
        queryClient.invalidateQueries({ queryKey: ["notifications"] }),
      ]);
      toast.success("Notification preferences saved");
    },
    onError: () => toast.error("Could not save notification preferences"),
  });

  const passwordMutation = useMutation({
    mutationFn: (body) => authApi.changePassword(body),
    onSuccess: () => {
      setOldPassword("");
      setNewPassword("");
      toast.success("Password changed");
    },
    onError: () => toast.error("Could not change password"),
  });

  const connectMutation = useMutation({
    mutationFn: async () => (await clientApi.googleStart()).data,
    onSuccess: (data) => {
      if (data.authorization_url) {
        window.location.assign(data.authorization_url);
      } else {
        toast.error("The server did not return a Google authorization URL");
      }
    },
    onError: () => toast.error("Could not start Google connection"),
  });

  const disconnectMutation = useMutation({
    mutationFn: async () => (await clientApi.googleDisconnect()).data,
    onSuccess: async (data) => {
      await queryClient.invalidateQueries({ queryKey: ["client-me"] });
      toast.success("Gmail disconnected from HopMail");

      if (!data.google_access_revoked) {
        toast(
          "HopMail stopped using Gmail, but Google access could not be revoked automatically. Remove HopMail from your Google Account permissions if needed.",
          { duration: 7000 },
        );
      }
    },
    onError: (error) => {
      toast.error(
        error.response?.data?.detail || "Could not disconnect Gmail",
      );
    },
  });

  const departmentConnectMutation = useMutation({
    mutationFn: async () => (await clientApi.departmentGoogleStart()).data,
    onSuccess: (data) => {
      if (data.authorization_url) window.location.assign(data.authorization_url);
      else toast.error("The server did not return a Google authorization URL");
    },
    onError: () => toast.error("Could not start Department Gmail connection"),
  });

  const departmentDisconnectMutation = useMutation({
    mutationFn: async () => (await clientApi.departmentGoogleDisconnect()).data,
    onSuccess: async (data) => {
      await queryClient.invalidateQueries({ queryKey: ["department-gmail-status"] });
      toast.success("Department Gmail disconnected from HopMail");
      if (!data.google_access_revoked) {
        toast("HopMail stopped using Gmail, but Google access could not be revoked automatically.", { duration: 7000 });
      }
    },
    onError: (error) => toast.error(error.response?.data?.detail || "Could not disconnect Department Gmail"),
  });

  if (
    prefsQuery.isLoading ||
    (user?.role === "ClientHead" && clientQuery.isLoading) ||
    (user?.role === "DeptHead" && departmentGmailQuery.isLoading)
  ) {
    return <Spinner />;
  }

  const booleanPreferences = Object.entries(preferences).filter(
    ([, value]) => typeof value === "boolean",
  );
  const hasDigestPreference = typeof preferences.digest === "string";
  const gmailConnected = clientQuery.data?.mail_connected === true;

  function submitPassword(event) {
    event.preventDefault();
    passwordMutation.mutate({
      old_password: oldPassword,
      new_password: newPassword,
    });
  }

  function disconnectGmail() {
    const confirmed = window.confirm(
      "Disconnect the company Gmail account? HopMail will stop polling and processing new mail from it.",
    );

    if (confirmed) {
      disconnectMutation.mutate();
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings"
        text="Manage your account and notification preferences."
      />

      <ErrorBox
        error={
          prefsQuery.error ||
          clientQuery.error ||
          departmentGmailQuery.error ||
          prefsMutation.error ||
          passwordMutation.error ||
          connectMutation.error ||
          disconnectMutation.error ||
          departmentConnectMutation.error ||
          departmentDisconnectMutation.error
        }
      />

      <ThemePreferenceCard />

      {user?.role === "ClientHead" && (
        <Card className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <HopMark
              key={justConnected ? "pop" : gmailConnected ? "idle" : "droop"}
              pose={justConnected ? "pop" : gmailConnected ? "idle" : "droop"}
              className="mt-0.5 h-10 w-10 shrink-0"
              fill="var(--surface)"
            />
          <div>
            <h2 className="font-medium">Gmail connection</h2>
            <p className="text-sm text-muted">
              {gmailConnected
                ? "Your company Gmail account is connected."
                : "Connect your company Gmail account to enable mail processing."}
            </p>

            {gmailConnected && (
              <div className="mt-2 space-y-1">
                <p
                  className={
                    clientQuery.data?.last_error
                      ? "text-sm text-red-500"
                      : "text-sm text-muted"
                  }
                >
                  {clientQuery.data?.last_error
                    ? `Mail worker issue: ${clientQuery.data.last_error}`
                    : "No worker error is currently recorded."}
                </p>
                <p className="text-xs text-muted">
                  Last successful poll:{" "}
                  {clientQuery.data?.last_polled_at
                    ? fmtDateTime(clientQuery.data.last_polled_at)
                    : "No successful poll recorded yet"}
                </p>
              </div>
            )}
          </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              loading={connectMutation.isPending}
              onClick={() => connectMutation.mutate()}
            >
              {gmailConnected ? "Reconnect Gmail" : "Connect Gmail"}
            </Button>

            {gmailConnected && (
              <Button
                type="button"
                variant="outline"
                loading={disconnectMutation.isPending}
                disabled={connectMutation.isPending}
                onClick={disconnectGmail}
              >
                Disconnect Gmail
              </Button>
            )}
          </div>
        </Card>
      )}

      {user?.role === "DeptHead" && (
        <Card className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-medium">Department Gmail connection</h2>
            <p className="text-sm text-muted">
              {departmentGmailQuery.data?.can_manage_mail
                ? "Connected. HopMail will move forwarded messages that Gmail puts in Spam into your Inbox."
                : departmentGmailQuery.data?.connected
                  ? "Reconnect Gmail to let HopMail move forwarded messages from Spam into your Inbox."
                  : "Connect the Gmail account configured for your department. HopMail will use it to open forwarded messages directly and move them out of Spam when needed."}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              loading={departmentConnectMutation.isPending}
              onClick={() => departmentConnectMutation.mutate()}
            >
              {departmentGmailQuery.data?.connected ? "Reconnect Gmail" : "Connect Department Gmail"}
            </Button>
            {departmentGmailQuery.data?.connected && (
              <Button
                type="button"
                variant="outline"
                loading={departmentDisconnectMutation.isPending}
                onClick={() => departmentDisconnectMutation.mutate()}
              >
                Disconnect Gmail
              </Button>
            )}
          </div>
        </Card>
      )}

      <Card className="space-y-4">
        <div>
          <h2 className="font-medium">Notifications</h2>
          <p className="text-sm text-muted">
            Choose which notification options are enabled for your account.
          </p>
        </div>

        {booleanPreferences.length > 0 && (
          <div className="space-y-3">
            {booleanPreferences.map(([key, value]) => (
              <label
                key={key}
                className="flex items-center justify-between gap-4"
              >
                <span className="text-sm">{readableLabel(key)}</span>
                <input
                  type="checkbox"
                  checked={value}
                  onChange={(event) =>
                    setPreferences((current) => ({
                      ...current,
                      [key]: event.target.checked,
                    }))
                  }
                />
              </label>
            ))}
          </div>
        )}

        {hasDigestPreference && (
          <div className="max-w-sm space-y-1">
            <Select
              label="Email digest frequency"
              value={preferences.digest}
              onChange={(event) =>
                setPreferences((current) => ({
                  ...current,
                  digest: event.target.value,
                }))
              }
            >
              <option value="Off">Off</option>
              <option value="Daily">Daily</option>
              <option value="Weekly">Weekly</option>
            </Select>
            <p className="text-xs text-muted">
              Choose how often to receive a summary of notifications by email.
            </p>
          </div>
        )}

        {booleanPreferences.length > 0 || hasDigestPreference ? (
          <Button
            type="button"
            loading={prefsMutation.isPending}
            onClick={() => prefsMutation.mutate(preferences)}
          >
            Save notifications
          </Button>
        ) : (
          <p className="text-sm text-muted">
            No notification preferences are available for this account.
          </p>
        )}
      </Card>

      <Card className="space-y-4">
        <div>
          <h2 className="font-medium">Change password</h2>
          <p className="text-sm text-muted">
            Use 8 to 32 characters, including a letter and a number.
          </p>
        </div>

        <form onSubmit={submitPassword} className="max-w-lg space-y-3">
          <Input
            label="Current password"
            type="password"
            autoComplete="current-password"
            value={oldPassword}
            onChange={(event) => setOldPassword(event.target.value)}
            required
          />

          <Input
            label="New password"
            type="password"
            autoComplete="new-password"
            minLength={8}
            maxLength={32}
            value={newPassword}
            onChange={(event) => setNewPassword(event.target.value)}
            required
          />

          <Button type="submit" loading={passwordMutation.isPending}>
            Change password
          </Button>
        </form>
      </Card>
    </div>
  );
}
