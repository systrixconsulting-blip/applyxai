import { Eye, EyeOff, GraduationCap, Headset } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Alert, Button } from "../../components/ui";
import { isDesktopApp } from "../../lib/desktop";
import { instituteThemeStyle } from "../../lib/instituteThemes";
import type { CampusLoginBrand } from "../../types";
import { AuthLegalLinks } from "./AuthPageLayout";
import { CareerLoginArt } from "./CareerLoginArt";

const REMEMBER_KEY = "ax.login.rememberEmail";

export type LoginScreenProps = {
  email: string;
  onEmailChange: (value: string) => void;
  onEmailBlur?: () => void;
  password: string;
  onPasswordChange: (value: string) => void;
  onSubmit: (e: FormEvent) => void;
  loading: boolean;
  registerTo: string;
  showResetSuccess: boolean;
  showVerifiedSuccess: boolean;
  showRegisteredSuccess: boolean;
  errorMessage: ReactNode;
  notVerified: boolean;
  resent: boolean;
  onResendVerification: () => void;
  resendPending: boolean;
  twoFactorStep?: boolean;
  totpCode?: string;
  onTotpCodeChange?: (value: string) => void;
  onBackFromTwoFactor?: () => void;
  twoFactorError?: ReactNode;
  campusBrand?: CampusLoginBrand | null;
};

function shortBrandName(name: string): string {
  const cleaned = name.replace(/\s*\|\s*.+$/, "").trim();
  return cleaned || name.trim();
}

function BrandMark({
  name,
  logoUrl,
  fallback,
  onLogoState,
}: {
  name: string;
  logoUrl?: string;
  fallback: "institute" | "applyxai";
  onLogoState?: (showing: boolean) => void;
}) {
  const [logoFailed, setLogoFailed] = useState(false);
  const src = (logoUrl || "").trim();
  const showLogo = Boolean(src) && !logoFailed;
  useEffect(() => {
    onLogoState?.(showLogo);
  }, [showLogo, onLogoState]);
  if (showLogo) {
    return (
      <img
        src={src}
        alt={name}
        className="ax-career-login__mark-img"
        onError={() => setLogoFailed(true)}
      />
    );
  }
  if (fallback === "applyxai") {
    return (
      <span className="ax-career-login__mark-ax" aria-hidden>
        <span>X</span>
      </span>
    );
  }
  const mono = name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("") || "IN";
  return (
    <span className="ax-career-login__mark-crest" aria-hidden>
      <GraduationCap size={18} />
      <span>{mono}</span>
    </span>
  );
}

