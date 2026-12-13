import { useMutation } from "@tanstack/react-query";
import {
  ArrowRight,
  Briefcase,
  Building2,
  CheckCircle2,
  ChevronDown,
  Clock3,
  Heart,
  LogIn,
  Mail,
  Package,
  Phone,
  Rocket,
  Search,
  TrendingUp,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useRef, useState, type CSSProperties, type FormEvent, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import { homeFor, useSession } from "../../auth/session";
import { Modal } from "../../components/Modal";
import { TrustCompaniesBar } from "../../components/TrustCompaniesBar";
import { Alert, Badge, Button, Spinner, cx } from "../../components/ui";
import { campusPageCopy, campusSocialLinksList, sectionHomeCount, type SiteSocialKey } from "../../lib/campusPage";
import {
  buildCampusNav,
  flattenCampusNav,
  isSectionEnabled,
  sectionLayoutId,
  type CampusCatalog,
  type CampusNavItem,
  type CampusNavLeaf,
} from "../../lib/campusSiteHelpers";
import { siteLayout, type SiteLayoutId } from "../../lib/siteLayouts";
import { errorMessage } from "../../services/api";
import { site } from "../../services/endpoints";
import type { CampusPublic, InstituteEnquiryMarket } from "../../types";
import {
  CampusAdvantageSection,
  CampusCoursesSection,
  CampusGalleryStrip,
  CampusLocationsSection,
  CampusStorySections,
  formatCampusLocationLine,
} from "./CampusHomeSections";
import { CampusFinalCta, CampusPlatformSections } from "./CampusPlatformSections";
import { catalogOrEmpty, useCampusPublicCatalog } from "./useCampusPublicCatalog";

const ENQUIRY_SUGGESTIONS = [
  "Java fresher 2026",
  "Python developer",
  "Data analyst",
  "React frontend",
];

const STEP_ICONS: LucideIcon[] = [Mail, LogIn, Rocket];

const TYPE_LABELS: Record<string, string> = {
  TRAINING_CENTRE: "Training centre",
  COLLEGE: "College",
  SCHOOL: "School",
  IT_TRAINING: "IT training",
  COACHING: "Coaching",
  UNIVERSITY: "University",
  CORPORATE_LEARNING: "Corporate learning",
  OTHER: "Campus",
};

type Copy = ReturnType<typeof campusPageCopy>;

export type CampusHomeModel = {
  campus: CampusPublic;
  copy: Copy;
  kind: string;
  ctaHref: string;
  /** Join CTA: premium → /register, free → /login (or workspace when signed in). */
  joinHref: string;
  joinLabel: string;
  bannerStyle?: CSSProperties;
  catalog: CampusCatalog;
};

function typeLabel(value: string): string {
  return TYPE_LABELS[value] ?? "Campus";
}

function monogram(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  const letters = (parts[0]?.[0] ?? "C") + (parts[1]?.[0] ?? "");
  return letters.toUpperCase();
}

export function CampusMark({ campus, light = false }: { campus: CampusPublic; light?: boolean }) {
  const name = campus.display_name;
  if (campus.logo_url) {
    return (
      <img
        src={campus.logo_url}
        alt={name}
        className="campus-brand-logo"
      />
    );
  }
  return (
    <span
      className={
        light
          ? "flex h-10 w-10 items-center justify-center rounded-xl bg-white/15 text-sm font-semibold"
          : "flex h-10 w-10 items-center justify-center rounded-xl bg-brand-600 text-sm font-semibold text-white"
      }
      aria-hidden
    >
      {monogram(name)}
    </span>
  );
}

export function CampusBrandLink({ campus, light = false }: { campus: CampusPublic; light?: boolean }) {
  const hasLogo = Boolean(campus.logo_url?.trim());
  return (
    <Link
      to="/"
      className={
        light
          ? "flex min-w-0 items-center gap-2.5 font-semibold text-white sm:gap-3"
          : "flex min-w-0 items-center gap-2.5 font-semibold text-slate-900 sm:gap-3"
      }
    >
      <CampusMark campus={campus} light={light} />
      {!hasLogo && <span className="truncate text-sm sm:text-base">{campus.display_name}</span>}
    </Link>
  );
}

function NavLeafLink({
  item,
  className,
}: {
  item: CampusNavLeaf;
  className?: string;
}) {
  if (item.kind === "route") {
    return (
      <Link to={item.to} className={className}>
        {item.label}
      </Link>
    );
  }
  return (
    <a href={item.href} className={className}>
      {item.label}
    </a>
  );
}

function CampusNavDropdown({
  label,
  children,
  light = false,
}: {
  label: string;
  children: CampusNavLeaf[];
  light?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [menuPos, setMenuPos] = useState<{ top: number; left: number } | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  const placeMenu = () => {
    const button = buttonRef.current;
    if (!button) return;
    const rect = button.getBoundingClientRect();
    const width = 192;
    const left = Math.min(Math.max(8, rect.left), window.innerWidth - width - 8);
    setMenuPos({ top: rect.bottom + 8, left });
  };

  useEffect(() => {
    if (!open) return;
    placeMenu();
    const onDoc = (event: MouseEvent) => {
      const target = event.target as Node;
      if (ref.current?.contains(target) || menuRef.current?.contains(target)) return;
      setOpen(false);
    };
    const onReposition = () => placeMenu();
    document.addEventListener("mousedown", onDoc);
    window.addEventListener("resize", onReposition);
    window.addEventListener("scroll", onReposition, true);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      window.removeEventListener("resize", onReposition);
      window.removeEventListener("scroll", onReposition, true);
    };
  }, [open]);

  return (
    <div ref={ref} className="relative shrink-0">
      <button
        ref={buttonRef}
        type="button"
        className={cx(
          "inline-flex items-center gap-1 whitespace-nowrap hover:text-slate-900",
          light ? "hover:text-white" : "",
          open && (light ? "text-white" : "text-slate-900"),
        )}
        aria-expanded={open}
        aria-haspopup="menu"
        onClick={() => setOpen((value) => !value)}
      >
        {label}
        <ChevronDown className={cx("h-3.5 w-3.5 transition", open && "rotate-180")} aria-hidden />
      </button>
      {open && menuPos ? (
        <div
          ref={menuRef}
          role="menu"
          className="fixed z-[80] min-w-[12rem] rounded-xl bg-white py-1.5 text-slate-700 shadow-lg ring-1 ring-slate-200/80"
          style={{ top: menuPos.top, left: menuPos.left }}
          onClick={() => setOpen(false)}
        >
          {children.map((child) => (
            <NavLeafLink
              key={`${child.kind === "route" ? child.to : child.href}-${child.label}`}
              item={child}
              className="block whitespace-nowrap px-3.5 py-2 text-sm text-slate-700 hover:bg-slate-50 hover:text-slate-900"
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}

function CampusNavLinks({
  items,
  className,
  light = false,
}: {
  items: CampusNavItem[];
  className: string;
  light?: boolean;
}) {
  if (!items.length) return null;
  const linkClass = light ? "hover:text-white" : "hover:text-slate-900";
  return (
    <nav className={className} aria-label="Campus">
      {items.map((item) =>
        item.kind === "group" ? (
          <CampusNavDropdown key={item.label} label={item.label} children={item.children} light={light} />
        ) : (
          <NavLeafLink
            key={`${item.kind === "route" ? item.to : item.href}-${item.label}`}
            item={item}
            className={linkClass}
          />
        ),
      )}
    </nav>
  );
}

function SocialIcon({ network, className = "h-3.5 w-3.5" }: { network: SiteSocialKey; className?: string }) {
  const common = { className, viewBox: "0 0 24 24", fill: "currentColor", "aria-hidden": true as const };
  switch (network) {
    case "facebook":
      return (
        <svg {...common}>
          <path d="M14 8.5h2.5V5.8c-.4-.1-1.6-.2-3-.2-3 0-5 1.8-5 5.2V13H6v3h2.5v7.5h3.5V16H15l.5-3h-3.5v-2.1c0-.9.3-1.4 1.5-1.4z" />
        </svg>
      );
    case "instagram":
      return (
        <svg {...common}>
          <path d="M7.5 3h9A4.5 4.5 0 0 1 21 7.5v9A4.5 4.5 0 0 1 16.5 21h-9A4.5 4.5 0 0 1 3 16.5v-9A4.5 4.5 0 0 1 7.5 3zm0 1.7A2.8 2.8 0 0 0 4.7 7.5v9a2.8 2.8 0 0 0 2.8 2.8h9a2.8 2.8 0 0 0 2.8-2.8v-9a2.8 2.8 0 0 0-2.8-2.8h-9zm9.4 1.2a1.1 1.1 0 1 1 0 2.2 1.1 1.1 0 0 1 0-2.2zM12 8.2A3.8 3.8 0 1 1 8.2 12 3.8 3.8 0 0 1 12 8.2zm0 1.7A2.1 2.1 0 1 0 14.1 12 2.1 2.1 0 0 0 12 9.9z" />
        </svg>
      );
    case "linkedin":
      return (
        <svg {...common}>
          <path d="M6.4 9.2H3.6V20h2.8V9.2zM5 4.4a1.6 1.6 0 1 0 0 3.2 1.6 1.6 0 0 0 0-3.2zM20.4 20h-2.8v-5.6c0-1.5-.5-2.5-1.8-2.5-1 0-1.5.7-1.8 1.3-.1.2-.1.6-.1.9V20h-2.8s0-9.4 0-10.8h2.8v1.7c.4-.7 1.3-1.9 3.3-1.9 2.4 0 4.2 1.6 4.2 5V20z" />
        </svg>
      );
    case "youtube":
      return (
        <svg {...common}>
          <path d="M21.6 7.5a2.7 2.7 0 0 0-1.9-1.9C18 5.2 12 5.2 12 5.2s-6 0-7.7.4A2.7 2.7 0 0 0 2.4 7.5 28 28 0 0 0 2 12a28 28 0 0 0 .4 4.5 2.7 2.7 0 0 0 1.9 1.9c1.7.4 7.7.4 7.7.4s6 0 7.7-.4a2.7 2.7 0 0 0 1.9-1.9A28 28 0 0 0 22 12a28 28 0 0 0-.4-4.5zM10 15.2V8.8L15.5 12 10 15.2z" />
        </svg>
      );
    case "x":
      return (
        <svg {...common}>
          <path d="M17.6 4H20l-6.2 7.1L21 20h-5.3l-4.2-5.5L6.6 20H4.2l6.6-7.6L3.4 4h5.4l3.8 5.1L17.6 4zm-1 14.4h1.5L7.5 5.5H6L16.6 18.4z" />
        </svg>
      );
    default:
      return null;
  }
}

function CampusTopBar({ campus }: { campus: CampusPublic }) {
  if (campus.topbar_enabled === false) return null;
  const phone = campus.topbar_show_phone === false
    ? ""
    : (campus.contact_phone || campus.phone || "").trim();
  const email = campus.topbar_show_email === false
    ? ""
    : (campus.contact_email || campus.support_email || "").trim();
  const hours = campus.topbar_show_hours === false ? "" : (campus.contact_hours || "").trim();
  const note = (campus.topbar_note || "").trim();
  const social = campus.topbar_show_social === false
    ? []
    : campusSocialLinksList(campus.social_links);
  if (!note && !phone && !email && !hours && social.length === 0) return null;
  return (
    <div className="border-b border-slate-200/80 bg-slate-900 text-slate-200">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-1.5 text-[11px] sm:px-6 sm:text-xs">
        <p className="min-w-0 truncate text-slate-300">{note || campus.display_name}</p>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          {phone ? (
            <a href={`tel:${phone.replace(/\s+/g, "")}`} className="inline-flex items-center gap-1.5 hover:text-white">
              <Phone className="h-3 w-3" aria-hidden />
              {phone}
            </a>
          ) : null}
          {email ? (
            <a href={`mailto:${email}`} className="inline-flex items-center gap-1.5 hover:text-white">
              <Mail className="h-3 w-3" aria-hidden />
              {email}
            </a>
          ) : null}
          {hours ? (
            <span className="inline-flex items-center gap-1.5 text-slate-400">
              <Clock3 className="h-3 w-3" aria-hidden />
              {hours}
            </span>
          ) : null}
          {social.length ? (
            <div className="flex items-center gap-1.5 border-l border-slate-700 pl-3" aria-label="Social media">
              {social.map((item) => (
                <a
                  key={item.key}
                  href={item.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex h-6 w-6 items-center justify-center rounded text-slate-300 transition hover:bg-white/10 hover:text-white"
                  aria-label={item.label}
                  title={item.label}
                >
                  <SocialIcon network={item.key} />
                </a>
              ))}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function CampusBar({ campus, nav = false }: { campus: CampusPublic; nav?: boolean }) {
  const { pathname } = useLocation();
  const catalogQ = useCampusPublicCatalog(nav);
  const catalog = catalogOrEmpty(catalogQ.data);
  const navCopy = {
    placements: campus.placements,
    steps: campus.steps,
    advantages: campus.advantages,
    reviews: campus.reviews,
  };
  const navItems = nav
    ? buildCampusNav(campus, catalog, { onHome: pathname === "/", copy: navCopy })
    : [];
  const { data: user } = useSession();
  const home = user ? homeFor(user) : null;
  return (
    <div className="sticky top-0 z-30">
      <CampusTopBar campus={campus} />
      <header className="border-b border-slate-200/80 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:gap-4 sm:px-6">
          <CampusBrandLink campus={campus} />
          {nav && (
            <CampusNavLinks
              items={navItems}
              className="campus-nav-scroll hidden min-w-0 flex-1 items-center justify-end gap-5 text-sm text-slate-600 lg:flex"
            />
          )}
          <div className="flex shrink-0 items-center gap-2">
            {home ? (
              <Link
                to={home}
                className="inline-flex items-center rounded-lg bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
              >
                Open workspace
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="hidden items-center rounded-lg px-3 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50 sm:inline-flex"
                >
                  Sign in
                </Link>
                <Link
                  to={campus.premium ? "/register" : "/login"}
                  className="inline-flex items-center rounded-lg bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
                >
                  {campus.premium ? "Register" : "Sign in"}
                </Link>
              </>
            )}
          </div>
        </div>
      </header>
    </div>
  );
}

function safeCta(raw: string | undefined): string {
  const value = (raw || "").trim();
  if (value.startsWith("/") && !value.startsWith("//")) return value;
  try {
    const url = new URL(value);
    if (url.protocol === "https:") return url.href;
  } catch {
    return "";
  }
  return "";
}

function Cta({ href, className, children }: { href: string; className: string; children: ReactNode }) {
  if (href.startsWith("/")) return <Link to={href} className={className}>{children}</Link>;
  return <a href={href} className={className}>{children}</a>;
}

function JoinAction({
  href,
  label,
  className,
}: {
  href: string;
  label: string;
  className?: string;
}) {
  return (
    <Cta
      href={href}
      className={className || "mt-8 inline-flex items-center justify-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"}
    >
      {label}
      <ArrowRight className="h-4 w-4" aria-hidden />
    </Cta>
  );
}

function CampusEnquiryResult({ result }: { result: InstituteEnquiryMarket }) {
  return (
    <div className="space-y-5">
      <p className="text-sm leading-relaxed text-slate-600">{result.note}</p>
      <div className="grid gap-3 sm:grid-cols-2">
        {[
          { icon: Briefcase, label: "Matching jobs", value: result.jobs_available, hint: `Across ${result.students_searched} campus student${result.students_searched === 1 ? "" : "s"}` },
          { icon: CheckCircle2, label: "Applications sent", value: result.applications_submitted, hint: `${result.students_applied} student${result.students_applied === 1 ? "" : "s"} applied` },
          { icon: Building2, label: "Top companies", value: result.top_companies.length, hint: result.top_companies[0]?.company || "No company matches yet" },
          { icon: Package, label: "Max package", value: result.max_package?.label || "—", hint: result.salary_samples ? `From ${result.salary_samples} job${result.salary_samples === 1 ? "" : "s"} with salary` : "No salary listed" },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="rounded-xl bg-slate-50 px-3.5 py-3 ring-1 ring-slate-200/80">
              <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <Icon className="h-3.5 w-3.5" aria-hidden /> {card.label}
              </p>
              <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">{typeof card.value === "number" ? card.value.toLocaleString() : card.value}</p>
              <p className="mt-0.5 text-xs text-slate-500">{card.hint}</p>
            </div>
          );
        })}
      </div>
      {result.tokens.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {result.tokens.map((token) => <Badge key={token} tone="slate">{token}</Badge>)}
        </div>
      )}
      {result.top_companies.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Top companies</h3>
          <ul className="mt-2 divide-y divide-slate-100 overflow-hidden rounded-xl ring-1 ring-slate-200/80">
            {result.top_companies.map((row) => (
              <li key={row.company} className="flex items-center justify-between gap-3 bg-white px-3.5 py-2.5 text-sm">
                <span className="font-medium text-slate-900">{row.company}</span>
                <span className="shrink-0 text-xs text-slate-500">{row.jobs} job{row.jobs === 1 ? "" : "s"} · {row.applied} applied</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {result.top_titles.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Common titles</h3>
          <ul className="mt-2 flex flex-wrap gap-2">
            {result.top_titles.map((row) => (
              <li key={row.title} className="rounded-full bg-slate-50 px-3 py-1 text-xs text-slate-700 ring-1 ring-slate-200">
                {row.title} · {row.jobs}
              </li>
            ))}
          </ul>
        </div>
      )}
      {result.recorded_placements.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Recorded campus placements</h3>
          <ul className="mt-2 divide-y divide-slate-100 overflow-hidden rounded-xl ring-1 ring-slate-200/80">
            {result.recorded_placements.map((row, index) => (
              <li key={`${row.company}-${row.role}-${index}`} className="bg-white px-3.5 py-2.5 text-sm">
                <p className="font-medium text-slate-900">{row.role || "Role"}{row.company ? ` · ${row.company}` : ""}</p>
                <p className="text-xs text-slate-500">{[row.student, row.year].filter(Boolean).join(" · ") || "Campus placement record"}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function CampusWalkInEnquiry({ campusName }: { campusName: string }) {
  const [enquiry, setEnquiry] = useState("");
  const [open, setOpen] = useState(false);
  const [result, setResult] = useState<InstituteEnquiryMarket | null>(null);
  const [localError, setLocalError] = useState("");
  const search = useMutation({
    mutationFn: (q: string) => site.campusEnquiryMarket(q),
    onSuccess: (data) => {
      setResult(data);
      setOpen(true);
      setLocalError("");
    },
    onError: (e) => setLocalError(errorMessage(e)),
  });

  function run(raw: string) {
    const q = raw.trim();
    if (q.length < 2) {
      setLocalError("Enter a role or skill to search.");
      return;
    }
    setEnquiry(q);
    search.mutate(q);
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    run(enquiry);
  }

  return (
    <>
      <aside className="rounded-2xl bg-white/10 p-5 shadow-lg shadow-slate-950/10 ring-1 ring-white/25 backdrop-blur-md sm:rounded-3xl sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold tracking-tight text-white">Walk-in Enquiry</h2>
            <p className="mt-1 text-sm leading-6 text-white/75">Match your profile against past {campusName} job searches</p>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-white/10 px-2.5 py-1 text-[11px] font-medium text-white/85 ring-1 ring-white/15">
            <TrendingUp className="h-3.5 w-3.5" aria-hidden /> Live data
          </span>
        </div>
        <form className="mt-4 space-y-3" onSubmit={onSubmit}>
          <label className="relative block">
            <span className="sr-only">Your profile or role</span>
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-white/50" aria-hidden />
            <input
              value={enquiry}
              onChange={(e) => setEnquiry(e.target.value.slice(0, 160))}
              placeholder="Java fresher 2026 passout"
              maxLength={160}
              className="block w-full rounded-2xl border-0 bg-white/15 py-3 pl-10 pr-4 text-sm text-white ring-1 ring-inset ring-white/25 transition placeholder:text-white/45 focus:bg-white/20 focus:outline-none focus:ring-2 focus:ring-white/50"
            />
          </label>
          <Button
            type="submit"
            loading={search.isPending}
            variant="secondary"
            className="w-full rounded-2xl border-0 bg-white py-3 font-semibold text-brand-700 shadow-none ring-0 hover:bg-brand-50 hover:text-brand-800"
          >
            Check openings
          </Button>
        </form>
        <div className="mt-3 flex flex-wrap gap-2">
          {ENQUIRY_SUGGESTIONS.map((hint) => (
            <button
              key={hint}
              type="button"
              onClick={() => run(hint)}
              disabled={search.isPending}
              className={cx(
                "rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-white ring-1 ring-white/20 transition hover:bg-white/20 disabled:opacity-60",
              )}
            >
              {hint}
            </button>
          ))}
        </div>
        {localError && (
          <div className="mt-3">
            <Alert kind="error">{localError}</Alert>
          </div>
        )}
        {search.isPending && (
          <div className="mt-3 flex justify-center">
            <Spinner label="Checking openings" />
          </div>
        )}
      </aside>
      <Modal
        open={open}
        onClose={() => setOpen(false)}
        title={result ? `Openings for “${result.query}”` : "Walk-in enquiry"}
        size="xl"
        footer={<Button variant="secondary" onClick={() => setOpen(false)}>Close</Button>}
      >
        {result && <CampusEnquiryResult result={result} />}
      </Modal>
    </>
  );
}

function Notices({ campus, className = "mx-auto max-w-6xl px-4 pt-8 sm:px-6" }: { campus: CampusPublic; className?: string }) {
  if (!campus.setup_pending && !campus.suspended) return null;
  return (
    <div className={className}>
      {campus.setup_pending && (
        <p className="break-words rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-900 ring-1 ring-amber-200">
          {campus.display_name} is still being set up. You can look around now. Seats open after the campus is approved.
        </p>
      )}
      {campus.suspended && (
        <p className="mt-3 break-words rounded-xl bg-red-50 px-4 py-3 text-sm text-red-800 ring-1 ring-red-200">
          {campus.display_name} is paused. Sign-in stays available, and new seats are on hold.
        </p>
      )}
    </div>
  );
}

/** Shared header + footer chrome for campus public pages (about, courses, verify, legal, …). */
export function CampusPublicShell({
  campus,
  children,
}: {
  campus: CampusPublic;
  children: ReactNode;
}) {
  const catalogQ = useCampusPublicCatalog();
  const catalog = catalogOrEmpty(catalogQ.data);
  const copy = campusPageCopy({
    name: campus.display_name,
    copyright: campus.copyright,
    placements: campus.placements,
    steps: campus.steps,
    advantages: campus.advantages,
    reviews: campus.reviews,
  });
  return (
    <div className="flex min-h-screen flex-col">
      <CampusBar campus={campus} nav />
      <div className="flex min-h-0 flex-1 flex-col">{children}</div>
      <Footer campus={campus} copy={copy} catalog={catalog} />
    </div>
  );
}

function Footer({
  campus,
  copy,
  catalog,
  light = false,
}: {
  campus: CampusPublic;
  copy: Copy;
  catalog: CampusCatalog;
  light?: boolean;
}) {
  if (!isSectionEnabled(campus, "footer")) return null;
  const muted = light ? "text-slate-500" : "text-slate-400";
  const heading = light ? "text-slate-900" : "text-white";
  const link = light
    ? "text-slate-600 transition hover:text-slate-900"
    : "text-slate-300 transition hover:text-white";
  const rule = light ? "border-slate-200" : "border-white/10";
  const chip = light
    ? "bg-white text-slate-700 ring-slate-200 hover:bg-slate-50 hover:text-slate-900"
    : "bg-white/5 text-slate-200 ring-white/10 hover:bg-white/10 hover:text-white";
  const socialBtn = light
    ? "bg-white text-slate-600 ring-slate-200 hover:bg-slate-50 hover:text-brand-700"
    : "bg-white/5 text-slate-300 ring-white/10 hover:bg-brand-600 hover:text-white hover:ring-brand-500";
  const phone = (campus.contact_phone || campus.phone || "").trim();
  const email = (campus.contact_email || campus.support_email || "").trim();
  const hours = (campus.contact_hours || "").trim();
  const address = (campus.contact_address || "").trim();
  const social = campusSocialLinksList(campus.social_links);
  const exploreItems = flattenCampusNav(buildCampusNav(campus, catalog, {
    onHome: true,
    copy: {
      placements: campus.placements,
      steps: campus.steps,
      advantages: campus.advantages,
      reviews: campus.reviews,
    },
  }));
  const supportLinks = [
    { to: "/contact", label: "Contact" },
    { to: "/verify", label: "Verify certificate" },
    { to: "/login", label: "Sign in" },
    { to: "/register", label: "Register" },
  ] as const;
  const legalLinks = [
    { to: "/legal/privacy", label: "Privacy" },
    { to: "/legal/terms", label: "Terms" },
    { to: "/legal/refund", label: "Refunds" },
  ] as const;

  return (
    <footer
      className={
        light
          ? "mt-auto border-t border-slate-200 bg-gradient-to-b from-slate-50 to-white text-slate-600"
          : "mt-auto relative overflow-hidden bg-slate-950 text-slate-300"
      }
    >
      {!light ? (
        <div
          className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-brand-500/70 to-transparent"
          aria-hidden
        />
      ) : null}
      {!light ? (
        <div
          className="pointer-events-none absolute -left-24 top-0 h-64 w-64 rounded-full bg-brand-600/10 blur-3xl"
          aria-hidden
        />
      ) : null}

      <div className="relative mx-auto grid max-w-6xl gap-10 px-4 py-12 sm:px-6 lg:grid-cols-[1.35fr_1fr_0.9fr_1fr] lg:gap-8 lg:py-16">
        <div className="min-w-0">
          <CampusBrandLink campus={campus} light={!light} />
          <p className={cx("mt-4 max-w-sm text-sm leading-7", muted)}>
            Career platform for {campus.display_name} — discover roles, prepare applications, and track progress with your campus.
          </p>
          {campus.hostname ? (
            <p className={cx("mt-3 inline-flex max-w-full items-center rounded-full px-2.5 py-1 text-[11px] font-medium tracking-wide ring-1", chip)}>
              <span className="truncate">{campus.hostname}</span>
            </p>
          ) : null}
          {social.length ? (
            <div className="mt-5 flex flex-wrap items-center gap-2" aria-label="Social media">
              {social.map((item) => (
                <a
                  key={item.key}
                  href={item.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={cx("inline-flex h-9 w-9 items-center justify-center rounded-full ring-1 transition", socialBtn)}
                  aria-label={item.label}
                  title={item.label}
                >
                  <SocialIcon network={item.key} className="h-4 w-4" />
                </a>
              ))}
            </div>
          ) : null}
        </div>

        <div>
          <p className={cx("text-xs font-semibold uppercase tracking-[0.16em]", heading)}>Explore</p>
          <ul className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2.5 text-sm">
            {exploreItems.map((item) => (
              <li key={`${item.label}-${item.kind === "route" ? item.to : item.href}`}>
                {item.kind === "route" ? (
                  <Link to={item.to} className={link}>{item.label}</Link>
                ) : (
                  <a href={item.href} className={link}>{item.label}</a>
                )}
              </li>
            ))}
          </ul>
        </div>

        <div>
          <p className={cx("text-xs font-semibold uppercase tracking-[0.16em]", heading)}>Support</p>
          <ul className="mt-4 space-y-2.5 text-sm">
            {supportLinks.map((item) => (
              <li key={item.to}>
                <Link to={item.to} className={link}>{item.label}</Link>
              </li>
            ))}
          </ul>
          <div className="mt-5 flex flex-wrap gap-2">
            {legalLinks.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className={cx("rounded-full px-2.5 py-1 text-[11px] font-medium ring-1 transition", chip)}
              >
                {item.label}
              </Link>
            ))}
          </div>
        </div>

        <div>
          <p className={cx("text-xs font-semibold uppercase tracking-[0.16em]", heading)}>Visit & call</p>
          <ul className="mt-4 space-y-3 text-sm">
            {phone ? (
              <li>
                <a href={`tel:${phone.replace(/\s+/g, "")}`} className={cx("inline-flex items-start gap-2.5", link)}>
                  <Phone className="mt-0.5 h-4 w-4 shrink-0 opacity-70" aria-hidden />
                  <span className="break-words">{phone}</span>
                </a>
              </li>
            ) : null}
            {email ? (
              <li>
                <a href={`mailto:${email}`} className={cx("inline-flex items-start gap-2.5", link)}>
                  <Mail className="mt-0.5 h-4 w-4 shrink-0 opacity-70" aria-hidden />
                  <span className="break-all">{email}</span>
                </a>
              </li>
            ) : null}
            {hours ? (
              <li className={cx("inline-flex items-start gap-2.5", muted)}>
                <Clock3 className="mt-0.5 h-4 w-4 shrink-0 opacity-70" aria-hidden />
                <span>{hours}</span>
              </li>
            ) : null}
            {address ? (
              <li className={cx("inline-flex items-start gap-2.5", muted)}>
                <Building2 className="mt-0.5 h-4 w-4 shrink-0 opacity-70" aria-hidden />
                <span className="break-words leading-6">{address}</span>
              </li>
            ) : null}
          </ul>
          <Link
            to="/contact"
            className={cx(
              "mt-5 inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold transition",
              light
                ? "bg-brand-600 text-white hover:bg-brand-700"
                : "bg-brand-600 text-white hover:bg-brand-500",
            )}
          >
            Talk to campus
            <ArrowRight className="h-3.5 w-3.5" aria-hidden />
          </Link>
        </div>
      </div>

      <div className={cx("relative border-t", rule)}>
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-5 text-sm sm:flex-row sm:flex-wrap sm:items-center sm:justify-between sm:px-6">
          <p className={cx("break-words", muted)}>{copy.copyright}</p>
          <a
            href="https://applyxai.com"
            className={cx(
              "inline-flex items-center gap-1.5 font-medium",
              light ? "text-slate-800 hover:text-slate-950" : "text-white/90 hover:text-white",
            )}
          >
            <Heart className="h-3.5 w-3.5 fill-rose-500 text-rose-500" aria-hidden />
            Powered by applyxai.com
          </a>
        </div>
      </div>
    </footer>
  );
}

function platformCopy(copy: Copy) {
  return {
    featuresTitle: copy.featuresTitle,
    featuresEyebrow: copy.featuresEyebrow,
    featuresBody: copy.featuresBody,
    features: copy.features,
    howTitle: copy.howTitle,
    howEyebrow: copy.howEyebrow,
    howBody: copy.howBody,
    howSteps: copy.howSteps,
    interviewTitle: copy.interviewTitle,
    interviewEyebrow: copy.interviewEyebrow,
    interviewBody: copy.interviewBody,
    interviewImage: copy.interviewImage,
    interviewVisualLabel: copy.interviewVisualLabel,
    interviewMockTitle: copy.interviewMockTitle,
    interviewMockBody: copy.interviewMockBody,
    interviewMockPoints: copy.interviewMockPoints,
    interviewLiveTitle: copy.interviewLiveTitle,
    interviewLiveBody: copy.interviewLiveBody,
    interviewLivePoints: copy.interviewLivePoints,
    interviewHighlights: copy.interviewHighlights,
  };
}

function ContactLines({ campus, compact = false }: { campus: CampusPublic; compact?: boolean }) {
  const email = (campus.contact_email || campus.support_email || "").trim();
  const phone = (campus.contact_phone || campus.phone || "").trim();
  const address = (campus.contact_address || "").trim();
  const hours = (campus.contact_hours || "").trim();
  const mapUrl = (campus.contact_map_url || "").trim();
  const locations = campus.locations || [];
  const primaryLocation =
    locations.find((loc) => loc.is_primary)
    || locations[0]
    || null;
  const showLocationList = !compact && locations.length > 0;
  const showPrimaryOnly = compact && Boolean(primaryLocation);
  if (!email && !phone && !address && !hours && !showLocationList && !showPrimaryOnly) return null;
  return (
    <div className="mt-4 space-y-2.5 text-sm">
      {email ? (
        <p className="break-all font-medium">
          <a className="underline underline-offset-2" href={`mailto:${email}`}>{email}</a>
        </p>
      ) : null}
      {phone && (compact || !showLocationList) ? <p className="break-words font-medium">{phone}</p> : null}
      {showLocationList ? (
        <ul className="space-y-2.5">
          {locations.map((loc) => {
            const line = formatCampusLocationLine(loc);
            const name = (loc.name || "").trim() || (loc.city || "").trim() || "Campus";
            return (
              <li key={loc.id || name} className="leading-6">
                <p className="font-semibold">{name}{loc.is_primary && locations.length > 1 ? " · Main" : ""}</p>
                {line ? <p className="opacity-90">{line}</p> : null}
                {loc.phone ? <p className="font-medium">{loc.phone}</p> : null}
              </li>
            );
          })}
        </ul>
      ) : showPrimaryOnly && primaryLocation ? (
        <div className="leading-6">
          <p className="font-semibold">
            {(primaryLocation.name || "").trim()
              || (primaryLocation.city || "").trim()
              || "Campus office"}
            {locations.length > 1 ? " · Main" : ""}
          </p>
          {formatCampusLocationLine(primaryLocation) ? (
            <p className="opacity-90">{formatCampusLocationLine(primaryLocation)}</p>
          ) : null}
          {primaryLocation.phone ? <p className="font-medium">{primaryLocation.phone}</p> : null}
          {locations.length > 1 ? (
            <p className="mt-1 text-xs opacity-80">+{locations.length - 1} more location{locations.length > 2 ? "s" : ""}</p>
          ) : null}
        </div>
      ) : address ? (
        <p className="leading-6 text-slate-600">
          {mapUrl ? (
            <a className="underline underline-offset-2" href={mapUrl} target="_blank" rel="noreferrer">
              {address}
            </a>
          ) : (
            address
          )}
        </p>
      ) : null}
      {hours ? <p className={compact ? "opacity-80" : "text-slate-500"}>{hours}</p> : null}
    </div>
  );
}

function contactCtaLabel(campus: CampusPublic, fallback = "Send a message"): string {
  return (campus.contact_cta_label || "").trim() || fallback;
}

function ClassicLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, joinHref, joinLabel, bannerStyle, catalog } = model;
  const coursesLayout = sectionLayoutId(campus, "courses");
  const featuresOn = isSectionEnabled(campus, "features") && Boolean(
    copy.featuresTitle || copy.featuresEyebrow || copy.featuresBody || copy.features.length,
  );
  const howOn = isSectionEnabled(campus, "how") && Boolean(
    copy.howTitle || copy.howEyebrow || copy.howBody || copy.howSteps.length,
  );
  const interviewOn = isSectionEnabled(campus, "interview") && Boolean(
    copy.interviewTitle
    || copy.interviewEyebrow
    || copy.interviewBody
    || copy.interviewImage
    || copy.interviewVisualLabel
    || copy.interviewMockTitle
    || copy.interviewMockBody
    || copy.interviewMockPoints.length
    || copy.interviewLiveTitle
    || copy.interviewLiveBody
    || copy.interviewLivePoints.length
    || copy.interviewHighlights.length,
  );
  const showPlatform = featuresOn || howOn || interviewOn;
  return (
    <div data-layout="classic" className="flex min-h-screen flex-col">
      <CampusBar campus={campus} nav />
      <main className="flex-1">
        {isSectionEnabled(campus, "hero") ? (
        <section className="relative overflow-hidden bg-brand-700 text-white" style={bannerStyle}>
          <div className="absolute inset-0 bg-gradient-to-br from-slate-950/45 via-brand-900/35 to-brand-800/25" aria-hidden />
          <div className="pointer-events-none absolute -left-24 top-10 h-64 w-64 rounded-full bg-brand-400/20 blur-3xl" aria-hidden />
          <div className="pointer-events-none absolute -right-16 bottom-0 h-72 w-72 rounded-full bg-white/10 blur-3xl" aria-hidden />
          <div className="relative mx-auto grid max-w-6xl gap-8 px-4 py-14 sm:gap-10 sm:px-6 sm:py-16 lg:grid-cols-[1.15fr_0.85fr] lg:items-center lg:py-24">
            <div className="min-w-0">
              <p className="inline-flex items-center rounded-full bg-white/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.18em] text-white/85 ring-1 ring-white/20 sm:text-xs">
                {kind}
              </p>
              <h1 className="campus-hero-title mt-5 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl lg:text-[3.15rem] lg:leading-[1.1]">
                {copy.headline}
              </h1>
              <p className="campus-hero-lede mt-4 max-w-lg text-base leading-7 text-white/85 sm:text-lg sm:leading-8">
                {copy.tagline}
              </p>
              <div className="campus-cta-row mt-8">
                <Cta
                  href={ctaHref}
                  className="inline-flex items-center justify-center rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-brand-700 shadow-sm hover:bg-brand-50"
                >
                  {copy.ctaLabel}
                </Cta>
                {campus.premium && ctaHref !== "/register" ? (
                  <Link
                    to="/register"
                    className="inline-flex items-center justify-center rounded-xl px-4 py-2.5 text-sm font-semibold text-white ring-1 ring-white/45 hover:bg-white/10"
                  >
                    Create a student account
                  </Link>
                ) : null}
              </div>
              {(campus.locations || []).length ? (
                <div className="mt-6 flex flex-wrap gap-2">
                  {(campus.locations || []).slice(0, 4).map((loc) => {
                    const label = (loc.city || loc.name || "").trim();
                    if (!label) return null;
                    return (
                      <a
                        key={loc.id || label}
                        href="#locations"
                        className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-white/90 ring-1 ring-white/20 hover:bg-white/15"
                      >
                        <Building2 className="h-3 w-3" aria-hidden />
                        {label}
                        {loc.is_primary && (campus.locations || []).length > 1 ? " · Main" : ""}
                      </a>
                    );
                  })}
                </div>
              ) : null}
            </div>
            <CampusWalkInEnquiry campusName={campus.display_name} />
          </div>
        </section>
        ) : null}
        <TrustCompaniesBar label="Companies students prepare for" />
        {showPlatform ? (
        <CampusPlatformSections
          campusName={campus.display_name}
          ctaHref={ctaHref}
          ctaLabel={copy.ctaLabel}
          showFeatures={featuresOn}
          showHow={howOn}
          showInterview={interviewOn}
          copy={platformCopy(copy)}
        />
        ) : null}
        <Notices campus={campus} />
        <CampusCoursesSection campus={campus} copy={copy} catalog={catalog} layout={coursesLayout} />
        <CampusAdvantageSection campus={campus} copy={copy} />
        <CampusStorySections campus={campus} copy={copy} />
        <CampusGalleryStrip campus={campus} copy={copy} catalog={catalog} />
        <CampusLocationsSection campus={campus} />
        {isSectionEnabled(campus, "join") && copy.steps.length > 0 ? (
        <section id="join" className="scroll-mt-24 border-y border-slate-200/70 bg-gradient-to-b from-slate-50/90 to-white">
          <div className="mx-auto grid max-w-6xl gap-5 px-4 py-10 sm:gap-6 sm:px-6 sm:py-12 lg:grid-cols-[1.2fr_0.8fr] lg:items-start">
            <div className="min-w-0 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/70 sm:p-6 lg:p-7">
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Get started</p>
              <h2 className="mt-1.5 text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{copy.stepsTitle}</h2>
              <ol className="mt-6 space-y-0">
                {copy.steps.map((step, index) => {
                  const Icon = STEP_ICONS[index % STEP_ICONS.length];
                  return (
                    <li key={step} className="relative flex gap-3.5 pb-5 last:pb-0">
                      {index < copy.steps.length - 1 ? (
                        <span className="absolute left-[1.125rem] top-9 h-[calc(100%-1.25rem)] w-px bg-brand-100" aria-hidden />
                      ) : null}
                      <span className="relative z-10 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-600 text-white shadow-sm">
                        <Icon className="h-3.5 w-3.5" aria-hidden />
                      </span>
                      <div className="min-w-0 pt-1">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-brand-700">Step {index + 1}</p>
                        <p className="mt-0.5 text-sm leading-6 text-slate-600">{step}</p>
                      </div>
                    </li>
                  );
                })}
              </ol>
              <div className="mt-2 border-t border-slate-100 pt-5">
                <JoinAction href={joinHref} label={joinLabel} />
              </div>
            </div>
            {isSectionEnabled(campus, "contact") ? (
            <div
              id="contact"
              className="scroll-mt-24 relative flex flex-col overflow-hidden rounded-2xl bg-brand-700 p-5 text-white shadow-sm ring-1 ring-brand-800/20 sm:p-6 lg:min-h-full lg:p-7"
            >
              <img
                src="/institute-hero.jpg"
                alt=""
                className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-20"
                loading="lazy"
              />
              <div className="absolute inset-0 bg-gradient-to-br from-brand-700/95 via-brand-700/90 to-brand-900/95" aria-hidden />
              <div className="relative flex flex-1 flex-col">
                <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-white/70">Talk to us</p>
                <h2 className="mt-1.5 text-lg font-semibold tracking-tight sm:text-xl">{copy.contactTitle}</h2>
                {copy.contactNote ? (
                  <p className="mt-2 text-sm leading-6 text-white/85">{copy.contactNote}</p>
                ) : null}
                <div className="mt-1 text-sm text-white [&_a]:text-white [&_a]:underline [&_a]:underline-offset-2">
                  <ContactLines campus={campus} compact />
                </div>
                <div className="mt-6 flex flex-col gap-2.5 sm:flex-row sm:flex-wrap">
                  <Link
                    to="/contact"
                    className="inline-flex items-center justify-center gap-2 rounded-lg bg-white px-3.5 py-2.5 text-sm font-semibold text-brand-700 hover:bg-brand-50"
                  >
                    {contactCtaLabel(campus, "Contact us")}
                    <ArrowRight className="h-4 w-4" aria-hidden />
                  </Link>
                  {(campus.locations || []).length > 1 ? (
                    <Link
                      to="/#locations"
                      className="inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2.5 text-sm font-semibold text-white ring-1 ring-white/35 hover:bg-white/10"
                    >
                      All locations
                    </Link>
                  ) : (
                    <Cta
                      href={ctaHref}
                      className="inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2.5 text-sm font-semibold text-white ring-1 ring-white/35 hover:bg-white/10"
                    >
                      {copy.ctaLabel}
                    </Cta>
                  )}
                </div>
              </div>
            </div>
            ) : null}
          </div>
        </section>
        ) : null}
        {showPlatform ? (
        <CampusFinalCta
          campusName={campus.display_name}
          ctaHref={ctaHref}
          ctaLabel={copy.ctaLabel}
        />
        ) : null}
      </main>
      <Footer campus={campus} copy={copy} catalog={catalog} />
    </div>
  );
}

function SplitLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, joinHref, joinLabel, catalog } = model;
  const sideNav = flattenCampusNav(buildCampusNav(campus, catalog, {
    onHome: true,
    copy: {
      placements: campus.placements,
      steps: campus.steps,
      advantages: campus.advantages,
      reviews: campus.reviews,
    },
  }));
  return (
    <div data-layout="split" className="flex min-h-screen flex-col lg:flex-row">
      <aside className="bg-brand-700 text-white lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-80 lg:shrink-0 lg:flex-col lg:justify-between">
        <div className="px-4 py-6 sm:px-6 sm:py-8">
          <div className="flex items-center gap-3 lg:block">
            <CampusMark campus={campus} light />
            {!campus.logo_url?.trim() ? (
              <div className="min-w-0 lg:mt-8">
                <p className="text-[0.65rem] font-medium uppercase tracking-[0.2em] text-white/70 sm:text-xs lg:mt-0">{kind}</p>
                <p className="mt-1 truncate text-xl font-semibold tracking-tight sm:text-2xl lg:mt-2 lg:whitespace-normal lg:break-words lg:text-3xl">{campus.display_name}</p>
              </div>
            ) : (
              <div className="min-w-0 lg:mt-6">
                <p className="text-[0.65rem] font-medium uppercase tracking-[0.2em] text-white/70 sm:text-xs">{kind}</p>
              </div>
            )}
          </div>
          <nav className="mt-5 flex flex-col gap-3 text-sm text-white/85 lg:mt-8" aria-label="Campus">
            {sideNav.map((item) =>
              item.kind === "route" ? (
                <Link key={`${item.to}-${item.label}`} to={item.to} className="hover:text-white">{item.label}</Link>
              ) : (
                <a key={`${item.href}-${item.label}`} href={item.href} className="hover:text-white">{item.label}</a>
              ),
            )}
          </nav>
        </div>
        <div className="hidden px-6 py-6 text-sm text-white/80 lg:block">
          <p className="break-all">{campus.hostname}</p>
          <ContactLines campus={campus} />
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col bg-white">
        <header className="flex items-center justify-between gap-3 border-b border-slate-200 px-4 py-3 sm:px-6 sm:py-4 lg:justify-end">
          <div className="min-w-0 lg:hidden">
            {campus.logo_url?.trim() ? (
              <img src={campus.logo_url} alt={campus.display_name} className="campus-brand-logo" />
            ) : (
              <span className="truncate font-semibold text-slate-900">{campus.display_name}</span>
            )}
          </div>
          <Cta href={ctaHref} className="inline-flex shrink-0 items-center rounded-lg bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700">{copy.ctaLabel}</Cta>
        </header>
        <main className="flex-1">
          <Notices campus={campus} className="px-4 pt-6 sm:px-6 sm:pt-8" />
          {isSectionEnabled(campus, "hero") ? (
          <section className="px-4 py-10 sm:px-6 sm:py-14 lg:px-10 lg:py-20">
            <h1 className="campus-hero-title max-w-2xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl lg:text-5xl">{copy.headline}</h1>
            <p className="campus-hero-lede mt-4 max-w-xl text-base leading-7 text-slate-600 sm:text-lg sm:leading-8">{copy.tagline}</p>
            <div className="campus-cta-row mt-8">
              <Cta href={ctaHref} className="inline-flex items-center justify-center rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-700">{copy.ctaLabel}</Cta>
            </div>
          </section>
          ) : null}
          <CampusCoursesSection
            campus={campus}
            copy={copy}
            catalog={catalog}
            layout={sectionLayoutId(campus, "courses")}
          />
          <CampusAdvantageSection campus={campus} copy={copy} />
          <CampusStorySections campus={campus} copy={copy} />
          <CampusGalleryStrip campus={campus} copy={copy} catalog={catalog} />
          {isSectionEnabled(campus, "join") && copy.steps.length > 0 ? (
          <section id="join" className="scroll-mt-24 bg-app-page px-4 py-10 sm:px-6 sm:py-14 lg:px-10">
            <h2 className="text-xl font-semibold tracking-tight sm:text-2xl">{copy.stepsTitle}</h2>
            <ol className="mt-8 grid gap-6 md:grid-cols-3">
              {copy.steps.map((step, index) => (
                <li key={step}>
                  <p className="text-3xl font-semibold text-brand-600">{index + 1}</p>
                  <p className="mt-2 text-sm leading-6 text-slate-600">{step}</p>
                </li>
              ))}
            </ol>
            <JoinAction href={joinHref} label={joinLabel} />
          </section>
          ) : null}
          {isSectionEnabled(campus, "contact") ? (
          <section id="contact" className="scroll-mt-24 px-4 py-10 sm:px-6 sm:py-14 lg:px-10">
            <h2 className="text-xl font-semibold tracking-tight sm:text-2xl">{copy.contactTitle}</h2>
            <p className="mt-3 max-w-xl text-sm leading-6 text-slate-600">{copy.contactNote}</p>
            <ContactLines campus={campus} />
            <Link to="/contact" className="mt-5 inline-flex rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700">
              {contactCtaLabel(campus)}
            </Link>
          </section>
          ) : null}
        </main>
        <Footer campus={campus} copy={copy} catalog={catalog} light />
      </div>
    </div>
  );
}

function EditorialLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, joinHref, joinLabel, bannerStyle, catalog } = model;
  return (
    <div data-layout="editorial" className="flex min-h-screen flex-col bg-white">
      <header className="mx-auto flex w-full max-w-3xl items-center justify-between gap-3 px-4 py-6 sm:px-6 sm:py-8">
        <CampusBrandLink campus={campus} />
        <Cta href={ctaHref} className="shrink-0 text-sm font-medium text-brand-700 hover:underline">{copy.ctaLabel}</Cta>
      </header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 pb-16 sm:px-6 sm:pb-20">
        {isSectionEnabled(campus, "hero") ? (
        <>
        <p className="text-xs font-medium uppercase tracking-[0.22em] text-brand-700">{kind}</p>
        <h1 className="campus-hero-title mt-5 text-3xl font-semibold tracking-tight text-slate-900 sm:text-5xl lg:text-6xl">{copy.headline}</h1>
        <p className="campus-hero-lede mt-5 text-lg leading-7 text-slate-600 sm:mt-6 sm:text-xl sm:leading-8">{copy.tagline}</p>
        <div className="mt-8">
          <Cta href={ctaHref} className="inline-flex items-center border-b-2 border-brand-600 pb-1 text-sm font-semibold text-slate-900">{copy.ctaLabel}</Cta>
        </div>
        {bannerStyle ? <div className="mt-10 h-40 rounded-2xl bg-brand-700 bg-cover bg-center sm:h-56" style={bannerStyle} /> : null}
        </>
        ) : null}
        <Notices campus={campus} className="pt-8" />
        <CampusCoursesSection campus={campus} copy={copy} catalog={catalog} layout={sectionLayoutId(campus, "courses")} />
        <CampusAdvantageSection campus={campus} copy={copy} />
        <CampusStorySections campus={campus} copy={copy} />
        <CampusGalleryStrip campus={campus} copy={copy} catalog={catalog} />
        {isSectionEnabled(campus, "join") && copy.steps.length > 0 ? (
        <section id="join" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
          <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.stepsTitle}</h2>
          <ol className="mt-6 space-y-6">
            {copy.steps.map((step, index) => (
              <li key={step} className="flex gap-5">
                <span className="text-2xl font-semibold text-brand-600">{index + 1}</span>
                <p className="pt-1 text-base leading-7 text-slate-700">{step}</p>
              </li>
            ))}
          </ol>
          <JoinAction
            href={joinHref}
            label={joinLabel}
            className="mt-8 inline-flex items-center gap-2 border-b-2 border-brand-600 pb-1 text-sm font-semibold text-slate-900"
          />
        </section>
        ) : null}
        {isSectionEnabled(campus, "contact") ? (
        <section id="contact" className="scroll-mt-24 mt-10 border-l-4 border-brand-600 pl-5">
          <h2 className="text-lg font-semibold">{copy.contactTitle}</h2>
          <p className="mt-2 text-sm leading-7 text-slate-600">{copy.contactNote}</p>
          <ContactLines campus={campus} />
          <Link to="/contact" className="mt-4 inline-flex text-sm font-semibold text-brand-700 hover:underline">
            {contactCtaLabel(campus, "Open contact page")}
          </Link>
        </section>
        ) : null}
      </main>
      <Footer campus={campus} copy={copy} catalog={catalog} light />
    </div>
  );
}

function SpotlightLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, joinHref, joinLabel, bannerStyle, catalog } = model;
  const spotlightNav = flattenCampusNav(buildCampusNav(campus, catalog, {
    onHome: true,
    copy: {
      placements: campus.placements,
      steps: campus.steps,
      advantages: campus.advantages,
      reviews: campus.reviews,
    },
  }));
  return (
    <div data-layout="spotlight" className="flex min-h-screen flex-col">
      {isSectionEnabled(campus, "hero") ? (
      <section className="relative flex min-h-[70vh] items-center justify-center bg-brand-700 px-4 pb-20 pt-28 text-center text-white sm:min-h-[78vh] sm:pb-24 sm:pt-24" style={bannerStyle}>
        <div className="absolute inset-x-0 top-0">
          <div className="campus-spotlight-top mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-4 sm:px-6 sm:py-5">
            <CampusBrandLink campus={campus} light />
            <nav className="campus-nav-scroll hidden min-w-0 flex-1 justify-end gap-6 text-sm text-white/80 md:flex" aria-label="Campus">
              {spotlightNav.map((item) =>
                item.kind === "route" ? (
                  <Link key={`${item.to}-${item.label}`} to={item.to} className="hover:text-white">{item.label}</Link>
                ) : (
                  <a key={`${item.href}-${item.label}`} href={item.href} className="hover:text-white">{item.label}</a>
                ),
              )}
            </nav>
            <Cta href={ctaHref} className="campus-spotlight-cta shrink-0 rounded-full bg-white px-3 py-2 text-sm font-medium text-brand-700 sm:px-4">{copy.ctaLabel}</Cta>
          </div>
        </div>
        <div className="max-w-3xl px-1">
          <p className="text-xs font-medium uppercase tracking-[0.2em] text-white/70 sm:text-sm">{kind}</p>
          <h1 className="campus-hero-title mt-4 text-3xl font-semibold tracking-tight sm:text-5xl lg:text-6xl">{copy.headline}</h1>
          <p className="campus-hero-lede mx-auto mt-4 max-w-xl text-base leading-7 text-white/85 sm:mt-5 sm:text-lg sm:leading-8">{copy.tagline}</p>
        </div>
      </section>
      ) : null}
      <Notices campus={campus} />
      <div className={isSectionEnabled(campus, "hero") ? "relative z-10 -mt-12 sm:-mt-16" : ""}>
        <CampusCoursesSection
          campus={campus}
          copy={copy}
          catalog={catalog}
          layout={sectionLayoutId(campus, "courses") === "classic" ? "spotlight" : sectionLayoutId(campus, "courses")}
        />
      </div>
      <CampusAdvantageSection campus={campus} copy={copy} />
      <CampusStorySections campus={campus} copy={copy} />
      <CampusGalleryStrip campus={campus} copy={copy} catalog={catalog} />
      {isSectionEnabled(campus, "join") && copy.steps.length > 0 ? (
      <section id="join" className="scroll-mt-24 bg-slate-950 text-white">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-16 sm:px-6 md:grid-cols-3">
          <h2 className="text-2xl font-semibold tracking-tight md:col-span-3">{copy.stepsTitle}</h2>
          {copy.steps.map((step, index) => (
            <p key={step} className="text-sm leading-7 text-white/80"><span className="mb-2 block text-lg font-semibold text-white">0{index + 1}</span>{step}</p>
          ))}
          <div className="md:col-span-3">
            <JoinAction
              href={joinHref}
              label={joinLabel}
              className="inline-flex items-center justify-center gap-2 rounded-full bg-white px-4 py-2.5 text-sm font-semibold text-brand-700 hover:bg-brand-50"
            />
          </div>
        </div>
      </section>
      ) : null}
      {isSectionEnabled(campus, "contact") ? (
      <section id="contact" className="scroll-mt-24 mx-auto max-w-2xl px-4 py-16 text-center">
        <h2 className="text-2xl font-semibold tracking-tight">{copy.contactTitle}</h2>
        <p className="mt-3 text-sm leading-7 text-slate-600">{copy.contactNote}</p>
        <div className="text-slate-800"><ContactLines campus={campus} /></div>
        <Link to="/contact" className="mt-6 inline-flex rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700">
          {contactCtaLabel(campus)}
        </Link>
      </section>
      ) : null}
      <Footer campus={campus} copy={copy} catalog={catalog} />
    </div>
  );
}

function StudioLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, joinHref, joinLabel, bannerStyle, catalog } = model;
  return (
    <div data-layout="studio" className="flex min-h-screen flex-col bg-app-page">
      <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-3 py-4 sm:px-6 sm:py-6">
        <header className="mb-4 flex items-center justify-between gap-3 rounded-2xl bg-white px-3 py-3 shadow-sm ring-1 ring-slate-200/80 sm:px-4">
          <CampusBrandLink campus={campus} />
          <Cta href={ctaHref} className="inline-flex shrink-0 items-center rounded-full bg-brand-600 px-3 py-2 text-sm font-medium text-white sm:px-4">{copy.ctaLabel}</Cta>
        </header>
        <main className="grid flex-1 gap-4 md:grid-cols-3">
          {isSectionEnabled(campus, "hero") ? (
          <section className="campus-studio-hero flex min-h-64 flex-col justify-end rounded-2xl bg-brand-700 p-5 text-white sm:min-h-72 sm:rounded-3xl sm:p-8 md:col-span-2" style={bannerStyle}>
            <p className="text-xs font-medium uppercase tracking-[0.18em] text-white/70">{kind}</p>
            <h1 className="campus-hero-title mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">{copy.headline}</h1>
            <p className="campus-hero-lede mt-3 max-w-lg text-sm leading-6 text-white/85">{copy.tagline}</p>
          </section>
          ) : null}
          {isSectionEnabled(campus, "contact") ? (
          <section id="contact" className="scroll-mt-24 rounded-2xl bg-white p-5 ring-1 ring-slate-200/80 sm:rounded-3xl sm:p-6">
            <h2 className="text-lg font-semibold">{copy.contactTitle}</h2>
            <p className="mt-3 text-sm leading-6 text-slate-600">{copy.contactNote}</p>
            <ContactLines campus={campus} />
            <Link to="/contact" className="mt-4 inline-flex text-sm font-semibold text-brand-700 hover:underline">
              {contactCtaLabel(campus)}
            </Link>
          </section>
          ) : null}
          <Notices campus={campus} className="md:col-span-3" />
          <CampusCoursesSection campus={campus} copy={copy} catalog={catalog} layout={sectionLayoutId(campus, "courses")} />
          <CampusAdvantageSection campus={campus} copy={copy} />
          <CampusStorySections campus={campus} copy={copy} />
          <CampusGalleryStrip campus={campus} copy={copy} catalog={catalog} />
          {isSectionEnabled(campus, "join") && copy.steps.length > 0 ? (
          <section id="join" className="scroll-mt-24 rounded-3xl bg-white p-6 ring-1 ring-slate-200/80 md:col-span-3">
            <h2 className="text-lg font-semibold">{copy.stepsTitle}</h2>
            <ol className="mt-4 grid gap-4 md:grid-cols-3">
              {copy.steps.map((step, index) => (
                <li key={step} className="rounded-2xl bg-app-page p-4 text-sm leading-6 text-slate-600">
                  <span className="mb-2 block text-xs font-semibold text-brand-700">Step {index + 1}</span>
                  {step}
                </li>
              ))}
            </ol>
            <JoinAction href={joinHref} label={joinLabel} />
          </section>
          ) : null}
        </main>
        <div className="mt-4 overflow-hidden rounded-3xl">
          <Footer campus={campus} copy={copy} catalog={catalog} />
        </div>
      </div>
    </div>
  );
}

const LAYOUTS: Record<SiteLayoutId, (props: { model: CampusHomeModel }) => ReactNode> = {
  classic: ClassicLayout,
  split: SplitLayout,
  editorial: EditorialLayout,
  spotlight: SpotlightLayout,
  studio: StudioLayout,
};

export function CampusHomeLayout({ campus }: { campus: CampusPublic }) {
  const { data: user } = useSession();
  const catalogQ = useCampusPublicCatalog();
  const catalog = catalogOrEmpty(catalogQ.data);
  const home = user ? homeFor(user) : null;
  const premium = Boolean(campus.premium);
  const guestJoinHref = premium ? "/register" : "/login";
  const guestJoinLabel = premium ? "Create a student account" : "Sign in";
  const joinHref = home || guestJoinHref;
  const joinLabel = home ? "Open workspace" : guestJoinLabel;
  const copy = campusPageCopy({
    name: campus.display_name,
    headline: campus.headline,
    tagline: campus.tagline,
    ctaLabel: campus.cta_label || (home ? "Open workspace" : guestJoinLabel),
    coursesTitle: campus.courses_title,
    coursesIntro: campus.courses_intro,
    galleryTitle: campus.gallery_title,
    galleryIntro: campus.gallery_intro,
    highlightsTitle: campus.highlights_title,
    highlights: campus.highlights,
    advantagesTitle: campus.advantages_title,
    advantages: (campus.advantages || []).slice(0, sectionHomeCount(campus.section_home_counts, "advantage")),
    placementsTitle: campus.placements_title,
    placements: (campus.placements || []).slice(0, sectionHomeCount(campus.section_home_counts, "placements")),
    reviewsTitle: campus.reviews_title,
    reviews: (campus.reviews || []).slice(0, sectionHomeCount(campus.section_home_counts, "reviews")),
    stepsTitle: campus.steps_title,
    steps: campus.steps,
    contactTitle: campus.contact_title,
    contactNote: campus.contact_note,
    copyright: campus.copyright,
    featuresTitle: campus.features_title,
    featuresEyebrow: campus.features_eyebrow,
    featuresBody: campus.features_body,
    features: (campus.features || []).slice(0, sectionHomeCount(campus.section_home_counts, "features")),
    howTitle: campus.how_title,
    howEyebrow: campus.how_eyebrow,
    howBody: campus.how_body,
    howSteps: (campus.how_steps || []).slice(0, sectionHomeCount(campus.section_home_counts, "how")),
    interviewTitle: campus.interview_title,
    interviewEyebrow: campus.interview_eyebrow,
    interviewBody: campus.interview_body,
    interviewImage: campus.interview_image,
    interviewVisualLabel: campus.interview_visual_label,
    interviewMockTitle: campus.interview_mock_title,
    interviewMockBody: campus.interview_mock_body,
    interviewMockPoints: campus.interview_mock_points,
    interviewLiveTitle: campus.interview_live_title,
    interviewLiveBody: campus.interview_live_body,
    interviewLivePoints: campus.interview_live_points,
    interviewHighlights: campus.interview_highlights,
  });
  const banner = campus.banner_url?.trim() || "/institute-hero.jpg";
  const bannerCss = JSON.stringify(banner).slice(1, -1);
  const model: CampusHomeModel = {
    campus,
    copy,
    catalog,
    kind: typeLabel(campus.institute_type),
    ctaHref: safeCta(campus.cta_url) || joinHref,
    joinHref,
    joinLabel,
    bannerStyle: {
      backgroundImage: `linear-gradient(rgba(15, 23, 42, 0.58), rgba(13, 148, 136, 0.55)), url("${bannerCss}")`,
      backgroundSize: "cover",
      backgroundPosition: "center",
      backgroundRepeat: "no-repeat",
    },
  };
  const Layout = LAYOUTS[siteLayout(campus.layout).id];
  return <Layout model={model} />;
}
