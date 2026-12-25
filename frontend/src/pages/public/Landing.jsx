import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";

import { errorMessage } from "@/api/client";
import { publicApi } from "@/api/endpoints";
import ThemeToggle from "@/components/common/ThemeToggle";
import { Button, Input, Modal, Textarea } from "@/components/ui/ui";
import { emailValidationError } from "@/lib/emailValidation";
import { nameValidationError } from "@/lib/nameValidation";
import { VIDEOS, watchPath } from "@/lib/videos";

import "./landing.css";
import {
  FACTS_GLOBE,
  HERO_GLOBE,
  RING_GLYPHS_GREY,
  RING_GLYPHS_PINK,
  RING_RADII,
} from "./landingDeco";

// HopMail landing page, built from the Figma file "Demo":
// frames "HopMail — AgentMail style · HopMail colours" (dark) and "… · Light".
// At 1000px and wider the page is the 1440px Figma frame, element for element,
// scaled to the window. Below 1000px the same sections stack for phones.
// All styles live in landing.css under .hml so the app's global CSS can't change them.

const SETUP_VIDEO = watchPath(VIDEOS.setup);
const FILM_VIDEO = watchPath(VIDEOS.adFull); // the pink 2-minute ad (Videos/HopMail_Ad_v2.mp4)

// ---------------------------------------------------------------- shared svg

