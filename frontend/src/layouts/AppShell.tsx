import { useMutation } from "@tanstack/react-query";
import {
  Bot, Briefcase, Building, Building2, CalendarCheck, ClipboardCheck, CreditCard, Database, FileText, Handshake, Inbox, KeyRound, LayoutDashboard, LayoutGrid, Link2, ListChecks, LogOut, MessageCircle, MessageSquare,
  Megaphone, Menu, Package, Play, QrCode, Receipt, Search, Send, ServerCog, Settings, Share2, Shield,
  Trophy, UserRound, Users, Wallet, X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useSession, useSetSession } from "../auth/session";
import { Logo } from "../components/Logo";
import { NotificationBell } from "../components/NotificationBell";
import { cx, UserAvatar } from "../components/ui";
import { instituteThemeStyle } from "../lib/instituteThemes";
import { auth } from "../services/endpoints";
import type { InstituteWhiteLabel } from "../types";
import { CandidateWorkspaceShell } from "./CandidateWorkspaceShell";

const ADMIN_NAV = [
  { to: "/admin", label: "Overview", icon: LayoutDashboard, end: true, group: "Dashboard" },
  { to: "/admin/users", label: "Users", icon: Shield, group: "Directory" },
  { to: "/admin/candidates", label: "Candidates", icon: Users, group: "Directory" },
  { to: "/admin/institutes", label: "Institutes", icon: Building2, group: "Directory" },
  { to: "/admin/partners", label: "Partners", icon: Handshake, group: "Directory" },
  { to: "/admin/outreach/scrape", label: "Scrape jobs", icon: Search, group: "Outreach" },
  { to: "/admin/outreach/leads", label: "Leads", icon: Users, group: "Outreach" },
  { to: "/admin/outreach/chat", label: "WhatsApp chat", icon: MessageSquare, group: "Outreach" },
  { to: "/admin/outreach/templates", label: "Message templates", icon: FileText, group: "Outreach" },
  { to: "/admin/outreach/whatsapp", label: "WhatsApp connect", icon: QrCode, group: "Outreach" },
  { to: "/admin/plans", label: "Plans", icon: Package, group: "Billing" },
  { to: "/admin/subscriptions", label: "Subscriptions", icon: Receipt, group: "Billing" },
  { to: "/admin/payments", label: "Payment history", icon: Wallet, group: "Billing" },
  { to: "/admin/entitlements", label: "Entitlements", icon: KeyRound, group: "Billing" },
  { to: "/admin/catalogue", label: "Product catalogue", icon: Package, group: "Monetization" },
  { to: "/admin/finance", label: "Finance ledger", icon: Wallet, group: "Monetization" },
  { to: "/admin/connect", label: "Connect", icon: MessageSquare, group: "Monetization" },
  { to: "/admin/staff", label: "Internal staff", icon: Shield, group: "Monetization" },
  { to: "/admin/runs", label: "Automation runs", icon: Bot, group: "Candidate operations" },
  { to: "/admin/applications", label: "Applications", icon: ListChecks, group: "Candidate operations" },
  { to: "/admin/preparations", label: "Preparation monitor", icon: FileText, group: "Candidate operations" },
  { to: "/admin/executions", label: "Execution monitor", icon: FileText, group: "Candidate operations" },
  { to: "/admin/jobs", label: "Jobs", icon: Database, group: "Candidate operations" },
  { to: "/admin/companies", label: "Companies", icon: Building, group: "Candidate operations" },
  { to: "/admin/job-portals", label: "Job portals", icon: LayoutGrid, group: "Candidate operations" },
  { to: "/admin/social-media-sources", label: "Social media sources", icon: Share2, group: "Candidate operations" },
  { to: "/admin/job-sources", label: "Job sources", icon: Briefcase, group: "Candidate operations" },
  { to: "/admin/portals", label: "Employer portals", icon: Building, group: "Candidate operations" },
  { to: "/admin/workforce", label: "AI Workforce", icon: Bot, group: "Candidate operations" },
  { to: "/admin/support", label: "Support", icon: MessageCircle, group: "Platform" },
  { to: "/admin/system", label: "Settings", icon: ServerCog, group: "Platform" },
];

