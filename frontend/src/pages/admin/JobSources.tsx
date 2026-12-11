import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { BookOpen, Building2, ExternalLink, LayoutGrid, MessageCircle, RefreshCw, Rss, Search, Share2 } from "lucide-react";
import { ApplyInstructionsStepEditor } from "../../components/ApplyInstructionsGuide";
import { TextArea, TextInput } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, ButtonLink, Card, EmptyState, PageHeader, Spinner, Tabs, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { admin, adminJobSources, type JobSourceRow } from "../../services/endpoints";
import type { JobSourceApplyInstructions } from "../../types";
import { PAGE_SIZE } from "./shared";

const TIER_INTERVAL_LABEL: Record<string, string> = {
  hot: "every 3 hours",
  normal: "every 24 hours",
  quiet: "every 7 days",
  paused: "paused",
};

function priorityLabel(priority?: number, tier?: string): string {
  const p = priority ?? ({ hot: 1, normal: 2, quiet: 3, paused: 99 }[tier || "normal"] ?? 2);
  if (p >= 99) return "P— (paused)";
  return `P${p}`;
}

function intervalLabel(row: JobSourceRow): string {
  if (row.crawl_interval_hours != null && row.crawl_interval_hours > 0) {
    const h = row.crawl_interval_hours;
    if (h % 24 === 0 && h >= 24) {
      const d = h / 24;
      return d === 1 ? "every 24 hours" : `every ${d} days`;
    }
    return h === 1 ? "every hour" : `every ${h} hours`;
  }
  return TIER_INTERVAL_LABEL[row.crawl_tier || "normal"] || "every 24 hours";
}

function formatDuration(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h > 0) return `${h}h ${m}m ${s.toString().padStart(2, "0")}s`;
  if (m > 0) return `${m}m ${s.toString().padStart(2, "0")}s`;
  return `${s}s`;
}

function sourceInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${parts[0]![0] ?? ""}${parts[1]![0] ?? ""}`.toUpperCase();
  return name.trim().slice(0, 2).toUpperCase() || "?";
}

function SourceListLogo({
  name,
  logoUrl,
  fallback,
}: {
  name: string;
  logoUrl?: string;
  fallback: ReactNode;
}) {
  const [failed, setFailed] = useState(false);
  const showImg = Boolean(logoUrl) && !failed;
  return (
    <span
      className="inline-flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-slate-50 text-[11px] font-semibold tracking-wide text-slate-600 ring-1 ring-slate-200/80"
      title={name}
    >
      {showImg ? (
        <img
          src={logoUrl}
          alt=""
          className="h-full w-full object-contain p-1"
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
        />
      ) : (
        <span className="inline-flex items-center justify-center text-slate-500" aria-hidden>
          {name.trim() ? sourceInitials(name) : fallback}
        </span>
      )}
    </span>
  );
}

function CrawlStatusBar({ row }: { row: JobSourceRow }) {
  const [, setTick] = useState(0);
  const status = row.crawl_status || (row.enabled ? (row.crawl_tier === "paused" ? "paused" : "scheduled") : "disabled");
  const crawling = status === "crawling";

  useEffect(() => {
    if (!crawling && status !== "scheduled" && status !== "due") return;
    const id = window.setInterval(() => setTick((n) => n + 1), 1000);
    return () => window.clearInterval(id);
  }, [crawling, status, row.crawl_started_at, row.next_crawl_at]);

  const now = Date.now();
  let barPct = 0;
  let statusText = "Idle";
  let barTone = "bg-slate-200";
  let fillTone = "bg-slate-400";

  if (status === "disabled") {
    statusText = "Disabled — not in crawl queue";
    barPct = 0;
  } else if (status === "paused") {
    statusText = "Paused — excluded from automatic crawl";
    barPct = 0;
    fillTone = "bg-amber-400";
  } else if (crawling) {
    const started = row.crawl_started_at ? new Date(row.crawl_started_at).getTime() : now;
    const elapsed = now - started;
    statusText = `Crawling now · ${formatDuration(elapsed)}`;
    barPct = Math.min(95, 20 + (elapsed / 120000) * 75);
    barTone = "bg-brand-100";
    fillTone = "bg-brand-600 animate-pulse";
  } else if (status === "due") {
    statusText = "Due now — waiting for next discovery tick";
    barPct = 100;
    fillTone = "bg-amber-500";
  } else if (row.next_crawl_at) {
    const next = new Date(row.next_crawl_at).getTime();
    const remaining = next - now;
    const intervalMs = (row.crawl_interval_hours || 24) * 3600 * 1000;
    const last = row.last_success_at ? new Date(row.last_success_at).getTime() : next - intervalMs;
    const span = Math.max(intervalMs, next - last);
    barPct = Math.max(2, Math.min(98, ((now - last) / span) * 100));
    if (remaining <= 0) {
      statusText = "Due now — waiting for next discovery tick";
      barPct = 100;
      fillTone = "bg-amber-500";
    } else {
      statusText = `Next crawl in ${formatDuration(remaining)} · ${formatDateTime(row.next_crawl_at)}`;
      fillTone = "bg-emerald-500";
      barTone = "bg-emerald-100";
    }
  } else {
    statusText = row.last_success_at
      ? `Last success ${formatDateTime(row.last_success_at)} · next crawl when due`
      : "No crawl scheduled yet — enable source or wait for first tick";
    barPct = 5;
  }

  return (
    <div className="mt-2.5 rounded-lg bg-slate-50/80 px-2.5 py-2 ring-1 ring-slate-200/70">
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[11px]">
        <div className="flex flex-wrap items-center gap-1.5 text-slate-600">
          <Badge tone={crawling ? "blue" : status === "due" ? "amber" : status === "paused" ? "amber" : "slate"}>
            {priorityLabel(row.crawl_priority, row.crawl_tier)}
          </Badge>
          <span>{intervalLabel(row)}</span>
          <span className="text-slate-300">·</span>
          <span className="capitalize">tier {row.crawl_tier || "normal"}</span>
        </div>
        <span className={cx("font-medium", crawling ? "text-brand-700" : "text-slate-600")}>{statusText}</span>
      </div>
      <div className={cx("mt-1.5 h-1.5 overflow-hidden rounded-full", barTone)} role="progressbar" aria-valuenow={Math.round(barPct)} aria-valuemin={0} aria-valuemax={100} aria-label="Crawl progress">
        <div className={cx("h-full rounded-full transition-[width] duration-500", fillTone)} style={{ width: `${barPct}%` }} />
      </div>
    </div>
  );
}

const APPLY_MODE_OPTIONS = [
  { value: "manual", label: "Manual (agent in browser)" },
  { value: "easy_apply", label: "Easy Apply" },
  { value: "desktop", label: "Desktop agent" },
  { value: "portal", label: "Employer / ATS portal" },
  { value: "mail", label: "Email apply" },
] as const;

type SourceKind = "job_portal" | "company_career" | "public_feed" | "telegram_channel";
type SourcesTab = "portals" | "companies" | "social" | "telegram";
type RegFilter = "" | "required" | "not_required";

function isSocialMediaSource(row: JobSourceRow): boolean {
  const key = (row.key || "").toLowerCase();
  const name = (row.name || "").toLowerCase();
  const url = `${row.authorized_url || ""} ${row.website_url || ""} ${row.career_page_url || ""}`.toLowerCase();
  if (key === "linkedin" || key === "facebook-jobs" || key.includes("linkedin") || key.includes("facebook")) return true;
  if (name.includes("linkedin") || name.includes("facebook")) return true;
  if (url.includes("linkedin.com") || url.includes("facebook.com") || url.includes("fb.com")) return true;
  return false;
}

function registrationRequired(row: JobSourceRow): boolean {
  if (typeof row.registration_required === "boolean") return row.registration_required;
  const tip = row.apply_instructions;
  return Boolean(tip?.login_required_to_search || tip?.login_required_to_apply);
}

function emptyInstr(): JobSourceApplyInstructions {
  return {
    summary: "",
    steps: [],
    login_required_to_search: false,
    login_required_to_apply: true,
    apply_modes: ["manual"],
    notes: "",
  };
}

type Tone = "green" | "blue" | "amber" | "red" | "slate";

function authTone(status: string): Tone {
  if (status === "approved") return "green";
  if (status === "suspended" || status === "unsupported") return "red";
  return "amber";
}

function resolveKind(row: JobSourceRow): SourceKind {
  if (
    row.source_kind === "company_career"
    || row.source_kind === "job_portal"
    || row.source_kind === "public_feed"
    || row.source_kind === "telegram_channel"
  ) {
    return row.source_kind;
  }
  if (row.access_method === "telegram_channel" || row.key.startsWith("tg-")) return "telegram_channel";
  if (row.access_method === "public_feed") return "public_feed";
  if (row.key.startsWith("co-") || /\bcareers\b/i.test(row.name || "")) return "company_career";
  return "job_portal";
}

function kindMeta(kind: SourceKind): { label: string; tone: Tone; openLabel: string; Icon: typeof LayoutGrid } {
  if (kind === "company_career") {
    return { label: "Company career site", tone: "amber", openLabel: "Open career site", Icon: Building2 };
  }
  if (kind === "public_feed") {
    return { label: "Public feed", tone: "slate", openLabel: "Open feed", Icon: Rss };
  }
  if (kind === "telegram_channel") {
    return { label: "Telegram channel", tone: "green", openLabel: "Open Telegram", Icon: MessageCircle };
  }
  return { label: "Job portal", tone: "blue", openLabel: "Open job portal", Icon: LayoutGrid };
}

/** Turn raw scraper / Playwright failures into a short admin-facing message. */
function formatJobSourceError(raw: string): string {
  const text = raw.trim();
  if (!text) return "An unknown error occurred while checking this source.";
  const lower = text.toLowerCase();

  if (lower.includes("timeout") || lower.includes("exceeded")) {
    return "Could not open this job board in time. The site was slow, unreachable, or blocked the browser.";
  }
  if (
    lower.includes("target page, context or browser has been closed")
    || lower.includes("browser has been closed")
    || lower.includes("browser.new_context")
    || lower.includes("target closed")
  ) {
    return "The browser session closed while opening this job board. Use Scrape now to retry.";
  }
  if (lower.includes("blocked by site protection") || lower.includes("login wall")) {
    return "This job board blocked automated access or requires a signed-in account.";
  }
  if (lower.includes("net::err_") || lower.includes("name_not_resolved") || lower.includes("err_connection")) {
    return "Could not reach this job board. Check the URL or try again later.";
  }
  if (lower.includes("missing search url")) {
    return "This job board has no search URL configured.";
  }
  if (lower.includes("fetch failed")) {
    return "Could not fetch listings from this job board.";
  }
  if (lower.startsWith("page.goto:") || lower.startsWith("browser.") || lower.startsWith("page.")) {
    return "The browser could not load this job board. Use Scrape now to retry.";
  }
  // Keep short operational messages; trim long technical dumps.
  const firstLine = text.split(/\r?\n/)[0]?.trim() || text;
  return firstLine.length > 180 ? `${firstLine.slice(0, 177)}…` : firstLine;
}

function shortHost(url: string): string {
  try {
    return new URL(url).host.replace(/^www\./, "");
  } catch {
    return url.replace(/^https?:\/\//, "").replace(/\/$/, "");
  }
}

export function AdminJobSourcesPage() {
  const client = useQueryClient();
  const toast = useToast();
  const navigate = useNavigate();
  const [action, setAction] = useState<{ kind: "approve" | "suspend" | "disable"; row: JobSourceRow } | null>(null);
  const [basis, setBasis] = useState("Public job listing page available without login");
  const [terms, setTerms] = useState("");
  const [reason, setReason] = useState("Suspended by admin");
  const [runsKey, setRunsKey] = useState<string | null>(null);
  const [candidatesKey, setCandidatesKey] = useState<string | null>(null);
  const [instrRow, setInstrRow] = useState<JobSourceRow | null>(null);
  const [instr, setInstr] = useState<JobSourceApplyInstructions>(emptyInstr);
  const [instrSteps, setInstrSteps] = useState<string[]>([""]);
  const [searchParams, setSearchParams] = useSearchParams();
  const tabFromUrl = searchParams.get("tab") || searchParams.get("kind");
  const initialTab: SourcesTab =
    tabFromUrl === "companies" || tabFromUrl === "company_career"
      ? "companies"
      : tabFromUrl === "social"
        ? "social"
        : tabFromUrl === "telegram" || tabFromUrl === "telegram_channel"
          ? "telegram"
          : tabFromUrl === "portals" || tabFromUrl === "job_portal" || tabFromUrl === "public_feed"
            ? "portals"
            : "portals";
  const [tab, setTab] = useState<SourcesTab>(initialTab);
  const [regFilter, setRegFilter] = useState<RegFilter>("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const search = useDebounced(q.trim());
  const resetPage = () => setPage(1);
  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);
  const setTabAndUrl = (next: SourcesTab) => {
    setTab(next);
    resetPage();
    setRegFilter("");
    setSearchParams(next === "portals" ? {} : { tab: next }, { replace: true });
  };
  const listKind =
    tab === "companies"
      ? "company_career"
      : tab === "telegram"
        ? "telegram_channel"
        : tab === "social"
          ? "job_portal"
          : undefined; // portals tab: approved portals + feeds (filter telegram/social client-side)
  const listQuery = {
    q: search || undefined,
    kind: listKind,
    page,
    page_size: tab === "social" ? 100 : PAGE_SIZE,
  };
  const sources = useQuery({
    queryKey: ["admin", "job-sources", listQuery],
    queryFn: () => adminJobSources.list(listQuery),
    placeholderData: keepPreviousData,
    refetchInterval: (query) => {
      const items = query.state.data?.items ?? [];
      return items.some((s) => s.crawl_status === "crawling") ? 3000 : 30_000;
    },
  });
  const health = useQuery({
    queryKey: ["admin", "job-sources", "health"],
    queryFn: adminJobSources.health,
    staleTime: 30_000,
  });
  // Directory total (Companies list) — same API as Admin → Companies tabs.
  const companiesTotal = useQuery({
    queryKey: ["admin", "companies", "card-total"],
    queryFn: () => admin.companies({ page: 1, page_size: 1 }),
    staleTime: 60_000,
  });
  // Portals inventory counts (boards / social / telegram) for category cards.
  const portalsTotal = useQuery({
    queryKey: ["admin", "job-portals", "card-total"],
    queryFn: () => adminJobSources.list({ listing: "portals", page: 1, page_size: 1 }),
    staleTime: 60_000,
  });
  const runs = useQuery({
    queryKey: ["admin", "job-sources", "runs", runsKey],
    queryFn: () => adminJobSources.runs(runsKey!),
    enabled: Boolean(runsKey),
  });
  const candidates = useQuery({
    queryKey: ["admin", "job-sources", "candidates", candidatesKey],
    queryFn: () => adminJobSources.candidates(candidatesKey!),
    enabled: Boolean(candidatesKey),
  });

  const refresh = () => void client.invalidateQueries({ queryKey: ["admin", "job-sources"] });
  const done = (message: string) => {
    toast.success(message);
    refresh();
  };
  const openInstructions = (row: JobSourceRow) => {
    const tip = row.apply_instructions ?? emptyInstr();
    setInstrRow(row);
    setInstr({
      summary: tip.summary || "",
      steps: tip.steps || [],
      login_required_to_search: Boolean(tip.login_required_to_search),
      login_required_to_apply: tip.login_required_to_apply !== false,
      apply_modes: tip.apply_modes?.length ? tip.apply_modes : ["manual"],
      notes: tip.notes || "",
      is_custom: tip.is_custom,
      updated_at: tip.updated_at,
    });
    setInstrSteps((tip.steps || []).length ? [...tip.steps!] : [""]);
  };
  const closeInstructions = () => {
    setInstrRow(null);
    setInstr(emptyInstr());
    setInstrSteps([""]);
  };
  const saveInstructions = useMutation({
    mutationFn: () =>
      adminJobSources.saveInstructions(instrRow!.key, {
        summary: instr.summary.trim(),
        steps: instrSteps.map((s) => s.trim()).filter(Boolean),
        login_required_to_search: instr.login_required_to_search,
        login_required_to_apply: instr.login_required_to_apply,
        apply_modes: instr.apply_modes,
        notes: instr.notes.trim(),
      }),
    onSuccess: () => {
      closeInstructions();
      done("Apply instructions saved for Internal Agents.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const setTier = useMutation({
    mutationFn: ({ row, tier }: { row: JobSourceRow; tier: string }) => adminJobSources.setCrawlTier(row.key, tier),
    onSuccess: () => done("Crawl tier updated."),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const tgSync = useMutation({
    mutationFn: (row: JobSourceRow) => adminJobSources.telegramSync(row.key),
    onSuccess: (r) => done(`Telegram sync finished${r.run?.status ? `: ${r.run.status}` : ""}.`),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const approve = useMutation({
    mutationFn: (row: JobSourceRow) => {
      return adminJobSources.approve(row.key, {
        permission_basis: basis.trim(),
        terms_reference: terms.trim(),
        review_due_at: new Date(Date.now() + 90 * 24 * 60 * 60 * 1000).toISOString(),
      });
    },
    onSuccess: () => { setAction(null); done("Source approved (operator recorded). You can enable it now."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const suspend = useMutation({
    mutationFn: (row: JobSourceRow) => adminJobSources.suspend(row.key, { reason: reason.trim() || "Suspended by admin" }),
    onSuccess: () => { setAction(null); done("Source suspended."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const toggle = useMutation({
    mutationFn: (row: JobSourceRow) => (row.enabled ? adminJobSources.disable(row.key) : adminJobSources.enable(row.key)),
    onSuccess: (row) => { setAction(null); done(row.enabled ? "Source enabled." : "Source disabled."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const discover = useMutation({
    mutationFn: (row: JobSourceRow) => adminJobSources.discover(row.key),
    onSuccess: (r) => {
      void client.invalidateQueries({ queryKey: ["admin", "companies"] });
      if (r.status === "failed") {
        toast.error(r.error_message || r.failure_category || "Discovery failed.");
        void client.invalidateQueries({ queryKey: ["admin", "job-sources"] });
        return;
      }
      const jobs = r.jobs_discovered ?? 0;
      const companies = r.companies_created ?? 0;
      done(
        `Scraped now: ${jobs} new job${jobs === 1 ? "" : "s"}`
        + (companies ? ` · ${companies} new compan${companies === 1 ? "y" : "ies"} added (pending)` : "")
        + (r.jobs_updated ? ` · ${r.jobs_updated} updated` : "")
        + ".",
      );
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const busy = approve.isPending || suspend.isPending || toggle.isPending || discover.isPending || tgSync.isPending || saveInstructions.isPending || setTier.isPending;
  const pageRows = sources.data?.items ?? [];
  const kindCounts = sources.data?.counts ?? {
    all: 0, job_portal: 0, job_portal_boards: 0, job_portal_pending: 0, job_portal_approved: 0,
    company_career: 0, public_feed: 0, social_media: 0, telegram_channel: 0,
  };
  // Category cards = approved + pending splits. Prefer health, then list / directory counts.
  const portalCounts = portalsTotal.data?.counts;
  const companyCounts = companiesTotal.data?.counts;
  const categoryStats = {
    portals: {
      approved: health.data?.job_portals_approved ?? portalCounts?.job_portals_approved ?? portalCounts?.job_portal_approved_boards ?? 0,
      pending: health.data?.job_portals_pending
        ?? portalCounts?.job_portals_pending
        ?? Math.max(0, (portalCounts?.job_portals ?? portalCounts?.job_portal_boards ?? 0) - (portalCounts?.job_portals_approved ?? portalCounts?.job_portal_approved_boards ?? 0)),
    },
    companies: {
      approved: companyCounts?.approved ?? health.data?.companies_approved ?? portalCounts?.company_career_approved ?? 0,
      pending: companyCounts?.pending
        ?? health.data?.companies_pending
        ?? Math.max(0, (companyCounts?.all ?? health.data?.companies ?? 0) - (companyCounts?.approved ?? health.data?.companies_approved ?? 0)),
    },
    social: {
      approved: health.data?.social_media_approved ?? portalCounts?.social_media_approved ?? portalCounts?.job_portal_approved_social ?? 0,
      pending: health.data?.social_media_pending
        ?? portalCounts?.social_media_pending
        ?? Math.max(0, (portalCounts?.social_media ?? health.data?.social_media ?? 0) - (portalCounts?.social_media_approved ?? portalCounts?.job_portal_approved_social ?? 0)),
    },
    telegram: {
      approved: health.data?.telegram_sources_approved ?? portalCounts?.telegram_channel_approved ?? 0,
      pending: health.data?.telegram_sources_pending
        ?? portalCounts?.telegram_channel_pending
        ?? Math.max(0, (portalCounts?.telegram_channel ?? health.data?.telegram_sources ?? 0) - (portalCounts?.telegram_channel_approved ?? 0)),
    },
  };
  const categoryTotals = {
    portals: categoryStats.portals.approved + categoryStats.portals.pending,
    companies: categoryStats.companies.approved + categoryStats.companies.pending,
    social: categoryStats.social.approved + categoryStats.social.pending,
    telegram: categoryStats.telegram.approved + categoryStats.telegram.pending,
  };
  const approvedSourcesTotal = health.data?.sources_approved ?? (kindCounts.job_portal_approved ?? 0);
  const regCounts = useMemo(() => {
    let required = 0;
    let notRequired = 0;
    for (const row of pageRows) {
      if (registrationRequired(row)) required += 1;
      else notRequired += 1;
    }
    return { required, not_required: notRequired };
  }, [pageRows]);
  // Catalog API returns approved-only; tab + account filters apply on top.
  const rows = useMemo(() => {
    return pageRows.filter((row) => {
      const kind = resolveKind(row);
      const social = isSocialMediaSource(row);
      // Match backend _catalog_approved: boards/companies need admin verify; feeds/Telegram use auth status.
      const approved =
        kind === "job_portal" || kind === "company_career"
          ? Boolean(row.admin_verified || row.verified_company)
          : row.authorization_status === "approved";
      if (!approved) return false;
      if (tab === "social") {
        if (!social) return false;
      } else if (tab === "portals") {
        if (social || kind === "telegram_channel" || kind === "company_career") return false;
        if (kind !== "job_portal" && kind !== "public_feed") return false;
      } else if (tab === "companies") {
        if (kind !== "company_career") return false;
      } else if (tab === "telegram") {
        if (kind !== "telegram_channel") return false;
      }
      if (tab === "portals" || tab === "social") {
        const needsAccount = registrationRequired(row);
        if (regFilter === "required" && !needsAccount) return false;
        if (regFilter === "not_required" && needsAccount) return false;
      }
      return true;
    });
  }, [pageRows, regFilter, tab]);
  const listTotal = tab === "social" ? rows.length : (sources.data?.total ?? pageRows.length);
  const hasFilters = Boolean(search || regFilter);
  const showAccountFilter = tab === "portals" || tab === "social";
  const sourceTabs: { id: SourcesTab; label: string }[] = [
    { id: "portals", label: "Job portals" },
    { id: "companies", label: "Companies" },
    { id: "social", label: "Social media" },
    { id: "telegram", label: "Telegram" },
  ];
  const tabEmptyCopy: Record<SourcesTab, { title: string; body: string }> = {
    portals: {
      title: "No approved job portals",
      body: "Approve boards on Job portals first — only approved sources appear here for crawl controls.",
    },
    companies: {
      title: "No approved company career sites",
      body: "Approve employers on Companies first — only approved career sites appear here.",
    },
    social: {
      title: "No approved Facebook or LinkedIn sources",
      body: "Approve LinkedIn / Facebook on Job portals first — only approved social sources appear here.",
    },
    telegram: {
      title: "No approved Telegram groups or channels",
      body: "Connect and approve Telegram sources first — only approved groups and channels appear here.",
    },
  };

  const chipClass = (active: boolean, tone: "brand" | "amber" = "brand") =>
    cx(
      "rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset transition-colors",
      active
        ? tone === "amber"
          ? "bg-amber-600 text-white ring-amber-600"
          : "bg-slate-900 text-white ring-slate-900"
        : "bg-white text-slate-600 ring-slate-300 hover:bg-slate-50",
    );

  return (
    <>
      <PageHeader
        title="Job sources"
        description="Crawl controls by source type: job portals, company careers, LinkedIn/Facebook, and Telegram."
        actions={
          <div className="flex flex-wrap gap-2">
            {tab === "portals" ? (
              <Link
                to="/admin/job-portals"
                className="inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
              >
                <LayoutGrid className="h-4 w-4" aria-hidden /> Approve portals
              </Link>
            ) : null}
            {tab === "companies" ? (
              <Link
                to="/admin/companies"
                className="inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
              >
                <Building2 className="h-4 w-4" aria-hidden /> Companies directory
              </Link>
            ) : null}
            {tab === "social" ? (
              <Link
                to="/admin/job-portals"
                className="inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
              >
                <Share2 className="h-4 w-4" aria-hidden /> Approve LinkedIn / Facebook
              </Link>
            ) : null}
            {tab === "telegram" ? (
              <Link
                to="/admin/system?tab=sources"
                className="inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
              >
                <MessageCircle className="h-4 w-4" aria-hidden /> Telegram settings
              </Link>
            ) : null}
            <Button variant="secondary" size="sm" loading={sources.isFetching} onClick={refresh}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden /> Refresh
            </Button>
          </div>
        }
      />

      <div className="mb-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        {(
          [
            {
              id: "portals" as SourcesTab,
              label: "Job portals",
              approved: categoryStats.portals.approved,
              pending: categoryStats.portals.pending,
              pendingTo: "/admin/job-portals",
              approvedTo: undefined as string | undefined,
            },
            {
              id: "companies" as SourcesTab,
              label: "Companies",
              approved: categoryStats.companies.approved,
              pending: categoryStats.companies.pending,
              pendingTo: "/admin/companies",
              approvedTo: "/admin/companies",
            },
            {
              id: "social" as SourcesTab,
              label: "Social media",
              approved: categoryStats.social.approved,
              pending: categoryStats.social.pending,
              pendingTo: "/admin/job-portals",
              approvedTo: undefined as string | undefined,
            },
            {
              id: "telegram" as SourcesTab,
              label: "Telegram",
              approved: categoryStats.telegram.approved,
              pending: categoryStats.telegram.pending,
              pendingTo: undefined as string | undefined,
              approvedTo: undefined as string | undefined,
            },
          ]
        ).map((stat) => (
          <div
            key={stat.id}
            className={cx(
              "rounded-xl bg-white px-4 py-3.5 shadow-sm ring-1 transition-colors",
              tab === stat.id ? "ring-brand-500 ring-2" : "ring-slate-200/80",
            )}
          >
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{stat.label}</p>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => {
                  if (stat.approvedTo) {
                    navigate(stat.approvedTo);
                    return;
                  }
                  setTabAndUrl(stat.id);
                }}
                className="rounded-lg bg-emerald-50 px-2.5 py-2 text-left ring-1 ring-emerald-100 transition-colors hover:bg-emerald-100/80"
              >
                <p className="text-[10px] font-semibold uppercase tracking-wide text-emerald-700">Approved</p>
                <p className="mt-0.5 text-lg font-semibold tabular-nums text-emerald-900">{stat.approved.toLocaleString()}</p>
              </button>
              <button
                type="button"
                onClick={() => {
                  if (stat.pendingTo) {
                    navigate(stat.pendingTo);
                    return;
                  }
                  setTabAndUrl(stat.id);
                }}
                className="rounded-lg bg-amber-50 px-2.5 py-2 text-left ring-1 ring-amber-100 transition-colors hover:bg-amber-100/80"
              >
                <p className="text-[10px] font-semibold uppercase tracking-wide text-amber-700">Pending</p>
                <p className="mt-0.5 text-lg font-semibold tabular-nums text-amber-900">{stat.pending.toLocaleString()}</p>
              </button>
            </div>
            <p className="mt-1.5 text-[11px] text-slate-400">{categoryTotals[stat.id].toLocaleString()} total</p>
          </div>
        ))}
      </div>

      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl bg-white px-4 py-3.5 shadow-sm ring-1 ring-slate-200/80">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Approved sources</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
            {approvedSourcesTotal.toLocaleString()}
          </p>
          <p className="mt-0.5 text-xs text-slate-500">
            {(health.data?.sources_enabled ?? 0).toLocaleString()} currently enabled
          </p>
        </div>
        <Link
          to="/admin/jobs"
          className="rounded-xl bg-white px-4 py-3.5 shadow-sm ring-1 ring-slate-200/80 transition-colors hover:ring-slate-300"
        >
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Jobs discovered</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
            {(health.data?.jobs_discovered ?? 0).toLocaleString()}
          </p>
          <p className="mt-0.5 text-xs text-brand-700">Open job listings →</p>
        </Link>
        <Link
          to="/admin/job-sources/live"
          className="rounded-xl bg-white px-4 py-3.5 shadow-sm ring-1 ring-slate-200/80 transition-colors hover:ring-slate-300"
        >
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Live scraping</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
            {(health.data?.sources_crawling ?? health.data?.running ?? 0).toLocaleString()}
          </p>
          <p className="mt-0.5 text-xs text-brand-700">
            {(health.data?.running ?? 0).toLocaleString()} discovery runs →
          </p>
        </Link>
        <Link
          to="/admin/job-sources/failed"
          className="rounded-xl bg-white px-4 py-3.5 shadow-sm ring-1 ring-slate-200/80 transition-colors hover:ring-slate-300"
        >
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Failed / no response</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
            {(health.data?.sources_failed ?? 0).toLocaleString()}
          </p>
          <p className="mt-0.5 text-xs text-brand-700">Review problem sources →</p>
        </Link>
      </div>

      <Tabs tabs={sourceTabs} value={tab} onChange={setTabAndUrl} className="mb-4 w-full" />

      <Card className={cx("overflow-hidden !p-0", sources.isFetching && "opacity-70 transition-opacity")}>
        <div className="space-y-2.5 border-b border-slate-100 bg-slate-50/40 px-3 py-3 sm:px-4">
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative min-w-[12rem] flex-1">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" aria-hidden />
              <input
                type="search"
                aria-label="Search sources"
                value={q}
                onChange={(e) => { setQ(e.target.value); resetPage(); }}
                placeholder={
                  tab === "social"
                    ? "Search LinkedIn or Facebook"
                    : tab === "companies"
                      ? "Search company career sources"
                      : tab === "telegram"
                        ? "Search Telegram channels"
                        : "Search name, key, or URL"
                }
                maxLength={200}
                className="block w-full rounded-lg border-0 bg-white py-1.5 pl-8 pr-3 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-inset focus:ring-brand-600"
              />
            </div>
            {hasFilters ? (
              <button
                type="button"
                className="text-xs font-medium text-brand-700 hover:underline"
                onClick={() => { setQ(""); setRegFilter(""); resetPage(); }}
              >
                Clear
              </button>
            ) : null}
          </div>
          {showAccountFilter ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">Account</span>
              {(
                [
                  { id: "" as RegFilter, label: "Any" },
                  { id: "required" as RegFilter, label: `Needs (${regCounts.required})` },
                  { id: "not_required" as RegFilter, label: `None (${regCounts.not_required})` },
                ]
              ).map((opt) => (
                <button
                  key={opt.id || "reg-all"}
                  type="button"
                  onClick={() => setRegFilter(opt.id)}
                  className={chipClass(regFilter === opt.id, "amber")}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          ) : null}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-3 py-2 sm:px-4">
          <p className="text-xs text-slate-500">
            <span className="font-semibold text-slate-800">{rows.length}</span>
            {" approved showing"}
            {tab !== "social" ? (
              <>
                {" · "}
                <span className="font-semibold text-slate-800">{listTotal.toLocaleString()}</span>
                {" approved total"}
              </>
            ) : null}
          </p>
        </div>

        {sources.isLoading ? <Spinner /> : null}
        {sources.error && !sources.data ? (
          <div className="p-4"><Alert kind="error">{errorMessage(sources.error)}</Alert></div>
        ) : null}
        {sources.data && !sources.isPlaceholderData && listTotal === 0 && rows.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={
                tab === "companies" ? <Building2 className="h-10 w-10" />
                  : tab === "telegram" ? <MessageCircle className="h-10 w-10" />
                    : tab === "social" ? <Share2 className="h-10 w-10" />
                      : <LayoutGrid className="h-10 w-10" />
              }
              title={tabEmptyCopy[tab].title}
            >
              {tabEmptyCopy[tab].body}
            </EmptyState>
          </div>
        ) : null}
        {sources.data && !sources.isPlaceholderData && listTotal > 0 && rows.length === 0 ? (
          <div className="p-6">
            <EmptyState title="No matches">{hasFilters ? "Try a different search or filter." : tabEmptyCopy[tab].body}</EmptyState>
          </div>
        ) : null}

        {rows.length > 0 ? (
          <ul className="divide-y divide-slate-100">
            {rows.map((s) => {
              const kind = resolveKind(s);
              const meta = kindMeta(kind);
              const KindIcon = meta.Icon;
              const companyLabel = (s.company_name || s.name || s.key).replace(/\s+careers$/i, "").trim() || s.name || s.key;
              const companyPath = `/admin/companies/${encodeURIComponent(companyLabel || s.key)}`;
              const host = shortHost(s.website_url || s.career_page_url || s.authorized_url);
              const jobsN = s.jobs_count ?? s.discovered_count ?? 0;
              const appsN = s.applications_count ?? 0;
              const candidatesN = s.candidates_count ?? 0;
              if (kind === "company_career") {
                return (
                  <li key={s.key} className="px-3 py-3 sm:px-4">
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                      <div className="flex min-w-0 items-start gap-3">
                        <SourceListLogo
                          name={companyLabel}
                          logoUrl={s.logo_url}
                          fallback={<KindIcon className="h-4 w-4" aria-hidden />}
                        />
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <Link to={companyPath} className="truncate text-sm font-semibold text-slate-900 hover:text-brand-700 hover:underline">
                              {companyLabel}
                            </Link>
                            <Badge tone={s.admin_verified || s.verified_company ? "green" : "amber"}>
                              {s.admin_verified || s.verified_company ? "Approved" : "Pending"}
                            </Badge>
                            <Badge tone={s.enabled ? "green" : "slate"}>{s.enabled ? "Enabled" : "Disabled"}</Badge>
                          </div>
                          <p className="mt-0.5 truncate text-xs text-slate-500">
                            {[host, s.industry_label].filter(Boolean).join(" · ") || s.key}
                          </p>
                          {s.last_error ? (
                            <p className="mt-1 text-xs text-amber-700">Last scrape failed — open the company profile to fix crawl.</p>
                          ) : null}
                        </div>
                      </div>

                      <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-center sm:gap-3">
                        <div className="grid grid-cols-3 gap-2 sm:flex sm:items-stretch">
                          {[
                            { label: "Jobs", value: jobsN, kind: "jobs" as const },
                            { label: "Applications", value: appsN, kind: "applications" as const },
                            { label: "Candidates", value: candidatesN, kind: "candidates" as const },
                          ].map((stat) => (
                            <button
                              key={stat.label}
                              type="button"
                              className="rounded-lg bg-slate-50 px-2.5 py-1.5 text-center ring-1 ring-slate-200/80 hover:bg-white hover:ring-brand-300 sm:min-w-[4.75rem]"
                              title={`Open ${stat.label.toLowerCase()}`}
                              onClick={() => {
                                if (stat.kind === "jobs") navigate(`/admin/jobs?source=${encodeURIComponent(s.key)}`);
                                else if (stat.kind === "applications") navigate("/admin/applications");
                                else setCandidatesKey(s.key);
                              }}
                            >
                              <p className="text-[10px] font-medium uppercase tracking-wide text-slate-400">{stat.label}</p>
                              <p className="mt-0.5 text-sm font-semibold tabular-nums text-slate-900">{stat.value.toLocaleString()}</p>
                            </button>
                          ))}
                        </div>
                        <div className="rounded-lg bg-slate-50 px-2.5 py-1.5 text-center ring-1 ring-slate-200/80 sm:min-w-[7.5rem]">
                          <p className="text-[10px] font-medium uppercase tracking-wide text-slate-400">Next crawl</p>
                          <p className="mt-0.5 text-xs font-semibold text-slate-900">
                            {s.crawl_status === "crawling"
                              ? "Now"
                              : s.next_crawl_at
                                ? formatDateTime(s.next_crawl_at)
                                : s.enabled
                                  ? "When due"
                                  : "—"}
                          </p>
                        </div>
                        <ButtonLink to={companyPath} size="sm" variant="secondary" className="w-full justify-center sm:w-auto">
                          <Building2 className="h-3.5 w-3.5" aria-hidden /> Open company
                        </ButtonLink>
                      </div>
                    </div>
                    <CrawlStatusBar row={s} />
                    {s.last_error ? (
                      <div className="mt-2">
                        <Alert kind="error">
                          <p className="font-medium">Last scrape failed</p>
                          <p className="mt-0.5">{formatJobSourceError(s.last_error)}</p>
                        </Alert>
                      </div>
                    ) : null}
                    {s.suspension_reason ? (
                      <div className="mt-2">
                        <Alert kind="warning">
                          <p className="font-medium">Suspended</p>
                          <p className="mt-0.5">{s.suspension_reason}</p>
                        </Alert>
                      </div>
                    ) : null}
                  </li>
                );
              }
              return (
                <li key={s.key} className="px-3 py-2.5 sm:px-4">
                  <div className="flex flex-wrap items-center justify-between gap-2.5">
                    <div className="flex min-w-0 flex-1 items-center gap-2.5">
                      <SourceListLogo
                        name={s.name || s.key}
                        logoUrl={s.logo_url}
                        fallback={<KindIcon className="h-4 w-4" aria-hidden />}
                      />
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <p className="truncate font-medium text-slate-900">{s.name || s.key}</p>
                          {kind === "job_portal" ? (
                            <Badge tone={s.admin_verified || s.verified_company ? "green" : "amber"}>
                              {s.admin_verified || s.verified_company ? "Approved" : "Pending"}
                            </Badge>
                          ) : (
                            <Badge tone={authTone(s.authorization_status)}>{s.authorization_status || "pending"}</Badge>
                          )}
                          <Badge tone={s.enabled ? "green" : "slate"}>{s.enabled ? "Enabled" : "Disabled"}</Badge>
                          <Badge tone={registrationRequired(s) ? "amber" : "green"}>
                            {registrationRequired(s) ? "Needs account" : "No account needed"}
                          </Badge>
                        </div>
                        <p className="mt-0.5 truncate text-xs text-slate-500">
                          {host || s.key}
                          {s.crawl_tier ? ` · ${s.crawl_tier}` : null}
                        </p>
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <div className="grid grid-cols-3 gap-2 sm:flex sm:items-stretch">
                        {[
                          { label: "Jobs", value: jobsN, kind: "jobs" as const },
                          { label: "Applications", value: appsN, kind: "applications" as const },
                          { label: "Candidates", value: candidatesN, kind: "candidates" as const },
                        ].map((stat) => (
                          <button
                            key={stat.label}
                            type="button"
                            className="rounded-lg bg-slate-50 px-2.5 py-1.5 text-center ring-1 ring-slate-200/80 hover:bg-white hover:ring-brand-300 sm:min-w-[4.75rem]"
                            title={`Open ${stat.label.toLowerCase()}`}
                            onClick={() => {
                              if (stat.kind === "jobs") navigate(`/admin/jobs?source=${encodeURIComponent(s.key)}`);
                              else if (stat.kind === "applications") navigate("/admin/applications");
                              else setCandidatesKey(s.key);
                            }}
                          >
                            <p className="text-[10px] font-medium uppercase tracking-wide text-slate-400">{stat.label}</p>
                            <p className="mt-0.5 text-sm font-semibold tabular-nums text-slate-900">{stat.value.toLocaleString()}</p>
                          </button>
                        ))}
                      </div>
                      <div className="hidden rounded-lg bg-slate-50 px-2.5 py-1.5 text-center ring-1 ring-slate-200/80 sm:block sm:min-w-[7.5rem]">
                        <p className="text-[10px] font-medium uppercase tracking-wide text-slate-400">Next crawl</p>
                        <p className="mt-0.5 text-xs font-semibold text-slate-900">
                          {s.crawl_status === "crawling"
                            ? "Now"
                            : s.next_crawl_at
                              ? formatDateTime(s.next_crawl_at)
                              : s.enabled
                                ? "When due"
                                : "—"}
                        </p>
                      </div>
                    </div>
                  </div>

                  <CrawlStatusBar row={s} />
                  {s.last_error ? (
                    <div className="mt-2">
                      <Alert kind="error">
                        <p className="font-medium">Last scrape failed</p>
                        <p className="mt-0.5">{formatJobSourceError(s.last_error)}</p>
                      </Alert>
                    </div>
                  ) : null}
                  {s.suspension_reason ? (
                    <div className="mt-2">
                      <Alert kind="warning">
                        <p className="font-medium">Suspended</p>
                        <p className="mt-0.5">{s.suspension_reason}</p>
                      </Alert>
                    </div>
                  ) : null}

                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {s.access_method === "browser_search" ? (
                      <Button size="sm" variant="secondary" loading={busy} onClick={() => (s.enabled ? setAction({ kind: "disable", row: s }) : toggle.mutate(s))}>
                        {s.enabled ? "Disable" : "Enable"}
                      </Button>
                    ) : (
                      <>
                        {s.authorization_status !== "approved" && s.authorization_status !== "unsupported" ? (
                          <Button size="sm" loading={busy} onClick={() => { setTerms(s.authorized_url || ""); setAction({ kind: "approve", row: s }); }}>Approve</Button>
                        ) : null}
                        {s.authorization_status === "approved" ? (
                          <>
                            <Button size="sm" variant="secondary" loading={busy} onClick={() => (s.enabled ? setAction({ kind: "disable", row: s }) : toggle.mutate(s))}>
                              {s.enabled ? "Disable" : "Enable"}
                            </Button>
                            <Button
                              size="sm"
                              loading={busy}
                              disabled={!s.enabled}
                              title="Scrape now — bypasses the crawl interval; new employers go to Companies → Pending"
                              onClick={() => discover.mutate(s)}
                            >
                              Scrape now
                            </Button>
                            {kind === "telegram_channel" ? (
                              <Button size="sm" variant="secondary" loading={busy} disabled={!s.enabled} onClick={() => tgSync.mutate(s)}>
                                Telegram sync
                              </Button>
                            ) : null}
                            <Button size="sm" variant="danger" loading={busy} onClick={() => setAction({ kind: "suspend", row: s })}>Suspend</Button>
                          </>
                        ) : null}
                      </>
                    )}
                    {s.authorized_url ? (
                      <a className="inline-flex items-center gap-1 self-center text-xs font-medium text-brand-700 hover:underline" href={s.authorized_url} target="_blank" rel="noreferrer">
                        <ExternalLink className="h-3 w-3" aria-hidden />
                        {meta.openLabel}
                      </a>
                    ) : null}
                    <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
                      <span className="font-medium">Crawl interval</span>
                      <select
                        aria-label={`Crawl interval for ${s.key}`}
                        className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-800"
                        value={s.crawl_tier || "normal"}
                        disabled={busy}
                        onChange={(e) => setTier.mutate({ row: s, tier: e.target.value })}
                      >
                        <option value="hot">Hot · every 3h · P1</option>
                        <option value="normal">Normal · every 24h · P2</option>
                        <option value="quiet">Quiet · every 7d · P3</option>
                        <option value="paused">Paused · no auto crawl</option>
                      </select>
                    </label>
                    <Button size="sm" variant="ghost" onClick={() => openInstructions(s)}>
                      <BookOpen className="h-3.5 w-3.5" aria-hidden /> Instructions
                    </Button>
                    <Button size="sm" variant="ghost" title="Open discovery run history for this source" onClick={() => setRunsKey(s.key)}>
                      View runs
                    </Button>
                  </div>
                </li>
              );
            })}
          </ul>
        ) : null}

        {listTotal > 0 && tab !== "social" ? (
          <div className="border-t border-slate-100 px-3 py-3 sm:px-4">
            <Pagination page={sources.data?.page ?? page} pageSize={sources.data?.page_size ?? PAGE_SIZE} total={listTotal} onPage={setPage} />
          </div>
        ) : null}
      </Card>
      <ConfirmDialog
        open={action !== null}
        title={action?.kind === "approve" ? "Approve this source?" : action?.kind === "suspend" ? "Suspend this source?" : "Disable this source?"}
        confirmLabel={action?.kind === "approve" ? "Approve" : action?.kind === "suspend" ? "Suspend" : "Disable"}
        danger={action?.kind !== "approve"}
        loading={approve.isPending || suspend.isPending || toggle.isPending}
        onClose={() => setAction(null)}
        onConfirm={() => {
          if (!action) return;
          if (action.kind === "approve") approve.mutate(action.row);
          else if (action.kind === "suspend") suspend.mutate(action.row);
          else toggle.mutate(action.row);
        }}
        message={action?.kind === "approve" ? (
          <div className="space-y-3">
            <p className="text-sm text-slate-600">{action.row.name || action.row.key} will be searched when agents run a job search. Record why this public source is allowed.</p>
            <TextInput label="Permission basis (min 8 characters)" value={basis} onChange={setBasis} />
            <TextInput label="Terms or policy reference" value={terms} onChange={setTerms} />
          </div>
        ) : action?.kind === "suspend" ? (
          <div className="space-y-3">
            <p className="text-sm text-slate-600">{action.row.name || action.row.key} stops being searched.</p>
            <TextInput label="Reason" value={reason} onChange={setReason} />
          </div>
        ) : (
          <p className="text-sm text-slate-600">{action?.row.name || action?.row.key} is no longer searched until you enable it again.</p>
        )}
      />
      <Modal
        open={Boolean(instrRow)}
        onClose={closeInstructions}
        title={`Apply guide · ${instrRow?.name || instrRow?.key || ""}`}
        size="xl"
        footer={(
          <>
            <Button variant="secondary" onClick={closeInstructions}>Cancel</Button>
            <Button
              loading={saveInstructions.isPending}
              disabled={instr.summary.trim().length < 8 || !instrSteps.some((s) => s.trim())}
              onClick={() => saveInstructions.mutate()}
            >
              Save for agents
            </Button>
          </>
        )}
      >
        <p className="mb-4 text-sm leading-relaxed text-slate-600">
          Write a clear playbook for Internal Agents: how to search listings, when login is needed, and how apply works.
          {instr.is_custom ? "" : " Showing the built-in default — edit and save to customize."}
        </p>
        <div className="space-y-5">
          <TextArea
            label="Overview"
            value={instr.summary}
            onChange={(v) => setInstr((prev) => ({ ...prev, summary: v }))}
            rows={3}
            hint="One short paragraph agents read first."
          />
          <div className="rounded-lg border border-slate-200 bg-slate-50/80 px-4 py-3">
            <p className="mb-2 text-sm font-medium text-slate-700">Before you start</p>
            <div className="flex flex-wrap gap-4 text-sm text-slate-700">
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={instr.login_required_to_search}
                  onChange={(e) => setInstr((prev) => ({ ...prev, login_required_to_search: e.target.checked }))}
                />
                Login needed to search
              </label>
              <label className="inline-flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={instr.login_required_to_apply}
                  onChange={(e) => setInstr((prev) => ({ ...prev, login_required_to_apply: e.target.checked }))}
                />
                Login needed to apply (agent vault)
              </label>
            </div>
            <fieldset className="mt-3">
              <legend className="mb-2 text-sm font-medium text-slate-700">Apply modes</legend>
              <div className="flex flex-wrap gap-2">
                {APPLY_MODE_OPTIONS.map((opt) => {
                  const on = instr.apply_modes.includes(opt.value);
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      aria-pressed={on}
                      onClick={() =>
                        setInstr((prev) => ({
                          ...prev,
                          apply_modes: on
                            ? prev.apply_modes.filter((m) => m !== opt.value)
                            : [...prev.apply_modes, opt.value],
                        }))
                      }
                      className={
                        on
                          ? "rounded-lg bg-brand-50 px-2.5 py-1 text-xs font-medium text-brand-800 ring-1 ring-brand-200"
                          : "rounded-lg bg-white px-2.5 py-1 text-xs font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
                      }
                    >
                      {opt.label}
                    </button>
                  );
                })}
              </div>
            </fieldset>
          </div>
          <ApplyInstructionsStepEditor steps={instrSteps} onChange={setInstrSteps} />
          <TextArea
            label="Notes"
            value={instr.notes}
            onChange={(v) => setInstr((prev) => ({ ...prev, notes: v }))}
            rows={2}
            hint="Optional caveats (aggregators, ATS hosts, etc.)."
          />
        </div>
      </Modal>
      <Modal open={Boolean(runsKey)} onClose={() => setRunsKey(null)} title={`Discovery runs · ${runsKey || ""}`} size="lg">
        {runs.isLoading ? <Spinner /> : runs.error ? <Alert kind="error">{errorMessage(runs.error)}</Alert> : !runs.data?.length ? (
          <EmptyState title="No runs yet">Use Scrape now on an approved, enabled source.</EmptyState>
        ) : (
          <ul className="divide-y divide-slate-100 text-sm">
            {runs.data.map((r) => (
              <li key={String(r.id)} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>
                  <Badge tone={r.status === "succeeded" || r.status === "completed" ? "green" : r.status === "failed" ? "red" : "slate"}>{r.status}</Badge>
                  <span className="ml-2 text-slate-600">
                    {r.jobs_discovered} discovered · {r.duplicates} dupes
                    {(r.companies_created ?? 0) > 0 ? ` · ${r.companies_created} new companies` : ""}
                    {r.failure_category ? ` · ${r.failure_category}` : ""}
                  </span>
                </span>
                <span className="text-xs text-slate-500">{r.finished_at ? formatDateTime(r.finished_at) : r.started_at ? formatDateTime(r.started_at) : "—"}</span>
              </li>
            ))}
          </ul>
        )}
      </Modal>
      <Modal
        open={Boolean(candidatesKey)}
        onClose={() => setCandidatesKey(null)}
        title={`Candidates · ${candidates.data?.source_name || candidatesKey || ""}`}
        size="lg"
      >
        {candidates.isLoading ? (
          <Spinner />
        ) : candidates.error ? (
          <Alert kind="error">{errorMessage(candidates.error)}</Alert>
        ) : !candidates.data?.items.length ? (
          <EmptyState title="No candidates yet">
            Candidates appear here after someone applies to jobs from this source.
          </EmptyState>
        ) : (
          <>
            <p className="mb-3 text-sm text-slate-600">
              {candidates.data.jobs_count.toLocaleString()} jobs · {candidates.data.applications_count.toLocaleString()} applications ·{" "}
              {candidates.data.candidates_count.toLocaleString()} candidates
            </p>
            <ul className="divide-y divide-slate-100 text-sm">
              {candidates.data.items.map((c) => (
                <li key={c.user_id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <Link to={`/admin/users/${c.user_id}`} className="font-medium text-brand-700 hover:underline">
                    {c.user_email || c.user_id}
                  </Link>
                  <span className="text-xs text-slate-500">
                    {c.applications} app{c.applications === 1 ? "" : "s"}
                    {c.applied ? ` · ${c.applied} applied` : ""}
                    {c.last_seen ? ` · ${formatDateTime(c.last_seen)}` : ""}
                  </span>
                </li>
              ))}
            </ul>
          </>
        )}
      </Modal>
    </>
  );
}
