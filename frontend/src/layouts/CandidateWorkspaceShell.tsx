import { useMutation } from "@tanstack/react-query";
import {
  Briefcase, CalendarCheck, FileText, Gift, GraduationCap, Headphones, HelpCircle,
  LayoutDashboard, ListChecks, LogOut, Menu, MessageCircle, Mic, Search, Settings, Shield,
  Sparkles, Wallet, X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useSession, useSetSession } from "../auth/session";
import { AppDownloadIcons } from "../components/AppDownloadIcons";
import { NotificationBell } from "../components/NotificationBell";
import { UserAvatar } from "../components/ui";
import { LiveInterviewCoachHost, LiveInterviewCoachProvider } from "../features/LiveInterviewCoach";
import { instituteThemeStyle } from "../lib/instituteThemes";
import { auth } from "../services/endpoints";
import type { InstituteWhiteLabel } from "../types";

const PRIMARY_NAV: { to: string; label: string; icon: LucideIcon; end?: boolean; module?: string }[] = [
  { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/app/jobs", label: "Discover Jobs", icon: Briefcase },
  { to: "/app/job-setup", label: "AI Job Match", icon: Sparkles },
  { to: "/app/applications", label: "My Applications", icon: ListChecks },
  { to: "/app/interview-schedules", label: "Interview schedules", icon: CalendarCheck },
  { to: "/app/offers", label: "Offers", icon: Gift },
  { to: "/app/resumes", label: "Resume Studio", icon: FileText },
  { to: "/app/mock-interview", label: "Interview Prep", icon: Mic },
  { to: "/app/live-interviews", label: "Live Interviews", icon: Headphones },
  { to: "/app/messages", label: "Messages", icon: MessageCircle },
  { to: "/app/campus-courses", label: "My courses", icon: GraduationCap, module: "courses" },
  { to: "/app/campus-certificates", label: "Certificates", icon: FileText, module: "certificates" },
  { to: "/app/campus-fees", label: "Campus fees", icon: Wallet, module: "fee_plans" },
  { to: "/app/campus-live", label: "Live classes", icon: Headphones, module: "live_classes" },
  { to: "/app/campus-tests", label: "Tests", icon: ListChecks, module: "assessments" },
];

const FOOTER_NAV: { to: string; label: string; icon: LucideIcon }[] = [
  { to: "/app/vault", label: "Vault", icon: Shield },
  { to: "/app/billing", label: "Billing", icon: Wallet },
  { to: "/app/settings", label: "Settings", icon: Settings },
  { to: "/app/support", label: "Help", icon: HelpCircle },
];

function BrandMark({
  name,
  logoUrl,
  kind,
}: {
  name: string;
  logoUrl?: string;
  kind: "institute" | "applyxai";
}) {
  if (logoUrl) return <img src={logoUrl} alt="" className="ax-workspace__mark" />;
  if (kind === "applyxai") {
    return (
      <span className="ax-workspace__mark-fallback" aria-hidden>
        X
      </span>
    );
  }
  const mono = name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]?.toUpperCase() ?? "").join("") || "IN";
  return (
    <span className="ax-workspace__mark-fallback" aria-hidden>
      {mono}
    </span>
  );
}

function SideNav({
  onNavigate,
  whiteLabel,
  hideBilling,
  modules,
}: {
  onNavigate?: () => void;
  whiteLabel?: InstituteWhiteLabel | null;
  hideBilling?: boolean;
  modules?: Record<string, boolean> | null;
}) {
  const branded = Boolean(whiteLabel?.enabled);
  const brandName = whiteLabel?.brand_name?.trim() || "Institute";
  const footerNav = hideBilling
    ? FOOTER_NAV.filter((item) => item.to !== "/app/billing")
    : FOOTER_NAV;
  const primaryNav = PRIMARY_NAV.filter((item) => !item.module || Boolean(modules?.[item.module]));
  return (
    <>
      <p className="ax-workspace__badge">
        <GraduationCap size={14} aria-hidden />
        {branded ? `${brandName} Career Partner` : "Institute Career Partner"}
      </p>
      <nav className="ax-workspace__nav" aria-label="Main">
        {primaryNav.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) => (isActive ? "is-active" : undefined)}
          >
            <Icon className="h-4 w-4 shrink-0" aria-hidden />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="ax-workspace__nav-foot">
        <nav className="ax-workspace__nav" aria-label="Account">
          {footerNav.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              onClick={onNavigate}
              className={({ isActive }) => (isActive ? "is-active" : undefined)}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden />
              {label}
            </NavLink>
          ))}
        </nav>
      </div>
    </>
  );
}

