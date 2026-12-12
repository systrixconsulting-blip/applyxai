import { useMutation } from "@tanstack/react-query";
import {
  ArrowRight,
  Briefcase,
  Building2,
  CheckCircle2,
  ClipboardList,
  Heart,
  LogIn,
  Mail,
  MessageSquare,
  Mic2,
  Package,
  Quote,
  Rocket,
  Search,
  Sparkles,
  Ticket,
  TrendingUp,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";
import { useState, type CSSProperties, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { homeFor, useSession } from "../../auth/session";
import { Modal } from "../../components/Modal";
import { TrustCompaniesBar } from "../../components/TrustCompaniesBar";
import { Alert, Badge, Button, Spinner, cx } from "../../components/ui";
import { campusPageCopy } from "../../lib/campusPage";
import { siteLayout, type SiteLayoutId } from "../../lib/siteLayouts";
import { errorMessage } from "../../services/api";
import { site } from "../../services/endpoints";
import type { CampusPublic, InstituteEnquiryMarket } from "../../types";
import { CampusFinalCta, CampusPlatformSections } from "./CampusPlatformSections";

const ENQUIRY_SUGGESTIONS = [
  "Java fresher 2026",
  "Python developer",
  "Data analyst",
  "React frontend",
];

const PROGRAM_ICONS: LucideIcon[] = [Ticket, Mic2, ClipboardList];
const ADVANTAGE_ICONS: LucideIcon[] = [Wallet, Sparkles, Users];
const STEP_ICONS: LucideIcon[] = [Mail, LogIn, Rocket];
const PLACEMENT_IMAGES = [
  "/desktop-agent-discovery.jpg",
  "/resume-studio.jpg",
  "/interview-prep.jpg",
];
const REVIEW_AVATARS = [
  "/interviewer-portrait.png",
  "/mock-interviewer-host.jpg",
  "/mascot.png",
];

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
  bannerStyle?: CSSProperties;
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

export function CampusBar({ campus, nav = false }: { campus: CampusPublic; nav?: boolean }) {
  const { data: user } = useSession();
  const home = user ? homeFor(user) : null;
  const action = home ?? "/login";
  const actionLabel = home ? "Open workspace" : "Sign in";
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:gap-4 sm:px-6">
        <CampusBrandLink campus={campus} />
        {nav && (
          <nav
            className="campus-nav-scroll hidden min-w-0 flex-1 items-center justify-end gap-5 text-sm text-slate-600 lg:flex"
            aria-label="Campus"
          >
            <a href="#features" className="hover:text-slate-900">Features</a>
            <a href="#how" className="hover:text-slate-900">How it works</a>
            <a href="#interview" className="hover:text-slate-900">Interviews</a>
            <a href="#programs" className="hover:text-slate-900">Programs</a>
            <a href="#placements" className="hover:text-slate-900">Placements</a>
            <a href="#join" className="hover:text-slate-900">Join</a>
            <Link to="/contact" className="hover:text-slate-900">Contact</Link>
          </nav>
        )}
        <Link
          to={action}
          className="inline-flex shrink-0 items-center rounded-lg bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700"
        >
          {actionLabel}
        </Link>
      </div>
    </header>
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
      <aside className="rounded-2xl bg-white/10 p-5 ring-1 ring-white/20 backdrop-blur-sm sm:rounded-3xl sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-white">Walk-in Enquiry</h2>
            <p className="mt-1 text-sm text-white/75">Match your profile against past {campusName} job searches</p>
          </div>
          <span className="inline-flex items-center gap-1 text-xs font-medium text-white/80">
            <TrendingUp className="h-3.5 w-3.5" aria-hidden /> Live campus data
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

function Footer({ campus, copy, light = false }: { campus: CampusPublic; copy: Copy; light?: boolean }) {
  const muted = light ? "text-slate-500" : "text-slate-400";
  const heading = light ? "text-slate-900" : "text-white";
  const link = light ? "text-slate-600 hover:text-slate-900" : "text-slate-300 hover:text-white";
  const rule = light ? "border-slate-200" : "border-white/10";
  const explore = [
    { href: "#features", label: "Features", to: undefined as string | undefined },
    { href: "#how", label: "How it works", to: undefined },
    { href: "#interview", label: "Interviews", to: undefined },
    { href: "#programs", label: "Programs", to: undefined },
    { href: "#placements", label: "Placements", to: undefined },
    { href: "#join", label: "Join", to: undefined },
    { href: "/contact", label: "Contact", to: "/contact" },
  ];
  return (
    <footer className={light ? "mt-auto border-t border-slate-200 bg-gradient-to-b from-slate-50 to-white text-slate-600" : "mt-auto bg-slate-950 text-slate-300"}>
      <div className="mx-auto grid max-w-6xl gap-10 px-4 py-12 sm:px-6 md:grid-cols-[1.4fr_1fr_1fr] md:gap-8 md:py-14">
        <div className="min-w-0">
          <CampusBrandLink campus={campus} light={!light} />
          <p className={cx("mt-4 max-w-sm text-sm leading-6", muted)}>
            Career platform for {campus.display_name} — discover roles, prepare applications, and track progress with your campus.
          </p>
          <p className={cx("mt-3 break-all text-xs font-medium tracking-wide", muted)}>{campus.hostname}</p>
        </div>
        <div>
          <p className={cx("text-xs font-semibold uppercase tracking-[0.16em]", heading)}>Explore</p>
          <ul className="mt-4 grid grid-cols-2 gap-x-4 gap-y-2.5 text-sm">
            {explore.map((item) => (
              <li key={item.href}>
                {item.to ? (
                  <Link to={item.to} className={link}>{item.label}</Link>
                ) : (
                  <a href={item.href} className={link}>{item.label}</a>
                )}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className={cx("text-xs font-semibold uppercase tracking-[0.16em]", heading)}>Campus</p>
          <ul className="mt-4 space-y-2.5 text-sm">
            {campus.support_email && (
              <li>
                <a className={cx("break-all", link)} href={`mailto:${campus.support_email}`}>{campus.support_email}</a>
              </li>
            )}
            {campus.phone && <li className={cx("break-words", link)}>{campus.phone}</li>}
            <li><Link to="/privacy" className={link}>Privacy</Link></li>
            <li><Link to="/terms" className={link}>Terms</Link></li>
            <li><Link to="/login" className={link}>Sign in</Link></li>
          </ul>
        </div>
      </div>
      <div className={cx("border-t", rule)}>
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

function AdvantageBlock({ copy, variant }: { copy: Copy; variant: "band" | "page" | "light" | "editorial" | "tiles" }) {
  if (variant === "editorial") {
    return (
      <section id="advantage" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
        <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.advantagesTitle}</h2>
        <div className="mt-6 divide-y divide-slate-200">
          {copy.advantages.map((item) => (
            <article key={item.title} className="grid gap-2 py-6 sm:grid-cols-[11rem_1fr]">
              <h3 className="font-semibold text-slate-900">{item.title}</h3>
              <p className="text-sm leading-7 text-slate-600">{item.body}</p>
            </article>
          ))}
        </div>
      </section>
    );
  }
  if (variant === "tiles") {
    return (
      <section id="advantage" className="scroll-mt-24 md:col-span-3">
        <h2 className="mb-4 text-lg font-semibold text-slate-900">{copy.advantagesTitle}</h2>
        <div className="grid gap-4 md:grid-cols-3">
          {copy.advantages.map((item, index) => (
            <article key={item.title} className="rounded-3xl bg-slate-950 p-6 text-white">
              <p className="text-xs font-semibold text-white/50">0{index + 1}</p>
              <h3 className="mt-2 font-semibold">{item.title}</h3>
              <p className="mt-2 text-sm leading-6 text-white/75">{item.body}</p>
            </article>
          ))}
        </div>
      </section>
    );
  }
  if (variant === "page") {
    return (
      <section id="advantage" className="scroll-mt-24 border-t border-slate-200 bg-slate-950 px-4 py-10 text-white sm:px-6 sm:py-14 lg:px-10">
        <h2 className="text-xl font-semibold tracking-tight sm:text-2xl">{copy.advantagesTitle}</h2>
        <div className="mt-8 grid gap-8 md:grid-cols-3">
          {copy.advantages.map((item, index) => (
            <article key={item.title}>
              <p className="text-sm font-semibold text-white/50">0{index + 1}</p>
              <h3 className="mt-2 font-semibold">{item.title}</h3>
              <p className="mt-2 text-sm leading-6 text-white/75">{item.body}</p>
            </article>
          ))}
        </div>
      </section>
    );
  }
  if (variant === "light") {
    return (
      <section id="advantage" className="scroll-mt-24 mt-16 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">{copy.advantagesTitle}</h2>
          <div className="mt-8 grid gap-8 md:grid-cols-3">
            {copy.advantages.map((item, index) => (
              <article key={item.title}>
                <p className="text-sm font-semibold text-brand-700">0{index + 1}</p>
                <h3 className="mt-2 text-base font-semibold text-slate-900">{item.title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">{item.body}</p>
              </article>
            ))}
          </div>
        </div>
      </section>
    );
  }
  return (
    <section id="advantage" className="scroll-mt-24 relative overflow-hidden bg-slate-950 text-white">
      <img
        src="/institute-hero.jpg"
        alt=""
        className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-25"
        loading="lazy"
      />
      <div className="absolute inset-0 bg-gradient-to-br from-slate-950 via-slate-950/95 to-brand-900/70" aria-hidden />
      <div className="relative mx-auto max-w-6xl px-4 py-14 sm:px-6 sm:py-20">
        <div className="max-w-2xl">
          <p className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-brand-300">
            <Sparkles className="h-3.5 w-3.5" aria-hidden /> Why this campus
          </p>
          <h2 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">{copy.advantagesTitle}</h2>
        </div>
        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {copy.advantages.map((item, index) => {
            const Icon = ADVANTAGE_ICONS[index % ADVANTAGE_ICONS.length];
            return (
              <article
                key={item.title}
                className="rounded-2xl bg-white/[0.06] p-6 backdrop-blur-sm ring-1 ring-white/10"
              >
                <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-brand-500/20 text-brand-200 ring-1 ring-brand-400/30">
                  <Icon className="h-5 w-5" aria-hidden />
                </span>
                <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-brand-300">0{index + 1}</p>
                <h3 className="mt-2 text-lg font-semibold tracking-tight">{item.title}</h3>
                <p className="mt-3 text-sm leading-7 text-slate-300">{item.body}</p>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}

function PlacementCards({ copy, cardClass }: { copy: Copy; cardClass: string }) {
  return (
    <div className="mt-8 grid gap-4 md:grid-cols-3">
      {copy.placements.map((item, index) => (
        <article key={`${item.role}-${index}`} className={cardClass}>
          <div className="relative -mx-6 -mt-6 mb-5 overflow-hidden rounded-t-2xl">
            <img
              src={PLACEMENT_IMAGES[index % PLACEMENT_IMAGES.length]}
              alt=""
              className="h-28 w-full object-cover"
              loading="lazy"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-slate-950/50 to-transparent" aria-hidden />
            <span className="absolute bottom-3 left-4 inline-flex rounded-full bg-white/95 px-2.5 py-1 text-xs font-semibold text-brand-700">
              {item.year}
            </span>
          </div>
          <div className="flex items-center gap-2 text-brand-700">
            <Briefcase className="h-4 w-4" aria-hidden />
            <span className="text-xs font-semibold uppercase tracking-wide">Placement</span>
          </div>
          <h3 className="mt-2 text-lg font-semibold tracking-tight text-slate-900">{item.role}</h3>
          <p className="mt-1 flex items-center gap-1.5 text-sm font-medium text-slate-600">
            <Building2 className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden />
            {item.company}
          </p>
          <div className="mt-auto border-t border-slate-100 pt-4">
            <p className="text-sm text-slate-500">{item.student}</p>
          </div>
        </article>
      ))}
    </div>
  );
}

function ReviewCards({ copy, cardClass }: { copy: Copy; cardClass: string }) {
  return (
    <div className="mt-8 grid gap-4 md:grid-cols-3">
      {copy.reviews.map((item, index) => (
        <article key={`${item.name}-${index}`} className={cardClass}>
          <Quote className="h-7 w-7 text-brand-600/40" aria-hidden />
          <p className="mt-3 text-base leading-7 text-slate-700">{item.quote}</p>
          <div className="mt-auto flex items-center gap-3 border-t border-slate-100 pt-4">
            <img
              src={REVIEW_AVATARS[index % REVIEW_AVATARS.length]}
              alt=""
              className="h-10 w-10 rounded-full object-cover ring-2 ring-brand-100"
              loading="lazy"
            />
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-slate-900">{item.name}</p>
              <p className="truncate text-xs text-slate-500">{item.detail}</p>
            </div>
          </div>
        </article>
      ))}
    </div>
  );
}

function StorySections({ copy, variant }: { copy: Copy; variant: "classic" | "page" | "editorial" | "tiles" }) {
  const card = "flex h-full flex-col rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80";
  if (variant === "editorial") {
    return (
      <>
        <section id="placements" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
          <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.placementsTitle}</h2>
          <div className="mt-6 divide-y divide-slate-200">
            {copy.placements.map((item, index) => (
              <article key={`${item.role}-${index}`} className="grid gap-2 py-6 sm:grid-cols-[8rem_1fr]">
                <p className="text-sm font-semibold text-brand-700">{item.year}</p>
                <div>
                  <h3 className="font-semibold text-slate-900">{item.role}</h3>
                  <p className="mt-1 text-sm text-slate-700">{item.company}</p>
                  <p className="mt-1 text-sm text-slate-500">{item.student}</p>
                </div>
              </article>
            ))}
          </div>
        </section>
        <section id="reviews" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
          <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.reviewsTitle}</h2>
          <div className="mt-6 space-y-6">
            {copy.reviews.map((item, index) => (
              <blockquote key={`${item.name}-${index}`} className="border-l-4 border-brand-600 pl-5">
                <p className="text-base leading-7 text-slate-700">“{item.quote}”</p>
                <footer className="mt-2 text-sm text-slate-500">{item.name} · {item.detail}</footer>
              </blockquote>
            ))}
          </div>
        </section>
      </>
    );
  }
  if (variant === "tiles") {
    return (
      <>
        <section id="placements" className="scroll-mt-24 md:col-span-3">
          <h2 className="mb-4 text-lg font-semibold text-slate-900">{copy.placementsTitle}</h2>
          <PlacementCards copy={copy} cardClass="flex h-full flex-col rounded-3xl bg-white p-6 ring-1 ring-slate-200/80" />
        </section>
        <section id="reviews" className="scroll-mt-24 md:col-span-3">
          <h2 className="mb-4 text-lg font-semibold text-slate-900">{copy.reviewsTitle}</h2>
          <ReviewCards copy={copy} cardClass="flex h-full flex-col rounded-3xl bg-white p-6 ring-1 ring-slate-200/80" />
        </section>
      </>
    );
  }
  if (variant === "page") {
    return (
      <>
        <section id="placements" className="scroll-mt-24 border-t border-slate-200 bg-white px-4 py-10 sm:px-6 sm:py-14 lg:px-10">
          <h2 className="text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{copy.placementsTitle}</h2>
          <PlacementCards copy={copy} cardClass={card} />
        </section>
        <section id="reviews" className="scroll-mt-24 bg-app-page px-4 py-10 sm:px-6 sm:py-14 lg:px-10">
          <h2 className="text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{copy.reviewsTitle}</h2>
          <ReviewCards copy={copy} cardClass={card} />
        </section>
      </>
    );
  }
  return (
    <>
      <section id="placements" className="scroll-mt-24 bg-gradient-to-b from-white to-slate-50">
        <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6 sm:py-20">
          <div className="max-w-2xl">
            <p className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">
              <Briefcase className="h-3.5 w-3.5" aria-hidden /> Outcomes
            </p>
            <h2 className="mt-3 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">{copy.placementsTitle}</h2>
          </div>
          <PlacementCards copy={copy} cardClass={card} />
        </div>
      </section>
      <section id="reviews" className="scroll-mt-24 relative overflow-hidden bg-slate-50">
        <img
          src="/interview-prep.jpg"
          alt=""
          className="pointer-events-none absolute inset-y-0 right-0 hidden w-1/3 object-cover opacity-20 lg:block"
          loading="lazy"
        />
        <div className="relative mx-auto max-w-6xl px-4 py-14 sm:px-6 sm:py-20">
          <div className="max-w-2xl">
            <p className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">
              <Quote className="h-3.5 w-3.5" aria-hidden /> Voices
            </p>
            <h2 className="mt-3 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">{copy.reviewsTitle}</h2>
          </div>
          <ReviewCards copy={copy} cardClass={card} />
        </div>
      </section>
    </>
  );
}

function ContactLines({ campus }: { campus: CampusPublic }) {
  if (!campus.support_email && !campus.phone) return null;
  return (
    <div className="mt-4 space-y-2 text-sm font-medium">
      {campus.support_email && (
        <p className="break-all">
          <a className="underline" href={`mailto:${campus.support_email}`}>{campus.support_email}</a>
        </p>
      )}
      {campus.phone && <p className="break-words">{campus.phone}</p>}
    </div>
  );
}

function ClassicLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, bannerStyle } = model;
  return (
    <div data-layout="classic" className="flex min-h-screen flex-col">
      <CampusBar campus={campus} nav />
      <main className="flex-1">
        <section className="relative overflow-hidden bg-brand-700 text-white" style={bannerStyle}>
          <div className="absolute inset-0 bg-brand-900/20" aria-hidden />
          <div className="relative mx-auto grid max-w-6xl gap-8 px-4 py-12 sm:gap-10 sm:px-6 sm:py-16 lg:grid-cols-[1.2fr_0.8fr] lg:items-center lg:py-24">
            <div className="min-w-0">
              <p className="text-xs font-medium uppercase tracking-[0.18em] text-white/70 sm:text-sm">{kind}</p>
              <h1 className="campus-hero-title mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl">{copy.headline}</h1>
              <p className="campus-hero-lede mt-4 max-w-lg text-base leading-7 text-white/85 sm:text-lg sm:leading-8">{copy.tagline}</p>
              <div className="campus-cta-row mt-8">
                <Cta href={ctaHref} className="inline-flex items-center justify-center rounded-lg bg-white px-4 py-2.5 text-sm font-medium text-brand-700 hover:bg-brand-50">{copy.ctaLabel}</Cta>
                <Link to="/register" className="inline-flex items-center justify-center rounded-lg px-4 py-2.5 text-sm font-medium text-white ring-1 ring-white/40 hover:bg-white/10">Create a student account</Link>
              </div>
            </div>
            <CampusWalkInEnquiry campusName={campus.display_name} />
          </div>
        </section>
        <TrustCompaniesBar label="Companies students prepare for" />
        <CampusPlatformSections
          campusName={campus.display_name}
          ctaHref={ctaHref}
          ctaLabel={copy.ctaLabel}
        />
        <Notices campus={campus} />
        <section id="programs" className="scroll-mt-24 bg-gradient-to-b from-slate-50 to-white">
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6 sm:py-20">
            <div className="grid gap-8 lg:grid-cols-[0.9fr_1.1fr] lg:items-end">
              <div className="max-w-xl">
                <p className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">
                  <Ticket className="h-3.5 w-3.5" aria-hidden /> Programs
                </p>
                <h2 className="mt-3 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">{copy.highlightsTitle}</h2>
              </div>
              <div className="hidden overflow-hidden rounded-2xl lg:block">
                <img
                  src="/resume-studio.jpg"
                  alt=""
                  className="h-36 w-full object-cover"
                  loading="lazy"
                />
              </div>
            </div>
            <div className="mt-10 grid gap-5 md:grid-cols-3">
              {copy.highlights.map((item, index) => {
                const Icon = PROGRAM_ICONS[index % PROGRAM_ICONS.length];
                return (
                  <article
                    key={item.title}
                    className="relative overflow-hidden rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80"
                  >
                    <div className="absolute inset-x-0 top-0 h-1 bg-brand-600" aria-hidden />
                    <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                      <Icon className="h-5 w-5" aria-hidden />
                    </span>
                    <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-brand-700">0{index + 1}</p>
                    <h3 className="mt-2 text-lg font-semibold tracking-tight text-slate-900">{item.title}</h3>
                    <p className="mt-3 text-sm leading-7 text-slate-600">{item.body}</p>
                  </article>
                );
              })}
            </div>
          </div>
        </section>
        <AdvantageBlock copy={copy} variant="band" />
        <StorySections copy={copy} variant="classic" />
        <section id="join" className="scroll-mt-24 border-y border-slate-200/80 bg-white">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-14 sm:gap-12 sm:px-6 sm:py-20 lg:grid-cols-[1.15fr_0.85fr] lg:items-stretch">
            <div className="min-w-0">
              <p className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">
                <Rocket className="h-3.5 w-3.5" aria-hidden /> Get started
              </p>
              <h2 className="mt-3 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">{copy.stepsTitle}</h2>
              <ol className="mt-8 space-y-0">
                {copy.steps.map((step, index) => {
                  const Icon = STEP_ICONS[index % STEP_ICONS.length];
                  return (
                    <li key={step} className="relative flex gap-4 pb-8 last:pb-0">
                      {index < copy.steps.length - 1 ? (
                        <span className="absolute left-5 top-11 h-[calc(100%-1.75rem)] w-px bg-brand-100" aria-hidden />
                      ) : null}
                      <span className="relative z-10 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-600 text-white shadow-sm">
                        <Icon className="h-4 w-4" aria-hidden />
                      </span>
                      <div className="min-w-0 pt-1.5">
                        <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">Step {index + 1}</p>
                        <p className="mt-1 text-sm leading-7 text-slate-600 sm:text-base">{step}</p>
                      </div>
                    </li>
                  );
                })}
              </ol>
            </div>
            <div
              id="contact"
              className="scroll-mt-24 relative flex flex-col overflow-hidden rounded-3xl bg-brand-700 p-7 text-white sm:p-8"
            >
              <img
                src="/institute-hero.jpg"
                alt=""
                className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-30"
                loading="lazy"
              />
              <div className="absolute inset-0 bg-gradient-to-br from-brand-700/95 via-brand-700/90 to-brand-900/95" aria-hidden />
              <div className="relative flex flex-1 flex-col">
                <p className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.16em] text-white/70">
                  <MessageSquare className="h-3.5 w-3.5" aria-hidden /> Campus office
                </p>
                <h2 className="mt-3 text-xl font-semibold tracking-tight sm:text-2xl">{copy.contactTitle}</h2>
                <p className="mt-3 text-sm leading-7 text-white/85">{copy.contactNote}</p>
                <div className="mt-2 text-white [&_a]:text-white [&_a]:underline [&_a]:underline-offset-2">
                  <ContactLines campus={campus} />
                </div>
                <div className="mt-auto flex flex-wrap gap-3 pt-8">
                  <Link
                    to="/contact"
                    className="inline-flex items-center justify-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-brand-700 hover:bg-brand-50"
                  >
                    Contact us
                    <ArrowRight className="h-4 w-4" aria-hidden />
                  </Link>
                  <Cta
                    href={ctaHref}
                    className="inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white ring-1 ring-white/40 hover:bg-white/10"
                  >
                    {copy.ctaLabel}
                  </Cta>
                </div>
              </div>
            </div>
          </div>
        </section>
        <CampusFinalCta
          campusName={campus.display_name}
          ctaHref={ctaHref}
          ctaLabel={copy.ctaLabel}
        />
      </main>
      <Footer campus={campus} copy={copy} />
    </div>
  );
}

function SplitLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref } = model;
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
            <a href="#programs" className="hover:text-white">Programs</a>
            <a href="#advantage" className="hover:text-white">Advantage</a>
            <a href="#placements" className="hover:text-white">Placements</a>
            <a href="#reviews" className="hover:text-white">Reviews</a>
            <a href="#join" className="hover:text-white">How to join</a>
            <Link to="/contact" className="hover:text-white">Contact</Link>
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
          <section className="px-4 py-10 sm:px-6 sm:py-14 lg:px-10 lg:py-20">
            <h1 className="campus-hero-title max-w-2xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl lg:text-5xl">{copy.headline}</h1>
            <p className="campus-hero-lede mt-4 max-w-xl text-base leading-7 text-slate-600 sm:text-lg sm:leading-8">{copy.tagline}</p>
            <div className="campus-cta-row mt-8">
              <Cta href={ctaHref} className="inline-flex items-center justify-center rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-700">{copy.ctaLabel}</Cta>
            </div>
          </section>
          <section id="programs" className="scroll-mt-24 border-t border-slate-200 px-4 py-10 sm:px-6 sm:py-14 lg:px-10">
            <h2 className="text-xl font-semibold tracking-tight sm:text-2xl">{copy.highlightsTitle}</h2>
            <ol className="mt-8 divide-y divide-slate-200">
              {copy.highlights.map((item, index) => (
                <li key={item.title} className="grid gap-2 py-5 sm:grid-cols-[4rem_1fr]">
                  <span className="text-sm font-semibold text-brand-700">0{index + 1}</span>
                  <div>
                    <h3 className="font-semibold text-slate-900">{item.title}</h3>
                    <p className="mt-1 text-sm leading-6 text-slate-600">{item.body}</p>
                  </div>
                </li>
              ))}
            </ol>
          </section>
          <AdvantageBlock copy={copy} variant="page" />
          <StorySections copy={copy} variant="page" />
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
          </section>
          <section id="contact" className="scroll-mt-24 px-4 py-10 sm:px-6 sm:py-14 lg:px-10">
            <h2 className="text-xl font-semibold tracking-tight sm:text-2xl">{copy.contactTitle}</h2>
            <p className="mt-3 max-w-xl text-sm leading-6 text-slate-600">{copy.contactNote}</p>
            <Link to="/contact" className="mt-5 inline-flex rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700">
              Send a message
            </Link>
          </section>
        </main>
        <Footer campus={campus} copy={copy} light />
      </div>
    </div>
  );
}

function EditorialLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, bannerStyle } = model;
  return (
    <div data-layout="editorial" className="flex min-h-screen flex-col bg-white">
      <header className="mx-auto flex w-full max-w-3xl items-center justify-between gap-3 px-4 py-6 sm:px-6 sm:py-8">
        <CampusBrandLink campus={campus} />
        <Cta href={ctaHref} className="shrink-0 text-sm font-medium text-brand-700 hover:underline">{copy.ctaLabel}</Cta>
      </header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 pb-16 sm:px-6 sm:pb-20">
        <p className="text-xs font-medium uppercase tracking-[0.22em] text-brand-700">{kind}</p>
        <h1 className="campus-hero-title mt-5 text-3xl font-semibold tracking-tight text-slate-900 sm:text-5xl lg:text-6xl">{copy.headline}</h1>
        <p className="campus-hero-lede mt-5 text-lg leading-7 text-slate-600 sm:mt-6 sm:text-xl sm:leading-8">{copy.tagline}</p>
        <div className="mt-8">
          <Cta href={ctaHref} className="inline-flex items-center border-b-2 border-brand-600 pb-1 text-sm font-semibold text-slate-900">{copy.ctaLabel}</Cta>
        </div>
        {bannerStyle && <div className="mt-10 h-40 rounded-2xl bg-brand-700 bg-cover bg-center sm:h-56" style={bannerStyle} />}
        <Notices campus={campus} className="pt-8" />
        <section id="programs" className="scroll-mt-24 mt-14 border-t border-slate-200 pt-10">
          <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.highlightsTitle}</h2>
          <div className="mt-6 divide-y divide-slate-200">
            {copy.highlights.map((item) => (
              <article key={item.title} className="grid gap-2 py-6 sm:grid-cols-[11rem_1fr]">
                <h3 className="font-semibold text-slate-900">{item.title}</h3>
                <p className="text-sm leading-7 text-slate-600">{item.body}</p>
              </article>
            ))}
          </div>
        </section>
        <AdvantageBlock copy={copy} variant="editorial" />
        <StorySections copy={copy} variant="editorial" />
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
        </section>
        <section id="contact" className="scroll-mt-24 mt-10 border-l-4 border-brand-600 pl-5">
          <h2 className="text-lg font-semibold">{copy.contactTitle}</h2>
          <p className="mt-2 text-sm leading-7 text-slate-600">{copy.contactNote}</p>
          <ContactLines campus={campus} />
          <Link to="/contact" className="mt-4 inline-flex text-sm font-semibold text-brand-700 hover:underline">
            Open contact page
          </Link>
        </section>
      </main>
      <Footer campus={campus} copy={copy} light />
    </div>
  );
}

function SpotlightLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, bannerStyle } = model;
  return (
    <div data-layout="spotlight" className="flex min-h-screen flex-col">
      <section className="relative flex min-h-[70vh] items-center justify-center bg-brand-700 px-4 pb-20 pt-28 text-center text-white sm:min-h-[78vh] sm:pb-24 sm:pt-24" style={bannerStyle}>
        <div className="absolute inset-x-0 top-0">
          <div className="campus-spotlight-top mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-4 sm:px-6 sm:py-5">
            <CampusBrandLink campus={campus} light />
            <nav className="campus-nav-scroll hidden min-w-0 flex-1 justify-end gap-6 text-sm text-white/80 md:flex" aria-label="Campus">
              <a href="#programs" className="hover:text-white">Programs</a>
              <a href="#advantage" className="hover:text-white">Advantage</a>
              <a href="#placements" className="hover:text-white">Placements</a>
              <a href="#reviews" className="hover:text-white">Reviews</a>
              <a href="#join" className="hover:text-white">How to join</a>
              <Link to="/contact" className="hover:text-white">Contact</Link>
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
      <Notices campus={campus} />
      <section id="programs" className="scroll-mt-24 relative z-10 -mt-12 mx-auto grid w-full max-w-6xl gap-4 px-4 sm:-mt-16 md:grid-cols-3">
        {copy.highlights.map((item) => (
          <article key={item.title} className="rounded-2xl bg-white p-5 shadow-lg ring-1 ring-slate-200/80 sm:p-6">
            <h2 className="text-base font-semibold text-slate-900">{item.title}</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">{item.body}</p>
          </article>
        ))}
      </section>
      <AdvantageBlock copy={copy} variant="light" />
      <StorySections copy={copy} variant="classic" />
      <section id="join" className="scroll-mt-24 bg-slate-950 text-white">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-16 sm:px-6 md:grid-cols-3">
          <h2 className="text-2xl font-semibold tracking-tight md:col-span-3">{copy.stepsTitle}</h2>
          {copy.steps.map((step, index) => (
            <p key={step} className="text-sm leading-7 text-white/80"><span className="mb-2 block text-lg font-semibold text-white">0{index + 1}</span>{step}</p>
          ))}
        </div>
      </section>
      <section id="contact" className="scroll-mt-24 mx-auto max-w-2xl px-4 py-16 text-center">
        <h2 className="text-2xl font-semibold tracking-tight">{copy.contactTitle}</h2>
        <p className="mt-3 text-sm leading-7 text-slate-600">{copy.contactNote}</p>
        <div className="text-slate-800"><ContactLines campus={campus} /></div>
        <Link to="/contact" className="mt-6 inline-flex rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700">
          Send a message
        </Link>
      </section>
      <Footer campus={campus} copy={copy} />
    </div>
  );
}

function StudioLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, bannerStyle } = model;
  return (
    <div data-layout="studio" className="flex min-h-screen flex-col bg-app-page">
      <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-3 py-4 sm:px-6 sm:py-6">
        <header className="mb-4 flex items-center justify-between gap-3 rounded-2xl bg-white px-3 py-3 shadow-sm ring-1 ring-slate-200/80 sm:px-4">
          <CampusBrandLink campus={campus} />
          <Cta href={ctaHref} className="inline-flex shrink-0 items-center rounded-full bg-brand-600 px-3 py-2 text-sm font-medium text-white sm:px-4">{copy.ctaLabel}</Cta>
        </header>
        <main className="grid flex-1 gap-4 md:grid-cols-3">
          <section className="campus-studio-hero flex min-h-64 flex-col justify-end rounded-2xl bg-brand-700 p-5 text-white sm:min-h-72 sm:rounded-3xl sm:p-8 md:col-span-2" style={bannerStyle}>
            <p className="text-xs font-medium uppercase tracking-[0.18em] text-white/70">{kind}</p>
            <h1 className="campus-hero-title mt-3 max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">{copy.headline}</h1>
            <p className="campus-hero-lede mt-3 max-w-lg text-sm leading-6 text-white/85">{copy.tagline}</p>
          </section>
          <section id="contact" className="scroll-mt-24 rounded-2xl bg-white p-5 ring-1 ring-slate-200/80 sm:rounded-3xl sm:p-6">
            <h2 className="text-lg font-semibold">{copy.contactTitle}</h2>
            <p className="mt-3 text-sm leading-6 text-slate-600">{copy.contactNote}</p>
            <ContactLines campus={campus} />
            <Link to="/contact" className="mt-4 inline-flex text-sm font-semibold text-brand-700 hover:underline">
              Send a message
            </Link>
          </section>
          <Notices campus={campus} className="md:col-span-3" />
          <section id="programs" className="scroll-mt-24 md:col-span-3">
            <h2 className="sr-only">{copy.highlightsTitle}</h2>
            <div className="grid gap-4 md:grid-cols-3">
              {copy.highlights.map((item, index) => (
                <article key={item.title} className="rounded-3xl bg-white p-6 ring-1 ring-slate-200/80">
                  <p className="text-xs font-semibold text-brand-700">0{index + 1}</p>
                  <h3 className="mt-2 font-semibold text-slate-900">{item.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-slate-600">{item.body}</p>
                </article>
              ))}
            </div>
          </section>
          <AdvantageBlock copy={copy} variant="tiles" />
          <StorySections copy={copy} variant="tiles" />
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
          </section>
        </main>
        <div className="mt-4 overflow-hidden rounded-3xl">
          <Footer campus={campus} copy={copy} />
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
  const home = user ? homeFor(user) : null;
  const copy = campusPageCopy({
    name: campus.display_name,
    headline: campus.headline,
    tagline: campus.tagline,
    ctaLabel: campus.cta_label || (home ? "Open workspace" : ""),
    highlightsTitle: campus.highlights_title,
    highlights: campus.highlights,
    advantagesTitle: campus.advantages_title,
    advantages: campus.advantages,
    placementsTitle: campus.placements_title,
    placements: campus.placements,
    reviewsTitle: campus.reviews_title,
    reviews: campus.reviews,
    stepsTitle: campus.steps_title,
    steps: campus.steps,
    contactTitle: campus.contact_title,
    contactNote: campus.contact_note,
    copyright: campus.copyright,
  });
  const banner = campus.banner_url?.trim() || "/institute-hero.jpg";
  const bannerCss = JSON.stringify(banner).slice(1, -1);
  const model: CampusHomeModel = {
    campus,
    copy,
    kind: typeLabel(campus.institute_type),
    ctaHref: safeCta(campus.cta_url) || home || "/login",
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
