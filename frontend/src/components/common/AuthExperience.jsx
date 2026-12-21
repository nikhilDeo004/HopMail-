import { ArrowLeft } from "lucide-react";
import { Link } from "react-router-dom";
import { EAR_ACCENT, HopMailGlyph } from "@/components/common/Logo";

// A still picture under the auth card: incoming mail goes into HopMail, and
// HopMail hops each envelope along its own lane to the right team.
const MID = 92;                        // vertical centre of the picture
const HUB = { x: 452, size: 56 };      // the HopMail tile
const TEAM_X = 704;                    // left edge of the team cards
const TEAMS = [
  { name: "Sales", y: MID - 58 },
  { name: "Support", y: MID },
  { name: "Finance", y: MID + 58 },
].map((team) => {
  const from = [HUB.x + HUB.size / 2 + 6, MID];
  const c1 = [from[0] + 90, MID];
  const c2 = [TEAM_X - 100, team.y];
  const to = [TEAM_X - 8, team.y];
  return { ...team, curve: { from, c1, c2, to }, path: `M ${from} C ${c1} ${c2} ${to}` };
});
const TRUNK = { from: [196, MID], to: [HUB.x - HUB.size / 2 - 6, MID] };

// Point at t (0–1) along a cubic Bézier curve.
function pointOn({ from, c1, c2, to }, t) {
  const u = 1 - t;
  const at = (i) =>
    u * u * u * from[i] + 3 * u * u * t * c1[i] + 3 * u * t * t * c2[i] + t * t * t * to[i];
  return [at(0), at(1)];
}

// One envelope in the air on each lane: it took off at `start`, lands at `end`.
const HOPS = [
  { start: [252, MID], end: [316, MID] },
  // Support is a step behind Sales and Finance, so the hops don't bunch up.
  ...TEAMS.map((team, index) => {
    const t = index === 1 ? 0.3 : 0.5;
    return { start: pointOn(team.curve, t), end: pointOn(team.curve, t + 0.27) };
  }),
];
const LIFT = 13; // how high the envelope is above its lane

function Envelope({ x, y, w = 20, h = 14, className }) {
  return (
    <g className={className} transform={`translate(${x - w / 2} ${y - h / 2})`}>
      <rect width={w} height={h} rx={h * 0.18} />
      <path d={`M${w * 0.1} ${h * 0.16} L${w / 2} ${h * 0.56} L${w * 0.9} ${h * 0.16}`} />
    </g>
  );
}

function MailFlowScene() {
  return (
    <div className="auth-mail-scene" aria-hidden="true">
      <svg viewBox="0 0 960 170" preserveAspectRatio="xMidYMax meet">
        {/* Lanes */}
        <path className="auth-lane" d={`M ${TRUNK.from} L ${TRUNK.to}`} />
        {TEAMS.map((team) => (
          <path key={team.name} className="auth-lane" d={team.path} />
        ))}

        {/* Incoming mail: three envelopes, neatly stacked */}
        <g className="auth-inbox-stack">
          <Envelope x={150} y={MID - 12} w={46} h={32} className="auth-stack-back" />
          <Envelope x={146} y={MID - 5} w={46} h={32} className="auth-stack-mid" />
          <Envelope x={142} y={MID + 2} w={46} h={32} className="auth-stack-front" />
        </g>
        <text className="auth-scene-label" x="146" y={MID + 40} textAnchor="middle">
          INCOMING
        </text>

        {/* Envelopes mid-hop: dotted arc from take-off, shadow on the lane */}
        {HOPS.map(({ start, end }) => {
          const top = [end[0], end[1] - LIFT];
          const peak = [(start[0] + end[0]) / 2, Math.min(start[1], end[1]) - LIFT - 12];
          return (
            <g key={`${end[0]}-${end[1]}`}>
              <path className="auth-hop-trail" d={`M ${start} Q ${peak} ${top[0] - 9} ${top[1]}`} />
              <ellipse className="auth-hop-shadow" cx={end[0]} cy={end[1]} rx="7" ry="1.8" />
              <Envelope className="auth-hop-mail" x={top[0]} y={top[1]} />
            </g>
          );
        })}

        {/* HopMail sorts */}
        <g transform={`translate(${HUB.x - HUB.size / 2} ${MID - HUB.size / 2})`}>
          <rect className="auth-hub-tile" width={HUB.size} height={HUB.size} rx="14" />
          <g className="auth-hub" transform="translate(7 7) scale(0.66)">
            <HopMailGlyph />
          </g>
        </g>
        <text className="auth-scene-label" x={HUB.x} y={MID + HUB.size / 2 + 18} textAnchor="middle">
          HOPMAIL
        </text>

        {/* Team inboxes */}
        {TEAMS.map((team) => (
          <g key={team.name} className="auth-team" transform={`translate(${TEAM_X} ${team.y - 17})`}>
            <rect width="148" height="34" rx="10" />
            <g transform="translate(13 10)">
              <Envelope x={9} y={7} w={18} h={13} className="auth-team-icon" />
            </g>
            <text x="44" y="21.5">{team.name}</text>
            <circle className="auth-team-dot" cx="132" cy="17" r="3" />
          </g>
        ))}
      </svg>
    </div>
  );
}

// Two HopMail rabbit ears that peek out from behind the top of the card, so
// the card itself reads as the HopMail envelope. Same shapes as the logo.
function CardEars() {
  return (
    <svg className="auth-ears" viewBox="12 1 40 27" aria-hidden="true">
      <g transform="rotate(-11 25 31)">
        <path className="auth-ear" d="M20 31 C17 22 18 12 24 5 C30 12 31 22 30 31 Z" />
        <path className="auth-ear-inner" d="M24.6 26 C24 21 24 15.5 24.6 11" stroke={EAR_ACCENT} />
      </g>
      <g transform="rotate(11 39 31)">
        <path className="auth-ear" d="M34 31 C33 22 34 12 40 5 C46 12 47 22 44 31 Z" />
        <path className="auth-ear-inner" d="M39.4 26 C40 21 40 15.5 39.4 11" stroke={EAR_ACCENT} />
      </g>
    </svg>
  );
}

export default function AuthExperience({
  children,
  backLabel = "Back to landing page",
  wide = false,
}) {
  return (
    <div
      className={`auth-page relative flex min-h-screen flex-col px-4 ${wide ? "pb-44 pt-10" : "pb-44 pt-20 sm:pb-48"}`}
    >
      <Link
        to="/"
        className="absolute left-4 top-4 z-20 inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-muted transition hover:bg-surface/80 hover:text-text focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand md:left-8 md:top-8"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        {backLabel}
      </Link>

      <main className={`relative z-10 mx-auto flex w-full ${wide ? "max-w-2xl" : "max-w-md"} flex-1 items-center justify-center py-5`}>
        <div className="auth-card-wrap w-full">
          <CardEars />
          <div className={`auth-glass-card w-full ${wide ? "auth-glass-card-wide" : ""}`}>
            <div className="auth-form-content">{children}</div>
          </div>
        </div>
      </main>

      <MailFlowScene />
    </div>
  );
}