export function CandidateWorkspaceShell() {
  const [drawer, setDrawer] = useState(false);
  const [query, setQuery] = useState("");
  const { data: user } = useSession();
  const setSession = useSetSession();
  const navigate = useNavigate();
  const location = useLocation();

  const logout = useMutation({
    mutationFn: auth.logout,
    onSettled: () => {
      setSession(null);
      navigate("/login", { replace: true });
    },
  });

  useEffect(() => setDrawer(false), [location.pathname]);

  useEffect(() => {
    let el = document.head.querySelector('meta[name="robots"]') as HTMLMetaElement | null;
    if (!el) {
      el = document.createElement("meta");
      el.name = "robots";
      document.head.appendChild(el);
    }
    el.content = "noindex, nofollow";
  }, []);

  const whiteLabel = user?.institute_managed ? user.white_label : null;
  const hideBilling = Boolean(user?.institute_managed);
  const branded = Boolean(whiteLabel?.enabled);
  const instituteName = whiteLabel?.brand_name?.trim() || user?.institute_name?.trim() || "Your Institute";
  const hidePlatform = Boolean(whiteLabel?.hide_platform_name);
  const name = user ? [user.first_name, user.last_name].filter(Boolean).join(" ") || user.email : "";
  const themeStyle = user?.frontend_theme
    ? instituteThemeStyle(user.frontend_theme, user.frontend_accent)
    : undefined;

  useEffect(() => {
    if (!(branded && instituteName)) return;
    const previous = document.title;
    document.title = instituteName;
    return () => { document.title = previous; };
  }, [branded, instituteName]);

  const onSearch = (e: FormEvent) => {
    e.preventDefault();
    const q = query.trim();
    navigate(q ? `/app/jobs?q=${encodeURIComponent(q)}` : "/app/jobs");
  };

  return (
    <div className="ax-workspace" style={themeStyle}>
      <aside className="ax-workspace__sidebar" aria-label="Workspace">
        <SideNav whiteLabel={whiteLabel} hideBilling={hideBilling} modules={user?.institute_modules} />
      </aside>

      {drawer ? (
        <div className="ax-workspace__drawer md:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="ax-workspace__drawer-backdrop" onClick={() => setDrawer(false)} />
          <aside className="ax-workspace__drawer-panel">
            <div className="flex items-center justify-between px-4 py-3">
              <p className="text-sm font-semibold text-white">Menu</p>
              <button type="button" aria-label="Close menu" className="rounded-lg p-2 text-white/80 hover:bg-white/10" onClick={() => setDrawer(false)}>
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto">
              <SideNav whiteLabel={whiteLabel} hideBilling={hideBilling} modules={user?.institute_modules} onNavigate={() => setDrawer(false)} />
            </div>
          </aside>
        </div>
      ) : null}

      <div className="ax-workspace__main">
        <header className="ax-workspace__top">
          <button type="button" aria-label="Open menu" className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 md:hidden" onClick={() => setDrawer(true)}>
            <Menu className="h-5 w-5" />
          </button>

          <div className="ax-workspace__brands">
            <div className="ax-workspace__brand">
              <BrandMark name={instituteName} logoUrl={whiteLabel?.logo_url} kind="institute" />
              <span className="ax-workspace__brand-name">{instituteName}</span>
            </div>
            {!hidePlatform ? (
              <>
                <span className="ax-workspace__brand-divider" aria-hidden />
                <div className="ax-workspace__brand">
                  <BrandMark name="ApplyXAI" kind="applyxai" />
                  <span className="ax-workspace__brand-name">
                    Apply<span>XAI</span>
                  </span>
                </div>
              </>
            ) : null}
          </div>

          <form className="ax-workspace__search" onSubmit={onSearch} role="search">
            <Search className="h-4 w-4 shrink-0 text-slate-400" aria-hidden />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search jobs, companies, roles, or skills..."
              aria-label="Search jobs"
            />
          </form>

          <div className="ax-workspace__user">
            {user?.is_admin ? (
              <Link to="/admin" className="hidden rounded-lg px-2 py-1.5 text-xs font-semibold text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 sm:inline-flex">
                Admin
              </Link>
            ) : null}
            <AppDownloadIcons />
            <NotificationBell />
            {user ? <UserAvatar name={name} email={user.email} /> : null}
            <div className="ax-workspace__user-meta">
              <strong>{name || "Student"}</strong>
              <span>Student Workspace</span>
            </div>
            <button
              type="button"
              onClick={() => logout.mutate()}
              aria-label="Log out"
              title="Log out"
              className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-700"
            >
              <LogOut className="h-5 w-5" />
            </button>
          </div>
        </header>

        <main className="ax-workspace__content">
          <LiveInterviewCoachProvider>
            <LiveInterviewCoachHost />
            <Outlet />
          </LiveInterviewCoachProvider>
        </main>

        <footer className="ax-workspace__footer">
          Powered by <strong>ApplyXAI</strong>
          {" · "}
          Institute Career Partner
        </footer>
      </div>
    </div>
  );
}
