import { useState, type CSSProperties, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { cx } from "../../components/ui";
import { publicWebsiteUrl } from "../../lib/config";
import { isDesktopApp } from "../../lib/desktop";
import { instituteThemeStyle } from "../../lib/instituteThemes";
import type { CampusLoginBrand } from "../../types";

export type AuthHighlight = { title: string; description: string };

export type AuthPageTone = "default" | "institute" | "partner" | "campus";

export type AuthRegisterTab = "candidate" | "institute";

export function AuthRegisterTabs({ active }: { active: AuthRegisterTab }) {
  const tabs: { id: AuthRegisterTab; label: string; to: string }[] = [
    { id: "candidate", label: "Job seeker", to: "/register" },
    { id: "institute", label: "Institute", to: "/register/institute" },
  ];
  return (
    <nav className="ax-login__tabs ax-login__tabs--two" aria-label="Account type">
      {tabs.map((tab) => (
        <Link
          key={tab.id}
          to={tab.to}
          className={cx("ax-login__tab", active === tab.id && "is-active")}
          aria-current={active === tab.id ? "page" : undefined}
        >
          <strong>{tab.label}</strong>
        </Link>
      ))}
    </nav>
  );
}

function CampusBrandMark({ brand }: { brand: CampusLoginBrand }) {
  const name = brand.display_name.trim() || "Campus";
  const [logoFailed, setLogoFailed] = useState(false);
  const src = (brand.logo_url || "").trim();
  if (src && !logoFailed) {
    return (
      <img
        src={src}
        alt={name}
        className="ax-login__campus-logo"
        onError={() => setLogoFailed(true)}
      />
    );
  }
  const monogram = name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("") || "C";
  return (
    <span className="ax-login__campus-monogram" aria-hidden>
      {monogram}
    </span>
  );
}

export type AuthPageLayoutProps = {
  tone?: AuthPageTone;
  campusBrand?: CampusLoginBrand | null;
  storyAriaLabel: string;
  kicker: ReactNode;
  storyTitle: string;
  storyLead: string;
  highlights: AuthHighlight[];
  showLinkedInTrust?: boolean;
  trustLabel?: string;
  trustSub?: string;
  cardHeadingId: string;
  cardTitle: string;
  cardSubtitle?: ReactNode;
  registerTabs?: AuthRegisterTab;
  wideCard?: boolean;
  /** Desktop app: single centered card, no marketing story column */
  compact?: boolean;
  /** Tighter register card + story spacing (institute/partner signup). */
  dense?: boolean;
  children: ReactNode;
  footer?: ReactNode;
};

export function AuthPageLayout({
  tone = "default",
  campusBrand = null,
  storyAriaLabel,
  kicker,
  storyTitle,
  storyLead,
  highlights,
  showLinkedInTrust = true,
  trustLabel = "Local sign-in",
  trustSub = "AI-powered apply · Naukri when enabled",
  cardHeadingId,
  cardTitle,
  cardSubtitle,
  registerTabs,
  wideCard,
  compact = false,
  dense = false,
  children,
  footer,
}: AuthPageLayoutProps) {
  const campus = Boolean(campusBrand?.display_name);
  const effectiveTone: AuthPageTone = campus ? "campus" : tone;
  const themeStyle = campus ? instituteThemeStyle(campusBrand?.theme, campusBrand?.theme_accent) : undefined;

  return (
    <div
      className={cx(
        "ax-login",
        effectiveTone !== "default" && `ax-login--${effectiveTone}`,
        compact && "ax-login--compact",
        dense && "ax-login--dense",
      )}
      data-tone={effectiveTone}
      style={themeStyle as CSSProperties | undefined}
    >
      <div className="ax-login__backdrop" aria-hidden="true">
        <span className="ax-login__mesh" />
        <span className="ax-login__beam" />
        <span className="ax-login__orb ax-login__orb-a" />
        <span className="ax-login__orb ax-login__orb-b" />
        <span className="ax-login__orb ax-login__orb-c" />
      </div>

      <div className="ax-login__main">
        {!compact && (
        <section className="ax-login__story" aria-label={storyAriaLabel}>
          {campusBrand ? (
            <div className="ax-login__campus-hero">
              <CampusBrandMark brand={campusBrand} />
              <p className="ax-login__story-kicker">{kicker}</p>
            </div>
          ) : (
            <p className="ax-login__story-kicker">{kicker}</p>
          )}
          <h1 className="ax-login__story-title">{storyTitle}</h1>
          <p className="ax-login__story-lead">{storyLead}</p>
          <ul className="ax-login__highlights">
            {highlights.map((item) => (
              <li key={item.title}>
                <strong>{item.title}</strong>
                <span>{item.description}</span>
              </li>
            ))}
          </ul>
          {(showLinkedInTrust || trustLabel) && (
            <div className="ax-login__trust">
              {showLinkedInTrust ? (
                <img src="/sources/linkedin.svg" alt="" width={32} height={32} />
              ) : campusBrand ? (
                <CampusBrandMark brand={campusBrand} />
              ) : (
                <span className="ax-login__trust-mark" aria-hidden />
              )}
              <div>
                <strong>{trustLabel}</strong>
                <span>{trustSub}</span>
              </div>
            </div>
          )}
        </section>
        )}

        <section className="ax-login__panel" aria-labelledby={cardHeadingId}>
          <div className={cx("ax-login__card", wideCard && "ax-login__card--wide")}>
            <div className="ax-login__card-glow" aria-hidden="true" />
            {registerTabs && <AuthRegisterTabs active={registerTabs} />}
            {campusBrand && compact ? (
              <div className="ax-login__campus-card-brand">
                <CampusBrandMark brand={campusBrand} />
                <p className="ax-login__campus-card-name">{campusBrand.display_name}</p>
              </div>
            ) : null}
            {!campusBrand && compact ? (
              <div className="ax-login__card-brand-default" aria-hidden="true">
                <span className="ax-login__card-brand-mark">AX</span>
              </div>
            ) : null}
            <div className="ax-login__card-head">
              <h2 id={cardHeadingId}>{cardTitle}</h2>
              {cardSubtitle && <div className="ax-login__card-sub">{cardSubtitle}</div>}
            </div>
            {children}
            {footer}
          </div>
        </section>
      </div>
    </div>
  );
}

export function AuthLegalLinks() {
  if (isDesktopApp) {
    const base = publicWebsiteUrl().replace(/\/$/, "");
    return (
      <p className="ax-login__legal">
        By continuing you agree to our{" "}
        <a href={`${base}/terms`} target="_blank" rel="noopener noreferrer" className="ax-login__link">
          Terms
        </a>{" "}
        and{" "}
        <a href={`${base}/privacy`} target="_blank" rel="noopener noreferrer" className="ax-login__link">
          Privacy Policy
        </a>
        .
      </p>
    );
  }
  return (
    <p className="ax-login__legal">
      By continuing you agree to our{" "}
      <Link to="/terms" className="ax-login__link">
        Terms
      </Link>{" "}
      and{" "}
      <Link to="/privacy" className="ax-login__link">
        Privacy Policy
      </Link>
      .
    </p>
  );
}
