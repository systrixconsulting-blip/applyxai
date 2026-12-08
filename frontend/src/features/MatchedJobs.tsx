import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Briefcase, ExternalLink, Eye, Search, Sparkles, X } from "lucide-react";
import { useState } from "react";
import { Modal } from "../components/Modal";
import { Alert, Badge, Button, EmptyState, Spinner } from "../components/ui";
import { formatDate, formatDateTime } from "../lib/format";
import { useDebounced } from "../lib/useDebounced";
import { errorMessage } from "../services/api";
import { jobs } from "../services/endpoints";
import {
  AiCompanyCheck, ApplicationBadge, Fact, money, ScoreBar, SkillChips, sourceLabel, sourceTone, VERIFY_BOX, VERIFY_ICON, VerifiedBadge,
} from "../pages/internal/CandidatePipeline";

const VERDICTS = [
  { value: "", label: "All", tone: "text-slate-700" },
  { value: "genuine", label: "Verified", tone: "text-emerald-700" },
  { value: "doubt", label: "Under review", tone: "text-amber-700" },
] as const;

const APPLICATION_OPTIONS = [
  { value: "", label: "Any application status" },
  { value: "open", label: "Not applied yet" },
  { value: "applied", label: "Applied" },
  { value: "failed", label: "Failed or skipped" },
];

const MIN_MATCH = [
  { value: "", label: "Any match" },
  { value: "70", label: "Match 70%+" },
  { value: "75", label: "Match 75%+" },
  { value: "85", label: "Match 85%+" },
];

const PAGE_SIZE = 20;

function Pick({ label, value, onChange, children }: { label: string; value: string; onChange: (v: string) => void; children: React.ReactNode }) {
  return (
    <select
      aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}
      className="rounded-lg border-0 bg-white py-2 pl-3 pr-8 text-sm text-slate-800 shadow-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-brand-600"
    >
      {children}
    </select>
  );
}

