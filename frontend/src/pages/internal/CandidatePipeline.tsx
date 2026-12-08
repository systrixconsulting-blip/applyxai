import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Briefcase, ExternalLink, Eye, FileText, Gift, Link2, Mail, Pencil, Plus, RefreshCw, Search, ShieldAlert, ShieldCheck,
  ShieldQuestion, Sparkles, Trash2, Undo2, Users,
} from "lucide-react";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, Spinner } from "../../components/ui";
import { Select, TextArea, TextInput } from "../../components/form";
import { formatDate, formatDateTime, STATUS_LABELS } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { staff } from "../../services/endpoints";
import type {
  CandidateInterview, CandidateInterviewInput, CandidateOffer, CandidateOfferInput, CompanyAiReview, InterviewMode, InterviewStatus,
  JobApplyVia, JobScope, JobVerification, OfferStatus, PipelineApplication,
} from "../../types";
import { Table, Td } from "../admin/shared";

type Tone = "blue" | "green" | "red" | "slate" | "amber" | "brand";

export function sourceLabel(key: string | undefined): string {
  if (!key) return "—";
  return key.replace(/[-_]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

const APPLICATION_TONES: Record<string, Tone> = {
  applied: "green", failed: "red", skipped: "slate", running: "blue", queued: "blue", external: "amber",
  discovered: "slate", cancelled: "slate",
};

export function ApplicationBadge({ status }: { status: string | null }) {
  if (!status) return <span className="text-slate-400">—</span>;
  return <Badge tone={APPLICATION_TONES[status] ?? "slate"}>{(STATUS_LABELS as Record<string, string>)[status] ?? sourceLabel(status)}</Badge>;
}

/** Mail apply (hiring email) vs link apply (web URL) for the jobs table. */
export function ApplyViaBadge({ via }: { via?: JobApplyVia | null }) {
  if (!via || via === "none") return <span className="text-slate-400">—</span>;
  if (via === "both") {
    return (
      <span className="inline-flex flex-wrap gap-1">
        <Badge tone="blue"><span className="inline-flex items-center gap-1"><Mail className="h-3.5 w-3.5" aria-hidden />Mail</span></Badge>
        <Badge tone="slate"><span className="inline-flex items-center gap-1"><Link2 className="h-3.5 w-3.5" aria-hidden />Link</span></Badge>
      </span>
    );
  }
  if (via === "mail") {
    return <Badge tone="blue"><span className="inline-flex items-center gap-1"><Mail className="h-3.5 w-3.5" aria-hidden />Mail apply</span></Badge>;
  }
  return <Badge tone="slate"><span className="inline-flex items-center gap-1"><Link2 className="h-3.5 w-3.5" aria-hidden />Link apply</span></Badge>;
}

function JobLink({ url }: { url: string }) {
  if (!url) return <span className="text-slate-400">—</span>;
  return (
    <a href={url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">
      Open <ExternalLink className="h-3.5 w-3.5" aria-hidden />
    </a>
  );
}

/* ----------------------------------------------------------------- Jobs */

export const VERIFY_ICON: Record<JobVerification["tone"], ReactNode> = {
  green: <ShieldCheck className="h-3.5 w-3.5" aria-hidden />,
  amber: <ShieldQuestion className="h-3.5 w-3.5" aria-hidden />,
  red: <ShieldAlert className="h-3.5 w-3.5" aria-hidden />,
  slate: <ShieldQuestion className="h-3.5 w-3.5" aria-hidden />,
};
export const VERIFY_BOX: Record<JobVerification["tone"], string> = {
  green: "border-emerald-200 bg-emerald-50 text-emerald-900",
  amber: "border-amber-200 bg-amber-50 text-amber-900",
  red: "border-red-200 bg-red-50 text-red-900",
  slate: "border-slate-200 bg-slate-50 text-slate-700",
};

export function VerifiedBadge({ v }: { v?: JobVerification | null }) {
  if (!v) {
    return (
      <span title="Not checked yet. Open View to run the strict check.">
        <Badge tone="slate"><span className="inline-flex items-center gap-1">{VERIFY_ICON.slate}Not checked</span></Badge>
      </span>
    );
  }
  return (
    <span title={v.summary || v.label}>
      <Badge tone={v.tone}><span className="inline-flex items-center gap-1">{VERIFY_ICON[v.tone]}{v.label}</span></Badge>
    </span>
  );
}

export function money(n: number | null, currency: string): string {
  if (n == null) return "";
  return `${currency || "₹"} ${n.toLocaleString("en-IN")}`;
}

export function Fact({ label, value }: { label: string; value: ReactNode }) {
  if (value === "" || value == null) return null;
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-900">{value}</dd>
    </div>
  );
}

export function SkillChips({ title, skills, tone }: { title: string; skills: string[]; tone: Tone }) {
  if (!skills.length) return null;
  return (
    <div>
      <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">{title}</p>
      <div className="flex flex-wrap gap-1.5">{skills.map((s) => <Badge key={s} tone={tone}>{s}</Badge>)}</div>
    </div>
  );
}

const AI_VERDICT: Record<CompanyAiReview["verdict"], string> = {
  genuine: "Real, established employer", doubt: "Could not confirm this employer", scam: "Likely scam or impersonation",
};

/** What the AI concluded about the employer: verdict, how sure it is, and the reasons it gave. */
export function AiCompanyCheck({ review }: { review: CompanyAiReview }) {
  const kind = review.company_type.replace(/_/g, " ");
  return (
    <div className="mt-3 rounded-lg bg-white/70 p-3 text-sm text-slate-800 ring-1 ring-black/5">
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1 font-semibold">
        <Sparkles className="h-4 w-4 text-brand-700" aria-hidden /> AI company check: {AI_VERDICT[review.verdict]}
        <span className="text-xs font-normal text-slate-500">{review.confidence}% sure{kind && kind !== "unknown" ? ` · ${kind}` : ""}</span>
      </p>
      {review.summary && <p className="mt-1">{review.summary}</p>}
      {review.official_domains.length > 0 && (
        <p className="mt-1 text-xs text-slate-600">Official website: {review.official_domains.join(", ")}</p>
      )}
      {review.reasons.length > 0 && <ul className="mt-1 list-disc pl-5 text-xs text-slate-600">{review.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
      {review.red_flags.length > 0 && <ul className="mt-1 list-disc pl-5 text-xs text-red-700">{review.red_flags.map((r) => <li key={r}>{r}</li>)}</ul>}
    </div>
  );
}

type VerdictFilter = "" | "genuine" | "doubt" | "blocked";

const FILTERS: { value: VerdictFilter; label: string; tone: string }[] = [
  { value: "", label: "All", tone: "text-slate-700" },
  { value: "genuine", label: "Genuine", tone: "text-emerald-700" },
  { value: "doubt", label: "Needs approval", tone: "text-amber-700" },
  { value: "blocked", label: "Blocked", tone: "text-red-700" },
];

const PAGE_SIZES = [25, 50, 100];

const SOURCE_TONES: Tone[] = ["blue", "brand", "slate", "amber", "green"];
export function sourceTone(source: string | undefined): Tone {
  let sum = 0;
  for (const ch of source ?? "") sum += ch.charCodeAt(0);
  return SOURCE_TONES[sum % SOURCE_TONES.length];
}

/** Match score as a small bar with the number, coloured by how close it is to the auto-apply line. */
export function ScoreBar({ score }: { score: number | null }) {
  if (score == null) return <span className="text-slate-400">—</span>;
  const value = Math.round(score);
  const bar = value >= 70 ? "bg-emerald-500" : value >= 50 ? "bg-amber-400" : "bg-slate-300";
  return (
    <div className="flex w-24 items-center gap-2" title={`${value}% match${value >= 70 ? " — applied automatically when the job is genuine" : ""}`}>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-100">
        <div className={`h-full rounded-full ${bar}`} style={{ width: `${Math.max(4, Math.min(100, value))}%` }} />
      </div>
      <span className="w-7 text-right text-sm font-semibold tabular-nums text-slate-800">{value}</span>
    </div>
  );
}

const OUTCOME_TONE: Record<string, Tone> = {
  applied: "green", prepared: "green", needs_input: "amber", needs_approval: "amber", failed: "amber", blocked: "red",
};

/** Every job one search run looked at: searchable, paged, best match first, with the run's own outcome per job. */
export function RunJobsList({ candidateId, runId, onOpenPackage }: { candidateId: string; runId: string; onOpenPackage?: (id: string) => void }) {
  const [term, setTerm] = useState("");
  const [q, setQ] = useState("");
  const [matchedOnly, setMatchedOnly] = useState(false);
  const [page, setPage] = useState(1);
  const pageSize = 25;
  const jobs = useQuery({
    queryKey: ["staff", "candidate", candidateId, "run", runId, "jobs", q, matchedOnly, page],
    queryFn: () => staff.runJobs(candidateId, runId, { q, matched: matchedOnly, page, page_size: pageSize }),
    placeholderData: (prev) => prev,
  });
  const data = jobs.data;
  const total = data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const filters: { label: string; matched: boolean; n?: number }[] = [
    { label: "All searched", matched: false, n: data?.counts.all },
    { label: `Matched ${data ? `(${data.run.min_score}%+)` : ""}`, matched: true, n: data?.counts.matched },
  ];

  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div role="tablist" aria-label="Jobs in this search" className="inline-flex gap-1 rounded-lg bg-slate-100 p-1">
          {filters.map((f) => (
            <button
              key={f.label} type="button" role="tab" aria-selected={matchedOnly === f.matched}
              onClick={() => { setMatchedOnly(f.matched); setPage(1); }}
              className={`rounded-md px-3 py-1.5 text-sm font-medium ${matchedOnly === f.matched ? "bg-white text-slate-900 shadow-sm ring-1 ring-slate-200" : "text-slate-600 hover:bg-white/60"}`}
            >
              {f.label}{f.n != null && <span className="ml-1.5 text-xs tabular-nums text-slate-500">{f.n.toLocaleString("en-IN")}</span>}
            </button>
          ))}
        </div>
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); setPage(1); setQ(term.trim()); }}>
          <input
            type="search" value={term} onChange={(e) => setTerm(e.target.value)} aria-label="Search this run's jobs" placeholder="Title or company"
            className="w-full rounded-lg border-0 bg-white px-3 py-1.5 text-sm shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-brand-600 sm:w-56"
          />
          <Button type="submit" variant="secondary" size="sm">Search</Button>
        </form>
      </div>
      {data && data.counts.all !== data.run.scanned && (
        <p className="text-xs text-slate-500">
          The run scored {data.run.scanned.toLocaleString("en-IN")} jobs; {data.counts.all.toLocaleString("en-IN")} of them are still listed.
        </p>
      )}
      {jobs.isLoading ? <Spinner /> : jobs.error ? <Alert kind="error">{errorMessage(jobs.error)}</Alert> : (data?.items ?? []).length === 0 ? (
        <EmptyState icon={<Briefcase className="h-8 w-8" aria-hidden />} title="No jobs to show">
          <p>{q || matchedOnly ? "No job matches these filters." : "This search did not look at any jobs."}</p>
        </EmptyState>
      ) : (
        <>
          <div className={`overflow-x-auto rounded-lg ring-1 ring-slate-200 ${jobs.isFetching ? "opacity-70" : ""}`}>
            <table className="min-w-[44rem] w-full text-sm">
              <thead>
                <tr className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <th className="px-3 py-2">Job</th><th className="px-3 py-2">Match</th><th className="px-3 py-2">Verified</th>
                  <th className="px-3 py-2">This search</th><th className="px-3 py-2 text-right"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(data?.items ?? []).map((job) => (
                  <tr key={job.id} className="transition-colors hover:bg-brand-50/40 [&>td]:align-middle">
                    <td className="max-w-xs px-3 py-2.5">
                      <Link to={`/internal/candidates/${candidateId}/jobs/${job.id}`} title={job.title}
                            className="block max-w-full truncate text-left font-medium text-slate-900 hover:text-brand-700 hover:underline">
                        {job.title || "Untitled job"}
                      </Link>
                      <p className="truncate text-xs text-slate-500">
                        <span className={job.company ? "text-slate-700" : "italic"}>{job.company || "Company not named"}</span>
                        {job.location && <> · {job.location}</>} · {sourceLabel(job.source)}
                      </p>
                    </td>
                    <td className="px-3 py-2.5"><ScoreBar score={job.score} /></td>
                    <td className="whitespace-nowrap px-3 py-2.5"><VerifiedBadge v={job.verification} /></td>
                    <td className="px-3 py-2.5">
                      {job.outcome ? <Badge tone={OUTCOME_TONE[job.outcome] ?? "slate"}>{job.outcome.replace(/_/g, " ")}</Badge>
                        : <span className="text-xs text-slate-500">{job.matched ? "Matched" : "Below match score"}</span>}
                      {job.reason && <p className="mt-0.5 max-w-[16rem] truncate text-xs text-slate-500" title={job.reason}>{job.reason}</p>}
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 text-right">
                      {job.preparation_id && onOpenPackage && (
                        <Button size="sm" variant="secondary" className="mr-1.5" onClick={() => onOpenPackage(job.preparation_id as string)}>Package</Button>
                      )}
                      <Link
                        to={`/internal/candidates/${candidateId}/jobs/${job.id}`}
                        aria-label={`View ${job.title || "job"}`}
                        className="inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-sm ring-1 ring-slate-300 transition-colors hover:bg-slate-50"
                      >
                        <Eye className="h-4 w-4" aria-hidden /> View
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between text-xs text-slate-600">
            <span>Showing {from.toLocaleString("en-IN")}–{Math.min(total, page * pageSize).toLocaleString("en-IN")} of {total.toLocaleString("en-IN")}</span>
            <span className="flex items-center gap-2">
              <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
              <span className="tabular-nums">Page {page} of {pages.toLocaleString("en-IN")}</span>
              <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
            </span>
          </div>
        </>
      )}
    </div>
  );
}

const SCOPES: { value: JobScope; label: string; hint: string }[] = [
  { value: "relevant", label: "Relevant", hint: "Jobs that fit what this candidate asked for" },
  { value: "all", label: "All jobs", hint: "Every listed job, including ones that do not fit" },
  { value: "removed", label: "Removed", hint: "Jobs an agent took off this candidate's list" },
];

const APPLICATION_OPTIONS = [
  { value: "", label: "Any application status" },
  { value: "open", label: "Not applied yet" },
  { value: "applied", label: "Applied" },
  { value: "failed", label: "Failed or skipped" },
];

const MIN_MATCH_OPTIONS = [
  { value: "60", label: "60%+ (relevant)" },
  { value: "70", label: "70%+" },
  { value: "75", label: "75%+" },
  { value: "85", label: "85%+" },
];

const SORT_OPTIONS = [
  { value: "match", label: "Best match first" },
  { value: "newest", label: "Newest first" },
];

function FilterSelect({
  label, value, onChange, children,
}: { label: string; value: string; onChange: (v: string) => void; children: ReactNode }) {
  return (
    <select
      aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}
      className="rounded-lg border-0 bg-white py-2 pl-3 pr-8 text-sm text-slate-800 shadow-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-brand-600"
    >
      {children}
    </select>
  );
}

export function CandidateJobsPanel({
  candidateId,
  lockedScope,
  title = "Jobs",
}: {
  candidateId: string;
  /** When set, hide the Relevant/All/Removed switch and keep this scope. */
  lockedScope?: JobScope;
  title?: string;
}) {
  const client = useQueryClient();
  const toast = useToast();
  const [term, setTerm] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [verdict, setVerdict] = useState<VerdictFilter>("");
  const [scope, setScope] = useState<JobScope>(lockedScope ?? "relevant");
  const [source, setSource] = useState("");
  const [application, setApplication] = useState("");
  const [minScore, setMinScore] = useState("60");
  const [sort, setSort] = useState("match");
  const [confirmBulk, setConfirmBulk] = useState(false);
  const jobs = useQuery({
    queryKey: ["staff", "candidate", candidateId, "jobs", q, verdict, scope, source, application, minScore, sort, page, pageSize],
    queryFn: () => staff.jobs(candidateId, {
      q, page, page_size: pageSize, verdict, scope, source, application, sort,
      min_score: scope === "relevant" ? Number(minScore) : undefined,
    }),
    placeholderData: (prev) => prev,
    // The AI reviews a few companies per load; keep looking until this page has been fully reviewed.
    refetchInterval: (query) => ((query.state.data?.ai_pending ?? 0) > 0 ? 2000 : false),
  });
  const refresh = () => { void client.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "jobs"] }); };
  const remove = useMutation({
    mutationFn: (jobId: string) => staff.removeJob(candidateId, jobId, "Not relevant to what the candidate asked for"),
    onSuccess: () => { refresh(); toast.success("Removed from this candidate's list."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const restore = useMutation({
    mutationFn: (jobId: string) => staff.restoreJob(candidateId, jobId),
    onSuccess: () => { refresh(); toast.success("Put back on the list."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const removeUnrelated = useMutation({
    mutationFn: () => staff.removeUnrelatedJobs(candidateId),
    onSuccess: ({ removed }) => { setConfirmBulk(false); setPage(1); refresh(); toast.success(`${removed.toLocaleString("en-IN")} unrelated job(s) removed.`); },
    onError: (e) => { setConfirmBulk(false); toast.error(errorMessage(e)); },
  });
  /** Re-score the newest open jobs against the profile; the scores here update in place. */
  const refreshScores = useMutation({
    mutationFn: () => staff.refreshMatches(candidateId),
    onSuccess: (result) => { setPage(1); refresh(); toast.success(result.refreshed ? `Scores refreshed (${result.refreshed}).` : "Scores are already up to date."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const aiPending = jobs.data?.ai_pending ?? 0;
  const total = jobs.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const counts = jobs.data?.counts;
  const scopeCounts = jobs.data?.scope_counts;
  const sources = jobs.data?.sources ?? [];
  const unrelated = jobs.data?.unrelated ?? 0;
  const allCount = counts ? counts.genuine + counts.doubt + counts.blocked : undefined;
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(total, page * pageSize);
  const countFor = (v: VerdictFilter) => (!counts ? undefined : v === "" ? allCount : counts[v]);
  const items = jobs.data?.items ?? [];
  const filtered = Boolean(q || verdict || source || application);
  const reset = () => setPage(1);
  const clearFilters = () => { setTerm(""); setQ(""); setVerdict(""); setSource(""); setApplication(""); setMinScore("60"); reset(); };

  return (
    <Card title={title} actions={(
      <span className="flex items-center gap-3 text-sm text-slate-500">
        {aiPending > 0 && (
          <span role="status" className="inline-flex items-center gap-1.5 text-brand-700">
            <Sparkles className="h-4 w-4 animate-pulse" aria-hidden /> AI is checking {aiPending} {aiPending === 1 ? "company" : "companies"}…
          </span>
        )}
        {allCount != null ? `${allCount.toLocaleString("en-IN")} ${scope === "relevant" ? "relevant" : scope === "removed" ? "removed" : "listed"}` : ""}
      </span>
    )}>
      <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        {!lockedScope ? (
          <div role="tablist" aria-label="Which jobs to show" className="inline-flex flex-wrap gap-1 rounded-lg bg-slate-100 p-1">
            {SCOPES.map((s) => {
              const active = scope === s.value;
              const n = scopeCounts?.[s.value];
              return (
                <button
                  key={s.value} type="button" role="tab" aria-selected={active} title={s.hint}
                  onClick={() => { setScope(s.value); setVerdict(""); setSource(""); reset(); }}
                  className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${active ? "bg-white text-brand-800 shadow-sm ring-1 ring-slate-200" : "text-slate-600 hover:bg-white/60"}`}
                >
                  {s.label}{n != null && <span className="ml-1.5 tabular-nums text-xs text-slate-500">{n.toLocaleString("en-IN")}</span>}
                </button>
              );
            })}
          </div>
        ) : (
          <p className="text-sm text-slate-600">
            {scope === "relevant"
              ? `${(scopeCounts?.relevant ?? total).toLocaleString("en-IN")} jobs that fit this candidate's brief`
              : SCOPES.find((s) => s.value === scope)?.hint}
          </p>
        )}
        <span className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="sm" loading={refreshScores.isPending} onClick={() => refreshScores.mutate()}>
            <RefreshCw className="h-4 w-4" aria-hidden /> Refresh scores
          </Button>
          {unrelated > 0 && scope !== "removed" && (
            <Button variant="secondary" size="sm" onClick={() => setConfirmBulk(true)}>
              <Trash2 className="h-4 w-4" aria-hidden /> Remove {unrelated.toLocaleString("en-IN")} unrelated
            </Button>
          )}
        </span>
      </div>

      <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div role="tablist" aria-label="Filter by verification" className="inline-flex flex-wrap gap-1 rounded-lg bg-slate-100 p-1">
          {FILTERS.map((f) => {
            const active = verdict === f.value;
            const n = countFor(f.value);
            return (
              <button
                key={f.value || "all"} type="button" role="tab" aria-selected={active}
                onClick={() => { setVerdict(f.value); reset(); }}
                className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${active ? "bg-white shadow-sm ring-1 ring-slate-200" : "hover:bg-white/60"} ${active ? f.tone : "text-slate-600"}`}
              >
                {f.label}{n != null && <span className="ml-1.5 tabular-nums text-xs text-slate-500">{n.toLocaleString("en-IN")}</span>}
              </button>
            );
          })}
        </div>
        <form className="flex w-full gap-2 lg:w-auto" onSubmit={(e) => { e.preventDefault(); reset(); setQ(term.trim()); }}>
          <div className="relative flex-1 lg:w-72">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
            <input
              type="search" value={term} onChange={(e) => setTerm(e.target.value)} aria-label="Search jobs"
              placeholder="Search job title or company"
              className="block w-full rounded-lg border-0 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-brand-600"
            />
          </div>
          <Button type="submit" variant="secondary" size="sm">Search</Button>
        </form>
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        <FilterSelect label="Job source" value={source} onChange={(v) => { setSource(v); reset(); }}>
          <option value="">All sources</option>
          {sources.map((s) => <option key={s.key} value={s.key}>{sourceLabel(s.key)} ({s.count.toLocaleString("en-IN")})</option>)}
        </FilterSelect>
        <FilterSelect label="Application status" value={application} onChange={(v) => { setApplication(v); reset(); }}>
          {APPLICATION_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </FilterSelect>
        {scope === "relevant" && (
          <FilterSelect label="Minimum match" value={minScore} onChange={(v) => { setMinScore(v); reset(); }}>
            {MIN_MATCH_OPTIONS.map((o) => <option key={o.value} value={o.value}>Match {o.label}</option>)}
          </FilterSelect>
        )}
        <FilterSelect label="Sort jobs" value={sort} onChange={(v) => { setSort(v); reset(); }}>
          {SORT_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </FilterSelect>
        {(filtered || minScore !== "60") && (
          <button type="button" onClick={clearFilters} className="text-sm font-medium text-brand-700 hover:underline">Clear filters</button>
        )}
      </div>
      {scope === "relevant" && (
        <p className="mb-4 text-xs text-slate-500">
          Showing jobs that match what this candidate asked for (match {minScore}% or more) and that nobody removed.
          Everything else the searches found is under “All jobs”, and in the admin Jobs catalogue.
        </p>
      )}

      {jobs.isLoading ? <Spinner /> : jobs.error ? <Alert kind="error">{errorMessage(jobs.error)}</Alert> : items.length === 0 ? (
        <EmptyState icon={<Briefcase className="h-8 w-8" aria-hidden />} title={scope === "removed" ? "Nothing removed" : "No jobs found"}>
          <p>
            {filtered ? "No job matches these filters."
              : scope === "removed" ? "Jobs you remove from this candidate's list show up here, so you can put them back."
                : scope === "relevant" ? "No job fits this candidate's brief yet. Run a job search, or look under “All jobs”."
                  : "Run a job search to fill this list."}
          </p>
        </EmptyState>
      ) : (
        <>
          <div className={`-mx-4 overflow-x-auto sm:-mx-5 ${jobs.isFetching ? "opacity-70 transition-opacity" : ""}`}>
            <table className="min-w-[62rem] w-full text-sm">
              <thead>
                <tr className="border-y border-slate-200 bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <th className="px-5 py-2.5">Job</th>
                  <th className="px-3 py-2.5">Source</th>
                  <th className="whitespace-nowrap px-3 py-2.5">Found</th>
                  <th className="px-3 py-2.5">Match</th>
                  <th className="px-3 py-2.5">Verified</th>
                  <th className="px-3 py-2.5">Apply via</th>
                  <th className="px-3 py-2.5">Application</th>
                  <th className="px-5 py-2.5 text-right"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((job) => (
                  <tr key={job.id} className="transition-colors hover:bg-brand-50/40 [&>td]:align-middle">
                    <td className="max-w-md px-5 py-3">
                      <Link
                        to={`/internal/candidates/${candidateId}/jobs/${job.id}`}
                        className="block max-w-full truncate text-left font-medium text-slate-900 hover:text-brand-700 hover:underline" title={job.title}
                      >
                        {job.title || "Untitled job"}
                      </Link>
                      <p className="mt-0.5 truncate text-xs text-slate-500">
                        <span className={job.company ? "text-slate-700" : "italic"}>{job.company || "Company not named"}</span>
                        {job.location && <> · {job.location}</>}
                      </p>
                    </td>
                    <td className="whitespace-nowrap px-3 py-3"><Badge tone={sourceTone(job.source)}>{sourceLabel(job.source)}</Badge></td>
                    <td className="whitespace-nowrap px-3 py-3 text-xs text-slate-600">
                      <span className="block">{formatDate(job.discovered_at)}</span>
                      <span className="block text-slate-400">{job.discovered_at ? new Date(job.discovered_at).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" }) : ""}</span>
                    </td>
                    <td className="px-3 py-3"><ScoreBar score={job.score} /></td>
                    <td className="whitespace-nowrap px-3 py-3"><VerifiedBadge v={job.verification} /></td>
                    <td className="whitespace-nowrap px-3 py-3"><ApplyViaBadge via={job.apply_via} /></td>
                    <td className="whitespace-nowrap px-3 py-3"><ApplicationBadge status={job.application_status} /></td>
                    <td className="whitespace-nowrap px-5 py-3 text-right">
                      <span className="inline-flex items-center gap-1.5">
                        <Link
                          to={`/internal/candidates/${candidateId}/jobs/${job.id}`}
                          aria-label={`View ${job.title || "job"}`}
                          className="inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-sm ring-1 ring-slate-300 transition-colors hover:bg-slate-50"
                        >
                          <Eye className="h-4 w-4" aria-hidden /> View
                        </Link>
                        {job.removed ? (
                          <Button
                            size="sm" variant="secondary" loading={restore.isPending && restore.variables === job.id}
                            onClick={() => restore.mutate(job.id)} aria-label={`Restore ${job.title || "job"}`}
                          >
                            <Undo2 className="h-4 w-4" aria-hidden /> Restore
                          </Button>
                        ) : (
                          <Button
                            size="sm" variant="secondary" loading={remove.isPending && remove.variables === job.id}
                            onClick={() => remove.mutate(job.id)} aria-label={`Remove ${job.title || "job"}`}
                            title="Not relevant: take it off this candidate's list"
                          >
                            <Trash2 className="h-4 w-4" aria-hidden /> Remove
                          </Button>
                        )}
                        {job.job_url && (
                          <a
                            href={job.job_url} target="_blank" rel="noreferrer noopener"
                            className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-brand-700"
                            aria-label={`Open ${job.title || "job"} on ${sourceLabel(job.source)}`} title="Open original posting"
                          >
                            <ExternalLink className="h-4 w-4" aria-hidden />
                          </a>
                        )}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mt-4 flex flex-col gap-3 text-sm text-slate-600 sm:flex-row sm:items-center sm:justify-between">
            <span>Showing <strong className="font-semibold text-slate-800">{from.toLocaleString("en-IN")}–{to.toLocaleString("en-IN")}</strong> of {total.toLocaleString("en-IN")}</span>
            <span className="flex flex-wrap items-center gap-2">
              <label className="flex items-center gap-1.5 text-xs">
                Rows
                <select
                  value={pageSize} onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }}
                  className="rounded-md border-0 py-1 pl-2 pr-7 text-sm ring-1 ring-inset ring-slate-300"
                >
                  {PAGE_SIZES.map((n) => <option key={n} value={n}>{n}</option>)}
                </select>
              </label>
              <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage(1)} aria-label="First page">«</Button>
              <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
              <span className="px-1 tabular-nums">Page {page} of {pages.toLocaleString("en-IN")}</span>
              <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
              <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => setPage(pages)} aria-label="Last page">»</Button>
            </span>
          </div>
        </>
      )}
      <ConfirmDialog
        open={confirmBulk}
        title="Remove unrelated jobs?"
        message={`${unrelated.toLocaleString("en-IN")} job(s) match this candidate's brief below ${jobs.data?.relevant_min_score ?? 60}%. They come off the list and are never applied to for this candidate. Jobs already applied to stay. You can restore any of them under “Removed”.`}
        confirmLabel="Remove them"
        danger
        loading={removeUnrelated.isPending}
        onConfirm={() => removeUnrelated.mutate()}
        onClose={() => setConfirmBulk(false)}
      />
    </Card>
  );
}

/* --------------------------------------------------------- Applications */

export function CandidateApplicationsPanel({
  candidateId, onOpen,
}: { candidateId: string; onOpen: (tab: "interviews" | "offers") => void }) {
  const apps = useQuery({ queryKey: ["staff", "candidate", candidateId, "applications"], queryFn: () => staff.applications(candidateId) });
  const rows = apps.data ?? [];
  return (
    <Card title={`Applications${apps.data ? ` (${rows.length})` : ""}`}>
      {apps.isLoading ? <Spinner /> : apps.error ? <Alert kind="error">{errorMessage(apps.error)}</Alert> : rows.length === 0 ? (
        <EmptyState icon={<FileText className="h-8 w-8" aria-hidden />} title="No applications yet">
          <p>Applications appear here once packages are submitted for this candidate.</p>
        </EmptyState>
      ) : (
        <Table head={["Job title", "Company", "Source", "Status", "Applied", "Interviews", "Offers", "Link"]}>
          {rows.map((a) => (
            <tr key={a.id} className="transition-colors hover:bg-slate-50/80 [&>td]:align-middle">
              <Td><span className="block max-w-xs truncate font-medium text-slate-900" title={a.job_title}>{a.job_title || "Job"}</span></Td>
              <Td>{a.company || "—"}</Td>
              <Td>{sourceLabel(a.source)}</Td>
              <Td><ApplicationBadge status={a.status} /></Td>
              <Td className="whitespace-nowrap">{a.applied_at ? formatDateTime(a.applied_at) : "—"}</Td>
              <Td className="tabular-nums">
                {a.interviews > 0 ? (
                  <button type="button" onClick={() => onOpen("interviews")} className="font-medium text-brand-700 hover:underline">{a.interviews}</button>
                ) : 0}
              </Td>
              <Td className="tabular-nums">
                {a.offers > 0 ? (
                  <button type="button" onClick={() => onOpen("offers")} className="font-medium text-brand-700 hover:underline">{a.offers}</button>
                ) : 0}
              </Td>
              <Td><JobLink url={a.job_url} /></Td>
            </tr>
          ))}
        </Table>
      )}
    </Card>
  );
}

/* ----------------------------------------------------------- Interviews */

const INTERVIEW_STATUS: Record<InterviewStatus, { label: string; tone: Tone }> = {
  scheduled: { label: "Scheduled", tone: "blue" },
  completed: { label: "Completed", tone: "green" },
  cancelled: { label: "Cancelled", tone: "slate" },
  no_show: { label: "No show", tone: "red" },
};
const INTERVIEW_MODE_OPTIONS: { value: InterviewMode; label: string }[] = [
  { value: "video", label: "Video call" }, { value: "phone", label: "Phone" },
  { value: "onsite", label: "On-site" }, { value: "assessment", label: "Online assessment" },
];

const toLocalInput = (iso: string | null): string => {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
};
const fromLocalInput = (value: string): string | null => (value ? new Date(value).toISOString() : null);

const BLANK_INTERVIEW: CandidateInterviewInput = {
  application_id: null, job_title: "", company: "", round_name: "", mode: "video", status: "scheduled",
  scheduled_at: null, interviewer: "", location_or_link: "", notes: "",
};

function applicationOptions(apps: PipelineApplication[]) {
  return [
    { value: "", label: "Not linked to an application" },
    ...apps.map((a) => ({ value: a.id, label: `${a.job_title || "Job"} · ${a.company || "—"}` })),
  ];
}

export function CandidateInterviewsPanel({ candidateId }: { candidateId: string }) {
  const client = useQueryClient();
  const toast = useToast();
  const [editing, setEditing] = useState<{ id?: string; form: CandidateInterviewInput } | null>(null);
  const list = useQuery({ queryKey: ["staff", "candidate", candidateId, "interviews"], queryFn: () => staff.interviews(candidateId) });
  const apps = useQuery({ queryKey: ["staff", "candidate", candidateId, "applications"], queryFn: () => staff.applications(candidateId) });
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "interviews"] });
    void client.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "applications"] });
  };
  const save = useMutation({
    mutationFn: () => staff.saveInterview(candidateId, editing!.form, editing!.id),
    onSuccess: () => { toast.success("Interview saved."); setEditing(null); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const remove = useMutation({
    mutationFn: (id: string) => staff.deleteInterview(candidateId, id),
    onSuccess: () => { toast.success("Interview removed."); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const rows = list.data ?? [];
  const set = <K extends keyof CandidateInterviewInput>(key: K, value: CandidateInterviewInput[K]) =>
    setEditing((cur) => (cur ? { ...cur, form: { ...cur.form, [key]: value } } : cur));
  const edit = (row: CandidateInterview) => {
    const { id, created_at: _c, updated_at: _u, ...form } = row;
    setEditing({ id, form });
  };

  return (
    <Card
      title={`Interviews${list.data ? ` (${rows.length})` : ""}`}
      actions={<Button size="sm" onClick={() => setEditing({ form: { ...BLANK_INTERVIEW } })}><Plus className="h-4 w-4" aria-hidden /> Add interview</Button>}
    >
      {list.isLoading ? <Spinner /> : list.error ? <Alert kind="error">{errorMessage(list.error)}</Alert> : rows.length === 0 ? (
        <EmptyState icon={<Users className="h-8 w-8" aria-hidden />} title="No interviews yet">
          <p>Record each interview round so you and the candidate can track it.</p>
        </EmptyState>
      ) : (
        <Table head={["Job", "Round", "When", "Mode", "Status", ""]}>
          {rows.map((row) => {
            const status = INTERVIEW_STATUS[row.status] ?? { label: row.status, tone: "slate" as Tone };
            return (
              <tr key={row.id} className="transition-colors hover:bg-slate-50/80 [&>td]:align-middle">
                <Td>
                  <span className="block font-medium text-slate-900">{row.job_title || "—"}</span>
                  <span className="block text-xs text-slate-500">{row.company}</span>
                </Td>
                <Td>{row.round_name || "—"}</Td>
                <Td className="whitespace-nowrap">{formatDateTime(row.scheduled_at)}</Td>
                <Td>{INTERVIEW_MODE_OPTIONS.find((m) => m.value === row.mode)?.label ?? row.mode}</Td>
                <Td><Badge tone={status.tone}>{status.label}</Badge></Td>
                <Td className="whitespace-nowrap text-right">
                  <Button size="sm" variant="secondary" onClick={() => edit(row)} aria-label={`Edit interview ${row.job_title}`}>
                    <Pencil className="h-4 w-4" aria-hidden />
                  </Button>{" "}
                  <Button size="sm" variant="secondary" loading={remove.isPending && remove.variables === row.id}
                          onClick={() => { if (window.confirm("Remove this interview?")) remove.mutate(row.id); }}
                          aria-label={`Remove interview ${row.job_title}`}>
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </Button>
                </Td>
              </tr>
            );
          })}
        </Table>
      )}

      <Modal
        open={editing != null} onClose={() => setEditing(null)} size="lg"
        title={editing?.id ? "Edit interview" : "Add interview"}
        footer={(
          <>
            <Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
            <Button loading={save.isPending} onClick={() => save.mutate()}>Save interview</Button>
          </>
        )}
      >
        {editing && (
          <div className="space-y-4">
            <Select label="Application" value={editing.form.application_id ?? ""} options={applicationOptions(apps.data ?? [])}
                    onChange={(v) => set("application_id", v || null)} hint="Pick one to fill in the job and company." />
            <div className="grid gap-4 sm:grid-cols-2">
              <TextInput label="Job title" value={editing.form.job_title} onChange={(v) => set("job_title", v)} />
              <TextInput label="Company" value={editing.form.company} onChange={(v) => set("company", v)} />
              <TextInput label="Round" value={editing.form.round_name} onChange={(v) => set("round_name", v)} placeholder="Technical, HR…" />
              <TextInput label="Date and time" type="datetime-local" value={toLocalInput(editing.form.scheduled_at)}
                         onChange={(v) => set("scheduled_at", fromLocalInput(v))} />
              <Select label="Mode" value={editing.form.mode} options={INTERVIEW_MODE_OPTIONS} onChange={(v) => set("mode", v as InterviewMode)} />
              <Select label="Status" value={editing.form.status}
                      options={(Object.keys(INTERVIEW_STATUS) as InterviewStatus[]).map((s) => ({ value: s, label: INTERVIEW_STATUS[s].label }))}
                      onChange={(v) => set("status", v as InterviewStatus)} />
              <TextInput label="Interviewer" value={editing.form.interviewer} onChange={(v) => set("interviewer", v)} />
              <TextInput label="Location or link" value={editing.form.location_or_link} onChange={(v) => set("location_or_link", v)} />
            </div>
            <TextArea label="Notes" value={editing.form.notes} onChange={(v) => set("notes", v)} />
          </div>
        )}
      </Modal>
    </Card>
  );
}

/* --------------------------------------------------------------- Offers */

const OFFER_STATUS: Record<OfferStatus, { label: string; tone: Tone }> = {
  offered: { label: "Offered", tone: "blue" },
  negotiating: { label: "Negotiating", tone: "amber" },
  accepted: { label: "Accepted", tone: "green" },
  declined: { label: "Declined", tone: "red" },
  withdrawn: { label: "Withdrawn", tone: "slate" },
};

const BLANK_OFFER: CandidateOfferInput = {
  application_id: null, job_title: "", company: "", status: "offered", compensation: "", offered_on: null, joining_on: null, notes: "",
};

export function CandidateOffersPanel({ candidateId }: { candidateId: string }) {
  const client = useQueryClient();
  const toast = useToast();
  const [editing, setEditing] = useState<{ id?: string; form: CandidateOfferInput } | null>(null);
  const list = useQuery({ queryKey: ["staff", "candidate", candidateId, "offers"], queryFn: () => staff.offers(candidateId) });
  const apps = useQuery({ queryKey: ["staff", "candidate", candidateId, "applications"], queryFn: () => staff.applications(candidateId) });
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "offers"] });
    void client.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "applications"] });
  };
  const save = useMutation({
    mutationFn: () => staff.saveOffer(candidateId, editing!.form, editing!.id),
    onSuccess: () => { toast.success("Offer saved."); setEditing(null); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const remove = useMutation({
    mutationFn: (id: string) => staff.deleteOffer(candidateId, id),
    onSuccess: () => { toast.success("Offer removed."); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const rows = list.data ?? [];
  const set = <K extends keyof CandidateOfferInput>(key: K, value: CandidateOfferInput[K]) =>
    setEditing((cur) => (cur ? { ...cur, form: { ...cur.form, [key]: value } } : cur));
  const edit = (row: CandidateOffer) => {
    const { id, created_at: _c, updated_at: _u, ...form } = row;
    setEditing({ id, form });
  };

  return (
    <Card
      title={`Offers${list.data ? ` (${rows.length})` : ""}`}
      actions={<Button size="sm" onClick={() => setEditing({ form: { ...BLANK_OFFER } })}><Plus className="h-4 w-4" aria-hidden /> Add offer</Button>}
    >
      {list.isLoading ? <Spinner /> : list.error ? <Alert kind="error">{errorMessage(list.error)}</Alert> : rows.length === 0 ? (
        <EmptyState icon={<Gift className="h-8 w-8" aria-hidden />} title="No offers yet">
          <p>Record an offer when an employer makes one, then update it as the candidate decides.</p>
        </EmptyState>
      ) : (
        <Table head={["Job", "Status", "Compensation", "Offered", "Joining", ""]}>
          {rows.map((row) => {
            const status = OFFER_STATUS[row.status] ?? { label: row.status, tone: "slate" as Tone };
            return (
              <tr key={row.id} className="transition-colors hover:bg-slate-50/80 [&>td]:align-middle">
                <Td>
                  <span className="block font-medium text-slate-900">{row.job_title || "—"}</span>
                  <span className="block text-xs text-slate-500">{row.company}</span>
                </Td>
                <Td><Badge tone={status.tone}>{status.label}</Badge></Td>
                <Td>{row.compensation || "—"}</Td>
                <Td className="whitespace-nowrap">{formatDate(row.offered_on)}</Td>
                <Td className="whitespace-nowrap">{formatDate(row.joining_on)}</Td>
                <Td className="whitespace-nowrap text-right">
                  <Button size="sm" variant="secondary" onClick={() => edit(row)} aria-label={`Edit offer ${row.job_title}`}>
                    <Pencil className="h-4 w-4" aria-hidden />
                  </Button>{" "}
                  <Button size="sm" variant="secondary" loading={remove.isPending && remove.variables === row.id}
                          onClick={() => { if (window.confirm("Remove this offer?")) remove.mutate(row.id); }}
                          aria-label={`Remove offer ${row.job_title}`}>
                    <Trash2 className="h-4 w-4" aria-hidden />
                  </Button>
                </Td>
              </tr>
            );
          })}
        </Table>
      )}

      <Modal
        open={editing != null} onClose={() => setEditing(null)} size="lg"
        title={editing?.id ? "Edit offer" : "Add offer"}
        footer={(
          <>
            <Button variant="secondary" onClick={() => setEditing(null)}>Cancel</Button>
            <Button loading={save.isPending} onClick={() => save.mutate()}>Save offer</Button>
          </>
        )}
      >
        {editing && (
          <div className="space-y-4">
            <Select label="Application" value={editing.form.application_id ?? ""} options={applicationOptions(apps.data ?? [])}
                    onChange={(v) => set("application_id", v || null)} hint="Pick one to fill in the job and company." />
            <div className="grid gap-4 sm:grid-cols-2">
              <TextInput label="Job title" value={editing.form.job_title} onChange={(v) => set("job_title", v)} />
              <TextInput label="Company" value={editing.form.company} onChange={(v) => set("company", v)} />
              <Select label="Status" value={editing.form.status}
                      options={(Object.keys(OFFER_STATUS) as OfferStatus[]).map((s) => ({ value: s, label: OFFER_STATUS[s].label }))}
                      onChange={(v) => set("status", v as OfferStatus)} />
              <TextInput label="Compensation" value={editing.form.compensation} onChange={(v) => set("compensation", v)} placeholder="18 LPA" />
              <TextInput label="Offered on" type="date" value={editing.form.offered_on ?? ""} onChange={(v) => set("offered_on", v || null)} />
              <TextInput label="Joining date" type="date" value={editing.form.joining_on ?? ""} onChange={(v) => set("joining_on", v || null)} />
            </div>
            <TextArea label="Notes" value={editing.form.notes} onChange={(v) => set("notes", v)} />
          </div>
        )}
      </Modal>
    </Card>
  );
}
