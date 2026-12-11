import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { LandingHero } from "../features/marketing/LandingHero";
import {
  FeatureGlyph,
  IconApply,
  IconChart,
  IconChat,
  IconControls,
  IconDesktop,
  IconFaq,
  IconPath,
  IconPrice,
  IconResume,
  IconSearch,
  IconShield,
  IconSpark,
  IllustAgent,
  IllustResume,
} from "../features/marketing/LandingIcons";
import { useMarketingReveal } from "../hooks/useMarketingReveal";
import { Spinner } from "../components/ui";
import { CONTACT_EMAIL } from "../lib/config";
import { formatMoney } from "../lib/format";
import { usePublicSite } from "../lib/usePublicSite";
import { plans as plansApi, site } from "../services/endpoints";
import type { PlatformCms } from "../types";

const PUBLIC_PLAN_CODES = new Set([
  "non_it_fresher", "non_it_experienced", "it_fresher", "it_below_5", "it_above_5",
]);

const FEATURES = [
  { icon: "filter", title: "AI Job Discovery", text: "Find relevant jobs from thousands of companies using LinkedIn filters you already know.", tone: 1 },
  { icon: "file-text", title: "Resume Builder", text: "Create ATS-friendly, job-specific resumes from your master resume — without inventing facts.", tone: 2 },
  { icon: "bot", title: "Guided Apply", text: "Prepare applications in your workspace. Live auto-submit stays off until destinations are enabled and approved.", tone: 3 },
  { icon: "bar-chart", title: "Application Tracking", text: "Track status, responses, and next steps. Export the full history to CSV anytime.", tone: 4 },
  { icon: "skip", title: "Smart Skipping", text: "Skip roles with words you don't want, companies to avoid, or jobs that won't sponsor a visa.", tone: 5 },
  { icon: "shield", title: "AI Insights", text: "Get suggestions to improve your chances — match scores, keyword gaps, and tailoring tips.", tone: 6 },
];

const HOW_STEPS = [
  { Icon: IconResume, num: "1", title: "Build Your Profile", text: "Add your details, upload a resume, and answer common screening questions once." },
  { Icon: IconSearch, num: "2", title: "Discover Jobs", text: "Search and match roles from configured sources based on your preferences." },
  { Icon: IconApply, num: "3", title: "Prepare applications", text: "Generate tailored resumes and cover letters, then queue applications for review." },
  { Icon: IconChart, num: "4", title: "Track progress", text: "Monitor application status and practice interviews before callbacks." },
];

const CAPABILITIES = [
  { label: "Job discovery", value: "Workspace", Icon: IconSearch, hint: "Search + match tools you control" },
  { label: "Resume studio", value: "Upload & tailor", Icon: IconResume, hint: "Master resume + optional JD copies" },
  { label: "Applications", value: "Track status", Icon: IconApply, hint: "Mock destinations until live apply is enabled" },
  { label: "Interview prep", value: "Mock + live", Icon: IconChat, hint: "Practice rounds and coaching tools" },
];

const FALLBACK_LANDING: PlatformCms["landing"] = {
  hero_badge: "AI-Powered Job Application Platform",
  hero_title: "Find Jobs, Create Applications, and Apply with AI",
  hero_subtitle: "Discover roles, tailor resumes and cover letters, and manage applications in one candidate workspace. Live auto-submit to external boards stays disabled until approved.",
  hero_cta_primary: "Get Started Free →",
  hero_cta_secondary: "▶ Watch Demo",
  hero_footnote: "Free plan available. Paid checkout remains disabled pending governance approval.",
  features_heading: "Everything You Need to Land Your Next Job",
  features: [],
  steps_heading: "How ApplyXAI Works",
  steps: [],
  pricing_heading: "Simple, Transparent Pricing",
  pricing_subtitle: "Plan catalogue is visible; paid checkout stays off until Forms A–F are approved.",
  faq_heading: "Frequently Asked Questions",
  faq: [
    { question: "What is ApplyXAI?", answer: "ApplyXAI is an AI-assisted job application workspace for discovery, resume prep, application tracking, and interview practice." },
    { question: "Is live auto-apply available today?", answer: "Live submits to LinkedIn, Naukri, and ATS destinations remain fail-closed by default. You can prepare and track applications; enabling live apply requires explicit operational approval." },
    { question: "Is my data safe and private?", answer: "Candidate data is isolated per account. External credentials are handled only through approved vault flows when those features are enabled." },
    { question: "Which job portals are supported?", answer: "Job discovery and marketplace browsing are available in-workspace. External destination submit paths exist in code but stay disabled until destination flags and governance allow them." },
    { question: "Can I buy a paid plan right now?", answer: "Checkout and live payment providers remain disabled until monetization governance (Form F) is approved. Free-plan workspace features remain available." },
  ],
  faq_contact_line: "Still have questions? Email us at {contact_email}.",
};

