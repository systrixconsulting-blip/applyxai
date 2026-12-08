import type { CSSProperties, ReactNode } from "react";
import { Link } from "react-router-dom";
import { cx } from "../../components/ui";
import { publicWebsiteUrl } from "../../lib/config";
import { isDesktopApp } from "../../lib/desktop";
import { instituteThemeStyle } from "../../lib/instituteThemes";
import type { CampusLoginBrand } from "../../types";

export type AuthHighlight = { title: string; description: string };

export type AuthPageTone = "default" | "institute" | "partner" | "campus";

export type AuthRegisterTab = "candidate" | "institute" | "partner";

export function AuthRegisterTabs({ active }: { active: AuthRegisterTab }) {
  const tabs: { id: AuthRegisterTab; label: string; hint: string; to: string }[] = [
    { id: "candidate", label: "Job seeker", hint: "LinkedIn apply", to: "/register" },
    { id: "institute", label: "Institute", hint: "Campus seats", to: "/register/institute" },
    { id: "partner", label: "Partner", hint: "Referrals", to: "/register/partner" },
  ];
  return (
    <nav className="ax-login__tabs" aria-label="Account type">
      {tabs.map((tab) => (
        <Link
          key={tab.id}
          to={tab.to}
          className={cx("ax-login__tab", active === tab.id && "is-active")}
          aria-current={active === tab.id ? "page" : undefined}
        >
          <strong>{tab.label}</strong>
          <span>{tab.hint}</span>
        </Link>
      ))}
    </nav>
  );
}

function CampusBrandMark({ brand }: { brand: CampusLoginBrand }) {
  const name = brand.display_name.trim() || "Campus";
  if (brand.logo_url) {
    return <img src={brand.logo_url} alt="" className="ax-login__campus-logo" />;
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
  trustSub = "LinkedIn Easy Apply, Naukri when enabled",
  cardHeadingId,
  cardTitle,
  cardSubtitle,
  registerTabs,
  wideCard,
  compact = false,
  children,
  footer,
}: AuthPageLayoutProps) {
  const campus = Boolean(campusBrand?.display_name);
  const effectiveTone: AuthPageTone = campus ? "campus" : tone;
  const themeStyle = campus ? instituteThemeStyle(campusBrand?.theme) : undefined;

  return (
    <div
      className={cx("ax-login", effectiveTone !== "default" && `ax-login--${effectiveTone}`, compact && "ax-login--compact")}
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
            {campusBrand ? (
              <p className="ax-login__powered">
                Powered by{" "}
                <a href="https://applyxai.com" target="_blank" rel="noopener noreferrer">
                  ApplyXAI
                </a>
              </p>
            ) : null}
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