function SvgDefs() {
  return (
    <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
      <defs>
        <g id="hml-markS">
          <path d="M19.5 0H6.5C2.91015 0 0 2.91015 0 6.5V19.5C0 23.0899 2.91015 26 6.5 26H19.5C23.0899 26 26 23.0899 26 19.5V6.5C26 2.91015 23.0899 0 19.5 0Z" fill="#0A0A0A" />
          <path d="M8.12498 13.2031C6.90623 9.54688 7.31248 5.48438 9.74998 2.64062C12.1875 5.48438 12.5937 9.54688 12.1875 13.2031H8.12498Z" strokeWidth="1.21875" strokeLinecap="round" strokeLinejoin="round" stroke="white" />
          <path d="M9.99373 10.7656C9.74998 8.9375 9.74998 7.10938 9.99373 5.48438" strokeWidth=".609375" strokeLinecap="round" strokeLinejoin="round" stroke="#FF7A9A" />
          <path d="M13.8125 13.2031C13.4063 9.54688 13.8125 5.48438 16.25 2.64062C18.6875 5.48438 19.0938 9.54688 17.875 13.2031H13.8125Z" strokeWidth="1.21875" strokeLinecap="round" strokeLinejoin="round" stroke="white" />
          <path d="M16.0062 10.7656C16.25 8.9375 16.25 7.10938 16.0062 5.48438" strokeWidth=".609375" strokeLinecap="round" strokeLinejoin="round" stroke="#FF7A9A" />
          <path d="M6.09375 12.7969H19.9063C21.0281 12.7969 21.9375 13.7063 21.9375 14.8281V21.3281C21.9375 22.45 21.0281 23.3594 19.9063 23.3594H6.09375C4.97192 23.3594 4.0625 22.45 4.0625 21.3281V14.8281C4.0625 13.7063 4.97192 12.7969 6.09375 12.7969Z" fill="#0A0A0A" strokeWidth="1.21875" strokeLinecap="round" strokeLinejoin="round" stroke="white" />
          <path d="M5.07812 14.0156L13 19.2969L20.9219 14.0156" strokeWidth="1.21875" strokeLinecap="round" strokeLinejoin="round" stroke="white" />
        </g>
        <g id="hml-wordmark">
          <path d="M1.38171 24.7619V8.71619H4.27886V24.7619H1.38171ZM11.8783 24.7619V8.71619H14.7754V24.7619H11.8783ZM2.76343 15.2682H13.1931V17.5413H2.76343V15.2682ZM22.2548 24.9848C21.0513 24.9848 19.989 24.7322 19.0679 24.227C18.1616 23.7219 17.4559 23.0236 16.9508 22.1322C16.4456 21.2259 16.193 20.1933 16.193 19.0345C16.193 17.8756 16.4456 16.8579 16.9508 15.9813C17.4559 15.1048 18.1616 14.4213 19.0679 13.931C19.989 13.4259 21.0513 13.1733 22.2548 13.1733C23.473 13.1733 24.5353 13.4259 25.4416 13.931C26.3479 14.4213 27.0536 15.1048 27.5588 15.9813C28.0639 16.8579 28.3165 17.8756 28.3165 19.0345C28.3165 20.1933 28.0565 21.2259 27.5365 22.1322C27.0313 23.0236 26.3256 23.7219 25.4193 24.227C24.5131 24.7322 23.4582 24.9848 22.2548 24.9848ZM22.2548 22.7339C22.849 22.7339 23.3839 22.5853 23.8593 22.2882C24.3348 21.9762 24.7062 21.5453 24.9736 20.9956C25.241 20.431 25.3748 19.7699 25.3748 19.0122C25.3748 17.8979 25.0776 17.0213 24.4833 16.3825C23.9039 15.7436 23.161 15.4242 22.2548 15.4242C21.3485 15.4242 20.5982 15.7436 20.0039 16.3825C19.4096 17.0213 19.1125 17.8979 19.1125 19.0122C19.1125 19.7699 19.2462 20.431 19.5136 20.9956C19.7959 21.5453 20.1673 21.9762 20.6279 22.2882C21.1033 22.5853 21.6456 22.7339 22.2548 22.7339ZM36.3099 24.9848C35.2253 24.9848 34.3413 24.7322 33.6579 24.227C32.9893 23.707 32.5733 22.9939 32.4099 22.0876L32.6327 22.0653V29.3305H29.8247V13.3962H32.5659V15.959L32.343 15.9145C32.551 15.0676 33.0264 14.399 33.7693 13.9088C34.5122 13.4185 35.4184 13.1733 36.4882 13.1733C37.4984 13.1733 38.375 13.4185 39.1179 13.9088C39.8756 14.3842 40.4624 15.0602 40.8784 15.9368C41.2944 16.8133 41.5024 17.8459 41.5024 19.0345C41.5024 20.2379 41.287 21.2853 40.8562 22.1768C40.4253 23.0682 39.8236 23.759 39.051 24.2493C38.2784 24.7396 37.3647 24.9848 36.3099 24.9848ZM35.5967 22.667C36.503 22.667 37.2236 22.355 37.7584 21.731C38.2933 21.0922 38.5607 20.2008 38.5607 19.0568C38.5607 17.9128 38.2859 17.0288 37.7362 16.4048C37.2013 15.7808 36.4807 15.4688 35.5744 15.4688C34.683 15.4688 33.9624 15.7882 33.4127 16.427C32.863 17.051 32.5882 17.935 32.5882 19.079C32.5882 20.223 32.863 21.107 33.4127 21.731C33.9624 22.355 34.6904 22.667 35.5967 22.667Z" fill="currentColor" />
          <path d="M47.5429 24.7619C45.76 19.5619 46.6515 12.7276 49.3258 10.0533C51.1086 12.4305 52.8915 15.9962 53.7829 20.1562C54.6743 15.9962 56.4572 12.4305 58.24 10.0533C60.9143 12.7276 61.8058 19.5619 60.0229 24.7619" strokeWidth="2.82286" strokeLinejoin="round" stroke="currentColor" />
          <path d="M49.3258 17.4819C49.0286 15.9962 49.0286 14.659 49.3258 13.4705" strokeWidth=".742857" strokeLinecap="round" stroke="#FF7A9A" />
          <path d="M58.24 17.4819C58.5371 15.9962 58.5371 14.659 58.24 13.4705" strokeWidth=".742857" strokeLinecap="round" stroke="#FF7A9A" />
          <path d="M72.8124 24.7619C72.7381 24.4648 72.6786 24.1379 72.6341 23.7813C72.6044 23.4248 72.5895 22.9939 72.5895 22.4888H72.5004V17.0956C72.5004 16.5013 72.3295 16.0556 71.9878 15.7585C71.6609 15.4465 71.1558 15.2905 70.4724 15.2905C69.8038 15.2905 69.2689 15.4168 68.8678 15.6693C68.4815 15.907 68.2438 16.2562 68.1546 16.7168H65.4581C65.5769 15.6619 66.0821 14.8076 66.9735 14.1539C67.8649 13.5002 69.0609 13.1733 70.5615 13.1733C72.1215 13.1733 73.3026 13.5299 74.1049 14.243C74.9072 14.9413 75.3084 15.9739 75.3084 17.3408V22.4888C75.3084 22.8453 75.3306 23.2093 75.3752 23.5808C75.4346 23.9522 75.5164 24.3459 75.6204 24.7619H72.8124ZM68.8678 24.9848C67.7238 24.9848 66.8101 24.7025 66.1266 24.1379C65.4581 23.5585 65.1238 22.7859 65.1238 21.8202C65.1238 20.7802 65.5026 19.9556 66.2604 19.3465C67.0181 18.7373 68.0878 18.3288 69.4695 18.1208L73.0129 17.5859V19.3688L69.9375 19.8368C69.2689 19.9408 68.7638 20.1265 68.4221 20.3939C68.0952 20.6613 67.9318 21.0328 67.9318 21.5082C67.9318 21.939 68.0878 22.2733 68.3998 22.511C68.7118 22.7339 69.1426 22.8453 69.6924 22.8453C70.4946 22.8453 71.1632 22.6448 71.6981 22.2436C72.2329 21.8425 72.5004 21.3522 72.5004 20.7728L72.8124 22.4888C72.5152 23.3059 72.0249 23.9299 71.3415 24.3608C70.6729 24.7768 69.8484 24.9848 68.8678 24.9848ZM77.2905 24.7619V13.3962H80.0985V24.7619H77.2905ZM77.1568 11.5242V8.42648H80.21V11.5242H77.1568ZM82.5225 24.7619V8.71619H85.3305V24.7619H82.5225Z" fill="currentColor" />
        </g>
        <g id="hml-markL">
          <path d="M57.6 0H19.2C8.59613 0 0 8.59613 0 19.2V57.6C0 68.2039 8.59613 76.8 19.2 76.8H57.6C68.2039 76.8 76.8 68.2039 76.8 57.6V19.2C76.8 8.59613 68.2039 0 57.6 0Z" style={{ fill: "var(--mk-bg)" }} />
          <path d="M24 39C20.4 28.2 21.6 16.2 28.8 7.80005C36 16.2 37.2 28.2 36 39H24Z" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" style={{ stroke: "var(--mk-fg)" }} />
          <path d="M29.52 31.8C28.8 26.4 28.8 21 29.52 16.2" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" stroke="#FF7A9A" />
          <path d="M40.7999 39C39.5999 28.2 40.7999 16.2 47.9999 7.80005C55.1999 16.2 56.3999 28.2 52.7999 39H40.7999Z" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" style={{ stroke: "var(--mk-fg)" }} />
          <path d="M47.28 31.8C48 26.4 48 21 47.28 16.2" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" stroke="#FF7A9A" />
          <path d="M18 37.8H58.8C62.1138 37.8 64.8 40.4863 64.8 43.8V63C64.8 66.3138 62.1138 69 58.8 69H18C14.6863 69 12 66.3138 12 63V43.8C12 40.4863 14.6863 37.8 18 37.8Z" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" style={{ fill: "var(--mk-bg)", stroke: "var(--mk-fg)" }} />
          <path d="M15 41.3999L38.4 56.9999L61.8 41.3999" strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" style={{ stroke: "var(--mk-fg)" }} />
        </g>
      </defs>
    </svg>
  );
}

