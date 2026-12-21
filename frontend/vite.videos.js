// Serves the project's Videos folder at /videos/<file>.mp4.
// Development and preview: streamed straight from ../Videos (no copy), with
// HTTP range support so the player can seek. Production build: the .mp4
// files are copied into dist/videos.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const VIDEO_DIR = fileURLToPath(new URL("../Videos", import.meta.url));
const PREFIX = "/videos/";
const SAFE_NAME = /^[\w.-]+\.mp4$/i;

function sendVideo(req, res, next) {
  if (!req.url || !req.url.startsWith(PREFIX)) return next();

  const name = decodeURIComponent(req.url.slice(PREFIX.length).split("?")[0]);
  if (!SAFE_NAME.test(name)) return next();

  const file = path.join(VIDEO_DIR, name);
  let size;
  try {
    size = fs.statSync(file).size;
  } catch {
    res.statusCode = 404;
    return res.end(`Video not found: Videos/${name}`);
  }

  res.setHeader("Content-Type", "video/mp4");
  res.setHeader("Accept-Ranges", "bytes");
  res.setHeader("Cache-Control", "public, max-age=3600");

  let start = 0;
  let end = size - 1;
  const range = req.headers.range;

  if (range) {
    const match = /^bytes=(\d*)-(\d*)$/.exec(range);
    if (match && match[1]) {
      start = Number(match[1]);
      if (match[2]) end = Math.min(Number(match[2]), size - 1);
    } else if (match && match[2]) {
      start = Math.max(size - Number(match[2]), 0);
    }
    if (!match || start > end || start >= size) {
      res.statusCode = 416;
      res.setHeader("Content-Range", `bytes */${size}`);
      return res.end();
    }
    res.statusCode = 206;
    res.setHeader("Content-Range", `bytes ${start}-${end}/${size}`);
  }

  res.setHeader("Content-Length", end - start + 1);
  if (req.method === "HEAD") return res.end();

  const stream = fs.createReadStream(file, { start, end });
  stream.on("error", () => res.destroy());
  res.on("close", () => stream.destroy());
  stream.pipe(res);
}

export default function projectVideos() {
  let outDir;

  return {
    name: "hopmail-project-videos",
    configResolved(config) {
      outDir = path.resolve(config.root, config.build.outDir);
    },
    configureServer(server) {
      server.middlewares.use(sendVideo);
    },
    configurePreviewServer(server) {
      server.middlewares.use(sendVideo);
    },
    closeBundle() {
      if (!outDir || !fs.existsSync(VIDEO_DIR)) return;
      const target = path.join(outDir, "videos");
      fs.mkdirSync(target, { recursive: true });
      for (const name of fs.readdirSync(VIDEO_DIR)) {
        if (SAFE_NAME.test(name)) {
          fs.copyFileSync(path.join(VIDEO_DIR, name), path.join(target, name));
        }
      }
    },
  };
}
