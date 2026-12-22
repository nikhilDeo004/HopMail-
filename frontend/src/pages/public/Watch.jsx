import { ArrowLeft, ArrowRight } from "lucide-react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";

import Logo, { Wordmark } from "@/components/common/Logo";
import ThemeToggle from "@/components/common/ThemeToggle";
import VideoPlayer from "@/components/common/VideoPlayer";
import { Empty } from "@/components/ui/ui";
import { useAuth } from "@/context/AuthContext";
import { VIDEOS, videoById } from "@/lib/videos";


// The HopMail film (the 2-minute ad) gets a sign-up prompt under the player.
const FILM = VIDEOS.adFull;


// A page just for one video: /watch/<id>. Every "Watch" button opens it.
export default function Watch() {
  const { videoId } = useParams();
  const { state } = useLocation();
  const navigate = useNavigate();
  const { user } = useAuth();

  const video = videoById(videoId);
  const isFilm = video === FILM;
  // Back returns to the page the video was opened from, or home.
  const backTo = state?.from || "/";

  return (
    <div className="min-h-screen bg-bg text-text">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-5 md:px-8">
        <button
          type="button"
          onClick={() => navigate(backTo)}
          className="inline-flex items-center gap-2 rounded-md px-2 py-1.5 text-sm text-muted transition hover:bg-surface hover:text-text"
        >
          <ArrowLeft className="h-4 w-4" />
          Back
        </button>

        <Link to="/" className="flex items-center gap-2.5 font-semibold tracking-tight">
          <Logo className="h-7 w-7" />
          <Wordmark />
        </Link>

        <ThemeToggle />
      </header>

      <main className="mx-auto max-w-6xl px-5 pb-16 md:px-8">
        {!video ? (
          <div className="mx-auto max-w-md pt-16">
            <Empty title="Video not found" text="This video link does not exist." />
          </div>
        ) : (
          <>
            <div className="mb-5 flex flex-col gap-4 pt-4 md:flex-row md:items-end md:justify-between">
              <div>
                <h1 className="text-2xl font-semibold tracking-tight md:text-3xl">
                  {video.title}
                </h1>
                <p className="mt-1 font-mono text-xs text-muted">{video.duration}</p>
              </div>
            </div>

            <VideoPlayer key={video.id} video={video} autoPlay className="shadow-2xl" />

            {isFilm && !user && (
              <div className="mt-8 flex flex-col items-center gap-3 text-center">
                <p className="text-sm text-muted">Ready to let your mail hop?</p>
                <Link
                  to="/signup"
                  className="rounded-md bg-brand px-5 py-3 text-sm font-medium text-brand-text transition hover:opacity-85"
                >
                  Get started <ArrowRight className="ml-2 inline h-4 w-4" />
                </Link>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
