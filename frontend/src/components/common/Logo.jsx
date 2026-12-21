import { cn } from "@/lib/utils";

// HopMail brand: an envelope with two upright rabbit ears, and a wordmark whose
// "M" is a pair of rabbit ears. Everything draws in currentColor so it follows
// the light/dark theme; the thin inner-ear line is the one accent colour.
export const EAR_ACCENT = "#FF7A9A";

// The mark, drawn on a 64×64 grid. Ears come first so the envelope covers their
// bases when shapes are filled. Each ear is its own group (hm-ear-l / hm-ear-r)
// so CSS can droop, twitch or pop it around its base. `fill` (a CSS colour)
// fills the ears and envelope, e.g. "var(--bg)"; by default they are outlines.
export function HopMailGlyph({ accent = true, fill }) {
  const fillStyle = fill ? { fill } : undefined;
  return (
    <g transform="translate(0 1.5)">
      <g className="hm-ear-l">
        <path className="hm-ear" style={fillStyle} d="M20 31 C17 22 18 12 24 5 C30 12 31 22 30 31 Z" />
        {accent && <path d="M24.6 25 C24 20.5 24 16 24.6 12" stroke={EAR_ACCENT} strokeWidth="1.4" />}
      </g>
      <g className="hm-ear-r">
        <path className="hm-ear" style={fillStyle} d="M34 31 C33 22 34 12 40 5 C46 12 47 22 44 31 Z" />
        {accent && <path d="M39.4 25 C40 20.5 40 16 39.4 12" stroke={EAR_ACCENT} strokeWidth="1.4" />}
      </g>
      <rect className="hm-body" style={fillStyle} x="10" y="30" width="44" height="26" rx="5" />
      <path d="M12.5 33 L32 46 L51.5 33" />
      <circle cx="32" cy="46" r="2.6" fill="currentColor" stroke="none" />
    </g>
  );
}

// The bare mark with a pose, for animated moments in the app:
//   idle   – ears up
//   droop  – ears flopped sideways (empty states)
//   perk   – ears spring up from drooped, once (something arrived)
//   pop    – ears pop out of the envelope, once (a connection succeeded)
//   twitch – one ear twitches every few seconds (waiting)
// `hop` makes the whole mark bounce. Re-mount with a new `key` to replay a
// one-off pose. All motion stops when the user prefers reduced motion.
export function HopMark({ pose = "idle", hop = false, className, title, fill = "var(--bg)" }) {
  return (
    <svg
      viewBox="0 -6 64 66"
      className={cn("hm-mark shrink-0 overflow-visible", `hm-${pose}`, hop && "hm-hop", className)}
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
      fill="none"
      stroke="currentColor"
      strokeWidth="3.2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <g className="hm-figure">
        <HopMailGlyph fill={fill} />
      </g>
    </svg>
  );
}

// Full logo: the mark on the brand square (follows light/dark theme).
// `bare`: only the mark, drawn in the current text colour (e.g. on the envelope seal).
export default function Logo({ className, bare = false, title }) {
  return (
    <svg
      viewBox={bare ? "7 4 50 56" : "0 0 64 64"}
      className={cn("shrink-0", className)}
      role={title ? "img" : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
      fill="none"
      stroke="currentColor"
      strokeWidth={bare ? 3.4 : 3}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {!bare && <rect width="64" height="64" rx="14" className="fill-brand" stroke="none" />}
      <g className={bare ? undefined : "text-brand-text"}>
        <HopMailGlyph accent={!bare} />
      </g>
    </svg>
  );
}

// The "M" of the wordmark: two upright rabbit ears with pointed tips and rounded
// sides. Sized in em so it matches the surrounding text's capital height.
function EarM() {
  return (
    <svg
      viewBox="0 0 124 105"
      aria-hidden="true"
      className="inline-block shrink-0 overflow-visible"
      style={{ width: "0.8267em", height: "0.7em", margin: "0 0.03em 0 0.05em" }}
      fill="none"
      strokeLinejoin="round"
    >
      <path
        d="M20 105 C8 70 14 24 32 6 C44 22 56 46 62 74 C68 46 80 22 92 6 C110 24 116 70 104 105"
        stroke="currentColor"
        strokeWidth="15"
      />
      <g stroke={EAR_ACCENT} strokeWidth="5" strokeLinecap="round">
        <path d="M32 56 C30 46 30 37 32 29" />
        <path d="M92 56 C94 46 94 37 92 29" />
      </g>
    </svg>
  );
}

// "HopMail" wordmark. Inherits font size, weight and colour from its parent.
export function Wordmark({ className }) {
  return (
    <span className={cn("inline-flex items-baseline", className)}>
      <span className="sr-only">HopMail</span>
      <span aria-hidden="true" className="inline-flex items-baseline">
        Hop
        <EarM />
        ail
      </span>
    </span>
  );
}

// Mark + wordmark side by side, for page headers on standalone screens.
export function Brand({ className, markClassName = "h-8 w-8" }) {
  return (
    <div className={cn("flex items-center justify-center gap-2 text-lg font-semibold tracking-tight", className)}>
      <Logo className={markClassName} />
      <Wordmark />
    </div>
  );
}
