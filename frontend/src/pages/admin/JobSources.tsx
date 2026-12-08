import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { BookOpen, Building2, ExternalLink, LayoutGrid, RefreshCw, Rss } from "lucide-react";
import { ApplyInstructionsStepEditor } from "../../components/ApplyInstructionsGuide";
import { TextArea, TextInput } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { adminJobSources, type JobSourceRow } from "../../services/endpoints";
import type { JobSourceApplyInstructions } from "../../types";

const APPLY_MODE_OPTIONS = [
  { value: "manual", label: "Manual (agent in browser)" },
  { value: "easy_apply", label: "Easy Apply" },
  { value: "desktop", label: "Desktop agent" },
  { value: "portal", label: "Employer / ATS portal" },
  { value: "mail", label: "Email apply" },
] as const;

type SourceKind = "job_portal" | "company_career" | "public_feed";
type KindFilter = "" | SourceKind;
type RegFilter = "" | "required" | "not_required";
type StandardFilter = "" | "mnc" | "msme" | "startup";
type IndustryFilter = string;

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

function slugify(value: string): string {
  return value.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 64);
}

function resolveKind(row: JobSourceRow): SourceKind {
  if (row.source_kind === "company_career" || row.source_kind === "job_portal" || row.source_kind === "public_feed") {
    return row.source_kind;
  }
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
  return { label: "Job portal", tone: "blue", openLabel: "Open job portal", Icon: LayoutGrid };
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
  const [name, setName] = useState("");
  const [key, setKey] = useState("");
  const [feedUrl, setFeedUrl] = useState("");
  const [accessMethod, setAccessMethod] = useState<"browser_search" | "public_feed">("browser_search");
  const [action, setAction] = useState<{ kind: "approve" | "suspend" | "disable"; row: JobSourceRow } | null>(null);
  const [basis, setBasis] = useState("Public job listing page available without login");
  const [terms, setTerms] = useState("");
  const [reason, setReason] = useState("Suspended by admin");
  const [runsKey, setRunsKey] = useState<string | null>(null);
  const [instrRow, setInstrRow] = useState<JobSourceRow | null>(null);
  const [instr, setInstr] = useState<JobSourceApplyInstructions>(emptyInstr);
  const [instrSteps, setInstrSteps] = useState<string[]>([""]);
  const [urlsRow, setUrlsRow] = useState<JobSourceRow | null>(null);
  const [websiteUrl, setWebsiteUrl] = useState("");
  const [careerPageUrl, setCareerPageUrl] = useState("");
  const [kindFilter, setKindFilter] = useState<KindFilter>("");
  const [regFilter, setRegFilter] = useState<RegFilter>("");
  const [standardFilter, setStandardFilter] = useState<StandardFilter>("");
  const [industryFilter, setIndustryFilter] = useState<IndustryFilter>("");
  const [q, setQ] = useState("");
  const search = useDebounced(q.trim().toLowerCase());
  const sources = useQuery({ queryKey: ["admin", "job-sources"], queryFn: adminJobSources.list });
  const health = useQuery({ queryKey: ["admin", "job-sources", "health"], queryFn: adminJobSources.health });
  const runs = useQuery({
    queryKey: ["admin", "job-sources", "runs", runsKey],
    queryFn: () => adminJobSources.runs(runsKey!),
    enabled: Boolean(runsKey),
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

  const add = useMutation({
    mutationFn: () => adminJobSources.register({
      key: (key.trim() || slugify(name)).toLowerCase(),
      name: name.trim(),
      feed_url: feedUrl.trim(),
      access_method: accessMethod,
    }),
    onSuccess: () => {
      done(accessMethod === "browser_search" ? "Job board added and enabled." : "Job feed added. Approve it, then enable it.");
      setName("");
      setKey("");
      setFeedUrl("");
    },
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
    onSuccess: (r) => done(`Discovery finished${r.status ? `: ${r.status}` : ""}.`),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const openSiteUrls = (row: JobSourceRow) => {
    setUrlsRow(row);
    setWebsiteUrl(row.website_url || "");
    setCareerPageUrl(row.career_page_url || "");
  };
  const closeSiteUrls = () => {
    setUrlsRow(null);
    setWebsiteUrl("");
    setCareerPageUrl("");
  };
  const saveSiteUrls = useMutation({
    mutationFn: () =>
      adminJobSources.saveSiteUrls(urlsRow!.key, {
        website_url: websiteUrl.trim(),
        career_page_url: careerPageUrl.trim(),
      }),
    onSuccess: () => {
      closeSiteUrls();
      done("Website and career page URLs saved.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const busy = add.isPending || approve.isPending || suspend.isPending || toggle.isPending || discover.isPending || saveInstructions.isPending || saveSiteUrls.isPending;
  const allRows = sources.data ?? [];
  const kindCounts = useMemo(() => {
    const counts = { job_portal: 0, company_career: 0, public_feed: 0 };
    for (const row of allRows) counts[resolveKind(row)] += 1;
    return counts;
  }, [allRows]);
  const regCounts = useMemo(() => {
    let required = 0;
    let notRequired = 0;
    for (const row of allRows) {
      if (registrationRequired(row)) required += 1;
      else notRequired += 1;
    }
    return { required, not_required: notRequired };
  }, [allRows]);
  const standardCounts = useMemo(() => {
    const counts = { mnc: 0, msme: 0, startup: 0 };
    for (const row of allRows) {
      if (resolveKind(row) !== "company_career") continue;
      const std = (row.company_standard || "").toLowerCase();
      if (std === "mnc" || std === "msme" || std === "startup") counts[std] += 1;
    }
    return counts;
  }, [allRows]);
  const industryOptions = useMemo(() => {
    const map = new Map<string, { slug: string; label: string; count: number }>();
    for (const row of allRows) {
      if (resolveKind(row) !== "company_career") continue;
      const slug = (row.industry || "").trim();
      const label = (row.industry_label || slug || "Other").trim();
      if (!slug) continue;
      const prev = map.get(slug);
      if (prev) prev.count += 1;
      else map.set(slug, { slug, label, count: 1 });
    }
    return [...map.values()].sort((a, b) => b.count - a.count || a.label.localeCompare(b.label));
  }, [allRows]);
  const rows = useMemo(() => {
    return allRows.filter((row) => {
      const kind = resolveKind(row);
      if (kindFilter && kind !== kindFilter) return false;
      const needsAccount = registrationRequired(row);
      if (regFilter === "required" && !needsAccount) return false;
      if (regFilter === "not_required" && needsAccount) return false;
      if (standardFilter) {
        if (kind !== "company_career" || (row.company_standard || "").toLowerCase() !== standardFilter) return false;
      }
      if (industryFilter) {
        if (kind !== "company_career" || (row.industry || "") !== industryFilter) return false;
      }
      if (!search) return true;
      const hay = `${row.name} ${row.key} ${row.authorized_url} ${row.website_url || ""} ${row.career_page_url || ""} ${row.company_standard_label || ""} ${row.industry_label || ""}`.toLowerCase();
      return hay.includes(search);
    });
  }, [allRows, kindFilter, regFilter, standardFilter, industryFilter, search]);

  return (
    <>
      <PageHeader
        title="Job sources"
        description="Job portals and company career sites used for public discovery. No API keys here — when a candidate must sign in to apply, the Internal Agent handles that login."
        actions={
          <Button variant="secondary" size="sm" loading={sources.isFetching} onClick={refresh}>
            <RefreshCw className="h-4 w-4" aria-hidden /> Refresh
          </Button>
        }
      />

      <Card title="Add job source" className="mb-6">
        <div className="grid gap-3 sm:grid-cols-3">
          <TextInput
            label="Name"
            value={name}
            onChange={(v) => { setName(v); if (!key) return; }}
            placeholder="Acme careers"
          />
          <TextInput
            label="Key (short id)"
            value={key}
            onChange={setKey}
            placeholder={slugify(name) || "acme-careers"}
            hint="Leave blank to generate from name."
          />
          <div>
            <label className="block text-sm font-medium text-slate-700" htmlFor="source-type">Source type</label>
            <select
              id="source-type"
              value={accessMethod}
              onChange={(e) => setAccessMethod(e.target.value as "browser_search" | "public_feed")}
              className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
            >
              <option value="browser_search">Public job board URL (browser search)</option>
              <option value="public_feed">Public RSS / Atom feed</option>
            </select>
          </div>
        </div>
        <TextInput
          label={accessMethod === "browser_search" ? "Public job board URL" : "Public feed URL"}
          value={feedUrl}
          onChange={setFeedUrl}
          placeholder={accessMethod === "browser_search" ? "https://example.com/jobs" : "https://example.com/jobs.rss"}
          className="mt-3"
        />
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button
            loading={add.isPending}
            disabled={!feedUrl.trim() || !(key.trim() || slugify(name))}
            onClick={() => add.mutate()}
          >
            Add source
          </Button>
          <span className="text-xs text-slate-500">
            Enabled sources are searched when an Internal Agent clicks Approve &amp; Run. Candidate site logins are collected by the agent when needed — not by this page.
          </span>
        </div>
      </Card>

      {health.data ? (
        <Card title="Discovery health" className="mb-6">
          <dl className="grid gap-3 text-sm sm:grid-cols-4">
            <div><dt className="text-xs text-slate-500">Discovery</dt><dd className="font-medium">{health.data.discovery_enabled ? "Enabled" : "Off"}</dd></div>
            <div><dt className="text-xs text-slate-500">Sources</dt><dd className="font-medium">{health.data.sources_enabled}/{health.data.sources_total} enabled · {health.data.sources_approved} approved</dd></div>
            <div><dt className="text-xs text-slate-500">Running now</dt><dd className="font-medium">{health.data.running}</dd></div>
            <div><dt className="text-xs text-slate-500">Failures / rate limits</dt><dd className="font-medium">{health.data.failure_count} / {health.data.rate_limit_count}</dd></div>
          </dl>
          <p className="mt-2 text-xs text-slate-500">Last success: {health.data.last_success_at ? formatDateTime(health.data.last_success_at) : "Never"}</p>
        </Card>
      ) : null}

      <Card className="mb-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[14rem] flex-1">
            <TextInput
              label="Search sources"
              value={q}
              onChange={setQ}
              placeholder="Name, key, or URL"
            />
          </div>
          <div className="flex flex-wrap gap-2 pb-0.5">
            {(
              [
                { id: "" as KindFilter, label: `All (${allRows.length})` },
                { id: "job_portal" as KindFilter, label: `Job portals (${kindCounts.job_portal})` },
                { id: "company_career" as KindFilter, label: `Company career sites (${kindCounts.company_career})` },
                { id: "public_feed" as KindFilter, label: `Feeds (${kindCounts.public_feed})` },
              ]
            ).map((opt) => (
              <button
                key={opt.id || "all"}
                type="button"
                onClick={() => setKindFilter(opt.id)}
                className={
                  kindFilter === opt.id
                    ? "rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-medium text-white"
                    : "rounded-lg bg-white px-3 py-1.5 text-xs font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
                }
              >
                {opt.label}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap gap-2 pb-0.5">
            {(
              [
                { id: "" as RegFilter, label: "Any account need" },
                { id: "required" as RegFilter, label: `Needs account (${regCounts.required})` },
                { id: "not_required" as RegFilter, label: `No account needed (${regCounts.not_required})` },
              ]
            ).map((opt) => (
              <button
                key={opt.id || "reg-all"}
                type="button"
                onClick={() => setRegFilter(opt.id)}
                className={
                  regFilter === opt.id
                    ? "rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-medium text-white"
                    : "rounded-lg bg-white px-3 py-1.5 text-xs font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
                }
              >
                {opt.label}
              </button>
            ))}
          </div>
          <div className="flex flex-wrap gap-2 pb-0.5">
            {(
              [
                { id: "" as StandardFilter, label: "Any company size" },
                { id: "mnc" as StandardFilter, label: `MNC (${standardCounts.mnc})` },
                { id: "msme" as StandardFilter, label: `MSME (${standardCounts.msme})` },
                { id: "startup" as StandardFilter, label: `Startup (${standardCounts.startup})` },
              ]
            ).map((opt) => (
              <button
                key={opt.id || "std-all"}
                type="button"
                onClick={() => {
                  setStandardFilter(opt.id);
                  if (opt.id) setKindFilter("company_career");
                }}
                className={
                  standardFilter === opt.id
                    ? "rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-medium text-white"
                    : "rounded-lg bg-white px-3 py-1.5 text-xs font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
                }
              >
                {opt.label}
              </button>
            ))}
          </div>
          <div className="min-w-[12rem]">
            <label className="block text-sm font-medium text-slate-700" htmlFor="industry-filter">Industry</label>
            <select
              id="industry-filter"
              value={industryFilter}
              onChange={(e) => {
                const value = e.target.value;
                setIndustryFilter(value);
                if (value) setKindFilter("company_career");
              }}
              className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
            >
              <option value="">All industries</option>
              {industryOptions.map((opt) => (
                <option key={opt.slug} value={opt.slug}>
                  {opt.label} ({opt.count})
                </option>
              ))}
            </select>
          </div>
        </div>
      </Card>

      <Card title={`Sources (${rows.length.toLocaleString()}${rows.length !== allRows.length ? ` of ${allRows.length.toLocaleString()}` : ""})`}>
        {sources.isLoading ? <Spinner /> : null}
        {sources.error && !sources.data ? <Alert kind="error">{errorMessage(sources.error)}</Alert> : null}
        {sources.data && allRows.length === 0 ? (
          <EmptyState title="No job sources yet">Add a public job portal, career site, or feed above.</EmptyState>
        ) : null}
        {sources.data && allRows.length > 0 && rows.length === 0 ? (
          <EmptyState title="No matches">Try a different search or filter.</EmptyState>
        ) : null}
        {rows.length > 0 ? (
          <ul className="divide-y divide-slate-100">
            {rows.map((s) => {
              const kind = resolveKind(s);
              const meta = kindMeta(kind);
              const KindIcon = meta.Icon;
              return (
                <li key={s.key} className="py-4 first:pt-0 last:pb-0">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex min-w-0 gap-3">
                      <div className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-slate-50 ring-1 ring-slate-200/80">
                        <KindIcon className="h-5 w-5 text-slate-500" aria-hidden />
                      </div>
                      <div className="min-w-0">
                        <p className="truncate font-medium text-slate-900">{s.name || s.key}</p>
                        <p className="mt-0.5 truncate text-xs text-slate-500">
                          <span className="font-medium text-slate-600">{meta.label}</span>
                          <span className="text-slate-300"> · </span>
                          {s.key}
                          {(s.website_url || s.career_page_url || s.authorized_url) ? (
                            <>
                              <span className="text-slate-300"> · </span>
                              {shortHost(s.website_url || s.career_page_url || s.authorized_url)}
                            </>
                          ) : kind === "company_career" ? (
                            <>
                              <span className="text-slate-300"> · </span>
                              <span className="text-amber-700">Website not set</span>
                            </>
                          ) : null}
                        </p>
                        {kind === "company_career" ? (
                          <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1">
                            {s.website_url ? (
                              <a
                                className="inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"
                                href={s.website_url}
                                target="_blank"
                                rel="noreferrer"
                              >
                                <ExternalLink className="h-3 w-3" aria-hidden />
                                Website
                              </a>
                            ) : (
                              <span className="text-xs text-slate-400">Website not set</span>
                            )}
                            {s.career_page_url ? (
                              <a
                                className="inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"
                                href={s.career_page_url}
                                target="_blank"
                                rel="noreferrer"
                              >
                                <ExternalLink className="h-3 w-3" aria-hidden />
                                Career page
                              </a>
                            ) : (
                              <span className="text-xs text-amber-700">No dedicated career page</span>
                            )}
                            <button
                              type="button"
                              onClick={() => openSiteUrls(s)}
                              className="text-xs font-medium text-slate-600 underline-offset-2 hover:underline"
                            >
                              Edit URLs
                            </button>
                          </div>
                        ) : s.authorized_url ? (
                          <a
                            className="mt-1.5 inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"
                            href={s.authorized_url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            <ExternalLink className="h-3 w-3" aria-hidden />
                            {meta.openLabel}
                          </a>
                        ) : null}
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={meta.tone}>{s.source_kind_label || meta.label}</Badge>
                      {kind === "company_career" && s.company_standard_label ? (
                        <Badge tone={s.company_standard === "mnc" ? "blue" : s.company_standard === "startup" ? "amber" : "slate"}>
                          {s.company_standard_label}
                        </Badge>
                      ) : null}
                      {kind === "company_career" && s.industry_label ? (
                        <Badge tone="slate">{s.industry_label}</Badge>
                      ) : null}
                      <Badge tone={registrationRequired(s) ? "amber" : "green"}>
                        {registrationRequired(s) ? "Needs account" : "No account needed"}
                      </Badge>
                      {s.access_method === "public_feed" ? (
                        <Badge tone={authTone(s.authorization_status)}>{s.authorization_status || "pending"}</Badge>
                      ) : null}
                      <Badge tone={s.enabled ? "green" : "slate"}>{s.enabled ? "Enabled" : "Disabled"}</Badge>
                    </div>
                  </div>

                  <dl className="mt-3 grid gap-x-4 gap-y-2 text-xs text-slate-600 sm:grid-cols-4">
                    <div><dt className="text-slate-400">Jobs found</dt><dd className="font-medium text-slate-800">{s.discovered_count.toLocaleString()}</dd></div>
                    <div><dt className="text-slate-400">Duplicates</dt><dd className="font-medium text-slate-800">{s.duplicate_count.toLocaleString()}</dd></div>
                    <div><dt className="text-slate-400">Failures</dt><dd className="font-medium text-slate-800">{s.failure_count.toLocaleString()}</dd></div>
                    <div>
                      <dt className="text-slate-400">Last success</dt>
                      <dd className="font-medium text-slate-800">{s.last_success_at ? formatDateTime(s.last_success_at) : "Never"}</dd>
                    </div>
                  </dl>
                  {s.last_error ? <p className="mt-2 text-xs text-red-700">Last error: {s.last_error}</p> : null}
                  {s.suspension_reason ? <p className="mt-2 text-xs text-amber-700">Suspended: {s.suspension_reason}</p> : null}

                  <div className="mt-3 flex flex-wrap gap-2">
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
                            <Button size="sm" variant="secondary" loading={busy} disabled={!s.enabled} onClick={() => discover.mutate(s)}>
                              Run discovery now
                            </Button>
                            <Button size="sm" variant="danger" loading={busy} onClick={() => setAction({ kind: "suspend", row: s })}>Suspend</Button>
                          </>
                        ) : null}
                      </>
                    )}
                    <Button size="sm" variant="ghost" onClick={() => openInstructions(s)}>
                      <BookOpen className="h-3.5 w-3.5" aria-hidden /> Instructions
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => setRunsKey(s.key)}>Runs</Button>
                  </div>
                </li>
              );
            })}
          </ul>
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
        open={Boolean(urlsRow)}
        onClose={closeSiteUrls}
        title={`Website & career page · ${urlsRow?.name || urlsRow?.key || ""}`}
        size="lg"
        footer={(
          <>
            <Button variant="secondary" onClick={closeSiteUrls}>Cancel</Button>
            <Button
              loading={saveSiteUrls.isPending}
              disabled={!websiteUrl.trim() && !careerPageUrl.trim()}
              onClick={() => saveSiteUrls.mutate()}
            >
              Save URLs
            </Button>
          </>
        )}
      >
        <p className="mb-4 text-sm leading-relaxed text-slate-600">
          Store the company&apos;s main website and a dedicated careers/jobs page separately. Agents use the career page when present.
        </p>
        <div className="space-y-3">
          <TextInput
            label="Main website"
            value={websiteUrl}
            onChange={setWebsiteUrl}
            placeholder="https://example.com"
            hint="Corporate homepage (not Google search)."
          />
          <TextInput
            label="Dedicated career page"
            value={careerPageUrl}
            onChange={setCareerPageUrl}
            placeholder="https://example.com/careers"
            hint="Optional. Careers, jobs, or hiring URL when the company has one."
          />
        </div>
      </Modal>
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
          <EmptyState title="No runs yet">Run discovery on an approved, enabled source.</EmptyState>
        ) : (
          <ul className="divide-y divide-slate-100 text-sm">
            {runs.data.map((r) => (
              <li key={String(r.id)} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>
                  <Badge tone={r.status === "succeeded" || r.status === "completed" ? "green" : r.status === "failed" ? "red" : "slate"}>{r.status}</Badge>
                  <span className="ml-2 text-slate-600">{r.jobs_discovered} discovered · {r.duplicates} dupes</span>
                </span>
                <span className="text-xs text-slate-500">{r.finished_at ? formatDateTime(r.finished_at) : r.started_at ? formatDateTime(r.started_at) : "—"}</span>
              </li>
            ))}
          </ul>
        )}
      </Modal>
    </>
  );
}