const INSTITUTE_NAV = [
  { to: "/institute", label: "Dashboard", icon: LayoutDashboard, end: true, group: "Overview" },
  { to: "/institute/students", label: "Students", icon: Users, group: "Overview" },
  { to: "/institute/messages", label: "Messages", icon: MessageCircle, group: "Overview" },
  { to: "/institute/contact-requests", label: "Contact requests", icon: Inbox, group: "Overview" },
  { to: "/institute/placements", label: "Placements", icon: Briefcase, group: "Overview" },
  { to: "/institute/reports", label: "Placement Report", icon: ListChecks, group: "Overview" },
  { to: "/institute/applications", label: "Applications", icon: Send, group: "Pipeline" },
  { to: "/institute/interviews", label: "Interviews", icon: CalendarCheck, group: "Pipeline" },
  { to: "/institute/offers", label: "Offers", icon: Trophy, group: "Pipeline" },
  { to: "/institute/billing", label: "Billing & Usage", icon: Wallet, group: "Account" },
  { to: "/institute/settings", label: "Institute Settings", icon: Settings, group: "Account" },
];

const INTERNAL_NAV = [
  { to: "/internal", label: "Dashboard", icon: LayoutDashboard, end: true, group: "Workspace" },
  { to: "/internal/candidates", label: "My candidates", icon: Users, group: "Workspace" },
  { to: "/internal/messages", label: "Messages", icon: MessageCircle, group: "Workspace" },
  { to: "/internal/preparations", label: "Application reviews", icon: ClipboardCheck, group: "Work queue" },
  { to: "/internal/executions", label: "Runs", icon: Play, group: "Work queue" },
];

const PARTNER_NAV = [
  { to: "/partner", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/partner/institutes", label: "Institutes", icon: Building2 },
  { to: "/partner/referrals", label: "Referrals", icon: Link2 },
  { to: "/partner/campaigns", label: "Campaigns", icon: Megaphone },
  { to: "/partner/commissions", label: "Commissions", icon: Receipt },
  { to: "/partner/payouts", label: "Payouts", icon: Wallet },
  { to: "/partner/marketing", label: "Marketing", icon: Handshake },
  { to: "/partner/links", label: "Links", icon: Link2 },
  { to: "/partner/profile", label: "Profile", icon: UserRound },
  { to: "/partner/kyc", label: "KYC", icon: Shield },
  { to: "/partner/tax", label: "Tax", icon: CreditCard },
  { to: "/partner/settings", label: "Settings", icon: Settings },
];

type Variant = "app" | "admin" | "institute" | "partner" | "internal";

type NavItem = {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
  group?: string;
};

function navFor(variant: Variant): NavItem[] {
  if (variant === "admin") return ADMIN_NAV;
  if (variant === "internal") return INTERNAL_NAV;
  if (variant === "institute") return INSTITUTE_NAV;
  if (variant === "partner") return PARTNER_NAV;
  return [];
}

function SidebarNav({ variant, onNavigate }: { variant: Variant; onNavigate?: () => void }) {
  const adminNav = variant === "admin";
  const instituteNav = variant === "institute";
  const items = navFor(variant);
  let lastGroup = "";
  return (
    <nav className="flex flex-col gap-0.5 px-3 py-4" aria-label="Main">
      {items.map(({ to, label, icon: Icon, end, group }) => {
        const showGroup = Boolean(group && group !== lastGroup);
        const firstGroup = showGroup && !lastGroup;
        if (group) lastGroup = group;
        return (
          <div key={to}>
            {showGroup ? (
              <p className={cx(
                "mb-1 px-3 text-[11px] font-semibold uppercase tracking-wide text-slate-400",
                instituteNav && "ax-inst-nav-group",
                firstGroup ? "mt-0" : "mt-3",
              )}>
                {group}
              </p>
            ) : null}
            <NavLink to={to} end={end} onClick={onNavigate}
                     className={({ isActive }) => cx(
                       "relative flex items-center gap-3 rounded-lg py-2.5 pl-3 pr-3 text-sm font-medium transition-colors",
                       instituteNav && "ax-inst-nav-link",
                       isActive && instituteNav && "is-active",
                       isActive && adminNav && "bg-slate-100 pl-4 text-slate-900 before:absolute before:inset-y-1.5 before:left-0 before:w-1 before:rounded-full before:bg-slate-900",
                       isActive && !adminNav && !instituteNav && "bg-brand-50 text-brand-700",
                       !isActive && !instituteNav && "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
                     )}>
              <Icon className="h-5 w-5 shrink-0" aria-hidden />
              {label}
            </NavLink>
          </div>
        );
      })}
    </nav>
  );
}

function InstituteSidebarFooter({ supportEmail }: { supportEmail?: string }) {
  return (
    <div className="ax-inst-footer-card mx-3 mb-4 rounded-xl p-4">
      <p className="ax-inst-footer-title text-sm">Pay per student</p>
      <p className="mt-1 text-xs leading-relaxed">
        You pay the student-type advance online when you add someone. Personal billing stays locked while they are assigned.
      </p>
      {supportEmail ? (
        <p className="mt-2 text-xs">Support: {supportEmail}</p>
      ) : null}
      <Link to="/institute/billing" className="ax-inst-footer-btn">View Billing</Link>
    </div>
  );
}

function safeInstituteLogo(raw: string | undefined | null): string | null {
  const value = (raw || "").trim();
  if (!value) return null;
  if (value.startsWith("/api/institute/logo/") || value.startsWith("/api/institute/banner/")) return value;
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;
    return url.href;
  } catch {
    return null;
  }
}

