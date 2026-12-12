import { Link } from "react-router-dom";
import {
  FeatureGlyph,
  IconApply,
  IconChart,
  IconChat,
  IconPath,
  IconResume,
  IconSearch,
  IconSpark,
} from "../../features/marketing/LandingIcons";
import { useMarketingReveal } from "../../hooks/useMarketingReveal";

const FEATURES = [
  { icon: "filter", title: "AI Job Discovery", text: "Find relevant jobs from thousands of companies using LinkedIn filters you already know.", tone: 1 },
  { icon: "file-text", title: "Resume Builder", text: "Create ATS-friendly, job-specific resumes from your master resume — without inventing facts.", tone: 2 },
  { icon: "bot", title: "Guided Apply", text: "Prepare applications in your workspace. Live auto-submit stays off until destinations are enabled and approved.", tone: 3 },
  { icon: "bar-chart", title: "Application Tracking", text: "Track status, responses, and next steps. Export the full history to CSV anytime.", tone: 4 },
  { icon: "skip", title: "Smart Skipping", text: "Skip roles with words you don't want, companies to avoid, or jobs that won't sponsor a visa.", tone: 5 },
  { icon: "shield", title: "AI Insights", text: "Get suggestions to improve your chances — match scores, keyword gaps, and tailoring tips.", tone: 6 },
] as const;

const HOW_STEPS = [
  { Icon: IconResume, num: "1", title: "Build Your Profile", text: "Add your details, upload a resume, and answer common screening questions once." },
  { Icon: IconSearch, num: "2", title: "Discover Jobs", text: "Search and match roles from configured sources based on your preferences." },
  { Icon: IconApply, num: "3", title: "Prepare applications", text: "Generate tailored resumes and cover letters, then queue applications for review." },
  { Icon: IconChart, num: "4", title: "Track progress", text: "Monitor application status and practice interviews before callbacks." },
] as const;

function PrimaryCta({ href, className, children }: { href: string; className: string; children: string }) {
  if (href.startsWith("/")) return <Link className={className} to={href}>{children}</Link>;
  return <a className={className} href={href}>{children}</a>;
}

function PrimaryCtaRow({
  campusName,
  ctaHref,
  ctaLabel,
}: {
  campusName: string;
  ctaHref: string;
  ctaLabel: string;
}) {
  const startLabel = ctaLabel.trim() || "Sign in";
  return (
    <section className="ax-sec ax-sec--final" data-reveal>
      <div className="home-wrap">
        <div className="ax-final-band ax-final-band--campus">
          <div className="ax-final-band__visual" aria-hidden>
            <img src="/interview-prep.jpg" alt="" width={220} height={140} loading="lazy" />
            <img src="/mascot.png" alt="" width={56} height={56} className="ax-final-mascot" />
          </div>
          <div className="ax-final-band__copy">
            <h2>Ready to get started with {campusName}?</h2>
            <p>
              Join {campusName}, upload a resume, connect the agent, and start your first run.
            </p>
          </div>
          <div className="ax-final-btns">
            <PrimaryCta href={ctaHref} className="ax-btn">{startLabel}</PrimaryCta>
            <a className="ax-btn ax-btn--ghost" href="#how">How it works</a>
          </div>
        </div>
      </div>
    </section>
  );
}

/** Marketing platform sections shared with applyxai.com, for campus tenant sites. */
export function CampusPlatformSections({
  campusName,
  ctaHref,
  ctaLabel,
  finalCta = false,
}: {
  campusName: string;
  ctaHref: string;
  ctaLabel: string;
  /** When true, only render the closing CTA band. */
  finalCta?: boolean;
}) {
  useMarketingReveal([campusName, finalCta]);
  const startLabel = ctaLabel.trim() || "Sign in";

  if (finalCta) {
    return (
      <div className="ax-home">
        <PrimaryCtaRow campusName={campusName} ctaHref={ctaHref} ctaLabel={ctaLabel} />
      </div>
    );
  }

  return (
    <div className="ax-home">
      <section className="ax-sec ax-sec--features" data-reveal id="features">
        <div className="home-wrap ax-sec-head ax-sec-head--compact">
          <p className="ax-pill"><IconSpark className="ax-pill-ico" /> Features</p>
          <h2>Everything you need to land your next job</h2>
          <p className="ax-lead">
            Discovery, resume tailoring, Easy Apply, and tracking — in one workspace for {campusName} students.
          </p>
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

      <section className="ax-sec ax-sec--white ax-sec--tight" data-reveal id="how">
        <div className="home-wrap ax-sec-head ax-sec-head--compact">
          <p className="ax-pill"><IconPath className="ax-pill-ico" /> Process</p>
          <h2>How {campusName} works</h2>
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

      <section className="ax-sec ax-sec--interview ax-sec--tight" data-reveal id="interview" aria-labelledby="campus-interview-title">
        <div className="home-wrap ax-iv">
          <div className="ax-iv__orb ax-iv__orb--a" aria-hidden />
          <div className="ax-iv__orb ax-iv__orb--b" aria-hidden />

          <header className="ax-iv__intro">
            <p className="ax-pill"><IconChat className="ax-pill-ico" /> Interview Prep</p>
            <h2 id="campus-interview-title">Mock interviews &amp; live coaching</h2>
            <p className="ax-lead">
              Practice before callbacks, then get live support when the real interview starts.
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
                alt={`${campusName} interview prep with mock questions and live coaching tips`}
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
                <PrimaryCta href={ctaHref} className="ax-btn">{startLabel}</PrimaryCta>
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
                <Link className="ax-btn" to="/register">Create a student account</Link>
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

    </div>
  );
}

export function CampusFinalCta(props: { campusName: string; ctaHref: string; ctaLabel: string }) {
  return <CampusPlatformSections {...props} finalCta />;
}
