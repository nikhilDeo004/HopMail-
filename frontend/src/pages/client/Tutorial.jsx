import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { authApi } from "@/api/endpoints";
import { Brand } from "@/components/common/Logo";
import VideoPlayer from "@/components/common/VideoPlayer";
import { Button } from "@/components/ui/ui";
import { useAuth } from "@/context/AuthContext";
import { VIDEOS } from "@/lib/videos";


// First page a new Client Head sees: the setup walkthrough, then setup.
export default function Tutorial() {
  const navigate = useNavigate();
  const { refreshUser } = useAuth();

  const [progress, setProgress] = useState(0);
  const [ended, setEnded] = useState(false);
  const [broken, setBroken] = useState(false);
  const [busy, setBusy] = useState(false);

  const finish = async () => {
    setBusy(true);
    try {
      await authApi.tutorialSeen();
      await refreshUser();
      navigate("/client/setup");
    } finally {
      setBusy(false);
    }
  };

  const done = ended || broken || progress >= 0.9;

  return (
    <div className="mx-auto grid min-h-screen max-w-4xl place-items-center p-4">
      <div className="w-full space-y-4">
        <Brand className="justify-start" />
        <div>
          <h1 className="text-xl font-semibold">Welcome to HopMail</h1>
          <p className="mt-1 text-sm text-muted">
            Watch how to set up your company: mailbox, departments,
            classification and review. You can watch it again from the setup
            page at any time.
          </p>
        </div>

        <VideoPlayer
          video={VIDEOS.setup}
          onProgress={setProgress}
          onEnded={() => setEnded(true)}
          onError={() => setBroken(true)}
        />

        <div className="flex justify-end gap-2">
          {!done && (
            <Button variant="ghost" onClick={finish} loading={busy}>
              Skip for now
            </Button>
          )}
          {done && (
            <Button onClick={finish} loading={busy}>
              Start setup
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