function InstituteSidebarBrand({
  whiteLabel,
  campusName,
}: {
  whiteLabel?: InstituteWhiteLabel | null;
  campusName?: string;
}) {
  const logo = safeInstituteLogo(whiteLabel?.logo_url);
  const [logoFailed, setLogoFailed] = useState(false);
  useEffect(() => setLogoFailed(false), [logo]);
  const showLogo = Boolean(logo) && !logoFailed;
  const name =
    (whiteLabel?.brand_name || "").trim()
    || (campusName || "").trim()
    || "Campus";
  return (
    <div className="flex min-w-0 flex-col">
      <Link to="/institute" className="ax-inst-sidebar-brand-link min-w-0">
        {showLogo ? (
          <img
            src={logo!}
            alt={name}
            className="ax-inst-sidebar-logo"
            onError={() => setLogoFailed(true)}
          />
        ) : (
          <span className="ax-inst-sidebar-name truncate">{name}</span>
        )}
      </Link>
      {!showLogo ? <p className="ax-inst-sidebar-sub">Campus Placement Platform</p> : null}
    </div>
  );
}

function Brand({
  variant,
  whiteLabel,
  campusName,
}: {
  variant: Variant;
  whiteLabel?: InstituteWhiteLabel | null;
  campusName?: string;
}) {
  const branded = Boolean(whiteLabel?.enabled);
  if (variant === "institute") {
    return <InstituteSidebarBrand whiteLabel={whiteLabel} campusName={campusName} />;
  }
  const home =
    variant === "admin" ? "/admin"
    : variant === "internal" ? "/internal"
    : variant === "partner" ? "/partner"
    : "/app";

  return (
    <div className="flex min-w-0 flex-col">
      <div className="flex min-w-0 items-center gap-2">
        <Logo
          to={home}
          brandName={branded ? whiteLabel?.brand_name : undefined}
          logoUrl={branded ? whiteLabel?.logo_url : undefined}
        />
        {variant !== "app" && !(branded && whiteLabel?.hide_platform_name) && (
          <span className="rounded bg-slate-900 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white">
            {variant === "admin" ? "Admin" : variant === "internal" ? "Internal" : "Partner"}
          </span>
        )}
      </div>
    </div>
  );
}

export function AppShell({ variant = "app" }: { variant?: Variant }) {
  if (variant === "app") return <CandidateWorkspaceShell />;
  return <StaffAppShell variant={variant} />;
}

