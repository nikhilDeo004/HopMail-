import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import toast from "react-hot-toast";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { errorMessage } from "@/api/client";
import { clientApi } from "@/api/endpoints";
import { Brand, HopMark } from "@/components/common/Logo";
import { WatchButton } from "@/components/common/VideoPlayer";
import { Button, Card } from "@/components/ui/ui";
import { homeFor, useAuth } from "@/context/AuthContext";
import { tourFor } from "@/lib/videos";


const STATUS_TEXT = {
  Pending: [
    "Waiting for approval",
    "Our team is checking your request. This page updates automatically.",
  ],
  Denied: [
    "Request denied",
    "Your request was not approved. You can correct your details and send it again.",
  ],
  Suspended: [
    "Access paused",
    "Your company's access is paused. Please contact HopMail support.",
  ],
};


export default function AccessStatus() {
  const { user, refreshUser, logout } = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();

  // A pending company must connect its Gmail inbox before it can be approved.
  const showMailbox =
    user.role === "ClientHead" && user.client_status === "Pending";

  const clientQuery = useQuery({
    queryKey: ["client-me"],
    queryFn: async () => (await clientApi.me()).data,
    enabled: showMailbox,
  });
  const refetchClient = clientQuery.refetch;

  useEffect(() => {
    const timer = setInterval(refreshUser, 15000);
    return () => clearInterval(timer);
  }, [refreshUser]);

  useEffect(() => {
    if (user.client_status === "Active") {
      navigate(homeFor(user), { replace: true });
    }
  }, [user, navigate]);

  // Google returns here with ?gmail=connected or ?gmail=error.
  useEffect(() => {
    const result = params.get("gmail");
    if (!result) return;

    if (result === "connected") {
      toast.success("Gmail connected");
      refetchClient();
    } else {
      toast.error(
        "Google connection did not complete. Check the OAuth setup and try again.",
      );
    }

    const next = new URLSearchParams(params);
    next.delete("gmail");
    setParams(next, { replace: true });
  }, [params, setParams, refetchClient]);

  const connectGmail = async () => {
    try {
      const { data } = await clientApi.googleStart();
      if (!data.authorization_url) {
        toast.error("The server did not return a Google authorization URL");
        return;
      }
      window.location.assign(data.authorization_url);
    } catch (error) {
      toast.error(errorMessage(error, "Could not start Google connection"));
    }
  };

  const [title, text] = STATUS_TEXT[user.client_status] || ["Status", ""];
  const mailConnected = clientQuery.data?.mail_connected === true;

  return (
    <div className="grid min-h-screen place-items-center p-4">
      <div className="w-full max-w-md space-y-3">
        <Card className="space-y-3 text-center">
          <Brand className="pb-1" />
          {/* Pending: sits still, one ear twitching while the Admin reviews.
              Denied or paused: ears drooped. */}
          <HopMark
            pose={user.client_status === "Pending" ? "twitch" : "droop"}
            className="mx-auto h-20 w-20"
            fill="var(--surface)"
          />
          <h1 className="text-xl font-semibold">{title}</h1>
          <p className="text-sm text-muted">{text}</p>

          {showMailbox && clientQuery.data && (
            <div className="space-y-2 rounded-md border border-border p-3 text-sm">
              {mailConnected ? (
                <p className="text-emerald-500">Company Gmail is connected.</p>
              ) : (
                <>
                  <p className="text-amber-500">
                    Connect your company Gmail inbox. The Admin can approve your
                    request only after it is connected.
                  </p>
                  <Button variant="outline" onClick={connectGmail}>
                    Connect Gmail
                  </Button>
                </>
              )}
            </div>
          )}

          <div className="flex justify-center gap-2">
            {user.client_status === "Denied" && user.role === "ClientHead" && (
              <Link to="/client/setup">
                <Button>Edit and send again</Button>
              </Link>
            )}

            <Button variant="outline" onClick={refreshUser}>
              Check again
            </Button>

            <Button
              variant="ghost"
              onClick={async () => {
                await logout();
                navigate("/");
              }}
            >
              Logout
            </Button>
          </div>
        </Card>

        {user.client_status === "Pending" && (
          <Card className="flex flex-col items-center gap-3 text-center">
            <p className="text-sm text-muted">
              While you wait, take a quick look at what your workspace will offer.
            </p>
            <WatchButton video={tourFor(user.role)} label="Watch the tour" />
          </Card>
        )}
      </div>
    </div>
  );
}