const Wordmark = ({ width, height }) => (
  <svg width={width} height={height} viewBox="0 0 88 34.7" fill="none" style={{ color: "light-dark(#0a0a0a,#f5f5f7)" }} aria-hidden="true">
    <use href="#hml-wordmark" />
  </svg>
);

// ---------------------------------------------------------------- hooks

// Scales the 1440px frame to the window between 1000px and 1440px wide.
function useFrameZoom() {
  const [zoom, setZoom] = useState(1);
  const [narrow, setNarrow] = useState(false);
  useEffect(() => {
    const fit = () => {
      const w = window.innerWidth;
      setZoom(w >= 1000 && w < 1440 ? w / 1440 : 1);
      setNarrow(w < 1000 ? Math.min(1, (w - 32) / 480) : false);
    };
    fit();
    window.addEventListener("resize", fit);
    return () => window.removeEventListener("resize", fit);
  }, []);
  return { zoom, narrow };
}

// Adds .on once the element scrolls into view (plays once).
function useReveal() {
  const ref = useRef(null);
  const [on, setOn] = useState(false);
  useEffect(() => {
    const node = ref.current;
    if (!node) return undefined;
    if (typeof IntersectionObserver === "undefined" || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      setOn(true);
      return undefined;
    }
    const io = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setOn(true);
        io.disconnect();
      }
    }, { threshold: 0.2 });
    io.observe(node);
    return () => io.disconnect();
  }, []);
  return [ref, on];
}

// ---------------------------------------------------------------- hero

const NODES = [
  [150, 760, "sales@acme.com"],
  [290, 640, "billing@acme.com"],
  [1080, 650, "support@acme.com"],
  [1210, 780, "hr@acme.com"],
  [970, 860, "legal@acme.com"],
  [380, 880, "general@acme.com"],
];