function StaffAppShell({ variant }: { variant: Exclude<Variant, "app"> }) {
  const [drawer, setDrawer] = useState(false);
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

  const name = user ? [user.first_name, user.last_name].filter(Boolean).join(" ") || user.email : "";
  const campusBrand = variant === "institute" ? user?.white_label : null;
  const supportEmail = campusBrand?.enabled ? campusBrand.support_email.trim() : "";
  const instituteShell = variant === "institute";
  const campusName = (
    campusBrand?.enabled && campusBrand.brand_name?.trim()
      ? campusBrand.brand_name.trim()
      : user?.institute_name?.trim()
  ) || "Campus";
  const themeId = user?.frontend_theme || "ocean";
  const instituteTheme = instituteShell
    ? instituteThemeStyle(themeId, user?.frontend_accent)
    : undefined;
  const switchLink = "hidden items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 sm:inline-flex";

  return (
    <div
      className={cx("min-h-screen font-sans text-slate-900", instituteShell ? "ax-institute" : "bg-app-page")}
      style={instituteTheme}
      data-campus-theme={instituteShell ? themeId : undefined}
    >
      <aside className={cx(
        "fixed inset-y-0 left-0 z-30 hidden w-64 flex-col overflow-hidden md:flex",
        instituteShell ? "ax-inst-sidebar" : "border-r border-slate-200/80 bg-white",
      )}>
        <div className={cx(
          "flex min-h-16 shrink-0 items-center px-5 py-3",
          instituteShell ? "ax-inst-sidebar-brand" : "border-b border-slate-100 px-6",
        )}>
          <Brand variant={variant} whiteLabel={campusBrand} campusName={campusName} />
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-y-contain [-webkit-overflow-scrolling:touch]">
          <SidebarNav variant={variant} />
        </div>
        {instituteShell && (
          <div className="shrink-0 border-t border-white/10">
            <InstituteSidebarFooter supportEmail={supportEmail} />
          </div>
        )}
      </aside>

      {drawer && (
        <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setDrawer(false)} />
          <aside className={cx(
            "absolute inset-y-0 left-0 flex w-72 flex-col overflow-hidden shadow-xl",
            instituteShell ? "ax-inst-sidebar" : "bg-white",
          )}>
            <div className={cx(
              "flex min-h-16 shrink-0 items-center justify-between px-5 py-3",
              instituteShell ? "ax-inst-sidebar-brand" : "",
            )}>
              <Brand variant={variant} whiteLabel={campusBrand} campusName={campusName} />
              <button
                type="button"
                aria-label="Close menu"
                onClick={() => setDrawer(false)}
                className={instituteShell ? "text-slate-300" : "text-slate-500"}
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto overscroll-y-contain [-webkit-overflow-scrolling:touch]">
              <SidebarNav variant={variant} onNavigate={() => setDrawer(false)} />
            </div>
            {instituteShell && (
              <div className="shrink-0 border-t border-white/10">
                <InstituteSidebarFooter supportEmail={supportEmail} />
              </div>
            )}
          </aside>
        </div>
      )}

      <div className="md:pl-64">
        <header className={cx(
          "sticky top-0 z-20 flex min-h-16 flex-wrap items-center gap-2 px-3 py-2 sm:gap-3 sm:px-6 sm:py-0",
          instituteShell ? "ax-inst-topbar" : "border-b border-slate-200/80 bg-white/95 shadow-sm shadow-slate-200/40 backdrop-blur",
        )}>
          <button type="button" aria-label="Open menu" onClick={() => setDrawer(true)}
                  className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 md:hidden">
            <Menu className="h-5 w-5" />
          </button>
          {instituteShell ? (
            <div className="ax-inst-campus-chip min-w-0">
              <Building2 className="h-4 w-4 shrink-0 text-brand-600" aria-hidden />
              <span className="truncate">{campusName}</span>
            </div>
          ) : (
            <div className="flex-1" />
          )}
          {instituteShell ? <div className="flex-1" /> : null}
          {variant !== "admin" && user?.is_admin ? (
            <Link to="/admin" className={switchLink}><Shield className="h-4 w-4" aria-hidden /> Admin</Link>
          ) : null}
          {(variant === "internal" || variant === "institute" || variant === "partner") && <NotificationBell basePath={`/${variant}`} />}
          {(variant === "admin" || variant === "institute") && user && (
            <UserAvatar name={name} email={user.email} />
          )}
          <div className="hidden text-right text-sm sm:block">
            <p className="font-medium text-slate-900">{name}</p>
            {name !== user?.email && <p className="text-xs text-slate-500">{user?.email}</p>}
          </div>
          <button type="button" onClick={() => logout.mutate()} aria-label="Log out" title="Log out"
                  className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-700">
            <LogOut className="h-5 w-5" />
          </button>
        </header>
        <main className={cx(
          "mx-auto px-4 py-8 sm:px-6",
          variant === "partner" ? "max-w-6xl" : "max-w-7xl",
          instituteShell && "ax-inst-main",
        )}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
