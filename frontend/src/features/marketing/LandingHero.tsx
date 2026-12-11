import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import type { PlatformCms } from "../../types";

type LandingCopy = PlatformCms["landing"];

const CYCLE = [
  { role: "Senior Product Designer", place: "Remote · Easy Apply", progress: 72, step: 1 },
  { role: "Backend Engineer", place: "Bengaluru · Easy Apply", progress: 48, step: 1 },
  { role: "Data Analyst", place: "Hyderabad · Easy Apply", progress: 91, step: 2 },
] as const;

const STEPS = ["Resume matched", "Filling Easy Apply", "Submit & log"] as const;

const HERO_STATS = [
  { value: "10K+", label: "Companies" },
  { value: "1M+", label: "Jobs" },
  { value: "50K+", label: "Seekers" },
  { value: "4.8★", label: "Rating" },
];

/** Prefer punchy marketing copy when CMS still has the old generic titles. */
function heroTitle(landing: LandingCopy) {
  const t = (landing.hero_title || "").trim();
  if (!t || /AI-Powered Job Search/i.test(t) || /Apply on LinkedIn with AI/i.test(t)) {
    return "Find Jobs, Create Applications, and Apply with AI";
  }
  return t;
}

function heroSubtitle(landing: LandingCopy) {
  const t = (landing.hero_subtitle || "").trim();
  if (!t || /Set your preferences once/i.test(t) || /Set preferences once/i.test(t)) {
    return "Discover matching roles, tailor resumes, and apply with AI from one workspace — under your control.";
  }
  return t;
}

function heroBadge(landing: LandingCopy) {
  const t = (landing.hero_badge || "").trim();
  if (
    !t
    || /under your control/i.test(t)
    || /job search automation/i.test(t)
    || /LinkedIn Easy Apply/i.test(t)
  ) {
    return "AI-Powered Career Platform";
  }
  return t;
}

export function LandingHero({ landing }: { landing: LandingCopy }) {
  const [tick, setTick] = useState(0);
  const job = CYCLE[tick % CYCLE.length];

  useEffect(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) return;
    const id = window.setInterval(() => setTick((n) => n + 1), 4200);
    return () => window.clearInterval(id);
  }, []);

  return (
    <section id="hero" className="ax-hero" aria-labelledby="ax-hero-title">
      <div className="ax-hero__bg" aria-hidden="true">
        <div className="ax-hero__gradient" />
        <div className="ax-hero__orb ax-hero__orb--a" />
        <div className="ax-hero__orb ax-hero__orb--b" />
        <div className="ax-hero__orb ax-hero__orb--c" />
        <div className="ax-hero__beams" />
        <div className="ax-hero__mesh" />
        <div className="ax-hero__sparkles">
          {Array.from({ length: 12 }, (_, i) => (
            <span key={i} className={`ax-hero__spark ax-hero__spark--${i + 1}`} />
          ))}
        </div>
      </div>

      <div className="home-wrap ax-hero__frame">
        <div className="ax-hero__copy">
          <div className="ax-hero__brand-line">
            <img src="/mascot.png" alt="" width={40} height={40} className="ax-hero__brand-mascot" />
            <div>
              <p className="ax-hero__brand-name">ApplyXAI</p>
              <span className="ax-hero__badge">{heroBadge(landing)}</span>
            </div>
          </div>

          <h1 id="ax-hero-title" className="ax-hero__title">
            {heroTitle(landing)}
          </h1>
          <p className="ax-hero__subtitle">{heroSubtitle(landing)}</p>

          <div className="ax-hero__actions">
            <Link className="ax-hero__cta-primary" to="/register">
              {landing.hero_cta_primary || "Get Started Free"}
            </Link>
            <a className="ax-hero__cta-secondary" href="#how">
              {landing.hero_cta_secondary || "See how it works"}
            </a>
          </div>

          <ul className="ax-hero__stats">
            {HERO_STATS.map(({ value, label }) => (
              <li key={label} className="ax-hero__stat">
                <strong>{value}</strong>
                <span>{label}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="ax-hero__visual" aria-label="Live dashboard preview">
          <div className="ax-hero__dash">
            <div className="ax-hero__dash-nav">
              <div className="ax-hero__dash-logo">
                <img src="/mascot.png" alt="" width={22} height={22} />
                <strong>ApplyXAI</strong>
              </div>
              <div className="ax-hero__dash-links">
                <span className="active">Dashboard</span>
                <span>Jobs</span>
                <span>Apps</span>
              </div>
            </div>

            <div className="ax-hero__dash-stats">
              <div className="ax-hero__dash-stat">
                <span className="ax-hero__dash-stat-val">342</span>
                <span className="ax-hero__dash-stat-label">Jobs</span>
              </div>
              <div className="ax-hero__dash-stat">
                <span className="ax-hero__dash-stat-val">128</span>
                <span className="ax-hero__dash-stat-label">Applied</span>
              </div>
              <div className="ax-hero__dash-stat ax-hero__dash-stat--accent">
                <span className="ax-hero__dash-stat-val">96%</span>
                <span className="ax-hero__dash-stat-label">Match</span>
              </div>
              <div className="ax-hero__dash-stat">
                <span className="ax-hero__dash-stat-val">24</span>
                <span className="ax-hero__dash-stat-label">Replies</span>
              </div>
            </div>

            <div className="ax-hero__dash-live" key={job.role}>
              <p className="ax-hero__dash-kicker">Applying now</p>
              <strong>{job.role}</strong>
              <span className="ax-hero__dash-place">{job.place}</span>
              <div className="ax-hero__dash-meter">
                <i style={{ width: `${job.progress}%` }} />
              </div>
              <ul>
                {STEPS.map((label, index) => (
                  <li key={label} className={index < job.step ? "done" : index === job.step ? "live" : ""}>
                    <i />{label}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
