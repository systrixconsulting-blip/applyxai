import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  BookOpen,
  Briefcase,
  Building2,
  CalendarCheck,
  CheckCircle2,
  ClipboardCheck,
  CreditCard,
  ExternalLink,
  Eye,
  FileText,
  Globe,
  GraduationCap,
  Inbox,
  Mail,
  MapPin,
  Megaphone,
  Palette,
  Package,
  PauseCircle,
  Pencil,
  Phone,
  Play,
  Plus,
  Search,
  Send,
  Share2,
  Sparkles,
  Trash2,
  TrendingUp,
  Trophy,
  Upload,
  UserPlus,
  Users,
  UserRoundMinus,
  Video,
  Wallet,
  Bot,
  Award,
  MessageCircle,
} from "lucide-react";
import {
  CAMPUS_DASH_CARDS,
  TIER_LABEL,
  TIER_NEW_FEATURES,
  formatPackageStat,
} from "../../lib/campusPlanIncludes";
import { useEffect, useMemo, useRef, useState, type FormEvent, type ReactNode, type RefObject } from "react";
import { Link, Navigate, Outlet, useLocation, useSearchParams } from "react-router-dom";
import { ME_KEY, useSession } from "../../auth/session";
import { useDebounced } from "../../lib/useDebounced";
import { isCampusZoneHost } from "../../lib/useCampusSite";
import { Logo } from "../../components/Logo";
import {
  campusPageCopy,
  CAMPUS_MENU_TARGET_OPTIONS,
  defaultSectionHomeCounts,
  defaultSectionLayouts,
  defaultSectionsEnabled,
  defaultSiteMenu,
  emptyAboutHighlight,
  emptyAboutStat,
  emptyFeature,
  emptyHowStep,
  emptyInterviewHighlight,
  emptyMenuChild,
  emptyMenuGroup,
  emptyMenuLink,
  emptyPlacement,
  emptyReview,
  FEATURE_ICON_OPTIONS,
  normalizeAboutHighlights,
  normalizeAboutStats,
  normalizeFeaturesList,
  normalizeHowStepsList,
  normalizeInterviewHighlightsList,
  normalizeInterviewPoints,
  normalizePlacementsList,
  normalizeReviewsList,
  normalizeSiteMenu,
  normalizeSiteSocialLinks,
  SECTION_HOME_COUNT_DEFAULTS,
  SITE_SOCIAL_KEYS,
  SITE_SOCIAL_LABELS,
  sitePageFields,
  type CampusAboutHighlight,
  type CampusAboutStat,
  type CampusFeature,
  type CampusHowStep,
  type CampusInterviewHighlight,
  type CampusMenuChild,
  type CampusMenuItem,
  type CampusMenuTarget,
  type CampusPlacement,
  type CampusReview,
} from "../../lib/campusPage";
import {
  INSTITUTE_THEMES,
  instituteTheme,
  instituteThemeStyle,
  normalizeAccentHex,
  resolveFrontendAccent,
  themeAccentOrSwatch,
  themePreviewStops,
} from "../../lib/instituteThemes";
import { SITE_LAYOUTS, sectionLayoutsFor, siteLayout } from "../../lib/siteLayouts";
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
  Card,
  cx,
  EmptyState,
  InstSettingsPanel,
  PageHeader,
  Spinner,
  StatCard,
  UserAvatar,
} from "../../components/ui";
import { Pagination } from "../../components/Pagination";
import { formatDate, formatMoney } from "../../lib/format";
import { studentFeeQuote, studentFeeRows, studentPackagesToPriceMap } from "../../lib/studentFees";
import { errorMessage } from "../../services/api";
import { auth, institute, site } from "../../services/endpoints";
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
import {
  CampusAiSiteSettingsPanel,
  CampusCertificateSettingsPanel,
  CampusOpenAiSettingsPanel,
  CampusPaymentsSettingsPanel,
  CampusSocialSettingsPanel,
  CampusWhatsappSettingsPanel,
  CampusZoomSettingsPanel,
} from "./CampusSettingsPanels";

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
    const a = form[key];
    const b = saved[key];
    if (a && b && typeof a === "object" && typeof b === "object") {
      return JSON.stringify(a) !== JSON.stringify(b);
    }
    return String(a ?? "") !== String(b ?? "");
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
    frontend_accent: resolveFrontendAccent(
      typeof s.frontend_theme === "string" ? s.frontend_theme : undefined,
      typeof s.frontend_accent === "string" ? s.frontend_accent : "",
    ),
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
    site_gallery_item_ids: Array.isArray(s.site_gallery_item_ids) ? s.site_gallery_item_ids.map(String) : [],
    site_placements: normalizePlacementsList(s.site_placements, s as Partial<Record<string, string>>),
    site_reviews: normalizeReviewsList(s.site_reviews, s as Partial<Record<string, string>>),
    site_features: normalizeFeaturesList(s.site_features, s as Partial<Record<string, string>>),
    site_how_steps: normalizeHowStepsList(s.site_how_steps, s as Partial<Record<string, string>>),
    site_interview_mock_points: normalizeInterviewPoints(s.site_interview_mock_points),
    site_interview_live_points: normalizeInterviewPoints(s.site_interview_live_points),
    site_interview_highlights: normalizeInterviewHighlightsList(
      s.site_interview_highlights,
      s as Partial<Record<string, string>>,
    ),
    site_about_highlights: normalizeAboutHighlights(s.site_about_highlights),
    site_about_stats: normalizeAboutStats(s.site_about_stats),
    site_topbar_enabled: s.site_topbar_enabled !== false,
    site_topbar_show_phone: s.site_topbar_show_phone !== false,
    site_topbar_show_email: s.site_topbar_show_email !== false,
    site_topbar_show_hours: s.site_topbar_show_hours !== false,
    site_topbar_show_social: s.site_topbar_show_social !== false,
    site_social_links: normalizeSiteSocialLinks(s.site_social_links),
    site_menu: normalizeSiteMenu(s.site_menu),
    site_sections_enabled: {
      ...Object.fromEntries([
        "hero", "courses", "advantage", "placements", "reviews", "join", "contact", "footer",
        "gallery", "features", "how", "interview",
      ].map((k) => [k, true])),
      ...(typeof s.site_sections_enabled === "object" && s.site_sections_enabled ? s.site_sections_enabled as Record<string, boolean> : {}),
    },
    site_section_layouts: {
      ...Object.fromEntries([
        "hero", "courses", "advantage", "placements", "reviews", "join", "contact", "footer",
        "gallery", "features", "how", "interview",
      ].map((k) => [k, "classic"])),
      ...(typeof s.site_section_layouts === "object" && s.site_section_layouts ? s.site_section_layouts as Record<string, string> : {}),
    },
    site_section_home_counts: {
      ...defaultSectionHomeCounts(),
      ...(typeof s.site_section_home_counts === "object" && s.site_section_home_counts
        ? s.site_section_home_counts as Record<string, number>
        : {}),
    },
    social_apps: (typeof s.social_apps === "object" && s.social_apps ? s.social_apps : {}) as InstituteSettings["social_apps"],
    social_sandbox: Boolean(s.social_sandbox),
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
            {result.recorded_placements.map((row, index) => {
              const designation = String((row as { designation?: string; role?: string }).designation || (row as { role?: string }).role || "");
              const company = String(row.company || "");
              const name = String((row as { name?: string; student?: string }).name || (row as { student?: string }).student || "");
              const packageAmt = String((row as { package?: string; year?: string }).package || (row as { year?: string }).year || "");
              const location = String((row as { location?: string }).location || "");
              return (
                <li key={`${company}-${name}-${index}`} className="bg-white px-3.5 py-2.5 text-sm">
                  <p className="font-medium text-slate-900">{designation || "Designation"}{company ? ` · ${company}` : ""}</p>
                  <p className="text-xs text-slate-500">{[name, location, packageAmt].filter(Boolean).join(" · ") || "Campus placement record"}</p>
                </li>
              );
            })}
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

  const packagePulse = data.package;
  const tier = String(packagePulse?.tier || user?.institute_tier || "free");
  const tierLabel = TIER_LABEL[tier] || tier;
  const modules = packagePulse?.modules || user?.institute_modules || {};
  const packageStats = packagePulse?.stats || {};
  const packageUsage = packagePulse?.usage || [];
  const isPremium = Boolean(packagePulse?.premium ?? (user?.institute_tier_rank || 0) >= 1);
  const tierFeatures = TIER_NEW_FEATURES[tier] || TIER_NEW_FEATURES.free;
  const moduleCards = CAMPUS_DASH_CARDS.filter((card) => modules[card.module]);
  const learningCards = moduleCards.filter((c) => c.tier === "learning");
  const growthCards = moduleCards.filter((c) => c.tier === "growth");
  const commerceCards = moduleCards.filter((c) => c.tier === "commerce");

  const dashIcon: Record<string, typeof BookOpen> = {
    courses: BookOpen,
    trainers: GraduationCap,
    live_classes: Play,
    assessments: ClipboardCheck,
    certificates: FileText,
    blog: FileText,
    social: Share2,
    enquiry_crm: Inbox,
    events: Megaphone,
    fee_plans: CreditCard,
    locations: MapPin,
    parent_portal: Users,
  };

  const shortcuts = [
    { to: "/institute/students", icon: Users, title: "Students" },
    { to: "/institute/applications", icon: Send, title: "Applications" },
    { to: "/institute/interviews", icon: CalendarCheck, title: "Interviews" },
    { to: "/institute/offers", icon: Trophy, title: "Offers" },
    { to: "/institute/placements", icon: Briefcase, title: "Placements" },
    ...moduleCards.slice(0, 6).map((card) => ({
      to: card.to,
      icon: dashIcon[card.module] || Package,
      title: card.title,
    })),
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
  // Live campus counts only — no seeded inflation.
  const candidatesShown = placement.candidates;
  const applicationsShown = placement.applications;
  const interviewsShown = placement.interviews;
  const offersShown = placement.job_offers;
  const placementTiles = [
    { key: "companies", label: "Companies", value: placement.companies, hint: "Sourced", icon: Building2 },
    {
      key: "jobs",
      label: "Jobs",
      value: placement.jobs,
      hint: placement.job_sources
        ? `${placement.job_sources.toLocaleString()} sources`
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
      label: "Active students",
      value: data.students,
      hint: data.students > 0 ? "On campus roster" : "Add your first student",
      icon: Users,
      to: "/institute/students",
    },
    {
      key: "searched",
      label: "Jobs found",
      value: activity?.searched ?? 0,
      hint: "Campus search matches",
      icon: Briefcase,
      to: "/institute/applications",
    },
    {
      key: "applied",
      label: "Applied",
      value: activity?.applied ?? 0,
      hint: ratePct == null ? "Submitted applications" : `${ratePct}% success`,
      icon: Send,
      to: "/institute/applications",
    },
    {
      key: "pending",
      label: "Pending invites",
      value: data.pending_invites,
      hint: "Waiting on campus",
      icon: Inbox,
      to: "/institute/students",
    },
    ...(modules.courses
      ? [{
          key: "courses",
          label: "Courses",
          value: packageStats.courses ?? 0,
          hint: `${packageStats.courses_published ?? 0} published`,
          icon: BookOpen,
          to: "/institute/courses",
        }]
      : []),
    ...(modules.social
      ? [{
          key: "social",
          label: "Social posts",
          value: packageStats.social_posts ?? 0,
          hint: `${packageStats.social_drafts ?? 0} drafts`,
          icon: Share2,
          to: "/institute/social",
        }]
      : []),
    ...(modules.enquiry_crm
      ? [{
          key: "enquiries",
          label: "Enquiries",
          value: packageStats.enquiries ?? 0,
          hint: `${packageStats.contact_new ?? 0} new`,
          icon: Inbox,
          to: "/institute/enquiries",
        }]
      : []),
    ...(modules.fee_plans
      ? [{
          key: "fees",
          label: "Fees due",
          value: packageStats.fees_due ?? 0,
          hint: `${packageStats.fees_paid ?? 0} paid`,
          icon: CreditCard,
          to: "/institute/fees",
        }]
      : []),
    ...(modules.live_classes && !modules.fee_plans
      ? [{
          key: "live",
          label: "Live classes",
          value: packageStats.live_classes ?? 0,
          hint: "Scheduled",
          icon: Play,
          to: "/institute/live-classes",
        }]
      : []),
    ...(modules.certificates && !modules.social
      ? [{
          key: "certs",
          label: "Certificates",
          value: packageStats.certificates ?? 0,
          hint: "Issued",
          icon: Award,
          to: "/institute/certificates",
        }]
      : []),
    ...(!isPremium
      ? [
          {
            key: "skipped",
            label: "Skipped",
            value: activity?.skipped ?? 0,
            hint: "Passed over in runs",
            icon: PauseCircle,
            to: "/institute/applications",
          },
          {
            key: "failed",
            label: "Failed",
            value: activity?.failed ?? 0,
            hint: "Apply attempts failed",
            icon: Trash2,
            to: "/institute/applications",
          },
        ]
      : []),
  ].slice(0, 6);

  const funnelSteps = [
    { label: "Candidates", value: candidatesShown, to: "/institute/students", icon: Users },
    { label: "Applications", value: applicationsShown, to: "/institute/applications", icon: Send },
    { label: "Interviews", value: interviewsShown, to: "/institute/interviews", icon: CalendarCheck },
    { label: "Offers", value: offersShown, to: "/institute/offers", icon: Trophy },
  ];

  const renderModuleGrid = (cards: typeof moduleCards, heading: string, blurb: string) => {
    if (!cards.length) return null;
    return (
      <section className="ax-inst-panel overflow-hidden">
        <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-slate-900">{heading}</h2>
              <p className="mt-0.5 text-sm text-slate-500">{blurb}</p>
            </div>
            <Badge tone="brand">{tierLabel}</Badge>
          </div>
        </div>
        <div className="grid gap-3 p-4 sm:grid-cols-2 sm:p-5 xl:grid-cols-3">
          {cards.map((card) => {
            const Icon = dashIcon[card.module] || Package;
            const values = card.statKeys
              .map((key) => ({ key, value: Number(packageStats[key] ?? 0) }))
              .filter((row) => row.key === card.statKeys[0] || row.value > 0);
            const primary = values[0]?.value ?? 0;
            return (
              <Link
                key={card.module}
                to={card.to}
                className="group rounded-2xl bg-slate-50/70 p-4 ring-1 ring-slate-200/70 transition hover:bg-white hover:ring-brand-200 hover:shadow-sm"
              >
                <div className="flex items-start justify-between gap-3">
                  <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-white text-brand-700 ring-1 ring-slate-200/80 transition group-hover:bg-brand-600 group-hover:text-white group-hover:ring-brand-600">
                    <Icon className="h-4 w-4" aria-hidden />
                  </span>
                  <ArrowRight className="h-4 w-4 text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-brand-600" aria-hidden />
                </div>
                <p className="mt-3 text-sm font-semibold text-slate-900">{card.title}</p>
                <p className="mt-1 text-2xl font-semibold tabular-nums tracking-tight text-slate-900">{primary.toLocaleString()}</p>
                <p className="mt-1 text-xs text-slate-500">
                  {primary === 0 && values.every((v) => v.value === 0)
                    ? card.empty
                    : values.map((v) => formatPackageStat(v.key, v.value)).join(" · ")}
                </p>
              </Link>
            );
          })}
        </div>
      </section>
    );
  };

  return (
    <div className="space-y-6">
      {pending && <InstitutePending />}

      <header className="ax-inst-hero px-5 py-7 sm:px-8 sm:py-8">
        <div className="relative z-[1] flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="min-w-0 max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <p className="ax-inst-hero-kicker">Campus dashboard</p>
              <span className="rounded-full bg-white/15 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-white ring-1 ring-white/20">
                {tierLabel}
              </span>
              {isPremium ? (
                <span className="rounded-full bg-emerald-400/20 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-emerald-100 ring-1 ring-emerald-300/30">
                  Premium
                </span>
              ) : null}
            </div>
            <h1 className="mt-2">{data.institute.name}</h1>
            <p className="mt-2">
              {isPremium
                ? `${moduleCards.length} live package areas · placements, learning, growth, and commerce in one workspace.`
                : "Placements core is live. Upgrade Campus OS to unlock learning, growth, and commerce modules."}
            </p>
            {isPremium && tierFeatures[0] ? (
              <p className="mt-3 text-sm text-white/75">
                Includes {tierFeatures.slice(0, 3).map((line) => line.replace(/^Everything in \w+,?\s*/i, "")).join(" · ")}
              </p>
            ) : null}
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <ButtonLink to="/institute/students">
              <UserPlus className="h-4 w-4" aria-hidden /> Add student
            </ButtonLink>
            <ButtonLink to="/institute/cms" variant="secondary" className="!bg-white/15 !text-white !ring-white/30 hover:!bg-white/25">
              <Globe className="h-4 w-4" aria-hidden /> CMS
            </ButtonLink>
            <ButtonLink to="/institute/billing" variant="secondary" className="!bg-white/15 !text-white !ring-white/30 hover:!bg-white/25">
              <Wallet className="h-4 w-4" aria-hidden /> {isPremium ? "Plan" : "Upgrade"}
            </ButtonLink>
          </div>
        </div>
      </header>

      <section className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6" aria-label="Campus overview">
        {topStats.map((stat) => {
          const Icon = stat.icon;
          return (
            <Link key={stat.key} to={stat.to} className="ax-inst-stat group transition hover:-translate-y-0.5 hover:shadow-md">
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-brand-100 transition group-hover:bg-brand-600 group-hover:text-white group-hover:ring-brand-600">
                <Icon className="h-3.5 w-3.5" aria-hidden />
              </span>
              <p className="ax-inst-stat-label mt-3">{stat.label}</p>
              <p className="ax-inst-stat-value">{Number(stat.value).toLocaleString()}</p>
              <p className="ax-inst-stat-hint">{stat.hint}</p>
            </Link>
          );
        })}
      </section>

      <div className="grid gap-6 xl:grid-cols-12">
        <section className="ax-inst-panel overflow-hidden xl:col-span-7">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Placement funnel</h2>
                <p className="mt-0.5 text-sm text-slate-500">Candidates through offers on this campus</p>
              </div>
              {ratePct != null ? <Badge tone="green">{ratePct}% apply success</Badge> : null}
            </div>
          </div>
          <div className="grid gap-3 p-4 sm:grid-cols-2 sm:p-5 lg:grid-cols-4">
            {funnelSteps.map((step, index) => {
              const Icon = step.icon;
              return (
                <Link
                  key={step.label}
                  to={step.to}
                  className="group relative rounded-2xl bg-gradient-to-b from-brand-50/90 to-white p-4 ring-1 ring-brand-100 transition hover:ring-brand-300 hover:shadow-sm"
                >
                  {index < funnelSteps.length - 1 ? (
                    <span className="pointer-events-none absolute right-2 top-1/2 hidden -translate-y-1/2 text-brand-200 lg:block" aria-hidden>
                      <ArrowRight className="h-4 w-4" />
                    </span>
                  ) : null}
                  <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-white text-brand-700 ring-1 ring-brand-100 transition group-hover:bg-brand-600 group-hover:text-white group-hover:ring-brand-600">
                    <Icon className="h-4 w-4" aria-hidden />
                  </span>
                  <p className="mt-3 text-2xl font-semibold tabular-nums tracking-tight text-slate-900">{step.value.toLocaleString()}</p>
                  <p className="mt-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">{step.label}</p>
                </Link>
              );
            })}
          </div>
        </section>

        <section className="ax-inst-panel overflow-hidden xl:col-span-5">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div className="flex items-start gap-2.5">
                <span className="mt-0.5 inline-flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                  <Sparkles className="h-4 w-4" aria-hidden />
                </span>
                <div>
                  <h2 className="text-base font-semibold text-slate-900">{tierLabel} pulse</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {packagePulse?.period_end
                      ? `Plan renews ${formatDate(packagePulse.period_end)}`
                      : "Live usage against plan caps"}
                  </p>
                </div>
              </div>
              {isPremium ? <Badge tone="green">Premium</Badge> : <Badge tone="amber">Core</Badge>}
            </div>
          </div>
          <div className="p-4 sm:p-5">
            {isPremium && packageUsage.length > 0 ? (
              <div className="space-y-3">
                {packageUsage.slice(0, 6).map((row) => (
                  <div key={row.key}>
                    <div className="mb-1.5 flex items-center justify-between gap-2 text-xs font-medium text-slate-600">
                      <span>{row.label}</span>
                      <span className="tabular-nums text-slate-500">{row.used.toLocaleString()} / {row.max.toLocaleString()}</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-brand-600 transition-all"
                        style={{ width: `${Math.max(4, Math.min(100, row.pct))}%` }}
                        aria-hidden
                      />
                    </div>
                  </div>
                ))}
                <Link to="/institute/billing" className="inline-flex items-center gap-1 pt-1 text-sm font-semibold text-brand-700 hover:text-brand-800">
                  Manage plan <ArrowRight className="h-3.5 w-3.5" aria-hidden />
                </Link>
              </div>
            ) : (
              <div className="rounded-2xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                <p className="text-sm text-slate-600">
                  {isPremium
                    ? "Start using unlocked modules — live usage against your plan caps appears here."
                    : "Upgrade Campus OS to unlock learning, growth, and commerce modules with usage meters."}
                </p>
                <ButtonLink to="/institute/billing" size="sm" className="mt-3">
                  <Wallet className="h-4 w-4" aria-hidden /> {isPremium ? "Open billing" : "Upgrade Campus OS"}
                </ButtonLink>
              </div>
            )}
          </div>
        </section>
      </div>

      {renderModuleGrid(learningCards, "Learning", "Courses, classes, tests, and certificates")}
      {renderModuleGrid(growthCards, "Growth", "Social, enquiries, and campus events")}
      {renderModuleGrid(commerceCards, "Commerce", "Fees, branches, and parent links")}

      <div className="grid gap-6 lg:grid-cols-12">
        <section className="ax-inst-panel overflow-hidden lg:col-span-7">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Walk-in enquiry</h2>
                <p className="mt-0.5 text-sm text-slate-500">Match a profile against past campus job searches</p>
              </div>
              <span className="inline-flex items-center gap-1 text-xs font-semibold text-brand-700">
                <TrendingUp className="h-3.5 w-3.5" aria-hidden /> Live data
              </span>
            </div>
          </div>
          <div className="p-4 sm:p-5">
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
          </div>
        </section>

        <section className="ax-inst-panel overflow-hidden lg:col-span-5">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Platform inventory</h2>
                <p className="mt-0.5 text-sm text-slate-500">Feeds campus job matches</p>
              </div>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 p-4 sm:p-5">
            {placementTiles.slice(0, 4).map((tile) => {
              const Icon = tile.icon;
              return (
                <div key={tile.key} className="rounded-xl bg-slate-50 px-3.5 py-3 ring-1 ring-slate-200/70">
                  <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-white text-brand-700 ring-1 ring-slate-200/80">
                    <Icon className="h-3.5 w-3.5" aria-hidden />
                  </span>
                  <p className="mt-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">{tile.label}</p>
                  <p className="mt-0.5 text-xl font-semibold tabular-nums text-slate-900">{tile.value.toLocaleString()}</p>
                  <p className="text-[11px] text-slate-400">{tile.hint}</p>
                </div>
              );
            })}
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
        <section className="ax-inst-panel overflow-hidden xl:col-span-7">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Placement analytics</h2>
                <p className="mt-0.5 text-sm text-slate-500">
                  {candidatesShown.toLocaleString()} candidates · {applicationsShown.toLocaleString()} applications · {interviewsShown.toLocaleString()} interviews · {offersShown.toLocaleString()} offers
                </p>
              </div>
              <Link to="/institute/analytics" className="text-sm font-semibold text-brand-700 hover:text-brand-800">
                Open analytics
              </Link>
            </div>
          </div>
          <div className="p-4 sm:p-5">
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
          </div>
        </section>

        <section className="ax-inst-panel overflow-hidden xl:col-span-5">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Student activity</h2>
                <p className="mt-0.5 text-sm text-slate-500">Searches through offers</p>
              </div>
              <Link to="/institute/applications" className="text-sm font-semibold text-brand-700 hover:text-brand-800">
                Applications
              </Link>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 p-4 sm:p-5">
            <DashMetric icon={<Briefcase className="h-3.5 w-3.5" aria-hidden />} label="Job searches" value={(activity?.searched ?? 0).toLocaleString()} />
            <DashMetric icon={<Send className="h-3.5 w-3.5" aria-hidden />} label="Applications" value={(activity?.applied ?? 0).toLocaleString()} />
            <DashMetric icon={<CalendarCheck className="h-3.5 w-3.5" aria-hidden />} label="Interviews" value={interviewsShown.toLocaleString()} />
            <DashMetric icon={<Trophy className="h-3.5 w-3.5" aria-hidden />} label="Offers" value={offersShown.toLocaleString()} />
          </div>
        </section>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <nav aria-label="Campus shortcuts" className="ax-inst-panel overflow-hidden lg:col-span-7">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <h2 className="text-base font-semibold text-slate-900">Quick links</h2>
            <p className="mt-0.5 text-sm text-slate-500">Jump to the areas you use most</p>
          </div>
          <div className="grid grid-cols-2 gap-2 p-3 sm:grid-cols-3 sm:p-4 lg:grid-cols-4 xl:grid-cols-6">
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

        <section className="ax-inst-panel overflow-hidden lg:col-span-5">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Recent students</h2>
                <p className="mt-0.5 text-sm text-slate-500">Latest campus roster activity</p>
              </div>
              <Link to="/institute/students" className="inline-flex items-center gap-1 text-sm font-semibold text-brand-700 hover:text-brand-800">
                View all <ArrowRight className="h-3.5 w-3.5" aria-hidden />
              </Link>
            </div>
          </div>
          <div className="p-2 sm:p-3">
            {data.recent_assignments.length === 0 ? (
              <div className="p-3">
                <EmptyState icon={<Users className="h-8 w-8" aria-hidden />} title="No students yet">
                  Add students once approved. Each is billed per student.
                  <div className="mt-4">
                    <ButtonLink to="/institute/students" size="sm">
                      <UserPlus className="h-4 w-4" aria-hidden /> Add student
                    </ButtonLink>
                  </div>
                </EmptyState>
              </div>
            ) : (
              <ul className="divide-y divide-slate-100">
                {data.recent_assignments.map((a) => (
                  <AssignmentRow key={a.id} row={a} compact />
                ))}
              </ul>
            )}
          </div>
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

const STUDENT_STATUS_FILTERS = [
  { value: "", label: "All" },
  { value: "invited", label: "Invited" },
  { value: "pending_candidate_acceptance", label: "Waiting" },
  { value: "active", label: "Active" },
  { value: "suspended", label: "Suspended" },
  { value: "released", label: "Released" },
];

const STUDENT_TRACK_FILTERS = [
  { value: "", label: "All tracks" },
  { value: "training", label: "Training" },
  { value: "placement", label: "Placement" },
];

const STUDENT_PAGE_SIZE = 20;

type StudentForm = {
  name: string;
  phone: string;
  email: string;
  password: string;
  gender: string;
  date_of_birth: string;
  street: string;
  city: string;
  state: string;
  postal_code: string;
  course: string;
  batch: string;
  roll_number: string;
  qualification: string;
  field_of_study: string;
  institution: string;
  passing_year: string;
  guardian_name: string;
  guardian_phone: string;
  fee_category: string;
  enrollment_track: string;
};

const EMPTY_STUDENT: StudentForm = {
  name: "", phone: "", email: "", password: "",
  gender: "", date_of_birth: "", street: "", city: "", state: "", postal_code: "",
  course: "", batch: "", roll_number: "", qualification: "", field_of_study: "", institution: "",
  passing_year: "", guardian_name: "", guardian_phone: "", fee_category: "",
  enrollment_track: "",
};

/** The candidate details only, trimmed, without the login fields. */
function detailsOf(form: StudentForm): CandidateDetails {
  const { name: _n, phone: _p, email: _e, password: _w, ...details } = form;
  return Object.fromEntries(
    Object.entries(details).map(([key, value]) => [key, String(value ?? "").trim()]).filter(([, value]) => value !== ""),
  );
}

function studentTrackOf(row: InstituteAssignment): "training" | "placement" {
  const raw = row.enrollment_track || row.details?.enrollment_track || "training";
  return raw === "placement" ? "placement" : "training";
}

function EnrollmentTrackBadge({ track }: { track: "training" | "placement" }) {
  return (
    <Badge tone={track === "placement" ? "green" : "slate"}>
      {track === "placement" ? "Placement" : "Training"}
    </Badge>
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
  const [trackFilter, setTrackFilter] = useState("");
  const [q, setQ] = useState("");
  const searchQuery = useDebounced(q.trim(), 300);
  const [page, setPage] = useState(1);
  const [selectedStudents, setSelectedStudents] = useState<Set<string>>(new Set());
  const [bulkConfirm, setBulkConfirm] = useState<"suspend" | "release" | null>(null);
  const [confirm, setConfirm] = useState<{ id: string; title: string; message: string; confirm: string; danger: boolean; run: () => void } | null>(null);
  const [checkoutPending, setCheckoutPending] = useState(false);
  const [pushTarget, setPushTarget] = useState<InstituteAssignment | null>(null);
  const [pushFeeCategory, setPushFeeCategory] = useState("");
  const [pushPending, setPushPending] = useState(false);

  useEffect(() => {
    setPage(1);
    setSelectedStudents(new Set());
  }, [searchQuery, status, trackFilter]);

  const listQuery = useMemo(
    () => ({
      status: status || undefined,
      track: trackFilter || undefined,
      page,
      page_size: STUDENT_PAGE_SIZE,
      q: searchQuery || undefined,
    }),
    [status, trackFilter, page, searchQuery],
  );

  const dash = useQuery({
    queryKey: ["institute", "dashboard"],
    queryFn: institute.dashboard,
    placeholderData: keepPreviousData,
  });
  const list = useQuery({
    queryKey: ["institute", "students", listQuery],
    queryFn: () => institute.students(listQuery),
    placeholderData: keepPreviousData,
  });
  const plansQ = useQuery({
    queryKey: ["institute", "plans"],
    queryFn: () => institute.plans(),
  });
  const feePrices = studentPackagesToPriceMap(plansQ.data?.student_packages);

  async function pollStudentOrder(orderId: string) {
    const deadline = Date.now() + 5 * 60_000;
    while (Date.now() < deadline) {
      await new Promise((resolve) => setTimeout(resolve, 2000));
      const order = await institute.studentOrder(orderId);
      if (order.status === "paid") return order;
      if (order.status === "cancelled" || order.status === "expired") {
        throw new Error("Payment was cancelled. Try again.");
      }
    }
    throw new Error("Payment is still pending. Finish checkout in the payment tab, then refresh Students.");
  }

  const invite = useMutation({
    mutationFn: async () => {
      const track = student.enrollment_track === "placement" ? "placement" : "training";
      const details = { ...detailsOf(student), enrollment_track: track };
      if (track === "training") {
        return institute.invite({
          name: student.name.trim(), phone: student.phone.trim(), email: student.email.trim(),
          password: student.password || undefined,
          details: { ...details, enrollment_track: "training" },
        });
      }
      const started = await institute.studentCheckout({
        name: student.name.trim(), phone: student.phone.trim(), email: student.email.trim(),
        password: student.password || undefined,
        details: { ...details, enrollment_track: "placement" },
      });
      if (started.already_paid || started.order.status === "paid") {
        return started.order;
      }
      if (started.payment_url) {
        window.open(started.payment_url, "_blank", "noopener,noreferrer");
      }
      setCheckoutPending(true);
      return pollStudentOrder(started.order.id);
    },
    onSuccess: (_res, _vars, _ctx) => {
      setCheckoutPending(false);
      const wasPlacement = student.enrollment_track === "placement";
      setStudent(EMPTY_STUDENT);
      setAddOpen(false);
      client.invalidateQueries({ queryKey: ["institute"] });
      toast.success(
        wasPlacement
          ? "Advance paid. Student added for placement and login details were emailed."
          : "Student added (training only). Login details were emailed.",
      );
    },
    onError: (e) => {
      setCheckoutPending(false);
      toast.error(errorMessage(e));
    },
  });

  const pushPlacement = useMutation({
    mutationFn: async () => {
      if (!pushTarget) throw new Error("No student selected.");
      const started = await institute.placementCheckout(pushTarget.id, { fee_category: pushFeeCategory });
      if (started.already_paid || started.order.status === "paid") {
        return started.order;
      }
      if (started.payment_url) {
        window.open(started.payment_url, "_blank", "noopener,noreferrer");
      }
      setPushPending(true);
      return pollStudentOrder(started.order.id);
    },
    onSuccess: () => {
      setPushPending(false);
      setPushTarget(null);
      setPushFeeCategory("");
      client.invalidateQueries({ queryKey: ["institute"] });
      toast.success("Placement unlocked. Student is now with ApplyXAI.");
    },
    onError: (e) => {
      setPushPending(false);
      toast.error(errorMessage(e));
    },
  });
  const collectBalance = useMutation({
    mutationFn: async (assignmentId: string) => {
      const started = await institute.balanceCheckout(assignmentId);
      if (started.already_paid || started.order.status === "paid") {
        return started.order;
      }
      if (started.payment_url) {
        window.open(started.payment_url, "_blank", "noopener,noreferrer");
      }
      return pollStudentOrder(started.order.id);
    },
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["institute"] });
      toast.success("Final placement payment recorded.");
    },
    onError: (e) => toast.error(errorMessage(e)),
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
  const bulkSuspend = useMutation({
    mutationFn: (ids: string[]) => institute.bulkSuspendStudents(ids),
    onSuccess: (res) => {
      setBulkConfirm(null);
      setSelectedStudents(new Set());
      client.invalidateQueries({ queryKey: ["institute"] });
      toast.success(`Suspended ${res.suspended} student(s).`);
    },
    onError: (e) => { setBulkConfirm(null); toast.error(errorMessage(e)); },
  });
  const bulkRelease = useMutation({
    mutationFn: (ids: string[]) => institute.bulkReleaseStudents(ids),
    onSuccess: (res) => {
      setBulkConfirm(null);
      setSelectedStudents(new Set());
      client.invalidateQueries({ queryKey: ["institute"] });
      toast.success(`Released ${res.released} student(s).`);
    },
    onError: (e) => { setBulkConfirm(null); toast.error(errorMessage(e)); },
  });
  const busy = release.isPending || suspend.isPending || bulkSuspend.isPending || bulkRelease.isPending;
  const passwordShort = student.password !== "" && student.password.length < 10;
  const fee = studentFeeQuote(student.fee_category, feePrices);
  const isPlacementAdd = student.enrollment_track === "placement";
  const isTrainingAdd = student.enrollment_track === "training";
  const canInvite = student.name.trim().length > 0 && student.phone.trim().length >= 5
    && student.email.includes("@") && !passwordShort
    && (isTrainingAdd || (isPlacementAdd && fee !== null));
  const pushFee = studentFeeQuote(pushFeeCategory, feePrices);
  const feeOptions = studentFeeRows(feePrices);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? 0);
  const idsOnPage = items.map((a) => a.id);
  const allStudentsOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selectedStudents.has(id));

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

  function toggleStudent(id: string) {
    setSelectedStudents((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function togglePageStudents() {
    setSelectedStudents((prev) => {
      const next = new Set(prev);
      if (allStudentsOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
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
        description="Add students for training only, or for training + placement. Placement students pay the advance and go to ApplyXAI; training-only stay on campus until you push them later."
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

      <section className="ax-inst-panel overflow-hidden">
        <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Student roster</h2>
              <p className="mt-0.5 text-sm text-slate-500">
                {total.toLocaleString()} total · page {page}
              </p>
            </div>
            <div className="flex w-full flex-col gap-3 sm:flex-row sm:items-center lg:w-auto lg:min-w-[28rem]">
              <label className="relative block min-w-0 flex-1">
                <span className="sr-only">Search students</span>
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                <input
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder="Search name, email, or phone…"
                  className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                />
              </label>
            </div>
          </div>
          <div className="mt-3 flex flex-col gap-2">
            <FilterChips options={STUDENT_STATUS_FILTERS} value={status} onChange={setStatus} />
            <FilterChips options={STUDENT_TRACK_FILTERS} value={trackFilter} onChange={setTrackFilter} />
          </div>
        </div>

        {selectedStudents.size > 0 ? (
          <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
            <span className="text-sm font-medium text-slate-800">{selectedStudents.size} selected</span>
            <Button size="sm" variant="danger" loading={bulkSuspend.isPending} onClick={() => setBulkConfirm("suspend")}>
              <PauseCircle className="mr-1.5 h-3.5 w-3.5" aria-hidden />
              Suspend selected
            </Button>
            <Button size="sm" variant="secondary" loading={bulkRelease.isPending} onClick={() => setBulkConfirm("release")}>
              <UserRoundMinus className="mr-1.5 h-3.5 w-3.5" aria-hidden />
              Release selected
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setSelectedStudents(new Set())}>
              Clear
            </Button>
          </div>
        ) : null}

        <div className="p-0">
          {list.isLoading ? (
            <div className="p-6"><Spinner /></div>
          ) : list.error ? (
            <div className="p-6"><Alert kind="error">{errorMessage(list.error)}</Alert></div>
          ) : !items.length && searchQuery ? (
            <div className="p-6">
              <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No matching students">
                <p>Try a different name, email, or phone, or clear the search.</p>
              </EmptyState>
            </div>
          ) : !items.length ? (
            <div className="p-6">
              <EmptyState icon={<Users className="h-8 w-8" aria-hidden />} title="No students yet">
                <p className="mb-4">Add a student for training only, or choose placement and pay the advance online.</p>
                <Button onClick={openAdd}>
                  <Plus className="h-4 w-4" aria-hidden /> Add student
                </Button>
              </EmptyState>
            </div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[64rem] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <th className="w-10 px-4 py-3">
                        <input
                          type="checkbox"
                          className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                          checked={allStudentsOnPageSelected}
                          onChange={togglePageStudents}
                          aria-label="Select page"
                        />
                      </th>
                      <th className="px-3 py-3">Student</th>
                      <th className="px-3 py-3">Contact</th>
                      <th className="px-3 py-3">Status</th>
                      <th className="px-3 py-3">Track</th>
                      <th className="px-3 py-3">Activity</th>
                      <th className="px-3 py-3">Joined</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {items.map((a) => {
                      const activity = a.activity ?? { searched: 0, applied: 0, skipped: 0, failed: 0 };
                      const isSelected = selectedStudents.has(a.id);
                      const name = studentPrimary(a);
                      const track = studentTrackOf(a);
                      const canSuspend = a.status === "active";
                      const canRelease = a.status === "active" || a.status === "invited"
                        || a.status === "pending_candidate_acceptance" || a.status === "suspended";
                      const canPush = track === "training" && (a.status === "active" || a.status === "suspended");
                      const canCollectBalance = track === "placement"
                        && Boolean(a.placement_advance_paid)
                        && !a.placement_fee_complete
                        && (a.status === "active" || a.status === "suspended");
                      return (
                        <tr key={a.id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                          <td className="px-4 py-3">
                            <input
                              type="checkbox"
                              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={isSelected}
                              onChange={() => toggleStudent(a.id)}
                              aria-label={`Select ${name}`}
                            />
                          </td>
                          <td className="px-3 py-3">
                            <div className="flex min-w-0 items-start gap-3">
                              <UserAvatar name={name} email={a.candidate_email} />
                              <div className="min-w-0">
                                <Link
                                  to={`/institute/students/${a.id}`}
                                  className="font-medium text-slate-900 hover:text-brand-700"
                                >
                                  {name}
                                </Link>
                                {a.details?.course || a.details?.batch || a.details?.roll_number ? (
                                  <p className="mt-0.5 truncate text-xs text-slate-500">
                                    {[a.details?.course, a.details?.batch, a.details?.roll_number].filter(Boolean).join(" · ")}
                                  </p>
                                ) : null}
                              </div>
                            </div>
                          </td>
                          <td className="px-3 py-3">
                            <p className="inline-flex items-center gap-1.5 text-slate-700">
                              <Mail className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden />
                              <span className="truncate">{a.candidate_email}</span>
                            </p>
                            {a.candidate_phone ? (
                              <p className="mt-1 inline-flex items-center gap-1.5 text-xs text-slate-500">
                                <Phone className="h-3.5 w-3.5 shrink-0" aria-hidden />
                                {a.candidate_phone}
                              </p>
                            ) : null}
                          </td>
                          <td className="px-3 py-3">
                            <AssignmentBadge status={a.status} />
                          </td>
                          <td className="px-3 py-3">
                            <EnrollmentTrackBadge track={track} />
                          </td>
                          <td className="px-3 py-3">
                            <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs tabular-nums text-slate-600">
                              <span title="Searched"><span className="font-medium text-slate-900">{activity.searched}</span> found</span>
                              <span title="Applied"><span className="font-medium text-slate-900">{activity.applied}</span> applied</span>
                              <span title="Skipped"><span className="font-medium text-slate-900">{activity.skipped}</span> skipped</span>
                              <span title="Failed"><span className="font-medium text-slate-900">{activity.failed}</span> failed</span>
                            </div>
                          </td>
                          <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                            {formatDate(a.created_at)}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap items-center justify-end gap-1.5">
                              <ButtonLink to={`/institute/students/${a.id}`} size="sm" variant="secondary">
                                <Eye className="h-3.5 w-3.5" aria-hidden />
                                View
                              </ButtonLink>
                              {canPush ? (
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  title="Push to placement"
                                  disabled={busy || pushPlacement.isPending}
                                  onClick={() => { setPushFeeCategory(""); setPushTarget(a); }}
                                >
                                  <Briefcase className="h-3.5 w-3.5" aria-hidden />
                                  Push to placement
                                </Button>
                              ) : null}
                              {canCollectBalance ? (
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  title="Collect final placement payment"
                                  disabled={busy || collectBalance.isPending}
                                  loading={collectBalance.isPending && collectBalance.variables === a.id}
                                  onClick={() => collectBalance.mutate(a.id)}
                                >
                                  Collect final
                                  {a.balance_due_cents
                                    ? ` · ${formatMoney(a.balance_due_cents, "INR")}`
                                    : ""}
                                </Button>
                              ) : track === "placement" && a.placement_fee_complete ? (
                                <span className="px-1 text-xs text-emerald-600">Fee complete</span>
                              ) : track === "placement" ? (
                                <span className="px-1 text-xs text-slate-400">On placement</span>
                              ) : null}
                              {canSuspend ? (
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  title="Suspend student"
                                  disabled={busy}
                                  onClick={() => setConfirm({
                                    id: a.id,
                                    title: "Suspend this student?",
                                    confirm: "Suspend",
                                    danger: true,
                                    message: `${a.candidate_email} loses this campus assignment until you invite them again or they are reassigned.`,
                                    run: () => suspend.mutate(a.id),
                                  })}
                                >
                                  <PauseCircle className="h-3.5 w-3.5" aria-hidden />
                                  Suspend
                                </Button>
                              ) : null}
                              {canRelease ? (
                                <Button
                                  size="sm"
                                  variant="danger"
                                  title="Release student"
                                  disabled={busy}
                                  onClick={() => setConfirm({
                                    id: a.id,
                                    title: RELEASE_CANDIDATE_TITLE,
                                    confirm: "Release",
                                    danger: true,
                                    message: releaseCandidateMessage(a.candidate_email),
                                    run: () => release.mutate(a.id),
                                  })}
                                >
                                  <UserRoundMinus className="h-3.5 w-3.5" aria-hidden />
                                  Release
                                </Button>
                              ) : null}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
                <Pagination
                  page={page}
                  pageSize={STUDENT_PAGE_SIZE}
                  total={total}
                  onPage={(p) => { setPage(p); setSelectedStudents(new Set()); }}
                />
              </div>
            </>
          )}
        </div>
      </section>

      {bulkConfirm ? (
        <ConfirmDialog
          open
          danger
          title={bulkConfirm === "suspend" ? "Suspend selected students?" : RELEASE_CANDIDATE_TITLE}
          message={
            bulkConfirm === "suspend"
              ? `${selectedStudents.size} campus assignment(s) will be suspended.`
              : `Release ${selectedStudents.size} student(s) from this campus?`
          }
          confirmLabel={bulkConfirm === "suspend" ? "Suspend selected" : "Release selected"}
          loading={bulkConfirm === "suspend" ? bulkSuspend.isPending : bulkRelease.isPending}
          onClose={() => setBulkConfirm(null)}
          onConfirm={() => {
            const ids = [...selectedStudents];
            if (bulkConfirm === "suspend") bulkSuspend.mutate(ids);
            else bulkRelease.mutate(ids);
          }}
        />
      ) : null}
      <Modal
        open={addOpen}
        onClose={() => { if (!invite.isPending && !checkoutPending) setAddOpen(false); }}
        title="Add student"
        size="xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setAddOpen(false)} disabled={invite.isPending || checkoutPending}>Cancel</Button>
            <Button type="submit" form="add-student-form" loading={invite.isPending || checkoutPending} disabled={!canInvite}>
              {isPlacementAdd && fee
                ? `Pay ${formatMoney(fee.advanceCents, "INR")} advance & add`
                : isTrainingAdd
                  ? "Add student"
                  : "Add student"}
            </Button>
          </>
        }
      >
        <form id="add-student-form" onSubmit={submitInvite} className="space-y-6">
          <fieldset className="space-y-3">
            <legend className="mb-1 text-sm font-semibold text-slate-900">Purpose</legend>
            <p className="text-xs text-slate-500">Required. Placement students are sent to ApplyXAI agents after the advance.</p>
            <Select
              label="Enrollment track"
              value={student.enrollment_track}
              onChange={setField("enrollment_track")}
              required
              options={[
                { value: "", label: "Choose purpose" },
                { value: "training", label: "Training only" },
                { value: "placement", label: "Training + Placement" },
              ]}
            />
            {isTrainingAdd ? (
              <p className="rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600 ring-1 ring-slate-200/80">
                Campus courses and chat only. Not sent to ApplyXAI agents. You can push to placement later.
              </p>
            ) : null}
            {isPlacementAdd ? (
              <p className="rounded-lg bg-emerald-50 px-3 py-2 text-xs text-emerald-900 ring-1 ring-emerald-200/80">
                Also goes to ApplyXAI for placement support. Advance due now; balance on placement.
              </p>
            ) : null}
          </fieldset>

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

          {isPlacementAdd ? (
            <fieldset className="space-y-4">
              <legend className="mb-1 text-sm font-semibold text-slate-900">Placement fee</legend>
              <Select
                label="Student type"
                value={student.fee_category}
                onChange={setField("fee_category")}
                required
                options={[
                  { value: "", label: "Choose a type" },
                  ...feeOptions.map((row) => ({ value: row.id, label: `${row.label} · ${formatMoney(row.rupees * 100, "INR")}` })),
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
          ) : null}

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
            an existing account keeps its own password.
            {isPlacementAdd
              ? " GST is 18% of the fee. The advance due now is 10% of the fee plus GST."
              : " Training-only adds have no placement charge."}
          </p>
        </form>
      </Modal>

      <Modal
        open={Boolean(pushTarget)}
        onClose={() => { if (!pushPlacement.isPending && !pushPending) { setPushTarget(null); setPushFeeCategory(""); } }}
        title="Push to placement"
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => { setPushTarget(null); setPushFeeCategory(""); }}
              disabled={pushPlacement.isPending || pushPending}
            >
              Cancel
            </Button>
            <Button
              loading={pushPlacement.isPending || pushPending}
              disabled={!pushFee}
              onClick={() => pushPlacement.mutate()}
            >
              {pushFee ? `Pay ${formatMoney(pushFee.advanceCents, "INR")} advance` : "Pay advance"}
            </Button>
          </>
        }
      >
        {pushTarget ? (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">
              Unlock placement for <span className="font-medium text-slate-900">{studentPrimary(pushTarget)}</span>.
              This cannot be reversed from the campus panel — contact admin if you need help.
            </p>
            <Select
              label="Student type"
              value={pushFeeCategory}
              onChange={setPushFeeCategory}
              required
              options={[
                { value: "", label: "Choose a type" },
                ...feeOptions.map((row) => ({ value: row.id, label: `${row.label} · ${formatMoney(row.rupees * 100, "INR")}` })),
              ]}
            />
            {pushFee ? (
              <dl className="grid gap-2 rounded-xl bg-slate-50 p-4 text-sm ring-1 ring-slate-200 sm:grid-cols-2">
                <div className="flex justify-between gap-3"><dt className="text-slate-500">Fee</dt><dd className="font-medium text-slate-900">{formatMoney(pushFee.feeCents, "INR")}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-slate-500">GST 18%</dt><dd className="font-medium text-slate-900">{formatMoney(pushFee.gstCents, "INR")}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-slate-500">Advance due now</dt><dd className="font-semibold text-slate-900">{formatMoney(pushFee.advanceCents, "INR")}</dd></div>
                <div className="flex justify-between gap-3"><dt className="text-slate-500">Balance later</dt><dd className="font-medium text-slate-900">{formatMoney(pushFee.balanceCents, "INR")}</dd></div>
              </dl>
            ) : null}
          </div>
        ) : null}
      </Modal>

      {confirm && (
        <ConfirmDialog open title={confirm.title} message={confirm.message} confirmLabel={confirm.confirm}
                       danger={confirm.danger} loading={busy} onConfirm={confirm.run} onClose={() => setConfirm(null)} />
      )}
    </>
  );
}

/** Only rows the institute actually recorded for the placements report. */
function recordedPlacements(settings: InstituteSettings): CampusPlacement[] {
  return normalizePlacementsList(settings.site_placements, settings as unknown as Partial<Record<string, string>>);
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
  const namedStudents = new Set(placements.map((row) => row.name).filter(Boolean));
  const years = [...new Set(placements.map((row) => row.package || row.location || NO_YEAR))]
    .sort((a, b) => b.localeCompare(a, undefined, { numeric: true }));
  const query = search.trim().toLowerCase();
  const visible = placements.filter((row) =>
    (year === "all" || (row.package || row.location || NO_YEAR) === year)
    && (!query || [row.designation, row.company, row.name, row.location, row.package].some((value) => value.toLowerCase().includes(query))));

  return (
    <>
      <PageHeader
        title="Placements"
        description="Placements recorded for this campus. They also appear on the public site."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/cms/home?section=placements">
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
            <p className="mb-4">Add placements under CMS → Home → Placements. Those records are listed here and on the public site.</p>
            <ButtonLink to="/institute/cms/home?section=placements">Add placements</ButtonLink>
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
              options={[{ value: "all", label: "All" }, ...years.map((value) => ({ value, label: value }))]}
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
                      <th scope="col" className="py-2 pr-4">Name</th>
                      <th scope="col" className="py-2 pr-4">Designation</th>
                      <th scope="col" className="py-2 pr-4">Company</th>
                      <th scope="col" className="py-2 pr-4">Location</th>
                      <th scope="col" className="py-2">Package</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {visible.map((row, index) => (
                      <tr key={`${row.company}-${row.name}-${index}`}>
                        <td className="py-3 pr-4">
                          <span className="flex items-center gap-2">
                            {row.photo ? (
                              <img src={row.photo} alt="" className="h-8 w-8 rounded-full object-cover ring-1 ring-slate-200" />
                            ) : null}
                            <span className="font-medium text-slate-900">{row.name || <span className="font-normal text-slate-400">Name not set</span>}</span>
                          </span>
                        </td>
                        <td className="py-3 pr-4 text-slate-700">{row.designation || <span className="text-slate-400">—</span>}</td>
                        <td className="py-3 pr-4 text-slate-700">{row.company || <span className="text-slate-400">—</span>}</td>
                        <td className="py-3 pr-4 text-slate-700">{row.location || <span className="text-slate-400">—</span>}</td>
                        <td className="py-3"><Badge tone="brand">{row.package || "—"}</Badge></td>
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
  const namedStudents = new Set(placements.map((row) => row.name).filter(Boolean));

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
            <ButtonLink to="/institute/cms/home?section=placements">Edit placements</ButtonLink>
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
                <p className="mb-4">Add placements under CMS → Home → Placements. Those records appear here and on the public site.</p>
                <ButtonLink to="/institute/cms/home?section=placements">Add placements</ButtonLink>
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
  const { data: user } = useSession();
  const { data, isLoading, error } = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const [form, setForm] = useState({ name: "", contact_name: "", phone: "", gstin: "", pan_number: "", institute_type: "OTHER" });
  const [confirmReset, setConfirmReset] = useState(false);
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
  const resetEmail = (user?.email || data?.email || "").trim();
  const resetPassword = useMutation({
    mutationFn: () => auth.forgotPassword(resetEmail),
    onSuccess: () => {
      setConfirmReset(false);
      toast.success("Check your email for a link to set a new password.");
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
                  <div className="rounded-xl bg-slate-50 px-4 py-3 ring-1 ring-slate-200/80">
                    <p className="text-sm font-semibold text-slate-900">Password</p>
                    <p className="mt-1 text-sm text-slate-600">
                      Email a secure reset link to <span className="font-medium text-slate-800">{resetEmail || data.email}</span>.
                    </p>
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      className="mt-3"
                      disabled={!resetEmail}
                      loading={resetPassword.isPending}
                      onClick={() => setConfirmReset(true)}
                    >
                      Email password reset link
                    </Button>
                  </div>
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
          <ConfirmDialog
            open={confirmReset}
            onClose={() => setConfirmReset(false)}
            title="Send password reset email?"
            confirmLabel="Send reset link"
            loading={resetPassword.isPending}
            onConfirm={() => resetPassword.mutate()}
            message={`We’ll email a secure link to ${resetEmail || data.email}. Use that link to choose a new campus login password.`}
          />
        </>
      )}
    </>
  );
}

/** Thumbnail for a section arrangement — not whole-page chrome. */
function LayoutSketch({ id, section }: { id: string; section: string }) {
  const tone = "bg-brand-600";
  const paper = "bg-slate-200";
  const kind = ["courses", "advantage", "placements", "reviews", "gallery", "features", "how"].includes(section)
    ? "cards"
    : section === "join"
      ? "steps"
      : section === "hero"
        ? "hero"
        : "block";

  if (id === "editorial") {
    return (
      <span className="flex h-12 flex-col justify-center gap-1" aria-hidden>
        <span className="flex gap-1">
          <span className={`h-2 w-8 rounded-sm ${tone}`} />
          <span className={`h-2 flex-1 rounded-sm ${paper}`} />
        </span>
        <span className="h-px bg-slate-300" />
        <span className="flex gap-1">
          <span className={`h-2 w-8 rounded-sm ${tone}`} />
          <span className={`h-2 flex-1 rounded-sm ${paper}`} />
        </span>
        <span className="h-px bg-slate-300" />
        <span className="flex gap-1">
          <span className={`h-2 w-8 rounded-sm ${paper}`} />
          <span className={`h-2 flex-1 rounded-sm ${paper}`} />
        </span>
      </span>
    );
  }
  if (id === "split") {
    if (kind === "steps" || kind === "cards") {
      return (
        <span className="flex h-12 flex-col justify-center gap-1" aria-hidden>
          {[0, 1, 2].map((i) => (
            <span key={i} className="flex items-center gap-1">
              <span className={`h-2 w-3 rounded-sm ${tone}`} />
              <span className={`h-2 flex-1 rounded-sm ${paper}`} />
            </span>
          ))}
        </span>
      );
    }
    return (
      <span className="flex h-12 gap-1" aria-hidden>
        <span className={`w-5 rounded-sm ${tone}`} />
        <span className="flex flex-1 flex-col gap-1">
          <span className={`h-4 rounded-sm ${paper}`} />
          <span className={`h-2 rounded-sm ${paper}`} />
          <span className={`h-2 w-2/3 rounded-sm ${paper}`} />
        </span>
      </span>
    );
  }
  if (id === "spotlight") {
    return (
      <span className="relative block h-12" aria-hidden>
        <span className={`block h-6 rounded-sm ${kind === "hero" ? tone : paper}`} />
        <span className="absolute inset-x-1 bottom-0 grid grid-cols-3 gap-1">
          <span className={`h-5 rounded-sm ${kind === "hero" ? paper : "bg-white ring-1 ring-slate-200"}`} />
          <span className={`h-5 rounded-sm ${kind === "hero" ? paper : "bg-white ring-1 ring-slate-200"}`} />
          <span className={`h-5 rounded-sm ${kind === "hero" ? paper : "bg-white ring-1 ring-slate-200"}`} />
        </span>
      </span>
    );
  }
  if (id === "studio") {
    return (
      <span className="grid h-12 grid-cols-3 gap-1" aria-hidden>
        <span className={`rounded-md ${tone}`} />
        <span className={`rounded-md ${paper}`} />
        <span className={`rounded-md ${paper}`} />
      </span>
    );
  }
  // classic
  if (kind === "hero") {
    return (
      <span className="flex h-12 flex-col gap-1" aria-hidden>
        <span className={`flex-1 rounded-sm ${tone}`} />
        <span className={`h-2 w-1/3 rounded-sm ${paper}`} />
      </span>
    );
  }
  if (kind === "steps") {
    return (
      <span className="grid h-12 grid-cols-3 gap-1" aria-hidden>
        <span className={`rounded-sm ${paper}`} />
        <span className={`rounded-sm ${paper}`} />
        <span className={`rounded-sm ${paper}`} />
      </span>
    );
  }
  return (
    <span className="flex h-12 flex-col gap-1" aria-hidden>
      <span className={`h-2 w-1/2 rounded-sm ${tone}`} />
      <span className="grid flex-1 grid-cols-3 gap-1">
        <span className={`rounded-sm ${paper}`} />
        <span className={`rounded-sm ${paper}`} />
        <span className={`rounded-sm ${paper}`} />
      </span>
    </span>
  );
}

function JoinRedirectNote() {
  const { data: user } = useSession();
  const premium = (user?.institute_tier_rank || 0) >= 1;
  return (
    <div className="rounded-lg bg-white px-3 py-2.5 text-xs leading-5 text-slate-600 ring-1 ring-slate-200/80">
      Public Join button goes to{" "}
      <span className="font-semibold text-slate-900">{premium ? "Create a student account (/register)" : "Sign in (/login)"}</span>
      {premium
        ? " because this campus is on a paid package (Learning or higher)."
        : " on the Free package. Upgrade to Learning+ to send visitors to registration instead."}
    </div>
  );
}

function cmsSectionTitle(label: string) {
  return label.replace(/\s*\([^)]+\)\s*$/, "").trim();
}

function cmsSectionPath(label: string, isPage: boolean) {
  const match = label.match(/\((\/[^)]+)\)/);
  if (match) return match[1];
  return isPage ? "—" : "Home";
}

/** Public site path for a CMS overview row (opened in a new tab). */
function cmsRowPublicPath(row: { id: string; path: string }): string {
  if (row.id === "legal") return "/privacy";
  if (row.id === "blog") return "/blog";
  if (row.path.startsWith("/")) {
    return row.path.split("·")[0].trim();
  }
  const homePaths: Record<string, string> = {
    look: "/",
    topbar: "/",
    menu: "/",
    hero: "/",
    footer: "/",
    courses: "/courses",
    join: "/#join",
    contact: "/contact",
    gallery: "/gallery",
  };
  return homePaths[row.id] ?? "/";
}

function cmsPublicPageUrl(baseUrl: string, path: string): string | null {
  const trimmedPath = (path || "").trim() || "/";
  const base = (baseUrl || "").replace(/\/$/, "");
  if (base) return `${base}${trimmedPath === "/" ? "" : trimmedPath}`;
  if (typeof window !== "undefined" && isCampusZoneHost()) return trimmedPath;
  return null;
}

const HOME_PAGE_SECTIONS = [
  { id: "look", label: "Look", toggle: false },
  { id: "topbar", label: "Top bar", toggle: false },
  { id: "menu", label: "Menu navbar", toggle: false },
  { id: "about", label: "About us (/about)", toggle: false, pageGroup: "pages" },
  { id: "features", label: "Features (/features)", toggle: true, pageGroup: "pages" },
  { id: "how", label: "How it works (/how)", toggle: true, pageGroup: "pages" },
  { id: "advantage", label: "Advantages (/advantages)", toggle: true, pageGroup: "pages" },
  { id: "interview", label: "Interviews (/interviews)", toggle: true, pageGroup: "pages" },
  { id: "placements", label: "Placements (/placements)", toggle: true, pageGroup: "pages" },
  { id: "reviews", label: "Testimonials (/testimonials)", toggle: true, pageGroup: "pages" },
  { id: "hero", label: "Hero", toggle: true },
  { id: "courses", label: "Courses", toggle: true },
  { id: "join", label: "Join", toggle: true },
  { id: "contact", label: "Contact", toggle: true },
  { id: "footer", label: "Footer", toggle: true },
  { id: "gallery", label: "Gallery", toggle: true },
] as const;

type HomePageSectionId = (typeof HOME_PAGE_SECTIONS)[number]["id"];

function homePageSectionFromParam(raw: string | null): HomePageSectionId {
  if (raw === "programs") return "courses";
  const match = HOME_PAGE_SECTIONS.find((s) => s.id === raw);
  return match?.id ?? "hero";
}

function HomePageSettings({
  form, setForm, campusName, openUrl, openHost, bannerInput,
  uploadBannerPending, removeBannerPending, onUploadBanner, onRemoveBanner, onThemeChange,
  sectionOverride,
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
  /** When set (e.g. CMS edit modal), ignore the URL ?section= param. */
  sectionOverride?: HomePageSectionId;
}) {
  const [params] = useSearchParams();
  const part = sectionOverride ?? homePageSectionFromParam(params.get("section"));
  const partLabel = cmsSectionTitle(HOME_PAGE_SECTIONS.find((s) => s.id === part)?.label || "Hero");
  const set = (key: keyof InstituteSettings) => (value: string) => setForm((current) => ({ ...current, [key]: value }));
  const preview = campusPageCopy({
    name: campusName,
    headline: form.site_headline,
    tagline: form.site_tagline,
    ctaLabel: form.site_cta_label,
    coursesTitle: form.site_courses_title || form.site_highlights_title,
    coursesIntro: form.site_courses_intro,
    galleryTitle: form.site_gallery_title,
    galleryIntro: form.site_gallery_intro,
    advantagesTitle: form.site_advantages_title,
    advantages: [
      { title: form.site_advantage_1_title, body: form.site_advantage_1_body, image: form.site_advantage_1_image },
      { title: form.site_advantage_2_title, body: form.site_advantage_2_body, image: form.site_advantage_2_image },
      { title: form.site_advantage_3_title, body: form.site_advantage_3_body, image: form.site_advantage_3_image },
    ],
    placementsTitle: form.site_placements_title,
    placements: form.site_placements || [],
    reviewsTitle: form.site_reviews_title,
    reviews: form.site_reviews || [],
    stepsTitle: form.site_steps_title,
    steps: [form.site_step_1, form.site_step_2, form.site_step_3],
    contactTitle: form.site_contact_title,
    contactNote: form.site_contact_note,
    copyright: form.site_copyright,
    featuresTitle: form.site_features_title,
    featuresEyebrow: form.site_features_eyebrow,
    featuresBody: form.site_features_body,
    features: form.site_features || [],
    howTitle: form.site_how_title,
    howEyebrow: form.site_how_eyebrow,
    howBody: form.site_how_body,
    howSteps: form.site_how_steps || [],
    interviewTitle: form.site_interview_title,
    interviewEyebrow: form.site_interview_eyebrow,
    interviewBody: form.site_interview_body,
    interviewImage: form.site_interview_image,
    interviewVisualLabel: form.site_interview_visual_label,
    interviewMockTitle: form.site_interview_mock_title,
    interviewMockBody: form.site_interview_mock_body,
    interviewMockPoints: form.site_interview_mock_points || [],
    interviewLiveTitle: form.site_interview_live_title,
    interviewLiveBody: form.site_interview_live_body,
    interviewLivePoints: form.site_interview_live_points || [],
    interviewHighlights: form.site_interview_highlights || [],
  });
  const toast = useToast();
  const [aiBrief, setAiBrief] = useState("");
  const sectionLayout = form.site_section_layouts?.[part] || "classic";
  const setSectionLayout = (layoutId: string) =>
    setForm((current) => ({
      ...current,
      site_section_layouts: { ...(current.site_section_layouts || {}), [part]: layoutId },
    }));
  const homeCountMeta = SECTION_HOME_COUNT_DEFAULTS[part];
  const homeCountValue = Number(
    form.site_section_home_counts?.[part]
      ?? homeCountMeta?.default
      ?? 3,
  );
  const setHomeCount = (value: string) => {
    if (!homeCountMeta) return;
    const next = Math.max(homeCountMeta.min, Math.min(homeCountMeta.max, Number(value) || homeCountMeta.default));
    setForm((current) => ({
      ...current,
      site_section_home_counts: { ...(current.site_section_home_counts || defaultSectionHomeCounts()), [part]: next },
    }));
  };
  const contentPanel = "space-y-4 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80";
  const [uploadingAdvantage, setUploadingAdvantage] = useState<1 | 2 | 3 | null>(null);
  const advantageFileRefs = useRef<Record<1 | 2 | 3, HTMLInputElement | null>>({ 1: null, 2: null, 3: null });
  const aiDraft = useMutation({
    mutationFn: () => institute.campus.homeAiDraft(part, { brief: aiBrief }),
    onSuccess: (res) => {
      const fields = (res.fields || {}) as Record<string, string>;
      setForm((current) => {
        if (part === "reviews") {
          const list = normalizeReviewsList(null, fields);
          return {
            ...current,
            site_reviews_title: String(fields.site_reviews_title ?? current.site_reviews_title),
            site_reviews_intro: String(fields.site_reviews_intro ?? current.site_reviews_intro ?? ""),
            ...(list.length ? { site_reviews: list } : {}),
          };
        }
        if (part === "placements") {
          const list = normalizePlacementsList(null, fields);
          return {
            ...current,
            site_placements_title: String(fields.site_placements_title ?? current.site_placements_title),
            site_placements_intro: String(fields.site_placements_intro ?? current.site_placements_intro ?? ""),
            ...(list.length ? { site_placements: list } : {}),
          };
        }
        if (part === "features") {
          const list = normalizeFeaturesList(null, fields);
          return {
            ...current,
            site_features_title: String(fields.site_features_title ?? current.site_features_title),
            site_features_eyebrow: String(fields.site_features_eyebrow ?? current.site_features_eyebrow),
            site_features_body: String(fields.site_features_body ?? current.site_features_body),
            ...(list.length ? { site_features: list } : {}),
          };
        }
        if (part === "how") {
          const list = normalizeHowStepsList(null, fields);
          return {
            ...current,
            site_how_title: String(fields.site_how_title ?? current.site_how_title),
            site_how_eyebrow: String(fields.site_how_eyebrow ?? current.site_how_eyebrow),
            site_how_body: String(fields.site_how_body ?? current.site_how_body),
            ...(list.length ? { site_how_steps: list } : {}),
          };
        }
        if (part === "interview") {
          const highlights = normalizeInterviewHighlightsList(null, fields);
          return {
            ...current,
            site_interview_title: String(fields.site_interview_title ?? current.site_interview_title),
            site_interview_eyebrow: String(fields.site_interview_eyebrow ?? current.site_interview_eyebrow),
            site_interview_body: String(fields.site_interview_body ?? current.site_interview_body),
            site_interview_visual_label: String(fields.site_interview_visual_label ?? current.site_interview_visual_label),
            site_interview_mock_title: String(fields.site_interview_mock_title ?? current.site_interview_mock_title),
            site_interview_mock_body: String(fields.site_interview_mock_body ?? current.site_interview_mock_body),
            site_interview_live_title: String(fields.site_interview_live_title ?? current.site_interview_live_title),
            site_interview_live_body: String(fields.site_interview_live_body ?? current.site_interview_live_body),
            ...(highlights.length ? { site_interview_highlights: highlights } : {}),
          };
        }
        return { ...current, ...fields };
      });
      toast.success("AI draft applied — review and save.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const uploadAdvantageImage = useMutation({
    mutationFn: async ({ n, file }: { n: 1 | 2 | 3; file: File }) => {
      setUploadingAdvantage(n);
      const row = await institute.campus.uploadMediaLibrary(file, "image");
      return { n, url: String(row.url || "") };
    },
    onSuccess: ({ n, url }) => {
      if (!url) {
        toast.error("Upload succeeded but no image URL was returned.");
        return;
      }
      setForm((current) => ({ ...current, [`site_advantage_${n}_image`]: url }));
      toast.success(`Advantage ${n} image uploaded — save the home page.`);
    },
    onError: (e) => toast.error(errorMessage(e)),
    onSettled: () => setUploadingAdvantage(null),
  });
  return (
    <section className="ax-inst-panel overflow-hidden">
      <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">{partLabel}</h2>
            <p className="mt-0.5 text-sm text-slate-500">
              Edit this section’s content and layout. Blank fields stay empty on the public site.
            </p>
          </div>
          {openUrl ? (
            <a href={openUrl} target="_blank" rel="noreferrer" className={buttonClass("secondary", "sm")}>
              <ExternalLink className="h-3.5 w-3.5" aria-hidden />
              Open {openHost}
            </a>
          ) : null}
        </div>
      </div>
      <div className="space-y-6 p-4 sm:p-5">
          {part !== "look" && part !== "topbar" && part !== "menu" && part !== "about" && (
            <fieldset className="space-y-3 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
              <legend className="px-1 text-sm font-semibold text-slate-900">{partLabel} layout</legend>
              <p className="text-xs text-slate-500">
                Arrangement for this section only — not a whole-page theme. Other home sections keep their own layout.
              </p>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
                {sectionLayoutsFor(part).map((layout) => {
                  const selected = sectionLayout === layout.id;
                  return (
                    <button
                      key={layout.id}
                      type="button"
                      onClick={() => setSectionLayout(layout.id)}
                      className={cx(
                        "rounded-lg border px-3 py-2 text-left text-sm transition",
                        selected ? "border-slate-900 bg-white shadow-sm" : "border-slate-200 bg-white hover:border-slate-300",
                      )}
                    >
                      <LayoutSketch id={layout.id} section={part} />
                      <span className="mt-2 block font-medium text-slate-900">{layout.label}</span>
                      <span className="mt-0.5 block text-[11px] leading-snug text-slate-500">{layout.detail}</span>
                    </button>
                  );
                })}
              </div>
            </fieldset>
          )}
          {part !== "topbar" && part !== "menu" && (
          <fieldset className="space-y-3 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
            <legend className="px-1 text-sm font-semibold text-slate-900">Draft with AI</legend>
            <p className="text-xs text-slate-500">
              Optional brief for this section. AI fills the editable fields below — review before saving.
            </p>
            <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
              <TextArea
                label="Brief"
                rows={2}
                value={aiBrief}
                onChange={setAiBrief}
                placeholder={
                  part === "contact"
                    ? "e.g. Friendly admissions desk, Mon–Sat 10am–6pm, reply within one day…"
                    : `Write ${partLabel.toLowerCase()} copy for this campus…`
                }
              />
              <Button type="button" variant="secondary" size="sm" loading={aiDraft.isPending} onClick={() => aiDraft.mutate()}>
                <Sparkles className="h-4 w-4" aria-hidden /> Draft with AI
              </Button>
            </div>
          </fieldset>
          )}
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
                const selected = form.frontend_theme === theme.id;
                return (
                  <button
                    key={theme.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => onThemeChange(theme.id, "")}
                    className={selected ? "overflow-hidden rounded-xl bg-white text-left ring-2 ring-slate-900" : "overflow-hidden rounded-xl bg-white text-left ring-1 ring-slate-200 hover:ring-slate-300"}
                  >
                    <span className="block h-8" style={{ backgroundColor: theme.swatch }} aria-hidden />
                    <span className="block px-3 py-2 text-sm font-medium text-slate-900">
                      {theme.label}
                      {selected && form.frontend_accent ? (
                        <span className="ml-1.5 text-xs font-normal text-slate-500">+ custom</span>
                      ) : null}
                    </span>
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
                  value={form.frontend_accent}
                  onChange={(e) => {
                    const raw = e.target.value.trim();
                    if (raw === "") {
                      onThemeChange(form.frontend_theme, "");
                      return;
                    }
                    const next = normalizeAccentHex(raw);
                    if (next) onThemeChange(form.frontend_theme, next);
                  }}
                  maxLength={7}
                  spellCheck={false}
                  className="w-28 rounded-lg border border-slate-200 px-2.5 py-2 font-mono text-sm text-slate-800"
                  placeholder={instituteTheme(form.frontend_theme).swatch}
                  aria-label="Custom colour hex"
                />
                {form.frontend_accent ? (
                  <button
                    type="button"
                    className="text-xs font-medium text-slate-700 underline-offset-2 hover:underline"
                    onClick={() => onThemeChange(form.frontend_theme, "")}
                  >
                    Use palette
                  </button>
                ) : null}
              </label>
              <p className="mt-2 text-xs text-slate-500">
                Leave custom blank to use the palette. Save to publish on the public site.
              </p>
              <div
                className="mt-3 flex h-10 overflow-hidden rounded-lg ring-1 ring-slate-200"
                aria-hidden
              >
                {themePreviewStops(form.frontend_theme, form.frontend_accent).map((color, i) => (
                  <span key={i} className="flex-1" style={{ backgroundColor: color }} />
                ))}
              </div>
            </div>
          </fieldset>
          <fieldset>
            <legend className="text-sm font-semibold text-slate-900">Page chrome</legend>
            <p className="mb-2 mt-1 text-xs text-slate-500">
              Theme and accent apply site-wide. Section layouts (classic / split / editorial / spotlight / studio) are chosen per home section in the side nav — not as one whole-page theme.
            </p>
            <p className="text-xs text-slate-500">
              Optional header/footer shell default:{" "}
              <select
                className="ml-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-xs text-slate-800"
                value={form.site_layout}
                onChange={(e) => setForm((current) => ({ ...current, site_layout: e.target.value }))}
              >
                {SITE_LAYOUTS.map((layout) => (
                  <option key={layout.id} value={layout.id}>{layout.label}</option>
                ))}
              </select>
            </p>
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
                value={
                  ["/login", "/register", "/contact", "/courses"].includes(form.site_cta_url)
                    ? form.site_cta_url
                    : form.site_cta_url
                      ? "custom"
                      : "/login"
                }
                onChange={(value) => setForm((current) => ({
                  ...current,
                  site_cta_url: value === "custom" ? (current.site_cta_url.startsWith("http") ? current.site_cta_url : "https://") : value,
                }))}
                options={[
                  { value: "/login", label: "Sign in page" },
                  { value: "/register", label: "Create a student account" },
                  { value: "/contact", label: "Contact page" },
                  { value: "/courses", label: "Courses page" },
                  { value: "custom", label: "Another website" },
                ]}
              />
            </div>
            {form.site_cta_url !== "" && !["/login", "/register", "/contact", "/courses"].includes(form.site_cta_url) && (
              <TextInput
                label="Website address"
                value={form.site_cta_url}
                onChange={set("site_cta_url")}
                maxLength={512}
                placeholder="https://college.edu.in/admissions"
                hint="Use a full https:// address, or an in-app path like /contact."
              />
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
                  hint="https address or a site path like /gallery/campus-facade.jpg. Save the home page settings to apply a typed address."
                />
              </div>
            </div>
          </fieldset>}

          {part === "courses" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Courses content</legend>
            <p className="text-xs text-slate-500">
              Home shows live published courses. Edit heading/intro and how many appear here, then{" "}
              <Link className="font-medium text-sky-700 hover:underline" to="/institute/courses">manage courses</Link>.
            </p>
            <Select
              label={homeCountMeta?.label || "Courses on home"}
              value={String(homeCountValue)}
              onChange={setHomeCount}
              options={Array.from({ length: (homeCountMeta?.max || 12) - (homeCountMeta?.min || 1) + 1 }, (_, i) => {
                const n = (homeCountMeta?.min || 1) + i;
                return { value: String(n), label: `${n} course${n === 1 ? "" : "s"}` };
              })}
              hint="Spotlight layout still caps featured cards visually; this sets the catalogue slice on home."
            />
            <TextInput label="Courses heading" value={form.site_courses_title} onChange={set("site_courses_title")} maxLength={80} placeholder={preview.coursesTitle || "Our courses"} />
            <TextArea label="Courses intro" rows={3} value={form.site_courses_intro} onChange={set("site_courses_intro")} maxLength={400} placeholder={preview.coursesIntro || "Short line under the heading"} />
          </fieldset>}

          {part === "gallery" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Gallery content</legend>
            <p className="text-xs text-slate-500">
              Upload images under{" "}
              <Link className="font-medium text-sky-700 hover:underline" to="/institute/media">Media & Gallery</Link>
              . Empty id list = latest public assets.
            </p>
            <Select
              label={homeCountMeta?.label || "Photos on home"}
              value={String(homeCountValue)}
              onChange={setHomeCount}
              options={Array.from({ length: (homeCountMeta?.max || 24) - (homeCountMeta?.min || 1) + 1 }, (_, i) => {
                const n = (homeCountMeta?.min || 1) + i;
                return { value: String(n), label: `${n} photo${n === 1 ? "" : "s"}` };
              })}
            />
            <TextInput label="Gallery heading" value={form.site_gallery_title} onChange={set("site_gallery_title")} maxLength={80} placeholder={preview.galleryTitle || "Campus gallery"} />
            <TextArea label="Gallery intro" rows={3} value={form.site_gallery_intro} onChange={set("site_gallery_intro")} maxLength={400} placeholder="Optional line under the heading" />
            <TextArea
              label="Home gallery asset ids (optional, one per line)"
              rows={4}
              value={(form.site_gallery_item_ids || []).join("\n")}
              onChange={(v) => setForm((c) => ({
                ...c,
                site_gallery_item_ids: v.split(/\r?\n/).map((s) => s.trim()).filter(Boolean).slice(0, 48),
              }))}
              hint="Paste media asset ids from Media & Gallery. Order is kept; count above still caps the strip."
            />
          </fieldset>}

          {part === "features" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Features page</legend>
            <p className="text-xs text-slate-500">
              Public page at /features. The same content also appears on the home Features band when that section is On. Empty cards stay hidden.
            </p>
            <Select
              label={homeCountMeta?.label || "Features on home"}
              value={String(homeCountValue)}
              onChange={setHomeCount}
              options={Array.from({ length: (homeCountMeta?.max || 12) - (homeCountMeta?.min || 1) + 1 }, (_, i) => {
                const n = (homeCountMeta?.min || 1) + i;
                return { value: String(n), label: `${n} feature${n === 1 ? "" : "s"}` };
              })}
            />
            <div className="grid gap-3 sm:grid-cols-2">
              <TextInput
                label="Eyebrow"
                value={form.site_features_eyebrow}
                onChange={set("site_features_eyebrow")}
                maxLength={40}
                placeholder="Features"
                hint="Small label above the heading."
              />
              <TextInput
                label="Heading"
                value={form.site_features_title}
                onChange={set("site_features_title")}
                maxLength={80}
                placeholder="Everything you need to land your next job"
              />
            </div>
            <TextArea
              label="Intro"
              rows={3}
              value={form.site_features_body}
              onChange={set("site_features_body")}
              maxLength={400}
              placeholder="Short line under the heading"
              hint={`${form.site_features_body.length}/400`}
            />
            {(form.site_features || []).map((row, index) => {
              const updateFeature = (patch: Partial<CampusFeature>) => {
                setForm((current) => {
                  const list = [...(current.site_features || [])];
                  list[index] = { ...list[index], ...patch };
                  return { ...current, site_features: list };
                });
              };
              return (
                <div key={index} className="space-y-3 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Feature {index + 1}</p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => setForm((current) => ({
                        ...current,
                        site_features: (current.site_features || []).filter((_, i) => i !== index),
                      }))}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden /> Remove
                    </Button>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-[10rem_minmax(0,1fr)]">
                    <Select
                      label="Icon"
                      value={row.icon || "bot"}
                      onChange={(v) => updateFeature({ icon: v })}
                      options={FEATURE_ICON_OPTIONS.map((o) => ({ value: o.value, label: o.label }))}
                    />
                    <TextInput
                      label="Title"
                      value={row.title}
                      onChange={(v) => updateFeature({ title: v })}
                      maxLength={80}
                      placeholder="AI Job Discovery"
                    />
                  </div>
                  <TextArea
                    label="Detail"
                    rows={2}
                    value={row.body}
                    onChange={(v) => updateFeature({ body: v })}
                    maxLength={240}
                    placeholder="One or two sentences about this feature"
                  />
                </div>
              );
            })}
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={(form.site_features || []).length >= 12}
              onClick={() => setForm((current) => ({
                ...current,
                site_features: [...(current.site_features || []), emptyFeature()],
              }))}
            >
              <Plus className="h-4 w-4" aria-hidden /> Add feature
            </Button>
          </fieldset>}

          {part === "how" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">How it works page</legend>
            <p className="text-xs text-slate-500">
              Public page at /how. The same steps also appear on the home process band when that section is On. Empty steps stay hidden.
            </p>
            <Select
              label={homeCountMeta?.label || "How steps on home"}
              value={String(homeCountValue)}
              onChange={setHomeCount}
              options={Array.from({ length: (homeCountMeta?.max || 8) - (homeCountMeta?.min || 1) + 1 }, (_, i) => {
                const n = (homeCountMeta?.min || 1) + i;
                return { value: String(n), label: `${n} step${n === 1 ? "" : "s"}` };
              })}
            />
            <div className="grid gap-3 sm:grid-cols-2">
              <TextInput
                label="Eyebrow"
                value={form.site_how_eyebrow}
                onChange={set("site_how_eyebrow")}
                maxLength={40}
                placeholder="Process"
                hint="Small label above the heading."
              />
              <TextInput
                label="Heading"
                value={form.site_how_title}
                onChange={set("site_how_title")}
                maxLength={80}
                placeholder="How it works"
              />
            </div>
            <TextArea
              label="Intro"
              rows={3}
              value={form.site_how_body}
              onChange={set("site_how_body")}
              maxLength={400}
              placeholder="Short line under the heading"
              hint={`${form.site_how_body.length}/400`}
            />
            {(form.site_how_steps || []).map((row, index) => {
              const updateStep = (patch: Partial<CampusHowStep>) => {
                setForm((current) => {
                  const list = [...(current.site_how_steps || [])];
                  list[index] = { ...list[index], ...patch };
                  return { ...current, site_how_steps: list };
                });
              };
              return (
                <div key={index} className="space-y-3 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Step {index + 1}</p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => setForm((current) => ({
                        ...current,
                        site_how_steps: (current.site_how_steps || []).filter((_, i) => i !== index),
                      }))}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden /> Remove
                    </Button>
                  </div>
                  <div className="flex flex-wrap items-start gap-3">
                    <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-slate-100 ring-1 ring-slate-200">
                      {row.image ? (
                        <img src={row.image} alt="" className="h-full w-full object-cover" />
                      ) : (
                        <Sparkles className="h-6 w-6 text-slate-400" aria-hidden />
                      )}
                    </div>
                    <div className="min-w-0 flex-1 space-y-2">
                      <input
                        type="file"
                        accept="image/png,image/jpeg,image/webp,image/gif"
                        className="sr-only"
                        id={`how-step-image-${index}`}
                        onChange={(e) => {
                          const file = e.target.files?.[0];
                          if (!file) return;
                          void institute.campus.uploadMediaLibrary(file, "image").then((asset) => {
                            const url = String(asset.url || "");
                            if (url) updateStep({ image: url });
                            else toast.error("Upload succeeded but no image URL was returned.");
                          }).catch((err) => toast.error(errorMessage(err)));
                          e.target.value = "";
                        }}
                      />
                      <div className="flex flex-wrap gap-2">
                        <Button type="button" variant="secondary" size="sm" onClick={() => document.getElementById(`how-step-image-${index}`)?.click()}>
                          <Upload className="h-4 w-4" aria-hidden /> {row.image ? "Replace image" : "Upload image"}
                        </Button>
                        {row.image ? (
                          <Button type="button" variant="ghost" size="sm" onClick={() => updateStep({ image: "" })}>
                            Remove image
                          </Button>
                        ) : null}
                      </div>
                      <TextInput
                        label="Image URL"
                        value={row.image.startsWith("/api/") ? "" : row.image}
                        onChange={(v) => updateStep({ image: v })}
                        maxLength={512}
                        placeholder="https://… or upload above"
                        hint={row.image.startsWith("/api/") ? "Using uploaded media file." : undefined}
                      />
                    </div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-[10rem_minmax(0,1fr)]">
                    <Select
                      label="Icon"
                      value={row.icon || "bot"}
                      onChange={(v) => updateStep({ icon: v })}
                      options={FEATURE_ICON_OPTIONS.map((o) => ({ value: o.value, label: o.label }))}
                    />
                    <TextInput
                      label="Title"
                      value={row.title}
                      onChange={(v) => updateStep({ title: v })}
                      maxLength={80}
                      placeholder="Build your profile"
                    />
                  </div>
                  <TextArea
                    label="Detail"
                    rows={2}
                    value={row.body}
                    onChange={(v) => updateStep({ body: v })}
                    maxLength={240}
                    placeholder="One or two sentences for this step"
                  />
                </div>
              );
            })}
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={(form.site_how_steps || []).length >= 8}
              onClick={() => setForm((current) => ({
                ...current,
                site_how_steps: [...(current.site_how_steps || []), emptyHowStep()],
              }))}
            >
              <Plus className="h-4 w-4" aria-hidden /> Add step
            </Button>
          </fieldset>}

          {part === "interview" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Interviews page</legend>
            <p className="text-xs text-slate-500">
              Public page at /interviews. The same content also appears on the home interview band when that section is On. Leave a block blank to hide it.
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              <TextInput
                label="Eyebrow"
                value={form.site_interview_eyebrow}
                onChange={set("site_interview_eyebrow")}
                maxLength={40}
                placeholder="Interview Prep"
              />
              <TextInput
                label="Heading"
                value={form.site_interview_title}
                onChange={set("site_interview_title")}
                maxLength={80}
                placeholder="Mock interviews & live coaching"
              />
            </div>
            <TextArea
              label="Intro"
              rows={3}
              value={form.site_interview_body}
              onChange={set("site_interview_body")}
              maxLength={400}
              placeholder="Practice before callbacks, then get live support when the real interview starts."
              hint={`${form.site_interview_body.length}/400`}
            />
            <div className="space-y-3 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Visual</p>
              <div className="flex flex-wrap items-start gap-3">
                <div className="flex h-20 w-32 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-slate-100 ring-1 ring-slate-200">
                  {form.site_interview_image ? (
                    <img src={form.site_interview_image} alt="" className="h-full w-full object-cover" />
                  ) : (
                    <Sparkles className="h-6 w-6 text-slate-400" aria-hidden />
                  )}
                </div>
                <div className="min-w-0 flex-1 space-y-2">
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp,image/gif"
                    className="sr-only"
                    id="interview-image-upload"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      if (!file) return;
                      void institute.campus.uploadMediaLibrary(file, "image").then((asset) => {
                        const url = String(asset.url || "");
                        if (url) setForm((current) => ({ ...current, site_interview_image: url }));
                        else toast.error("Upload succeeded but no image URL was returned.");
                      }).catch((err) => toast.error(errorMessage(err)));
                      e.target.value = "";
                    }}
                  />
                  <div className="flex flex-wrap gap-2">
                    <Button type="button" variant="secondary" size="sm" onClick={() => document.getElementById("interview-image-upload")?.click()}>
                      <Upload className="h-4 w-4" aria-hidden /> {form.site_interview_image ? "Replace image" : "Upload image"}
                    </Button>
                    {form.site_interview_image ? (
                      <Button type="button" variant="ghost" size="sm" onClick={() => setForm((current) => ({ ...current, site_interview_image: "" }))}>
                        Remove image
                      </Button>
                    ) : null}
                  </div>
                  <TextInput
                    label="Image URL"
                    value={form.site_interview_image.startsWith("/api/") ? "" : form.site_interview_image}
                    onChange={set("site_interview_image")}
                    maxLength={512}
                    placeholder="https://… or upload above"
                    hint={form.site_interview_image.startsWith("/api/") ? "Using uploaded media file." : undefined}
                  />
                  <TextInput
                    label="Visual label"
                    value={form.site_interview_visual_label}
                    onChange={set("site_interview_visual_label")}
                    maxLength={60}
                    placeholder="Interview workspace"
                  />
                </div>
              </div>
            </div>
            <div className="space-y-3 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Mock card</p>
              <TextInput label="Title" value={form.site_interview_mock_title} onChange={set("site_interview_mock_title")} maxLength={80} placeholder="Mock interviews" />
              <TextArea label="Detail" rows={2} value={form.site_interview_mock_body} onChange={set("site_interview_mock_body")} maxLength={240} placeholder="Role-based practice rounds with AI questions…" />
              <TextArea
                label="Bullet points"
                rows={4}
                value={(form.site_interview_mock_points || []).join("\n")}
                onChange={(v) => setForm((current) => ({ ...current, site_interview_mock_points: normalizeInterviewPoints(v) }))}
                placeholder={"One point per line\nJob-specific question sets\nAnswer feedback"}
                hint="Up to 8 points."
              />
            </div>
            <div className="space-y-3 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Live card</p>
              <TextInput label="Title" value={form.site_interview_live_title} onChange={set("site_interview_live_title")} maxLength={80} placeholder="Live interview coaching" />
              <TextArea label="Detail" rows={2} value={form.site_interview_live_body} onChange={set("site_interview_live_body")} maxLength={240} placeholder="Real-time coaching while you interview…" />
              <TextArea
                label="Bullet points"
                rows={4}
                value={(form.site_interview_live_points || []).join("\n")}
                onChange={(v) => setForm((current) => ({ ...current, site_interview_live_points: normalizeInterviewPoints(v) }))}
                placeholder={"One point per line\nLive prompts during the call\nSTAR-style answer cues"}
                hint="Up to 8 points."
              />
            </div>
            <div className="space-y-3">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Highlight rail</p>
              {(form.site_interview_highlights || []).map((row, index) => {
                const updateHighlight = (patch: Partial<CampusInterviewHighlight>) => {
                  setForm((current) => {
                    const list = [...(current.site_interview_highlights || [])];
                    list[index] = { ...list[index], ...patch };
                    return { ...current, site_interview_highlights: list };
                  });
                };
                return (
                  <div key={index} className="space-y-3 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Highlight {index + 1}</p>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => setForm((current) => ({
                          ...current,
                          site_interview_highlights: (current.site_interview_highlights || []).filter((_, i) => i !== index),
                        }))}
                      >
                        <Trash2 className="h-4 w-4" aria-hidden /> Remove
                      </Button>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-[8rem_minmax(0,1fr)]">
                      <TextInput label="Label" value={row.label} onChange={(v) => updateHighlight({ label: v })} maxLength={40} placeholder="Before" />
                      <TextInput label="Text" value={row.text} onChange={(v) => updateHighlight({ text: v })} maxLength={120} placeholder="Mock rounds for the exact role" />
                    </div>
                  </div>
                );
              })}
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={(form.site_interview_highlights || []).length >= 6}
                onClick={() => setForm((current) => ({
                  ...current,
                  site_interview_highlights: [...(current.site_interview_highlights || []), emptyInterviewHighlight()],
                }))}
              >
                <Plus className="h-4 w-4" aria-hidden /> Add highlight
              </Button>
            </div>
          </fieldset>}

          {part === "advantage" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Advantages page</legend>
            <p className="text-xs text-slate-500">
              Public page at /advantages. The same points also appear on the home Advantages band when that section is On. Leave points blank to hide them.
            </p>
            <Select
              label={homeCountMeta?.label || "Advantage points on home"}
              value={String(homeCountValue)}
              onChange={setHomeCount}
              options={[1, 2, 3].map((n) => ({ value: String(n), label: `${n} point${n === 1 ? "" : "s"}` }))}
            />
            <TextInput label="Advantage heading" value={form.site_advantages_title} onChange={set("site_advantages_title")} maxLength={80} placeholder="Why students choose us" />
            <TextArea
              label="Page intro"
              rows={3}
              value={form.site_advantages_body || ""}
              onChange={set("site_advantages_body")}
              maxLength={400}
              placeholder="Short intro under the heading on /advantages"
              hint={`${(form.site_advantages_body || "").length}/400`}
            />
            {([1, 2, 3] as const).map((n) => {
              const imageKey = `site_advantage_${n}_image` as const;
              const imageUrl = form[imageKey] || "";
              return (
                <div key={n} className="space-y-3 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Point {n}</p>
                  <div className="flex flex-wrap items-start gap-3">
                    <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-slate-100 ring-1 ring-slate-200">
                      {imageUrl ? (
                        <img src={imageUrl} alt="" className="h-full w-full object-cover" />
                      ) : (
                        <Sparkles className="h-6 w-6 text-slate-400" aria-hidden />
                      )}
                    </div>
                    <div className="min-w-0 flex-1 space-y-2">
                      <input
                        ref={(el) => { advantageFileRefs.current[n] = el; }}
                        type="file"
                        accept="image/png,image/jpeg,image/webp,image/gif"
                        className="sr-only"
                        aria-label={`Upload advantage ${n} image`}
                        onChange={(e) => {
                          const file = e.target.files?.[0];
                          if (file) uploadAdvantageImage.mutate({ n, file });
                          e.target.value = "";
                        }}
                      />
                      <div className="flex flex-wrap gap-2">
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          loading={uploadingAdvantage === n}
                          onClick={() => advantageFileRefs.current[n]?.click()}
                        >
                          <Upload className="h-4 w-4" aria-hidden /> {imageUrl ? "Replace image" : "Upload image"}
                        </Button>
                        {imageUrl ? (
                          <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            onClick={() => setForm((current) => ({ ...current, [imageKey]: "" }))}
                          >
                            <Trash2 className="h-4 w-4" aria-hidden /> Remove
                          </Button>
                        ) : null}
                      </div>
                      <TextInput
                        label={`Advantage ${n} image URL`}
                        value={imageUrl.startsWith("/api/") ? "" : imageUrl}
                        onChange={(v) => setForm((current) => ({ ...current, [imageKey]: v }))}
                        maxLength={512}
                        placeholder="https://… or upload above"
                        hint={imageUrl.startsWith("/api/") ? "Using uploaded media file." : "Optional https address if you prefer not to upload."}
                      />
                    </div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-[minmax(0,12rem)_1fr]">
                    <TextInput label={`Advantage ${n} title`} value={form[`site_advantage_${n}_title`]} onChange={set(`site_advantage_${n}_title`)} maxLength={60} placeholder={`Point ${n}`} />
                    <TextInput label={`Advantage ${n} text`} value={form[`site_advantage_${n}_body`]} onChange={set(`site_advantage_${n}_body`)} maxLength={180} placeholder="Short supporting line" />
                  </div>
                </div>
              );
            })}
          </fieldset>}

          {part === "placements" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Placements page</legend>
            <p className="text-xs text-slate-500">
              Public page at /placements. The same list can appear on the home Placements band when that section is On. Empty rows stay hidden.
            </p>
            <Select
              label={homeCountMeta?.label || "Placements on home"}
              value={String(homeCountValue)}
              onChange={setHomeCount}
              options={Array.from({ length: (homeCountMeta?.max || 24) - (homeCountMeta?.min || 1) + 1 }, (_, i) => {
                const n = (homeCountMeta?.min || 1) + i;
                return { value: String(n), label: `${n} placement${n === 1 ? "" : "s"}` };
              })}
            />
            <TextInput label="Placements heading" value={form.site_placements_title} onChange={set("site_placements_title")} maxLength={80} placeholder="Recent placements" />
            <TextArea
              label="Page intro"
              rows={3}
              value={form.site_placements_intro || ""}
              onChange={set("site_placements_intro")}
              maxLength={400}
              placeholder="Short intro under the heading on /placements"
              hint={`${(form.site_placements_intro || "").length}/400`}
            />
            {(form.site_placements || []).map((row, index) => {
              const updatePlacement = (patch: Partial<CampusPlacement>) => {
                setForm((current) => {
                  const list = [...(current.site_placements || [])];
                  list[index] = { ...list[index], ...patch };
                  return { ...current, site_placements: list };
                });
              };
              return (
                <div key={index} className="space-y-3 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Placement {index + 1}</p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => setForm((current) => ({
                        ...current,
                        site_placements: (current.site_placements || []).filter((_, i) => i !== index),
                      }))}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden /> Remove
                    </Button>
                  </div>
                  <div className="flex flex-wrap items-start gap-3">
                    <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-full bg-slate-100 ring-1 ring-slate-200">
                      {row.photo ? (
                        <img src={row.photo} alt="" className="h-full w-full object-cover" />
                      ) : (
                        <Users className="h-6 w-6 text-slate-400" aria-hidden />
                      )}
                    </div>
                    <div className="min-w-0 flex-1 space-y-2">
                      <input
                        type="file"
                        accept="image/png,image/jpeg,image/webp,image/gif"
                        className="sr-only"
                        id={`placement-photo-${index}`}
                        onChange={(e) => {
                          const file = e.target.files?.[0];
                          if (!file) return;
                          void institute.campus.uploadMediaLibrary(file, "image").then((asset) => {
                            const url = String(asset.url || "");
                            if (url) updatePlacement({ photo: url });
                            else toast.error("Upload succeeded but no image URL was returned.");
                          }).catch((err) => toast.error(errorMessage(err)));
                          e.target.value = "";
                        }}
                      />
                      <div className="flex flex-wrap gap-2">
                        <Button type="button" variant="secondary" size="sm" onClick={() => document.getElementById(`placement-photo-${index}`)?.click()}>
                          <Upload className="h-4 w-4" aria-hidden /> {row.photo ? "Replace photo" : "Upload photo"}
                        </Button>
                        {row.photo ? (
                          <Button type="button" variant="ghost" size="sm" onClick={() => updatePlacement({ photo: "" })}>
                            Remove photo
                          </Button>
                        ) : null}
                      </div>
                      <TextInput
                        label="Photo URL"
                        value={row.photo.startsWith("/api/") ? "" : row.photo}
                        onChange={(v) => updatePlacement({ photo: v })}
                        maxLength={512}
                        placeholder="https://… or upload above"
                        hint={row.photo.startsWith("/api/") ? "Using uploaded media file." : undefined}
                      />
                    </div>
                  </div>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <TextInput label="Name" value={row.name} onChange={(v) => updatePlacement({ name: v })} maxLength={80} placeholder="Student name" />
                    <TextInput label="Designation" value={row.designation} onChange={(v) => updatePlacement({ designation: v })} maxLength={80} placeholder="Software engineer" />
                    <TextInput label="Company name" value={row.company} onChange={(v) => updatePlacement({ company: v })} maxLength={80} placeholder="Company" />
                    <TextInput label="Location" value={row.location} onChange={(v) => updatePlacement({ location: v })} maxLength={80} placeholder="Bengaluru" />
                    <TextInput label="Package" value={row.package} onChange={(v) => updatePlacement({ package: v })} maxLength={40} placeholder="12 LPA" />
                  </div>
                </div>
              );
            })}
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={(form.site_placements || []).length >= 48}
              onClick={() => setForm((current) => ({
                ...current,
                site_placements: [...(current.site_placements || []), emptyPlacement()],
              }))}
            >
              <Plus className="h-4 w-4" aria-hidden /> Add placement
            </Button>
          </fieldset>}

          {part === "reviews" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Testimonials page</legend>
            <p className="text-xs text-slate-500">
              Public page at /testimonials. The same quotes can appear on the home Reviews band when that section is On. Empty rows stay hidden.
            </p>
            <Select
              label={homeCountMeta?.label || "Reviews on home"}
              value={String(homeCountValue)}
              onChange={setHomeCount}
              options={Array.from({ length: (homeCountMeta?.max || 24) - (homeCountMeta?.min || 1) + 1 }, (_, i) => {
                const n = (homeCountMeta?.min || 1) + i;
                return { value: String(n), label: `${n} review${n === 1 ? "" : "s"}` };
              })}
            />
            <TextInput label="Testimonials heading" value={form.site_reviews_title} onChange={set("site_reviews_title")} maxLength={80} placeholder="What students say" />
            <TextArea
              label="Page intro"
              rows={3}
              value={form.site_reviews_intro || ""}
              onChange={set("site_reviews_intro")}
              maxLength={400}
              placeholder="Short intro under the heading on /testimonials"
              hint={`${(form.site_reviews_intro || "").length}/400`}
            />
            {(form.site_reviews || []).map((row, index) => {
              const updateReview = (patch: Partial<CampusReview>) => {
                setForm((current) => {
                  const list = [...(current.site_reviews || [])];
                  list[index] = { ...list[index], ...patch };
                  return { ...current, site_reviews: list };
                });
              };
              return (
                <div key={index} className="space-y-3 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Review {index + 1}</p>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => setForm((current) => ({
                        ...current,
                        site_reviews: (current.site_reviews || []).filter((_, i) => i !== index),
                      }))}
                    >
                      <Trash2 className="h-4 w-4" aria-hidden /> Remove
                    </Button>
                  </div>
                  <div className="flex flex-wrap items-start gap-3">
                    <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-full bg-slate-100 ring-1 ring-slate-200">
                      {row.photo ? (
                        <img src={row.photo} alt="" className="h-full w-full object-cover" />
                      ) : (
                        <Users className="h-6 w-6 text-slate-400" aria-hidden />
                      )}
                    </div>
                    <div className="min-w-0 flex-1 space-y-2">
                      <input
                        type="file"
                        accept="image/png,image/jpeg,image/webp,image/gif"
                        className="sr-only"
                        id={`review-photo-${index}`}
                        onChange={(e) => {
                          const file = e.target.files?.[0];
                          if (!file) return;
                          void institute.campus.uploadMediaLibrary(file, "image").then((asset) => {
                            const url = String(asset.url || "");
                            if (url) updateReview({ photo: url });
                            else toast.error("Upload succeeded but no image URL was returned.");
                          }).catch((err) => toast.error(errorMessage(err)));
                          e.target.value = "";
                        }}
                      />
                      <div className="flex flex-wrap gap-2">
                        <Button type="button" variant="secondary" size="sm" onClick={() => document.getElementById(`review-photo-${index}`)?.click()}>
                          <Upload className="h-4 w-4" aria-hidden /> {row.photo ? "Replace photo" : "Upload photo"}
                        </Button>
                        {row.photo ? (
                          <Button type="button" variant="ghost" size="sm" onClick={() => updateReview({ photo: "" })}>
                            Remove photo
                          </Button>
                        ) : null}
                      </div>
                      <TextInput
                        label="Photo URL"
                        value={row.photo.startsWith("/api/") ? "" : row.photo}
                        onChange={(v) => updateReview({ photo: v })}
                        maxLength={512}
                        placeholder="https://… or upload above"
                        hint={row.photo.startsWith("/api/") ? "Using uploaded media file." : undefined}
                      />
                    </div>
                  </div>
                  <TextArea label="Quote" rows={3} value={row.quote} onChange={(v) => updateReview({ quote: v })} maxLength={400} placeholder="What they said" />
                  <div className="grid gap-3 sm:grid-cols-2">
                    <TextInput label="Name" value={row.name} onChange={(v) => updateReview({ name: v })} maxLength={80} placeholder="Student name" />
                    <TextInput label="Detail" value={row.detail} onChange={(v) => updateReview({ detail: v })} maxLength={120} placeholder="Course or batch" />
                  </div>
                </div>
              );
            })}
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={(form.site_reviews || []).length >= 48}
              onClick={() => setForm((current) => ({
                ...current,
                site_reviews: [...(current.site_reviews || []), emptyReview()],
              }))}
            >
              <Plus className="h-4 w-4" aria-hidden /> Add review
            </Button>
          </fieldset>}

          {part === "join" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Join content</legend>
            <p className="text-xs text-slate-500">Leave steps blank to hide this section on the public site.</p>
            <JoinRedirectNote />
            <Select
              label={homeCountMeta?.label || "Steps on home"}
              value={String(homeCountValue)}
              onChange={setHomeCount}
              options={[1, 2, 3].map((n) => ({ value: String(n), label: `${n} step${n === 1 ? "" : "s"}` }))}
            />
            <TextInput label="Join heading" value={form.site_steps_title} onChange={set("site_steps_title")} maxLength={80} placeholder="How to join" />
            {([1, 2, 3] as const).map((n) => (
              <TextInput key={n} label={`Step ${n}`} value={form[`site_step_${n}`]} onChange={set(`site_step_${n}`)} maxLength={180} placeholder={`Step ${n}`} />
            ))}
          </fieldset>}

          {part === "contact" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Contact content</legend>
            <p className="text-xs text-slate-500">
              Shown on the home Contact block and the public /contact page. Leave a field blank to hide it.
            </p>
            <TextInput
              label="Heading"
              value={form.site_contact_title}
              onChange={set("site_contact_title")}
              maxLength={80}
              placeholder={preview.contactTitle || "Contact"}
            />
            <TextArea
              label="Intro note"
              rows={3}
              value={form.site_contact_note}
              onChange={set("site_contact_note")}
              maxLength={400}
              placeholder="How students can reach the campus team"
              hint={`${form.site_contact_note.length}/400`}
            />
            <div className="grid gap-3 sm:grid-cols-2">
              <TextInput
                label="Public email"
                type="email"
                value={form.site_contact_email}
                onChange={set("site_contact_email")}
                maxLength={320}
                placeholder={form.support_email || "admissions@campus.edu"}
                hint={form.support_email && !form.site_contact_email ? `Falls back to brand support email (${form.support_email}).` : "Shown on the public site."}
              />
              <TextInput
                label="Public phone"
                type="tel"
                value={form.site_contact_phone}
                onChange={set("site_contact_phone")}
                maxLength={40}
                placeholder="+91 98765 43210"
              />
            </div>
            <TextArea
              label="Address"
              rows={2}
              value={form.site_contact_address}
              onChange={set("site_contact_address")}
              maxLength={240}
              placeholder="Building, street, city, PIN"
              hint="Used when no Campus OS Locations exist. Add multiple branches under Locations — the public site shows 1 card for one branch, or a grid for many."
            />
            <div className="grid gap-3 sm:grid-cols-2">
              <TextInput
                label="Office hours"
                value={form.site_contact_hours}
                onChange={set("site_contact_hours")}
                maxLength={120}
                placeholder="Mon–Sat · 10:00–18:00"
              />
              <TextInput
                label="Button label"
                value={form.site_contact_cta_label}
                onChange={set("site_contact_cta_label")}
                maxLength={40}
                placeholder="Send a message"
                hint="Home Contact button. Leave blank for “Send a message”."
              />
            </div>
            <TextInput
              label="Map link"
              value={form.site_contact_map_url}
              onChange={set("site_contact_map_url")}
              maxLength={512}
              placeholder="https://maps.google.com/…"
              hint="Optional https link. Address becomes clickable when set."
            />
          </fieldset>}

          {part === "footer" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Footer content</legend>
            <TextInput label="Copyright" value={form.site_copyright} onChange={set("site_copyright")} maxLength={160} placeholder={preview.copyright} hint="Leave blank for the year and campus name. Powered by applyxai.com stays at the end." />
          </fieldset>}

          {part === "topbar" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Top bar</legend>
            <p className="text-xs text-slate-500">
              Slim strip above the main header. Contact lines reuse Contact section values when enabled.
            </p>
            <Toggle
              label="Show top bar"
              checked={form.site_topbar_enabled !== false}
              onChange={(value) => setForm((current) => ({ ...current, site_topbar_enabled: value }))}
            />
            <TextInput
              label="Note"
              value={form.site_topbar_note}
              onChange={set("site_topbar_note")}
              maxLength={160}
              placeholder={`${campusName} — admissions open`}
              hint="Short line on the left. Leave blank to use the campus name."
            />
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Toggle
                label="Show phone"
                checked={form.site_topbar_show_phone !== false}
                onChange={(value) => setForm((current) => ({ ...current, site_topbar_show_phone: value }))}
              />
              <Toggle
                label="Show email"
                checked={form.site_topbar_show_email !== false}
                onChange={(value) => setForm((current) => ({ ...current, site_topbar_show_email: value }))}
              />
              <Toggle
                label="Show hours"
                checked={form.site_topbar_show_hours !== false}
                onChange={(value) => setForm((current) => ({ ...current, site_topbar_show_hours: value }))}
              />
              <Toggle
                label="Show social icons"
                checked={form.site_topbar_show_social !== false}
                onChange={(value) => setForm((current) => ({ ...current, site_topbar_show_social: value }))}
              />
            </div>
            <div className="space-y-3 border-t border-slate-200/80 pt-4">
              <div>
                <p className="text-sm font-semibold text-slate-900">Social media links</p>
                <p className="mt-0.5 text-xs text-slate-500">
                  HTTPS profile URLs only. Empty networks stay hidden. Icons appear in the top bar when “Show social icons” is on.
                </p>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                {SITE_SOCIAL_KEYS.map((key) => (
                  <TextInput
                    key={key}
                    label={SITE_SOCIAL_LABELS[key]}
                    value={form.site_social_links?.[key] || ""}
                    onChange={(value) =>
                      setForm((current) => ({
                        ...current,
                        site_social_links: {
                          ...normalizeSiteSocialLinks(current.site_social_links),
                          [key]: value,
                        },
                      }))
                    }
                    maxLength={512}
                    placeholder={`https://…`}
                  />
                ))}
              </div>
            </div>
          </fieldset>}

          {part === "menu" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">Menu navbar</legend>
            <p className="text-xs text-slate-500">
              Build the public header dynamically. Add links or dropdown groups, edit labels and targets, reorder, or remove items.
              Empty groups and disabled items stay hidden on the site.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() =>
                  setForm((current) => ({
                    ...current,
                    site_menu: [...normalizeSiteMenu(current.site_menu), emptyMenuLink({ label: "New link", target: "custom", href: "/" })].slice(0, 24),
                  }))
                }
              >
                <Plus className="h-4 w-4" aria-hidden /> Add link
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() =>
                  setForm((current) => ({
                    ...current,
                    site_menu: [...normalizeSiteMenu(current.site_menu), emptyMenuGroup()].slice(0, 24),
                  }))
                }
              >
                <Plus className="h-4 w-4" aria-hidden /> Add dropdown
              </Button>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => setForm((current) => ({ ...current, site_menu: defaultSiteMenu() }))}
              >
                Reset default menu
              </Button>
            </div>
            <ul className="space-y-3">
              {normalizeSiteMenu(form.site_menu).map((item, index, list) => {
                const updateMenu = (next: CampusMenuItem[]) =>
                  setForm((current) => ({ ...current, site_menu: next }));
                const patchItem = (patch: Partial<CampusMenuItem> | CampusMenuItem) => {
                  const next = [...list];
                  next[index] = { ...next[index], ...patch } as CampusMenuItem;
                  updateMenu(next);
                };
                const move = (delta: number) => {
                  const to = index + delta;
                  if (to < 0 || to >= list.length) return;
                  const next = [...list];
                  const [row] = next.splice(index, 1);
                  next.splice(to, 0, row);
                  updateMenu(next);
                };
                return (
                  <li key={item.id} className="rounded-xl bg-white p-3 ring-1 ring-slate-200/80 sm:p-4">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0 flex-1 space-y-3">
                        <div className="grid gap-3 sm:grid-cols-2">
                          <TextInput
                            label="Label"
                            value={item.label}
                            onChange={(value) => patchItem({ label: value })}
                            maxLength={40}
                          />
                          <Select
                            label="Type"
                            value={item.kind}
                            options={[
                              { value: "link", label: "Link" },
                              { value: "group", label: "Dropdown group" },
                            ]}
                            onChange={(value) => {
                              if (value === "group") {
                                updateMenu(list.map((row, i) => (
                                  i === index
                                    ? {
                                        id: row.id,
                                        kind: "group" as const,
                                        label: row.label || "Menu",
                                        enabled: row.enabled,
                                        children: row.kind === "group"
                                          ? row.children
                                          : [{
                                              id: `${row.id}-child`,
                                              label: row.kind === "link" ? row.label : "Item",
                                              target: row.kind === "link" ? row.target : "custom",
                                              href: row.kind === "link" ? row.href : "/",
                                              enabled: true,
                                            }],
                                      }
                                    : row
                                )));
                                return;
                              }
                              const first = item.kind === "group" ? item.children[0] : null;
                              updateMenu(list.map((row, i) => (
                                i === index
                                  ? emptyMenuLink({
                                      id: row.id,
                                      label: row.label,
                                      enabled: row.enabled,
                                      target: first?.target || (row.kind === "link" ? row.target : "home"),
                                      href: first?.href || (row.kind === "link" ? row.href : ""),
                                    })
                                  : row
                              )));
                            }}
                          />
                        </div>
                        {item.kind === "link" ? (
                          <div className="grid gap-3 sm:grid-cols-2">
                            <Select
                              label="Target"
                              value={item.target}
                              options={CAMPUS_MENU_TARGET_OPTIONS}
                              onChange={(value) => patchItem({ target: value as CampusMenuTarget, href: value === "custom" ? (item.href || "/") : "" })}
                            />
                            {item.target === "custom" ? (
                              <TextInput
                                label="Path or URL"
                                value={item.href}
                                onChange={(value) => patchItem({ href: value })}
                                maxLength={200}
                                placeholder="/page or https://…"
                              />
                            ) : (
                              <div className="text-xs text-slate-500 sm:pt-7">
                                Opens {CAMPUS_MENU_TARGET_OPTIONS.find((o) => o.value === item.target)?.label || item.target}
                              </div>
                            )}
                          </div>
                        ) : null}
                        <Toggle
                          label="Show on public site"
                          checked={item.enabled !== false}
                          onChange={(value) => patchItem({ enabled: value })}
                        />
                      </div>
                      <div className="flex shrink-0 flex-col gap-1">
                        <Button type="button" variant="secondary" size="sm" disabled={index === 0} onClick={() => move(-1)}>Up</Button>
                        <Button type="button" variant="secondary" size="sm" disabled={index === list.length - 1} onClick={() => move(1)}>Down</Button>
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          onClick={() => updateMenu(list.filter((_, i) => i !== index))}
                        >
                          <Trash2 className="h-4 w-4" aria-hidden />
                        </Button>
                      </div>
                    </div>

                    {item.kind === "group" ? (
                      <div className="mt-4 space-y-3 border-t border-slate-100 pt-4">
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-sm font-medium text-slate-900">Dropdown items</p>
                          <Button
                            type="button"
                            variant="secondary"
                            size="sm"
                            onClick={() => {
                              const children = [...item.children, emptyMenuChild()].slice(0, 12);
                              patchItem({ children } as CampusMenuItem);
                            }}
                          >
                            <Plus className="h-4 w-4" aria-hidden /> Add item
                          </Button>
                        </div>
                        {item.children.map((child, childIndex) => {
                          const patchChild = (patch: Partial<CampusMenuChild>) => {
                            const children = item.children.map((row, i) => (i === childIndex ? { ...row, ...patch } : row));
                            patchItem({ children } as CampusMenuItem);
                          };
                          return (
                            <div key={child.id} className="grid gap-2 rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200/70 sm:grid-cols-[1fr_1fr_auto]">
                              <TextInput
                                label="Label"
                                value={child.label}
                                onChange={(value) => patchChild({ label: value })}
                                maxLength={40}
                              />
                              <Select
                                label="Target"
                                value={child.target}
                                options={CAMPUS_MENU_TARGET_OPTIONS}
                                onChange={(value) => patchChild({
                                  target: value as CampusMenuTarget,
                                  href: value === "custom" ? (child.href || "/") : "",
                                })}
                              />
                              <div className="flex items-end gap-1 sm:justify-end">
                                <Button
                                  type="button"
                                  variant="secondary"
                                  size="sm"
                                  onClick={() => patchChild({ enabled: !child.enabled })}
                                >
                                  {child.enabled !== false ? "On" : "Off"}
                                </Button>
                                <Button
                                  type="button"
                                  variant="secondary"
                                  size="sm"
                                  onClick={() => {
                                    const children = item.children.filter((_, i) => i !== childIndex);
                                    patchItem({ children } as CampusMenuItem);
                                  }}
                                >
                                  <Trash2 className="h-4 w-4" aria-hidden />
                                </Button>
                              </div>
                              {child.target === "custom" ? (
                                <div className="sm:col-span-3">
                                  <TextInput
                                    label="Path or URL"
                                    value={child.href}
                                    onChange={(value) => patchChild({ href: value })}
                                    maxLength={200}
                                    placeholder="/page or https://…"
                                  />
                                </div>
                              ) : null}
                            </div>
                          );
                        })}
                      </div>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          </fieldset>}

          {part === "about" && <fieldset className={contentPanel}>
            <legend className="px-1 text-sm font-semibold text-slate-900">About us page</legend>
            <p className="text-xs text-slate-500">
              Public page at /about. Edit hero, story, stats, mission, highlights, and CTA — empty blocks stay hidden.
            </p>

            <div className="space-y-3 rounded-xl bg-slate-50/80 p-4 ring-1 ring-slate-200/70">
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Hero</p>
              <TextInput label="Eyebrow" value={form.site_about_eyebrow} onChange={set("site_about_eyebrow")} maxLength={40} placeholder="About us" />
              <TextInput label="Title" value={form.site_about_title} onChange={set("site_about_title")} maxLength={80} placeholder={`About ${campusName}`} />
              <TextArea label="Intro body" rows={5} value={form.site_about_body} onChange={set("site_about_body")} maxLength={6000} placeholder="Tell students who you are and what outcomes you deliver…" />
              <TextInput
                label="Hero image URL"
                value={form.site_about_image}
                onChange={set("site_about_image")}
                maxLength={512}
                placeholder="/institute-hero.jpg"
                hint="Relative site path or https URL."
              />
            </div>

            <div className="space-y-3 rounded-xl bg-slate-50/80 p-4 ring-1 ring-slate-200/70">
              <div className="flex items-center justify-between gap-3">
                <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Stats strip</p>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    setForm((current) => ({
                      ...current,
                      site_about_stats: [...(current.site_about_stats || []), emptyAboutStat()].slice(0, 4),
                    }))
                  }
                >
                  <Plus className="h-4 w-4" aria-hidden /> Add
                </Button>
              </div>
              <p className="text-xs text-slate-500">Up to 4 proof points (for example “500+ placements”).</p>
              {(form.site_about_stats || []).map((row: CampusAboutStat, index: number) => (
                <div key={index} className="grid gap-2 rounded-lg bg-white p-3 ring-1 ring-slate-200/80 sm:grid-cols-[1fr_1fr_auto]">
                  <TextInput
                    label="Value"
                    value={row.value}
                    onChange={(value) =>
                      setForm((current) => {
                        const next = [...(current.site_about_stats || [])];
                        next[index] = { ...next[index], value };
                        return { ...current, site_about_stats: next };
                      })
                    }
                    maxLength={24}
                    placeholder="500+"
                  />
                  <TextInput
                    label="Label"
                    value={row.label}
                    onChange={(value) =>
                      setForm((current) => {
                        const next = [...(current.site_about_stats || [])];
                        next[index] = { ...next[index], label: value };
                        return { ...current, site_about_stats: next };
                      })
                    }
                    maxLength={60}
                    placeholder="Placements"
                  />
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    className="self-end"
                    onClick={() =>
                      setForm((current) => ({
                        ...current,
                        site_about_stats: (current.site_about_stats || []).filter((_, i) => i !== index),
                      }))
                    }
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </Button>
                </div>
              ))}
            </div>

            <div className="space-y-3 rounded-xl bg-slate-50/80 p-4 ring-1 ring-slate-200/70">
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Our story</p>
              <TextInput label="Story title" value={form.site_about_story_title} onChange={set("site_about_story_title")} maxLength={80} placeholder="Our story" />
              <TextArea label="Story body" rows={5} value={form.site_about_story_body} onChange={set("site_about_story_body")} maxLength={4000} placeholder="Share history, approach, and what students experience on campus…" />
              <TextInput
                label="Story image URL"
                value={form.site_about_story_image}
                onChange={set("site_about_story_image")}
                maxLength={512}
                placeholder="/interview-prep.jpg"
              />
            </div>

            <div className="space-y-3 rounded-xl bg-slate-50/80 p-4 ring-1 ring-slate-200/70">
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Mission & vision</p>
              <TextArea label="Mission" rows={3} value={form.site_about_mission} onChange={set("site_about_mission")} maxLength={900} />
              <TextArea label="Vision" rows={3} value={form.site_about_vision} onChange={set("site_about_vision")} maxLength={900} />
            </div>

            <div className="space-y-3 rounded-xl bg-slate-50/80 p-4 ring-1 ring-slate-200/70">
              <div className="flex items-center justify-between gap-3">
                <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Highlights</p>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() =>
                    setForm((current) => ({
                      ...current,
                      site_about_highlights: [...(current.site_about_highlights || []), emptyAboutHighlight()].slice(0, 8),
                    }))
                  }
                >
                  <Plus className="h-4 w-4" aria-hidden /> Add
                </Button>
              </div>
              <TextInput
                label="Section title"
                value={form.site_about_highlights_title}
                onChange={set("site_about_highlights_title")}
                maxLength={80}
                placeholder="What sets us apart"
              />
              {(form.site_about_highlights || []).map((row: CampusAboutHighlight, index: number) => (
                <div key={index} className="grid gap-2 rounded-lg bg-white p-3 ring-1 ring-slate-200/80 sm:grid-cols-[1fr_auto]">
                  <div className="space-y-2">
                    <TextInput
                      label="Title"
                      value={row.title}
                      onChange={(value) =>
                        setForm((current) => {
                          const next = [...(current.site_about_highlights || [])];
                          next[index] = { ...next[index], title: value };
                          return { ...current, site_about_highlights: next };
                        })
                      }
                      maxLength={80}
                    />
                    <TextArea
                      label="Body"
                      rows={2}
                      value={row.body}
                      onChange={(value) =>
                        setForm((current) => {
                          const next = [...(current.site_about_highlights || [])];
                          next[index] = { ...next[index], body: value };
                          return { ...current, site_about_highlights: next };
                        })
                      }
                      maxLength={400}
                    />
                  </div>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    className="self-start"
                    onClick={() =>
                      setForm((current) => ({
                        ...current,
                        site_about_highlights: (current.site_about_highlights || []).filter((_, i) => i !== index),
                      }))
                    }
                  >
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </Button>
                </div>
              ))}
            </div>

            <div className="space-y-3 rounded-xl bg-slate-50/80 p-4 ring-1 ring-slate-200/70">
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Bottom CTA</p>
              <TextInput label="CTA label" value={form.site_about_cta_label} onChange={set("site_about_cta_label")} maxLength={40} placeholder="Talk to admissions" />
              <TextInput label="CTA URL" value={form.site_about_cta_url} onChange={set("site_about_cta_url")} maxLength={200} placeholder="/contact" hint="/path or https URL" />
              <TextArea label="CTA supporting text" rows={2} value={form.site_about_cta_body} onChange={set("site_about_cta_body")} maxLength={240} placeholder="Ready to start? Our team can help you pick a track." />
            </div>
          </fieldset>}
      </div>
    </section>
  );
}

type InstituteSettingsSection =
  | "site"
  | "brand"
  | "email"
  | "zoom"
  | "social"
  | "whatsapp"
  | "payments"
  | "openai"
  | "certificates";

const INSTITUTE_SETTINGS_SECTIONS: InstituteSettingsSection[] = [
  "site",
  "brand",
  "email",
  "zoom",
  "social",
  "whatsapp",
  "payments",
  "openai",
  "certificates",
];

const INSTITUTE_SETTINGS_NAV: {
  id: InstituteSettingsSection;
  label: string;
  to: string;
  group: "campus" | "integrations";
  icon: typeof Globe;
}[] = [
  { id: "site", label: "Site", to: "/institute/settings?section=site", group: "campus", icon: Globe },
  { id: "brand", label: "Brand", to: "/institute/settings?section=brand", group: "campus", icon: Palette },
  { id: "email", label: "Email", to: "/institute/settings?section=email", group: "campus", icon: Mail },
  { id: "zoom", label: "Zoom", to: "/institute/settings?section=zoom", group: "integrations", icon: Video },
  { id: "social", label: "Social", to: "/institute/settings?section=social", group: "integrations", icon: Share2 },
  { id: "whatsapp", label: "WhatsApp", to: "/institute/settings?section=whatsapp", group: "integrations", icon: MessageCircle },
  { id: "payments", label: "Payments", to: "/institute/settings?section=payments", group: "integrations", icon: CreditCard },
  { id: "openai", label: "OpenAI", to: "/institute/settings?section=openai", group: "integrations", icon: Bot },
  { id: "certificates", label: "Certificates", to: "/institute/settings?section=certificates", group: "integrations", icon: Award },
];

type InstituteCmsSection = "home" | "blog" | "legal" | "ai-site";

const INSTITUTE_CMS_TOP_NAV: { id: InstituteCmsSection | "courses-mgmt" | "trainers-mgmt"; label: string; to: string; module?: string }[] = [
  { id: "courses-mgmt", label: "Manage courses", to: "/institute/courses", module: "courses" },
  { id: "trainers-mgmt", label: "Manage trainers", to: "/institute/trainers", module: "trainers" },
  { id: "blog", label: "Blog", to: "/institute/cms/blog", module: "blog" },
  { id: "legal", label: "Legal pages", to: "/institute/cms/legal", module: "legal_pages" },
  { id: "ai-site", label: "AI site", to: "/institute/cms/ai-site", module: "ai_site" },
];

function InstituteCampusSettingsNav({ active }: { active: InstituteSettingsSection }) {
  const groups: { id: "campus" | "integrations"; label: string }[] = [
    { id: "campus", label: "Campus" },
    { id: "integrations", label: "Integrations" },
  ];
  return (
    <nav className="space-y-3 lg:sticky lg:top-24 lg:self-start" aria-label="Settings sections">
      {groups.map((group) => (
        <section key={group.id} className="ax-inst-panel overflow-hidden">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-3 py-2.5">
            <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">{group.label}</p>
          </div>
          <div className="space-y-0.5 p-1.5">
            {INSTITUTE_SETTINGS_NAV.filter((item) => item.group === group.id).map((item) => {
              const on = active === item.id;
              const Icon = item.icon;
              return (
                <Link
                  key={item.id}
                  to={item.to}
                  aria-current={on ? "page" : undefined}
                  className={cx(
                    "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium transition",
                    on
                      ? "bg-brand-50 text-brand-900 ring-1 ring-brand-200/60"
                      : "text-slate-700 hover:bg-slate-50",
                  )}
                >
                  <span
                    className={cx(
                      "inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ring-1",
                      on
                        ? "bg-white text-brand-700 ring-brand-200/80"
                        : "bg-slate-50 text-slate-500 ring-slate-200/80",
                    )}
                  >
                    <Icon className="h-3.5 w-3.5" aria-hidden />
                  </span>
                  {item.label}
                </Link>
              );
            })}
          </div>
        </section>
      ))}
    </nav>
  );
}

function InstituteCmsSideNav({
  active,
  homeSection,
}: {
  active: InstituteCmsSection;
  homeSection: HomePageSectionId;
}) {
  const { data: user } = useSession();
  const modules = user?.institute_modules || {};
  const linkClass = (on: boolean) =>
    cx(
      "block rounded-lg px-2.5 py-2 text-sm font-medium transition",
      on ? "bg-brand-50 text-brand-900 ring-1 ring-brand-200/60" : "text-slate-700 hover:bg-slate-50",
    );

  return (
    <nav className="space-y-3 lg:sticky lg:top-24 lg:self-start" aria-label="CMS sections">
      <section className="ax-inst-panel overflow-hidden">
        <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-3 py-2.5">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">Home page</p>
        </div>
        <div className="space-y-0.5 p-1.5">
          <Link
            to="/institute/cms/home?section=hero"
            aria-current={active === "home" ? "page" : undefined}
            className={linkClass(active === "home")}
          >
            Overview
          </Link>
          {HOME_PAGE_SECTIONS.filter((s) => !("pageGroup" in s && s.pageGroup === "pages")).map((section) => {
            const on = active === "home" && homeSection === section.id;
            return (
              <Link
                key={section.id}
                to={`/institute/cms/home?section=${section.id}`}
                aria-current={on ? "page" : undefined}
                className={linkClass(on)}
              >
                {cmsSectionTitle(section.label)}
              </Link>
            );
          })}
        </div>
      </section>
      <section className="ax-inst-panel overflow-hidden">
        <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-3 py-2.5">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">Pages</p>
        </div>
        <div className="space-y-0.5 p-1.5">
          {HOME_PAGE_SECTIONS.filter((s) => "pageGroup" in s && s.pageGroup === "pages").map((section) => {
            const on = active === "home" && homeSection === section.id;
            return (
              <Link
                key={section.id}
                to={`/institute/cms/home?section=${section.id}`}
                aria-current={on ? "page" : undefined}
                className={linkClass(on)}
              >
                <span className="block truncate">{cmsSectionTitle(section.label)}</span>
                <span className="mt-0.5 block truncate font-mono text-[10px] font-normal text-slate-400">
                  {cmsSectionPath(section.label, true)}
                </span>
              </Link>
            );
          })}
        </div>
      </section>
      <section className="ax-inst-panel overflow-hidden">
        <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-3 py-2.5">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">More</p>
        </div>
        <div className="space-y-0.5 p-1.5">
          {INSTITUTE_CMS_TOP_NAV.map((item) => {
            const locked = Boolean(item.module && !modules[item.module]);
            const on = active === item.id;
            return (
              <Link
                key={item.id}
                to={locked ? "/institute/billing" : item.to}
                title={locked ? "Included in a higher Campus OS plan — open Billing to upgrade" : undefined}
                aria-current={on && !locked ? "page" : undefined}
                className={linkClass(on && !locked)}
              >
                {item.label}
                {locked ? <span className="ml-1 text-[10px] font-normal text-slate-400">Upgrade</span> : null}
              </Link>
            );
          })}
        </div>
      </section>
    </nav>
  );
}

function CmsPagesOverviewTable({
  homeSection,
  sectionsEnabled,
  onToggleSection,
  toggling,
  publicBaseUrl,
  onEditHomeSection,
}: {
  homeSection: HomePageSectionId;
  sectionsEnabled?: Record<string, boolean> | null;
  onToggleSection: (id: string, enabled: boolean) => void;
  toggling?: boolean;
  publicBaseUrl?: string;
  onEditHomeSection?: (id: HomePageSectionId) => void;
}) {
  const [preview, setPreview] = useState<{ url: string; label: string } | null>(null);
  const enabled = { ...defaultSectionsEnabled(), ...(sectionsEnabled || {}) };
  const pageRows = [
    ...HOME_PAGE_SECTIONS.map((section) => {
      const isPage = "pageGroup" in section && section.pageGroup === "pages";
      return {
        id: section.id,
        label: cmsSectionTitle(section.label),
        path: cmsSectionPath(section.label, isPage),
        kind: isPage ? ("page" as const) : ("section" as const),
        canToggle: section.toggle !== false,
        href: `/institute/cms/home?section=${section.id}`,
        on: section.toggle === false ? true : enabled[section.id] !== false,
      };
    }),
    {
      id: "blog",
      label: "Blog",
      path: "/blog",
      kind: "page" as const,
      canToggle: false,
      href: "/institute/cms/blog",
      on: true,
    },
    {
      id: "legal",
      label: "Legal pages",
      path: "/privacy · /terms",
      kind: "page" as const,
      canToggle: false,
      href: "/institute/cms/legal",
      on: true,
    },
  ];
  const toggleable = pageRows.filter((r) => r.canToggle);
  const onCount = toggleable.filter((r) => r.on).length;

  return (
    <section className="ax-inst-panel overflow-hidden">
      <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Site pages &amp; sections</h2>
            <p className="mt-0.5 text-sm text-slate-500">
              Toggle public visibility and open a row to edit copy, layout, and media.
            </p>
          </div>
          <p className="text-xs text-slate-500">
            <span className="font-semibold text-slate-800">{onCount}</span> of {toggleable.length} toggleable sections visible
          </p>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
              <th className="px-4 py-3 sm:px-5">Page</th>
              <th className="px-4 py-3 sm:px-5">Path</th>
              <th className="px-4 py-3 sm:px-5">Visibility</th>
              <th className="px-4 py-3 text-right sm:px-5">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {pageRows.map((row) => {
              const isActive = homeSection === row.id && !["blog", "legal"].includes(row.id);
              const publicUrl = cmsPublicPageUrl(publicBaseUrl || "", cmsRowPublicPath(row));
              return (
                <tr
                  key={row.id}
                  className={cx("transition", isActive ? "bg-brand-50/40" : "hover:bg-slate-50/80")}
                >
                  <td className="px-4 py-3 sm:px-5">
                    <div className="flex items-center gap-2.5">
                      <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                        {row.kind === "page" ? (
                          <FileText className="h-3.5 w-3.5" aria-hidden />
                        ) : (
                          <Globe className="h-3.5 w-3.5" aria-hidden />
                        )}
                      </span>
                      <div className="min-w-0">
                        <p className="font-medium text-slate-900">{row.label}</p>
                        <p className="text-[11px] text-slate-400">
                          {row.kind === "page" ? "Standalone page" : "Home section"}
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3 sm:px-5">
                    {publicUrl ? (
                      <a
                        href={publicUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-brand-700 ring-1 ring-transparent transition hover:bg-brand-50 hover:ring-brand-200"
                        title="Open public page"
                      >
                        {row.path}
                        <ExternalLink className="h-3 w-3 shrink-0 opacity-70" aria-hidden />
                      </a>
                    ) : (
                      <code className="rounded-md bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
                        {row.path}
                      </code>
                    )}
                  </td>
                  <td className="px-4 py-3 sm:px-5">
                    {row.canToggle ? (
                      <button
                        type="button"
                        disabled={toggling}
                        title={row.on ? "Hide on public site" : "Show on public site"}
                        onClick={() => onToggleSection(row.id, !row.on)}
                        className={cx(
                          "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-semibold transition",
                          row.on
                            ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200/80"
                            : "bg-slate-100 text-slate-500 ring-1 ring-slate-200/80",
                        )}
                      >
                        <span
                          className={cx("h-1.5 w-1.5 rounded-full", row.on ? "bg-emerald-500" : "bg-slate-400")}
                          aria-hidden
                        />
                        {row.on ? "On" : "Off"}
                      </button>
                    ) : (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 ring-1 ring-emerald-200/80">
                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" aria-hidden />
                        On
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right sm:px-5">
                    <div className="flex flex-wrap items-center justify-end gap-1.5">
                      {publicUrl ? (
                        <button
                          type="button"
                          onClick={() => setPreview({ url: publicUrl, label: row.label })}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 ring-1 ring-slate-200 transition hover:bg-slate-50"
                        >
                          <Eye className="h-3.5 w-3.5" aria-hidden />
                          View
                        </button>
                      ) : null}
                      {row.id !== "blog" && row.id !== "legal" && onEditHomeSection ? (
                        <button
                          type="button"
                          onClick={() => onEditHomeSection(row.id as HomePageSectionId)}
                          className={cx(
                            "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition",
                            isActive
                              ? "bg-brand-600 text-white"
                              : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50",
                          )}
                        >
                          <Pencil className="h-3.5 w-3.5" aria-hidden />
                          {isActive ? "Editing" : "Edit"}
                        </button>
                      ) : (
                        <Link
                          to={row.href}
                          className={cx(
                            "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition",
                            isActive
                              ? "bg-brand-600 text-white"
                              : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50",
                          )}
                        >
                          <Pencil className="h-3.5 w-3.5" aria-hidden />
                          {isActive ? "Editing" : "Edit"}
                        </Link>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <Modal
        open={Boolean(preview)}
        onClose={() => setPreview(null)}
        title={preview ? `Preview · ${preview.label}` : "Preview"}
        size="full"
        bodyClassName="!max-h-none p-0 sm:p-0"
        footer={
          preview ? (
            <>
              <Button variant="secondary" onClick={() => setPreview(null)}>Close</Button>
              <a
                href={preview.url}
                target="_blank"
                rel="noreferrer"
                className={buttonClass("primary")}
              >
                <ExternalLink className="h-4 w-4" aria-hidden />
                Open in new tab
              </a>
            </>
          ) : null
        }
      >
        {preview ? (
          <iframe
            title={`Preview ${preview.label}`}
            src={preview.url}
            className="h-[min(75vh,44rem)] w-full border-0 bg-white"
          />
        ) : null}
      </Modal>
    </section>
  );
}

function cmsSectionFromPath(pathname: string): InstituteCmsSection {
  if (pathname.includes("/cms/blog")) return "blog";
  if (pathname.includes("/cms/legal")) return "legal";
  if (pathname.includes("/cms/ai-site")) return "ai-site";
  return "home";
}

export function InstituteCmsLayout() {
  const { pathname } = useLocation();
  const [params, setParams] = useSearchParams();
  const toast = useToast();
  const client = useQueryClient();
  const active = cmsSectionFromPath(pathname);
  const homeSection = homePageSectionFromParam(params.get("section"));
  const profile = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const domainsQ = useQuery({ queryKey: ["institute", "domains"], queryFn: institute.domains });
  const settings = profile.data ? settingsOf(profile.data) : null;
  const [editSection, setEditSection] = useState<HomePageSectionId | null>(null);
  const [editForm, setEditForm] = useState<InstituteSettings>(emptyInstituteSettings);
  const bannerInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    // Sync when opening a section; do not wipe in-progress edits on background profile refetch.
    if (profile.data && editSection) setEditForm(settingsOf(profile.data));
  }, [editSection]); // eslint-disable-line react-hooks/exhaustive-deps -- intentionally omit profile.data

  const primarySite = profile.data
    ? pickPrimaryCampusSite(
      {
        custom_domain: settings?.custom_domain || "",
        custom_subdomain: settings?.custom_subdomain || "",
      },
      profile.data,
      domainsQ.data?.items as SettingsDomainRow[] | undefined,
    )
    : null;
  const publicBaseUrl =
    primarySite?.url
    || (profile.data?.domains?.subdomain?.is_active ? profile.data.domains.subdomain.url : "")
    || "";

  const openEditSection = (id: HomePageSectionId) => {
    if (profile.data) setEditForm(settingsOf(profile.data));
    setEditSection(id);
    const next = new URLSearchParams(params);
    next.set("section", id);
    setParams(next, { replace: true });
  };

  const closeEditSection = () => setEditSection(null);

  const applyFrontendTheme = (themeId: string, accent = "") => {
    const nextAccent = resolveFrontendAccent(themeId, accent);
    setEditForm((f) => ({ ...f, frontend_theme: themeId, frontend_accent: nextAccent }));
    client.setQueryData(ME_KEY, (current: User | null | undefined) => (
      current ? { ...current, frontend_theme: themeId, frontend_accent: nextAccent || null } : current
    ));
  };

  const cleanCta = (url: string) => {
    const text = (url || "").trim();
    if (!text || text === "https://" || text === "http://") return "";
    return text;
  };

  const saveEdit = useMutation({
    mutationFn: () => institute.saveSettings({
      ...editForm,
      site_cta_url: cleanCta(editForm.site_cta_url),
      site_about_cta_url: cleanCta(editForm.site_about_cta_url),
      site_contact_map_url: cleanCta(editForm.site_contact_map_url),
    }),
    onSuccess: (updated) => {
      client.setQueryData(["institute", "profile"], updated);
      const saved = settingsOf(updated);
      setEditForm(saved);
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
      toast.success("Section saved.");
      closeEditSection();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const uploadBanner = useMutation({
    mutationFn: (file: File) => institute.uploadBanner(file),
    onSuccess: (updated) => {
      client.setQueryData(["institute", "profile"], updated);
      setEditForm(settingsOf(updated));
      toast.success("Banner uploaded.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const removeBanner = useMutation({
    mutationFn: () => institute.deleteBanner(),
    onSuccess: (updated) => {
      client.setQueryData(["institute", "profile"], updated);
      setEditForm(settingsOf(updated));
      toast.success("Banner removed.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const toggleSection = useMutation({
    mutationFn: async ({ id, enabled }: { id: string; enabled: boolean }) => {
      if (!settings) throw new Error("Settings not loaded");
      const next = { ...(settings.site_sections_enabled || {}), [id]: enabled };
      return institute.saveSettings({ site_sections_enabled: next });
    },
    onSuccess: (updated) => {
      client.setQueryData(["institute", "profile"], updated);
      toast.success("Section visibility saved.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const editLabel = editSection
    ? cmsSectionTitle(HOME_PAGE_SECTIONS.find((s) => s.id === editSection)?.label || "Section")
    : "Section";
  const campusName = profile.data
    ? ((editForm.white_label_enabled && editForm.brand_name.trim()) || profile.data.name)
    : "";

  return (
    <>
      <PageHeader
        title="CMS Settings"
        description="Public campus site content: home page, blog, legal pages, and AI site builder."
      />
      <div className="grid items-start gap-6 lg:grid-cols-[14rem_minmax(0,1fr)]">
        <InstituteCmsSideNav active={active} homeSection={homeSection} />
        <div className="min-w-0 space-y-5">
          {active === "home" ? (
            <CmsPagesOverviewTable
              homeSection={homeSection}
              sectionsEnabled={settings?.site_sections_enabled}
              onToggleSection={(id, enabled) => toggleSection.mutate({ id, enabled })}
              toggling={toggleSection.isPending}
              publicBaseUrl={publicBaseUrl}
              onEditHomeSection={openEditSection}
            />
          ) : null}
          <Outlet />
        </div>
      </div>

      <Modal
        open={Boolean(editSection)}
        onClose={closeEditSection}
        title={"Edit · " + editLabel}
        size="full"
        bodyClassName="!max-h-[min(70vh,40rem)]"
        footer={
          <>
            <Button variant="secondary" onClick={closeEditSection}>Cancel</Button>
            <Button loading={saveEdit.isPending} onClick={() => saveEdit.mutate()}>Save</Button>
          </>
        }
      >
        {editSection && profile.data ? (
          <HomePageSettings
            form={editForm}
            setForm={setEditForm}
            campusName={campusName}
            openUrl={publicBaseUrl}
            openHost={primarySite?.live ? primarySite.hostname : (profile.data.domains?.subdomain?.is_active ? profile.data.domains.subdomain.hostname : "")}
            bannerInput={bannerInput}
            uploadBannerPending={uploadBanner.isPending}
            removeBannerPending={removeBanner.isPending}
            onUploadBanner={(file) => uploadBanner.mutate(file)}
            onRemoveBanner={() => removeBanner.mutate()}
            onThemeChange={applyFrontendTheme}
            sectionOverride={editSection}
          />
        ) : null}
      </Modal>
    </>
  );
}

export function InstituteCmsAiSitePage() {
  return <CampusAiSiteSettingsPanel />;
}

function emptyInstituteSettings(): InstituteSettings {
  return {
    timezone: "Asia/Kolkata", notify_invites: true, notify_acceptances: true, notify_low_seats: true,
    low_seat_threshold: 3, invite_expiry_days: 7, invite_note: "",
    custom_domain: "", custom_subdomain: "", frontend_theme: "ocean", frontend_accent: "", site_layout: "classic",
    white_label_enabled: false, brand_name: "", logo_url: "", favicon_url: "", hide_platform_name: false, support_email: "",
    site_seo_title: "", site_headline: "", site_tagline: "", site_banner_url: "", site_cta_label: "", site_cta_url: "",
    ...sitePageFields(null),
    site_gallery_item_ids: [],
    site_placements: [],
    site_reviews: [],
    site_features: [],
    site_how_steps: [],
    site_interview_mock_points: [],
    site_interview_live_points: [],
    site_interview_highlights: [],
    site_about_highlights: [],
    site_about_stats: [],
    site_topbar_enabled: true,
    site_topbar_show_phone: true,
    site_topbar_show_email: true,
    site_topbar_show_hours: true,
    site_topbar_show_social: true,
    site_social_links: normalizeSiteSocialLinks(null),
    site_menu: defaultSiteMenu(),
    site_sections_enabled: defaultSectionsEnabled(),
    site_section_layouts: defaultSectionLayouts(),
    site_section_home_counts: defaultSectionHomeCounts(),
    social_apps: {},
    social_sandbox: false,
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
    sectionParam && (INSTITUTE_SETTINGS_SECTIONS as string[]).includes(sectionParam)
      ? (sectionParam as InstituteSettingsSection)
      : "site";
  const { data, isLoading, error } = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const domainsQ = useQuery({ queryKey: ["institute", "domains"], queryFn: institute.domains });
  const edgeQ = useQuery({ queryKey: ["site", "edge-info"], queryFn: site.edgeInfo });
  const [challengeHint, setChallengeHint] = useState<{ host: string; value: string } | null>(null);
  const [goLiveSteps, setGoLiveSteps] = useState<{ step: string; ok: boolean; detail?: string; code?: string }[]>([]);
  const [form, setForm] = useState<InstituteSettings>(emptyInstituteSettings);
  const [formReady, setFormReady] = useState(false);
  const [confirmDemoLoad, setConfirmDemoLoad] = useState(false);
  useEffect(() => {
    if (!data) return;
    const next = settingsOf(data);
    if (!formReady) {
      setForm(next);
      setFormReady(true);
      return;
    }
    setForm((current) => (settingsDirty(current, next) ? current : next));
  }, [data, formReady]);
  const demoSettings = (data?.settings || {}) as {
    demo_data_loaded_at?: string;
  };
  const demoDataLoaded = Boolean(String(demoSettings.demo_data_loaded_at || "").trim());
  const loadDemo = useMutation({
    mutationFn: () => institute.loadDemoData(),
    onSuccess: (updated) => {
      setConfirmDemoLoad(false);
      const saved = settingsOf(updated);
      setForm(saved);
      client.setQueryData(["institute", "profile"], updated);
      toast.success("Dummy data loaded. You can edit or delete it anytime.");
    },
    onError: (err) => toast.error(errorMessage(err)),
  });
  const savedSnapshot = useMemo(() => (data ? settingsOf(data) : null), [data]);
  const dirty = formReady && savedSnapshot ? settingsDirty(form, savedSnapshot) : false;
  const applyFrontendTheme = (themeId: string, accent = "") => {
    const nextAccent = resolveFrontendAccent(themeId, accent);
    setForm((f) => ({ ...f, frontend_theme: themeId, frontend_accent: nextAccent }));
    client.setQueryData(ME_KEY, (current: User | null | undefined) => (
      current ? { ...current, frontend_theme: themeId, frontend_accent: nextAccent || null } : current
    ));
  };
  const save = useMutation({
    mutationFn: () => institute.saveSettings({ ...form }),
    onSuccess: (updated) => {
      const saved = settingsOf(updated);
      setForm(saved);
      client.setQueryData(["institute", "profile"], updated);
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
  const [emailGuideOpen, setEmailGuideOpen] = useState(true);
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

  if (sectionParam === "home") return <Navigate to="/institute/cms/home" replace />;
  if (sectionParam === "ai-site") return <Navigate to="/institute/cms/ai-site" replace />;

  return (
    <>
      <PageHeader
        title="Settings"
        description="Domain, branding, mailbox, and campus integrations. Edit public site content in CMS Settings."
        actions={
          <ButtonLink to="/institute/cms" variant="secondary">
            CMS Settings
          </ButtonLink>
        }
      />

      {isLoading ? <Spinner /> : error || !data ? (
        <Alert kind="error">{errorMessage(error)}</Alert>
      ) : (
        <form onSubmit={(e) => { e.preventDefault(); save.mutate(); }} className="space-y-6 pb-24">
          <section className="ax-inst-panel ax-inst-settings-summary overflow-hidden" aria-label="Campus status">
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
              <div className="flex flex-wrap gap-2">
                <ButtonLink to="/institute/cms/home" variant="secondary" size="sm">
                  Edit home page
                </ButtonLink>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  loading={loadDemo.isPending}
                  onClick={() => setConfirmDemoLoad(true)}
                >
                  <Sparkles className="h-4 w-4" aria-hidden />
                  {demoDataLoaded ? "Reload dummy data" : "Load dummy data"}
                </Button>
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
            </div>
            <div className="grid gap-px bg-slate-200/80 sm:grid-cols-2 lg:grid-cols-4" role="list">
              {[
                {
                  icon: <Palette className="h-4 w-4" aria-hidden />,
                  label: "Theme",
                  value: instituteTheme(form.frontend_theme).label,
                  tone: "neutral" as const,
                },
                {
                  icon: <Building2 className="h-4 w-4" aria-hidden />,
                  label: "White label",
                  value: form.white_label_enabled ? "On" : "Off",
                  tone: form.white_label_enabled ? ("on" as const) : ("off" as const),
                },
                {
                  icon: <Mail className="h-4 w-4" aria-hidden />,
                  label: "Mailbox",
                  value: mailboxReady ? "Campus" : "Platform",
                  tone: mailboxReady ? ("on" as const) : ("off" as const),
                },
                {
                  icon: <Send className="h-4 w-4" aria-hidden />,
                  label: "Student alerts",
                  value: form.notify_acceptances ? "On" : "Off",
                  tone: form.notify_acceptances ? ("on" as const) : ("warn" as const),
                },
              ].map((item) => (
                <div key={item.label} className="bg-white/90 px-4 py-4" role="listitem">
                  <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                    {item.icon}
                  </span>
                  <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-slate-500">{item.label}</p>
                  <p
                    className={cx(
                      "mt-1 text-base font-semibold",
                      item.tone === "on" && "text-emerald-700",
                      item.tone === "off" && "text-slate-500",
                      item.tone === "warn" && "text-amber-700",
                      item.tone === "neutral" && "text-slate-900",
                    )}
                  >
                    {item.value}
                  </p>
                </div>
              ))}
            </div>
          </section>

          <div className="grid items-start gap-6 lg:grid-cols-[14.5rem_minmax(0,1fr)]">
            <InstituteCampusSettingsNav active={section} />
            <div className="min-w-0 space-y-5">
              {section === "site" && (
                <>
                  <InstSettingsPanel
                    title="Addresses"
                    description="Your free ApplyXAI address works immediately. Add a hostname this campus owns when you want a custom site."
                  >
                    {data.domains?.subdomain && (
                      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 px-3.5 py-3 ring-1 ring-slate-200/80">
                        <div className="min-w-0">
                          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">ApplyXAI address</p>
                          <p className="mt-0.5 break-all font-mono text-sm font-medium text-slate-800">
                            {data.domains.subdomain.hostname}
                          </p>
                        </div>
                        <Badge tone={data.domains.subdomain.is_active ? "green" : "amber"}>
                          {data.domains.subdomain.is_active ? "Live" : "Pending"}
                        </Badge>
                      </div>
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
                  </InstSettingsPanel>

                  <InstSettingsPanel
                    title="Go live"
                    description="Save the hostname above, publish the DNS records, then check again. Custom names serve only after ownership, routing, and TLS succeed."
                    actions={
                      <Button type="button" loading={goLive.isPending} onClick={() => goLive.mutate()}>
                        <Globe className="h-4 w-4" aria-hidden /> Check DNS / Go live
                      </Button>
                    }
                  >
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
                    {domainItems && domainItems.length > 0 ? (
                      <div className="mt-4 overflow-hidden rounded-xl ring-1 ring-slate-200/80">
                        <table className="min-w-full text-left text-sm" aria-label="Registered domains">
                          <thead>
                            <tr className="border-b border-slate-100 bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                              <th className="px-3.5 py-2.5">Hostname</th>
                              <th className="px-3.5 py-2.5">Type</th>
                              <th className="px-3.5 py-2.5 text-right">Status</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100 bg-white">
                            {domainItems.map((row) => {
                              const status = domainServingLabel(row);
                              return (
                                <tr key={row.id}>
                                  <td className="px-3.5 py-2.5 font-mono text-xs break-all text-slate-800">{row.hostname}</td>
                                  <td className="px-3.5 py-2.5 text-slate-600">
                                    {(row.domain_type || "domain").replace(/_/g, " ")}
                                  </td>
                                  <td className="px-3.5 py-2.5 text-right">
                                    <Badge tone={status.tone}>{status.label}</Badge>
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    ) : null}
                  </InstSettingsPanel>

                  <InstSettingsPanel
                    title="Campus theme"
                    description="Applied to this campus portal, the public site, and students who hold a seat here."
                  >
                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3" role="radiogroup" aria-label="Frontend theme">
                      {INSTITUTE_THEMES.map((theme) => {
                        const selected = form.frontend_theme === theme.id;
                        return (
                          <button
                            key={theme.id}
                            type="button"
                            role="radio"
                            aria-checked={selected}
                            onClick={() => applyFrontendTheme(theme.id, "")}
                            className={
                              selected
                                ? "overflow-hidden rounded-xl bg-white text-left ring-2 ring-slate-900"
                                : "overflow-hidden rounded-xl bg-white text-left ring-1 ring-slate-200 hover:ring-slate-300"
                            }
                          >
                            <span className="block h-8" style={{ backgroundColor: theme.swatch }} aria-hidden />
                            <span className="block px-3 py-2 text-sm font-medium text-slate-900">
                              {theme.label}
                              {selected && form.frontend_accent ? (
                                <span className="ml-1.5 text-xs font-normal text-slate-500">+ custom</span>
                              ) : null}
                            </span>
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
                        {form.frontend_accent || instituteTheme(form.frontend_theme).swatch}
                      </span>
                      {form.frontend_accent ? (
                        <button
                          type="button"
                          className="text-xs font-medium text-slate-700 underline-offset-2 hover:underline"
                          onClick={() => applyFrontendTheme(form.frontend_theme, "")}
                        >
                          Use palette
                        </button>
                      ) : null}
                    </div>
                    <div className="mt-3 flex h-8 overflow-hidden rounded-lg ring-1 ring-slate-200" aria-hidden>
                      {themePreviewStops(form.frontend_theme, form.frontend_accent).map((color, i) => (
                        <span key={i} className="flex-1" style={{ backgroundColor: color }} />
                      ))}
                    </div>
                  </InstSettingsPanel>

                  <InstSettingsPanel
                    title="Preferences"
                    description="Timezone and campus email alerts for roster changes."
                  >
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
                  </InstSettingsPanel>
                </>
              )}

              {section === "brand" && (
                <>
                  <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_20rem]">
                    <div className="min-w-0 space-y-5">
                      <InstSettingsPanel
                        title="White label"
                        description="Replace ApplyXAI in campus and student sidebars with your institute brand. Logo and name update after you save."
                        actions={
                          <Badge tone={form.white_label_enabled ? "green" : "slate"}>
                            {form.white_label_enabled ? "Enabled" : "Off"}
                          </Badge>
                        }
                      >
                        <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-gradient-to-br from-slate-50 to-white p-4 sm:flex-row sm:items-center sm:justify-between">
                          <div className="min-w-0">
                            <p className="text-sm font-semibold text-slate-900">
                              {form.white_label_enabled
                                ? form.brand_name.trim() || data.name
                                : "ApplyXAI branding"}
                            </p>
                            <p className="mt-0.5 text-xs text-slate-500">
                              {form.white_label_enabled
                                ? "Staff and assigned students see your campus brand."
                                : "Turn on to show your campus name and logo instead."}
                            </p>
                          </div>
                          <Toggle
                            label="Enable white label"
                            checked={form.white_label_enabled}
                            onChange={(white_label_enabled) => setForm((f) => ({ ...f, white_label_enabled }))}
                            hint="Replaces the ApplyXAI name in the campus and student sidebars"
                          />
                        </div>
                      </InstSettingsPanel>

                      <InstSettingsPanel
                        title="Brand identity"
                        description="Logo, favicon, and the name shown next to your mark."
                      >
                        <div className="grid gap-5">
                          <TextInput
                            label="Brand name"
                            value={form.brand_name}
                            onChange={(brand_name) => setForm((f) => ({ ...f, brand_name }))}
                            maxLength={80}
                            placeholder={data.name}
                            hint="Shown next to the logo. Leave blank to use the campus name."
                          />

                          <div className="grid gap-4 md:grid-cols-2">
                            <div className="rounded-xl border border-slate-200 p-4">
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <p className="text-sm font-medium text-slate-900">Logo</p>
                                  <p className="mt-0.5 text-xs text-slate-500">PNG, JPG, WebP or GIF · up to 2 MB</p>
                                </div>
                                <div className="flex h-14 w-14 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-slate-50 ring-1 ring-slate-200">
                                  {form.logo_url ? (
                                    <img src={form.logo_url} alt="Campus logo" className="max-h-full max-w-full object-contain" />
                                  ) : (
                                    <Building2 className="h-6 w-6 text-slate-400" aria-hidden />
                                  )}
                                </div>
                              </div>
                              <div className="mt-3 flex flex-wrap gap-2">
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
                                  <Upload className="h-4 w-4" aria-hidden /> {form.logo_url ? "Replace" : "Upload"}
                                </Button>
                                {form.logo_url ? (
                                  <Button type="button" variant="ghost" size="sm" loading={removeLogo.isPending}
                                          onClick={() => removeLogo.mutate()}>
                                    <Trash2 className="h-4 w-4" aria-hidden /> Remove
                                  </Button>
                                ) : null}
                              </div>
                              <div className="mt-3">
                                <TextInput
                                  label="Or use a logo URL"
                                  value={form.logo_url.startsWith("/api/institute/logo/") ? "" : form.logo_url}
                                  onChange={(logo_url) => setForm((f) => ({ ...f, logo_url }))}
                                  maxLength={512}
                                  placeholder="https://cdn.college.edu.in/logo.png"
                                  hint="https only · save settings to apply"
                                />
                              </div>
                            </div>

                            <div className="rounded-xl border border-slate-200 p-4">
                              <div className="flex items-start justify-between gap-2">
                                <div>
                                  <p className="text-sm font-medium text-slate-900">Favicon</p>
                                  <p className="mt-0.5 text-xs text-slate-500">Square 32×32 or 48×48 · up to 512 KB</p>
                                </div>
                                <div className="flex h-14 w-14 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-slate-50 ring-1 ring-slate-200">
                                  {form.favicon_url ? (
                                    <img src={form.favicon_url} alt="Campus favicon" className="max-h-full max-w-full object-contain" />
                                  ) : (
                                    <Building2 className="h-5 w-5 text-slate-400" aria-hidden />
                                  )}
                                </div>
                              </div>
                              <div className="mt-3 flex flex-wrap gap-2">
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
                                  <Upload className="h-4 w-4" aria-hidden /> {form.favicon_url ? "Replace" : "Upload"}
                                </Button>
                                {form.favicon_url ? (
                                  <Button type="button" variant="ghost" size="sm" loading={removeFavicon.isPending}
                                          onClick={() => removeFavicon.mutate()}>
                                    <Trash2 className="h-4 w-4" aria-hidden /> Remove
                                  </Button>
                                ) : null}
                              </div>
                              <div className="mt-3">
                                <TextInput
                                  label="Or use a favicon URL"
                                  value={form.favicon_url.startsWith("/api/institute/favicon/") ? "" : form.favicon_url}
                                  onChange={(favicon_url) => setForm((f) => ({ ...f, favicon_url }))}
                                  maxLength={512}
                                  placeholder="https://cdn.college.edu.in/favicon.png"
                                  hint="https only · save settings to apply"
                                />
                              </div>
                            </div>
                          </div>
                        </div>
                      </InstSettingsPanel>

                      <InstSettingsPanel
                        title="Sidebar & support"
                        description="Support contact and platform badge visibility in the campus shell."
                      >
                        <div className="grid gap-4 md:grid-cols-2">
                          <TextInput
                            label="Support email"
                            type="email"
                            value={form.support_email}
                            onChange={(support_email) => setForm((f) => ({ ...f, support_email }))}
                            maxLength={320}
                            placeholder="help@college.edu.in"
                            hint="Shown to institute staff at the bottom of the sidebar"
                          />
                          <div className="flex items-end">
                            <div className="w-full rounded-xl border border-slate-200 p-4">
                              <Toggle
                                label="Hide the platform badge"
                                checked={form.hide_platform_name}
                                onChange={(hide_platform_name) => setForm((f) => ({ ...f, hide_platform_name }))}
                                hint="Removes the Institute label beside the brand"
                              />
                            </div>
                          </div>
                        </div>
                      </InstSettingsPanel>

                      <InstSettingsPanel
                        title="Campus addresses"
                        description="Where students and staff reach this campus. Manage domains in the Site tab."
                        bodyClassName="p-0 sm:p-0"
                      >
                        <div className="overflow-x-auto">
                          <table className="min-w-full text-left text-sm" aria-label="Campus addresses">
                            <thead>
                              <tr className="border-b border-slate-100 bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                                <th className="px-4 py-3 sm:px-5">Address</th>
                                <th className="px-4 py-3 sm:px-5">Hostname</th>
                                <th className="px-4 py-3 text-right sm:px-5">Status</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {campusAddressRows(form, data.domains).map((row) => (
                                <tr key={row.slot} className="hover:bg-slate-50/80">
                                  <td className="px-4 py-3 font-medium text-slate-800 sm:px-5">{row.label}</td>
                                  <td className="px-4 py-3 sm:px-5">
                                    {row.saved ? (
                                      row.saved.status === "active" ? (
                                        <a href={row.saved.url} target="_blank" rel="noreferrer" className="break-all font-mono text-xs font-medium text-brand-700 hover:underline">
                                          {row.saved.hostname}
                                        </a>
                                      ) : (
                                        <span className="break-all font-mono text-xs text-slate-700">{row.saved.hostname}</span>
                                      )
                                    ) : row.unsaved ? (
                                      <span className="break-all font-mono text-xs text-slate-700">{row.unsaved}</span>
                                    ) : (
                                      <span className="flex flex-wrap items-center gap-x-3 text-slate-500">
                                        {row.slot === "subdomain" ? "Not assigned yet" : "Not added"}
                                        {row.slot !== "subdomain" ? (
                                          <Link
                                            to="/institute/settings?section=site"
                                            className="text-xs font-medium text-brand-700 hover:underline"
                                          >
                                            Add in Site tab
                                          </Link>
                                        ) : null}
                                      </span>
                                    )}
                                  </td>
                                  <td className="px-4 py-3 text-right sm:px-5">
                                    {row.saved ? (
                                      <Badge tone={addressTone(row.saved.status)}>{row.saved.status_label}</Badge>
                                    ) : row.unsaved ? (
                                      <Badge tone="amber">Not saved yet</Badge>
                                    ) : (
                                      <span className="text-xs text-slate-400">—</span>
                                    )}
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      </InstSettingsPanel>

                      <InstSettingsPanel
                        title="Public home page"
                        description="Layout, hero copy, programs, placements, and reviews live under CMS Settings."
                        actions={<ButtonLink to="/institute/cms/home" size="sm">Open editor</ButtonLink>}
                      >
                        <p className="text-sm text-slate-600">
                          Use CMS Settings to edit the public campus site without leaving branding controls here.
                        </p>
                      </InstSettingsPanel>
                    </div>

                    <aside className="xl:sticky xl:top-24 xl:self-start">
                      <InstSettingsPanel
                        title="Live preview"
                        description="Sidebar as staff and students will see it."
                      >
                        <div
                          className="overflow-hidden rounded-xl shadow-sm ring-1 ring-slate-200"
                          style={instituteThemeStyle(form.frontend_theme, form.frontend_accent)}
                        >
                          <div className="bg-slate-900 px-3 py-3 text-white">
                            <div className="flex items-center gap-2.5">
                              <div className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-white/10 ring-1 ring-white/15">
                                {form.white_label_enabled && form.logo_url ? (
                                  <img src={form.logo_url} alt="" className="max-h-full max-w-full object-contain" />
                                ) : (
                                  <Building2 className="h-4 w-4 text-white/80" aria-hidden />
                                )}
                              </div>
                              <div className="min-w-0">
                                <p className="truncate text-sm font-semibold">
                                  {form.white_label_enabled ? (form.brand_name.trim() || data.name) : "ApplyXAI"}
                                </p>
                                {form.white_label_enabled && !form.hide_platform_name ? (
                                  <p className="text-[10px] uppercase tracking-wide text-white/60">Institute</p>
                                ) : null}
                              </div>
                            </div>
                          </div>
                          <div className="space-y-1 bg-slate-50 px-2 py-3">
                            {["Dashboard", "Courses", "Students", "Payments"].map((item, idx) => (
                              <div
                                key={item}
                                className={`rounded-lg px-3 py-2 text-xs font-medium ${
                                  idx === 0 ? "bg-white text-slate-900 shadow-sm ring-1 ring-slate-200/80" : "text-slate-500"
                                }`}
                              >
                                {item}
                              </div>
                            ))}
                          </div>
                          <div className="border-t border-slate-200 bg-white px-3 py-2.5">
                            <Logo
                              to="/institute"
                              brandName={form.white_label_enabled ? (form.brand_name.trim() || data.name) : undefined}
                              logoUrl={form.white_label_enabled ? form.logo_url : undefined}
                            />
                            <p className="mt-2 text-[11px] leading-snug text-slate-500">
                              {form.white_label_enabled
                                ? form.hide_platform_name
                                  ? "Brand only — platform badge hidden."
                                  : "Campus brand with Institute badge."
                                : "White label off — ApplyXAI stays in the sidebar."}
                            </p>
                            {form.support_email.trim() ? (
                              <p className="mt-1 truncate text-[11px] text-slate-500">Support: {form.support_email.trim()}</p>
                            ) : null}
                          </div>
                        </div>
                        {form.favicon_url ? (
                          <div className="mt-3 flex items-center gap-2 text-xs text-slate-500">
                            <img src={form.favicon_url} alt="" className="h-4 w-4 rounded-sm object-contain ring-1 ring-slate-200" />
                            Favicon ready for browser tabs
                          </div>
                        ) : null}
                      </InstSettingsPanel>
                    </aside>
                  </div>
                </>
              )}

              {section === "zoom" && <CampusZoomSettingsPanel />}
              {section === "social" && <CampusSocialSettingsPanel />}
              {section === "whatsapp" && <CampusWhatsappSettingsPanel />}
              {section === "payments" && <CampusPaymentsSettingsPanel />}
              {section === "openai" && <CampusOpenAiSettingsPanel />}
              {section === "certificates" && <CampusCertificateSettingsPanel />}

              {section === "email" && (
                <div className="space-y-5">
                  <InstSettingsPanel
                    title="Setup guide — campus mailbox"
                    description="Candidate login, enrollment, and release emails send from your campus address when SMTP is enabled and a password is saved. Until then, ApplyXAI’s platform mailbox is used."
                    actions={
                      <Button type="button" size="sm" variant="ghost" onClick={() => setEmailGuideOpen((v) => !v)}>
                        {emailGuideOpen ? "Hide" : "Show"}
                      </Button>
                    }
                  >
                    {emailGuideOpen ? (
                      <div className="space-y-4">
                        <ol className="space-y-3 text-sm text-slate-700">
                          <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                            <p className="font-medium text-slate-900">1. Choose a sending mailbox</p>
                            <p className="mt-1 text-slate-600">
                              Prefer a dedicated address such as <span className="font-mono text-xs">students@yourcollege.edu.in</span> or{" "}
                              <span className="font-mono text-xs">noreply@…</span> so personal inboxes stay separate.
                            </p>
                          </li>
                          <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                            <p className="font-medium text-slate-900">2. Get SMTP details from your provider</p>
                            <p className="mt-1 text-slate-600">Ask IT or your email host for SMTP hostname, port, username, and password (or app password).</p>
                            <ul className="mt-2 space-y-1.5 text-xs text-slate-600">
                              <li>
                                <span className="font-medium text-slate-800">Google Workspace / Gmail:</span> smtp.gmail.com · port 587 · use an{" "}
                                <a
                                  href="https://myaccount.google.com/apppasswords"
                                  target="_blank"
                                  rel="noreferrer"
                                  className="font-medium text-sky-700 hover:underline"
                                >
                                  App Password
                                </a>{" "}
                                (2-Step Verification required).
                              </li>
                              <li>
                                <span className="font-medium text-slate-800">Microsoft 365 / Outlook:</span> smtp.office365.com · port 587 · username is the full email;
                                enable SMTP AUTH for that mailbox if IT has it off.
                              </li>
                              <li>
                                <span className="font-medium text-slate-800">Zoho Mail:</span> smtp.zoho.in or smtp.zoho.com · port 587 · app-specific password if prompted.
                              </li>
                              <li>
                                <span className="font-medium text-slate-800">cPanel / college hosting:</span> often mail.yourdomain.edu.in · port 587 (STARTTLS) or 465 (SSL).
                              </li>
                            </ul>
                          </li>
                          <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                            <p className="font-medium text-slate-900">3. Fill the form below</p>
                            <p className="mt-1 text-slate-600">
                              Enter mail server, port, username, from address, and password. Turn on{" "}
                              <span className="font-medium">Send candidate email from this campus</span>, then save settings.
                            </p>
                          </li>
                          <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                            <p className="font-medium text-slate-900">4. Send a test</p>
                            <p className="mt-1 text-slate-600">
                              Use Send a test to your own inbox. Status should say the campus mail server accepted the message. If it fails, check host/port, app password, and that SMTP AUTH is allowed.
                            </p>
                          </li>
                          <li className="rounded-lg border border-slate-200 bg-slate-50/80 p-3">
                            <p className="font-medium text-slate-900">5. SPF / DKIM (recommended)</p>
                            <p className="mt-1 text-slate-600">
                              Ask IT to keep SPF and DKIM correct for your domain so candidate messages are less likely to land in spam. You do not paste DNS records here — only SMTP login details.
                            </p>
                          </li>
                        </ol>
                        <p className="text-xs text-slate-500">
                          Leave password blank when saving later changes if a password is already stored (badge shows “Password saved”).
                        </p>
                      </div>
                    ) : null}
                    <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-500">
                      <Badge tone={mailboxReady && (form.smtp_password_configured || form.smtp_password.trim()) ? "green" : "amber"}>
                        {mailboxReady && (form.smtp_password_configured || form.smtp_password.trim())
                          ? "Campus mailbox ready"
                          : "Using platform mailbox until SMTP is complete"}
                      </Badge>
                    </div>
                  </InstSettingsPanel>

                  <InstSettingsPanel
                    title="Candidate email"
                    description="Login details, enrollment, and release messages to candidates use this mailbox when it is on and a password is saved. Otherwise those messages use the ApplyXAI mailbox. Leave the password blank to keep the one already saved."
                    actions={
                      <Badge tone={mailboxReady && (form.smtp_password_configured || form.smtp_password.trim()) ? "green" : "amber"}>
                        {mailboxReady && (form.smtp_password_configured || form.smtp_password.trim()) ? "Campus mailbox" : "Platform mailbox"}
                      </Badge>
                    }
                  >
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
                  </InstSettingsPanel>
                </div>
              )}
            </div>
          </div>

          {(section === "site" || section === "brand" || section === "email") && (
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
          )}
        </form>
      )}

      <ConfirmDialog
        open={confirmDemoLoad}
        onClose={() => setConfirmDemoLoad(false)}
        title={demoDataLoaded ? "Reload dummy data?" : "Load dummy data?"}
        message={(
          <>
            This imports the full dummy campus package (home page copy, gallery images, course posters,
            trainers, blog, events, placements, and more) personalized for{" "}
            <strong>{data?.name || "this campus"}</strong>.
            {demoDataLoaded
              ? " Existing dummy catalogue rows will be replaced."
              : " You can edit or delete everything afterward."}
          </>
        )}
        confirmLabel={demoDataLoaded ? "Reload dummy data" : "Load dummy data"}
        loading={loadDemo.isPending}
        onConfirm={() => loadDemo.mutate()}
      />
    </>
  );
}

export function InstituteHomePageEditorPage() {
  const toast = useToast();
  const client = useQueryClient();
  const { data, isLoading, error } = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const domainsQ = useQuery({ queryKey: ["institute", "domains"], queryFn: institute.domains });
  const [form, setForm] = useState<InstituteSettings>(emptyInstituteSettings);
  const [formReady, setFormReady] = useState(false);
  useEffect(() => {
    if (!data) return;
    const next = settingsOf(data);
    if (!formReady) {
      setForm(next);
      setFormReady(true);
      return;
    }
    // Keep in-progress edits when profile refetches in the background.
    setForm((current) => (settingsDirty(current, next) ? current : next));
  }, [data, formReady]);
  const savedSnapshot = useMemo(() => (data ? settingsOf(data) : null), [data]);
  const dirty = formReady && savedSnapshot ? settingsDirty(form, savedSnapshot) : false;
  const applyFrontendTheme = (themeId: string, accent = "") => {
    const nextAccent = resolveFrontendAccent(themeId, accent);
    setForm((f) => ({ ...f, frontend_theme: themeId, frontend_accent: nextAccent }));
    client.setQueryData(ME_KEY, (current: User | null | undefined) => (
      current ? { ...current, frontend_theme: themeId, frontend_accent: nextAccent || null } : current
    ));
  };
  const save = useMutation({
    mutationFn: () => {
      const cleanCta = (url: string) => {
        const text = (url || "").trim();
        if (!text || text === "https://" || text === "http://") return "";
        return text;
      };
      return institute.saveSettings({
        ...form,
        site_cta_url: cleanCta(form.site_cta_url),
        site_about_cta_url: cleanCta(form.site_about_cta_url),
        site_contact_map_url: cleanCta(form.site_contact_map_url),
      });
    },
    onSuccess: (updated) => {
      const saved = settingsOf(updated);
      setForm(saved);
      client.setQueryData(["institute", "profile"], updated);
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
      {isLoading ? <Spinner /> : error || !data ? (
        <Alert kind="error">{errorMessage(error)}</Alert>
      ) : (
        <form onSubmit={(e) => { e.preventDefault(); save.mutate(); }} className="space-y-6 pb-24">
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