function MatchedJobModal({ jobId, onClose }: { jobId: string | null; onClose: () => void }) {
  const detail = useQuery({ queryKey: ["jobs", "for-you", jobId], queryFn: () => jobs.forYouJob(jobId!), enabled: jobId != null });
  const job = detail.data;
  const v = job?.verification;
  const salary = job && (job.salary_min || job.salary_max)
    ? [money(job.salary_min, job.salary_currency), money(job.salary_max, job.salary_currency)].filter(Boolean).join(" – ")
      + (job.salary_period ? ` / ${job.salary_period}` : "")
    : "";
  return (
    <Modal
      open={jobId != null} onClose={onClose} size="xl" title={job ? `${job.title || "Job"}${job.company ? ` · ${job.company}` : ""}` : "Job"}
      footer={(
        <>
          {job?.job_url && (
            <a href={job.job_url} target="_blank" rel="noreferrer noopener nofollow" className="mr-auto inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">
              Open original posting <ExternalLink className="h-3.5 w-3.5" aria-hidden />
            </a>
          )}
          <Button variant="secondary" onClick={onClose}>Close</Button>
        </>
      )}
    >
      {detail.isLoading ? <Spinner /> : detail.error ? <Alert kind="error">{errorMessage(detail.error)}</Alert> : job && v && (
        <div className="space-y-5">
          <div className={`rounded-lg border p-4 ${VERIFY_BOX[v.tone]}`}>
            <p className="flex items-center gap-2 text-sm font-semibold">{VERIFY_ICON[v.tone]} {v.label}{v.score != null && ` · trust score ${v.score}/100`}</p>
            {v.summary && <p className="mt-2 text-sm">{v.summary}</p>}
            {job.company_review && <AiCompanyCheck review={job.company_review} />}
          </div>

          {job.match && (
            <div className="rounded-lg border border-slate-200 p-4">
              <p className="mb-2 text-sm font-semibold text-slate-900">Your match: {job.match.score}%</p>
              {job.match.explanation && <p className="mb-3 text-sm text-slate-600">{job.match.explanation}</p>}
              <div className="space-y-3">
                <SkillChips title="Skills you have" skills={job.match.matched_skills} tone="green" />
                <SkillChips title="Skills missing" skills={job.match.missing_skills} tone="amber" />
              </div>
            </div>
          )}

          {job.application_status && (
            <p className="text-sm text-slate-700">Application: <ApplicationBadge status={job.application_status} /></p>
          )}

          <dl className="grid gap-4 sm:grid-cols-3">
            <Fact label="Company" value={job.company} />
            <Fact label="Location" value={job.location} />
            <Fact label="Source" value={sourceLabel(job.source)} />
            <Fact label="Type" value={sourceLabel(job.employment_type)} />
            <Fact label="Work setting" value={sourceLabel(job.work_setting)} />
            <Fact label="Level" value={sourceLabel(job.experience_level)} />
            <Fact label="Experience" value={job.experience_min != null || job.experience_max != null ? `${job.experience_min ?? 0}–${job.experience_max ?? "+"} yrs` : ""} />
            <Fact label="Salary" value={salary} />
            <Fact label="Education" value={job.education} />
            <Fact label="Found" value={formatDateTime(job.discovered_at)} />
            <Fact label="Posted" value={job.posted_at ? formatDateTime(job.posted_at) : ""} />
          </dl>

          <SkillChips title="Required skills" skills={job.required_skills} tone="slate" />
          <SkillChips title="Preferred skills" skills={job.preferred_skills} tone="slate" />

          <div>
            <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Job description</p>
            {job.description ? (
              <p className="max-h-80 overflow-y-auto whitespace-pre-line rounded-lg bg-slate-50 p-3 text-sm text-slate-800">{job.description}</p>
            ) : (
              <p className="text-sm text-slate-500">The full description has not been read yet. Open the original posting for the details.</p>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
}

/** Marketplace catalogue search across all ingested sources. */
export function MarketplaceBrowse() {
  const [term, setTerm] = useState("");
  const [location, setLocation] = useState("");
  const [source, setSource] = useState("");
  const [page, setPage] = useState(1);
  const q = useDebounced(term.trim());
  const loc = useDebounced(location.trim());
  const list = useQuery({
    queryKey: ["jobs", "search", q, loc, source, page],
    queryFn: () => jobs.search({
      q: q || undefined,
      location: loc || undefined,
      sources: source || undefined,
      page,
      page_size: PAGE_SIZE,
    }),
    placeholderData: keepPreviousData,
  });
  const data = list.data;
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <section className="mb-6 rounded-xl bg-white shadow-sm ring-1 ring-slate-200/80">
      <header className="border-b border-slate-100 px-4 py-4 sm:px-5">
        <h2 className="text-base font-semibold text-slate-900">Browse all jobs</h2>
        <p className="mt-0.5 text-sm text-slate-500">Search the shared catalogue across boards and feeds.</p>
      </header>
      <div className="flex flex-wrap gap-2 border-b border-slate-100 bg-slate-50/80 px-4 py-3 sm:px-5">
        <div className="relative min-w-[12rem] flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
          <input
            type="search" value={term} onChange={(e) => { setTerm(e.target.value); setPage(1); }}
            aria-label="Search marketplace" placeholder="Title, company, keywords"
            className="block w-full rounded-lg border-0 bg-white py-2 pl-9 pr-3 text-sm shadow-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-brand-600"
          />
        </div>
        <input
          type="text" value={location} onChange={(e) => { setLocation(e.target.value); setPage(1); }}
          aria-label="Location" placeholder="City or location"
          className="rounded-lg border-0 bg-white py-2 px-3 text-sm shadow-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-brand-600"
        />
        <Pick label="Source" value={source} onChange={(v) => { setSource(v); setPage(1); }}>
          <option value="">All sources</option>
          {(data?.sources ?? []).map((s) => <option key={s} value={s}>{sourceLabel(s)}</option>)}
        </Pick>
      </div>
      <div className="px-4 py-4 sm:px-5">
        {list.isLoading ? <Spinner label="Searching…" /> : list.error || !data ? <Alert kind="error">{errorMessage(list.error)}</Alert> : data.items.length === 0 ? (
          <EmptyState icon={<Briefcase className="h-10 w-10" />} title="No catalogue matches">Try another keyword or source.</EmptyState>
        ) : (
          <>
            <ul className="divide-y divide-slate-100">
              {data.items.map((job) => (
                <li key={job.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-slate-900">{job.title}</p>
                    <p className="truncate text-xs text-slate-500">
                      <span className="text-slate-700">{job.company || "Company not named"}</span>
                      {job.location || job.city ? ` · ${job.location || job.city}` : ""}
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-2">
                    <Badge tone={sourceTone(job.platform)}>{sourceLabel(job.platform)}</Badge>
                    {job.match_score != null && <span className="text-xs tabular-nums text-slate-600">{job.match_score}% match</span>}
                    {job.job_url && (
                      <a href={job.job_url} target="_blank" rel="noreferrer noopener nofollow" className="text-brand-700 hover:underline" aria-label="Open posting">
                        <ExternalLink className="h-4 w-4" />
                      </a>
                    )}
                  </span>
                </li>
              ))}
            </ul>
            <div className="mt-3 flex items-center justify-between text-sm text-slate-600">
              <span>{data.total.toLocaleString("en-IN")} results</span>
              <span className="flex gap-2">
                <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
                <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
              </span>
            </div>
          </>
        )}
      </div>
    </section>
  );
}

/** The jobs that fit what this candidate asked for (their agent keeps the list clean), best match first. */
export function MatchedJobs() {
  const qc = useQueryClient();
  const [term, setTerm] = useState("");
  const [verdict, setVerdict] = useState("");
  const [source, setSource] = useState("");
  const [application, setApplication] = useState("");
  const [minScore, setMinScore] = useState("");
  const [sort, setSort] = useState("match");
  const [page, setPage] = useState(1);
  const [viewing, setViewing] = useState<string | null>(null);
  const q = useDebounced(term.trim());
  const reset = () => setPage(1);
  const list = useQuery({
    queryKey: ["jobs", "for-you", "list", q, verdict, source, application, minScore, sort, page],
    queryFn: () => jobs.forYou({
      q: q || undefined, verdict: verdict || undefined, source: source || undefined, application: application || undefined,
      min_score: minScore ? Number(minScore) : undefined, sort, page, page_size: PAGE_SIZE,
    }),
    placeholderData: keepPreviousData,
    refetchInterval: (s) => ((s.state.data?.ai_pending ?? 0) > 0 ? 2000 : false),
  });
  const dismiss = useMutation({
    mutationFn: (id: string) => jobs.dismiss(id, "Not interested"),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: ["jobs", "for-you"] }); },
  });
  const data = list.data;
  const counts = data?.counts;
  const totalAll = counts ? counts.genuine + counts.doubt + counts.blocked : undefined;
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;
  const filtered = Boolean(q || verdict || source || application || minScore);
  const pending = data?.ai_pending ?? 0;

  return (
    <section className="mb-6 rounded-xl bg-white shadow-sm ring-1 ring-slate-200/80">
      <header className="flex flex-col gap-1 border-b border-slate-100 px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Jobs for you</h2>
          <p className="mt-0.5 text-sm text-slate-500">
            Roles that fit what you asked for, best match first
            {data?.relevant_min_score ? ` (match ${data.relevant_min_score}% or more)` : ""}.
          </p>
        </div>
        <span className="flex items-center gap-3 text-sm text-slate-500">
          {pending > 0 && (
            <span role="status" className="inline-flex items-center gap-1.5 text-brand-700">
              <Sparkles className="h-4 w-4 animate-pulse" aria-hidden /> Checking {pending} {pending === 1 ? "company" : "companies"}…
            </span>
          )}
          {totalAll != null && `${totalAll.toLocaleString("en-IN")} jobs`}
        </span>
      </header>

      <div className="space-y-3 border-b border-slate-100 bg-slate-50/80 px-4 py-4 sm:px-5">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div role="tablist" aria-label="Filter by verification" className="inline-flex flex-wrap gap-1 rounded-lg bg-slate-100 p-1">
            {VERDICTS.map((f) => {
              const active = verdict === f.value;
              const n = !counts ? undefined : f.value === "" ? counts.genuine + counts.doubt : counts[f.value];
              return (
                <button
                  key={f.value || "all"} type="button" role="tab" aria-selected={active}
                  onClick={() => { setVerdict(f.value); reset(); }}
                  className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${active ? `bg-white shadow-sm ring-1 ring-slate-200 ${f.tone}` : "text-slate-600 hover:bg-white/60"}`}
                >
                  {f.label}{n != null && <span className="ml-1.5 tabular-nums text-xs text-slate-500">{n.toLocaleString("en-IN")}</span>}
                </button>
              );
            })}
          </div>
          <div className="relative lg:w-80">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
            <input
              type="search" value={term} onChange={(e) => { setTerm(e.target.value); reset(); }} aria-label="Search your jobs"
              placeholder="Search job title or company"
              className="block w-full rounded-lg border-0 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-brand-600"
            />
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Pick label="Job source" value={source} onChange={(v) => { setSource(v); reset(); }}>
            <option value="">All sources</option>
            {(data?.sources ?? []).map((s) => <option key={s.key} value={s.key}>{sourceLabel(s.key)} ({s.count.toLocaleString("en-IN")})</option>)}
          </Pick>
          <Pick label="Application status" value={application} onChange={(v) => { setApplication(v); reset(); }}>
            {APPLICATION_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </Pick>
          <Pick label="Minimum match" value={minScore} onChange={(v) => { setMinScore(v); reset(); }}>
            {MIN_MATCH.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
          </Pick>
          <Pick label="Sort jobs" value={sort} onChange={(v) => { setSort(v); reset(); }}>
            <option value="match">Best match first</option>
            <option value="newest">Newest first</option>
          </Pick>
          {filtered && (
            <button
              type="button" className="text-sm font-medium text-brand-700 hover:underline"
              onClick={() => { setTerm(""); setVerdict(""); setSource(""); setApplication(""); setMinScore(""); reset(); }}
            >
              Clear filters
            </button>
          )}
        </div>
      </div>

      <div className="px-4 py-4 sm:px-5">
        {list.isLoading ? <Spinner label="Loading your jobs…" /> : list.error || !data ? <Alert kind="error">{errorMessage(list.error)}</Alert> : data.items.length === 0 ? (
          <EmptyState icon={<Briefcase className="h-10 w-10" />} title="No jobs yet">
            {filtered ? "No job matches these filters." : "As your agent searches, the roles that fit what you asked for appear here."}
          </EmptyState>
        ) : (
          <>
            <div className={`-mx-4 overflow-x-auto sm:-mx-5 ${list.isFetching ? "opacity-70 transition-opacity" : ""}`}>
              <table className="min-w-[48rem] w-full text-sm">
                <thead>
                  <tr className="border-y border-slate-200 bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                    <th className="px-5 py-2.5">Job</th>
                    <th className="px-3 py-2.5">Source</th>
                    <th className="whitespace-nowrap px-3 py-2.5">Found</th>
                    <th className="px-3 py-2.5">Match</th>
                    <th className="px-3 py-2.5">Verified</th>
                    <th className="px-3 py-2.5">Application</th>
                    <th className="px-5 py-2.5 text-right"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((job) => (
                    <tr key={job.id} onClick={() => setViewing(job.id)} className="cursor-pointer transition-colors hover:bg-brand-50/40 [&>td]:align-middle">
                      <td className="max-w-md px-5 py-3">
                        <button
                          type="button" onClick={(e) => { e.stopPropagation(); setViewing(job.id); }} title={job.title}
                          className="block max-w-full truncate text-left font-medium text-slate-900 hover:text-brand-700 hover:underline"
                        >
                          {job.title || "Untitled job"}
                        </button>
                        <p className="mt-0.5 truncate text-xs text-slate-500">
                          <span className={job.company ? "text-slate-700" : "italic"}>{job.company || "Company not named"}</span>
                          {job.location && <> · {job.location}</>}
                        </p>
                      </td>
                      <td className="whitespace-nowrap px-3 py-3"><Badge tone={sourceTone(job.source)}>{sourceLabel(job.source)}</Badge></td>
                      <td className="whitespace-nowrap px-3 py-3 text-xs text-slate-600">{formatDate(job.discovered_at)}</td>
                      <td className="px-3 py-3"><ScoreBar score={job.score} /></td>
                      <td className="whitespace-nowrap px-3 py-3"><VerifiedBadge v={job.verification} /></td>
                      <td className="whitespace-nowrap px-3 py-3"><ApplicationBadge status={job.application_status} /></td>
                      <td className="whitespace-nowrap px-5 py-3 text-right">
                        <span className="inline-flex items-center gap-1.5">
                          <Button size="sm" variant="secondary" aria-label={`View ${job.title || "job"}`} onClick={(e) => { e.stopPropagation(); setViewing(job.id); }}>
                            <Eye className="h-4 w-4" aria-hidden /> View
                          </Button>
                          <Button
                            size="sm" variant="secondary" aria-label={`Dismiss ${job.title || "job"}`}
                            disabled={dismiss.isPending}
                            onClick={(e) => { e.stopPropagation(); dismiss.mutate(job.id); }}
                          >
                            <X className="h-4 w-4" aria-hidden /> Dismiss
                          </Button>
                          {job.job_url && (
                            <a
                              href={job.job_url} target="_blank" rel="noreferrer noopener nofollow" onClick={(e) => e.stopPropagation()}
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
              <span>
                Showing <strong className="font-semibold text-slate-800">{((page - 1) * PAGE_SIZE + 1).toLocaleString("en-IN")}–{Math.min(data.total, page * PAGE_SIZE).toLocaleString("en-IN")}</strong> of {data.total.toLocaleString("en-IN")}
              </span>
              <span className="flex items-center gap-2">
                <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
                <span className="px-1 tabular-nums">Page {page} of {pages.toLocaleString("en-IN")}</span>
                <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
              </span>
            </div>
          </>
        )}
      </div>
      <MatchedJobModal jobId={viewing} onClose={() => setViewing(null)} />
    </section>
  );
}
