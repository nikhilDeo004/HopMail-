import { useState } from "react";
import { Play, PlayCircle } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";

import { HopMark } from "@/components/common/Logo";
import { Button } from "@/components/ui/ui";
import { cn } from "@/lib/utils";
import { videoUrl, watchPath } from "@/lib/videos";


// A poster with a play button. The video is only loaded once it is clicked,
// so pages with videos stay fast.
export default function VideoPlayer({
  video,
  autoPlay = false,
  className,
  onProgress,
  onEnded,
  onError,
}) {
  const [started, setStarted] = useState(autoPlay);
  const [broken, setBroken] = useState(false);

  const frame = cn(
    "relative aspect-video w-full overflow-hidden rounded-xl border border-border bg-black",
    className,
  );

  if (broken) {
    return (
      <div className={cn(frame, "grid place-items-center bg-surface p-6 text-center")}>
        <div>
          <HopMark pose="droop" className="mx-auto mb-3 h-12 w-12 text-muted" fill="var(--surface)" />
          <p className="text-sm font-medium">This video is not available</p>
          <p className="mt-1 text-xs text-muted">
            Expected <span className="font-mono">Videos/{video.file}</span> in the project folder.
          </p>
        </div>
      </div>
    );
  }

  if (!started) {
    return (
      <button
        type="button"
        onClick={() => setStarted(true)}
        className={cn(frame, "group block text-left")}
        aria-label={`Play video: ${video.title} (${video.duration})`}
      >
        <img
          src={video.poster}
          alt=""
          className="h-full w-full object-cover opacity-90 transition group-hover:scale-[1.02] group-hover:opacity-100"
        />
        <span className="absolute inset-0 bg-gradient-to-t from-black/70 via-black/10 to-transparent" />
        <span className="absolute left-1/2 top-1/2 grid h-16 w-16 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-white text-black shadow-xl transition group-hover:scale-110">
          <Play className="ml-1 h-7 w-7 fill-current" />
        </span>
        <span className="absolute bottom-3 left-4 right-4 flex items-end justify-between gap-3 text-white">
          <span className="text-sm font-medium">{video.title}</span>
          <span className="rounded-full bg-black/60 px-2 py-0.5 font-mono text-[11px]">
            {video.duration}
          </span>
        </span>
      </button>
    );
  }

  return (
    <div className={frame}>
      <video
        src={videoUrl(video)}
        poster={video.poster}
        controls
        autoPlay
        playsInline
        preload="metadata"
        className="h-full w-full"
        onTimeUpdate={(event) => {
          const duration = event.currentTarget.duration || 1;
          onProgress?.(event.currentTarget.currentTime / duration);
        }}
        onEnded={() => onEnded?.()}
        onError={() => {
          setBroken(true);
          onError?.();
        }}
      />
    </div>
  );
}


// "Watch …" button: opens the video on its own page (/watch/<id>).
// Back on that page returns here.
export function WatchButton({ video, label, variant = "outline", className }) {
  const navigate = useNavigate();
  const { pathname, search } = useLocation();

  return (
    <Button
      type="button"
      variant={variant}
      className={className}
      onClick={() => navigate(watchPath(video), { state: { from: pathname + search } })}
    >
      <PlayCircle className="h-4 w-4" />
      {label || "Watch"}
      <span className="font-mono text-xs opacity-70">{video.duration}</span>
    </Button>
  );
}