function Hero({ artZoom }) {
  return (
    <header className="hero" id="top">
      <div className="stage" style={{ height: 940 }}>
        <div className="a globe" aria-hidden="true">
          <svg width="1440" height="940" viewBox="0 0 1440 940">
            <path d={HERO_GLOBE} transform="translate(-38.3 500)" fill="none" style={{ stroke: "light-dark(#dedee2,#2e2c2b)" }} strokeWidth="2" strokeLinejoin="round" />
          </svg>
        </div>
        <div className="a fade" aria-hidden="true" />

        <nav className="a nav" aria-label="Main">
          <Link className="logo" to="/" aria-label="HopMail home">
            <svg width="26" height="26" viewBox="0 0 26 26" fill="none" aria-hidden="true"><use href="#hml-markS" /></svg>
            <Wordmark width={87.905} height={34.667} />
          </Link>
          <div className="links i">
            <a href="#product">PRODUCT</a>
            <a href="#how">HOW IT WORKS</a>
            <a href="#security">SECURITY</a>
            <a href="#facts">USE CASES</a>
            <a href="#about">ABOUT</a>
          </div>
          <div className="navr">
            <Link className="btn s film" to={FILM_VIDEO} aria-label={`Watch the hop: ${VIDEOS.adFull.title}, ${VIDEOS.adFull.duration}`}>
              <span className="pl" aria-hidden="true"><svg width="8" height="9" viewBox="0 0 8 9"><path d="M0 0.8C0 0.2 0.6-0.1 1.1 0.2L7.4 3.9C7.9 4.2 7.9 4.8 7.4 5.1L1.1 8.8C0.6 9.1 0 8.8 0 8.2Z" fill="currentColor" /></svg></span>
              <span className="tx">Watch the hop</span>
              <span className="du">{VIDEOS.adFull.duration}</span>
            </Link>
            <Link className="btn s g" to="/signin">Sign in</Link>
            <Link className="btn s p" to="/signup">{"Request access  →"}</Link>
          </div>
        </nav>
        <div className="a rule" />

        <h1 className="a h1 hin">Email routing<br />for busy inboxes</h1>
        <p className="a tag i hin" style={{ "--d": ".35s", "--r": "16px" }}>It’s not more AI in your inbox.<br />It’s a mailroom that never clocks out.</p>
        <a className="a btn p cta hin" style={{ "--d": ".5s", "--r": "16px" }} href="#how">{"Learn how it works  →"}</a>

        {NODES.map(([x, y, label]) => (
          <span key={label}>
            <i className="a node" style={{ left: x, top: y }} />
            <span className="a nl i" style={{ left: x + 14, top: y - 4 }}>{label}</span>
          </span>
        ))}

        <div className="art" role="img" aria-label="An email arrives in general@acme.com and leaves routed to billing, sales and support" style={artZoom ? { "--z": artZoom } : undefined}>
          <div className="in">
            <div className="a sheet" style={{ top: 836, background: "#e5e5e5", animationDelay: "2.1s" }}><span>{"SUPPORT  ✓"}</span></div>
            <div className="a sheet" style={{ top: 812, background: "light-dark(#f4f4f5,#fff)", animationDelay: "1.85s" }}><span>{"SALES  ✓"}</span></div>
            <div className="a sheet" style={{ top: 788, background: "#fafafa", animationDelay: "1.6s" }}><span>{"BILLING  ✓"}</span></div>
            <svg className="a ears" width="300" height="200" viewBox="0 0 300 200" fill="none" aria-hidden="true">
              <path d="M48 200C30 130 34 52 78 10C120 54 124 132 110 200H48Z" style={{ fill: "var(--brand)" }} />
              <path d="M78 168C70 126 70 82 78 46C86 82 88 126 82 168H78Z" fill="#FF7A9A" />
              <path d="M192 200C178 130 184 54 226 14C268 56 272 132 256 200H192Z" style={{ fill: "var(--brand)" }} />
              <path d="M226 168C232 126 234 84 228 50C220 84 218 126 222 168H226Z" fill="#FF7A9A" />
            </svg>
            <div className="a pocket" />
            <div className="a inc">
              <div className="r1 i">
                <span style={{ letterSpacing: ".22px" }}>INCOMING · general@acme.com</span>
                <span><i className="live" style={{ width: 6, height: 6, borderRadius: 3 }} />live</span>
              </div>
              <p className="s">Invoice #INV-2291 for October</p>
              <div className="r2">
                <b className="m" style={{ fontWeight: 500, fontSize: 12 }}>→ billing@acme.com</b>
                <span className="m i" style={{ fontSize: 11, "--o": "45%" }}>phrase “invoice” · 1.00</span>
              </div>
            </div>
            <div className="a env">
              <svg className="a" style={{ left: 0, top: 0 }} width="480" height="330" viewBox="0 0 480 330" fill="none" aria-hidden="true">
                <path d="M14 16L240 168L466 16" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" style={{ stroke: "light-dark(#262626,#e5e5e5)" }} />
              </svg>
              <span>HOPMAIL · ROUTED</span>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
}

// ---------------------------------------------------------------- built for

const BUILT_FOR = [
  ["Gmail", "M2.5 5.83333L10 10.8333L17.5 5.83333M2.5 5H17.5V15H2.5V5Z"],
  ["Google Workspace", "M2.5 10.8333L10 15L17.5 10.8333M10 2.5L17.5 6.66667L10 10.8333L2.5 6.66667L10 2.5Z"],
  ["Llama 3.1", "M6.66667 10H13.3333M10 6.66667V13.3333M10 2.5C9.01509 2.5 8.03982 2.69399 7.12987 3.0709C6.21993 3.44781 5.39314 4.00026 4.6967 4.6967C4.00026 5.39314 3.44781 6.21993 3.0709 7.12987C2.69399 8.03982 2.5 9.01509 2.5 10C2.5 10.9849 2.69399 11.9602 3.0709 12.8701C3.44781 13.7801 4.00026 14.6069 4.6967 15.3033C5.39314 15.9997 6.21993 16.5522 7.12987 16.9291C8.03982 17.306 9.01509 17.5 10 17.5C11.9891 17.5 13.8968 16.7098 15.3033 15.3033C16.7098 13.8968 17.5 11.9891 17.5 10C17.5 8.01088 16.7098 6.10322 15.3033 4.6967C13.8968 3.29018 11.9891 2.5 10 2.5Z"],
  ["Encrypted at rest", "M5.83341 9.16667V6.66667C5.83341 5.5616 6.2724 4.50179 7.0538 3.72039C7.8352 2.93899 8.89501 2.5 10.0001 2.5C11.1051 2.5 12.165 2.93899 12.9464 3.72039C13.7278 4.50179 14.1667 5.5616 14.1667 6.66667V9.16667M4.16675 9.16667H15.8334V17.5H4.16675V9.16667Z"],
  ["Role-based access", "M7.49992 9.16665C7.51092 9.93651 7.82588 10.6708 8.37611 11.2094C8.92634 11.7479 9.6672 12.0471 10.4371 12.0416C11.207 12.0361 11.9436 11.7264 12.486 11.18C13.0285 10.6336 13.333 9.89492 13.333 9.12498C13.333 8.35504 13.0285 7.61633 12.486 7.06996C11.9436 6.52359 11.207 6.21389 10.4371 6.20839C9.6672 6.20289 8.92634 6.50204 8.37611 7.04061C7.82588 7.57917 7.51092 8.31345 7.49992 9.08331M2.08325 16.6666C2.74992 13.75 4.83325 12.0833 7.49992 12.0833C10.1666 12.0833 12.2499 13.75 12.9166 16.6666"],
  ["Never forwards twice", "M3.33325 10C3.34985 11.5414 3.90007 13.0294 4.89026 14.2107C5.88045 15.3921 7.24943 16.1938 8.76419 16.4794C10.2789 16.7651 11.8459 16.517 13.1983 15.7773C14.5507 15.0377 15.6051 13.8523 16.1819 12.4228C16.7587 10.9934 16.8223 9.40819 16.3619 7.93709C15.9015 6.466 14.9456 5.19989 13.6568 4.35427C12.368 3.50864 10.826 3.13575 9.29321 3.29907C7.76043 3.46238 6.3316 4.15181 5.24992 5.25001M3.33325 3.33334V6.66667H6.66659"],
];

function BuiltFor() {
  return (
    <section className="col built" aria-label="Built for teams on Gmail">
      <p className="l i">BUILT FOR TEAMS ON GMAIL</p>
      <ul>
        {BUILT_FOR.map(([label, d]) => (
          <li className="i" key={label}>
            <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeOpacity=".8" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={d} /></svg>
            {label}
          </li>
        ))}
      </ul>
    </section>
  );
}

// ---------------------------------------------------------------- product

const PRODUCT = [
  { t: "Route by department", p: "Your routing phrases first; otherwise two models must agree before a mail moves.", m: [["Rohit Sharma", "09:40", "Refund still not processed?!", "→ billing  ·  negative  ·  alert sent"], ["Kabir Das", "09:42", "Demo request for 40 seats", "→ sales  ·  two models agree"], ["noreply@vendor.io", "09:44", "Contract renewal terms", "→ review  ·  models disagree"]] },
  { t: "Read mood and urgency", p: "Every mail gets a sentiment and an urgency, so an upset customer never sits unread.", m: [["Rohit Sharma", "09:40", "Refund still not processed?!", "negative  ·  high urgency"], ["Meera Iyer", "09:41", "App crashes on login", "negative  ·  high urgency"], ["Kabir Das", "09:42", "Demo request for 40 seats", "positive  ·  normal"]] },
  { t: "Alert the right people", p: "Upset customers trigger an alert to the client head and the department head, in the app and by e-mail.", m: [["Rohit Sharma", "09:40", "Refund still not processed?!", "alert → client head · billing head"], ["Meera Iyer", "09:41", "App crashes on login", "alert → client head · support head"], ["alert e-mail", "09:41", "Delivery to billing head", "try 2 of 5  ·  delivered ✓"]] },
  { t: "Ask when unsure", p: "Split votes and multi-matches wait in General for a person instead of guessing.", m: [["noreply@vendor.io", "09:44", "Contract renewal terms", "models disagree  →  General"], ["Anil Rao", "09:47", "Partnership + open invoice", "2 phrases match  →  General"], ["General queue", "09:48", "2 mails waiting", "for a person to decide"]] },
  { t: "Learn from corrections", p: "When a person picks the right team, that choice becomes an example for next time.", m: [["noreply@vendor.io", "09:44", "Contract renewal terms", "person picked → legal"], ["training set", "09:44", "New example saved", "“contract renewal” · legal"], ["Anil Rao", "09:47", "Partnership + open invoice", "person picked → sales"]] },
  { t: "Never forward twice", p: "Sent is checked before every forward, and each one carries a fixed Message-ID.", m: [["Kabir Das", "09:42", "Demo request for 40 seats", "not in Sent  →  forwarded ✓"], ["Kabir Das", "09:42", "Demo request for 40 seats", "already in Sent  →  skipped"], ["forward", "09:42", "Message-ID fixed", "<hm-2291@acme.com>"]] },
];
const CARD_POS = [[39, 69], [69, 169], [99, 269]];

function Product() {
  const [active, setActive] = useState(0);
  const [shown, setShown] = useState(0);
  const [swapping, setSwapping] = useState(false);

  function open(index) {
    if (index === active) return;
    setActive(index);
    setSwapping(true);
    window.setTimeout(() => {
      setShown(index);
      requestAnimationFrame(() => setSwapping(false));
    }, 160);
  }

  return (
    <section className="col prod" id="product">
      <div className="lc">
        <p className="lab i">PRODUCT</p>
        <ul className="acc">
          {PRODUCT.map((item, index) => (
            <li key={item.t} className={index === active ? "on" : undefined}>
              <button type="button" aria-expanded={index === active} onClick={() => open(index)}>
                <span className="n i">{String(index + 1).padStart(2, "0")}</span>
                <span className="t i">{item.t}</span>
              </button>
              <div className="bd">
                <p className="i">{item.p}</p>
                <a className="btn p" href="#how">{"See how it works  →"}</a>
              </div>
            </li>
          ))}
        </ul>
      </div>
      <div className="rc">
        <h2 className="h2">A shared inbox with HopMail<br /><span className="d">routes itself.</span></h2>
        <div className={`pv${swapping ? " sw" : ""}`}>
          <div className="a pn" />
          {PRODUCT[shown].m.map((card, index) => (
            <div key={index} className="a mc" style={{ left: CARD_POS[index][0], top: CARD_POS[index][1] }}>
              <div className="r"><b className="i">{card[0]}</b><span className="i">{card[1]}</span></div>
              <p className="s">{card[2]}</p>
              <p className="x">{card[3]}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- features

const FEATURES = [
  { k: "SMART\nROUTING", t: "Smart Routing", g: [["ROUTING PHRASES", "Your words first. One department matches, the mail goes straight there."], ["TWO-MODEL VOTE", "No phrase? A local classifier and Llama 3.1 must agree above 0.70."], ["REVIEW QUEUE", "Split votes and multi-matches wait in General for a person."], ["SAFE FORWARDING", "Sent is checked first, with a fixed Message-ID. Nothing lands twice."]], b: ["general@acme.com", "invoice → billing\ndemo → sales\ncrash → support"], c: ["billing@acme.com", ["Invoice #INV-2291", "Refund still not processed?!", "Payment received — Oct"]] },
  { k: "ALERTS", t: "Alerts", g: [["MOOD", "Every mail is read for sentiment: positive, neutral or negative."], ["URGENCY", "High-urgency mail is flagged so it does not wait behind the rest."], ["WHO HEARS", "An upset customer alerts the client head and the department head."], ["DELIVERY", "In the app and by e-mail, with up to 5 tries per alert e-mail."]], b: ["Refund still not processed?!", "negative · high\n→ client head\n→ billing head"], c: ["alerts · 09:40", ["in-app  ✓  client head", "in-app  ✓  billing head", "e-mail  ✓  try 2 of 5"]] },
  { k: "REVIEW\nQUEUE", t: "Review Queue", g: [["SPLIT VOTES", "When the two models disagree, the mail stays in General."], ["MULTI-MATCHES", "Phrases for two departments? A person decides."], ["YOUR TEAM DECIDES", "Client heads and team heads pick the right department."], ["LEARNS", "Each correction is saved as an example for next time."]], b: ["General · waiting", "Contract renewal terms\nPartnership + invoice"], c: ["picked by a person", ["Contract renewal → legal", "Partnership → sales", "Saved as examples ✓"]] },
];

function Features() {
  const [active, setActive] = useState(0);
  const tabs = useRef([]);
  const f = FEATURES[active];

  function onKey(event) {
    const step = ["ArrowDown", "ArrowRight"].includes(event.key) ? 1 : ["ArrowUp", "ArrowLeft"].includes(event.key) ? -1 : 0;
    if (!step) return;
    event.preventDefault();
    const next = (active + step + FEATURES.length) % FEATURES.length;
    setActive(next);
    tabs.current[next]?.focus();
  }

  return (
    <section className="col feat" id="how">
      <div className="fh">
        <h2>Features</h2>
        <p className="i">Route mail by department, read the mood, alert the right people and learn from every correction.</p>
      </div>
      <div className="fr">
        <div className="tabs" role="tablist" aria-label="Features" onKeyDown={onKey}>
          {FEATURES.map((item, index) => (
            <button
              key={item.t}
              ref={(node) => { tabs.current[index] = node; }}
              type="button"
              className="tab"
              role="tab"
              id={`hml-ft${index}`}
              aria-selected={index === active}
              aria-controls="hml-fcard"
              tabIndex={index === active ? 0 : -1}
              onClick={() => setActive(index)}
            >
              <b>{item.k}</b>
              <i>{String(index + 1).padStart(2, "0")}</i>
            </button>
          ))}
        </div>
        <div className="fc" role="tabpanel" id="hml-fcard" aria-labelledby={`hml-ft${active}`}>
          <h3>{f.t}</h3>
          <div className="fg">
            {f.g.map(([title, text]) => (
              <div key={title}><h4>{title}</h4><p className="i">{text}</p></div>
            ))}
          </div>
          <div className="fv">
            <div className="a blk"><small>{f.b[0]}</small><p>{f.b[1]}</p><span className="dt" /></div>
            <div className="a crd"><b>{f.c[0]}</b>{f.c[1].map((row) => <span key={row}>{row}</span>)}</div>
          </div>
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- facts

const FACTS = [
  { left: 120, top: 400, alt: false, n: "15 s", t: "between inbox checks — adjustable by your admin", d: "M11 6.41667V11L13.75 12.8333M11 2.75C9.91659 2.75 8.8438 2.96339 7.84286 3.37799C6.84193 3.7926 5.93245 4.40029 5.16637 5.16637C4.40029 5.93245 3.7926 6.84193 3.37799 7.84286C2.96339 8.8438 2.75 9.91659 2.75 11C2.75 12.0834 2.96339 13.1562 3.37799 14.1571C3.7926 15.1581 4.40029 16.0675 5.16637 16.8336C5.93245 17.5997 6.84193 18.2074 7.84286 18.622C8.8438 19.0366 9.91659 19.25 11 19.25C13.188 19.25 15.2865 18.3808 16.8336 16.8336C18.3808 15.2865 19.25 13.188 19.25 11C19.25 8.81196 18.3808 6.71354 16.8336 5.16637C15.2865 3.61919 13.188 2.75 11 2.75Z" },
  { left: 420, top: 320, alt: true, n: "0.70", t: "confidence both models need before acting alone", d: "M3.66675 16.5001C3.66675 14.5552 4.43937 12.6899 5.81463 11.3146C7.1899 9.93936 9.05516 9.16675 11.0001 9.16675C12.945 9.16675 14.8103 9.93936 16.1855 11.3146C17.5608 12.6899 18.3334 14.5552 18.3334 16.5001M11.0001 16.5001L14.6667 11.0001" },
  { left: 720, top: 240, alt: false, n: "18 MB", t: "of attachments travel with every forward", d: "M10.9999 2.75V13.75M15.5833 9.16667L10.9999 13.75L6.41659 9.16667M4.58325 19.25H17.4166" },
  { left: 1020, top: 320, alt: true, n: "5×", t: "delivery tries for every alert e-mail", d: "M9.16667 19.2499H12.8333M5.5 14.6666V10.0833C5.5 8.62456 6.07946 7.22561 7.11091 6.19416C8.14236 5.16271 9.54131 4.58325 11 4.58325C12.4587 4.58325 13.8576 5.16271 14.8891 6.19416C15.9205 7.22561 16.5 8.62456 16.5 10.0833V14.6666L17.875 16.4999H4.125L5.5 14.6666Z" },
];

function FactCard({ fact, index }) {
  const [ref, on] = useReveal();
  return (
    <div ref={ref} className={`a fact rv${fact.alt ? " alt" : ""}${on ? " on" : ""}`} style={{ left: fact.left, top: fact.top, transitionDelay: `${index * 0.18}s` }}>
      <div className="a ib">
        <svg width="22" height="22" viewBox="0 0 22 22" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={fact.d} /></svg>
      </div>
      <strong>{fact.n}</strong>
      <p className="i">{fact.t}</p>
    </div>
  );
}

function Facts() {
  return (
    <section className="facts" id="facts">
      <div className="stage" style={{ height: 760 }}>
        <svg className="a fgl" width="1440" height="760" viewBox="0 0 1440 760" aria-hidden="true">
          <path d={FACTS_GLOBE} transform="translate(-177.2 -12.3)" fill="none" style={{ stroke: "light-dark(#d4d4d8,#3a3a3a)" }} strokeWidth="1.2" />
        </svg>
        <h2 className="a h2">Built for the inbox<br /><span className="d">every company already has.</span></h2>
        {FACTS.map((fact, index) => <FactCard key={fact.n} fact={fact} index={index} />)}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- banner

function Banner() {
  return (
    <section className="stage ban" id="about">
      <div className="bn">
        <div className="st">
          <b>WHY HOPMAIL</b>
          <Link to="/why-hopmail">{"Read the guide  →"}</Link>
        </div>
        <p>Your general inbox gets every email. HopMail makes sure each one reaches the team that can answer it — and tells the right people when a customer is upset.</p>
        <svg width="76.8" height="76.8" viewBox="0 0 76.8 76.8" fill="none" aria-hidden="true"><use href="#hml-markL" /></svg>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- routing log

const LOG = {
  "Routing log": [["09:42:01", "poll   ", "3 new emails in INBOX"], ["09:42:01", "phrase ", "“invoice” → billing@acme.com"], ["09:42:02", "vote   ", "classifier 0.84 · llama3.1 0.79 → sales@acme.com"], ["09:42:02", "mood   ", "negative · high → alert sent to client head + support head"], ["09:42:03", "forward", "support@acme.com {ok}  (Sent checked first)"], ["09:42:03", "review ", "models disagree → General · waiting for a person"], ["09:42:16", "poll   ", "0 new emails"]],
  Phrases: [["", "phrase ", "“invoice”        → billing@acme.com"], ["", "phrase ", "“refund”         → billing@acme.com"], ["", "phrase ", "“demo”           → sales@acme.com"], ["", "phrase ", "“pricing”        → sales@acme.com"], ["", "phrase ", "“crash”          → support@acme.com"], ["", "phrase ", "“leave request”  → hr@acme.com"], ["", "phrase ", "“contract”       → legal@acme.com"]],
  Alerts: [["09:42:02", "mood   ", "negative · high  “Refund still not processed?!”"], ["09:42:02", "in-app ", "client head {ok} · billing head {ok}"], ["09:42:03", "email  ", "client head   try 1 {ok}"], ["09:42:03", "email  ", "billing head  try 1 {no} → retry"], ["09:42:08", "email  ", "billing head  try 2 {ok}  (up to 5 tries)"]],
  Review: [["09:42:03", "review ", "“Contract renewal terms” · models disagree → General"], ["09:42:03", "       ", "classifier legal 0.81 · llama3.1 sales 0.74"], ["09:44:10", "review ", "“Partnership + invoice” · 2 phrases match → General"], ["09:51:22", "person ", "picked legal@acme.com → saved as example"], ["09:51:40", "person ", "picked sales@acme.com → saved as example"]],
};
const LOG_TABS = Object.keys(LOG);

function LogText({ text }) {
  return text.split(/(\{ok\}|\{no\})/).map((part, index) => {
    if (part === "{ok}") return <span key={index} className="ok">✓</span>;
    if (part === "{no}") return <span key={index} className="no">✗</span>;
    return part;
  });
}

function RoutingLog() {
  const [active, setActive] = useState(0);
  const [ref, on] = useReveal();
  const tabs = useRef([]);

  function onKey(event) {
    const step = event.key === "ArrowRight" ? 1 : event.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    const next = (active + step + LOG_TABS.length) % LOG_TABS.length;
    setActive(next);
    tabs.current[next]?.focus();
  }

  return (
    <section className="log">
      <div className="stage">
        <div className="l">
          <h2>Your inbox routes<br />itself in three steps.</h2>
          <div className="row">
            <Link className="btn p" to="/signup">{"Request access  →"}</Link>
            <Link className="btn g" to={SETUP_VIDEO}>Read the setup guide</Link>
          </div>
        </div>
        <div className="cp">
          <div className="a win">
            <i className="a dot" style={{ left: 18 }} />
            <i className="a dot" style={{ left: 36 }} />
            <i className="a dot" style={{ left: 54 }} />
            <div className="a code">
              <div className="lt" role="tablist" aria-label="Routing views" onKeyDown={onKey}>
                {LOG_TABS.map((name, index) => (
                  <button
                    key={name}
                    ref={(node) => { tabs.current[index] = node; }}
                    type="button"
                    role="tab"
                    id={`hml-lt${index}`}
                    aria-selected={index === active}
                    tabIndex={index === active ? 0 : -1}
                    onClick={() => setActive(index)}
                  >
                    {name}
                  </button>
                ))}
              </div>
              <div className="cmd">
                <b>$ watching general@acme.com</b>
                <span><i className="live" style={{ width: 7, height: 7, borderRadius: 4 }} />live · every 15 s</span>
              </div>
              <div ref={ref} className={`lines${on ? "" : " wait"}`} role="tabpanel" aria-labelledby={`hml-lt${active}`}>
                {LOG[LOG_TABS[active]].map(([time, verb, text], index) => (
                  <div key={`${active}-${index}`} style={{ transitionDelay: `${index * 0.32}s` }}>
                    {time ? <><span className="tm">{time}</span>{"  "}</> : null}
                    <span className="vb">{verb}</span>{"  "}<LogText text={text} />
                  </div>
                ))}
              </div>
              <i className="a sb" />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- security

function Security() {
  return (
    <section className="secu" id="security">
      <div className="stage" style={{ height: 710 }}>
        <svg className="a rings" width="1440" height="860" viewBox="0 0 1440 860" aria-hidden="true">
          {RING_RADII.map((r) => (
            <circle key={r} cx="1300" cy="410" r={r} fill="none" style={{ stroke: "light-dark(#e4e4e7,#303030)" }} strokeWidth="1.1" />
          ))}
          <path d={RING_GLYPHS_GREY} fill="none" style={{ stroke: "light-dark(#a1a1aa,#969696)" }} strokeWidth="1.25" strokeLinecap="round" strokeLinejoin="round" />
          <path d={RING_GLYPHS_PINK} fill="none" stroke="#FF7A9A" strokeWidth="1.25" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <p className="a lab i">SECURITY AND CONTROL</p>
        <h2 className="a h2">Autonomy needs boundaries.</h2>
        <div className="a sc">
          <div><h3>Security</h3><p className="i">Gmail tokens encrypted at rest, passwords hashed with bcrypt, rate-limited sign-in.</p></div>
          <div><h3>Permissions</h3><p className="i">Admins approve companies. Client heads see everything; team heads only their own department.</p></div>
          <div><h3>Review</h3><p className="i">Unsure mail waits for a person. Every correction becomes an example for next time.</p></div>
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- get started

function GetStarted() {
  return (
    <section className="stage gs" id="start">
      <div className="gp">
        <div className="a setup">
          <div className="h"><b>setup</b><span>3 steps</span></div>
          <div className="b">
            <div><em>connect</em>{"    general@yourco.com"}</div>
            <div><em>add teams</em>{"  billing · sales · support · hr"}</div>
            <div><em>threshold</em>{"  0.70"}</div>
            <div><em>invite</em>{"     team heads"}</div>
          </div>
        </div>
        <h2 className="a">Get started in<br />minutes</h2>
        <p className="a">Connect your shared inbox and start<br />routing with HopMail.</p>
        <div className="a row">
          <Link className="btn b1" to="/signup">{"Request access  →"}</Link>
          <Link className="btn b2" to="/signin">Sign in</Link>
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- footer

function FooterLink({ to, onContact, children }) {
  if (to === "contact") return <button type="button" onClick={onContact}>{children}</button>;
  if (to.startsWith("#")) return <a href={to}>{children}</a>;
  return <Link to={to}>{children}</Link>;
}

function Newsletter() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    const validationError = emailValidationError(email, { maxLength: 250 });
    if (validationError) {
      setError(validationError);
      toast.error(validationError);
      return;
    }
    setError("");
    setBusy(true);
    try {
      await publicApi.contact({
        name: "Newsletter signup",
        email: email.trim().toLowerCase(),
        message: "Please add me to the HopMail newsletter.",
        kind: "newsletter",
      });
      toast.success("Thanks! You're on the list.");
      setEmail("");
    } catch (err) {
      toast.error(errorMessage(err, "Could not subscribe right now"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="nls">
      <label className="i" htmlFor="hml-email">Subscribe to our newsletter</label>
      <form className={`nlf${error ? " err" : ""}`} onSubmit={submit} noValidate>
        <input
          id="hml-email"
          type="email"
          required
          maxLength={250}
          placeholder="Your email"
          autoComplete="email"
          value={email}
          aria-invalid={Boolean(error)}
          onChange={(event) => {
            const value = event.target.value;
            setEmail(value);
            setError(value ? emailValidationError(value, { maxLength: 250 }) : "");
          }}
        />
        <button type="submit" disabled={busy}>{busy ? "…" : "Subscribe"}</button>
      </form>
      {error && <p className="mt-2 text-xs text-red-500" role="alert">{error}</p>}
    </div>
  );
}

function Footer({ onContact }) {
  return (
    <footer className="col">
      <div className="top">
        <Link className="brand" to="/" aria-label="HopMail home">
          <svg width="52.8" height="52.8" viewBox="0 0 76.8 76.8" fill="none" aria-hidden="true"><use href="#hml-markL" /></svg>
          <Wordmark width={156.2} height={61.6} />
        </Link>
        <div className="cols">
          <div className="st">
            <p className="lab i">NAVIGATION</p>
            <div className="nav2">
              <div>
                <a href="#product">PRODUCT</a>
                <a href="#how">HOW IT WORKS</a>
                <a href="#facts">USE CASES</a>
              </div>
              <div>
                <a href="#security">SECURITY</a>
                <a href="#about">ABOUT</a>
                <button type="button" onClick={onContact}>CONTACT</button>
              </div>
            </div>
          </div>
          <div className="st">
            <p className="lab i">SOCIALS</p>
            <div className="soc" aria-hidden="true"><a href="#top" tabIndex={-1} /><a href="#top" tabIndex={-1} /><a href="#top" tabIndex={-1} /><a href="#top" tabIndex={-1} /></div>
            <a className="mail i" href="mailto:hello@hopmail.io">hello@hopmail.io</a>
          </div>
        </div>
      </div>
      <Newsletter />
      <div className="legal i">
        <span>© 2026 HOPMAIL. ALL RIGHTS RESERVED.</span>
        <div>
          <FooterLink to="/privacy" onContact={onContact}>PRIVACY POLICY</FooterLink>
          <FooterLink to="/terms" onContact={onContact}>TERMS OF SERVICE</FooterLink>
          <FooterLink to="#security" onContact={onContact}>SECURITY</FooterLink>
        </div>
      </div>
    </footer>
  );
}

// ---------------------------------------------------------------- contact dialog

function ContactDialog({ open, onClose }) {
  const [form, setForm] = useState({ name: "", email: "", message: "" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const update = (field) => (event) => {
    const value = event.target.value;
    setForm((current) => ({ ...current, [field]: value }));
    if (field === "email" || field === "name") {
      setErrors((current) => ({
        ...current,
        [field]: value
          ? field === "email"
            ? emailValidationError(value, { maxLength: 250 })
            : nameValidationError(value, { maxLength: 100 })
          : "",
      }));
    }
  };

  async function submit(event) {
    event.preventDefault();
    const next = {};
    const nameError = nameValidationError(form.name, { maxLength: 100 });
    if (nameError) next.name = nameError;
    const emailError = emailValidationError(form.email, { maxLength: 250 });
    if (emailError) next.email = emailError;
    if (form.message.trim().length < 5) next.message = "Please write a short message.";
    setErrors(next);
    if (Object.keys(next).length) return;

    setBusy(true);
    try {
      const { data } = await publicApi.contact({
        name: form.name.trim(),
        email: form.email.trim().toLowerCase(),
        message: form.message.trim(),
      });
      toast.success(data?.message || "Thank you. We will reply soon.");
      setForm({ name: "", email: "", message: "" });
      onClose();
    } catch (error) {
      toast.error(errorMessage(error, "Could not send your message"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="Talk to us">
      <form onSubmit={submit} className="space-y-3" noValidate>
        <Input label="Your name" required maxLength={100} value={form.name} onChange={update("name")} error={errors.name} autoComplete="name" />
        <Input
          label="Work e-mail"
          type="email"
          required
          maxLength={250}
          value={form.email}
          onChange={update("email")}
          error={errors.email}
          autoComplete="email"
        />
        <Textarea label="Message" value={form.message} onChange={update("message")} error={errors.message} />
        <div className="flex justify-end">
          <Button type="submit" loading={busy}>Send message</Button>
        </div>
      </form>
    </Modal>
  );
}

// ---------------------------------------------------------------- page

export default function Landing() {
  const { zoom, narrow } = useFrameZoom();
  const [contactOpen, setContactOpen] = useState(
    () => typeof window !== "undefined" && new URLSearchParams(window.location.search).has("contact"),
  );
  const openContact = () => setContactOpen(true);

  useEffect(() => {
    document.title = "HopMail — Email routing";
  }, []);

  return (
    <div className="hml-root">
      <div className="hml" style={zoom !== 1 ? { zoom } : undefined}>
        <SvgDefs />
        <Hero artZoom={narrow || undefined} />
        <main>
          <BuiltFor />
          <Product />
          <Features />
          <Facts />
          <Banner />
          <RoutingLog />
          <Security />
          <GetStarted />
        </main>
        <Footer onContact={openContact} />
      </div>
      <ThemeToggle className="hml-theme" />
      <ContactDialog open={contactOpen} onClose={() => setContactOpen(false)} />
    </div>
  );
}