export function LoginScreen(props: LoginScreenProps) {
  const {
    email,
    onEmailChange,
    onEmailBlur,
    password,
    onPasswordChange,
    onSubmit,
    loading,
    registerTo,
    showResetSuccess,
    showVerifiedSuccess,
    showRegisteredSuccess,
    errorMessage,
    notVerified,
    resent,
    onResendVerification,
    resendPending,
    twoFactorStep = false,
    totpCode = "",
    onTotpCodeChange,
    onBackFromTwoFactor,
    twoFactorError,
    campusBrand = null,
  } = props;
  const [showPassword, setShowPassword] = useState(false);
  const [remember, setRemember] = useState(false);
  const [instituteLogoShowing, setInstituteLogoShowing] = useState(false);
  const canSubmit = twoFactorStep ? totpCode.trim().length >= 6 : Boolean(email.trim() && password);
  const campus = Boolean(campusBrand?.display_name);
  const instituteName = campusBrand?.display_name?.trim() || "Your Institute";
  const support = campusBrand?.support_email?.trim() || "";
  const hidePlatform = Boolean(campusBrand?.hide_platform_name);
  const themeStyle = campus ? instituteThemeStyle(campusBrand?.theme, campusBrand?.theme_accent) : undefined;

  useEffect(() => {
    try {
      const saved = localStorage.getItem(REMEMBER_KEY);
      if (saved) {
        setRemember(true);
        if (!email) onEmailChange(saved);
      }
    } catch {
      /* ignore */
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- restore once on mount
  }, []);

  const submit = (e: FormEvent) => {
    try {
      if (remember && email.trim()) localStorage.setItem(REMEMBER_KEY, email.trim());
      else localStorage.removeItem(REMEMBER_KEY);
    } catch {
      /* ignore */
    }
    onSubmit(e);
  };

  return (
    <div
      className={`ax-career-login${isDesktopApp ? " ax-career-login--desktop" : ""}`}
      style={themeStyle}
      data-campus={campus ? "1" : "0"}
    >
      <aside className="ax-career-login__hero" aria-label="Career workspace">
        <div className="ax-career-login__hero-inner">
          <p className="ax-career-login__badge">
            <GraduationCap size={14} aria-hidden />
            {campus ? `${instituteName} Career Partner` : "Institute Career Partner"}
          </p>
          <h1 className="ax-career-login__headline">
            Your career starts <em>here.</em>
          </h1>
          <p className="ax-career-login__lead">
            AI-powered job discovery and career support, built for your future.
          </p>
          <CareerLoginArt />
        </div>
      </aside>

      <section className="ax-career-login__panel" aria-labelledby="ax-login-heading">
        <div className="ax-career-login__panel-inner">
          <div className="ax-career-login__brands">
            <div className={`ax-career-login__brand${instituteLogoShowing ? " ax-career-login__brand--logo" : ""}`}>
              <BrandMark
                name={instituteName}
                logoUrl={campusBrand?.logo_url}
                fallback="institute"
                onLogoState={setInstituteLogoShowing}
              />
              {instituteLogoShowing ? (
                <span className="sr-only">{instituteName}</span>
              ) : (
                <span className="ax-career-login__brand-name">
                  {campus ? shortBrandName(instituteName) : "Your Institute"}
                </span>
              )}
            </div>
            {!hidePlatform ? (
              <>
                <span className="ax-career-login__brand-divider" aria-hidden />
                <div className="ax-career-login__brand">
                  <BrandMark name="ApplyXAI" fallback="applyxai" />
                  <span className="ax-career-login__brand-name">
                    Apply<span>XAI</span>
                  </span>
                </div>
              </>
            ) : null}
          </div>

          <div className="ax-career-login__head">
            <h2 id="ax-login-heading">Welcome back</h2>
            <p>
              {twoFactorStep
                ? "Enter your authenticator code to continue."
                : "Sign in to your career workspace"}
            </p>
          </div>

          <form className="ax-career-login__form" onSubmit={submit} noValidate>
            {showResetSuccess && <Alert kind="success">Password updated. Log in with your new password.</Alert>}
            {showVerifiedSuccess && <Alert kind="success">Email verified. You can log in now.</Alert>}
            {showRegisteredSuccess && <Alert kind="success">Your account is ready. Log in to get started.</Alert>}
            {twoFactorError && <Alert kind="error">{twoFactorError}</Alert>}
            {errorMessage && !notVerified && !twoFactorStep && <Alert kind="error">{errorMessage}</Alert>}
            {notVerified && (
              <Alert kind="info">
                Please verify your email first. Check your inbox for the link.{" "}
                {resent ? (
                  <strong>We&apos;ve sent a new link.</strong>
                ) : (
                  <button
                    type="button"
                    className="ax-career-login__text-btn"
                    onClick={onResendVerification}
                    disabled={resendPending}
                  >
                    Send a new link
                  </button>
                )}
              </Alert>
            )}

            {twoFactorStep ? (
              <label className="ax-career-login__field">
                <span className="ax-career-login__label">Authenticator code</span>
                <input
                  type="text"
                  name="totp"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  required
                  value={totpCode}
                  onChange={(e) => onTotpCodeChange?.(e.target.value)}
                  placeholder="123456"
                  className="ax-career-login__input"
                />
              </label>
            ) : (
              <>
                <label className="ax-career-login__field" htmlFor="ax-login-email">
                  <span className="ax-career-login__label">Email or Student ID</span>
                  <input
                    id="ax-login-email"
                    type="email"
                    name="email"
                    autoComplete="email"
                    required
                    aria-label="Email"
                    value={email}
                    onChange={(e) => onEmailChange(e.target.value)}
                    onBlur={() => onEmailBlur?.()}
                    placeholder="Enter your email or student ID"
                    className="ax-career-login__input"
                  />
                </label>

                <label className="ax-career-login__field" htmlFor="ax-login-password">
                  <span className="ax-career-login__label">Password</span>
                  <span className="ax-career-login__password-wrap">
                    <input
                      id="ax-login-password"
                      type={showPassword ? "text" : "password"}
                      name="password"
                      autoComplete="current-password"
                      required
                      aria-label="Password"
                      value={password}
                      onChange={(e) => onPasswordChange(e.target.value)}
                      placeholder="Enter your password"
                      className="ax-career-login__input"
                    />
                    <button
                      type="button"
                      className="ax-career-login__reveal"
                      onClick={() => setShowPassword((v) => !v)}
                      aria-label={showPassword ? "Hide password" : "Show password"}
                    >
                      {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                    </button>
                  </span>
                </label>

                <div className="ax-career-login__row">
                  <label className="ax-career-login__remember">
                    <input
                      type="checkbox"
                      checked={remember}
                      onChange={(e) => setRemember(e.target.checked)}
                    />
                    <span>Remember me</span>
                  </label>
                  <Link to="/forgot-password" className="ax-career-login__forgot">
                    Forgot password?
                  </Link>
                </div>
              </>
            )}

            {twoFactorStep && onBackFromTwoFactor ? (
              <button type="button" className="ax-career-login__text-btn" onClick={onBackFromTwoFactor}>
                Back to password
              </button>
            ) : null}

            <Button type="submit" className="ax-career-login__submit w-full" loading={loading} disabled={!canSubmit}>
              {twoFactorStep ? "Verify and sign in" : "Sign In"}
            </Button>

            {!campus && !isDesktopApp ? (
              <p className="ax-career-login__signup">
                New here?{" "}
                <Link to={registerTo}>Start free</Link>
              </p>
            ) : null}

            <p className="ax-career-login__help">
              <Headset size={14} aria-hidden />
              Need help?{" "}
              {support ? (
                <a href={`mailto:${support}`}>Contact your placement team</a>
              ) : (
                <span>Contact your placement team</span>
              )}
            </p>

            <AuthLegalLinks />
          </form>

          {!campus ? (
            <p className="ax-career-login__powered">
              Powered by <strong>ApplyXAI</strong>
            </p>
          ) : null}
        </div>
      </section>
    </div>
  );
}
