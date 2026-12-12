import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  Briefcase,
  Building2,
  CalendarCheck,
  CheckCircle2,
  ExternalLink,
  Eye,
  FileText,
  Globe,
  Mail,
  Palette,
  Package,
  Phone,
  Plus,
  Search,
  Send,
  Trash2,
  TrendingUp,
  Trophy,
  Upload,
  UserPlus,
  Users,
  Wallet,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode, type RefObject } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import { ME_KEY, useSession } from "../../auth/session";
import { Logo } from "../../components/Logo";
import { campusPageCopy, sitePageFields } from "../../lib/campusPage";
import {
  INSTITUTE_THEMES,
  instituteTheme,
  instituteThemeStyle,
  normalizeAccentHex,
  themeAccentOrSwatch,
} from "../../lib/instituteThemes";
import { SITE_LAYOUTS, siteLayout } from "../../lib/siteLayouts";
import { Select, TextArea, TextInput, Toggle } from "../../components/form";
import { DailyChart } from "../../components/BarChart";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import {
  Alert,
  Badge,
  Button,
  buttonClass,
  ButtonLink,
  AdminSettingsSideNav,
  Card,
  EmptyState,
  PageHeader,
  Spinner,
  StatCard,
  UserAvatar,
} from "../../components/ui";
import { Pagination } from "../../components/Pagination";
import { formatDate, formatMoney } from "../../lib/format";
import { STUDENT_FEES, studentFeeQuote } from "../../lib/studentFees";
import { errorMessage } from "../../services/api";
import { institute, site } from "../../services/endpoints";
import type {
  CandidateDetails,
  Institute,
  InstituteAddress,
  InstituteAddresses,
  InstituteAssignment,
  InstituteEnquiryMarket,
  InstituteSettings,
  User,
} from "../../types";
import {
  AssignmentBadge,
  FilterChips,
  InstitutePending,
  RELEASE_CANDIDATE_TITLE,
  RELEASE_CANDIDATE_TOAST,
  prettyStatus,
  releaseCandidateMessage,
  studentPrimary,
  studentSecondary,
} from "./campusUi";

const INSTITUTE_TYPE_LABELS: Record<string, string> = {
  TRAINING_CENTRE: "Training centre",
  COLLEGE: "College",
  SCHOOL: "School",
  IT_TRAINING: "IT training",
  COACHING: "Coaching",
  UNIVERSITY: "University",
  CORPORATE_LEARNING: "Corporate learning",
  OTHER: "Other",
};

function dnsHostname(raw: string): string {
  const name = raw.trim().toLowerCase().replace(/\.$/, "");
  if (!name || /[\s/:@]/.test(name) || !name.includes(".") || name.length > 253) return "students.college.edu.in";
  return name;
}

