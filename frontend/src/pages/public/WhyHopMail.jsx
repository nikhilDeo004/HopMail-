import { useEffect } from "react";
import { Link } from "react-router-dom";
import {
  BellRing,
  CircleHelp,
  Eye,
  ListChecks,
  RefreshCcw,
  Send,
  ShieldCheck,
  Split,
  UserCheck,
} from "lucide-react";

import ThemeToggle from "@/components/common/ThemeToggle";
import { VIDEOS, watchPath } from "@/lib/videos";

import "./whyhopmail.css";

// "Why HopMail" — the problem with a shared inbox and what HopMail does about
// it. Opened from the landing page's "Read the guide" button. Same visual
// language as the landing page. Every figure is a real product setting
// (backend/scripts/seed_settings.py, app/worker); mail shown is illustrative.

const FILM = watchPath(VIDEOS.adFull);

const INBOX = [
  ["Rohit Sharma", "Refund still not processed?!", "2 days", true],
  ["Kabir Das", "Demo request for 40 seats", "5 hours", false],
  ["Meera Iyer", "App crashes on login", "1 day", false],
  ["Accounts, Nova Ltd", "Invoice #INV-2291 for October", "3 hours", false],
  ["noreply@vendor.io", "Contract renewal terms", "2 days", false],
];

const PROBLEMS = [
  ["Mail waits.", "Every message needs a person to read it, decide who owns it and forward it by hand."],
  ["Mail goes astray.", "Sorting by eye is inconsistent. A misrouted question bounces back and the customer waits twice."],
  ["Anger goes unseen.", "In a list of subject lines, an upset customer looks like everyone else."],
];

const BEFORE = [
  ["09:00", "Refund request arrives in general@"],
  ["11:40", "Someone finds time to open it"],
  ["11:45", "Forwarded to support"],
  ["14:10", "Support passes it on to billing"],
  ["next day", "Billing replies. The customer is angrier."],
];

const AFTER = [
  ["09:42:01", "phrase", "“refund” → billing@acme.com"],
  ["09:42:02", "mood", "negative · high urgency"],
  ["09:42:02", "alert", "client head + billing head"],
  ["09:42:03", "forward", "billing@acme.com {ok}"],
];

const STEPS = [
  [Eye, "Watch", "Checks your general inbox every 15 seconds."],
  [Split, "Decide", "Your routing phrases first. Otherwise two models must agree above 0.70."],
  [CircleHelp, "Ask", "When it isn’t sure, the mail waits in General for a person."],
  [Send, "Forward", "Delivers to the right department exactly once, attachments up to 18 MB."],
  [BellRing, "Alert", "Upset customer? The client head and department head hear about it at once."],
  [RefreshCcw, "Learn", "Every correction becomes an example for next time."],
];

const CONTROL = [
  [ListChecks, "Your rules win", "Routing phrases always come before the models."],
  [UserCheck, "People decide", "Admins approve companies. Department heads see only their own department."],
  [ShieldCheck, "Secure by default", "Encrypted Gmail tokens, bcrypt passwords and rate-limited sign-in."],
];

const DEFAULTS = [
  ["15 s", "between inbox checks"],
  ["0.70", "confidence both models need"],
  ["18 MB", "of attachments per forward"],
  ["5×", "delivery tries per alert e-mail"],
];

function Check({ text }) {
  return text.split(/(\{ok\})/).map((part, index) =>
    part === "{ok}" ? <span key={index} className="ok">✓</span> : part,
  );
}

function Label({ n, children }) {
  return (
    <p className="label">
      {n && <span className="num">{n}</span>}
      {children}
    </p>
  );
}

