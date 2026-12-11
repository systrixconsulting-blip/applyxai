import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Database, ExternalLink, Eye, FileDown, RefreshCw, Search, Sparkles, Trash2, Undo2 } from "lucide-react";
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Select, TextInput } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDate, formatDateTime } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { buildUrl } from "../../services/api";
import { admin } from "../../services/endpoints";
import {
  AiCompanyCheck, Fact, money, SkillChips, sourceLabel, sourceTone, VERIFY_BOX, VERIFY_ICON, VerifiedBadge,
} from "../internal/CandidatePipeline";
import { FilterChip, PAGE_SIZE, Table, Td } from "./shared";

const VERDICTS = [
  { value: "", label: "All" },
  { value: "genuine", label: "Genuine" },
  { value: "doubt", label: "Needs approval" },
  { value: "blocked", label: "Blocked" },
] as const;

const LISTINGS = [
  { value: "listed", label: "Open listings" },
  { value: "closed", label: "Closed, expired or removed" },
  { value: "all", label: "Everything stored" },
];

const SORTS = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "company", label: "Company (A–Z)" },
  { value: "title", label: "Job title (A–Z)" },
];

function AdminJobModal({ jobId, onClose }: { jobId: string | null; onClose: () => void }) {
  const client = useQueryClient();
  const toast = useToast();
  const key = ["admin", "job", jobId];
  const detail = useQuery({ queryKey: key, queryFn: () => admin.job(jobId!), enabled: jobId != null });
  const verify = useMutation({
    mutationFn: () => admin.verifyJob(jobId!),
    onSuccess: (job) => {
      client.setQueryData(key, job);
      void client.invalidateQueries({ queryKey: ["admin", "jobs"] });
      toast.success("Posting read again and re-checked.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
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
            <a href={job.job_url} target="_blank" rel="noreferrer noopener" className="mr-auto inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">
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
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="flex items-center gap-2 text-sm font-semibold">{VERIFY_ICON[v.tone]} {v.label}{v.score != null && ` · trust score ${v.score}/100`}</p>
              <Button size="sm" variant="secondary" loading={verify.isPending} onClick={() => verify.mutate()}>
                <RefreshCw className="h-4 w-4" aria-hidden /> Re-check with AI
              </Button>
            </div>
            {v.summary && <p className="mt-2 text-sm">{v.summary}</p>}
            {job.company_review && <AiCompanyCheck review={job.company_review} />}
            {v.flags.length > 0 && <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm">{v.flags.map((f) => <li key={f.code}>{f.label}</li>)}</ul>}
            {v.signals.length > 0 && <ul className="mt-2 space-y-0.5 text-sm">{v.signals.map((s) => <li key={s.code}>✓ {s.label}</li>)}</ul>}
          </div>

          <p className="text-sm text-slate-600">
            Matched to <strong className="text-slate-900">{job.candidates_matched.toLocaleString("en-IN")}</strong> candidate(s) at 60% or more;{" "}
            <strong className="text-slate-900">{job.applied.toLocaleString("en-IN")}</strong> applied.
          </p>

          <dl className="grid gap-4 sm:grid-cols-3">
            <Fact label="Company" value={job.company ? <Link className="text-brand-700 hover:underline" to={`/admin/companies/${encodeURIComponent(job.company)}`}>{job.company}</Link> : ""} />
            <Fact label="Location" value={job.location} />
            <Fact label="Source" value={sourceLabel(job.source)} />
            <Fact label="Listing" value={sourceLabel(job.listing_status)} />
            <Fact label="Type" value={sourceLabel(job.employment_type)} />
            <Fact label="Work setting" value={sourceLabel(job.work_setting)} />
            <Fact label="Level" value={sourceLabel(job.experience_level)} />
            <Fact label="Experience" value={job.experience_min != null || job.experience_max != null ? `${job.experience_min ?? 0}–${job.experience_max ?? "+"} yrs` : ""} />
            <Fact label="Salary" value={salary} />
            <Fact label="Education" value={job.education} />
            <Fact label="Industry" value={job.industry} />
            <Fact label="Found" value={formatDateTime(job.discovered_at)} />
            <Fact label="Posted" value={job.posted_at ? formatDateTime(job.posted_at) : ""} />
            <Fact label="Website" value={job.employer_website ? <a className="text-brand-700 hover:underline" href={job.employer_website} target="_blank" rel="noreferrer noopener">{job.employer_website}</a> : ""} />
            <Fact label="Apply link" value={job.application_url ? <a className="break-all text-brand-700 hover:underline" href={job.application_url} target="_blank" rel="noreferrer noopener">{job.application_url}</a> : ""} />
          </dl>

          <SkillChips title="Required skills" skills={job.required_skills} tone="slate" />
          <SkillChips title="Preferred skills" skills={job.preferred_skills} tone="slate" />

          {job.contacts.length > 0 && (
            <div>
              <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Contacts in the posting</p>
              <ul className="space-y-0.5 text-sm text-slate-800">
                {job.contacts.map((c, i) => <li key={i}>{[c.name, c.email, c.phone, c.value].filter(Boolean).join(" · ")}</li>)}
              </ul>
            </div>
          )}

          <div>
            <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Job description</p>
            {job.description ? (
              <p className="max-h-80 overflow-y-auto whitespace-pre-line rounded-lg bg-slate-50 p-3 text-sm text-slate-800">{job.description}</p>
            ) : (
              <p className="text-sm text-slate-500">The full description has not been read yet. “Re-check with AI” reads the posting from its link.</p>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
}

export function AdminJobsPage() {
  const [searchParams] = useSearchParams();
  const [term, setTerm] = useState("");
  const [source, setSource] = useState(() => searchParams.get("source")?.trim() || "");
  const [verdict, setVerdict] = useState("");
  const [listing, setListing] = useState("listed");
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);
  const [viewing, setViewing] = useState<string | null>(null);
  const [removing, setRemoving] = useState<{ id: string; title: string } | null>(null);
  const [reason, setReason] = useState("");
  const client = useQueryClient();
  const toast = useToast();
  const remove = useMutation({
    mutationFn: () => admin.removeJob(removing!.id, reason.trim()),
    onSuccess: () => { toast.success("Job removed from every candidate's list."); setRemoving(null); setReason(""); void client.invalidateQueries({ queryKey: ["admin", "jobs"] }); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const restore = useMutation({
    mutationFn: (id: string) => admin.restoreJob(id),
    onSuccess: () => { toast.success("Job restored."); void client.invalidateQueries({ queryKey: ["admin", "jobs"] }); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const q = useDebounced(term.trim());
  const query = { q: q || undefined, source: source || undefined, verdict: verdict || undefined, listing, sort, page, page_size: PAGE_SIZE };
  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: ["admin", "jobs", query], queryFn: () => admin.jobs(query), placeholderData: keepPreviousData,
    // The AI reviews a few companies per load; keep looking until this page has been fully reviewed.
    refetchInterval: (state) => ((state.state.data?.ai_pending ?? 0) > 0 ? 2000 : false),
  });
  const reset = () => setPage(1);
  const counts = data?.counts;
  const countFor = (v: string) => (!counts ? undefined : v === "" ? counts.genuine + counts.doubt + counts.blocked : counts[v as keyof typeof counts]);
  const hasFilters = Boolean(q || source || verdict || listing !== "listed" || sort !== "newest");
  const pending = data?.ai_pending ?? 0;

  return (
    <>
      <PageHeader
        title="Jobs"
        description="Every job any search has found, whoever it was found for. Candidates only see the ones that fit their brief; the full catalogue lives here."
        actions={(
          <a
            href={buildUrl("/admin/export/jobs", { q: q || undefined, source: source || undefined, listing })}
            className="inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
          >
            <FileDown className="h-4 w-4" aria-hidden /> Export CSV
          </a>
        )}
      />
      <Card>
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_repeat(3,minmax(0,13rem))] lg:items-end">
          <div className="relative">
            <TextInput
              label="Search" value={term} onChange={(v) => { setTerm(v); reset(); }} placeholder="Job title, company or location"
              maxLength={200} className="pl-9"
            />
            <Search className="pointer-events-none absolute bottom-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden />
          </div>
          <Select
            label="Source" value={source} onChange={(v) => { setSource(v); reset(); }}
            options={[{ value: "", label: "All sources" }, ...(data?.sources ?? []).map((s) => ({ value: s.key, label: `${sourceLabel(s.key)} (${s.count.toLocaleString("en-IN")})` }))]}
          />
          <Select label="Listing" value={listing} onChange={(v) => { setListing(v); reset(); }} options={LISTINGS} />
          <Select label="Sort by" value={sort} onChange={(v) => { setSort(v); reset(); }} options={SORTS} />
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-2">
          {VERDICTS.map((f) => {
            const n = countFor(f.value);
            return (
              <FilterChip key={f.value || "all"} active={verdict === f.value} onClick={() => { setVerdict(f.value); reset(); }}>
                {f.label}{n != null && <span className="ml-1.5 tabular-nums text-xs opacity-70">{n.toLocaleString("en-IN")}</span>}
              </FilterChip>
            );
          })}
          {hasFilters && (
            <button
              type="button" className="ml-1 text-sm font-medium text-brand-700 hover:underline"
              onClick={() => { setTerm(""); setSource(""); setVerdict(""); setListing("listed"); setSort("newest"); reset(); }}
            >
              Clear all
            </button>
          )}
        </div>
      </Card>

      <div className="mt-6">
        {isLoading ? <Spinner /> : error || !data ? <Alert kind="error">{errorMessage(error)}</Alert> : data.total === 0 ? (
          <Card>
            <EmptyState icon={<Database className="h-10 w-10" />} title="No jobs found">
              {hasFilters ? "Try a different search or filter." : "Jobs appear here as soon as a search finds them."}
            </EmptyState>
          </Card>
        ) : (
          <Card className={cx(isFetching && "opacity-70 transition-opacity")}>
            <p className="mb-4 flex flex-wrap items-center gap-x-3 text-sm text-slate-600">
              <span>
                Showing <span className="font-medium text-slate-900">{data.items.length}</span> of{" "}
                <span className="font-medium text-slate-900">{data.total.toLocaleString("en-IN")}</span> jobs
              </span>
              {pending > 0 && (
                <span role="status" className="inline-flex items-center gap-1.5 text-brand-700">
                  <Sparkles className="h-4 w-4 animate-pulse" aria-hidden /> AI is checking {pending} {pending === 1 ? "company" : "companies"}…
                </span>
              )}
            </p>
            <Table head={["Job", "Source", "Found", "Verified", "Matched", "Applied", ""]} dim={isFetching}>
              {data.items.map((job) => (
                <tr key={job.id} className="cursor-pointer hover:bg-slate-50/80" onClick={() => setViewing(job.id)}>
                  <Td>
                    <button
                      type="button" onClick={(e) => { e.stopPropagation(); setViewing(job.id); }}
                      className="block max-w-xs truncate text-left font-medium text-slate-900 hover:text-brand-700 hover:underline" title={job.title}
                    >
                      {job.title || "Untitled job"}
                    </button>
                    <p className="mt-0.5 max-w-xs truncate text-xs text-slate-500">
                      <span className={job.company ? "text-slate-700" : "italic"}>{job.company || "Company not named"}</span>
                      {job.location && <> · {job.location}</>}
                    </p>
                  </Td>
                  <Td className="whitespace-nowrap"><Badge tone={sourceTone(job.source)}>{sourceLabel(job.source)}</Badge></Td>
                  <Td className="whitespace-nowrap text-xs text-slate-600">{formatDate(job.discovered_at)}</Td>
                  <Td className="whitespace-nowrap"><VerifiedBadge v={job.verification} /></Td>
                  <Td className="tabular-nums">{job.candidates_matched.toLocaleString("en-IN")}</Td>
                  <Td className="tabular-nums font-medium text-emerald-800">{job.applied.toLocaleString("en-IN")}</Td>
                  <Td className="whitespace-nowrap">
                    <span className="inline-flex items-center gap-1.5">
                      <Button size="sm" variant="secondary" aria-label={`View ${job.title || "job"}`} onClick={(e) => { e.stopPropagation(); setViewing(job.id); }}>
                        <Eye className="h-4 w-4" aria-hidden /> View
                      </Button>
                      {job.listing_status === "removed" ? (
                        <Button size="sm" variant="secondary" loading={restore.isPending} onClick={(e) => { e.stopPropagation(); restore.mutate(job.id); }}>
                          <Undo2 className="h-4 w-4" aria-hidden /> Restore
                        </Button>
                      ) : (
                        <Button size="sm" variant="secondary" aria-label={`Remove ${job.title || "job"}`} onClick={(e) => { e.stopPropagation(); setRemoving({ id: job.id, title: job.title || "this job" }); }}>
                          <Trash2 className="h-4 w-4" aria-hidden />
                        </Button>
                      )}
                      {job.job_url && (
                        <a
                          href={job.job_url} target="_blank" rel="noreferrer noopener" onClick={(e) => e.stopPropagation()}
                          className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-brand-700"
                          aria-label={`Open ${job.title || "job"} on ${sourceLabel(job.source)}`} title="Open original posting"
                        >
                          <ExternalLink className="h-4 w-4" aria-hidden />
                        </a>
                      )}
                    </span>
                  </Td>
                </tr>
              ))}
            </Table>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </Card>
        )}
      </div>
      <AdminJobModal jobId={viewing} onClose={() => setViewing(null)} />
      <ConfirmDialog
        open={removing !== null} title="Remove this job?" confirmLabel="Remove" danger loading={remove.isPending}
        onClose={() => { setRemoving(null); setReason(""); }} onConfirm={() => remove.mutate()}
        message={(
          <div className="space-y-3">
            <p className="text-sm text-slate-600">{removing?.title} disappears from every candidate&apos;s list and from automatic applying. You can restore it from the Closed list.</p>
            <TextInput label="Reason (saved in the audit log)" value={reason} onChange={setReason} />
          </div>
        )}
      />
    </>
  );
}
