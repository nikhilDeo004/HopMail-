import { tourFor, videoById, videoUrl, VIDEOS, watchPath } from "@/lib/videos";


describe("video catalog", () => {
  it("lists each video file once, with a poster and a length", () => {
    const files = Object.values(VIDEOS).map((video) => video.file);
    expect(new Set(files).size).toBe(files.length);

    for (const video of Object.values(VIDEOS)) {
      expect(video.file).toMatch(/^[\w.-]+\.mp4$/);
      expect(video.poster).toMatch(/^\/video-posters\/.+\.jpg$/);
      expect(video.duration).toMatch(/^\d+:\d{2}$/);
    }
  });

  it("serves videos from /videos", () => {
    expect(videoUrl(VIDEOS.setup)).toBe("/videos/HopMail_Setup_Tutorial_DRAFT.mp4");
  });

  it("gives every video its own watch page", () => {
    const ids = Object.values(VIDEOS).map((video) => video.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(watchPath(VIDEOS.adFull)).toBe("/watch/film");
    expect(videoById("system-map")).toBe(VIDEOS.systemMap);
    expect(videoById("nope")).toBe(null);
  });

  it("picks the tour that matches the role", () => {
    expect(tourFor("ClientHead")).toBe(VIDEOS.clientHeadTour);
    expect(tourFor("DeptHead")).toBe(VIDEOS.deptHeadTour);
  });
});