export default function WhyHopMail() {
  useEffect(() => {
    window.scrollTo(0, 0);
  }, []);

  return (
    <div className="hmw">
      <header className="top">
        <div className="wrap bar">
          <Link to="/" className="brand" aria-label="HopMail home">
            <svg width="26" height="26" viewBox="0 0 26 26" fill="none" aria-hidden="true">
              <path d="M19.5 0H6.5C2.9 0 0 2.9 0 6.5V19.5C0 23.1 2.9 26 6.5 26H19.5C23.1 26 26 23.1 26 19.5V6.5C26 2.9 23.1 0 19.5 0Z" fill="#0A0A0A" />
              <path d="M8.1 13.2C6.9 9.5 7.3 5.5 9.7 2.6C12.2 5.5 12.6 9.5 12.2 13.2H8.1Z" stroke="#fff" strokeWidth="1.2" strokeLinejoin="round" />
              <path d="M10 10.8C9.7 8.9 9.7 7.1 10 5.5" stroke="#FF7A9A" strokeWidth=".6" strokeLinecap="round" />
              <path d="M13.8 13.2C13.4 9.5 13.8 5.5 16.2 2.6C18.7 5.5 19.1 9.5 17.9 13.2H13.8Z" stroke="#fff" strokeWidth="1.2" strokeLinejoin="round" />
              <path d="M16 10.8C16.2 8.9 16.2 7.1 16 5.5" stroke="#FF7A9A" strokeWidth=".6" strokeLinecap="round" />
              <path d="M6.1 12.8H19.9C21 12.8 21.9 13.7 21.9 14.8V21.3C21.9 22.4 21 23.4 19.9 23.4H6.1C5 23.4 4.1 22.4 4.1 21.3V14.8C4.1 13.7 5 12.8 6.1 12.8Z" fill="#0A0A0A" stroke="#fff" strokeWidth="1.2" />
              <path d="M5.1 14L13 19.3L20.9 14" stroke="#fff" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <span>HopMail</span>
          </Link>
          <nav className="navr" aria-label="Page">
            <Link className="btn g" to="/">Home</Link>
            <Link className="btn p" to="/signup">{"Request access  →"}</Link>
          </nav>
        </div>
      </header>

      <main>
        {/* ------------------------------------------------ hero */}
        <section className="wrap hero">
          <div className="hero-copy">
            <Label>WHY HOPMAIL</Label>
            <h1>Your general inbox has many readers <span className="d">and no owner.</span></h1>
            <p className="lede">
              Every enquiry your company receives lands in one shared address. HopMail makes sure each
              message reaches the team that can answer it, and that no upset customer goes unnoticed.
            </p>
            <div className="row">
              <Link className="btn p" to="/signup">{"Request access  →"}</Link>
              <Link className="btn g" to={FILM}>
                <span className="pl" aria-hidden="true"><svg width="8" height="9" viewBox="0 0 8 9"><path d="M0 0.8C0 0.2 0.6-0.1 1.1 0.2L7.4 3.9C7.9 4.2 7.9 4.8 7.4 5.1L1.1 8.8C0.6 9.1 0 8.8 0 8.2Z" fill="currentColor" /></svg></span>
                Watch the hop <span className="du">{VIDEOS.adFull.duration}</span>
              </Link>
            </div>
          </div>

          <figure className="inbox" aria-label="Example: a shared inbox where every message is unassigned">
            <div className="ib-head">
              <span className="m">general@acme.com</span>
              <span className="m dim">5 unassigned</span>
            </div>
            <ul>
              {INBOX.map(([from, subject, wait, upset]) => (
                <li key={subject} className={upset ? "upset" : undefined}>
                  <div className="who">
                    <span className="m dim">{from}</span>
                    <span className="m dim">waiting {wait}</span>
                  </div>
                  <p>{subject}</p>
                  <span className="tag m">{upset ? "upset · nobody knows" : "unassigned"}</span>
                </li>
              ))}
            </ul>
            <figcaption className="m">Example</figcaption>
          </figure>
        </section>

        {/* ------------------------------------------------ problem */}
        <section className="band">
          <div className="wrap">
            <Label n="01">THE PROBLEM</Label>
            <h2>Sorting by hand <span className="d">doesn’t scale.</span></h2>
            <div className="trio">
              {PROBLEMS.map(([title, text], index) => (
                <article key={title}>
                  <span className="big">{String(index + 1).padStart(2, "0")}</span>
                  <h3>{title}</h3>
                  <p>{text}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* ------------------------------------------------ before / after */}
        <section className="band">
          <div className="wrap">
            <Label n="02">THE DIFFERENCE</Label>
            <h2>One refund request, <span className="d">two ways.</span></h2>
            <div className="ba">
              <article className="before">
                <p className="label">WITHOUT HOPMAIL</p>
                <ol>
                  {BEFORE.map(([time, text]) => (
                    <li key={time}><span className="m">{time}</span><span>{text}</span></li>
                  ))}
                </ol>
              </article>
              <article className="after">
                <p className="label">WITH HOPMAIL</p>
                <div className="term">
                  <div className="cmd m"><b>$ watching general@acme.com</b><span><i className="live" />live</span></div>
                  <div className="lines m">
                    {AFTER.map(([time, verb, text]) => (
                      <div key={time + verb}>
                        <span className="tm">{time}</span>{"  "}<span className="vb">{verb.padEnd(7, " ")}</span>{"  "}<Check text={text} />
                      </div>
                    ))}
                  </div>
                </div>
                <p className="after-note">Right team, first time. The people who need to know already do.</p>
              </article>
            </div>
            <p className="fine m">Illustrative timelines.</p>
          </div>
        </section>

        {/* ------------------------------------------------ how it works */}
        <section className="band">
          <div className="wrap">
            <div className="split-head">
              <div>
                <Label n="03">HOW IT WORKS</Label>
                <h2>Six steps, <span className="d">every message.</span></h2>
              </div>
              <p className="side">Your team keeps working in Gmail. HopMail does the sorting in between.</p>
            </div>
            <ol className="grid6">
              {STEPS.map(([Icon, verb, text], index) => (
                <li key={verb}>
                  <div className="g-top">
                    <span className="ico"><Icon size={20} strokeWidth={1.6} aria-hidden="true" /></span>
                    <span className="m dim">{String(index + 1).padStart(2, "0")}</span>
                  </div>
                  <h3>{verb}</h3>
                  <p>{text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* ------------------------------------------------ statement */}
        <section className="wrap statement">
          <p>It’s not more AI in your inbox.</p>
          <p className="d">It’s a mailroom that never clocks out.</p>
        </section>

        {/* ------------------------------------------------ control + defaults */}
        <section className="band">
          <div className="wrap">
            <Label n="04">CONTROL</Label>
            <h2>Automation <span className="d">with boundaries.</span></h2>
            <div className="trio cards">
              {CONTROL.map(([Icon, title, text]) => (
                <article key={title}>
                  <span className="ico"><Icon size={20} strokeWidth={1.6} aria-hidden="true" /></span>
                  <h3>{title}</h3>
                  <p>{text}</p>
                </article>
              ))}
            </div>
            <div className="defaults">
              {DEFAULTS.map(([value, text]) => (
                <div key={value}>
                  <strong>{value}</strong>
                  <span>{text}</span>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ------------------------------------------------ close */}
        <section className="wrap close">
          <div className="panel">
            <div className="setup m">
              <div className="sh"><b>setup</b><span>3 steps</span></div>
              <div className="sb">
                <div><em>connect</em>{"    general@yourco.com"}</div>
                <div><em>add teams</em>{"  billing · sales · support · hr"}</div>
                <div><em>threshold</em>{"  0.70"}</div>
                <div><em>invite</em>{"     team heads"}</div>
              </div>
            </div>
            <div className="close-copy">
              <h2>Give your general inbox an owner.</h2>
              <p>Connect your shared Gmail address, add your departments and let HopMail do the sorting.</p>
              <div className="row">
                <Link className="btn dark" to="/signup">{"Request access  →"}</Link>
                <Link className="btn dim" to="/signin">Sign in</Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="wrap foot">
        <span>© 2026 HOPMAIL. ALL RIGHTS RESERVED.</span>
        <Link to="/">BACK TO HOME</Link>
      </footer>

      <ThemeToggle className="hmw-theme" />
    </div>
  );
}
