import { Link } from "react-router-dom";
import {
  FeatureGlyph,
  IconChat,
  IconPath,
  IconSpark,
} from "../../features/marketing/LandingIcons";
import { useMarketingReveal } from "../../hooks/useMarketingReveal";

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
            <Link className="ax-btn ax-btn--ghost" to="/how">How it works</Link>
          </div>
        </div>
      </div>
    </section>
  );
}

/** Marketing platform sections shared with applyxai.com, for campus tenant sites. */
export type CampusPlatformCopy = {
  featuresTitle?: string;
  featuresEyebrow?: string;
  featuresBody?: string;
  features?: { title: string; body: string; icon: string }[];
  howTitle?: string;
  howEyebrow?: string;
  howBody?: string;
  howSteps?: { title: string; body: string; icon: string; image: string }[];
  interviewTitle?: string;
  interviewEyebrow?: string;
  interviewBody?: string;
  interviewImage?: string;
  interviewVisualLabel?: string;
  interviewMockTitle?: string;
  interviewMockBody?: string;
  interviewMockPoints?: string[];
  interviewLiveTitle?: string;
  interviewLiveBody?: string;
  interviewLivePoints?: string[];
  interviewHighlights?: { label: string; text: string }[];
};

export function CampusPlatformSections({
  campusName,
  ctaHref,
  ctaLabel,
  finalCta = false,
  showFeatures = true,
  showHow = true,
  showInterview = true,
  copy,
}: {
  campusName: string;
  ctaHref: string;
  ctaLabel: string;
  /** When true, only render the closing CTA band. */
  finalCta?: boolean;
  showFeatures?: boolean;
  showHow?: boolean;
  showInterview?: boolean;
  copy?: CampusPlatformCopy;
}) {
  useMarketingReveal([campusName, finalCta]);

  if (finalCta) {
    return (
      <div className="ax-home">
        <PrimaryCtaRow campusName={campusName} ctaHref={ctaHref} ctaLabel={ctaLabel} />
      </div>
    );
  }

  const featuresTitle = copy?.featuresTitle?.trim() || "";
  const featuresEyebrow = copy?.featuresEyebrow?.trim() || "";
  const featuresBody = copy?.featuresBody?.trim() || "";
  const featureItems = (copy?.features || []).filter((row) => row.title.trim() || row.body.trim());
  const featuresVisible = showFeatures && Boolean(featuresTitle || featuresEyebrow || featuresBody || featureItems.length);
  const howTitle = copy?.howTitle?.trim() || "";
  const howEyebrow = copy?.howEyebrow?.trim() || "";
  const howBody = copy?.howBody?.trim() || "";
  const howSteps = (copy?.howSteps || []).filter((row) => row.title.trim() || row.body.trim() || row.image.trim());
  const howVisible = showHow && Boolean(howTitle || howEyebrow || howBody || howSteps.length);
  const interviewTitle = copy?.interviewTitle?.trim() || "";
  const interviewEyebrow = copy?.interviewEyebrow?.trim() || "";
  const interviewBody = copy?.interviewBody?.trim() || "";
  const interviewImage = copy?.interviewImage?.trim() || "/interview-prep.jpg";
  const interviewVisualLabel = copy?.interviewVisualLabel?.trim() || "";
  const mockTitle = copy?.interviewMockTitle?.trim() || "";
  const mockBody = copy?.interviewMockBody?.trim() || "";
  const mockPoints = (copy?.interviewMockPoints || []).map((p) => p.trim()).filter(Boolean);
  const liveTitle = copy?.interviewLiveTitle?.trim() || "";
  const liveBody = copy?.interviewLiveBody?.trim() || "";
  const livePoints = (copy?.interviewLivePoints || []).map((p) => p.trim()).filter(Boolean);
  const highlights = (copy?.interviewHighlights || []).filter((row) => row.label.trim() || row.text.trim());
  const mockVisible = Boolean(mockTitle || mockBody || mockPoints.length);
  const liveVisible = Boolean(liveTitle || liveBody || livePoints.length);
  const interviewVisible = showInterview && Boolean(
    interviewTitle
    || interviewEyebrow
    || interviewBody
    || interviewImage
    || interviewVisualLabel
    || mockVisible
    || liveVisible
    || highlights.length,
  );

  return (
    <div className="ax-home">
      {featuresVisible ? (
      <section className="ax-sec ax-sec--features" data-reveal id="features">
        <div className="home-wrap ax-sec-head ax-sec-head--compact">
          {featuresEyebrow || featuresTitle ? (
            <p className="ax-pill"><IconSpark className="ax-pill-ico" /> {featuresEyebrow || "Features"}</p>
          ) : null}
          {featuresTitle ? <h2>{featuresTitle}</h2> : null}
          {featuresBody ? <p className="ax-lead">{featuresBody}</p> : null}
        </div>
        {featureItems.length ? (
        <div className="home-wrap">
          <div className="ax-feat-bento">
            {featureItems.map(({ icon, title, body }, i) => (
              <article
                key={`${title}-${i}`}
                className={`ax-feat-card ${i < 2 ? "ax-feat-card--wide" : ""}`}
                style={{ ["--i" as string]: i }}
              >
                <FeatureGlyph kind={icon || "bot"} className={`ax-feat-ico ax-t${(i % 6) + 1}`} />
                <div className="ax-feat-body">
                  {title ? <strong>{title}</strong> : null}
                  {body ? <p>{body}</p> : null}
                </div>
              </article>
            ))}
          </div>
        </div>
        ) : null}
      </section>
      ) : null}

      {howVisible ? (
      <section className="ax-sec ax-sec--white ax-sec--tight" data-reveal id="how">
        <div className="home-wrap ax-sec-head ax-sec-head--compact">
          {howEyebrow || howTitle ? (
            <p className="ax-pill"><IconPath className="ax-pill-ico" /> {howEyebrow || "Process"}</p>
          ) : null}
          {howTitle ? <h2>{howTitle}</h2> : null}
          {howBody ? <p className="ax-lead">{howBody}</p> : null}
        </div>
        {howSteps.length ? (
        <div className="home-wrap">
          <ol className="ax-how-rail">
            {howSteps.map(({ title, body, icon, image }, i) => (
              <li key={`${title}-${i}`} style={{ ["--i" as string]: i }}>
                <span className="ax-how-num" aria-hidden>{String(i + 1).padStart(1, "0")}</span>
                {image ? (
                  <span className="ax-how-ico ax-how-ico--image" aria-hidden>
                    <img src={image} alt="" loading="lazy" />
                  </span>
                ) : (
                  <span className="ax-how-ico" aria-hidden>
                    <FeatureGlyph kind={icon || "bot"} />
                  </span>
                )}
                {title ? <strong>{title}</strong> : null}
                {body ? <p>{body}</p> : null}
              </li>
            ))}
          </ol>
        </div>
        ) : null}
      </section>
      ) : null}

      {interviewVisible ? (
      <section className="ax-sec ax-sec--interview ax-sec--tight" data-reveal id="interview" aria-labelledby="campus-interview-title">
        <div className="home-wrap ax-iv">
          <div className="ax-iv__orb ax-iv__orb--a" aria-hidden />
          <div className="ax-iv__orb ax-iv__orb--b" aria-hidden />

          {(interviewEyebrow || interviewTitle || interviewBody) ? (
          <header className="ax-iv__intro">
            {interviewEyebrow || interviewTitle ? (
              <p className="ax-pill"><IconChat className="ax-pill-ico" /> {interviewEyebrow || "Interview Prep"}</p>
            ) : null}
            {interviewTitle ? <h2 id="campus-interview-title">{interviewTitle}</h2> : null}
            {interviewBody ? <p className="ax-lead">{interviewBody}</p> : null}
          </header>
          ) : null}

          {(interviewImage || mockVisible || liveVisible) ? (
          <div className="ax-iv__stage">
            {interviewImage || interviewVisualLabel ? (
            <figure className="ax-iv__visual">
              <div className="ax-iv__visual-bar" aria-hidden>
                <span className="ax-iv__live-dot" />
                <em>{interviewVisualLabel || "Interview workspace"}</em>
                <span className="ax-iv__visual-tags">
                  {mockVisible ? <i>Mock</i> : null}
                  {liveVisible ? <i>Live</i> : null}
                </span>
              </div>
              {interviewImage ? (
                <img
                  className="ax-iv__shot"
                  src={interviewImage}
                  alt={`${campusName} interview prep`}
                  width={960}
                  height={540}
                  loading="lazy"
                />
              ) : null}
            </figure>
            ) : null}

            {(mockVisible || liveVisible) ? (
            <div className="ax-iv__panels">
              {mockVisible ? (
              <article className="ax-iv__card ax-iv__card--mock">
                <div className="ax-iv__card-head">
                  <span className="ax-iv__badge">Mock</span>
                  <span className="ax-iv__pulse" aria-hidden />
                </div>
                {mockTitle ? <h3>{mockTitle}</h3> : null}
                {mockBody ? <p>{mockBody}</p> : null}
                {mockPoints.length ? (
                  <ul>
                    {mockPoints.slice(0, 3).map((point) => <li key={point}>{point}</li>)}
                  </ul>
                ) : null}
              </article>
              ) : null}

              {liveVisible ? (
              <article className="ax-iv__card ax-iv__card--live">
                <div className="ax-iv__card-head">
                  <span className="ax-iv__badge ax-iv__badge--live">
                    <span className="ax-iv__live-dot" aria-hidden /> Live
                  </span>
                </div>
                {liveTitle ? <h3>{liveTitle}</h3> : null}
                {liveBody ? <p>{liveBody}</p> : null}
                {livePoints.length ? (
                  <ul>
                    {livePoints.slice(0, 3).map((point) => <li key={point}>{point}</li>)}
                  </ul>
                ) : null}
              </article>
              ) : null}
            </div>
            ) : null}
          </div>
          ) : null}

          {highlights.length ? (
          <div className="ax-iv__rail" aria-label="Interview prep highlights">
            {highlights.slice(0, 3).map((row, index) => (
              <div key={`${row.label}-${index}`} className="ax-iv__rail-item">
                {row.label ? <strong>{row.label}</strong> : null}
                {row.text ? <span>{row.text}</span> : null}
              </div>
            ))}
          </div>
          ) : null}
        </div>
      </section>
      ) : null}

    </div>
  );
}

export function CampusFinalCta(props: { campusName: string; ctaHref: string; ctaLabel: string }) {
  return <CampusPlatformSections {...props} finalCta />;
}
