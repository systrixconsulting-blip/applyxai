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
} from "../features/marketing/LandingIcons";
import { useMarketingReveal } from "../hooks/useMarketingReveal";
import { CONTACT_EMAIL } from "../lib/config";
import { usePublicSite } from "../lib/usePublicSite";
import { site } from "../services/endpoints";
import type { PlatformCms } from "../types";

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

const WORKSPACE_TOOLS = [
  {
    Icon: IconSearch,
    title: "Discover roles that fit",
    text: "Search configured sources, apply your filters, and review match signals before you invest time.",
    tag: "Discovery",
  },
  {
    Icon: IconResume,
    title: "Build from a master resume",
    text: "Upload once, tailor for each JD, and keep facts grounded — no invented experience.",
    tag: "Resumes",
  },
  {
    Icon: IconApply,
    title: "Prepare & track applications",
    text: "Queue applications in your workspace, watch status change, and export history when you need it.",
    tag: "Pipeline",
  },
  {
    Icon: IconChat,
    title: "Practice before the real call",
    text: "Run mock interviews and use live coaching tools so callbacks feel familiar, not sudden.",
    tag: "Interviews",
  },
  {
    Icon: IconDesktop,
    title: "Desktop agent when you need it",
    text: "Keep work on your machine with the companion agent for guided prep and coaching sessions.",
    tag: "Desktop",
  },
  {
    Icon: IconShield,
    title: "Your data stays yours",
    text: "Accounts are isolated. External credentials only move through approved vault flows when enabled.",
    tag: "Privacy",
  },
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
  pricing_heading: "Pricing on request",
  pricing_subtitle: "Tell us about your role or campus programme — we’ll share a package that fits.",
  faq_heading: "Frequently Asked Questions",
  faq: [],
  faq_contact_line: "Still have questions? Email us at {contact_email}.",
};

const MARKETING_FAQ = [
  {
    question: "Does ApplyXAI guarantee interviews or a job?",
    answer:
      "No. ApplyXAI helps you discover roles, prepare applications, and practice interviews faster. Outcomes still depend on employers, your profile, and the roles you choose.",
  },
  {
    question: "Where do jobs come from?",
    answer:
      "Discovery pulls from 10,000+ configured sources — company career pages, job boards, and other listings — not LinkedIn alone. You review matches in your workspace before you invest time.",
  },
  {
    question: "Does the desktop agent log in for me?",
    answer:
      "No. The agent runs in Chrome on your machine. You stay signed in to job sites yourself. ApplyXAI never receives your passwords or OTP codes.",
  },
  {
    question: "Is live auto-submit on by default?",
    answer:
      "No. Live submits stay fail-closed until destinations are enabled and approved. You can discover roles, tailor resumes, prepare applications, and track everything in the meantime.",
  },
  {
    question: "Will Resume Studio invent experience?",
    answer:
      "No. You upload a master resume once. Optional per-job copies can rephrase and reorder what’s already true — they don’t invent roles, skills, or achievements.",
  },
  {
    question: "What’s included in interview prep?",
    answer:
      "Mock interviews with role-based questions, feedback, and scoring — plus optional live coaching with discreet prompts and STAR-style cues during real interviews.",
  },
  {
    question: "How does pricing work?",
    answer:
      "There’s no public price list. Contact us for a candidate, institute, or partner package. Start free to explore the workspace; paid plans are quoted after a short conversation.",
  },
  {
    question: "Is my data private?",
    answer:
      "Candidate data is isolated per account. External site credentials stay in your browser session with the desktop agent — not in ApplyXAI’s servers.",
  },
] as const;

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

const PRICING_AUDIENCES = [
  {
    title: "Candidates",
    text: "Personal workspace for discovery, resumes, applications, and interview prep.",
    to: "/register",
    cta: "Start free",
  },
  {
    title: "Institutes",
    text: "Seat-based campus programmes with roster tools and white-label options.",
    to: "/register/institute",
    cta: "Institute signup",
  },
  {
    title: "Partners",
    text: "Channel and enterprise setups scoped to your delivery model.",
    to: "/register/partner",
    cta: "Partner signup",
  },
] as const;

