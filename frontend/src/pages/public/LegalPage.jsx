import { useEffect, useState } from "react";
import { Link, NavLink } from "react-router-dom";

import ThemeToggle from "@/components/common/ThemeToggle";

import "./whyhopmail.css";
import "./legal.css";

// Shared layout for HopMail's legal documents (Privacy Policy, Terms of
// Service). Same visual language as the landing and "Why HopMail" pages:
// sticky header, document hero, "in short" summary, sticky contents list and
// numbered sections. Content lives in Privacy.jsx and Terms.jsx.

export const EFFECTIVE = "6 December 2026";

function Mark() {
  return (
    <svg width="26" height="26" viewBox="0 0 26 26" fill="none" aria-hidden="true">
      <path d="M19.5 0H6.5C2.9 0 0 2.9 0 6.5V19.5C0 23.1 2.9 26 6.5 26H19.5C23.1 26 26 23.1 26 19.5V6.5C26 2.9 23.1 0 19.5 0Z" fill="#0A0A0A" />
      <path d="M8.1 13.2C6.9 9.5 7.3 5.5 9.7 2.6C12.2 5.5 12.6 9.5 12.2 13.2H8.1Z" stroke="#fff" strokeWidth="1.2" strokeLinejoin="round" />
      <path d="M10 10.8C9.7 8.9 9.7 7.1 10 5.5" stroke="#FF7A9A" strokeWidth=".6" strokeLinecap="round" />
      <path d="M13.8 13.2C13.4 9.5 13.8 5.5 16.2 2.6C18.7 5.5 19.1 9.5 17.9 13.2H13.8Z" stroke="#fff" strokeWidth="1.2" strokeLinejoin="round" />
      <path d="M16 10.8C16.2 8.9 16.2 7.1 16 5.5" stroke="#FF7A9A" strokeWidth=".6" strokeLinecap="round" />
      <path d="M6.1 12.8H19.9C21 12.8 21.9 13.7 21.9 14.8V21.3C21.9 22.4 21 23.4 19.9 23.4H6.1C5 23.4 4.1 22.4 4.1 21.3V14.8C4.1 13.7 5 12.8 6.1 12.8Z" fill="#0A0A0A" stroke="#fff" strokeWidth="1.2" />
      <path d="M5.1 14L13 19.3L20.9 14" stroke="#fff" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

const pad = (n) => String(n).padStart(2, "0");

export default function LegalPage({ label, title, lede, summary, sections, closing }) {
  const [active, setActive] = useState(sections[0]?.id);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [title]);

  useEffect(() => {
    const nodes = sections.map((s) => document.getElementById(s.id)).filter(Boolean);
    const io = new IntersectionObserver(
      (entries) => {
        const seen = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (seen[0]) setActive(seen[0].target.id);
      },
      { rootMargin: "-90px 0px -65% 0px" },
    );
    nodes.forEach((n) => io.observe(n));
    return () => io.disconnect();
  }, [sections]);

  return (
    <div className="hmw lg">
      <header className="top">
        <div className="wrap bar">
          <Link to="/" className="brand" aria-label="HopMail home">
            <Mark />
            <span>HopMail</span>
          </Link>
          <nav className="navr" aria-label="Page">
            <Link className="btn g" to="/">Home</Link>
            <Link className="btn p" to="/signup">{"Request access  →"}</Link>
          </nav>
        </div>
      </header>

      <main>
        <section className="lg-hero">
          <div className="wrap">
            <nav className="lg-tabs" aria-label="Legal documents">
              <NavLink to="/privacy">Privacy Policy</NavLink>
              <NavLink to="/terms">Terms of Service</NavLink>
            </nav>
            <p className="label lg-lab">{label}</p>
            <h1>{title}</h1>
            <p className="lede">{lede}</p>
            <dl className="lg-meta">
              <div><dt>EFFECTIVE</dt><dd>{EFFECTIVE}</dd></div>
              <div><dt>LAST UPDATED</dt><dd>{EFFECTIVE}</dd></div>
              <div><dt>VERSION</dt><dd>1.0</dd></div>
              <div><dt>APPLIES TO</dt><dd>HopMail website and service</dd></div>
            </dl>
          </div>
        </section>

        <section className="wrap lg-sum" aria-label="Summary">
          <p className="label">IN SHORT</p>
          <ul>
            {summary.map(([head, text], i) => (
              <li key={head}>
                <span className="n m">{pad(i + 1)}</span>
                <h3>{head}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ul>
          <p className="lg-note">This summary is for convenience. The full text below is what applies.</p>
        </section>

        <div className="wrap lg-body">
          <aside className="lg-toc" aria-label="Contents">
            <p className="label">CONTENTS</p>
            <ol>
              {sections.map((s, i) => (
                <li key={s.id}>
                  <a href={`#${s.id}`} className={active === s.id ? "on" : undefined}>
                    <span className="m">{pad(i + 1)}</span>
                    {s.nav || s.title}
                  </a>
                </li>
              ))}
            </ol>
          </aside>

          <article className="lg-doc">
            {sections.map((s, i) => (
              <section key={s.id} id={s.id} className="lg-sec">
                <p className="label"><span className="num">{pad(i + 1)}</span>{s.kicker}</p>
                <h2>{s.title}</h2>
                <div className="lg-text">{s.body}</div>
              </section>
            ))}
          </article>
        </div>

        <section className="wrap lg-close">
          <div>
            <p className="label">QUESTIONS</p>
            <h2>{closing.title}</h2>
            <p>{closing.text}</p>
          </div>
          <div className="row">
            <Link className="btn p" to="/?contact">{"Contact us  →"}</Link>
            <Link className="btn g" to={closing.otherTo}>{closing.otherLabel}</Link>
          </div>
        </section>
      </main>

      <footer className="wrap foot">
        <span>© 2026 HOPMAIL. ALL RIGHTS RESERVED.</span>
        <span className="lg-flinks">
          <Link to="/privacy">PRIVACY POLICY</Link>
          <Link to="/terms">TERMS OF SERVICE</Link>
          <Link to="/">BACK TO HOME</Link>
        </span>
      </footer>

      <ThemeToggle className="hmw-theme" />
    </div>
  );
}