function TrustBar() {
  const { data: companies } = useQuery({
    queryKey: ["top-companies"],
    queryFn: site.topCompanies,
    staleTime: 10 * 60 * 1000,
    retry: 1,
  });

  if (!companies?.length) return null;

  return (
    <section className="ax-trust" aria-label="Employers in the company directory">
      <div className="home-wrap">
        <p className="ax-trust-label">Companies in our job directory</p>
        <div className="ax-trust-track">
          <div className="ax-trust-track-inner">
            {[...companies, ...companies].map((c, i) => (
              <span key={`${c.name}-${i}`} className="ax-trust-logo" title={c.name}>
                <img
                  src={c.logo_url}
                  alt={c.name}
                  width={28}
                  height={28}
                  loading="lazy"
                  onError={(e) => { (e.target as HTMLImageElement).style.display = "none"; }}
                />
                <span>{c.name}</span>
              </span>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

function MarketingPricing() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["plans"],
    queryFn: plansApi.list,
    staleTime: 10 * 60 * 1000,
  });
  if (isLoading) return <Spinner />;
  const plans = (data ?? []).filter((p) => PUBLIC_PLAN_CODES.has(p.code));
  if (isError || !plans.length) {
    return <p className="home-copy" style={{ textAlign: "center" }}>Pricing is unavailable right now.</p>;
  }
  return (
    <div className="ax-price-grid">
      {plans.map((plan) => {
        const featured = plan.code === "it_fresher";
        return (
          <article key={plan.code} className={`ax-price-card ${featured ? "ax-price-card--pop" : ""}`}>
            {featured && <span className="ax-price-badge">Most Popular</span>}
            <h3>{plan.name}</h3>
            <p className="ax-price-amount">
              <span>{formatMoney(plan.price_cents, plan.currency)}</span>
              <small> / month</small>
            </p>
            <ul className="ax-price-list">
              <li>Unlimited applications</li>
              <li>AI resume tailoring</li>
              <li>Mock interviews</li>
              <li>Desktop agent + live coaching</li>
            </ul>
            <Link className={`ax-price-btn ${featured ? "" : "ax-price-btn--outline"}`} to="/register">
              {featured ? "Start Pro" : "Get Started"}
            </Link>
          </article>
        );
      })}
    </div>
  );
}

export function LandingPage() {
  const { data: siteData } = usePublicSite();
  const landing = siteData?.landing?.hero_title ? siteData.landing : FALLBACK_LANDING;
  const contact = siteData?.branding.contact_email ?? CONTACT_EMAIL;
  useMarketingReveal([]);

  return (
    <main className="home-main fx-home ax-home">
      <LandingHero landing={landing} />
      <TrustBar />

      {/* ─── Features ─── */}
      <section className="ax-sec ax-sec--features" data-reveal id="features">
        <div className="home-wrap ax-sec-head ax-sec-head--compact">
          <p className="ax-pill"><IconSpark className="ax-pill-ico" /> Features</p>
          <h2>Everything you need to land your next job</h2>
          <p className="ax-lead">Discovery, resume tailoring, Easy Apply, and tracking — in one workspace.</p>
        </div>
        <div className="home-wrap">
          <div className="ax-feat-bento">
            {FEATURES.map(({ icon, title, text, tone }, i) => (
              <article
                key={title}
                className={`ax-feat-card ${i < 2 ? "ax-feat-card--wide" : ""}`}
                style={{ ["--i" as string]: i }}
              >
                <FeatureGlyph kind={icon} className={`ax-feat-ico ax-t${tone}`} />
                <div className="ax-feat-body">
                  <strong>{title}</strong>
                  <p>{text}</p>
                </div>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ─── How it works ─── */}
      <section className="ax-sec ax-sec--white ax-sec--tight" data-reveal id="how">

        <div className="home-wrap ax-sec-head ax-sec-head--compact">
          <p className="ax-pill"><IconPath className="ax-pill-ico" /> Process</p>
          <h2>How ApplyXAI works</h2>
          <p className="ax-lead">Four steps from profile setup to tracked LinkedIn applications.</p>
        </div>
        <div className="home-wrap">
          <ol className="ax-how-rail">
            {HOW_STEPS.map(({ Icon, num, title, text }, i) => (
              <li key={title} style={{ ["--i" as string]: i }}>
                <span className="ax-how-num" aria-hidden>{num}</span>
                <span className="ax-how-ico" aria-hidden><Icon /></span>
                <strong>{title}</strong>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      {/* AI workforce (10 specialist agents) is OUT OF SCOPE for this release — do not market it. */}

      {/* ─── Desktop agent ─── */}
      <section className="ax-sec ax-sec--white ax-sec--tight" data-reveal id="auto_apply">
        <div className="home-wrap ax-split-card">
          <div className="ax-split-card__copy">
            <p className="ax-pill"><IconDesktop className="ax-pill-ico" /> Desktop Agent</p>
            <h2>LinkedIn Auto Apply</h2>
            <p className="ax-lead">Runs in Chrome where you already signed in — you watch every Easy Apply.</p>
            <div className="ax-mini-grid">
              <article>
                <IconShield className="ax-mini-ico" />
                <strong>Local session</strong>
                <p>Password never leaves your computer.</p>
              </article>
              <article>
                <IconApply className="ax-mini-ico" />
                <strong>Easy Apply only</strong>
                <p>In-modal forms filled and submitted.</p>
              </article>
              <article>
                <IconControls className="ax-mini-ico" />
                <strong>Run controls</strong>
                <p>Caps, pause, and dry-run stay enforced.</p>
              </article>
            </div>
            <Link className="ax-btn" to="/register">Get the desktop agent</Link>
          </div>
          <div className="ax-split-card__visual" aria-hidden>
            <IllustAgent />
          </div>
        </div>
      </section>

      {/* ─── Resume ─── */}
      <section className="ax-sec ax-sec--teal ax-sec--tight" data-reveal id="resume">
        <div className="home-wrap ax-split-card ax-split-card--flip">
          <div className="ax-split-card__visual" aria-hidden>
            <IllustResume />
          </div>
          <div className="ax-split-card__copy">
            <p className="ax-pill"><IconResume className="ax-pill-ico" /> Resume Studio</p>
            <h2>One master resume. Many applications.</h2>
            <p className="ax-lead">Upload once — optional per-job DOCX copies that never invent experience.</p>
            <ol className="ax-pipe">
              <li><IconResume /><span>Upload</span></li>
              <li><IconSearch /><span>Analyze JD</span></li>
              <li><IconSpark /><span>Tailor</span></li>
              <li><IconApply /><span>Easy Apply</span></li>
            </ol>
            <Link className="ax-btn" to="/register">Open Resume Studio</Link>
          </div>
        </div>
      </section>

      {/* ─── Interview ─── */}
      <section className="ax-sec ax-sec--mist ax-sec--tight" data-reveal id="interview">
        <div className="home-wrap ax-sec-head ax-sec-head--compact">
          <p className="ax-pill"><IconChat className="ax-pill-ico" /> Interview Prep</p>
          <h2>Mock interviews &amp; live coaching</h2>
          <p className="ax-lead">Practice before callbacks, then get live support when the real interview starts.</p>
        </div>
        <div className="home-wrap ax-interview-grid">
          <article className="ax-interview-card">
            <span className="ax-interview-badge">Mock</span>
            <h3>Mock interviews</h3>
            <p>Role-based practice rounds with AI questions, feedback, and scoring so you rehearse before recruiters reply.</p>
            <ul>
              <li>Job-specific question sets</li>
              <li>Instant feedback on answers</li>
              <li>Repeat rounds until you feel ready</li>
            </ul>
            <Link className="ax-btn" to="/register">Start a mock interview</Link>
          </article>
          <article className="ax-interview-card ax-interview-card--live">
            <span className="ax-interview-badge ax-interview-badge--live">Live</span>
            <h3>Live interview coaching</h3>
            <p>Real-time coaching while you interview — prompts, talking points, and structure when it matters most.</p>
            <ul>
              <li>Live prompts during the call</li>
              <li>STAR-style answer cues</li>
              <li>Follow-up notes after the session</li>
            </ul>
            <Link className="ax-btn" to="/register">Enable live coaching</Link>
          </article>
          <figure className="ax-interview-portrait">
            <img src="/interviewer-portrait.png" alt="" width={360} height={400} />
            <figcaption>Practice mock rounds · Get live support</figcaption>
          </figure>
        </div>
      </section>

      {/* ─── Capability strip (no fabricated volume metrics) ─── */}
      <section className="ax-sec ax-sec--dark ax-sec--stats" data-reveal>
        <div className="home-wrap ax-stats-band">
          <div className="ax-stats-band__copy">
            <p className="ax-pill ax-pill--light">Workspace</p>
            <h2>What you can use today</h2>
            <p>Shipped candidate tools only — no fabricated application counts or unverified placement guarantees.</p>
          </div>
          <div className="ax-stats-band__grid">
            {CAPABILITIES.map(({ label, value, Icon, hint }) => (
              <article key={label} className="ax-stat-tile">
                <span className="ax-stat-dot" aria-hidden><Icon /></span>
                <strong>{value}</strong>
                <span>{label}</span>
                <small>{hint}</small>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ─── Pricing ─── */}
      <section className="ax-sec ax-sec--white ax-sec--tight" data-reveal id="pricing">
        <div className="home-wrap ax-sec-head ax-sec-head--compact">
          <p className="ax-pill"><IconPrice className="ax-pill-ico" /> Pricing</p>
          <h2>{landing.pricing_heading || "Simple, transparent pricing"}</h2>
          <p className="ax-lead">{landing.pricing_subtitle || "Start free. Upgrade when you need more applications."}</p>
        </div>
        <div className="home-wrap">
          <MarketingPricing />
          <p className="ax-muted-note">
            Campus and partner programs use seat-based plans.{" "}
            <Link to="/register/institute">Institute signup</Link> · <Link to="/register/partner">Partner signup</Link>
          </p>
        </div>
      </section>

      {/* ─── FAQ ─── */}
      <section className="ax-sec ax-sec--sky ax-sec--tight" data-reveal id="faq">
        <div className="home-wrap ax-faq-layout">
          <div className="ax-faq-intro">
            <p className="ax-pill"><IconFaq className="ax-pill-ico" /> FAQ</p>
            <h2>Answers before you start</h2>
            <p className="ax-lead">Clear answers about Easy Apply, privacy, and plans.</p>
            <p className="ax-faq-cta">
              Still stuck? <a href={`mailto:${contact}`}>{contact}</a>
            </p>
          </div>
          <div className="ax-faq-list">
            {(landing.faq?.length ? landing.faq : FALLBACK_LANDING.faq).map(({ question, answer }) => (
              <details key={question} className="ax-faq-item">
                <summary>{question}</summary>
                <p>{answer}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      {/* ─── Final CTA ─── */}
      <section className="ax-sec ax-sec--final" data-reveal>
        <div className="home-wrap ax-final-band">
          <img src="/mascot.png" alt="" width={56} height={56} className="ax-final-mascot" />
          <div className="ax-final-band__copy">
            <h2>Ready for an AI-powered career platform?</h2>
            <p>Create an account, upload a resume, connect the agent, and start your first run.</p>
          </div>
          <div className="ax-final-btns">
            <Link className="ax-btn" to="/register">Get started free</Link>
            <a className="ax-btn ax-btn--ghost" href="#how">How it works</a>
          </div>
        </div>
      </section>
    </main>
  );
}
