// Every HopMail video in one place. The .mp4 files live in the project's
// Videos folder and are served at /videos/<file> (see vite.videos.js).
// Posters are stills taken from each video (public/video-posters).

export const VIDEOS = {
  adFull: {
    id: "film",
    file: "HopMail_Ad_v2.mp4",
    poster: "/video-posters/ad-full.jpg",
    title: "HopMail in two minutes",
    duration: "2:00",
  },
  setup: {
    id: "setup",
    file: "HopMail_Setup_Tutorial_DRAFT.mp4",
    poster: "/video-posters/setup.jpg",
    title: "Set up your company in 4 steps",
    duration: "4:31",
  },
  clientHeadTour: {
    id: "client-head-tour",
    file: "HopMail_Client_Head_Tour.mp4",
    poster: "/video-posters/client-head-tour.jpg",
    title: "Client Head tour",
    duration: "3:06",
  },
  deptHeadTour: {
    id: "dept-head-tour",
    file: "HopMail_Department_Head_Tour.mp4",
    poster: "/video-posters/dept-head-tour.jpg",
    title: "Department Head tour",
    duration: "1:55",
  },
  systemMap: {
    id: "system-map",
    file: "HopMail_Code_Flow_1_System_Map.mp4",
    poster: "/video-posters/system-map.jpg",
    title: "How HopMail runs: the system map",
    duration: "2:33",
  },
};

// Each video has its own page: /watch/<id>.
export const watchPath = (video) => `/watch/${video.id}`;

export const videoById = (id) =>
  Object.values(VIDEOS).find((video) => video.id === id) || null;

export const videoUrl = (video) => `/videos/${encodeURIComponent(video.file)}`;

// The workspace tour that matches the signed-in user's role.
export const tourFor = (role) =>
  role === "DeptHead" ? VIDEOS.deptHeadTour : VIDEOS.clientHeadTour;