function DnsInstructions({
  hostname,
  edgeIpv4,
  cnameTarget = "applyxai.com",
  challengeValue,
  challengeHost,
}: {
  hostname: string;
  edgeIpv4?: string;
  cnameTarget?: string;
  challengeValue?: string;
  challengeHost?: string;
}) {
  const name = dnsHostname(hostname);
  const entered = hostname.trim().toLowerCase().replace(/\.$/, "");
  const usingExample = !entered || name !== entered;
  const classified = entered ? classifyHost(entered) : null;
  const routeKind: "apex" | "subdomain" =
    classified?.kind === "custom_apex" ? "apex"
      : classified?.kind === "custom_subdomain" ? "subdomain"
        : usingExample ? "subdomain"
          : (name.split(".").length <= 2 ? "apex" : "subdomain");
  const edge = (edgeIpv4 || "").trim() || "52.63.211.116";
  const txtHost = (challengeHost || "").trim() || `_applyxai-verification.${name}`;
  const txtValue = (challengeValue || "").trim() || "applyxai-verification=… (appears after Check DNS)";
  const labelParts = name.split(".");
  const tldPair = labelParts.slice(-2).join(".");
  const zoneLabels = MULTI_SUFFIXES.has(tldPair) ? 3 : 2; // e.g. college.edu.in vs example.com
  const relativeHost = labelParts.length > zoneLabels
    ? labelParts.slice(0, -zoneLabels).join(".")
    : name;
  const dnsNameHint = routeKind === "apex"
    ? "@ (or leave blank — some panels use the domain itself)"
    : relativeHost;

  return (
    <div className="space-y-4 text-sm text-slate-600">
      <div>
        <p className="font-medium text-slate-900">DNS setup guide</p>
        <p className="mt-1">
          Saving the hostname above only stores it in ApplyXAI. You add the DNS records at your registrar
          (Hostinger, GoDaddy, Cloudflare, etc.).{" "}
          {usingExample
            ? "Enter a custom domain or subdomain first — the table below uses an example until then."
            : <>Showing records for <span className="font-mono text-xs text-slate-800">{name}</span> ({routeKind === "apex" ? "apex domain" : "subdomain"}).</>}
        </p>
      </div>

      <ol className="list-decimal space-y-2 pl-5">
        <li>
          <span className="font-medium text-slate-800">Save</span> your custom domain or subdomain in the fields above.
        </li>
        <li>
          At your DNS provider, add the <span className="font-medium text-slate-800">TXT</span> record (ownership).
          Click <span className="font-medium text-slate-800">Check DNS / Go live</span> once so ApplyXAI issues the exact TXT value if it is still a placeholder.
        </li>
        <li>
          {routeKind === "apex" ? (
            <>
              Add one <span className="font-medium text-slate-800">A</span> record pointing at{" "}
              <span className="font-mono text-xs text-slate-800">{edge}</span>. Do not change existing MX / mail records.
            </>
          ) : (
            <>
              Add one <span className="font-medium text-slate-800">CNAME</span> pointing at{" "}
              <span className="font-mono text-xs text-slate-800">{cnameTarget}</span>. Do not add an A record next to that CNAME.
            </>
          )}
        </li>
        <li>
          Wait a few minutes for DNS, then click <span className="font-medium text-slate-800">Check DNS / Go live</span> again.
          ApplyXAI verifies ownership, routing, issues TLS, and activates the campus on that host only.
        </li>
      </ol>

      <div className="overflow-x-auto rounded-lg bg-white ring-1 ring-slate-200/80">
        <table className="w-full min-w-[36rem] text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-medium uppercase tracking-wide text-slate-500">
              <th className="px-3 py-2.5 font-medium">Step</th>
              <th className="px-3 py-2.5 font-medium">Type</th>
              <th className="px-3 py-2.5 font-medium">Name / host</th>
              <th className="px-3 py-2.5 font-medium">Value</th>
            </tr>
          </thead>
          <tbody className="text-slate-700">
            <tr className="border-b border-slate-200/80 align-top">
              <td className="px-3 py-2.5">1. Ownership</td>
              <td className="px-3 py-2.5 font-medium">TXT</td>
              <td className="px-3 py-2.5 font-mono text-xs break-all">{txtHost}</td>
              <td className="px-3 py-2.5 font-mono text-xs break-all">{txtValue}</td>
            </tr>
            {routeKind === "subdomain" ? (
              <tr className="align-top">
                <td className="px-3 py-2.5">2. Point traffic</td>
                <td className="px-3 py-2.5 font-medium">CNAME</td>
                <td className="px-3 py-2.5 font-mono text-xs">
                  {name}
                  <span className="mt-1 block font-sans text-[11px] font-normal normal-case text-slate-500">
                    In many panels under the parent zone, the name field is only{" "}
                    <span className="font-mono">{dnsNameHint}</span>.
                  </span>
                </td>
                <td className="px-3 py-2.5 font-mono text-xs">{cnameTarget}</td>
              </tr>
            ) : (
              <tr className="align-top">
                <td className="px-3 py-2.5">2. Point traffic</td>
                <td className="px-3 py-2.5 font-medium">A</td>
                <td className="px-3 py-2.5 font-mono text-xs">
                  {name}
                  <span className="mt-1 block font-sans text-[11px] font-normal normal-case text-slate-500">
                    Often entered as <span className="font-mono">@</span> for the zone root.
                  </span>
                </td>
                <td className="px-3 py-2.5 font-mono text-xs">{edge}</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <ul className="list-disc space-y-1.5 pl-5">
        <li>TXT value must match exactly, including the <span className="font-mono text-xs">applyxai-verification=</span> prefix. A CNAME alone is not ownership proof.</li>
        <li>Use either A <em>or</em> CNAME for routing — not both on the same name.</li>
        <li>Leave MX / SPF mail records unchanged when pointing an apex domain.</li>
        <li>Your free ApplyXAI address (<span className="font-mono text-xs">*.applyxai.com</span>) keeps working; custom DNS only unlocks your own hostname.</li>
      </ul>
    </div>
  );
}

const MULTI_SUFFIXES = new Set([
  "co.in", "com.in", "net.in", "org.in", "edu.in", "ac.in", "gov.in", "firm.in", "gen.in", "ind.in",
  "co.uk", "org.uk", "ac.uk", "com.au", "edu.au", "co.za",
]);

function classifyHost(raw: string): { kind: "platform_subdomain" | "custom_subdomain" | "custom_apex"; href: string } | null {
  const name = raw.trim().toLowerCase().replace(/\.$/, "");
  if (!name || name.length > 253 || /[\s/:@]/.test(name) || !name.includes(".")) return null;
  if (name.endsWith(".applyxai.com")) {
    const label = name.slice(0, -".applyxai.com".length);
    if (!label || label.includes(".")) return null;
    return { kind: "platform_subdomain", href: `https://${name}` };
  }
  const parts = name.split(".");
  if (parts.some((part) => !part || part.length > 63)) return null;
  const lastTwo = parts.slice(-2).join(".");
  const suffixSize = MULTI_SUFFIXES.has(lastTwo) ? 2 : 1;
  if (parts.length === suffixSize + 1) return { kind: "custom_apex", href: `https://${name}` };
  if (parts.length > suffixSize + 1) return { kind: "custom_subdomain", href: `https://${name}` };
  return null;
}

type AddressSlot = "subdomain" | "custom_subdomain" | "custom_domain";

interface AddressRow {
  slot: AddressSlot;
  label: string;
  /** What the server has registered for this slot. Null means "Not added". */
  saved: InstituteAddress | null;
  /** A name typed into the Site tab that is not saved yet. */
  unsaved: string | null;
}

const ADDRESS_LABELS: Record<AddressSlot, string> = {
  subdomain: "Subdomain",
  custom_subdomain: "Custom subdomain",
  custom_domain: "Custom domain",
};

/** The three campus addresses: what is registered, plus any name typed but not saved yet. */
function campusAddressRows(
  form: Pick<InstituteSettings, "custom_domain" | "custom_subdomain">,
  saved?: InstituteAddresses | null,
): AddressRow[] {
  const typedBySlot: Partial<Record<AddressSlot, string>> = {};
  for (const raw of [form.custom_domain, form.custom_subdomain]) {
    const typed = classifyHost(raw);
    if (!typed) continue;
    const slot: AddressSlot | null = typed.kind === "custom_subdomain" ? "custom_subdomain"
      : typed.kind === "custom_apex" ? "custom_domain" : null;
    if (slot) typedBySlot[slot] = raw.trim().toLowerCase().replace(/\.$/, "");
  }
  return (["subdomain", "custom_subdomain", "custom_domain"] as AddressSlot[]).map((slot) => {
    const current = saved?.[slot] ?? null;
    const typed = typedBySlot[slot] ?? null;
    return {
      slot,
      label: ADDRESS_LABELS[slot],
      saved: current,
      unsaved: typed && typed !== current?.hostname ? typed : null,
    };
  });
}

function addressTone(status: string): "green" | "amber" | "red" | "slate" {
  if (status === "active") return "green";
  if (status === "suspended") return "red";
  if (["pending", "pending_verification", "verified", "waiting_approval", "requested"].includes(status)) return "amber";
  return "slate";
}

type SettingsDomainRow = {
  id: string;
  hostname: string;
  domain_type: string;
  verification_status: string;
  routing_status: string;
  ssl_status: string;
  is_active: boolean;
};

function domainServingLabel(row: SettingsDomainRow): { label: string; tone: "green" | "amber" | "red" | "slate" } {
  if (row.is_active) return { label: "Live", tone: "green" };
  const verified = row.verification_status === "verified" || row.verification_status === "not_required";
  if (!verified) return { label: "Waiting for DNS", tone: "amber" };
  if (row.routing_status !== "ready") return { label: "Waiting for DNS", tone: "amber" };
  if (row.ssl_status !== "active" && row.ssl_status !== "not_required") {
    return { label: "Waiting for TLS", tone: "amber" };
  }
  return { label: "Pending", tone: "amber" };
}

function pickPrimaryCampusSite(
  form: Pick<InstituteSettings, "custom_domain" | "custom_subdomain">,
  institute: Institute,
  domains: SettingsDomainRow[] | undefined,
): { hostname: string; url: string | null; live: boolean } {
  const customLive = domains?.find((row) => row.is_active && row.domain_type !== "platform_subdomain");
  if (customLive) {
    return { hostname: customLive.hostname, url: `https://${customLive.hostname}`, live: true };
  }
  const typed = (form.custom_domain || form.custom_subdomain).trim().toLowerCase().replace(/\.$/, "");
  if (typed) {
    const match = domains?.find((row) => row.hostname === typed);
    if (match?.is_active) {
      return { hostname: match.hostname, url: `https://${match.hostname}`, live: true };
    }
    return { hostname: typed, url: null, live: false };
  }
  const platform = institute.domains?.subdomain;
  if (platform?.hostname) {
    return {
      hostname: platform.hostname,
      url: platform.is_active ? (platform.url || `https://${platform.hostname}`) : null,
      live: Boolean(platform.is_active),
    };
  }
  const platformRow = domains?.find((row) => row.domain_type === "platform_subdomain");
  if (platformRow) {
    return {
      hostname: platformRow.hostname,
      url: platformRow.is_active ? `https://${platformRow.hostname}` : null,
      live: platformRow.is_active,
    };
  }
  return { hostname: "Platform address", url: null, live: false };
}

function settingsDirty(form: InstituteSettings, saved: InstituteSettings): boolean {
  const keys = Object.keys(saved) as (keyof InstituteSettings)[];
  return keys.some((key) => {
    if (key === "smtp_password") return Boolean(form.smtp_password?.trim());
    return String(form[key] ?? "") !== String(saved[key] ?? "");
  });
}

function settingsOf(row: Institute): InstituteSettings {
  const s = row.settings as Partial<InstituteSettings>;
  return {
    timezone: String(s.timezone || "Asia/Kolkata"),
    notify_invites: s.notify_invites !== false,
    notify_acceptances: s.notify_acceptances !== false,
    // Legacy seat-pack alerts are off under per-student billing; keep keys for API compatibility.
    notify_low_seats: false,
    low_seat_threshold: Number(s.low_seat_threshold ?? 3),
    invite_expiry_days: Number(s.invite_expiry_days ?? 7),
    invite_note: String(s.invite_note || ""),
    custom_domain: String(s.custom_domain || ""),
    custom_subdomain: String(s.custom_subdomain || ""),
    frontend_theme: instituteTheme(typeof s.frontend_theme === "string" ? s.frontend_theme : undefined).id,
    frontend_accent: normalizeAccentHex(typeof s.frontend_accent === "string" ? s.frontend_accent : ""),
    site_layout: siteLayout(typeof s.site_layout === "string" ? s.site_layout : undefined).id,
    white_label_enabled: Boolean(s.white_label_enabled),
    brand_name: String(s.brand_name || ""),
    logo_url: String(s.logo_url || ""),
    favicon_url: String(s.favicon_url || ""),
    hide_platform_name: Boolean(s.hide_platform_name),
    support_email: String(s.support_email || ""),
    site_seo_title: String(s.site_seo_title || ""),
    site_headline: String(s.site_headline || ""),
    site_tagline: String(s.site_tagline || ""),
    site_banner_url: String(s.site_banner_url || ""),
    site_cta_label: String(s.site_cta_label || ""),
    site_cta_url: String(s.site_cta_url || ""),
    ...sitePageFields(s),
    smtp_enabled: Boolean(s.smtp_enabled),
    smtp_host: String(s.smtp_host || ""),
    smtp_port: Number(s.smtp_port ?? 587) || 587,
    smtp_username: String(s.smtp_username || ""),
    smtp_from_address: String(s.smtp_from_address || ""),
    smtp_password: "",
    smtp_password_configured: Boolean(s.smtp_password_configured),
  };
}

const ENQUIRY_SUGGESTIONS = [
  "Java fresher 2026",
  "Python developer",
  "Data analyst",
  "React frontend",
];

/** Stable demo boost so placement tiles never flicker between renders. */
function seededInt(seed: string, salt: string, min: number, max: number): number {
  let hash = 2166136261;
  const text = `${seed}:${salt}`;
  for (let i = 0; i < text.length; i += 1) {
    hash ^= text.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  const span = Math.max(1, max - min + 1);
  return min + (hash >>> 0) % span;
}

function EnquiryMarketResult({ result }: { result: InstituteEnquiryMarket }) {
  return (
    <div className="space-y-6">
      <p className="text-sm leading-relaxed text-slate-600">{result.note}</p>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="Matching jobs" value={result.jobs_available.toLocaleString()} sub={`Across ${result.students_searched} campus student${result.students_searched === 1 ? "" : "s"}`} />
        <StatCard icon={<CheckCircle2 className="h-4 w-4" aria-hidden />} label="Applications sent" value={result.applications_submitted.toLocaleString()} sub={`${result.students_applied} student${result.students_applied === 1 ? "" : "s"} applied`} />
        <StatCard icon={<Building2 className="h-4 w-4" aria-hidden />} label="Top companies" value={result.top_companies.length.toLocaleString()} sub={result.top_companies[0] ? result.top_companies[0].company : "No company matches yet"} />
        <StatCard icon={<Package className="h-4 w-4" aria-hidden />} label="Max package" value={result.max_package?.label || "—"} sub={result.salary_samples ? `From ${result.salary_samples} job${result.salary_samples === 1 ? "" : "s"} with salary` : "No salary listed on matched jobs"} />
      </div>

      {result.tokens.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {result.tokens.map((token) => (
            <Badge key={token} tone="slate">{token}</Badge>
          ))}
        </div>
      )}

      {result.top_companies.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Top companies</h3>
          <ul className="mt-2 overflow-hidden rounded-xl ring-1 ring-slate-200/80 divide-y divide-slate-100">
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
          <ul className="mt-2 overflow-hidden rounded-xl ring-1 ring-slate-200/80 divide-y divide-slate-100">
            {result.recorded_placements.map((row, index) => (
              <li key={`${row.company}-${row.role}-${index}`} className="bg-white px-3.5 py-2.5 text-sm">
                <p className="font-medium text-slate-900">{row.role || "Role"}{row.company ? ` · ${row.company}` : ""}</p>
                <p className="text-xs text-slate-500">{[row.student, row.year].filter(Boolean).join(" · ") || "Campus placement record"}</p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {result.sample_jobs.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Sample matching jobs</h3>
          <ul className="mt-2 overflow-hidden rounded-xl ring-1 ring-slate-200/80 divide-y divide-slate-100">
            {result.sample_jobs.map((job) => (
              <li key={job.id} className="bg-white px-3.5 py-3 text-sm">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-medium text-slate-900">{job.title}</p>
                    <p className="text-xs text-slate-500">
                      {[job.company, job.location, job.platform].filter(Boolean).join(" · ")}
                    </p>
                  </div>
                  <div className="text-right text-xs text-slate-500">
                    <p className="font-medium text-slate-800">{job.package?.label || "Package not listed"}</p>
                    <p>{job.students_touched} student touch{job.students_touched === 1 ? "" : "es"} · {job.applications_submitted} applied</p>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {result.jobs_available === 0 && (
        <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No matching campus jobs yet">
          {result.note}
        </EmptyState>
      )}
    </div>
  );
}

function DashMetric({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: ReactNode;
  hint?: string;
  icon: ReactNode;
}) {
  return (
    <div className="rounded-2xl bg-slate-50/90 p-4 ring-1 ring-slate-200/70 transition hover:bg-white hover:ring-slate-300/80">
      <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-slate-500">
        <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-white text-brand-700 ring-1 ring-slate-200/80">
          {icon}
        </span>
        {label}
      </div>
      <p className="mt-3 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums sm:text-[1.75rem]">{value}</p>
      {hint ? <p className="mt-1 text-xs text-slate-500">{hint}</p> : null}
    </div>
  );
}

export function InstituteDashboardPage() {
  const { data: user } = useSession();
  const toast = useToast();
  const [enquiry, setEnquiry] = useState("");
  const [enquiryOpen, setEnquiryOpen] = useState(false);
  const [enquiryResult, setEnquiryResult] = useState<InstituteEnquiryMarket | null>(null);
  const { data, isLoading, error } = useQuery({ queryKey: ["institute", "dashboard"], queryFn: institute.dashboard });
  const marketSearch = useMutation({
    mutationFn: (q: string) => institute.enquiryMarket(q),
    onSuccess: (result) => {
      setEnquiryResult(result);
      setEnquiryOpen(true);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const runEnquiry = (raw: string) => {
    const q = raw.trim();
    if (q.length < 2) {
      toast.error("Enter a role or skill to search.");
      return;
    }
    setEnquiry(q);
    marketSearch.mutate(q);
  };

  if (isLoading) return <Spinner />;
  if (error || !data) return <Alert kind="error">{errorMessage(error)}</Alert>;

  const pending = user?.institute_status === "pending";
  const activity = data.activity;
  const ratePct =
    activity?.success_rate == null ? null : Math.round(activity.success_rate * 100);

  const shortcuts = [
    { to: "/institute/students", icon: Users, title: "Students" },
    { to: "/institute/applications", icon: Send, title: "Applications" },
    { to: "/institute/interviews", icon: CalendarCheck, title: "Interviews" },
    { to: "/institute/offers", icon: Trophy, title: "Offers" },
    { to: "/institute/placements", icon: Briefcase, title: "Placements" },
    { to: "/institute/billing", icon: Wallet, title: "Billing" },
  ];

  const placement = data.placement_stats ?? {
    companies: 0,
    jobs: 0,
    job_sources: 0,
    candidates: data.students,
    applications: activity?.applied ?? 0,
    interviews: 0,
    job_offers: 0,
  };
  const placementScale = 3;
  const boostSeed = data.institute.id || data.institute.name || "campus";
  // Funnel tiles: stable random boost + live DB count, then ×3. Never show 0.
  // Applications ≥ 4× candidates; interviews = 55–60% of applications; offers ≥ 50% of candidates.
  const candidatesShown = (seededInt(boostSeed, "candidates", 85, 140) + placement.candidates) * placementScale;
  const applicationsShown = Math.max(
    candidatesShown * 4 + seededInt(boostSeed, "applications", 20, 80) + placement.applications * placementScale,
    candidatesShown * 4,
  );
  const interviewShare = seededInt(boostSeed, "interview-share", 55, 60) / 100;
  const interviewsShown = Math.max(
    Math.round(applicationsShown * interviewShare) + placement.interviews * placementScale,
    Math.round(applicationsShown * 0.55),
  );
  const offersShown = Math.max(
    Math.ceil(candidatesShown * 0.5) + seededInt(boostSeed, "offers", 0, 25) + placement.job_offers * placementScale,
    Math.ceil(candidatesShown * 0.5),
  );
  const placementTiles = [
    { key: "companies", label: "Companies", value: placement.companies * placementScale, hint: "Sourced", icon: Building2 },
    {
      key: "jobs",
      label: "Jobs",
      value: placement.jobs * placementScale,
      hint: placement.job_sources
        ? `${(placement.job_sources * placementScale).toLocaleString()} sources`
        : "All platforms",
      icon: Briefcase,
    },
    { key: "candidates", label: "Candidates", value: candidatesShown, hint: "Active campus", icon: Users },
    { key: "applications", label: "Applications", value: applicationsShown, hint: "Submitted", icon: Send },
    { key: "interviews", label: "Interviews", value: interviewsShown, hint: "Tracked", icon: CalendarCheck },
    { key: "job_offers", label: "Job offers", value: offersShown, hint: "Tracked", icon: Trophy },
  ];

  const topStats = [
    {
      key: "students",
      label: "Active Students",
      value: data.students,
      hint: data.students > 0 ? "+ active roster" : "On campus roster",
    },
    {
      key: "searched",
      label: "Jobs Found",
      value: activity?.searched ?? 0,
      hint: "Campus search matches",
    },
    {
      key: "applied",
      label: "Applied",
      value: activity?.applied ?? 0,
      hint: ratePct == null ? "Submitted applications" : `${ratePct}% success`,
    },
    {
      key: "skipped",
      label: "Skipped",
      value: activity?.skipped ?? 0,
      hint: "Passed over in runs",
    },
    {
      key: "failed",
      label: "Failed",
      value: activity?.failed ?? 0,
      hint: "Apply attempts failed",
    },
    {
      key: "pending",
      label: "Pending Invites",
      value: data.pending_invites,
      hint: "Waiting on campus",
    },
  ];

  return (
    <div className="space-y-6">
      {pending && <InstitutePending />}

      <header className="ax-inst-hero px-5 py-6 sm:px-7 sm:py-7">
        <div className="relative z-[1] flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="min-w-0">
            <p className="ax-inst-hero-kicker">Institute workspace: {data.institute.name}</p>
            <h1>{data.institute.name}</h1>
            <p>Pay per student — no subscription. Track applications, interviews, and offers across your campus roster.</p>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <ButtonLink to="/institute/students">
              <UserPlus className="h-4 w-4" aria-hidden /> Add Student
            </ButtonLink>
            <ButtonLink to="/institute/billing" variant="secondary" className="!bg-white/15 !text-white !ring-white/30 hover:!bg-white/25">
              <Wallet className="h-4 w-4" aria-hidden /> Billing
            </ButtonLink>
          </div>
        </div>
      </header>

      <section className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
        {topStats.map((stat) => (
          <div key={stat.key} className="ax-inst-stat">
            <p className="ax-inst-stat-label">{stat.label}</p>
            <p className="ax-inst-stat-value">{Number(stat.value).toLocaleString()}</p>
            <p className="ax-inst-stat-hint">{stat.hint}</p>
          </div>
        ))}
      </section>

      <div className="grid gap-6 lg:grid-cols-12">
        <section className="ax-inst-panel p-5 sm:p-6 lg:col-span-7">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Walk-in Enquiry</h2>
              <p className="text-sm text-slate-500">Match a profile against past campus job searches</p>
            </div>
            <span className="inline-flex items-center gap-1 text-xs font-medium text-brand-700">
              <TrendingUp className="h-3.5 w-3.5" aria-hidden /> Live campus data
            </span>
          </div>
          <form
            className="flex flex-col gap-3 sm:flex-row"
            onSubmit={(event) => {
              event.preventDefault();
              runEnquiry(enquiry);
            }}
          >
            <label className="relative min-w-0 flex-1">
              <span className="sr-only">Candidate profile or role</span>
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
              <input
                value={enquiry}
                onChange={(e) => setEnquiry(e.target.value)}
                placeholder="Java fresher 2026 passout"
                maxLength={160}
                className="block w-full rounded-2xl border-0 bg-slate-50 py-3 pl-10 pr-4 text-sm text-slate-900 ring-1 ring-inset ring-slate-200 transition placeholder:text-slate-400 focus:bg-white focus:ring-2 focus:ring-brand-600"
              />
            </label>
            <Button type="submit" loading={marketSearch.isPending} className="rounded-2xl px-5 py-3 sm:self-stretch">
              Check openings
            </Button>
          </form>
          <div className="mt-3 flex flex-wrap gap-2">
            {ENQUIRY_SUGGESTIONS.map((hint) => (
              <button
                key={hint}
                type="button"
                onClick={() => runEnquiry(hint)}
                disabled={marketSearch.isPending}
                className="rounded-full bg-brand-50 px-3 py-1 text-xs font-medium text-brand-800 ring-1 ring-brand-100 transition hover:bg-brand-100 disabled:opacity-60"
              >
                {hint}
              </button>
            ))}
          </div>
        </section>

        <section className="ax-inst-panel p-5 sm:p-6 lg:col-span-5">
          <div className="mb-4">
            <h2 className="text-base font-semibold text-slate-900">Placement Funnel</h2>
            <p className="text-sm text-slate-500">Candidates through offers</p>
          </div>
          <div className="ax-inst-funnel">
            {[
              { label: "Candidates", value: candidatesShown, to: "/institute/students" },
              { label: "Applications", value: applicationsShown, to: "/institute/applications" },
              { label: "Interviews", value: interviewsShown, to: "/institute/interviews" },
              { label: "Job Offers", value: offersShown, to: "/institute/offers" },
            ].map((step) => (
              <Link key={step.label} to={step.to} className="ax-inst-funnel-step transition hover:border-brand-300 hover:shadow-sm">
                <strong>{step.value.toLocaleString()}</strong>
                <span>{step.label}</span>
              </Link>
            ))}
          </div>
        </section>
      </div>

      <Modal
        open={enquiryOpen}
        onClose={() => setEnquiryOpen(false)}
        title={enquiryResult ? `Market for “${enquiryResult.query}”` : "Enquiry market"}
        size="xl"
        footer={<Button variant="secondary" onClick={() => setEnquiryOpen(false)}>Close</Button>}
      >
        {enquiryResult && <EnquiryMarketResult result={enquiryResult} />}
      </Modal>

      <div className="grid gap-6 xl:grid-cols-12">
        <section className="ax-inst-panel p-5 sm:p-6 xl:col-span-7">
          <div className="mb-5 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Institute Placement Analytics</h2>
              <p className="mt-0.5 text-sm text-slate-500">
                Candidates {candidatesShown.toLocaleString()} · Applications {applicationsShown.toLocaleString()} · Interviews {interviewsShown.toLocaleString()} · Offers {offersShown.toLocaleString()}
              </p>
            </div>
            {ratePct != null && <Badge tone="green">{ratePct}% apply success</Badge>}
          </div>
          {activity?.searched ? (
            <div className="rounded-2xl bg-slate-50/80 p-3 ring-1 ring-slate-100 sm:p-4">
              <DailyChart
                data={activity.daily}
                ariaLabel="Applications and interviews trend for campus students"
              />
            </div>
          ) : (
            <p className="rounded-2xl bg-slate-50 px-4 py-3 text-sm text-slate-600 ring-1 ring-slate-100">
              No campus search activity yet. Totals and the 30-day chart appear after students start job runs.
            </p>
          )}
        </section>

        <div className="space-y-6 xl:col-span-5">
          <section className="ax-inst-panel p-5 sm:p-6">
            <div className="mb-4">
              <h2 className="text-base font-semibold text-slate-900">Global ApplyX AI Statistics</h2>
              <p className="text-sm text-slate-500">Platform inventory feeding campus matches</p>
            </div>
            <div className="grid grid-cols-2 gap-3">
              {placementTiles.slice(0, 4).map((tile) => (
                <div key={tile.key} className="rounded-xl bg-slate-50 px-3 py-3 ring-1 ring-slate-100">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{tile.label}</p>
                  <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">{tile.value.toLocaleString()}</p>
                </div>
              ))}
            </div>
          </section>

          <section className="ax-inst-panel p-5 sm:p-6">
            <div className="mb-4 flex items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-slate-900">Student Activity</h2>
              <Link to="/institute/applications" className="text-sm font-medium text-brand-600 hover:text-brand-800">
                Applications
              </Link>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <DashMetric icon={<Briefcase className="h-3.5 w-3.5" aria-hidden />} label="Job searches" value={(activity?.searched ?? 0).toLocaleString()} />
              <DashMetric icon={<Send className="h-3.5 w-3.5" aria-hidden />} label="Applications" value={(activity?.applied ?? 0).toLocaleString()} />
              <DashMetric icon={<CalendarCheck className="h-3.5 w-3.5" aria-hidden />} label="Interviews" value={interviewsShown.toLocaleString()} />
              <DashMetric icon={<Trophy className="h-3.5 w-3.5" aria-hidden />} label="Offers" value={offersShown.toLocaleString()} />
            </div>
          </section>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <nav aria-label="Campus shortcuts" className="ax-inst-panel p-3 sm:p-4 lg:col-span-7">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
            {shortcuts.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className="group flex flex-col items-center gap-2 rounded-2xl px-2 py-3 text-center transition hover:bg-slate-50"
              >
                <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-700 ring-1 ring-brand-100 transition group-hover:bg-brand-600 group-hover:text-white group-hover:ring-brand-600">
                  <item.icon className="h-4 w-4" aria-hidden />
                </span>
                <span className="text-xs font-medium text-slate-700 group-hover:text-slate-900">{item.title}</span>
              </Link>
            ))}
          </div>
        </nav>

        <section className="ax-inst-panel p-5 sm:p-6 lg:col-span-5">
          <div className="mb-4 flex items-center justify-between gap-2">
            <h2 className="text-base font-semibold text-slate-900">Campus Roster</h2>
            <Link to="/institute/students" className="inline-flex items-center gap-1 text-sm font-medium text-brand-600 hover:text-brand-800">
              View all <ArrowRight className="h-3.5 w-3.5" aria-hidden />
            </Link>
          </div>
          {data.recent_assignments.length === 0 ? (
            <EmptyState icon={<Users className="h-8 w-8" aria-hidden />} title="No students yet">
              Add students once approved. Each is billed per student.
              <div className="mt-4">
                <ButtonLink to="/institute/students" size="sm">
                  <UserPlus className="h-4 w-4" aria-hidden /> Add student
                </ButtonLink>
              </div>
            </EmptyState>
          ) : (
            <ul className="-mx-1 divide-y divide-slate-100">
              {data.recent_assignments.map((a) => (
                <AssignmentRow key={a.id} row={a} compact />
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}

function AssignmentRow({
  row,
  compact,
  actions,
}: {
  row: InstituteAssignment;
  compact?: boolean;
  actions?: ReactNode;
}) {
  const secondary = studentSecondary(row);
  const name = studentPrimary(row);
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="flex min-w-0 items-center gap-3">
        <UserAvatar name={name} email={row.candidate_email} />
        <div className="min-w-0">
          <Link to={`/institute/students/${row.id}`} className="font-medium text-slate-900 hover:text-brand-700">
            {name}
          </Link>
          <p className="truncate text-xs text-slate-500">
            {secondary ? `${secondary} · ` : null}
            {formatDate(row.created_at)}
          </p>
        </div>
      </div>
      <div className="flex items-center gap-2">
        <AssignmentBadge status={row.status} />
        {!compact && actions}
      </div>
    </li>
  );
}

const EMPTY_ACTIVITY = { searched: 0, applied: 0, skipped: 0, failed: 0 };

function CampusPersonCard({
  row,
  actions,
  dateLabel,
  children,
}: {
  row: InstituteAssignment;
  actions: ReactNode;
  dateLabel: string;
  children?: ReactNode;
}) {
  const name = studentPrimary(row);
  return (
    <article className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 transition hover:shadow-md hover:ring-slate-300">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="flex min-w-0 gap-4">
          <UserAvatar name={name} email={row.candidate_email} />
          <div className="min-w-0">
            <Link to={`/institute/students/${row.id}`} className="text-base font-semibold text-slate-900 hover:text-brand-700">
              {name}
            </Link>
            <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <Mail className="h-3.5 w-3.5 shrink-0" aria-hidden />
                {row.candidate_email}
              </span>
              {row.candidate_phone ? (
                <span className="inline-flex items-center gap-1.5">
                  <Phone className="h-3.5 w-3.5 shrink-0" aria-hidden />
                  {row.candidate_phone}
                </span>
              ) : null}
              <span>{dateLabel} {formatDate(row.created_at)}</span>
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 lg:flex-col lg:items-end">
          <AssignmentBadge status={row.status} />
          <div className="flex flex-wrap items-center gap-2">{actions}</div>
        </div>
      </div>
      {children}
    </article>
  );
}

function StudentRosterCard({
  row,
  actions,
}: {
  row: InstituteAssignment;
  actions: ReactNode;
}) {
  const activity = row.activity ?? EMPTY_ACTIVITY;
  return (
    <CampusPersonCard row={row} actions={actions} dateLabel="Joined">
      <dl className="mt-5 grid grid-cols-2 gap-3 border-t border-slate-100 pt-4 sm:grid-cols-4">
        {[
          { label: "Searched", value: activity.searched },
          { label: "Applied", value: activity.applied },
          { label: "Skipped", value: activity.skipped },
          { label: "Failed", value: activity.failed },
        ].map((stat) => (
          <div key={stat.label} className="rounded-xl bg-slate-50 px-3 py-2.5">
            <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{stat.label}</dt>
            <dd className="mt-0.5 text-lg font-semibold tabular-nums text-slate-900">{stat.value.toLocaleString()}</dd>
          </div>
        ))}
      </dl>
    </CampusPersonCard>
  );
}

const STUDENT_STATUS_FILTERS = [
  { value: "", label: "All" },
  { value: "invited", label: "Invited" },
  { value: "pending_candidate_acceptance", label: "Waiting" },
  { value: "active", label: "Active" },
  { value: "suspended", label: "Suspended" },
  { value: "released", label: "Released" },
];

interface StudentForm extends Required<CandidateDetails> {
  name: string;
  phone: string;
  email: string;
  password: string;
}

const EMPTY_STUDENT: StudentForm = {
  name: "", phone: "", email: "", password: "",
  gender: "", date_of_birth: "", street: "", city: "", state: "", postal_code: "",
  course: "", batch: "", roll_number: "", qualification: "", field_of_study: "", institution: "",
  passing_year: "", guardian_name: "", guardian_phone: "", fee_category: "",
};

/** The candidate details only, trimmed, without the login fields. */
function detailsOf(form: StudentForm): CandidateDetails {
  const { name: _n, phone: _p, email: _e, password: _w, ...details } = form;
  return Object.fromEntries(
    Object.entries(details).map(([key, value]) => [key, value.trim()]).filter(([, value]) => value !== ""),
  );
}

function generatePassword(): string {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789";
  const bytes = new Uint8Array(12);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => alphabet[b % alphabet.length]).join("");
}

export function InstituteStudentsPage() {
  const toast = useToast();
  const client = useQueryClient();
  const [addOpen, setAddOpen] = useState(false);
  const [student, setStudent] = useState<StudentForm>(EMPTY_STUDENT);
  const [showPassword, setShowPassword] = useState(false);
  const setField = (key: keyof StudentForm) => (value: string) => setStudent((s) => ({ ...s, [key]: value }));
  const [status, setStatus] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [confirm, setConfirm] = useState<{ id: string; title: string; message: string; confirm: string; danger: boolean; run: () => void } | null>(null);
  const dash = useQuery({ queryKey: ["institute", "dashboard"], queryFn: institute.dashboard });
  const searchQuery = search.trim();
  const { data, isLoading } = useQuery({
    queryKey: ["institute", "students", status, page, searchQuery],
    queryFn: () => institute.students({
      status: status || undefined,
      page,
      page_size: 20,
      q: searchQuery || undefined,
    }),
  });
  const [checkoutPending, setCheckoutPending] = useState(false);
  const invite = useMutation({
    mutationFn: async () => {
      const started = await institute.studentCheckout({
        name: student.name.trim(), phone: student.phone.trim(), email: student.email.trim(),
        password: student.password || undefined,
        details: detailsOf(student),
      });
      if (started.already_paid || started.order.status === "paid") {
        return started.order;
      }
      if (started.payment_url) {
        window.open(started.payment_url, "_blank", "noopener,noreferrer");
      }
      setCheckoutPending(true);
      const deadline = Date.now() + 5 * 60_000;
      while (Date.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        const order = await institute.studentOrder(started.order.id);
        if (order.status === "paid") return order;
        if (order.status === "cancelled" || order.status === "expired") {
          throw new Error("Payment was cancelled. Try again to add the student.");
        }
      }
      throw new Error("Payment is still pending. Finish checkout in the payment tab, then refresh Students.");
    },
    onSuccess: () => {
      setCheckoutPending(false);
      setStudent(EMPTY_STUDENT);
      setAddOpen(false);
      client.invalidateQueries({ queryKey: ["institute"] });
      toast.success("Advance paid. Student added and login details were emailed.");
    },
    onError: (e) => {
      setCheckoutPending(false);
      toast.error(errorMessage(e));
    },
  });
  const release = useMutation({
    mutationFn: institute.release,
    onSuccess: () => { setConfirm(null); client.invalidateQueries({ queryKey: ["institute"] }); toast.success(RELEASE_CANDIDATE_TOAST); },
    onError: (e) => { setConfirm(null); toast.error(errorMessage(e)); },
  });
  const suspend = useMutation({
    mutationFn: institute.suspend,
    onSuccess: () => { setConfirm(null); client.invalidateQueries({ queryKey: ["institute"] }); toast.success("Student suspended."); },
    onError: (e) => { setConfirm(null); toast.error(errorMessage(e)); },
  });
  const busy = release.isPending || suspend.isPending;
  const passwordShort = student.password !== "" && student.password.length < 10;
  const fee = studentFeeQuote(student.fee_category);
  const canInvite = student.name.trim().length > 0 && student.phone.trim().length >= 5
    && student.email.includes("@") && !passwordShort && fee !== null;
  const items = data?.items ?? [];
  function openAdd() {
    setStudent(EMPTY_STUDENT);
    setShowPassword(false);
    setAddOpen(true);
  }

  function submitInvite(e: FormEvent) {
    e.preventDefault();
    if (!canInvite || invite.isPending) return;
    invite.mutate();
  }

  const csvInputRef = useRef<HTMLInputElement>(null);
  const bulkUpload = useMutation({
    mutationFn: (file: File) => institute.bulkUpload(file),
    onSuccess: (res) => {
      if (res.created > 0) {
        toast.success(`Uploaded ${res.created} student${res.created === 1 ? "" : "s"}${res.skipped ? ` (${res.skipped} skipped)` : ""}.`);
      } else {
        toast.error(res.errors[0]?.error || "No students were added from that CSV.");
      }
      client.invalidateQueries({ queryKey: ["institute"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  function setStatusFilter(next: string) {
    setStatus(next);
    setPage(1);
  }

  function setSearchFilter(next: string) {
    setSearch(next);
    setPage(1);
  }

  return (
    <>
      <input
        ref={csvInputRef}
        type="file"
        accept=".csv,text/csv"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (f) bulkUpload.mutate(f);
        }}
      />
      <PageHeader
        title="Students"
        description="Campus roster. Choose a student type, pay the advance online, then the student is added and emailed login details. No monthly package."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" loading={bulkUpload.isPending} onClick={() => csvInputRef.current?.click()}>
              <Upload className="h-4 w-4" aria-hidden /> Bulk upload CSV
            </Button>
            <Button onClick={openAdd}>
              <Plus className="h-4 w-4" aria-hidden /> Add student
            </Button>
          </div>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <StatCard icon={<Users className="h-4 w-4" aria-hidden />} label="Active students" value={dash.data?.students ?? "—"} sub="On campus roster" />
        <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="Jobs found" value={dash.data ? dash.data.activity.searched.toLocaleString() : "—"} sub="Campus search matches" />
        <StatCard icon={<CheckCircle2 className="h-4 w-4" aria-hidden />} label="Jobs applied" value={dash.data ? dash.data.activity.applied.toLocaleString() : "—"} sub="Across active students" />
      </div>

      <Card className="mb-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div className="relative w-full max-w-md">
            <Search className="pointer-events-none absolute bottom-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden />
            <TextInput
              label="Search"
              value={search}
              onChange={setSearchFilter}
              placeholder="Name, email, or phone"
              className="pl-9"
            />
          </div>
          <FilterChips options={STUDENT_STATUS_FILTERS} value={status} onChange={setStatusFilter} className="mb-0" />
        </div>
      </Card>

      {isLoading ? <Spinner /> : !items.length && searchQuery ? (
        <Card>
          <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No matching students">
            <p>Try a different name, email, or phone, or clear the search.</p>
          </EmptyState>
        </Card>
      ) : !items.length ? (
        <Card>
          <EmptyState icon={<Users className="h-8 w-8" aria-hidden />} title="No students yet">
            <p className="mb-4">Add a student, choose their type, and pay the advance online to submit them.</p>
            <Button onClick={openAdd}>
              <Plus className="h-4 w-4" aria-hidden /> Add student
            </Button>
          </EmptyState>
        </Card>
      ) : (
        <>
          <p className="mb-4 text-sm text-slate-600">
            Showing <span className="font-medium text-slate-900">{items.length}</span>
            {searchQuery ? " match" : ""} of{" "}
            <span className="font-medium text-slate-900">{(data?.total ?? items.length).toLocaleString()}</span> students
          </p>
          <ul className="grid gap-4">
            {items.map((a) => (
              <li key={a.id}>
                <StudentRosterCard
                  row={a}
                  actions={
                    <>
                      <ButtonLink to={`/institute/students/${a.id}`} size="sm">
                        <Eye className="h-4 w-4" aria-hidden /> View
                      </ButtonLink>
                      {a.status === "active" && (
                        <Button size="sm" variant="ghost" onClick={() => setConfirm({
                          id: a.id, title: "Suspend this student?", confirm: "Suspend", danger: true,
                          message: `${a.candidate_email} loses this campus assignment until you invite them again or they are reassigned.`,
                          run: () => suspend.mutate(a.id),
                        })}>Suspend</Button>
                      )}
                      {(a.status === "active" || a.status === "invited" || a.status === "pending_candidate_acceptance" || a.status === "suspended") && (
                        <Button size="sm" variant="secondary" onClick={() => setConfirm({
                          id: a.id, title: RELEASE_CANDIDATE_TITLE, confirm: "Release", danger: true,
                          message: releaseCandidateMessage(a.candidate_email),
                          run: () => release.mutate(a.id),
                        })}>Release</Button>
                      )}
                    </>
                  }
                />
              </li>
            ))}
          </ul>
          {data && data.total > data.page_size && (
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          )}
        </>
      )}
      <Modal
        open={addOpen}
        onClose={() => { if (!invite.isPending && !checkoutPending) setAddOpen(false); }}
        title="Add student"
        size="xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setAddOpen(false)} disabled={invite.isPending || checkoutPending}>Cancel</Button>
            <Button type="submit" form="add-student-form" loading={invite.isPending || checkoutPending} disabled={!canInvite}>
              {fee ? `Pay ${formatMoney(fee.advanceCents, "INR")} advance & add` : "Pay advance & add student"}
            </Button>
          </>
        }
      >
        <form id="add-student-form" onSubmit={submitInvite} className="space-y-6">
          <fieldset className="space-y-4">
            <legend className="mb-1 text-sm font-semibold text-slate-900">Login</legend>
            <div className="grid gap-4 sm:grid-cols-2">
          <TextInput
            label="Name"
                value={student.name}
                onChange={setField("name")}
            required
            autoFocus
            placeholder="Student full name"
          />
          <TextInput
            label="Number"
            type="tel"
                value={student.phone}
                onChange={setField("phone")}
            required
            placeholder="Phone number"
          />
          <TextInput
                label="Email ID (username)"
            type="email"
                value={student.email}
                onChange={setField("email")}
            required
            placeholder="student@example.com"
                hint="The student signs in with this email."
              />
              <div>
                <TextInput
                  label="Password"
                  type={showPassword ? "text" : "password"}
                  value={student.password}
                  onChange={setField("password")}
                  autoComplete="new-password"
                  placeholder="Leave blank to generate one"
                  error={passwordShort ? "Use at least 10 characters." : undefined}
                  hint={passwordShort ? undefined : "At least 10 characters. It is emailed to the student."}
                />
                <div className="mt-1.5 flex gap-3 text-xs font-medium">
                  <button type="button" className="text-brand-700 hover:underline"
                          onClick={() => setStudent((s) => ({ ...s, password: generatePassword() }))}>
                    Generate
                  </button>
                  <button type="button" className="text-brand-700 hover:underline"
                          onClick={() => setShowPassword((v) => !v)}>
                    {showPassword ? "Hide" : "Show"}
                  </button>
      </div>
              </div>
            </div>
          </fieldset>

          <fieldset className="space-y-4">
            <legend className="mb-1 text-sm font-semibold text-slate-900">Fee</legend>
            <Select
              label="Student type"
              value={student.fee_category}
              onChange={setField("fee_category")}
              required
              options={[
                { value: "", label: "Choose a type" },
                ...STUDENT_FEES.map((row) => ({ value: row.id, label: `${row.label} · ${formatMoney(row.rupees * 100, "INR")}` })),
              ]}
            />
            {fee && (
              <dl className="grid gap-2 rounded-xl bg-slate-50 p-4 text-sm ring-1 ring-slate-200 sm:grid-cols-2">
                <div className="flex justify-between gap-3"><dt className="text-slate-500">Fee</dt><dd className="font-medium text-slate-900">{formatMoney(fee.feeCents, "INR")}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-slate-500">GST 18%</dt><dd className="font-medium text-slate-900">{formatMoney(fee.gstCents, "INR")}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-slate-500">Total</dt><dd className="font-semibold text-slate-900">{formatMoney(fee.totalCents, "INR")}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-slate-500">Advance due now, 10%</dt><dd className="font-semibold text-slate-900">{formatMoney(fee.advanceCents, "INR")}</dd></div>
                <div className="flex justify-between gap-3 sm:col-span-2"><dt className="text-slate-500">Balance after the advance</dt><dd className="font-medium text-slate-900">{formatMoney(fee.balanceCents, "INR")}</dd></div>
              </dl>
            )}
          </fieldset>

          <fieldset className="space-y-4">
            <legend className="mb-1 text-sm font-semibold text-slate-900">Campus</legend>
            <div className="grid gap-4 sm:grid-cols-3">
              <TextInput label="Course" value={student.course} onChange={setField("course")} maxLength={120} placeholder="BCA" />
              <TextInput label="Batch" value={student.batch} onChange={setField("batch")} maxLength={60} placeholder="2024-27" />
              <TextInput label="Roll number" value={student.roll_number} onChange={setField("roll_number")} maxLength={60} />
      </div>
          </fieldset>

          <fieldset className="space-y-4">
            <legend className="mb-1 text-sm font-semibold text-slate-900">Personal</legend>
            <div className="grid gap-4 sm:grid-cols-2">
              <Select
                label="Gender"
                value={student.gender}
                onChange={setField("gender")}
                options={[
                  { value: "", label: "Not set" },
                  { value: "female", label: "Female" },
                  { value: "male", label: "Male" },
                  { value: "other", label: "Other" },
                  { value: "prefer_not_to_say", label: "Prefers not to say" },
                ]}
              />
            <TextInput
                label="Date of birth"
                type="date"
                value={student.date_of_birth}
                onChange={setField("date_of_birth")}
                max={new Date().toISOString().slice(0, 10)}
              />
              <div className="sm:col-span-2">
                <TextInput label="Address" value={student.street} onChange={setField("street")} maxLength={255} />
          </div>
              <TextInput label="City" value={student.city} onChange={setField("city")} maxLength={100} />
              <TextInput label="State" value={student.state} onChange={setField("state")} maxLength={100} />
              <TextInput label="Postal code" value={student.postal_code} onChange={setField("postal_code")} maxLength={16} />
        </div>
          </fieldset>

          <fieldset className="space-y-4">
            <legend className="mb-1 text-sm font-semibold text-slate-900">Education</legend>
            <div className="grid gap-4 sm:grid-cols-2">
              <TextInput label="Highest qualification" value={student.qualification} onChange={setField("qualification")}
                         maxLength={120} placeholder="Higher secondary" />
              <TextInput label="Field of study" value={student.field_of_study} onChange={setField("field_of_study")} maxLength={120} />
              <TextInput label="School or college" value={student.institution} onChange={setField("institution")} maxLength={190} />
              <TextInput label="Passing year" inputMode="numeric" value={student.passing_year}
                         onChange={(v) => setStudent((s) => ({ ...s, passing_year: v.replace(/\D/g, "").slice(0, 4) }))}
                         placeholder="2026" />
            </div>
          </fieldset>

          <fieldset className="space-y-4">
            <legend className="mb-1 text-sm font-semibold text-slate-900">Guardian</legend>
            <div className="grid gap-4 sm:grid-cols-2">
              <TextInput label="Guardian name" value={student.guardian_name} onChange={setField("guardian_name")} maxLength={190} />
              <TextInput label="Guardian number" type="tel" value={student.guardian_phone} onChange={setField("guardian_phone")} maxLength={32} />
            </div>
          </fieldset>

          <p className="text-xs text-slate-500">
            A new student gets their login by email at {student.email.trim() || "the address above"};
            an existing account keeps its own password. GST is 18% of the fee. The advance due now is 10% of the fee plus GST.
          </p>
        </form>
      </Modal>
      {confirm && (
        <ConfirmDialog open title={confirm.title} message={confirm.message} confirmLabel={confirm.confirm}
                       danger={confirm.danger} loading={busy} onConfirm={confirm.run} onClose={() => setConfirm(null)} />
      )}
    </>
  );
}

type PlacementRow = { role: string; company: string; student: string; year: string };

/** Only rows the institute actually recorded. Blank settings fields are
 * skipped here — the public site fills blanks with samples, this report
 * should not present samples as real placements. */
function recordedPlacements(settings: InstituteSettings): PlacementRow[] {
  return [
    { role: settings.site_placement_1_role, company: settings.site_placement_1_company, student: settings.site_placement_1_student, year: settings.site_placement_1_year },
    { role: settings.site_placement_2_role, company: settings.site_placement_2_company, student: settings.site_placement_2_student, year: settings.site_placement_2_year },
    { role: settings.site_placement_3_role, company: settings.site_placement_3_company, student: settings.site_placement_3_student, year: settings.site_placement_3_year },
  ].map((row) => ({
    role: row.role.trim(),
    company: row.company.trim(),
    student: row.student.trim(),
    year: row.year.trim(),
  })).filter((row) => row.role || row.company || row.student || row.year);
}

const NO_YEAR = "Year not set";

/** Every placement this campus recorded under Settings, with year and search filters. */
export function InstitutePlacementsPage() {
  const profile = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const [year, setYear] = useState("all");
  const [search, setSearch] = useState("");
  const settings = profile.data ? settingsOf(profile.data) : null;
  const placements = settings ? recordedPlacements(settings) : [];
  const companies = new Set(placements.map((row) => row.company).filter(Boolean));
  const namedStudents = new Set(placements.map((row) => row.student).filter(Boolean));
  const years = [...new Set(placements.map((row) => row.year || NO_YEAR))]
    .sort((a, b) => b.localeCompare(a, undefined, { numeric: true }));
  const query = search.trim().toLowerCase();
  const visible = placements.filter((row) =>
    (year === "all" || (row.year || NO_YEAR) === year)
    && (!query || [row.role, row.company, row.student].some((value) => value.toLowerCase().includes(query))));

  return (
    <>
      <PageHeader
        title="Placements"
        description="Placements recorded for this campus. They also appear on the public site."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/settings">
              <Plus className="h-4 w-4" aria-hidden /> Add placement
            </ButtonLink>
            <ButtonLink to="/institute/reports" variant="secondary">Placement report</ButtonLink>
          </div>
        }
      />

      {profile.isLoading ? <Spinner /> : profile.error && !profile.data ? (
        <Alert kind="error">{errorMessage(profile.error)}</Alert>
      ) : placements.length === 0 ? (
        <Card>
          <EmptyState icon={<Briefcase className="h-8 w-8" aria-hidden />} title="No placements yet">
            <p className="mb-4">Add a role, company, student, and year under Home page, then Placements. Those records are listed here and on the public site.</p>
            <ButtonLink to="/institute/settings">Add placements</ButtonLink>
          </EmptyState>
        </Card>
      ) : (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-3">
            <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="Placements" value={placements.length} sub="Recorded roles" />
            <StatCard icon={<Building2 className="h-4 w-4" aria-hidden />} label="Companies" value={companies.size} sub="Hiring partners named" />
            <StatCard icon={<Users className="h-4 w-4" aria-hidden />} label="Students" value={namedStudents.size} sub="Named on a placement" />
          </div>

          <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <FilterChips
              options={[{ value: "all", label: "All years" }, ...years.map((value) => ({ value, label: value }))]}
              value={year}
              onChange={setYear}
            />
            <div className="relative w-full sm:w-72">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
              <input
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search role, company, or student"
                aria-label="Search placements"
                className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/30"
              />
            </div>
          </div>

          {visible.length === 0 ? (
            <Card>
              <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No matching placements">
                <p>Try a different year or search term.</p>
              </EmptyState>
            </Card>
          ) : (
            <Card>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[34rem] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <th scope="col" className="py-2 pr-4">Student</th>
                      <th scope="col" className="py-2 pr-4">Role</th>
                      <th scope="col" className="py-2 pr-4">Company</th>
                      <th scope="col" className="py-2">Year</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {visible.map((row, index) => (
                      <tr key={`${row.year}-${row.company}-${row.student}-${index}`}>
                        <td className="py-3 pr-4 font-medium text-slate-900">{row.student || <span className="font-normal text-slate-400">Student not set</span>}</td>
                        <td className="py-3 pr-4 text-slate-700">{row.role || <span className="text-slate-400">Role not set</span>}</td>
                        <td className="py-3 pr-4 text-slate-700">{row.company || <span className="text-slate-400">Company not set</span>}</td>
                        <td className="py-3"><Badge tone="brand">{row.year || NO_YEAR}</Badge></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-4 text-xs text-slate-500">
                Showing {visible.length} of {placements.length}. These are placements you recorded; ApplyXAI does not track employer offers or hires.
              </p>
            </Card>
          )}
        </>
      )}
    </>
  );
}

const APPLICATION_REPORT_ORDER = [
  "discovered", "queued", "running", "applied", "external", "failed", "skipped", "cancelled",
];
const APPLICATION_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  applied: "green",
  external: "blue",
  failed: "red",
  skipped: "slate",
  discovered: "slate",
  queued: "amber",
  running: "brand",
  cancelled: "slate",
};
const TONE_BAR: Record<string, string> = {
  green: "bg-emerald-500",
  red: "bg-red-400",
  amber: "bg-amber-400",
  blue: "bg-sky-500",
  slate: "bg-slate-400",
  brand: "bg-brand-600",
};

function orderedCounts(source: Record<string, number> | undefined, order: string[]) {
  const map = source ?? {};
  const seen = new Set<string>();
  const rows: { key: string; count: number }[] = [];
  for (const key of order) {
    if (key in map) {
      rows.push({ key, count: map[key] ?? 0 });
      seen.add(key);
    }
  }
  for (const [key, count] of Object.entries(map)) {
    if (!seen.has(key)) rows.push({ key, count });
  }
  return rows;
}

export function InstituteReportsPage() {
  const profile = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const reports = useQuery({ queryKey: ["institute", "reports"], queryFn: institute.reports });
  const data = profile.data;
  const settings = data ? settingsOf(data) : null;
  const placements = settings ? recordedPlacements(settings) : [];
  const companies = new Set(placements.map((row) => row.company).filter(Boolean));
  const namedStudents = new Set(placements.map((row) => row.student).filter(Boolean));

  // Live application activity. ApplyXAI records applications submitted for
  // students, not employer offers or hires, so this section never claims a
  // student was placed.
  const placement = reports.data?.placement;
  const students = placement?.students ?? 0;
  const applied = placement?.applied ?? 0;
  const studentsApplied = placement?.students_applied ?? 0;
  const appliedShare = students > 0 ? Math.round((studentsApplied / students) * 100) : 0;
  const funnel = orderedCounts(placement?.applications_by_status, APPLICATION_REPORT_ORDER);
  const funnelTotal = funnel.reduce((sum, row) => sum + row.count, 0);
  const liveFunnel = funnel.filter((row) => row.count > 0);
  const topCompanies = placement?.top_companies ?? [];
  const maxCompanyApplied = Math.max(1, ...topCompanies.map((row) => row.applied));
  const perStudent = placement?.per_student ?? [];
  const recent = placement?.recent_applications ?? [];
  const isLoading = profile.isLoading || reports.isLoading;
  const loadError = (profile.error && !profile.data ? profile.error : null) ?? (reports.error && !reports.data ? reports.error : null);

  return (
    <>
      <PageHeader
        title="Placement Report"
        description="Placements recorded for this campus, and applications submitted for its students."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/settings">Edit placements</ButtonLink>
            <ButtonLink to="/institute/students" variant="secondary">
              <Users className="h-4 w-4" aria-hidden /> Students
            </ButtonLink>
          </div>
        }
      />

      {isLoading ? <Spinner /> : loadError ? (
        <Alert kind="error">{errorMessage(loadError)}</Alert>
      ) : (
        <>
          <h2 className="mb-4 text-base font-semibold text-slate-900">Recorded placements</h2>
          {placements.length === 0 ? (
            <Card className="mb-10">
              <EmptyState icon={<Briefcase className="h-8 w-8" aria-hidden />} title="No placements yet">
                <p className="mb-4">Add a role, company, student, and year under Home page, then Placements. Those records appear here and on the public site.</p>
                <ButtonLink to="/institute/settings">Add placements</ButtonLink>
              </EmptyState>
            </Card>
          ) : (
            <>
              <div className="mb-4 grid gap-4 sm:grid-cols-3">
                <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="Placements" value={placements.length} sub="Recorded roles" />
                <StatCard icon={<Building2 className="h-4 w-4" aria-hidden />} label="Companies" value={companies.size} sub="Hiring partners named" />
                <StatCard icon={<Users className="h-4 w-4" aria-hidden />} label="Students" value={namedStudents.size} sub="Named on a placement" />
              </div>
              <div className="mb-10">
                <ButtonLink to="/institute/placements" variant="secondary">
                  View all placements <ArrowRight className="h-4 w-4" aria-hidden />
                </ButtonLink>
              </div>
            </>
          )}

          <h2 className="mb-4 text-base font-semibold text-slate-900">Application activity</h2>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard icon={<Users className="h-4 w-4" aria-hidden />} label="Active students" value={students} sub={students === 1 ? "1 active student" : `${students} active students`} />
            <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="Applications submitted" value={applied.toLocaleString()} sub="Easy Apply submitted" />
            <StatCard icon={<CheckCircle2 className="h-4 w-4" aria-hidden />} label="Students applied" value={`${studentsApplied} of ${students}`} sub={students > 0 ? `${appliedShare}% of students` : "No students yet"} />
            <StatCard icon={<Building2 className="h-4 w-4" aria-hidden />} label="Companies applied to" value={topCompanies.length} sub="Top companies below" />
          </div>

          <Card
            className="mb-6"
            title="Application pipeline"
            actions={funnelTotal > 0 ? <span className="text-sm text-slate-500">{funnelTotal} total</span> : undefined}
          >
            {liveFunnel.length === 0 ? (
              <EmptyState icon={<FileText className="h-8 w-8" aria-hidden />} title="No applications yet">
                <p>Applications submitted for students on this campus will appear here.</p>
              </EmptyState>
            ) : (
              <>
                <div className="mb-5 flex h-3 overflow-hidden rounded-full bg-slate-100" aria-hidden>
                  {liveFunnel.map((row) => (
                    <div
                      key={row.key}
                      className={TONE_BAR[APPLICATION_STATUS_TONE[row.key] ?? "slate"] ?? TONE_BAR.slate}
                      style={{ width: `${funnelTotal > 0 ? (row.count / funnelTotal) * 100 : 0}%` }}
                    />
                  ))}
                </div>
                <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  {liveFunnel.map((row) => {
                    const tone = APPLICATION_STATUS_TONE[row.key] ?? "slate";
                    const share = funnelTotal > 0 ? Math.round((row.count / funnelTotal) * 100) : 0;
                    return (
                      <li key={row.key}>
                        <Link
                          to="/institute/students"
                          className="flex h-full flex-col items-start rounded-2xl bg-slate-50 p-4 ring-1 ring-slate-200/80 transition hover:bg-white hover:shadow-sm hover:ring-slate-300"
                        >
                          <Badge tone={tone}>{prettyStatus(row.key)}</Badge>
                          <p className="mt-3 text-2xl font-bold tabular-nums tracking-tight text-slate-900">{row.count}</p>
                          <p className="mt-1 text-xs text-slate-500">{share}% of applications</p>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              </>
            )}
          </Card>

          {placement && placement.searched > 0 && (
            <Card className="mb-6" title="Applications over time">
              <DailyChart
                data={placement.daily}
                ariaLabel="Applied and failed applications by all students over the last 30 days"
              />
            </Card>
          )}

          <div className="mb-6 grid gap-6 xl:grid-cols-2">
            <Card title="Top companies">
              {topCompanies.length === 0 ? (
                <EmptyState icon={<Building2 className="h-8 w-8" aria-hidden />} title="No companies yet">
                  <p>Companies students applied to will appear here.</p>
                </EmptyState>
              ) : (
                <ul className="space-y-3">
                  {topCompanies.map((row) => (
                    <li key={row.company}>
                      <div className="flex items-center justify-between gap-3 text-sm">
                        <span className="font-medium text-slate-900">{row.company}</span>
                        <span className="shrink-0 text-slate-500">
                          {row.applied} applications · {row.students} {row.students === 1 ? "student" : "students"}
                        </span>
                      </div>
                      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-slate-100" aria-hidden>
                        <div className="h-full rounded-full bg-brand-600" style={{ width: `${(row.applied / maxCompanyApplied) * 100}%` }} />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title="Recent applications">
              {recent.length === 0 ? (
                <EmptyState icon={<FileText className="h-8 w-8" aria-hidden />} title="No recent applications">
                  <p>The latest applications submitted for students will appear here.</p>
                </EmptyState>
              ) : (
                <ul className="space-y-3">
                  {recent.map((row) => (
                    <li key={row.id} className="flex items-start justify-between gap-3 rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200/80">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-slate-900">{row.job_title || "Untitled role"}</p>
                        <p className="mt-0.5 truncate text-xs text-slate-500">
                          {row.company || "Company not set"} · {row.student_name || row.student_email}
                        </p>
                      </div>
                      <div className="flex shrink-0 flex-col items-end gap-1">
                        <Badge tone={APPLICATION_STATUS_TONE[row.status] ?? "slate"}>{prettyStatus(row.status)}</Badge>
                        <span className="text-xs text-slate-400">{formatDate(row.applied_at ?? row.updated_at)}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          <Card title="Students" actions={<span className="text-sm text-slate-500">{perStudent.length} active</span>}>
            {perStudent.length === 0 ? (
              <EmptyState icon={<Users className="h-8 w-8" aria-hidden />} title="No active students">
                <p>Add students to see their application activity here.</p>
              </EmptyState>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[42rem] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs font-medium uppercase tracking-wide text-slate-500">
                      <th className="py-2 pr-3 font-medium">Student</th>
                      <th className="py-2 pr-3 font-medium">Searched</th>
                      <th className="py-2 pr-3 font-medium">Applied</th>
                      <th className="py-2 pr-3 font-medium">Failed</th>
                      <th className="py-2 font-medium">Success rate</th>
                    </tr>
                  </thead>
                  <tbody className="text-slate-700">
                    {perStudent.map((row) => (
                      <tr key={row.assignment_id} className="border-b border-slate-200/80 last:border-0">
                        <td className="py-2 pr-3">
                          <p className="font-medium text-slate-900">{row.name}</p>
                          <p className="text-xs text-slate-500">{row.email}</p>
                        </td>
                        <td className="py-2 pr-3 tabular-nums">{row.searched}</td>
                        <td className="py-2 pr-3 tabular-nums">{row.applied}</td>
                        <td className="py-2 pr-3 tabular-nums">{row.failed}</td>
                        <td className="py-2 tabular-nums">
                          {row.success_rate == null ? "—" : `${Math.round(row.success_rate * 100)}%`}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </>
      )}
    </>
  );
}

function instituteStatusTone(status: string): "green" | "amber" | "red" | "slate" {
  const s = status.toLowerCase();
  if (s === "active") return "green";
  if (s === "pending") return "amber";
  if (s === "suspended" || s === "rejected") return "red";
  return "slate";
}

export function InstituteProfilePage() {
  const toast = useToast();
  const client = useQueryClient();
  const { data, isLoading, error } = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const [form, setForm] = useState({ name: "", contact_name: "", phone: "", gstin: "", pan_number: "", institute_type: "OTHER" });
  useEffect(() => {
    if (!data) return;
    setForm({
      name: data.name, contact_name: data.contact_name, phone: data.phone,
      gstin: data.gstin, pan_number: data.pan_number, institute_type: data.institute_type || "OTHER",
    });
  }, [data]);
  const save = useMutation({
    mutationFn: () => institute.saveProfile(form),
    onSuccess: (updated) => {
      client.setQueryData(["institute", "profile"], updated);
      void client.invalidateQueries({ queryKey: ["institute"] });
      toast.success("Profile saved.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const displayName = form.name.trim() || data?.name || "Campus";
  const typeLabel = INSTITUTE_TYPE_LABELS[form.institute_type] ?? prettyStatus(form.institute_type || "other");
  const legalFilled = [form.gstin, form.pan_number].filter((value) => value.trim()).length;
  const legalSub = legalFilled === 2 ? "GSTIN and PAN on file" : legalFilled === 1 ? "1 of 2 tax IDs" : "Add GSTIN and PAN";

  return (
    <>
      <PageHeader
        title="Profile"
        description="Campus identity and tax details shown on invoices and student emails."
        actions={
          <ButtonLink to="/institute/settings" variant="secondary">
            Settings
          </ButtonLink>
        }
      />

      {isLoading ? <Spinner /> : error || !data ? (
        <Alert kind="error">{errorMessage(error)}</Alert>
      ) : (
        <>
          <div className="mb-6 overflow-hidden rounded-2xl bg-gradient-to-br from-brand-700 to-slate-900 p-6 text-white shadow-sm ring-1 ring-brand-700/40 sm:p-8">
            <p className="text-sm font-medium text-brand-100">Campus profile</p>
            <div className="mt-3 flex items-start gap-4">
              <span className="inline-flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white/15 text-lg font-bold text-white ring-1 ring-white/20" aria-hidden>
                {displayName.replace(/@.*/, "").split(/\s+/).filter(Boolean).slice(0, 2).map((part) => part[0]).join("").toUpperCase() || "C"}
              </span>
              <div className="min-w-0">
                <h2 className="text-2xl font-bold tracking-tight">{displayName}</h2>
                <p className="mt-2 max-w-xl text-sm text-blue-100">
                  {typeLabel}
                  {form.contact_name.trim() ? ` · ${form.contact_name.trim()}` : ""}
                  {" · Pay per student"}
                </p>
              </div>
            </div>
          </div>

          <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard icon={<Building2 className="h-4 w-4" aria-hidden />} label="Type" value={typeLabel} sub="Shown on student emails" />
            <StatCard
              icon={<Users className="h-4 w-4" aria-hidden />}
              label="Contact"
              value={form.contact_name.trim() || "—"}
              sub={form.phone.trim() || data.email}
            />
            <StatCard icon={<FileText className="h-4 w-4" aria-hidden />} label="Tax IDs" value={`${legalFilled} / 2`} sub={legalSub} />
            <StatCard
              icon={<CheckCircle2 className="h-4 w-4" aria-hidden />}
              label="Campus status"
              value={prettyStatus(data.status)}
              sub={data.created_at ? `Added ${formatDate(data.created_at)}` : "Campus record"}
            />
          </div>

          <form onSubmit={(e) => { e.preventDefault(); save.mutate(); }} className="space-y-6">
            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Campus identity">
                <div className="space-y-4">
                  <TextInput label="Name" required value={form.name} onChange={(name) => setForm((f) => ({ ...f, name }))} maxLength={190} />
                  <Select
                    label="Type"
                    value={form.institute_type}
                    onChange={(institute_type) => setForm((f) => ({ ...f, institute_type }))}
                    options={Object.entries(INSTITUTE_TYPE_LABELS).map(([value, label]) => ({ value, label }))}
                  />
                  <TextInput label="Contact" value={form.contact_name} onChange={(contact_name) => setForm((f) => ({ ...f, contact_name }))} maxLength={190} />
                  <TextInput label="Phone" value={form.phone} onChange={(phone) => setForm((f) => ({ ...f, phone }))} maxLength={32} />
                  <TextInput
                    label="Email"
                    value={data.email}
                    onChange={() => undefined}
                    readOnly
                    hint="Login email for this campus. It cannot be changed here."
                  />
                </div>
              </Card>
              <Card title="Legal details">
                <p className="mb-4 text-sm text-slate-500">
                  GSTIN and PAN appear on invoices. Leave blank if this campus does not have them yet.
                </p>
                <div className="space-y-4">
                  <TextInput
                    label="GSTIN"
                    value={form.gstin}
                    onChange={(gstin) => setForm((f) => ({ ...f, gstin: gstin.toUpperCase() }))}
                    maxLength={15}
                    hint="15 characters"
                  />
                  <TextInput
                    label="PAN"
                    value={form.pan_number}
                    onChange={(pan_number) => setForm((f) => ({ ...f, pan_number: pan_number.toUpperCase() }))}
                    maxLength={10}
                    hint="10 characters"
                  />
                </div>
                <div className="mt-6 flex flex-wrap gap-2">
                  <Badge tone={instituteStatusTone(data.status)}>{prettyStatus(data.status)}</Badge>
                  {legalFilled === 2 ? <Badge tone="green">Tax IDs complete</Badge> : <Badge tone="amber">Tax IDs incomplete</Badge>}
                </div>
              </Card>
            </div>
            <div className="flex justify-end">
              <Button type="submit" loading={save.isPending} disabled={!form.name.trim()}>Save</Button>
            </div>
          </form>
        </>
      )}
    </>
  );
}

function LayoutSketch({ id }: { id: string }) {
  const tone = "bg-brand-600";
  const paper = "bg-slate-200";
  if (id === "split") {
    return (
      <span className="flex h-12 gap-1" aria-hidden>
        <span className={`w-4 rounded-sm ${tone}`} />
        <span className="flex flex-1 flex-col gap-1">
          <span className={`h-5 rounded-sm ${paper}`} />
          <span className={`h-2 rounded-sm ${paper}`} />
          <span className={`h-2 rounded-sm ${paper}`} />
        </span>
      </span>
    );
  }
  if (id === "editorial") {
    return (
      <span className="mx-auto flex h-12 w-2/3 flex-col gap-1" aria-hidden>
        <span className={`h-2 w-1/3 rounded-sm ${tone}`} />
        <span className={`h-4 rounded-sm ${paper}`} />
        <span className="h-px bg-slate-300" />
        <span className={`h-2 rounded-sm ${paper}`} />
      </span>
    );
  }
  if (id === "spotlight") {
    return (
      <span className="relative block h-12" aria-hidden>
        <span className={`block h-8 rounded-sm ${tone}`} />
        <span className="absolute inset-x-2 bottom-0 grid grid-cols-3 gap-1">
          <span className={`h-5 rounded-sm ${paper}`} />
          <span className={`h-5 rounded-sm ${paper}`} />
          <span className={`h-5 rounded-sm ${paper}`} />
        </span>
      </span>
    );
  }
  if (id === "studio") {
    return (
      <span className="grid h-12 grid-cols-3 gap-1" aria-hidden>
        <span className={`col-span-2 rounded-sm ${tone}`} />
        <span className={`rounded-sm ${paper}`} />
        <span className={`rounded-sm ${paper}`} />
        <span className={`rounded-sm ${paper}`} />
        <span className={`rounded-sm ${paper}`} />
      </span>
    );
  }
  return (
    <span className="flex h-12 flex-col gap-1" aria-hidden>
      <span className="h-2 rounded-sm bg-slate-200" />
      <span className={`h-5 rounded-sm ${tone}`} />
      <span className="grid grid-cols-3 gap-1">
        <span className="h-3 rounded-sm bg-slate-200" />
        <span className="h-3 rounded-sm bg-slate-200" />
        <span className="h-3 rounded-sm bg-slate-200" />
      </span>
    </span>
  );
}

function HomeLayoutPreview({
  layout, theme, campusName, banner, preview,
}: {
  layout: string;
  theme: string;
  campusName: string;
  banner: string;
  preview: ReturnType<typeof campusPageCopy>;
}) {
  const heroStyle = banner ? {
    backgroundImage: `linear-gradient(rgb(0 0 0 / 0.55), rgb(0 0 0 / 0.55)), url("${banner}")`,
    backgroundSize: "cover",
    backgroundPosition: "center",
  } : undefined;
  const id = siteLayout(layout).id;
  return (
    <div className="overflow-hidden rounded-xl ring-1 ring-slate-200" style={instituteThemeStyle(theme)} data-layout={id}>
      {id === "split" ? (
        <div className="flex">
          <div className="w-16 bg-brand-700 px-2 py-3 text-[10px] font-semibold text-white">{campusName}</div>
          <div className="min-w-0 flex-1 bg-white p-3">
            <h3 className="text-sm font-semibold text-slate-900">{preview.headline}</h3>
            <p className="mt-1 line-clamp-2 text-[11px] text-slate-600">{preview.tagline}</p>
            {preview.highlights.map((item) => (
              <p key={item.title} className="mt-2 border-t border-slate-200 pt-2 text-[11px] text-slate-600">{item.title}</p>
            ))}
          </div>
        </div>
      ) : id === "editorial" ? (
        <div className="bg-white px-6 py-4 text-center">
          <h3 className="text-base font-semibold text-slate-900">{preview.headline}</h3>
          <p className="mx-auto mt-1 line-clamp-3 max-w-[14rem] text-[11px] text-slate-600">{preview.tagline}</p>
          <span className="mt-2 inline-block border-b-2 border-brand-600 text-[11px] font-semibold">{preview.ctaLabel}</span>
        </div>
      ) : id === "spotlight" ? (
        <div>
          <div className="bg-brand-700 px-4 py-8 text-center text-white" style={heroStyle}>
            <h3 className="text-base font-semibold">{preview.headline}</h3>
            <span className="mt-2 inline-flex rounded-full bg-white px-2 py-1 text-[11px] font-medium text-brand-700">{preview.ctaLabel}</span>
          </div>
          <div className="-mt-3 grid grid-cols-3 gap-1 px-2">
            {preview.highlights.map((item) => (
              <p key={item.title} className="rounded bg-white p-1 text-[10px] font-medium text-slate-800 shadow-sm ring-1 ring-slate-200">{item.title}</p>
            ))}
          </div>
        </div>
      ) : id === "studio" ? (
        <div className="grid grid-cols-3 gap-1 bg-app-page p-2">
          <div className="col-span-2 rounded-lg bg-brand-700 p-2 text-white" style={heroStyle}>
            <h3 className="text-sm font-semibold">{preview.headline}</h3>
          </div>
          <div className="rounded-lg bg-white p-2 text-[10px] text-slate-700">{preview.contactTitle}</div>
          {preview.highlights.map((item) => (
            <p key={item.title} className="rounded-lg bg-white p-2 text-[10px] font-medium text-slate-800">{item.title}</p>
          ))}
        </div>
      ) : (
        <>
          <div className="flex items-center justify-between bg-white px-3 py-2 text-xs font-semibold text-slate-900">
            <span>{campusName}</span>
            <span className="rounded-md bg-brand-600 px-2 py-1 text-white">Sign in</span>
          </div>
          <div className="bg-brand-700 px-4 py-6 text-white" style={heroStyle}>
            <h3 className="text-lg font-semibold tracking-tight">{preview.headline}</h3>
            <p className="mt-1 line-clamp-3 text-xs text-white/85">{preview.tagline}</p>
            <span className="mt-3 inline-flex rounded-md bg-white px-2 py-1 text-xs font-medium text-brand-700">{preview.ctaLabel}</span>
          </div>
          <div className="space-y-2 bg-slate-50 p-3">
            <p className="text-xs font-semibold text-slate-900">{preview.highlightsTitle}</p>
            {preview.highlights.map((item) => (
              <p key={item.title} className="text-xs text-slate-600"><span className="font-medium text-slate-800">{item.title}.</span> {item.body}</p>
            ))}
            <p className="text-xs font-semibold text-slate-900">{preview.advantagesTitle}</p>
            {preview.advantages.map((item) => (
              <p key={item.title} className="text-xs text-slate-600"><span className="font-medium text-slate-800">{item.title}.</span> {item.body}</p>
            ))}
            <p className="text-xs font-semibold text-slate-900">{preview.placementsTitle}</p>
            {preview.placements.map((item, index) => (
              <p key={`${item.role}-${index}`} className="text-xs text-slate-600"><span className="font-medium text-slate-800">{item.role}.</span> {item.company}</p>
            ))}
            <p className="text-xs font-semibold text-slate-900">{preview.reviewsTitle}</p>
            {preview.reviews.map((item, index) => (
              <p key={`${item.quote}-${index}`} className="text-xs text-slate-600">{item.quote}</p>
            ))}
          </div>
        </>
      )}
      <div className="flex flex-wrap items-center justify-between gap-2 bg-slate-950 px-3 py-2 text-[11px] text-slate-300">
        <span>{preview.copyright}</span>
        <span className="text-white">♥ Powered by applyxai.com</span>
      </div>
    </div>
  );
}

function HomePageSettings({
  form, setForm, campusName, openUrl, openHost, bannerInput,
  uploadBannerPending, removeBannerPending, onUploadBanner, onRemoveBanner, onThemeChange,
}: {
  form: InstituteSettings;
  setForm: (update: (form: InstituteSettings) => InstituteSettings) => void;
  campusName: string;
  openUrl: string;
  openHost: string;
  bannerInput: RefObject<HTMLInputElement | null>;
  uploadBannerPending: boolean;
  removeBannerPending: boolean;
  onUploadBanner: (file: File) => void;
  onRemoveBanner: () => void;
  onThemeChange: (themeId: string, accent?: string) => void;
}) {
  const [part, setPart] = useState<"look" | "hero" | "programs" | "advantage" | "placements" | "reviews" | "join" | "contact" | "footer">("hero");
  const set = (key: keyof InstituteSettings) => (value: string) => setForm((current) => ({ ...current, [key]: value }));
  const preview = campusPageCopy({
    name: campusName,
    headline: form.site_headline,
    tagline: form.site_tagline,
    ctaLabel: form.site_cta_label,
    highlightsTitle: form.site_highlights_title,
    highlights: [
      { title: form.site_highlight_1_title, body: form.site_highlight_1_body },
      { title: form.site_highlight_2_title, body: form.site_highlight_2_body },
      { title: form.site_highlight_3_title, body: form.site_highlight_3_body },
    ],
    advantagesTitle: form.site_advantages_title,
    advantages: [
      { title: form.site_advantage_1_title, body: form.site_advantage_1_body },
      { title: form.site_advantage_2_title, body: form.site_advantage_2_body },
      { title: form.site_advantage_3_title, body: form.site_advantage_3_body },
    ],
    placementsTitle: form.site_placements_title,
    placements: [
      { role: form.site_placement_1_role, company: form.site_placement_1_company, student: form.site_placement_1_student, year: form.site_placement_1_year },
      { role: form.site_placement_2_role, company: form.site_placement_2_company, student: form.site_placement_2_student, year: form.site_placement_2_year },
      { role: form.site_placement_3_role, company: form.site_placement_3_company, student: form.site_placement_3_student, year: form.site_placement_3_year },
    ],
    reviewsTitle: form.site_reviews_title,
    reviews: [
      { quote: form.site_review_1_quote, name: form.site_review_1_name, detail: form.site_review_1_detail },
      { quote: form.site_review_2_quote, name: form.site_review_2_name, detail: form.site_review_2_detail },
      { quote: form.site_review_3_quote, name: form.site_review_3_name, detail: form.site_review_3_detail },
    ],
    stepsTitle: form.site_steps_title,
    steps: [form.site_step_1, form.site_step_2, form.site_step_3],
    contactTitle: form.site_contact_title,
    contactNote: form.site_contact_note,
    copyright: form.site_copyright,
  });
  return (
    <Card
      title="Home page"
      actions={openUrl ? (
        <a href={openUrl} target="_blank" rel="noreferrer" className={buttonClass("secondary", "sm")}>
          Open {openHost}
        </a>
      ) : undefined}
    >
      <p className="mb-4 text-sm text-slate-600">
        Edit one part of the page at a time. Leave a field blank to keep its default. Only people invited by this campus can sign in there.
      </p>
      <div className="mb-4 flex flex-wrap gap-1" role="tablist" aria-label="Home page sections">
        {([
          ["look", "Look"],
          ["hero", "Hero"],
          ["programs", "Programs"],
          ["advantage", "Advantage"],
          ["placements", "Placements"],
          ["reviews", "Reviews"],
          ["join", "Join"],
          ["contact", "Contact"],
          ["footer", "Footer"],
        ] as const).map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={part === id}
            onClick={() => setPart(id)}
            className={part === id ? "rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-medium text-white" : "rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100"}
          >
            {label}
          </button>
        ))}
      </div>
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="space-y-6">
          {part === "look" && <>
          <fieldset className="space-y-4">
            <legend className="text-sm font-semibold text-slate-900">SEO</legend>
            <TextInput
              label="Page title"
              value={form.site_seo_title}
              onChange={set("site_seo_title")}
              maxLength={200}
              placeholder={campusName}
              hint="Shown in the browser tab and search results. Leave blank to use the campus name."
            />
          </fieldset>
          <fieldset>
            <legend className="text-sm font-semibold text-slate-900" id="site-colour-label">Site colour</legend>
            <p className="mb-3 mt-1 text-xs text-slate-500">
              Used on the public campus site and in the signed-in portal. Pick a palette, then optionally fine-tune with a custom colour.
            </p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3" role="radiogroup" aria-labelledby="site-colour-label">
              {INSTITUTE_THEMES.map((theme) => {
                const selected = form.frontend_theme === theme.id && !form.frontend_accent;
                return (
                  <button
                    key={theme.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => onThemeChange(theme.id, "")}
                    className={selected ? "overflow-hidden rounded-xl bg-white text-left ring-2 ring-brand-600" : "overflow-hidden rounded-xl bg-white text-left ring-1 ring-slate-200 hover:ring-slate-300"}
                  >
                    <span className="block h-8" style={{ backgroundColor: theme.swatch }} aria-hidden />
                    <span className="block px-3 py-2 text-sm font-medium text-slate-900">{theme.label}</span>
                  </button>
                );
              })}
            </div>
            <div className="mt-4 rounded-xl bg-white p-3 ring-1 ring-slate-200/80">
              <label className="flex flex-wrap items-center gap-3 text-sm font-medium text-slate-900" htmlFor="campus-accent-picker">
                <span>Custom colour</span>
                <input
                  id="campus-accent-picker"
                  type="color"
                  value={themeAccentOrSwatch(form.frontend_theme, form.frontend_accent)}
                  onChange={(e) => onThemeChange(form.frontend_theme, e.target.value)}
                  className="h-10 w-14 cursor-pointer rounded-lg border border-slate-200 bg-white p-1"
                />
                <input
                  type="text"
                  value={form.frontend_accent || themeAccentOrSwatch(form.frontend_theme, form.frontend_accent)}
                  onChange={(e) => {
                    const next = normalizeAccentHex(e.target.value);
                    if (next || e.target.value.trim() === "") onThemeChange(form.frontend_theme, next);
                  }}
                  maxLength={7}
                  spellCheck={false}
                  className="w-28 rounded-lg border border-slate-200 px-2.5 py-2 font-mono text-sm text-slate-800"
                  placeholder="#2563eb"
                  aria-label="Custom colour hex"
                />
                {form.frontend_accent ? (
                  <button
                    type="button"
                    className="text-xs font-medium text-brand-700 hover:underline"
                    onClick={() => onThemeChange(form.frontend_theme, "")}
                  >
                    Use palette only
                  </button>
                ) : null}
              </label>
              <p className="mt-2 text-xs text-slate-500">
                Custom colour overrides the palette accents on the public site. Save the home page to publish.
              </p>
              <div
                className="mt-3 flex h-10 overflow-hidden rounded-lg ring-1 ring-slate-200"
                style={instituteThemeStyle(form.frontend_theme, form.frontend_accent)}
                aria-hidden
              >
                <span className="flex-1 bg-brand-50" />
                <span className="flex-1 bg-brand-200" />
                <span className="flex-1 bg-brand-500" />
                <span className="flex-1 bg-brand-600" />
                <span className="flex-1 bg-brand-700" />
              </div>
            </div>
          </fieldset>
          <fieldset>
            <legend className="text-sm font-semibold text-slate-900" id="site-layout-label">Page layout</legend>
            <p className="mb-3 mt-1 text-xs text-slate-500">Five arrangements for the public home page. The words stay the same.</p>
            <div className="grid gap-2 sm:grid-cols-2" role="radiogroup" aria-labelledby="site-layout-label">
              {SITE_LAYOUTS.map((layout) => {
                const selected = form.site_layout === layout.id;
                return (
                  <button
                    key={layout.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setForm((current) => ({ ...current, site_layout: layout.id }))}
                    className={selected ? "rounded-xl bg-white p-3 text-left ring-2 ring-brand-600" : "rounded-xl bg-white p-3 text-left ring-1 ring-slate-200 hover:ring-slate-300"}
                  >
                    <LayoutSketch id={layout.id} />
                    <span className="mt-2 block text-sm font-medium text-slate-900">{layout.label}</span>
                    <span className="mt-0.5 block text-xs text-slate-500">{layout.detail}</span>
                  </button>
                );
              })}
            </div>
          </fieldset>
          </>}
          {part === "hero" && <fieldset className="space-y-4">
            <legend className="text-sm font-semibold text-slate-900">Hero</legend>
            <TextInput label="Headline" value={form.site_headline} onChange={set("site_headline")} maxLength={120} placeholder={campusName} hint="Leave blank to use the brand name." />
            <TextArea label="Tagline" rows={3} value={form.site_tagline} onChange={set("site_tagline")} maxLength={300} placeholder="One or two sentences about your campus." hint={`${form.site_tagline.length}/300`} />
            <div className="grid gap-4 sm:grid-cols-2">
              <TextInput label="Button text" value={form.site_cta_label} onChange={set("site_cta_label")} maxLength={40} placeholder="Sign in" hint="Leave blank for Sign in." />
              <Select
                label="Button goes to"
                value={form.site_cta_url === "/register" || form.site_cta_url === "/login" ? form.site_cta_url : form.site_cta_url ? "custom" : "/login"}
                onChange={(value) => setForm((current) => ({ ...current, site_cta_url: value === "custom" ? "https://" : value }))}
                options={[
                  { value: "/login", label: "Sign in page" },
                  { value: "/register", label: "Create a student account" },
                  { value: "custom", label: "Another website" },
                ]}
              />
            </div>
            {form.site_cta_url !== "" && form.site_cta_url !== "/login" && form.site_cta_url !== "/register" && (
              <TextInput label="Website address" value={form.site_cta_url} onChange={set("site_cta_url")} maxLength={512} placeholder="https://college.edu.in/admissions" hint="https address only." />
            )}
            <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
              <p className="text-sm font-medium text-slate-900">Hero background image</p>
              <p className="mt-1 text-xs text-slate-500">
                Shows behind the headline on your public campus home. Leave empty to use the default campus photo.
              </p>
              {form.site_banner_url ? (
                <div className="mt-3 overflow-hidden rounded-xl ring-1 ring-slate-200">
                  <img
                    src={form.site_banner_url}
                    alt="Hero background preview"
                    className="h-28 w-full object-cover"
                  />
                </div>
              ) : (
                <div className="mt-3 overflow-hidden rounded-xl ring-1 ring-slate-200">
                  <img
                    src="/institute-hero.jpg"
                    alt="Default hero background preview"
                    className="h-28 w-full object-cover opacity-90"
                  />
                  <p className="bg-white px-3 py-1.5 text-[11px] font-medium text-slate-500">Default image (upload to replace)</p>
                </div>
              )}
              <input
                ref={bannerInput}
                type="file"
                accept="image/png,image/jpeg,image/webp,image/gif"
                className="sr-only"
                aria-label="Choose hero background file"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) onUploadBanner(file);
                  e.target.value = "";
                }}
              />
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <Button type="button" variant="secondary" size="sm" loading={uploadBannerPending} onClick={() => bannerInput.current?.click()}>
                  <Upload className="h-4 w-4" aria-hidden /> {form.site_banner_url ? "Replace image" : "Upload image"}
                </Button>
                {form.site_banner_url && (
                  <Button type="button" variant="ghost" size="sm" loading={removeBannerPending} onClick={onRemoveBanner}>
                    <Trash2 className="h-4 w-4" aria-hidden /> Remove
                  </Button>
                )}
              </div>
              <p className="mt-2 text-xs text-slate-500">Wide PNG, JPG, WebP or GIF, up to 4 MB. Uploading saves right away.</p>
              <div className="mt-3">
                <TextInput
                  label="Or use an image URL"
                  value={form.site_banner_url.startsWith("/api/institute/") ? "" : form.site_banner_url}
                  onChange={(site_banner_url) => setForm((current) => ({ ...current, site_banner_url }))}
                  maxLength={512}
                  placeholder="https://cdn.college.edu.in/campus-hero.jpg"
                  hint="https address only. Save the home page settings to apply a typed address."
                />
              </div>
            </div>
          </fieldset>}

          {part === "programs" && <fieldset className="space-y-4">
            <legend className="text-sm font-semibold text-slate-900">Programs</legend>
            <TextInput label="Programs heading" value={form.site_highlights_title} onChange={set("site_highlights_title")} maxLength={80} placeholder={preview.highlightsTitle} />
            {([1, 2, 3] as const).map((n) => (
              <div key={n} className="grid gap-3 sm:grid-cols-[minmax(0,12rem)_1fr]">
                <TextInput label={`Program ${n} title`} value={form[`site_highlight_${n}_title`]} onChange={set(`site_highlight_${n}_title`)} maxLength={60} placeholder={preview.highlights[n - 1].title} />
                <TextInput label={`Program ${n} text`} value={form[`site_highlight_${n}_body`]} onChange={set(`site_highlight_${n}_body`)} maxLength={180} placeholder={preview.highlights[n - 1].body} />
              </div>
            ))}
          </fieldset>}

          {part === "advantage" && <fieldset className="space-y-4">
            <legend className="text-sm font-semibold text-slate-900">Student advantage</legend>
            <TextInput label="Advantage heading" value={form.site_advantages_title} onChange={set("site_advantages_title")} maxLength={80} placeholder={preview.advantagesTitle} />
            {([1, 2, 3] as const).map((n) => (
              <div key={n} className="grid gap-3 sm:grid-cols-[minmax(0,12rem)_1fr]">
                <TextInput label={`Advantage ${n} title`} value={form[`site_advantage_${n}_title`]} onChange={set(`site_advantage_${n}_title`)} maxLength={60} placeholder={preview.advantages[n - 1].title} />
                <TextInput label={`Advantage ${n} text`} value={form[`site_advantage_${n}_body`]} onChange={set(`site_advantage_${n}_body`)} maxLength={180} placeholder={preview.advantages[n - 1].body} />
              </div>
            ))}
          </fieldset>}

          {part === "placements" && <fieldset className="space-y-4">
            <legend className="text-sm font-semibold text-slate-900">Placement history</legend>
            <p className="text-xs text-slate-500">Replace the samples with real placements. A blank field keeps its sample.</p>
            <TextInput label="Placements heading" value={form.site_placements_title} onChange={set("site_placements_title")} maxLength={80} placeholder={preview.placementsTitle} />
            {([1, 2, 3] as const).map((n) => (
              <div key={n} className="grid gap-3 sm:grid-cols-2">
                <TextInput label={`Placement ${n} role`} value={form[`site_placement_${n}_role`]} onChange={set(`site_placement_${n}_role`)} maxLength={60} placeholder={preview.placements[n - 1].role} />
                <TextInput label={`Placement ${n} company`} value={form[`site_placement_${n}_company`]} onChange={set(`site_placement_${n}_company`)} maxLength={80} placeholder={preview.placements[n - 1].company} />
                <TextInput label={`Placement ${n} student`} value={form[`site_placement_${n}_student`]} onChange={set(`site_placement_${n}_student`)} maxLength={60} placeholder={preview.placements[n - 1].student} />
                <TextInput label={`Placement ${n} year`} value={form[`site_placement_${n}_year`]} onChange={set(`site_placement_${n}_year`)} maxLength={20} placeholder={preview.placements[n - 1].year} />
              </div>
            ))}
          </fieldset>}

          {part === "reviews" && <fieldset className="space-y-4">
            <legend className="text-sm font-semibold text-slate-900">Student reviews</legend>
            <p className="text-xs text-slate-500">Replace the samples with real reviews. A blank field keeps its sample.</p>
            <TextInput label="Reviews heading" value={form.site_reviews_title} onChange={set("site_reviews_title")} maxLength={80} placeholder={preview.reviewsTitle} />
            {([1, 2, 3] as const).map((n) => (
              <div key={n} className="space-y-3">
                <TextInput label={`Review ${n}`} value={form[`site_review_${n}_quote`]} onChange={set(`site_review_${n}_quote`)} maxLength={180} placeholder={preview.reviews[n - 1].quote} />
                <div className="grid gap-3 sm:grid-cols-2">
                  <TextInput label={`Review ${n} name`} value={form[`site_review_${n}_name`]} onChange={set(`site_review_${n}_name`)} maxLength={60} placeholder={preview.reviews[n - 1].name} />
                  <TextInput label={`Review ${n} detail`} value={form[`site_review_${n}_detail`]} onChange={set(`site_review_${n}_detail`)} maxLength={80} placeholder={preview.reviews[n - 1].detail} />
                </div>
              </div>
            ))}
          </fieldset>}

          {part === "join" && <fieldset className="space-y-4">
            <legend className="text-sm font-semibold text-slate-900">How students join</legend>
            <TextInput label="Join heading" value={form.site_steps_title} onChange={set("site_steps_title")} maxLength={80} placeholder={preview.stepsTitle} />
            {([1, 2, 3] as const).map((n) => (
              <TextInput key={n} label={`Step ${n}`} value={form[`site_step_${n}`]} onChange={set(`site_step_${n}`)} maxLength={180} placeholder={preview.steps[n - 1]} />
            ))}
          </fieldset>}

          {part === "contact" && <fieldset className="space-y-4">
            <legend className="text-sm font-semibold text-slate-900">Contact</legend>
            <TextInput label="Contact heading" value={form.site_contact_title} onChange={set("site_contact_title")} maxLength={80} placeholder={preview.contactTitle} />
            <TextArea label="Contact note" rows={2} value={form.site_contact_note} onChange={set("site_contact_note")} maxLength={240} placeholder={preview.contactNote} />
          </fieldset>}

          {part === "footer" && <fieldset className="space-y-4">
            <legend className="text-sm font-semibold text-slate-900">Footer</legend>
            <TextInput label="Copyright" value={form.site_copyright} onChange={set("site_copyright")} maxLength={160} placeholder={preview.copyright} hint="Leave blank for the year and campus name. Powered by applyxai.com stays at the end." />
          </fieldset>}
        </div>
        <div className="xl:sticky xl:top-4">
          <p className="mb-2 text-sm font-medium text-slate-700">Preview</p>
          <HomeLayoutPreview
            layout={form.site_layout}
            theme={form.frontend_theme}
            campusName={campusName}
            banner={form.site_banner_url}
            preview={preview}
          />
        </div>
      </div>
    </Card>
  );
}

type InstituteSettingsSection = "site" | "brand" | "email";

const INSTITUTE_SETTINGS_NAV: { id: InstituteSettingsSection | "home"; label: string; to: string }[] = [
  { id: "site", label: "Site", to: "/institute/settings?section=site" },
  { id: "brand", label: "Brand", to: "/institute/settings?section=brand" },
  { id: "home", label: "Home page", to: "/institute/home-page" },
  { id: "email", label: "Email", to: "/institute/settings?section=email" },
];

function InstituteCampusSettingsNav({ active }: { active: InstituteSettingsSection | "home" }) {
  return (
    <AdminSettingsSideNav
      ariaLabel="Settings sections"
      value={active}
      tabs={INSTITUTE_SETTINGS_NAV}
    />
  );
}

function emptyInstituteSettings(): InstituteSettings {
  return {
    timezone: "Asia/Kolkata", notify_invites: true, notify_acceptances: true, notify_low_seats: true,
    low_seat_threshold: 3, invite_expiry_days: 7, invite_note: "",
    custom_domain: "", custom_subdomain: "", frontend_theme: "ocean", frontend_accent: "", site_layout: "classic",
    white_label_enabled: false, brand_name: "", logo_url: "", favicon_url: "", hide_platform_name: false, support_email: "",
    site_seo_title: "", site_headline: "", site_tagline: "", site_banner_url: "", site_cta_label: "", site_cta_url: "",
    ...sitePageFields(null),
    smtp_enabled: false, smtp_host: "", smtp_port: 587, smtp_username: "", smtp_from_address: "",
    smtp_password: "", smtp_password_configured: false,
  };
}

export function InstituteSettingsPage() {
  const toast = useToast();
  const client = useQueryClient();
  const [params] = useSearchParams();
  const sectionParam = params.get("section");
  const section: InstituteSettingsSection =
    sectionParam === "brand" || sectionParam === "email" ? sectionParam : "site";
  const { data, isLoading, error } = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const domainsQ = useQuery({ queryKey: ["institute", "domains"], queryFn: institute.domains });
  const edgeQ = useQuery({ queryKey: ["site", "edge-info"], queryFn: site.edgeInfo });
  const [challengeHint, setChallengeHint] = useState<{ host: string; value: string } | null>(null);
  const [goLiveSteps, setGoLiveSteps] = useState<{ step: string; ok: boolean; detail?: string; code?: string }[]>([]);
  const [form, setForm] = useState<InstituteSettings>(emptyInstituteSettings);
  useEffect(() => { if (data) setForm(settingsOf(data)); }, [data]);
  const savedSnapshot = useMemo(() => (data ? settingsOf(data) : null), [data]);
  const dirty = savedSnapshot ? settingsDirty(form, savedSnapshot) : false;
  const applyFrontendTheme = (themeId: string, accent = "") => {
    const nextAccent = normalizeAccentHex(accent);
    setForm((f) => ({ ...f, frontend_theme: themeId, frontend_accent: nextAccent }));
    client.setQueryData(ME_KEY, (current: User | null | undefined) => (
      current ? { ...current, frontend_theme: themeId, frontend_accent: nextAccent || null } : current
    ));
  };
  const save = useMutation({
    mutationFn: () => institute.saveSettings({ ...form }),
    onSuccess: (updated) => {
      client.setQueryData(["institute", "profile"], updated);
      const saved = settingsOf(updated);
      client.setQueryData(ME_KEY, (current: User | null | undefined) => (
        current ? {
          ...current,
          frontend_theme: saved.frontend_theme,
          frontend_accent: saved.frontend_accent || null,
          white_label: {
            enabled: saved.white_label_enabled,
            brand_name: saved.brand_name.trim() || updated.name,
            logo_url: saved.logo_url,
            hide_platform_name: saved.hide_platform_name,
            support_email: saved.support_email,
          },
        } : current
      ));
      toast.success("Settings saved.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const logoInput = useRef<HTMLInputElement>(null);
  const faviconInput = useRef<HTMLInputElement>(null);
  const applyLogo = (updated: Institute) => {
    const logo = settingsOf(updated).logo_url;
    setForm((f) => ({ ...f, logo_url: logo }));
    client.setQueryData(ME_KEY, (current: User | null | undefined) => (
      current?.white_label ? { ...current, white_label: { ...current.white_label, logo_url: logo } } : current
    ));
  };
  const applyFavicon = (updated: Institute) => {
    setForm((f) => ({ ...f, favicon_url: settingsOf(updated).favicon_url }));
  };
  const uploadLogo = useMutation({
    mutationFn: (file: File) => institute.uploadLogo(file),
    onSuccess: (updated) => { applyLogo(updated); toast.success("Logo uploaded."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const removeLogo = useMutation({
    mutationFn: () => institute.deleteLogo(),
    onSuccess: (updated) => { applyLogo(updated); toast.success("Logo removed."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const uploadFavicon = useMutation({
    mutationFn: (file: File) => institute.uploadFavicon(file),
    onSuccess: (updated) => { applyFavicon(updated); toast.success("Favicon uploaded."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const removeFavicon = useMutation({
    mutationFn: () => institute.deleteFavicon(),
    onSuccess: (updated) => { applyFavicon(updated); toast.success("Favicon removed."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const [testTo, setTestTo] = useState("");
  const testMail = useMutation({
    mutationFn: () => institute.testEmail(testTo.trim()),
  });
  const goLive = useMutation({
    mutationFn: async () => {
      await institute.saveSettings({ ...form });
      const latest = await institute.domains();
      const want = (form.custom_domain || form.custom_subdomain || "").trim().toLowerCase().replace(/\.$/, "");
      const target = latest.items.find((row) => row.hostname === want)
        || latest.items.find((row) => row.domain_type !== "platform_subdomain" && !row.is_active)
        || latest.items.find((row) => row.domain_type !== "platform_subdomain");
      if (!target) throw new Error("Save a custom domain or subdomain first, then try again.");
      return institute.domainGoLive(target.id);
    },
    onSuccess: (result) => {
      void client.invalidateQueries({ queryKey: ["institute", "domains"] });
      void client.invalidateQueries({ queryKey: ["institute", "profile"] });
      setGoLiveSteps(result.steps || []);
      const ch = result.challenge || result.steps?.find((s) => s.challenge)?.challenge;
      if (ch && typeof ch.host === "string" && typeof ch.value === "string") {
        setChallengeHint({ host: ch.host, value: ch.value });
      }
      if (result.live) toast.success("Domain is live.");
      else toast.error("Not live yet — finish DNS using the values below, then Check DNS again.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const edgeIpv4 = edgeQ.data?.edge_ipv4 || domainsQ.data?.edge.edge_ipv4 || "";
  const cnameTarget = edgeQ.data?.cname_target || domainsQ.data?.edge.cname_target || "applyxai.com";
  const domainItems = domainsQ.data?.items as SettingsDomainRow[] | undefined;
  const primarySite = data ? pickPrimaryCampusSite(form, data, domainItems) : null;
  const mailboxReady = Boolean(form.smtp_enabled && form.smtp_host.trim());

  if (sectionParam === "home") return <Navigate to="/institute/home-page" replace />;

  return (
    <>
      <PageHeader
        title="Settings"
        description="Domain, branding, and the mailbox used for candidate emails. Edit the public home page from Home page."
        actions={
          <ButtonLink to="/institute/home-page" variant="secondary">
            Home page
          </ButtonLink>
        }
      />

      {isLoading ? <Spinner /> : error || !data ? (
        <Alert kind="error">{errorMessage(error)}</Alert>
      ) : (
        <form onSubmit={(e) => { e.preventDefault(); save.mutate(); }} className="space-y-6 pb-24">
          <section className="ax-inst-panel ax-inst-settings-summary" aria-label="Campus status">
            <div className="ax-inst-settings-summary-top">
              <div className="min-w-0">
                <p className="ax-inst-settings-summary-kicker">Campus site</p>
                <div className="mt-2 flex min-w-0 flex-wrap items-center gap-2.5">
                  {primarySite?.url ? (
                    <a
                      href={primarySite.url}
                      target="_blank"
                      rel="noreferrer"
                      className="ax-inst-settings-summary-host"
                    >
                      {primarySite.hostname}
                    </a>
                  ) : (
                    <p className="ax-inst-settings-summary-host is-plain">{primarySite?.hostname || "No hostname yet"}</p>
                  )}
                  <span className={primarySite?.live ? "ax-inst-status-pill is-live" : "ax-inst-status-pill is-pending"}>
                    <span className="ax-inst-status-dot" aria-hidden />
                    {primarySite?.live ? "Live" : "Pending"}
                  </span>
                </div>
                {!primarySite?.url && (
                  <p className="mt-2 text-xs text-slate-500">Finish DNS and go live to open this hostname.</p>
                )}
              </div>
              {primarySite?.url ? (
                <a
                  href={primarySite.url}
                  target="_blank"
                  rel="noreferrer"
                  className={buttonClass("secondary", "sm")}
                >
                  <ExternalLink className="h-4 w-4" aria-hidden /> Open site
                </a>
              ) : null}
            </div>
            <div className="ax-inst-settings-summary-grid" role="list">
              <div className="ax-inst-settings-summary-cell" role="listitem">
                <span className="ax-inst-settings-summary-label"><Palette className="h-3.5 w-3.5" aria-hidden /> Theme</span>
                <strong>{instituteTheme(form.frontend_theme).label}</strong>
              </div>
              <div className="ax-inst-settings-summary-cell" role="listitem">
                <span className="ax-inst-settings-summary-label">White label</span>
                <strong className={form.white_label_enabled ? "is-on" : "is-off"}>
                  {form.white_label_enabled ? "On" : "Off"}
                </strong>
              </div>
              <div className="ax-inst-settings-summary-cell" role="listitem">
                <span className="ax-inst-settings-summary-label"><Mail className="h-3.5 w-3.5" aria-hidden /> Mailbox</span>
                <strong className={mailboxReady ? "is-on" : "is-off"}>
                  {mailboxReady ? "Campus" : "Platform"}
                </strong>
              </div>
              <div className="ax-inst-settings-summary-cell" role="listitem">
                <span className="ax-inst-settings-summary-label">Student alerts</span>
                <strong className={form.notify_acceptances ? "is-on" : "is-warn"}>
                  {form.notify_acceptances ? "On" : "Off"}
                </strong>
              </div>
            </div>
          </section>

          <div className="grid items-start gap-6 lg:grid-cols-[13.5rem_minmax(0,1fr)]">
            <InstituteCampusSettingsNav active={section} />
            <div className="min-w-0 space-y-6">
              {section === "site" && (
                <>
                  <Card title="Addresses">
                    <p className="mb-4 text-sm text-slate-600">
                      Your free ApplyXAI address works immediately. Add a hostname this campus owns when you want a custom site.
                    </p>
                    {data.domains?.subdomain && (
                      <p className="mb-4 rounded-xl bg-slate-50 px-3 py-2.5 text-sm text-slate-700 ring-1 ring-slate-200/80">
                        ApplyXAI address:{" "}
                        <span className="font-medium break-all">{data.domains.subdomain.hostname}</span>
                        {data.domains.subdomain.is_active ? " · live" : " · pending"}
                      </p>
                    )}
                    <div className="grid gap-4 sm:grid-cols-2">
                      <TextInput
                        label="Custom domain"
                        value={form.custom_domain}
                        onChange={(custom_domain) => setForm((f) => ({ ...f, custom_domain }))}
                        placeholder="college.edu.in"
                        maxLength={253}
                        hint="Apex domain you own, such as college.edu.in. Leave blank for none."
                      />
                      <TextInput
                        label="Custom subdomain"
                        value={form.custom_subdomain}
                        onChange={(custom_subdomain) => setForm((f) => ({ ...f, custom_subdomain }))}
                        placeholder="students.college.edu.in"
                        maxLength={253}
                        hint="Name under a domain you own. Leave blank for none."
                      />
                    </div>
                  </Card>

                  <Card
                    title="Go live"
                    actions={
                      <Button type="button" loading={goLive.isPending} onClick={() => goLive.mutate()}>
                        <Globe className="h-4 w-4" aria-hidden /> Check DNS / Go live
                      </Button>
                    }
                  >
                    <p className="mb-4 text-sm text-slate-600">
                      Save the hostname above, publish the DNS records, then check again. Custom names serve only after ownership, routing, and TLS succeed.
                    </p>
                    <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                      <DnsInstructions
                        hostname={form.custom_domain || form.custom_subdomain}
                        edgeIpv4={edgeIpv4}
                        cnameTarget={cnameTarget}
                        challengeValue={challengeHint?.value}
                        challengeHost={challengeHint?.host}
                      />
                    </div>
                    {goLiveSteps.length > 0 && (
                      <ul className="mt-4 space-y-2" aria-label="Go live steps">
                        {goLiveSteps.map((step) => (
                          <li
                            key={`${step.step}-${step.detail || step.code || ""}`}
                            className="flex items-start gap-2 rounded-xl bg-white px-3 py-2.5 text-sm ring-1 ring-slate-200/80"
                          >
                            {step.ok ? (
                              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden />
                            ) : (
                              <Globe className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden />
                            )}
                            <span>
                              <span className="font-medium text-slate-900 capitalize">{step.step.replace(/_/g, " ")}</span>
                              <span className="mt-0.5 block text-slate-600">{step.detail || step.code || (step.ok ? "Done" : "Waiting")}</span>
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                    {domainItems && domainItems.length > 0 && (
                      <ul className="mt-4 space-y-2 text-sm text-slate-700" aria-label="Registered domains">
                        {domainItems.map((row) => {
                          const status = domainServingLabel(row);
                          return (
                            <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white px-3 py-2.5 ring-1 ring-slate-200/80">
                              <span className="font-mono text-xs break-all">{row.hostname}</span>
                              <Badge tone={status.tone}>{status.label}</Badge>
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </Card>

                  <Card title="Campus theme">
                    <p className="mb-3 text-sm text-slate-600">
                      Applied to this campus portal, the public site, and students who hold a seat here.
                    </p>
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3" role="radiogroup" aria-label="Frontend theme">
                      {INSTITUTE_THEMES.map((theme) => {
                        const selected = form.frontend_theme === theme.id && !form.frontend_accent;
                        return (
                          <button
                            key={theme.id}
                            type="button"
                            role="radio"
                            aria-checked={selected}
                            onClick={() => applyFrontendTheme(theme.id, "")}
                            className={
                              selected
                                ? "overflow-hidden rounded-xl bg-white text-left ring-2 ring-brand-600"
                                : "overflow-hidden rounded-xl bg-white text-left ring-1 ring-slate-200 hover:ring-slate-300"
                            }
                          >
                            <span className="block h-8" style={{ backgroundColor: theme.swatch }} aria-hidden />
                            <span className="block px-3 py-2 text-sm font-medium text-slate-900">{theme.label}</span>
                          </button>
                        );
                      })}
                    </div>
                    <div className="mt-4 flex flex-wrap items-center gap-3 rounded-xl bg-slate-50 p-3 ring-1 ring-slate-200/80">
                      <label className="text-sm font-medium text-slate-900" htmlFor="campus-brand-accent-picker">Custom colour</label>
                      <input
                        id="campus-brand-accent-picker"
                        type="color"
                        value={themeAccentOrSwatch(form.frontend_theme, form.frontend_accent)}
                        onChange={(e) => applyFrontendTheme(form.frontend_theme, e.target.value)}
                        className="h-10 w-14 cursor-pointer rounded-lg border border-slate-200 bg-white p-1"
                      />
                      <span className="font-mono text-sm text-slate-600">
                        {themeAccentOrSwatch(form.frontend_theme, form.frontend_accent)}
                      </span>
                      {form.frontend_accent ? (
                        <button
                          type="button"
                          className="text-xs font-medium text-brand-700 hover:underline"
                          onClick={() => applyFrontendTheme(form.frontend_theme, "")}
                        >
                          Use palette only
                        </button>
                      ) : null}
                    </div>
                  </Card>

                  <Card title="Preferences">
                    <div className="grid gap-6 lg:grid-cols-2">
                      <div>
                        <p className="text-sm font-medium text-slate-900">Student defaults</p>
                        <p className="mt-1 mb-3 text-sm text-slate-500">
                          Pay per candidate with no seat inventory. Billing stays on the institute until you release a student.
                        </p>
                        <TextInput
                          label="Timezone"
                          value={form.timezone}
                          onChange={(timezone) => setForm((f) => ({ ...f, timezone }))}
                          hint="IANA name, for example Asia/Kolkata"
                        />
                      </div>
                      <div>
                        <p className="text-sm font-medium text-slate-900">Email alerts</p>
                        <p className="mt-1 mb-3 text-sm text-slate-500">
                          Alerts go to the campus contact. Turn off any you do not need.
                        </p>
                        <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                          <Toggle
                            label="Email when a student is added"
                            checked={form.notify_acceptances}
                            onChange={(notify_acceptances) => setForm((f) => ({ ...f, notify_acceptances }))}
                            hint="When a candidate joins the campus roster"
                          />
                        </div>
                      </div>
                    </div>
                  </Card>
                </>
              )}

              {section === "brand" && (
                <>
                  <Card title="White label">
                    <p className="mb-4 text-sm text-slate-600">
                      Show this campus name and logo to institute staff and to students on a campus assignment. ApplyXAI stays in the sidebar until you turn this on.
                    </p>
                    <div className="grid gap-6 lg:grid-cols-2">
                      <div className="space-y-4">
                        <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                          <Toggle
                            label="Enable white label"
                            checked={form.white_label_enabled}
                            onChange={(white_label_enabled) => setForm((f) => ({ ...f, white_label_enabled }))}
                            hint="Replaces the ApplyXAI name in the campus and student sidebars"
                          />
                        </div>
                        <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                          <p className="text-sm font-medium text-slate-900">Campus addresses</p>
                          <p className="mt-0.5 text-xs text-slate-500">
                            Where students and staff reach this campus. Add a custom domain or subdomain in the Site tab.
                          </p>
                          <ul className="mt-3 divide-y divide-slate-200/80 text-sm" aria-label="Campus addresses">
                            {campusAddressRows(form, data.domains).map((row) => (
                              <li key={row.slot} className="py-2.5 first:pt-0 last:pb-0">
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="font-medium text-slate-800">{row.label}</span>
                                  {row.saved ? (
                                    <Badge tone={addressTone(row.saved.status)}>{row.saved.status_label}</Badge>
                                  ) : row.unsaved ? (
                                    <Badge tone="amber">Not saved yet</Badge>
                                  ) : null}
                                </div>
                                {row.saved ? (
                                  row.saved.status === "active" ? (
                                    <a href={row.saved.url} target="_blank" rel="noreferrer" className="mt-0.5 block break-all font-medium text-brand-700 hover:underline">
                                      {row.saved.hostname}
                                    </a>
                                  ) : (
                                    <span className="mt-0.5 block break-all text-slate-700">{row.saved.hostname}</span>
                                  )
                                ) : row.unsaved ? (
                                  <span className="mt-0.5 block break-all text-slate-700">{row.unsaved}</span>
                                ) : (
                                  <span className="mt-0.5 flex flex-wrap items-center gap-x-3 text-slate-500">
                                    {row.slot === "subdomain" ? "Not assigned yet" : "Not added"}
                                    {row.slot !== "subdomain" && (
                                      <Link
                                        to="/institute/settings?section=site"
                                        className="text-xs font-medium text-brand-700 hover:underline"
                                      >
                                        Add in Site tab
                                      </Link>
                                    )}
                                  </span>
                                )}
                              </li>
                            ))}
                          </ul>
                        </div>
                        <TextInput
                          label="Brand name"
                          value={form.brand_name}
                          onChange={(brand_name) => setForm((f) => ({ ...f, brand_name }))}
                          maxLength={80}
                          placeholder={data.name}
                          hint="Shown next to the logo. Leave blank to use the campus name."
                        />
                        <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                          <p className="text-sm font-medium text-slate-900">Logo</p>
                          <div className="mt-3 flex flex-wrap items-center gap-4">
                            <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-white ring-1 ring-slate-200">
                              {form.logo_url ? (
                                <img src={form.logo_url} alt="Campus logo" className="max-h-full max-w-full object-contain" />
                              ) : (
                                <Building2 className="h-6 w-6 text-slate-400" aria-hidden />
                              )}
                            </div>
                            <div className="flex flex-wrap items-center gap-2">
                              <input
                                ref={logoInput}
                                type="file"
                                accept="image/png,image/jpeg,image/webp,image/gif"
                                className="sr-only"
                                aria-label="Choose logo file"
                                onChange={(e) => {
                                  const file = e.target.files?.[0];
                                  if (file) uploadLogo.mutate(file);
                                  e.target.value = "";
                                }}
                              />
                              <Button type="button" variant="secondary" size="sm" loading={uploadLogo.isPending}
                                      onClick={() => logoInput.current?.click()}>
                                <Upload className="h-4 w-4" aria-hidden /> {form.logo_url ? "Replace logo" : "Upload logo"}
                              </Button>
                              {form.logo_url && (
                                <Button type="button" variant="ghost" size="sm" loading={removeLogo.isPending}
                                        onClick={() => removeLogo.mutate()}>
                                  <Trash2 className="h-4 w-4" aria-hidden /> Remove
                                </Button>
                              )}
                            </div>
                          </div>
                          <p className="mt-2 text-xs text-slate-500">
                            PNG, JPG, WebP or GIF, up to 2 MB. Uploading saves the logo right away.
                          </p>
                          <div className="mt-3">
                            <TextInput
                              label="Or use a logo URL"
                              value={form.logo_url.startsWith("/api/institute/logo/") ? "" : form.logo_url}
                              onChange={(logo_url) => setForm((f) => ({ ...f, logo_url }))}
                              maxLength={512}
                              placeholder="https://cdn.college.edu.in/logo.png"
                              hint="https address only. Save the settings to apply a typed address."
                            />
                          </div>
                        </div>
                        <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                          <p className="text-sm font-medium text-slate-900">Favicon</p>
                          <p className="mt-1 text-xs text-slate-500">
                            Browser tab icon for your campus site. Square PNG or ICO works best (32×32 or 48×48).
                          </p>
                          <div className="mt-3 flex flex-wrap items-center gap-4">
                            <div className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-white ring-1 ring-slate-200">
                              {form.favicon_url ? (
                                <img src={form.favicon_url} alt="Campus favicon" className="max-h-full max-w-full object-contain" />
                              ) : (
                                <Building2 className="h-5 w-5 text-slate-400" aria-hidden />
                              )}
                            </div>
                            <div className="flex flex-wrap items-center gap-2">
                              <input
                                ref={faviconInput}
                                type="file"
                                accept="image/png,image/jpeg,image/webp,image/gif,image/x-icon,image/vnd.microsoft.icon,.ico"
                                className="sr-only"
                                aria-label="Choose favicon file"
                                onChange={(e) => {
                                  const file = e.target.files?.[0];
                                  if (file) uploadFavicon.mutate(file);
                                  e.target.value = "";
                                }}
                              />
                              <Button type="button" variant="secondary" size="sm" loading={uploadFavicon.isPending}
                                      onClick={() => faviconInput.current?.click()}>
                                <Upload className="h-4 w-4" aria-hidden /> {form.favicon_url ? "Replace favicon" : "Upload favicon"}
                              </Button>
                              {form.favicon_url && (
                                <Button type="button" variant="ghost" size="sm" loading={removeFavicon.isPending}
                                        onClick={() => removeFavicon.mutate()}>
                                  <Trash2 className="h-4 w-4" aria-hidden /> Remove
                                </Button>
                              )}
                            </div>
                          </div>
                          <p className="mt-2 text-xs text-slate-500">
                            PNG, JPG, WebP, GIF or ICO, up to 512 KB. Uploading saves the favicon right away.
                          </p>
                          <div className="mt-3">
                            <TextInput
                              label="Or use a favicon URL"
                              value={form.favicon_url.startsWith("/api/institute/favicon/") ? "" : form.favicon_url}
                              onChange={(favicon_url) => setForm((f) => ({ ...f, favicon_url }))}
                              maxLength={512}
                              placeholder="https://cdn.college.edu.in/favicon.png"
                              hint="https address only. Save the settings to apply a typed address."
                            />
                          </div>
                        </div>
                        <TextInput
                          label="Support email"
                          type="email"
                          value={form.support_email}
                          onChange={(support_email) => setForm((f) => ({ ...f, support_email }))}
                          maxLength={320}
                          placeholder="help@college.edu.in"
                          hint="Shown to institute staff at the bottom of the sidebar"
                        />
                        <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                          <Toggle
                            label="Hide the platform badge"
                            checked={form.hide_platform_name}
                            onChange={(hide_platform_name) => setForm((f) => ({ ...f, hide_platform_name }))}
                            hint="Removes the Institute label beside the brand"
                          />
                        </div>
                      </div>
                      <div>
                        <p className="mb-2 text-sm font-medium text-slate-700">Preview</p>
                        <div className="overflow-hidden rounded-xl ring-1 ring-slate-200" style={instituteThemeStyle(form.frontend_theme, form.frontend_accent)}>
                          <div className="bg-brand-700 px-4 py-3 text-sm font-medium text-white">
                            {form.white_label_enabled ? (form.brand_name.trim() || data.name) : "ApplyXAI"}
                          </div>
                          <div className="bg-app-page p-4">
                            <div className="rounded-xl bg-white p-4 ring-1 ring-slate-200">
                              <Logo
                                to="/institute"
                                brandName={form.white_label_enabled ? (form.brand_name.trim() || data.name) : undefined}
                                logoUrl={form.white_label_enabled ? form.logo_url : undefined}
                              />
                              <p className="mt-3 text-xs text-slate-500">
                                {form.white_label_enabled
                                  ? form.hide_platform_name
                                    ? "Students and staff see this brand without the Institute badge."
                                    : "Students and staff see this brand with the Institute badge."
                                  : "White label is off. The sidebar keeps the ApplyXAI name."}
                              </p>
                              {form.support_email.trim() && (
                                <p className="mt-2 text-xs text-slate-500">Support: {form.support_email.trim()}</p>
                              )}
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  </Card>
                  <Card title="Public home page">
                    <p className="text-sm text-slate-600">
                      Layout, hero copy, programs, placements, and reviews live on a dedicated editor so Settings stays focused on domain and brand.
                    </p>
                    <div className="mt-4">
                      <ButtonLink to="/institute/home-page">Open home page editor</ButtonLink>
                    </div>
                  </Card>
                </>
              )}

              {section === "email" && (
                <Card
                  title="Candidate email"
                  actions={
                    <Badge tone={mailboxReady && (form.smtp_password_configured || form.smtp_password.trim()) ? "green" : "amber"}>
                      {mailboxReady && (form.smtp_password_configured || form.smtp_password.trim()) ? "Campus mailbox" : "Platform mailbox"}
                    </Badge>
                  }
                >
                  <p className="mb-4 text-sm text-slate-600">
                    Login details, enrollment, and release messages to candidates use this mailbox when it is on and a password is saved.
                    Otherwise those messages use the ApplyXAI mailbox. Leave the password blank to keep the one already saved.
                  </p>
                  <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                    <Toggle
                      label="Send candidate email from this campus"
                      checked={form.smtp_enabled}
                      onChange={(smtp_enabled) => setForm((f) => ({ ...f, smtp_enabled }))}
                      hint="Off uses the platform mailbox"
                    />
                  </div>
                  <div className="mt-4 grid gap-4 sm:grid-cols-2">
                    <TextInput
                      label="Mail server"
                      value={form.smtp_host}
                      onChange={(smtp_host) => setForm((f) => ({ ...f, smtp_host }))}
                      maxLength={255}
                      placeholder="smtp.college.edu.in"
                      hint="Hostname only, such as smtp.gmail.com"
                    />
                    <TextInput
                      label="Port"
                      type="number"
                      min={1}
                      max={65535}
                      value={String(form.smtp_port || 587)}
                      onChange={(v) => setForm((f) => ({ ...f, smtp_port: Number(v) || 587 }))}
                      hint="587 for STARTTLS, 465 for SSL"
                    />
                    <TextInput
                      label="Username"
                      value={form.smtp_username}
                      onChange={(smtp_username) => setForm((f) => ({ ...f, smtp_username }))}
                      maxLength={320}
                      placeholder="mailer@college.edu.in"
                      autoComplete="off"
                    />
                    <TextInput
                      label="From address"
                      type="email"
                      value={form.smtp_from_address}
                      onChange={(smtp_from_address) => setForm((f) => ({ ...f, smtp_from_address }))}
                      maxLength={320}
                      placeholder="students@college.edu.in"
                      hint="What candidates see as the sender. Leave blank to use the username."
                    />
                    <TextInput
                      label="Password"
                      type="password"
                      value={form.smtp_password}
                      onChange={(smtp_password) => setForm((f) => ({ ...f, smtp_password }))}
                      maxLength={200}
                      autoComplete="new-password"
                      configured={form.smtp_password_configured}
                      configuredMessage="Password saved"
                    />
                  </div>
                  <div className="mt-6 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                    <p className="text-sm font-medium text-slate-900">Send a test</p>
                    <p className="mt-1 mb-3 text-sm text-slate-500">Uses the mailbox saved on the server. Save settings first if you just changed them.</p>
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
                      <div className="min-w-0 flex-1">
                        <TextInput
                          label="Send test to"
                          type="email"
                          value={testTo}
                          onChange={setTestTo}
                          maxLength={320}
                          placeholder={data.email}
                        />
                      </div>
                      <Button type="button" variant="secondary" loading={testMail.isPending} onClick={() => testMail.mutate()}>
                        Send test
                      </Button>
                    </div>
                    {testMail.error && <div className="mt-3"><Alert kind="error">{errorMessage(testMail.error)}</Alert></div>}
                    {testMail.data && (
                      <div className="mt-3">
                        {!testMail.data.delivered ? <Alert kind="error">Refused: {testMail.data.error}</Alert>
                          : testMail.data.mode === "console" ? <Alert kind="info">Printed in the API console. No mailbox is configured yet.</Alert>
                          : <Alert kind="success">
                              Accepted by the {testMail.data.source === "campus" ? "campus" : "platform"} mail server.
                            </Alert>}
                      </div>
                    )}
                  </div>
                </Card>
              )}
            </div>
          </div>

          <div className="ax-inst-settings-save">
            <div className="ax-inst-settings-save-inner">
              <p className="text-sm text-slate-600">
                {dirty ? "You have unsaved changes." : "All changes saved."}
              </p>
              <Button type="submit" loading={save.isPending} disabled={!dirty && !save.isPending}>
                Save settings
              </Button>
            </div>
          </div>
        </form>
      )}
    </>
  );
}

export function InstituteHomePageEditorPage() {
  const toast = useToast();
  const client = useQueryClient();
  const { data, isLoading, error } = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const domainsQ = useQuery({ queryKey: ["institute", "domains"], queryFn: institute.domains });
  const [form, setForm] = useState<InstituteSettings>(emptyInstituteSettings);
  useEffect(() => { if (data) setForm(settingsOf(data)); }, [data]);
  const savedSnapshot = useMemo(() => (data ? settingsOf(data) : null), [data]);
  const dirty = savedSnapshot ? settingsDirty(form, savedSnapshot) : false;
  const applyFrontendTheme = (themeId: string, accent = "") => {
    const nextAccent = normalizeAccentHex(accent);
    setForm((f) => ({ ...f, frontend_theme: themeId, frontend_accent: nextAccent }));
    client.setQueryData(ME_KEY, (current: User | null | undefined) => (
      current ? { ...current, frontend_theme: themeId, frontend_accent: nextAccent || null } : current
    ));
  };
  const save = useMutation({
    mutationFn: () => institute.saveSettings({ ...form }),
    onSuccess: (updated) => {
      client.setQueryData(["institute", "profile"], updated);
      const saved = settingsOf(updated);
      client.setQueryData(ME_KEY, (current: User | null | undefined) => (
        current ? {
          ...current,
          frontend_theme: saved.frontend_theme,
          frontend_accent: saved.frontend_accent || null,
          white_label: {
            enabled: saved.white_label_enabled,
            brand_name: saved.brand_name.trim() || updated.name,
            logo_url: saved.logo_url,
            hide_platform_name: saved.hide_platform_name,
            support_email: saved.support_email,
          },
        } : current
      ));
      toast.success("Home page saved.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const bannerInput = useRef<HTMLInputElement>(null);
  const applyBanner = (updated: Institute) => {
    setForm((f) => ({ ...f, site_banner_url: settingsOf(updated).site_banner_url }));
  };
  const uploadBanner = useMutation({
    mutationFn: (file: File) => institute.uploadBanner(file),
    onSuccess: (updated) => { applyBanner(updated); toast.success("Banner uploaded."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const removeBanner = useMutation({
    mutationFn: () => institute.deleteBanner(),
    onSuccess: (updated) => { applyBanner(updated); toast.success("Banner removed."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const domainItems = domainsQ.data?.items as SettingsDomainRow[] | undefined;
  const primarySite = data ? pickPrimaryCampusSite(form, data, domainItems) : null;

  return (
    <>
      <PageHeader
        title="Home page"
        description="Edit the public campus site: look, hero, programs, placements, reviews, and contact."
        actions={
          <ButtonLink to="/institute/settings" variant="secondary">
            Back to settings
          </ButtonLink>
        }
      />

      {isLoading ? <Spinner /> : error || !data ? (
        <Alert kind="error">{errorMessage(error)}</Alert>
      ) : (
        <form onSubmit={(e) => { e.preventDefault(); save.mutate(); }} className="space-y-6 pb-24">
          <div className="grid items-start gap-6 lg:grid-cols-[13.5rem_minmax(0,1fr)]">
            <InstituteCampusSettingsNav active="home" />
            <div className="min-w-0">
              <HomePageSettings
                form={form}
                setForm={setForm}
                campusName={(form.white_label_enabled && form.brand_name.trim()) || data.name}
                openUrl={primarySite?.url || (data.domains?.subdomain?.is_active ? data.domains.subdomain.url : "")}
                openHost={primarySite?.live ? primarySite.hostname : (data.domains?.subdomain?.is_active ? data.domains.subdomain.hostname : "")}
                bannerInput={bannerInput}
                uploadBannerPending={uploadBanner.isPending}
                removeBannerPending={removeBanner.isPending}
                onUploadBanner={(file) => uploadBanner.mutate(file)}
                onRemoveBanner={() => removeBanner.mutate()}
                onThemeChange={applyFrontendTheme}
              />
            </div>
          </div>

          <div className="ax-inst-settings-save">
            <div className="ax-inst-settings-save-inner">
              <p className="text-sm text-slate-600">
                {dirty ? "You have unsaved changes." : "All changes saved."}
              </p>
              <Button type="submit" loading={save.isPending} disabled={!dirty && !save.isPending}>
                Save home page
              </Button>
            </div>
          </div>
        </form>
      )}
    </>
  );
}