function MarketingPricing({ contactEmail }: { contactEmail: string }) {
  const mailto = `mailto:${contactEmail}?subject=${encodeURIComponent("ApplyXAI pricing enquiry")}`;

  return (
    <div className="ax-price-stage">
      <div className="ax-price-stage__orb ax-price-stage__orb--a" aria-hidden />
      <div className="ax-price-stage__orb ax-price-stage__orb--b" aria-hidden />

      <header className="ax-price-stage__intro">
        <p className="ax-pill"><IconPrice className="ax-pill-ico" /> Pricing</p>
        <h2 id="pricing-contact-title">Talk to us for a package that fits</h2>
        <p className="ax-lead">
          No public price list — we quote candidate, campus, and partner packages after a short conversation.
        </p>
      </header>

      <div className="ax-price-stage__panel">
        <div className="ax-price-stage__mail">
          <div className="ax-price-stage__mail-copy">
            <p className="ax-price-stage__eyebrow">Contact for pricing</p>
            <h3>Get a tailored quote</h3>
            <p>Share your role, campus size, or partnership model — we’ll reply with the right package.</p>
          </div>
          <a className="ax-price-stage__mail-btn" href={mailto}>
            <IconChat className="ax-price-stage__mail-ico" />
            <span>
              <strong>Email sales</strong>
              <small>{contactEmail}</small>
            </span>
          </a>
        </div>

        <div className="ax-price-stage__grid">
          {PRICING_AUDIENCES.map((item) => (
            <Link key={item.title} className="ax-price-audience" to={item.to}>
              <span className="ax-price-audience__title">{item.title}</span>
              <span className="ax-price-audience__text">{item.text}</span>
              <span className="ax-price-audience__cta">{item.cta} →</span>
            </Link>
          ))}
        </div>
      </div>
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
          <p className="ax-lead">Four steps from profile setup to tracked applications across your job sources.</p>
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

      {/* ─── Discovery + desktop agent ─── */}
      <section className="ax-sec ax-sec--agent ax-sec--tight" data-reveal id="auto_apply" aria-labelledby="agent-title">
        <div className="home-wrap ax-agent">
          <div className="ax-agent__glow" aria-hidden />
          <header className="ax-agent__intro">
            <p className="ax-pill"><IconDesktop className="ax-pill-ico" /> Discovery &amp; Desktop Agent</p>
            <h2 id="agent-title">Find roles across 10,000+ job sources — apply with control</h2>
            <p className="ax-lead">
              ApplyXAI searches a broad job catalogue and company career pages, then helps you prepare applications
              in your workspace. The desktop agent runs locally in Chrome so you stay signed in and watch every step.
            </p>
          </header>

          <div className="ax-agent__stage">
            <div className="ax-agent__copy">
              <div className="ax-agent__stat">
                <strong>10,000+</strong>
                <span>Job sources &amp; career pages in discovery</span>
              </div>
              <ul className="ax-agent__points">
                <li>
                  <IconSearch className="ax-agent__point-ico" />
                  <div>
                    <strong>Multi-source discovery</strong>
                    <p>Browse matched roles from boards, aggregators, and company sites — not a single network feed.</p>
                  </div>
                </li>
                <li>
                  <IconApply className="ax-agent__point-ico" />
                  <div>
                    <strong>Prepare before you submit</strong>
                    <p>Tailor resumes, fill answers once, and queue applications with score, caps, and skip rules.</p>
                  </div>
                </li>
                <li>
                  <IconDesktop className="ax-agent__point-ico" />
                  <div>
                    <strong>Desktop agent on your machine</strong>
                    <p>Runs where you already signed in. You can pause, dry-run, and keep passwords on your computer.</p>
                  </div>
                </li>
                <li>
                  <IconShield className="ax-agent__point-ico" />
                  <div>
                    <strong>Guarded automation</strong>
                    <p>Live external submit stays fail-closed until destinations are enabled and approved for your account.</p>
                  </div>
                </li>
              </ul>
              <div className="ax-agent__actions">
                <Link className="ax-btn" to="/register">Start discovering jobs</Link>
                <Link className="ax-btn ax-btn--ghost" to="/register">Get the desktop agent</Link>
              </div>
            </div>

            <div className="ax-agent__visual">
              <figure className="ax-agent__panel">
                <div className="ax-agent__panel-bar" aria-hidden>
                  <span /><span /><span />
                  <em>Job discovery</em>
                </div>
                <img
                  className="ax-agent__shot"
                  src="/desktop-agent-discovery.jpg"
                  alt="ApplyXAI job discovery across 10,000+ sources with match scores and filters"
                  width={960}
                  height={600}
                  loading="lazy"
                />
                <div className="ax-agent__chips" aria-hidden>
                  <span>Company sites</span>
                  <span>Job boards</span>
                  <span>Aggregators</span>
                  <span>Campus listings</span>
                </div>
              </figure>
            </div>
          </div>

          <div className="ax-agent__mini">
            <article>
              <IconSearch className="ax-mini-ico" />
              <strong>Match &amp; filter</strong>
              <p>Roles ranked to your brief — skip noise before you apply.</p>
            </article>
            <article>
              <IconControls className="ax-mini-ico" />
              <strong>Run controls</strong>
              <p>Daily caps, pause, and dry-run stay enforced on the agent.</p>
            </article>
            <article>
              <IconChart className="ax-mini-ico" />
              <strong>Full history</strong>
              <p>Track status and export your pipeline anytime.</p>
            </article>
          </div>
        </div>
      </section>

      {/* ─── Resume Studio ─── */}
      <section className="ax-sec ax-sec--resume ax-sec--tight" data-reveal id="resume" aria-labelledby="resume-title">
        <div className="home-wrap ax-resume">
          <div className="ax-resume__glow" aria-hidden />
          <header className="ax-resume__intro">
            <p className="ax-pill"><IconResume className="ax-pill-ico" /> Resume Studio</p>
            <h2 id="resume-title">One master resume. Job-ready versions when you need them.</h2>
            <p className="ax-lead">
              Upload once, keep your facts intact, and create tailored copies for each role —
              ATS-friendly formatting without inventing experience.
            </p>
          </header>

          <div className="ax-resume__stage">
            <figure className="ax-resume__panel">
              <div className="ax-resume__panel-bar" aria-hidden>
                <span /><span /><span />
                <em>Resume Studio</em>
              </div>
              <img
                className="ax-resume__shot"
                src="/resume-studio.jpg"
                alt="ApplyXAI Resume Studio with master resume sections, document preview, and JD match tips"
                width={960}
                height={600}
                loading="lazy"
              />
              <div className="ax-resume__chips" aria-hidden>
                <span>Master resume</span>
                <span>JD match</span>
                <span>ATS-friendly</span>
                <span>No invented facts</span>
              </div>
            </figure>

            <div className="ax-resume__copy">
              <ol className="ax-resume__steps">
                <li>
                  <span className="ax-resume__step-num">1</span>
                  <div>
                    <strong>Upload your master resume</strong>
                    <p>PDF or DOCX — your source of truth for skills, roles, and education.</p>
                  </div>
                </li>
                <li>
                  <span className="ax-resume__step-num">2</span>
                  <div>
                    <strong>Analyze the job description</strong>
                    <p>See keyword gaps and match signals against the role you’re targeting.</p>
                  </div>
                </li>
                <li>
                  <span className="ax-resume__step-num">3</span>
                  <div>
                    <strong>Tailor a job-specific copy</strong>
                    <p>Optional per-job versions that rephrase and reorder — never invent experience.</p>
                  </div>
                </li>
                <li>
                  <span className="ax-resume__step-num">4</span>
                  <div>
                    <strong>Use it in your applications</strong>
                    <p>Attach the right resume when you prepare and track applications in the workspace.</p>
                  </div>
                </li>
              </ol>
              <div className="ax-resume__actions">
                <Link className="ax-btn" to="/register">Open Resume Studio</Link>
                <a className="ax-btn ax-btn--ghost" href="#auto_apply">See discovery &amp; agent</a>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ─── Interview Prep ─── */}
      <section className="ax-sec ax-sec--interview ax-sec--tight" data-reveal id="interview" aria-labelledby="interview-title">
        <div className="home-wrap ax-iv">
          <div className="ax-iv__orb ax-iv__orb--a" aria-hidden />
          <div className="ax-iv__orb ax-iv__orb--b" aria-hidden />

          <header className="ax-iv__intro">
            <p className="ax-pill"><IconChat className="ax-pill-ico" /> Interview Prep</p>
            <h2 id="interview-title">Practice cold. Perform live.</h2>
            <p className="ax-lead">
              Rehearse with role-based mock rounds, then get discreet live coaching —
              prompts, STAR structure, and talking points when the real interview starts.
            </p>
          </header>

          <div className="ax-iv__stage">
            <figure className="ax-iv__visual">
              <div className="ax-iv__visual-bar" aria-hidden>
                <span className="ax-iv__live-dot" />
                <em>Interview workspace</em>
                <span className="ax-iv__visual-tags">
                  <i>Mock</i>
                  <i>Live</i>
                </span>
              </div>
              <img
                className="ax-iv__shot"
                src="/interview-prep.jpg"
                alt="ApplyXAI interview prep with mock questions and live coaching tips"
                width={960}
                height={600}
                loading="lazy"
              />
              <div className="ax-iv__float ax-iv__float--score" aria-hidden>
                <strong>Score</strong>
                <span>8.4 / 10</span>
              </div>
              <div className="ax-iv__float ax-iv__float--cue" aria-hidden>
                <strong>STAR cue</strong>
                <span>Situation → Action → Result</span>
              </div>
            </figure>

            <div className="ax-iv__panels">
              <article className="ax-iv__card ax-iv__card--mock">
                <div className="ax-iv__card-head">
                  <span className="ax-iv__badge">Mock</span>
                  <span className="ax-iv__pulse" aria-hidden />
                </div>
                <h3>Mock interviews</h3>
                <p>
                  Role-based practice rounds with AI questions, instant feedback, and scoring —
                  rehearse before recruiters reply.
                </p>
                <ul>
                  <li>Job-specific question sets from the role you’re targeting</li>
                  <li>Answer feedback on clarity, structure, and relevance</li>
                  <li>Repeat rounds until your delivery feels natural</li>
                  <li>Track scores so you know what improved</li>
                </ul>
                <Link className="ax-btn" to="/register">Start a mock interview</Link>
              </article>

              <article className="ax-iv__card ax-iv__card--live">
                <div className="ax-iv__card-head">
                  <span className="ax-iv__badge ax-iv__badge--live">
                    <span className="ax-iv__live-dot" aria-hidden /> Live
                  </span>
                </div>
                <h3>Live interview coaching</h3>
                <p>
                  Real-time coaching while you interview — discreet prompts and talking points
                  when it matters most.
                </p>
                <ul>
                  <li>Live prompts during the call without breaking flow</li>
                  <li>STAR-style answer cues when questions get open-ended</li>
                  <li>Talking points tied to the job and your resume</li>
                  <li>Follow-up notes after the session so you can improve</li>
                </ul>
                <Link className="ax-btn" to="/register">Enable live coaching</Link>
              </article>
            </div>
          </div>

          <div className="ax-iv__rail" aria-label="Interview prep highlights">
            <div className="ax-iv__rail-item">
              <strong>Before</strong>
              <span>Mock rounds for the exact role</span>
            </div>
            <div className="ax-iv__rail-item">
              <strong>During</strong>
              <span>Live cues &amp; structure help</span>
            </div>
            <div className="ax-iv__rail-item">
              <strong>After</strong>
              <span>Notes to refine next answers</span>
            </div>
          </div>
        </div>
      </section>

      {/* ─── Workspace tools (honest shipped capabilities) ─── */}
      <section className="ax-sec ax-sec--dark ax-sec--workspace" data-reveal aria-labelledby="workspace-title">
        <div className="home-wrap ax-work">
          <div className="ax-work__glow ax-work__glow--a" aria-hidden />
          <div className="ax-work__glow ax-work__glow--b" aria-hidden />

          <header className="ax-work__intro">
            <p className="ax-pill ax-pill--light"><IconSpark className="ax-pill-ico" /> Your workspace</p>
            <h2 id="workspace-title">Everything in one place — ready when you are</h2>
            <p>
              Real tools for discovery, resumes, applications, and interview prep. No fake placement numbers —
              just a clear workspace you control.
            </p>
            <div className="ax-work__cta-row">
              <Link className="ax-work__cta" to="/register">Open your free workspace</Link>
              <a className="ax-work__cta ax-work__cta--ghost" href="#features">See features</a>
            </div>
          </header>

          <div className="ax-work__grid">
            {WORKSPACE_TOOLS.map(({ Icon, title, text, tag }, i) => (
              <article key={title} className="ax-work-card" style={{ ["--i" as string]: i }}>
                <div className="ax-work-card__top">
                  <span className="ax-work-card__icon" aria-hidden><Icon /></span>
                  <span className="ax-work-card__tag">{tag}</span>
                </div>
                <h3>{title}</h3>
                <p>{text}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ─── Pricing (contact only — no public packages) ─── */}
      <section className="ax-sec ax-sec--pricing ax-sec--tight" data-reveal id="pricing" aria-labelledby="pricing-contact-title">
        <div className="home-wrap">
          <MarketingPricing contactEmail={contact} />
        </div>
      </section>

      {/* ─── FAQ ─── */}
      <section className="ax-sec ax-sec--faq ax-sec--tight" data-reveal id="faq" aria-labelledby="faq-title">
        <div className="home-wrap ax-faq">
          <div className="ax-faq__glow" aria-hidden />
          <header className="ax-faq__intro">
            <p className="ax-pill"><IconFaq className="ax-pill-ico" /> FAQ</p>
            <h2 id="faq-title">Straight answers before you start</h2>
            <p className="ax-lead">
              Discovery, resumes, the desktop agent, interview prep, privacy, and pricing —
              without the hype.
            </p>
            <div className="ax-faq__topics" aria-hidden>
              <span>Discovery</span>
              <span>Agent</span>
              <span>Resumes</span>
              <span>Interviews</span>
              <span>Privacy</span>
              <span>Pricing</span>
            </div>
            <p className="ax-faq__cta">
              Still stuck?{" "}
              <a href={`mailto:${contact}?subject=${encodeURIComponent("ApplyXAI question")}`}>{contact}</a>
            </p>
          </header>

          <div className="ax-faq__list">
            {MARKETING_FAQ.map(({ question, answer }, i) => (
              <details key={question} className="ax-faq__item" open={i === 0}>
                <summary>
                  <span className="ax-faq__num">{String(i + 1).padStart(2, "0")}</span>
                  <span className="ax-faq__q">{question}</span>
                  <span className="ax-faq__toggle" aria-hidden />
                </summary>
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
