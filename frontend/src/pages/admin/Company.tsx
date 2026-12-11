import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Briefcase,
  CheckCircle2,
  ExternalLink,
  FileText,
  Globe,
  Loader2,
  Mail,
  MapPin,
  BookOpen,
  Pencil,
  Phone,
  Plus,
  RefreshCw,
  Search,
  Shield,
  SkipForward,
  Trash2,
  Users,
  XCircle,
} from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { TextInput } from "../../components/form";
import { Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { AdminTabNav, Alert, Badge, Button, ButtonLink, Card, EmptyState, Spinner, cx } from "../../components/ui";
import { formatDateTime, safeExternalUrl, STATUS_LABELS, STATUS_TONES } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { admin, adminJobSources } from "../../services/endpoints";
import { APPLICATION_STATUSES, type ApplicationStatus } from "../../types";
import { CompanyApproveCrawlModal, CompanyEditModal, CompanyProfilingModal, crawlHoursToTier } from "./CompanyModals";
import { CompanyApplyInstructionsModal, CompanyJobSourceCard } from "./CompanyJobSourceCard";
import { Table, Td, UserLink } from "./shared";

function companyInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${parts[0]![0] ?? ""}${parts[1]![0] ?? ""}`.toUpperCase();
  return name.trim().slice(0, 2).toUpperCase() || "?";
}

function CompanyLogoMark({ name, logoUrl, size = "md" }: { name: string; logoUrl?: string; size?: "md" | "lg" }) {
  const [failed, setFailed] = useState(false);
  const showImg = Boolean(logoUrl) && !failed;
  const box = size === "lg" ? "h-16 w-16 sm:h-20 sm:w-20 rounded-2xl text-base sm:text-lg" : "h-14 w-14 rounded-xl text-sm";
  return (
    <div
      className={cx(
        "flex shrink-0 items-center justify-center overflow-hidden bg-white font-semibold tracking-wide text-slate-600 shadow-sm ring-1 ring-slate-200/80",
        box,
      )}
      title={name}
    >
      {showImg ? (
        <img
          src={logoUrl}
          alt=""
          className="h-full w-full object-contain p-2"
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
        />
      ) : (
        <span aria-hidden className="bg-gradient-to-br from-slate-100 to-brand-50 px-2 py-3 text-brand-800">
          {companyInitials(name)}
        </span>
      )}
    </div>
  );
}

const ORIGIN_LABEL = { posting: "Posting", web: "Web", both: "Posting + web" } as const;

const PLATFORM_LABEL: Record<string, string> = {
  linkedin: "LinkedIn",
  naukri: "Naukri",
};

const COMPANY_TABS = ["overview", "jobs", "applications", "contacts", "candidates", "sources", "trust"] as const;
type CompanyTab = (typeof COMPANY_TABS)[number];

const OUTCOME_META: { key: ApplicationStatus; label: string; tone: "emerald" | "sky" | "amber" | "rose" | "slate"; icon: typeof CheckCircle2 }[] = [
  { key: "applied", label: "Applied", tone: "emerald", icon: CheckCircle2 },
  { key: "discovered", label: "Discovered", tone: "sky", icon: Search },
  { key: "skipped", label: "Skipped", tone: "amber", icon: SkipForward },
  { key: "failed", label: "Failed", tone: "rose", icon: XCircle },
];

const PROFILING_BADGE: Record<string, { label: string; tone: "slate" | "blue" | "green" | "red" }> = {
  idle: { label: "Not profiled", tone: "slate" },
  running: { label: "Profiling…", tone: "blue" },
  ready: { label: "Web profile ready", tone: "green" },
  failed: { label: "Profiling failed", tone: "red" },
};

const AI_TONES = { genuine: "green", doubt: "amber", scam: "red" } as const;
const AI_LABELS = { genuine: "Genuine", doubt: "Doubt", scam: "Likely scam" } as const;
const TRUST_TONES: Record<string, "green" | "amber" | "red" | "slate"> = {
  verified: "green",
  review: "amber",
  rejected: "red",
};

function platformLabel(platform?: string) {
  if (!platform) return "LinkedIn";
  return PLATFORM_LABEL[platform.toLowerCase()] ?? platform;
}

function FunnelBar({ breakdown }: { breakdown: Record<string, number> }) {
  const total = OUTCOME_META.reduce((n, row) => n + (breakdown[row.key] ?? 0), 0);
  if (total <= 0) {
    return <p className="text-sm text-slate-500">No automation outcomes yet for this company.</p>;
  }
  return (
    <div className="space-y-3">
      <div className="flex h-3 overflow-hidden rounded-full bg-slate-100">
        {OUTCOME_META.map((row) => {
          const count = breakdown[row.key] ?? 0;
          if (count <= 0) return null;
          const pct = (count / total) * 100;
          const color =
            row.tone === "emerald"
              ? "bg-emerald-500"
              : row.tone === "sky"
                ? "bg-sky-500"
                : row.tone === "amber"
                  ? "bg-amber-400"
                  : row.tone === "rose"
                    ? "bg-rose-500"
                    : "bg-slate-400";
          return (
            <div
              key={row.key}
              className={cx(color, "min-w-[2px] transition-all")}
              style={{ width: `${pct}%` }}
              title={`${row.label}: ${count}`}
            />
          );
        })}
      </div>
      <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {OUTCOME_META.map((row) => {
          const count = breakdown[row.key] ?? 0;
          const Icon = row.icon;
          return (
            <li key={row.key} className="flex items-center gap-2 rounded-lg border border-slate-100 px-3 py-2 text-sm">
              <Icon className="h-4 w-4 shrink-0 text-slate-400" aria-hidden />
              <span className="text-slate-600">{row.label}</span>
              <span className="ml-auto font-semibold tabular-nums text-slate-900">{count}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Fact({ label, value, empty = "—" }: { label: string; value?: ReactNode; empty?: string }) {
  const blank = value === null || value === undefined || value === "";
  return (
    <div className="min-w-0">
      <dt className="text-[11px] font-medium uppercase tracking-wide text-slate-400">{label}</dt>
      <dd className={cx("mt-1 text-sm font-medium leading-snug", blank ? "text-slate-400" : "text-slate-900")}>
        {blank ? empty : value}
      </dd>
    </div>
  );
}

function OverviewMetric({
  icon,
  label,
  value,
  hint,
  onClick,
}: {
  icon: ReactNode;
  label: string;
  value: ReactNode;
  hint?: string;
  onClick?: () => void;
}) {
  const className =
    "group min-w-0 rounded-2xl border border-slate-200/80 bg-white p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-brand-200 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/30";
  const inner = (
    <>
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wide text-slate-400">{label}</span>
        <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-slate-50 text-slate-500 ring-1 ring-slate-100 transition group-hover:bg-brand-50 group-hover:text-brand-700">
          {icon}
        </span>
      </div>
      <p className="mt-3 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{value}</p>
      {hint ? <p className="mt-1 text-xs leading-relaxed text-slate-500">{hint}</p> : null}
    </>
  );
  if (onClick) {
    return (
      <button type="button" onClick={onClick} className={className}>
        {inner}
      </button>
    );
  }
  return <div className={className}>{inner}</div>;
}

function formatIntelValue(value: unknown): ReactNode | undefined {
  if (value === null || value === undefined || value === "") return undefined;
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) {
    const items = value.map((item) => String(item || "").trim()).filter(Boolean);
    return items.length ? items.join(" · ") : undefined;
  }
  const text = String(value).trim();
  if (!text || text === "unknown") return undefined;
  if (/^https?:\/\//i.test(text)) {
    return (
      <a href={text} target="_blank" rel="noopener noreferrer" className="break-all font-medium text-brand-700 hover:underline">
        {text.replace(/^https?:\/\//, "").replace(/\/$/, "")}
      </a>
    );
  }
  return text;
}

function IntelligenceSection({
  title,
  description,
  fields,
}: {
  title: string;
  description: string;
  fields: { label: string; value: unknown }[];
}) {
  const rows = fields
    .map((field) => ({ label: field.label, value: formatIntelValue(field.value) }))
    .filter((field) => field.value !== undefined);
  if (rows.length === 0) return null;
  return (
    <section className="border-t border-slate-100 pt-5 first:border-t-0 first:pt-0">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
          <p className="mt-0.5 text-xs leading-relaxed text-slate-500">{description}</p>
        </div>
        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium tabular-nums text-slate-600">
          {rows.length}
        </span>
      </div>
      <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
        {rows.map((row) => (
          <Fact key={row.label} label={row.label} value={row.value} />
        ))}
      </dl>
    </section>
  );
}

function SocialLinkChip({ label, href }: { label: string; href: string }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-1.5 rounded-full bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-200/80 transition hover:bg-white hover:text-brand-700 hover:ring-brand-200"
    >
      {label}
      <ExternalLink className="h-3 w-3 opacity-50" aria-hidden />
    </a>
  );
}

type SocialKey = "linkedin" | "facebook" | "twitter" | "instagram" | "youtube" | "github" | "glassdoor";

const SOCIAL_META: { key: SocialKey; label: string; icon: ReactNode }[] = [
  {
    key: "linkedin",
    label: "LinkedIn",
    icon: (
      <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden>
        <path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.12 2.06 2.06 0 0 1 0 4.12zM7.12 20.45H3.56V9h3.56v11.45zM22.23 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.46c.98 0 1.77-.77 1.77-1.73V1.73C24 .77 23.21 0 22.23 0z" />
      </svg>
    ),
  },
  {
    key: "facebook",
    label: "Facebook",
    icon: (
      <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden>
        <path d="M22.68 0H1.32A1.32 1.32 0 0 0 0 1.32v21.36A1.32 1.32 0 0 0 1.32 24h11.5v-9.29H9.69v-3.62h3.13V8.41c0-3.1 1.89-4.79 4.66-4.79 1.33 0 2.47.1 2.8.14v3.24h-1.92c-1.5 0-1.8.72-1.8 1.77v2.32h3.6l-.47 3.62h-3.13V24h6.12A1.32 1.32 0 0 0 24 22.68V1.32A1.32 1.32 0 0 0 22.68 0z" />
      </svg>
    ),
  },
  {
    key: "twitter",
    label: "X",
    icon: (
      <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden>
        <path d="M18.9 1.15h3.29l-7.18 8.21L24 22.85h-7.4l-5.8-7.58-6.63 7.58H.86l7.68-8.78L0 1.15h7.59l5.24 6.93 6.07-6.93zm-1.15 19.48h1.82L6.43 3.01H4.47l13.28 17.62z" />
      </svg>
    ),
  },
  {
    key: "instagram",
    label: "Instagram",
    icon: (
      <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden>
        <path d="M12 2.16c3.2 0 3.58.01 4.85.07 3.25.15 4.77 1.69 4.92 4.92.06 1.27.07 1.65.07 4.85s-.01 3.58-.07 4.85c-.15 3.23-1.66 4.77-4.92 4.92-1.27.06-1.64.07-4.85.07s-3.58-.01-4.85-.07c-3.26-.15-4.77-1.7-4.92-4.92-.06-1.27-.07-1.64-.07-4.85s.01-3.58.07-4.85C2.38 3.92 3.9 2.38 7.15 2.23 8.42 2.17 8.8 2.16 12 2.16zm0-2.16C8.74 0 8.33.01 7.05.07 2.7.27.27 2.69.07 7.05.01 8.33 0 8.74 0 12s.01 3.67.07 4.95c.2 4.36 2.62 6.78 6.98 6.98C8.33 23.99 8.74 24 12 24s3.67-.01 4.95-.07c4.35-.2 6.78-2.62 6.98-6.98.06-1.28.07-1.69.07-4.95s-.01-3.67-.07-4.95C23.73 2.69 21.31.27 16.95.07 15.67.01 15.26 0 12 0zm0 5.84a6.16 6.16 0 1 0 0 12.32 6.16 6.16 0 0 0 0-12.32zM12 16a4 4 0 1 1 0-8 4 4 0 0 1 0 8zm6.41-11.85a1.44 1.44 0 1 0 0 2.88 1.44 1.44 0 0 0 0-2.88z" />
      </svg>
    ),
  },
  {
    key: "youtube",
    label: "YouTube",
    icon: (
      <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden>
        <path d="M23.5 6.2a3 3 0 0 0-2.12-2.12C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.38.58A3 3 0 0 0 .5 6.2 31.5 31.5 0 0 0 0 12a31.5 31.5 0 0 0 .5 5.8 3 3 0 0 0 2.12 2.12C4.5 20.5 12 20.5 12 20.5s7.5 0 9.38-.58a3 3 0 0 0 2.12-2.12A31.5 31.5 0 0 0 24 12a31.5 31.5 0 0 0-.5-5.8zM9.75 15.52V8.48L15.82 12l-6.07 3.52z" />
      </svg>
    ),
  },
  {
    key: "github",
    label: "GitHub",
    icon: (
      <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden>
        <path d="M12 .3a12 12 0 0 0-3.79 23.4c.6.11.82-.26.82-.58v-2.02c-3.34.73-4.04-1.61-4.04-1.61-.55-1.39-1.33-1.76-1.33-1.76-1.09-.74.08-.73.08-.73 1.2.09 1.84 1.24 1.84 1.24 1.07 1.84 2.81 1.31 3.5 1 .11-.77.42-1.31.76-1.61-2.66-.3-5.46-1.33-5.46-5.93 0-1.31.47-2.38 1.24-3.22-.12-.3-.54-1.52.12-3.18 0 0 1.01-.32 3.3 1.23a11.5 11.5 0 0 1 6 0c2.29-1.55 3.3-1.23 3.3-1.23.66 1.66.24 2.88.12 3.18.77.84 1.24 1.91 1.24 3.22 0 4.61-2.8 5.62-5.48 5.92.43.37.81 1.1.81 2.22v3.29c0 .32.22.7.82.58A12 12 0 0 0 12 .3z" />
      </svg>
    ),
  },
  {
    key: "glassdoor",
    label: "Glassdoor",
    icon: (
      <svg viewBox="0 0 24 24" className="h-4 w-4 fill-current" aria-hidden>
        <path d="M12 2a10 10 0 1 0 10 10A10 10 0 0 0 12 2zm0 3.2a2.4 2.4 0 1 1-2.4 2.4A2.4 2.4 0 0 1 12 5.2zm0 13.6a7.2 7.2 0 0 1-5.76-3 5.76 5.76 0 0 1 11.52 0 7.2 7.2 0 0 1-5.76 3z" />
      </svg>
    ),
  },
];

function HeaderLinkButton({
  label,
  href,
  icon,
}: {
  label: string;
  href?: string | null;
  icon: ReactNode;
}) {
  const safe = safeExternalUrl(href || "");
  if (safe) {
    return (
      <a
        href={safe}
        target="_blank"
        rel="noopener noreferrer"
        title={label}
        aria-label={label}
        className="inline-flex h-8 items-center gap-1 rounded-lg bg-emerald-50 px-2.5 text-xs font-medium text-emerald-700 ring-1 ring-emerald-200 transition hover:bg-emerald-100"
      >
        {icon}
        <span>{label}</span>
      </a>
    );
  }
  return (
    <span
      title="No link"
      aria-label={`${label}: no link`}
      className="inline-flex h-8 cursor-not-allowed items-center gap-1 rounded-lg bg-slate-50 px-2.5 text-xs font-medium text-slate-300 ring-1 ring-slate-200/70"
    >
      {icon}
      <span>{label}</span>
    </span>
  );
}

function HeaderSocialIcons({ social }: { social?: Partial<Record<SocialKey, string>> | null }) {
  return (
    <>
      {SOCIAL_META.map((item) => {
        const href = safeExternalUrl(social?.[item.key] || "");
        if (href) {
          return (
            <a
              key={item.key}
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              title={item.label}
              aria-label={item.label}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 transition hover:bg-emerald-100"
            >
              {item.icon}
            </a>
          );
        }
        return (
          <span
            key={item.key}
            title="No link"
            aria-label={`${item.label}: no link`}
            className="inline-flex h-8 w-8 cursor-not-allowed items-center justify-center rounded-lg bg-slate-50 text-slate-300 ring-1 ring-slate-200/70"
          >
            {item.icon}
          </span>
        );
      })}
    </>
  );
}

export function AdminCompanyPage() {
  const { company: encoded = "" } = useParams();
  const name = decodeURIComponent(encoded);
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const requested = searchParams.get("tab");
  // Legacy ?tab=profile is the same page as Overview now.
  const tab: CompanyTab =
    requested && COMPANY_TABS.includes(requested as CompanyTab) ? (requested as CompanyTab) : "overview";
  const setTab = (next: CompanyTab) => setSearchParams(next === "overview" ? {} : { tab: next }, { replace: true });
  useEffect(() => {
    if (requested === "profile") setSearchParams({}, { replace: true });
  }, [requested, setSearchParams]);

  const client = useQueryClient();
  const toast = useToast();
  const [contactQuery, setContactQuery] = useState("");
  const [appStatus, setAppStatus] = useState<ApplicationStatus | "">("");
  const [editing, setEditing] = useState(false);
  const [profilingGate, setProfilingGate] = useState(false);
  const [approveOpen, setApproveOpen] = useState(false);
  const [instructionsOpen, setInstructionsOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState("");

  const { data, isLoading, error, isFetching, refetch } = useQuery({
    queryKey: ["admin", "company", name],
    queryFn: () => admin.company(name),
    enabled: Boolean(name),
    refetchInterval: (q) => (q.state.data?.profiling?.status === "running" ? 4000 : false),
  });

  const enrich = useMutation({
    mutationFn: ({ companyName, website }: { companyName: string; website?: string }) =>
      admin.enrichCompany(companyName, website ? { website } : undefined),
    onSuccess: (updated, vars) => {
      client.setQueryData(["admin", "company", vars.companyName], updated);
      if (vars.companyName !== name) {
        void client.invalidateQueries({ queryKey: ["admin", "company", name] });
      }
      toast.success("Company profiling started — public web pages are being crawled for company details and contacts.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const approveJobSource = useMutation({
    mutationFn: async (hours: number) => {
      const updated = await admin.addCompanyJobSource(name);
      const key = updated.job_source?.key;
      if (key) {
        await adminJobSources.setCrawlTier(key, crawlHoursToTier(hours));
      }
      return admin.company(name);
    },
    onSuccess: (updated) => {
      client.setQueryData(["admin", "company", name], updated);
      void client.invalidateQueries({ queryKey: ["admin", "job-sources"] });
      setApproveOpen(false);
      toast.success("Company approved — job search crawl is scheduled.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const deleteCompany = useMutation({
    mutationFn: (confirmName: string) => admin.deleteCompany(name, confirmName),
    onSuccess: (result) => {
      setDeleteOpen(false);
      setDeleteConfirm("");
      void client.invalidateQueries({ queryKey: ["admin", "companies"] });
      void client.invalidateQueries({ queryKey: ["admin", "job-sources"] });
      void client.removeQueries({ queryKey: ["admin", "company", name] });
      toast.success(
        `Deleted ${result.company}: ${result.jobs_deleted} job${result.jobs_deleted === 1 ? "" : "s"}`
        + (result.source_deleted ? ", job source" : "")
        + ", and company profile.",
      );
      navigate("/admin/companies", { replace: true });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const requestProfiling = () => {
    const companyName = (data?.company || name || "").trim();
    const website = (data?.website || "").trim();
    if (!companyName || !/^https?:\/\/.+/i.test(website)) {
      setProfilingGate(true);
      return;
    }
    enrich.mutate({ companyName, website });
  };

  const profiling = data?.profiling;
  const profilingRunning = profiling?.status === "running" || enrich.isPending;
  const profilingBadge = PROFILING_BADGE[profiling?.status ?? "idle"] ?? PROFILING_BADGE.idle;

  const filteredContacts = useMemo(() => {
    const list = data?.contacts ?? [];
    const q = contactQuery.trim().toLowerCase();
    if (!q) return list;
    return list.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        c.email.toLowerCase().includes(q) ||
        c.phone.includes(q) ||
        (c.role ?? "").toLowerCase().includes(q),
    );
  }, [data?.contacts, contactQuery]);

  const filteredApplications = useMemo(() => {
    const list = data?.applications ?? [];
    if (!appStatus) return list;
    return list.filter((a) => a.status === appStatus);
  }, [data?.applications, appStatus]);

  const breakdown = data?.status_breakdown ?? {};
  const outcomeTotal = OUTCOME_META.reduce((n, row) => n + (breakdown[row.key] ?? 0), 0);
  const appsTotal = data?.applications_total ?? data?.applications?.length ?? 0;
  const contactsTotal = data?.contact_stats?.total ?? data?.contacts.length ?? 0;
  const candidatesTotal = data?.candidates?.length ?? data?.users ?? 0;
  const sourcesTotal = (data?.source_pages?.length ?? 0) + (data?.external_job_links?.length ?? 0);
  const portalsTotal = data?.portals?.length ?? 0;
  const headerLocation = data?.location || (data?.locations?.length ? data.locations.join(" · ") : "");
  const careersUrl =
    data?.intelligence?.careers?.careers_page_url
    || data?.intelligence?.careers?.job_search_page_url
    || data?.job_source?.career_page_url
    || (data?.external_job_links || []).find((link) => /career|job|join|hiring/i.test(link.url || ""))?.url
    || "";

  const tabs = useMemo(
    () =>
      data
        ? [
            { id: "overview" as const, label: "Overview" },
            { id: "jobs" as const, label: `Jobs (${data.jobs})` },
            { id: "applications" as const, label: `Applications (${appsTotal})` },
            { id: "contacts" as const, label: `Contacts (${contactsTotal})` },
            { id: "candidates" as const, label: `Candidates (${candidatesTotal})` },
            { id: "sources" as const, label: `Sources (${sourcesTotal})` },
            { id: "trust" as const, label: `Trust (${portalsTotal})` },
          ]
        : [],
    [data, appsTotal, contactsTotal, candidatesTotal, sourcesTotal, portalsTotal],
  );

  return (
    <>
      <Link
        to="/admin/companies"
        className="mb-5 inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 transition hover:text-slate-900"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden /> All companies
      </Link>
      {isLoading ? (
        <Spinner />
      ) : error || !data ? (
        <Alert kind="error">{errorMessage(error)}</Alert>
      ) : (
        <>
          <div
            className={cx(
              "relative mb-5 overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm",
              isFetching && "opacity-90 transition-opacity",
            )}
          >
            <div
              className="pointer-events-none absolute inset-0 bg-[linear-gradient(135deg,rgba(241,245,249,0.9)_0%,rgba(255,255,255,0.95)_45%,rgba(238,242,255,0.55)_100%)]"
              aria-hidden
            />
            <div className="relative flex flex-col gap-3 p-4 sm:p-5 lg:flex-row lg:items-center lg:justify-between lg:gap-4">
              <div className="flex min-w-0 items-center gap-3 sm:gap-4">
                <CompanyLogoMark name={data.company} logoUrl={data.logo_url} size="md" />
                <div className="min-w-0 space-y-1.5">
                  <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
                    <h1 className="truncate text-xl font-bold tracking-tight text-slate-900 sm:text-2xl">
                      {data.company}
                    </h1>
                    <Badge tone={profilingBadge.tone}>{profilingBadge.label}</Badge>
                    {data.ai ? <Badge tone={AI_TONES[data.ai.verdict]}>{AI_LABELS[data.ai.verdict]}</Badge> : null}
                    {data.trust ? (
                      <Badge tone={TRUST_TONES[data.trust.verdict] ?? "slate"}>{data.trust.verdict}</Badge>
                    ) : null}
                    {data.job_source?.verified_company || data.job_source?.admin_verified ? (
                      <Badge tone="green">Verified source</Badge>
                    ) : data.job_source ? (
                      <Badge tone="amber">Source linked</Badge>
                    ) : null}
                  </div>
                  <p className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-slate-500 sm:text-sm">
                    {headerLocation ? (
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                        {headerLocation}
                      </span>
                    ) : null}
                    {headerLocation && data.industry ? <span className="text-slate-300">·</span> : null}
                    {data.industry ? (
                      <span className="inline-flex items-center gap-1">
                        <Briefcase className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                        {data.industry}
                      </span>
                    ) : null}
                    {(headerLocation || data.industry) && data.last_seen ? <span className="text-slate-300">·</span> : null}
                    {data.last_seen ? <span>Active {formatDateTime(data.last_seen)}</span> : null}
                  </p>
                  <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                    <HeaderLinkButton
                      label="Website"
                      href={data.website}
                      icon={<Globe className="h-3.5 w-3.5" aria-hidden />}
                    />
                    <HeaderLinkButton
                      label="Careers"
                      href={careersUrl}
                      icon={<Briefcase className="h-3.5 w-3.5" aria-hidden />}
                    />
                    <span className="mx-0.5 hidden h-4 w-px bg-slate-200 sm:inline-block" aria-hidden />
                    <HeaderSocialIcons social={data.intelligence?.social} />
                  </div>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2 lg:justify-end">
                <Button size="sm" variant="secondary" onClick={() => void refetch()} disabled={isFetching}>
                  <RefreshCw className={cx("h-3.5 w-3.5", isFetching && "animate-spin")} aria-hidden /> Refresh
                </Button>
                <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
                  <Pencil className="h-3.5 w-3.5" aria-hidden /> Edit
                </Button>
                <Button size="sm" onClick={() => requestProfiling()} disabled={profilingRunning} loading={profilingRunning}>
                  {profilingRunning ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> Profiling…
                    </>
                  ) : (
                    <>
                      <Globe className="h-3.5 w-3.5" aria-hidden /> Profile
                    </>
                  )}
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={!data.job_source}
                  title={
                    data.job_source
                      ? "Edit apply instructions for this company career source"
                      : "Approve this company first to edit apply instructions"
                  }
                  onClick={() => setInstructionsOpen(true)}
                >
                  <BookOpen className="h-3.5 w-3.5" aria-hidden /> Instructions
                </Button>
                <Button
                  size="sm"
                  loading={approveJobSource.isPending}
                  disabled={approveJobSource.isPending}
                  title="Approve this employer as a company career source and set how often to search for jobs"
                  onClick={() => setApproveOpen(true)}
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden /> Approve &amp; enable crawl
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  title="Permanently delete this company, its job source, and all sourced jobs"
                  onClick={() => {
                    setDeleteConfirm("");
                    setDeleteOpen(true);
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden /> Delete
                </Button>
              </div>
            </div>
          </div>

          {profiling?.status === "failed" && profiling.error && (
            <div className="mb-4">
              <Alert kind="error">{profiling.error}</Alert>
            </div>
          )}

          <AdminTabNav tabs={tabs} value={tab} onChange={setTab} ariaLabel="Company dashboard sections" />

          <div role="tabpanel" className="min-h-[20rem]">
            {tab === "overview" && (() => {
              const intel = data.intelligence;
              const basic = intel?.basic;
              const locs = intel?.locations;
              const careers = intel?.careers;
              const ats = intel?.ats;
              const social = intel?.social;
              const coverageFilled = intel?.coverage?.filled ?? 0;
              const coverageTotal = intel?.coverage?.total ?? 0;
              const coveragePct = coverageTotal > 0 ? Math.round((coverageFilled / coverageTotal) * 100) : 0;
              const hasWebsite = Boolean(data.website);
              const hasLocation = Boolean(data.location || data.locations?.length);
              const hasIndustry = Boolean(data.industry);
              const hasAbout = Boolean(data.about);
              const socialLinks = [
                { label: "LinkedIn", value: social?.linkedin },
                { label: "Facebook", value: social?.facebook },
                { label: "X / Twitter", value: social?.twitter },
                { label: "Instagram", value: social?.instagram },
                { label: "YouTube", value: social?.youtube },
                { label: "GitHub", value: social?.github },
                { label: "Glassdoor", value: social?.glassdoor },
              ].filter((row) => formatIntelValue(row.value) !== undefined);
              const detailsSparse = !hasWebsite && !hasLocation && !hasIndustry && !hasAbout && socialLinks.length === 0;

              const basicFields = [
                      { label: "Registered company name", value: basic?.registered_name },
                      { label: "Brand / trading name", value: basic?.brand_name },
                      { label: "Company logo", value: basic?.logo_url },
                      { label: "Official website", value: basic?.website },
                      { label: "Company description", value: basic?.description },
                      { label: "Industry", value: basic?.industry },
                      { label: "Sub-industry", value: basic?.sub_industry },
                      { label: "Company type", value: basic?.company_type },
                      { label: "Founded year", value: basic?.founded_year },
                      { label: "Headquarters", value: basic?.headquarters },
                      { label: "Employee count / size range", value: basic?.employee_count_range },
                      { label: "Parent company", value: basic?.parent_company },
                      { label: "Subsidiaries", value: basic?.subsidiaries },
                      { label: "Company operating status", value: basic?.operating_status },
                      { label: "CIN / registration number", value: basic?.cin_registration_number },
                      { label: "Publicly listed stock symbol", value: basic?.stock_symbol },
              ];
              const locationFields = [
                      { label: "Headquarters address", value: locs?.headquarters_address },
                      { label: "Corporate office", value: locs?.corporate_office },
                      { label: "Branch offices", value: locs?.branch_offices },
                      { label: "Country", value: locs?.country },
                      { label: "State", value: locs?.state },
                      { label: "City", value: locs?.city },
                      { label: "PIN / ZIP code", value: locs?.pin_zip },
                      { label: "Street address", value: locs?.street_address },
                      { label: "Phone", value: locs?.phone },
                      { label: "Opening hours", value: locs?.opening_hours },
                      { label: "Google Maps location", value: locs?.google_maps_url },
                      { label: "Place ID", value: locs?.place_id },
                      { label: "Plus code", value: locs?.plus_code },
                      { label: "Latitude", value: locs?.latitude },
                      { label: "Longitude", value: locs?.longitude },
                      { label: "Development centres", value: locs?.development_centres },
                      { label: "Global delivery centres", value: locs?.global_delivery_centres },
                      { label: "Remote working locations", value: locs?.remote_working_locations },
                      { label: "Hiring locations", value: locs?.hiring_locations },
              ];
              const reputation = intel?.reputation;
              const reputationFields = [
                      { label: "Google overall rating", value: reputation?.google_rating },
                      { label: "Google review count", value: reputation?.google_review_count },
                      { label: "Glassdoor overall rating", value: reputation?.glassdoor_rating },
                      { label: "Glassdoor review count", value: reputation?.glassdoor_review_count },
                      { label: "Google price level", value: reputation?.google_price_level },
                      { label: "Maps scraped at", value: reputation?.maps_scraped_at },
              ];
              const careerFields = [
                      { label: "Official careers page URL", value: careers?.careers_page_url },
                      { label: "Job search page URL", value: careers?.job_search_page_url },
                      { label: "Current vacancies", value: careers?.current_vacancies_note },
                      { label: "Job categories", value: careers?.job_categories },
                      { label: "Hiring departments", value: careers?.hiring_departments },
                      { label: "Experience levels hired", value: careers?.experience_levels },
                      { label: "Fresher hiring", value: careers?.fresher_hiring },
                      { label: "Experienced professional hiring", value: careers?.experienced_hiring },
                      { label: "Internship opportunities", value: careers?.internship_opportunities },
                      { label: "Graduate programmes", value: careers?.graduate_programmes },
                      { label: "Campus recruitment", value: careers?.campus_recruitment },
                      { label: "Walk-in interviews", value: careers?.walk_in_interviews },
                      { label: "Apprenticeships", value: careers?.apprenticeships },
                      { label: "Remote job availability", value: careers?.remote_jobs },
                      { label: "Hybrid job availability", value: careers?.hybrid_jobs },
                      { label: "Contract employment", value: careers?.contract_employment },
                      { label: "Recruitment process", value: careers?.recruitment_process },
                      { label: "Typical interview rounds", value: careers?.typical_interview_rounds },
                      { label: "Recruitment FAQs", value: careers?.recruitment_faqs_url },
                      { label: "Public recruitment contact", value: careers?.public_recruitment_contact },
                      { label: "Employee referral programme", value: careers?.employee_referral_programme },
              ];
              const atsFields = [
                      { label: "ATS provider name", value: ats?.provider_name },
                      { label: "ATS portal URL", value: ats?.portal_url },
                      { label: "Job listing URL pattern", value: ats?.job_listing_url_pattern },
                      { label: "Application URL pattern", value: ats?.application_url_pattern },
                      { label: "Registration page URL", value: ats?.registration_page_url },
                      { label: "Login page URL", value: ats?.login_page_url },
                      { label: "Candidate account required", value: ats?.candidate_account_required },
                      { label: "Guest application supported", value: ats?.guest_application_supported },
                      { label: "Email verification required", value: ats?.email_verification_required },
                      { label: "Mobile OTP required", value: ats?.mobile_otp_required },
                      { label: "CAPTCHA present", value: ats?.captcha_present },
                      { label: "MFA requirements", value: ats?.mfa_requirements },
                      { label: "Resume upload formats", value: ats?.resume_upload_formats },
                      { label: "Cover letter required", value: ats?.cover_letter_required },
                      { label: "Mandatory application fields", value: ats?.mandatory_application_fields },
                      { label: "Candidate profile requirements", value: ats?.candidate_profile_requirements },
                      { label: "Screening questionnaire", value: ats?.screening_questionnaire },
                      { label: "Application status tracking", value: ats?.application_status_tracking },
                      { label: "Automation permission status", value: ats?.automation_permission_status },
                      { label: "Last portal verification date", value: ats?.last_portal_verification_date },
              ];
              const socialFields = [
                      { label: "LinkedIn", value: social?.linkedin },
                      { label: "Facebook", value: social?.facebook },
                      { label: "X / Twitter", value: social?.twitter },
                      { label: "Instagram", value: social?.instagram },
                      { label: "YouTube", value: social?.youtube },
                      { label: "GitHub", value: social?.github },
                      { label: "Glassdoor", value: social?.glassdoor },
              ];
              const hasIntelRows =
                basicFields.some((f) => formatIntelValue(f.value) !== undefined)
                || locationFields.some((f) => formatIntelValue(f.value) !== undefined)
                || reputationFields.some((f) => formatIntelValue(f.value) !== undefined)
                || careerFields.some((f) => formatIntelValue(f.value) !== undefined)
                || atsFields.some((f) => formatIntelValue(f.value) !== undefined)
                || socialFields.some((f) => formatIntelValue(f.value) !== undefined);

              const aboutText = (data.about || basic?.description || "").trim();

              return (
                <div className="space-y-6">
                  <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                    <OverviewMetric
                      icon={<Briefcase className="h-4 w-4" aria-hidden />}
                      label="Jobs"
                      value={data.jobs}
                      hint={`${outcomeTotal} outcomes`}
                      onClick={() => setTab("jobs")}
                    />
                    <OverviewMetric
                      icon={<CheckCircle2 className="h-4 w-4" aria-hidden />}
                      label="Applied"
                      value={data.applied}
                      hint={`${breakdown.skipped ?? 0} skipped · ${breakdown.failed ?? 0} failed`}
                      onClick={() => setTab("applications")}
                    />
                    <OverviewMetric
                      icon={<Users className="h-4 w-4" aria-hidden />}
                      label="Candidates"
                      value={candidatesTotal}
                      hint={`${data.search_filters} search filter${data.search_filters === 1 ? "" : "s"}`}
                      onClick={() => setTab("candidates")}
                    />
                    <OverviewMetric
                      icon={<Mail className="h-4 w-4" aria-hidden />}
                      label="Contacts"
                      value={contactsTotal}
                      hint={`${profiling?.sources_scraped ?? 0} pages crawled`}
                      onClick={() => setTab("contacts")}
                    />
                  </div>

                  <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem] xl:items-start">
                    <div className="space-y-6">
                      <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
                        <div className="flex flex-col gap-3 border-b border-slate-100 bg-gradient-to-r from-slate-50/80 to-white px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
                          <div>
                            <h2 className="text-base font-semibold text-slate-900">Profile</h2>
                            <p className="mt-0.5 text-sm text-slate-500">Public firmographics, social links, and summary.</p>
                          </div>
                          <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
                            <Pencil className="h-4 w-4" aria-hidden /> Edit
                          </Button>
                        </div>
                        <div className="px-5 py-5 sm:px-6">
                          {detailsSparse ? (
                            <div className="rounded-2xl border border-dashed border-slate-200 bg-slate-50/60 px-4 py-10 text-center">
                              <Globe className="mx-auto h-8 w-8 text-slate-300" aria-hidden />
                              <p className="mt-3 text-sm font-medium text-slate-800">No company details yet</p>
                              <p className="mx-auto mt-1 max-w-sm text-sm text-slate-500">
                                Add a website, or run company profiling to fill public firmographics.
                              </p>
                              <div className="mt-4 flex flex-wrap justify-center gap-2">
                                <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
                                  <Pencil className="h-4 w-4" aria-hidden /> Add details
                                </Button>
                                <Button size="sm" onClick={() => requestProfiling()} disabled={profilingRunning} loading={profilingRunning}>
                                  <Globe className="h-4 w-4" aria-hidden /> Run profiling
                                </Button>
                              </div>
                            </div>
                          ) : (
                            <div className="space-y-5">
                              {aboutText ? (
                                <p className="text-sm leading-relaxed text-slate-600">{aboutText}</p>
                              ) : null}
                              <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2 lg:grid-cols-3">
                                <Fact
                                  label="Website"
                                  value={
                                    data.website ? (
                                      <a href={data.website} target="_blank" rel="noopener noreferrer" className="break-all font-medium text-brand-700 hover:underline">
                                        {data.website.replace(/^https?:\/\//, "").replace(/\/$/, "")}
                                      </a>
                                    ) : undefined
                                  }
                                  empty="Not set"
                                />
                                <Fact label="Location" value={data.location || basic?.headquarters || undefined} empty="Not set" />
                                <Fact label="Industry" value={data.industry || basic?.industry || undefined} empty="Not set" />
                                {data.locations.length > 0 ? (
                                  <Fact label="Locations in postings" value={data.locations.join(" · ")} />
                                ) : null}
                              </dl>
                              {socialLinks.length > 0 ? (
                                <div className="border-t border-slate-100 pt-4">
                                  <p className="mb-2 text-[11px] font-medium uppercase tracking-wide text-slate-400">Social</p>
                                  <div className="flex flex-wrap gap-2">
                                    {socialLinks.map((row) => (
                                      <SocialLinkChip key={row.label} label={row.label} href={String(row.value)} />
                                    ))}
                                  </div>
                                </div>
                              ) : null}
                            </div>
                          )}
                        </div>
                      </section>

                      <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
                        <div className="flex flex-col gap-3 border-b border-slate-100 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <h2 className="text-base font-semibold text-slate-900">Web intelligence</h2>
                              <Badge tone={profilingBadge.tone}>{profilingBadge.label}</Badge>
                            </div>
                            <p className="mt-0.5 text-sm text-slate-500">
                              {intel?.collected_at
                                ? `Last collected ${formatDateTime(intel.collected_at)} · ${coverageFilled}/${coverageTotal} fields`
                                : "Careers, ATS, locations, and firmographics from public pages."}
                            </p>
                          </div>
                          <Button size="sm" variant="secondary" onClick={() => requestProfiling()} disabled={profilingRunning} loading={profilingRunning}>
                            {profilingRunning ? (
                              <>
                                <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Profiling…
                              </>
                            ) : (
                              <>
                                <Globe className="h-4 w-4" aria-hidden /> Run profiling
                              </>
                            )}
                          </Button>
                        </div>
                        <div className="space-y-5 px-5 py-5 sm:px-6">
                          <div>
                            <div className="mb-1.5 flex items-center justify-between text-xs text-slate-500">
                              <span>Profile coverage</span>
                              <span className="font-medium tabular-nums text-slate-700">{coveragePct}%</span>
                            </div>
                            <div className="h-2.5 overflow-hidden rounded-full bg-slate-100">
                              <div
                                className={cx(
                                  "h-full rounded-full transition-[width] duration-500",
                                  coveragePct >= 60 ? "bg-emerald-500" : coveragePct > 0 ? "bg-brand-500" : "bg-slate-200",
                                )}
                                style={{ width: `${Math.max(coveragePct, coveragePct > 0 ? 4 : 0)}%` }}
                              />
                            </div>
                          </div>
                          {!hasIntelRows ? (
                            <div className="rounded-2xl border border-dashed border-slate-200 bg-slate-50/50 px-4 py-10 text-center">
                              <Globe className="mx-auto h-8 w-8 text-slate-300" aria-hidden />
                              <p className="mt-3 text-sm font-medium text-slate-800">No web intelligence yet</p>
                              <p className="mx-auto mt-1 max-w-md text-sm text-slate-500">
                                Run company profiling to collect careers pages, social links, and public firmographics.
                              </p>
                            </div>
                          ) : (
                            <div className="space-y-1">
                              <IntelligenceSection
                                title="Basic information"
                                description="Registered identity, brand, industry, size, and operating status."
                                fields={basicFields}
                              />
                              <IntelligenceSection
                                title="Locations"
                                description="Headquarters, offices, delivery centres, and hiring geographies."
                                fields={locationFields}
                              />
                              <IntelligenceSection
                                title="Ratings & reviews"
                                description="Public Google Maps and Glassdoor overall ratings."
                                fields={reputationFields}
                              />
                              <IntelligenceSection
                                title="Careers & recruitment"
                                description="Careers URLs, hiring modes, process notes, and public recruitment contacts."
                                fields={careerFields}
                              />
                              <IntelligenceSection
                                title="ATS & application portal"
                                description="Applicant tracking system, account requirements, and automation signals."
                                fields={atsFields}
                              />
                              <IntelligenceSection
                                title="Social media"
                                description="Public LinkedIn, Facebook, X, Instagram, YouTube, GitHub, and Glassdoor pages."
                                fields={socialFields}
                              />
                            </div>
                          )}
                        </div>
                      </section>

                      <CompanyJobSourceCard companyName={name} detail={data} />
                    </div>

                    <aside className="space-y-4 xl:sticky xl:top-4">
                      <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
                        <div className="border-b border-slate-100 bg-slate-50/70 px-5 py-3">
                          <h3 className="text-sm font-semibold text-slate-900">Status</h3>
                        </div>
                        <div className="space-y-4 p-5">
                          <div className="flex flex-wrap gap-2">
                            <Badge tone={profilingBadge.tone}>{profilingBadge.label}</Badge>
                            {data.ai ? <Badge tone={AI_TONES[data.ai.verdict]}>{AI_LABELS[data.ai.verdict]}</Badge> : null}
                            {data.trust ? (
                              <Badge tone={TRUST_TONES[data.trust.verdict] ?? "slate"}>{data.trust.verdict}</Badge>
                            ) : null}
                          </div>
                          {data.ai?.summary ? (
                            <p className="text-sm leading-relaxed text-slate-600">{data.ai.summary}</p>
                          ) : null}
                          <dl className="grid gap-3">
                            <Fact
                              label="Trust score"
                              value={data.trust ? String(data.trust.trust_score) : undefined}
                              empty="—"
                            />
                            <Fact label="Employer portals" value={portalsTotal > 0 ? String(portalsTotal) : undefined} empty="None linked" />
                            <Fact
                              label="Job source"
                              value={
                                data.job_source
                                  ? `${data.job_source.key}${data.job_source.verified_company || data.job_source.admin_verified ? " · verified" : ""}`
                                  : undefined
                              }
                              empty="Not linked"
                            />
                            <Fact
                              label="Last profiled"
                              value={profiling?.last_enriched_at ? formatDateTime(profiling.last_enriched_at) : undefined}
                              empty="Not run yet"
                            />
                          </dl>
                          <div className="flex flex-col gap-2 pt-1">
                            <Button size="sm" variant="secondary" className="w-full justify-center" onClick={() => setTab("trust")}>
                              <Shield className="h-4 w-4" aria-hidden /> Trust & portals
                            </Button>
                            <ButtonLink to="/admin/portals" size="sm" variant="secondary" className="w-full justify-center">
                              All portals
                            </ButtonLink>
                          </div>
                        </div>
                      </section>

                      <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
                        <h3 className="mb-3 text-sm font-semibold text-slate-900">Automation funnel</h3>
                        <FunnelBar breakdown={breakdown} />
                      </section>

                      <section className="rounded-2xl border border-slate-200/80 bg-gradient-to-b from-slate-50 to-white p-5 shadow-sm">
                        <h3 className="mb-3 text-sm font-semibold text-slate-900">Jump to</h3>
                        <div className="grid grid-cols-2 gap-2">
                          {([
                            ["jobs", "Jobs", data.jobs],
                            ["applications", "Apps", appsTotal],
                            ["contacts", "Contacts", contactsTotal],
                            ["sources", "Sources", sourcesTotal],
                          ] as const).map(([id, label, count]) => (
                            <button
                              key={id}
                              type="button"
                              onClick={() => setTab(id)}
                              className="rounded-xl border border-slate-200/80 bg-white px-3 py-2.5 text-left shadow-sm transition hover:border-brand-200 hover:bg-brand-50/40"
                            >
                              <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">{label}</p>
                              <p className="mt-0.5 text-lg font-semibold tabular-nums text-slate-900">{count}</p>
                            </button>
                          ))}
                        </div>
                      </section>
                    </aside>
                  </div>
                </div>
              );
            })()}

            {tab === "jobs" && (
              <Card title="Jobs from automation">
                {data.job_list.length === 0 ? (
                  <EmptyState icon={<Briefcase className="h-10 w-10" />} title="No jobs yet">
                    Runs have not opened a posting at this company yet, or titles use a different spelling.
                    Run company profiling to collect public company details and contacts. Jobs appear from job search later.
                    <span className="mt-3 flex flex-wrap justify-center gap-2">
                      <Button size="sm" variant="secondary" onClick={() => requestProfiling()} disabled={profilingRunning} loading={profilingRunning}>
                        Run company profiling
                      </Button>
                    </span>
                  </EmptyState>
                ) : (
                  <Table head={["Job", "Source", "Location", "Applied", "Other", "Users", "First seen", "Last seen"]}>
                    {data.job_list.map((job) => {
                      const url = safeExternalUrl(job.job_url);
                      return (
                        <tr key={job.id} className="hover:bg-slate-50/80">
                          <Td className="max-w-xs font-medium text-slate-900">
                            {url ? (
                              <a
                                href={url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-start gap-1 hover:text-brand-700"
                              >
                                <span>{job.title}</span>
                                <ExternalLink className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden />
                              </a>
                            ) : (
                              job.title
                            )}
                          </Td>
                          <Td>
                            <Badge tone="slate">{platformLabel(job.platform)}</Badge>
                          </Td>
                          <Td className="max-w-[10rem] text-slate-600">{job.location || "—"}</Td>
                          <Td className="font-medium text-emerald-700">{job.applied}</Td>
                          <Td className="text-slate-600">{job.other}</Td>
                          <Td>{job.users}</Td>
                          <Td className="whitespace-nowrap text-slate-600">{job.discovered_at ? formatDateTime(job.discovered_at) : "—"}</Td>
                          <Td className="whitespace-nowrap text-slate-600">{job.last_seen ? formatDateTime(job.last_seen) : "—"}</Td>
                        </tr>
                      );
                    })}
                  </Table>
                )}
              </Card>
            )}

            {tab === "applications" && (
              <Card title="Applications">
                <div className="mb-4 flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setAppStatus("")}
                    className={cx(
                      "rounded-full px-3 py-1 text-xs font-medium ring-1 ring-inset transition-colors",
                      appStatus === "" ? "bg-slate-900 text-white ring-slate-900" : "bg-white text-slate-600 ring-slate-200 hover:bg-slate-50",
                    )}
                  >
                    All ({appsTotal})
                  </button>
                  {APPLICATION_STATUSES.filter((s) => (breakdown[s] ?? 0) > 0).map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => setAppStatus(s)}
                      className={cx(
                        "rounded-full px-3 py-1 text-xs font-medium ring-1 ring-inset transition-colors",
                        appStatus === s ? "bg-brand-600 text-white ring-brand-600" : "bg-white text-slate-600 ring-slate-200 hover:bg-slate-50",
                      )}
                    >
                      {STATUS_LABELS[s]} ({breakdown[s]})
                    </button>
                  ))}
                </div>
                {(data.applications?.length ?? 0) === 0 ? (
                  <EmptyState icon={<FileText className="h-10 w-10" />} title="No applications yet">
                    Automation has not recorded any outcomes for this company.
                  </EmptyState>
                ) : filteredApplications.length === 0 ? (
                  <EmptyState icon={<FileText className="h-10 w-10" />} title="No matches">
                    No applications with this status.
                  </EmptyState>
                ) : (
                  <>
                    {appsTotal > (data.applications?.length ?? 0) && (
                      <p className="mb-3 text-xs text-slate-500">
                        Showing latest {data.applications!.length} of {appsTotal} applications.
                      </p>
                    )}
                    <Table head={["Job", "Candidate", "Status", "Updated", "Notes"]}>
                      {filteredApplications.map((a) => {
                        const url = safeExternalUrl(a.job.job_url);
                        return (
                          <tr key={a.id} className="hover:bg-slate-50/80">
                            <Td className="max-w-xs">
                              <p className="font-medium text-slate-900">{a.job.title}</p>
                              <p className="mt-0.5 text-xs text-slate-500">
                                {platformLabel(a.job.platform)}
                                {a.job.location ? ` · ${a.job.location}` : ""}
                              </p>
                              {url && (
                                <a href={url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-flex items-center gap-1 text-xs text-brand-700 hover:underline">
                                  View posting <ExternalLink className="h-3 w-3" aria-hidden />
                                </a>
                              )}
                            </Td>
                            <Td>
                              <UserLink id={a.user_id} email={a.user_email} />
                            </Td>
                            <Td>
                              <Badge tone={STATUS_TONES[a.status]}>{STATUS_LABELS[a.status]}</Badge>
                            </Td>
                            <Td className="whitespace-nowrap text-slate-600">{a.updated_at ? formatDateTime(a.updated_at) : "—"}</Td>
                            <Td className="max-w-xs text-xs text-slate-600">
                              {a.status === "applied" && a.applied_at && (
                                <span className="block text-emerald-700">Applied {formatDateTime(a.applied_at)}</span>
                              )}
                              {a.failure_reason || "—"}
                            </Td>
                          </tr>
                        );
                      })}
                    </Table>
                  </>
                )}
              </Card>
            )}

            {tab === "contacts" && (
              <Card title="Contact directory">
                <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <p className="text-sm text-slate-500">
                    HR emails and phones from postings and web search. Applicant accounts are never listed.
                    {(data.contact_stats?.from_postings ?? 0) > 0 && (
                      <span className="mt-1 block text-xs text-slate-400">
                        {data.contact_stats!.from_postings} from postings · {data.contact_stats!.from_web} from web
                      </span>
                    )}
                  </p>
                  {data.contacts.length > 4 && (
                    <label className="relative block w-full sm:max-w-xs">
                      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                      <input
                        type="search"
                        placeholder="Filter contacts…"
                        value={contactQuery}
                        onChange={(e) => setContactQuery(e.target.value)}
                        className="w-full rounded-lg border border-slate-200 py-2 pl-9 pr-3 text-sm focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100"
                      />
                    </label>
                  )}
                </div>
                {filteredContacts.length === 0 ? (
                  <EmptyState icon={<Phone className="h-10 w-10" />} title={data.contacts.length ? "No matches" : "No contacts yet"}>
                    {data.contacts.length ? (
                      "Try a different search term."
                    ) : (
                      <>
                        Add a website and run company profiling so public pages can surface HR contacts.
                        <span className="mt-3 flex flex-wrap justify-center gap-2">
                          <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
                            Edit website
                          </Button>
                          <Button size="sm" variant="secondary" onClick={() => requestProfiling()} disabled={profilingRunning} loading={profilingRunning}>
                            Run company profiling
                          </Button>
                        </span>
                      </>
                    )}
                  </EmptyState>
                ) : (
                  <Table head={["Name", "Email", "Phone", "Source", "Found on"]}>
                    {filteredContacts.map((c, index) => {
                      const profile = safeExternalUrl(c.link);
                      const origin = c.origin ? ORIGIN_LABEL[c.origin] ?? c.origin : "—";
                      return (
                        <tr key={`${c.email}-${c.phone}-${c.name}-${index}`} className="hover:bg-slate-50/80">
                          <Td>
                            {profile ? (
                              <a href={profile} target="_blank" rel="noopener noreferrer" className="font-medium text-slate-900 hover:text-brand-700">
                                {c.name || "Hiring contact"}
                              </a>
                            ) : (
                              <span className="font-medium text-slate-900">{c.name || "—"}</span>
                            )}
                            {c.role && <p className="mt-1 text-xs text-slate-500">{c.role}</p>}
                          </Td>
                          <Td className="max-w-[14rem] truncate">
                            {c.email ? (
                              <a className="text-brand-700 hover:underline" href={`mailto:${c.email}`}>
                                {c.email}
                              </a>
                            ) : (
                              <span className="text-slate-400">—</span>
                            )}
                          </Td>
                          <Td className="whitespace-nowrap">
                            {c.phone ? (
                              <a className="inline-flex items-center gap-1 text-slate-900 hover:text-brand-700" href={`tel:${c.phone.replace(/\s/g, "")}`}>
                                <Phone className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                                {c.phone}
                              </a>
                            ) : (
                              <span className="text-slate-400">—</span>
                            )}
                          </Td>
                          <Td>
                            <Badge tone={c.origin === "web" ? "blue" : c.origin === "both" ? "green" : "slate"}>{origin}</Badge>
                          </Td>
                          <Td className="max-w-[12rem] text-slate-600">
                            {c.jobs.map((job) => job.title).join(", ")}
                            {(c.sources?.length ?? 0) > 0 && (
                              <ul className="mt-1 list-none space-y-0.5 text-xs">
                                {c.sources!.slice(0, 2).map((s) => {
                                  const src = safeExternalUrl(s.url);
                                  return (
                                    <li key={s.url}>
                                      {src ? (
                                        <a href={src} target="_blank" rel="noopener noreferrer" className="block max-w-[14rem] truncate text-brand-600 hover:underline">
                                          {s.title || "Web page"}
                                        </a>
                                      ) : (
                                        s.title
                                      )}
                                    </li>
                                  );
                                })}
                              </ul>
                            )}
                            {!c.jobs.length && !(c.sources?.length) && "—"}
                          </Td>
                        </tr>
                      );
                    })}
                  </Table>
                )}
              </Card>
            )}

            {tab === "candidates" && (
              <Card title="Candidates">
                <p className="mb-4 text-sm text-slate-500">
                  Users who ran automation on this company or listed it in search preferences.
                </p>
                {(data.candidates?.length ?? 0) === 0 ? (
                  <EmptyState icon={<Users className="h-10 w-10" />} title="No candidates yet">
                    Nobody has targeted or applied to this company in the app.
                  </EmptyState>
                ) : (
                  <Table head={["Candidate", "Applications", "Submitted", "Search filter", "Last activity"]}>
                    {data.candidates!.map((c) => (
                      <tr key={c.user_id} className="hover:bg-slate-50/80">
                        <Td>
                          <UserLink id={c.user_id} email={c.user_email} />
                        </Td>
                        <Td className="font-medium tabular-nums text-slate-900">{c.applications}</Td>
                        <Td className="font-medium tabular-nums text-emerald-700">{c.applied}</Td>
                        <Td>{c.in_search_filter ? <Badge tone="brand">Yes</Badge> : <span className="text-slate-400">—</span>}</Td>
                        <Td className="whitespace-nowrap text-slate-600">{c.last_seen ? formatDateTime(c.last_seen) : "—"}</Td>
                      </tr>
                    ))}
                  </Table>
                )}
              </Card>
            )}

            {tab === "sources" && (
              <div className="space-y-6">
                <Card title="Web profiling">
                  <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 text-sm">
                    <div>
                      <dt className="text-slate-500">Status</dt>
                      <dd className="mt-1">
                        <Badge tone={profilingBadge.tone}>{profilingBadge.label}</Badge>
                      </dd>
                    </div>
                    <div>
                      <dt className="text-slate-500">Pages scanned</dt>
                      <dd className="mt-1 font-semibold text-slate-900">{profiling?.sources_scraped ?? 0}</dd>
                    </div>
                    <div>
                      <dt className="text-slate-500">Last run</dt>
                      <dd className="mt-1 font-medium text-slate-900">
                        {profiling?.last_enriched_at ? formatDateTime(profiling.last_enriched_at) : "—"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-slate-500">Job links found</dt>
                      <dd className="mt-1 font-semibold text-slate-900">{data.external_job_links?.length ?? 0}</dd>
                    </div>
                  </dl>
                  <div className="mt-4 flex flex-wrap gap-2">
                    <Button size="sm" variant="secondary" onClick={() => requestProfiling()} disabled={profilingRunning} loading={profilingRunning}>
                      Run company profiling
                    </Button>
                    {!data.website && (
                      <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
                        Edit website
                      </Button>
                    )}
                  </div>
                </Card>

                <Card title="Scraped pages">
                  {(data.source_pages?.length ?? 0) === 0 ? (
                    <EmptyState icon={<Globe className="h-10 w-10" />} title="No scraped pages">
                      Run company profiling to crawl the company website and public web pages.
                      <span className="mt-3 flex flex-wrap justify-center gap-2">
                        <Button size="sm" variant="secondary" onClick={() => requestProfiling()} disabled={profilingRunning} loading={profilingRunning}>
                          Run company profiling
                        </Button>
                      </span>
                    </EmptyState>
                  ) : (
                    <ul className="space-y-2 text-sm">
                      {data.source_pages!.map((page) => {
                        const url = safeExternalUrl(page.url);
                        return (
                          <li key={page.url} className="flex items-start gap-2 rounded-lg border border-slate-100 px-3 py-2.5">
                            <Globe className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" aria-hidden />
                            {url ? (
                              <a href={url} target="_blank" rel="noopener noreferrer" className="font-medium text-brand-700 hover:underline break-all">
                                {page.title || page.url}
                              </a>
                            ) : (
                              <span>{page.title || page.url}</span>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </Card>

                <Card title="Job links from web research">
                  <p className="mb-4 text-sm text-slate-500">
                    LinkedIn, Naukri, Greenhouse, Lever, and careers URLs found during profiling.
                  </p>
                  {(data.external_job_links?.length ?? 0) === 0 ? (
                    <EmptyState icon={<Briefcase className="h-10 w-10" />} title="No web job links">
                      Run company profiling from this page to collect public career and job-board links.
                    </EmptyState>
                  ) : (
                    <ul className="space-y-2 text-sm">
                      {data.external_job_links!.map((link) => {
                        const url = safeExternalUrl(link.url);
                        return (
                          <li key={link.url} className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-100 px-3 py-2.5">
                            {url ? (
                              <a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-medium text-brand-700 hover:underline break-all">
                                {link.title || link.url}
                                <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden />
                              </a>
                            ) : (
                              <span>{link.title || link.url}</span>
                            )}
                            {link.known_in_app && <Badge tone="green">Also in automation</Badge>}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </Card>
              </div>
            )}

            {tab === "trust" && (
              <div className="space-y-6">
                <Card title="Company trust">
                  {data.trust ? (
                    <div className="space-y-3 text-sm">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={TRUST_TONES[data.trust.verdict] ?? "slate"}>{data.trust.verdict}</Badge>
                        <span className="font-semibold text-slate-900">Score {data.trust.trust_score}</span>
                        {data.trust.company_domain && <span className="text-slate-500">{data.trust.company_domain}</span>}
                        {data.trust.checked_at && (
                          <span className="text-slate-500">Checked {formatDateTime(data.trust.checked_at)}</span>
                        )}
                      </div>
                      {data.trust.summary && <p className="text-slate-600">{data.trust.summary}</p>}
                      {(data.trust.red_flags?.length ?? 0) > 0 && (
                        <div>
                          <p className="font-medium text-slate-700">Red flags</p>
                          <ul className="mt-1 list-disc pl-5 text-slate-600">
                            {data.trust.red_flags.map((f) => (
                              <li key={f}>{f}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {(data.trust.positive_signals?.length ?? 0) > 0 && (
                        <div>
                          <p className="font-medium text-slate-700">Positive signals</p>
                          <ul className="mt-1 list-disc pl-5 text-slate-600">
                            {data.trust.positive_signals.map((f) => (
                              <li key={f}>{f}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </div>
                  ) : (
                    <EmptyState icon={<Shield className="h-10 w-10" />} title="No trust record">
                      Trust is recorded when jobs for this company are verified.
                    </EmptyState>
                  )}
                </Card>

                <Card title="Employer portals">
                  {(data.portals?.length ?? 0) === 0 ? (
                    <EmptyState icon={<Globe className="h-10 w-10" />} title="No portals linked">
                      Career / ATS hosts appear here when jobs for this company are ingested.
                      <span className="mt-3 flex flex-wrap justify-center gap-2">
                        <ButtonLink to="/admin/portals" size="sm" variant="secondary">
                          Open portals
                        </ButtonLink>
                      </span>
                    </EmptyState>
                  ) : (
                    <Table head={["Host", "ATS", "Status", "Career URL", "Enabled"]}>
                      {data.portals!.map((p) => {
                        const url = safeExternalUrl(p.career_url);
                        return (
                          <tr key={p.id} className="hover:bg-slate-50/80">
                            <Td className="font-medium text-slate-900">{p.host}</Td>
                            <Td>
                              <Badge tone="slate">{p.ats_type || "custom"}</Badge>
                            </Td>
                            <Td>
                              <Badge tone={p.enabled ? "green" : "amber"}>{p.status}</Badge>
                            </Td>
                            <Td className="max-w-xs">
                              {url ? (
                                <a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-brand-700 hover:underline break-all">
                                  {p.career_url}
                                  <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden />
                                </a>
                              ) : (
                                <span className="text-slate-400">—</span>
                              )}
                            </Td>
                            <Td>{p.enabled ? "Yes" : "No"}</Td>
                          </tr>
                        );
                      })}
                    </Table>
                  )}
                </Card>
              </div>
            )}
          </div>

          <CompanyEditModal
            company={editing ? name : null}
            onClose={() => setEditing(false)}
            onSaved={(saved) => {
              if (saved !== name) navigate(`/admin/companies/${encodeURIComponent(saved)}`, { replace: true });
              else void client.invalidateQueries({ queryKey: ["admin", "company", name] });
            }}
          />
          <CompanyProfilingModal
            company={profilingGate ? name : null}
            initialName={data.company || name}
            initialWebsite={data.website || ""}
            onClose={() => setProfilingGate(false)}
            onReady={(savedName, website) => {
              if (savedName !== name) {
                navigate(`/admin/companies/${encodeURIComponent(savedName)}`, { replace: true });
              }
              enrich.mutate({ companyName: savedName, website });
            }}
          />
          <CompanyApproveCrawlModal
            open={approveOpen}
            companyName={data.company || name}
            initialHours={data.job_source?.crawl_interval_hours || 24}
            loading={approveJobSource.isPending}
            onClose={() => setApproveOpen(false)}
            onConfirm={(hours) => approveJobSource.mutate(hours)}
          />
          <CompanyApplyInstructionsModal
            companyName={name}
            sourceKey={data.job_source?.key}
            applyInstructions={data.job_source?.apply_instructions}
            open={instructionsOpen}
            onClose={() => setInstructionsOpen(false)}
          />
          <Modal
            open={deleteOpen}
            onClose={() => {
              if (deleteCompany.isPending) return;
              setDeleteOpen(false);
              setDeleteConfirm("");
            }}
            title="Delete this company?"
            footer={
              <>
                <Button
                  variant="secondary"
                  disabled={deleteCompany.isPending}
                  onClick={() => {
                    setDeleteOpen(false);
                    setDeleteConfirm("");
                  }}
                >
                  Cancel
                </Button>
                <Button
                  variant="danger"
                  loading={deleteCompany.isPending}
                  disabled={deleteConfirm.trim().toLowerCase() !== (data.company || name).trim().toLowerCase()}
                  onClick={() => deleteCompany.mutate(deleteConfirm.trim())}
                >
                  Delete permanently
                </Button>
              </>
            }
          >
            <p className="text-sm text-slate-700">
              This permanently removes <span className="font-semibold text-slate-900">{data.company || name}</span>,
              its career job source, all sourced jobs (and related applications), trust/AI reviews, and the
              full company directory profile. This cannot be undone.
            </p>
            <div className="mt-4">
              <TextInput
                label={`Type “${data.company || name}” to confirm`}
                value={deleteConfirm}
                onChange={setDeleteConfirm}
                placeholder={data.company || name}
                autoComplete="off"
              />
            </div>
          </Modal>
        </>
      )}
    </>
  );
}
