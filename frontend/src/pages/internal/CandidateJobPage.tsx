import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft, Check, ExternalLink, RefreshCw, Send, ThumbsDown, ThumbsUp, XCircle,
} from "lucide-react";
import { TextInput } from "../../components/form";
import { useToast } from "../../components/Toast";
import { AdminTabNav, Alert, Badge, Button, Card, Spinner, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { errorMessage } from "../../services/api";
import {
  executions, staff, staffPortals, type ApplicationPipeline, type PipelineStage, type PreparationDetail,
} from "../../services/endpoints";
import type { PipelineJobDetail } from "../../types";
import { JdText } from "./JobDescription";
import {
  AiCompanyCheck, ApplicationBadge, ApplyViaBadge, Fact, SkillChips, VERIFY_BOX, VERIFY_ICON, money, sourceLabel,
} from "./CandidatePipeline";
import { staffKeys } from "./shared";

type Tab = "overview" | "description" | "match" | "application";

const STAGE_STYLE: Record<PipelineStage["state"], { ring: string; text: string; chip: string; chipLabel: string }> = {
  done: { ring: "bg-emerald-600 text-white", text: "text-slate-900", chip: "bg-emerald-50 text-emerald-800 ring-emerald-200", chipLabel: "Done" },
  current: { ring: "bg-brand-600 text-white ring-4 ring-brand-100", text: "font-medium text-brand-700", chip: "bg-brand-50 text-brand-800 ring-brand-200", chipLabel: "In progress" },
  attention: { ring: "bg-amber-500 text-white ring-4 ring-amber-100", text: "font-medium text-amber-900", chip: "bg-amber-50 text-amber-900 ring-amber-200", chipLabel: "Needs you" },
  blocked: { ring: "bg-red-600 text-white", text: "font-medium text-red-700", chip: "bg-red-50 text-red-800 ring-red-200", chipLabel: "Blocked" },
  pending: { ring: "bg-slate-200 text-slate-500", text: "text-slate-400", chip: "bg-slate-100 text-slate-500 ring-slate-200", chipLabel: "Waiting" },
};

function ApplicationProgress({
  pipeline, packageRow, candidateId, onRefresh,
}: {
  pipeline: ApplicationPipeline;
  packageRow?: PreparationDetail | null;
  candidateId: string;
  onRefresh: () => void;
}) {
  const toast = useToast();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const creds = pipeline.credentials;
  const applyStage = pipeline.stages.find((s) => s.key === "applied");
  const submitted = Boolean(pipeline.submitted || applyStage?.state === "done");
  const save = useMutation({
    mutationFn: async () => {
      if (!creds) return null;
      if (creds.kind === "portal_task" && creds.task_id) {
        return staffPortals.completeTask(creds.task_id, { username: username.trim(), password });
      }
      await staff.saveLogin(candidateId, { site_key: creds.site_key ?? "", username: username.trim(), password });
      return null;
    },
    onSuccess: (result) => {
      const resumed = result?.resumed ?? [];
      toast.success(resumed.length ? "Login saved. The application went out automatically." : "Login saved.");
      setUsername("");
      setPassword("");
      onRefresh();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <Card title="Application process">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-slate-600">From search to employer submission for this candidate.</p>
        <p className={cx(
          "rounded-full px-2.5 py-0.5 text-xs font-medium ring-1",
          submitted ? "bg-emerald-50 text-emerald-800 ring-emerald-200" : "bg-slate-100 text-slate-600 ring-slate-200",
        )}>
          {submitted ? "Submitted to employer" : "Not applied yet"}
        </p>
      </div>
      <ol className="grid grid-cols-1 gap-3 sm:grid-cols-5" aria-label="Application stages">
        {pipeline.stages.map((s, index) => {
          const style = STAGE_STYLE[s.state];
          return (
            <li key={s.key} className="relative flex items-start gap-2.5 sm:flex-col sm:items-start" aria-current={s.state === "current" || s.state === "attention" ? "step" : undefined}>
              {index < pipeline.stages.length - 1 && (
                <span className="pointer-events-none absolute left-7 right-0 top-3.5 hidden h-px bg-slate-200 sm:block" aria-hidden />
              )}
              <span className={cx("relative z-[1] flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-semibold", style.ring)} aria-hidden>
                {s.state === "done" ? <Check className="h-4 w-4" /> : s.state === "blocked" ? <XCircle className="h-4 w-4" /> : s.number}
              </span>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-1.5">
                  <p className={cx("text-sm", style.text)}>{s.label}</p>
                  <span className={cx("rounded-full px-1.5 py-0.5 text-[10px] font-medium ring-1", style.chip)}>{style.chipLabel}</span>
                </div>
                <p className="mt-0.5 text-xs leading-snug text-slate-500">{s.detail}</p>
                {s.key === "resume" && s.state === "done" && packageRow?.customized_document?.download_path && (
                  <a
                    href={packageRow.customized_document.download_path}
                    className="mt-2 inline-flex items-center gap-1 rounded-lg bg-brand-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-brand-700"
                  >
                    Download resume
                  </a>
                )}
                {s.key === "applied" && !submitted && (pipeline.apply_url || pipeline.register_url) && (
                  <a
                    href={(creds ? pipeline.register_url : pipeline.apply_url) || pipeline.register_url || pipeline.apply_url}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="mt-2 inline-flex items-center gap-1 rounded-lg bg-brand-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-brand-700"
                  >
                    {creds?.blocking ? "Open site to register" : pipeline.manual_only ? "Open job to apply" : "Open apply portal"}{" "}
                    <ExternalLink className="h-3 w-3" aria-hidden />
                  </a>
                )}
              </div>
            </li>
          );
        })}
      </ol>
      {creds && (
        <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-4">
          <p className="text-sm font-medium text-amber-900">
            {creds.blocking ? "Add the portal login to finish applying" : `The candidate has no ${creds.site} login yet`}
          </p>
          <p className="mt-1 text-xs text-amber-800">
            {creds.blocking
              ? `${creds.site} needs an account for this candidate. Save the login you created and the application is sent automatically.`
              : "Add it so you can apply on this site for them. Passwords are stored encrypted and never shown again."}
          </p>
          <div className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]">
            <TextInput label="Username or email" value={username} onChange={setUsername} />
            <TextInput label="Password" type="password" value={password} onChange={setPassword} />
            <div className="flex items-end">
              <Button loading={save.isPending} disabled={!username.trim() || !password} onClick={() => save.mutate()}>
                Save login
              </Button>
            </div>
          </div>
        </div>
      )}
    </Card>
  );
}

function PackageActions({ packageRow, onRefresh }: { packageRow: PreparationDetail; onRefresh: () => void }) {
  const navigate = useNavigate();
  const toast = useToast();
  const client = useQueryClient();
  const run = useMutation({
    mutationFn: () => executions.staffRun(packageRow.id),
    onSuccess: (result) => {
      toast.success(result.status === "queued" ? "Run queued." : "Run started.");
      void client.invalidateQueries({ queryKey: staffKeys.executions });
      onRefresh();
      navigate(`/internal/executions?id=${result.id}`);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const manual = useMutation({
    mutationFn: () => executions.staffManualApplied(packageRow.id),
    onSuccess: () => {
      toast.success("Marked as applied.");
      onRefresh();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Card title="Package actions">
      <div className="flex flex-wrap items-center gap-2">
        <Link
          to={`/internal/preparations?id=${packageRow.id}`}
          className="inline-flex items-center gap-2 rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
        >
          Open full package review
        </Link>
        {packageRow.status === "agent_approved" && (
          <Button loading={run.isPending} onClick={() => run.mutate()}>
            <Send className="h-4 w-4" aria-hidden /> Run application
          </Button>
        )}
        <Button variant="secondary" loading={manual.isPending} onClick={() => manual.mutate()}>
          Mark applied manually
        </Button>
      </div>
    </Card>
  );
}

export function CandidateJobPage() {
  const { id = "", jobId = "" } = useParams();
  const navigate = useNavigate();
  const client = useQueryClient();
  const toast = useToast();
  const [tab, setTab] = useState<Tab>("overview");
  const [note, setNote] = useState("");
  const key = ["staff", "candidate", id, "job", jobId];
  const detail = useQuery({
    queryKey: key,
    queryFn: () => staff.jobDetail(id, jobId),
    enabled: Boolean(id && jobId),
  });
  const refresh = () => {
    void client.invalidateQueries({ queryKey: key });
    void client.invalidateQueries({ queryKey: ["staff", "candidate", id, "jobs"] });
    void client.invalidateQueries({ queryKey: staffKeys.preparations });
  };
  const settle = (job: PipelineJobDetail) => {
    client.setQueryData(key, job);
    refresh();
  };
  const verify = useMutation({
    mutationFn: () => staff.verifyJob(id, jobId),
    onSuccess: (job) => { settle(job); toast.success("Posting read again and re-checked."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const approve = useMutation({
    mutationFn: () => staff.approveJob(id, jobId, note),
    onSuccess: ({ job, result }) => { settle(job); setNote(""); toast.success(result.message || "Approved."); },
    onError: (e) => { refresh(); toast.error(errorMessage(e)); },
  });
  const reject = useMutation({
    mutationFn: () => staff.rejectJob(id, jobId, note),
    onSuccess: ({ job }) => { settle(job); setNote(""); toast.success("Job rejected. It will not be applied to."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const apply = useMutation({
    mutationFn: () => staff.applyJob(id, jobId),
    onSuccess: ({ job, result }) => { settle(job); toast.success(result.message || "Done."); },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (detail.isLoading) return <Spinner />;
  if (detail.error || !detail.data) {
    return (
      <>
        <button type="button" onClick={() => navigate(-1)} className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800">
          <ArrowLeft className="h-4 w-4" aria-hidden /> Back
        </button>
        <Alert kind="error">{errorMessage(detail.error)}</Alert>
      </>
    );
  }

  const job = detail.data;
  const v = job.verification;
  const packageRow = job.package ?? null;
  const pipeline = job.pipeline;
  const busy = verify.isPending || approve.isPending || reject.isPending || apply.isPending;
  const salary = (job.salary_min || job.salary_max)
    ? [money(job.salary_min, job.salary_currency), money(job.salary_max, job.salary_currency)].filter(Boolean).join(" – ")
      + (job.salary_period ? ` / ${job.salary_period}` : "")
    : "";
  const applied = job.application_status === "applied" || job.preparation != null;
  const tabs: { id: Tab; label: string }[] = [
    { id: "overview", label: "Overview" },
    { id: "description", label: "Description" },
    { id: "match", label: "Match" },
    { id: "application", label: "Application" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <Link
          to={`/internal/candidates/${id}?tab=reviews`}
          className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden /> Back to relevant jobs
        </Link>
      </div>

      <section className="overflow-hidden rounded-xl bg-white shadow-sm ring-1 ring-slate-200/80">
        <div className="bg-gradient-to-r from-brand-50 via-white to-white px-4 pb-4 pt-5 sm:px-5">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
            <div className="min-w-0">
              <h1 className="text-xl font-semibold text-slate-900 sm:text-2xl">{job.title || "Job"}</h1>
              <p className="mt-1 text-sm text-slate-600">
                {[job.company, job.location].filter(Boolean).join(" · ")}
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                {v && <Badge tone={v.tone}><span className="inline-flex items-center gap-1">{VERIFY_ICON[v.tone]}{v.label}</span></Badge>}
                <ApplicationBadge status={job.application_status} />
                <Badge tone="slate">{sourceLabel(job.source)}</Badge>
                <ApplyViaBadge via={job.apply_via} />
                {job.match && <Badge tone={job.match.score >= 70 ? "green" : "amber"}>Match {Math.round(job.match.score)}%</Badge>}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {job.job_url && (
                <a
                  href={job.job_url}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
                >
                  Open posting <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                </a>
              )}
              <Button size="sm" variant="secondary" loading={verify.isPending} disabled={busy} onClick={() => verify.mutate()}>
                <RefreshCw className="h-4 w-4" aria-hidden /> Re-check with AI
              </Button>
            </div>
          </div>
        </div>
      </section>

      {pipeline && (
        <ApplicationProgress
          pipeline={pipeline}
          packageRow={packageRow}
          candidateId={id}
          onRefresh={refresh}
        />
      )}

      {v && (
        <Card title="Verification & next step">
          <div className={cx("rounded-lg border p-4", VERIFY_BOX[v.tone])}>
            <p className="flex items-center gap-2 text-sm font-semibold">
              {VERIFY_ICON[v.tone]} {v.label}{v.score != null && ` · trust score ${v.score}/100`}
            </p>
            {v.summary && <p className="mt-2 text-sm">{v.summary}</p>}
            {job.company_review && <AiCompanyCheck review={job.company_review} />}
            {v.flags.length > 0 && (
              <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm">{v.flags.map((f) => <li key={f.code}>{f.label}</li>)}</ul>
            )}
            {v.signals.length > 0 && (
              <ul className="mt-2 space-y-0.5 text-sm">{v.signals.map((s) => <li key={s.code}>✓ {s.label}</li>)}</ul>
            )}
          </div>

          <div className="mt-4 space-y-3">
            {v.status === "scam" && (
              <p className="text-sm text-red-700">This posting looks like a scam. Applying is blocked and cannot be overridden.</p>
            )}
            {v.status === "rejected" && (
              <p className="text-sm text-red-700">An agent rejected this job. It will not be applied to.</p>
            )}
            {v.status === "doubt" && (
              <div className="space-y-3">
                <p className="text-sm text-slate-700">
                  Doubtful. Decide before anything is sent. If you approve, the resume is built and the application goes out right away.
                </p>
                <TextInput label="Note (optional)" value={note} onChange={setNote} placeholder="Why you approved or rejected it" />
                <div className="flex flex-wrap gap-2">
                  <Button loading={approve.isPending} disabled={busy} onClick={() => approve.mutate()}>
                    <ThumbsUp className="h-4 w-4" aria-hidden /> Approve &amp; apply
                  </Button>
                  <Button variant="secondary" loading={reject.isPending} disabled={busy} onClick={() => reject.mutate()}>
                    <ThumbsDown className="h-4 w-4" aria-hidden /> Reject
                  </Button>
                </div>
              </div>
            )}
            {(v.status === "genuine" || v.status === "approved") && (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-sm text-slate-700">
                  {applied
                    ? `Resume prepared${job.application_status ? ` · application ${job.application_status}` : ""}${job.preparation ? ` · package ${job.preparation.status.replace(/_/g, " ")}` : ""}.`
                    : job.match && job.match.score >= job.auto_apply_min_score
                      ? `Matches ${job.match.score}% — the resume is built and applied automatically on the next search.`
                      : `Matches ${job.match ? `${job.match.score}%` : "not scored yet"}; jobs at ${job.auto_apply_min_score}% or more are applied automatically. You can apply now.`}
                </p>
                <div className="flex flex-wrap gap-2">
                  {!applied && (
                    <Button loading={apply.isPending} disabled={busy} onClick={() => apply.mutate()}>
                      <Send className="h-4 w-4" aria-hidden /> Build resume &amp; apply
                    </Button>
                  )}
                  {v.status === "genuine" && !applied && (
                    <Button variant="secondary" loading={reject.isPending} disabled={busy} onClick={() => reject.mutate()}>
                      <ThumbsDown className="h-4 w-4" aria-hidden /> Reject
                    </Button>
                  )}
                </div>
              </div>
            )}
          </div>
        </Card>
      )}

      {packageRow && <PackageActions packageRow={packageRow} onRefresh={refresh} />}

      <AdminTabNav tabs={tabs} value={tab} onChange={setTab} ariaLabel="Job dashboard sections" />

      {tab === "overview" && (
        <Card title="Job details">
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
            <Fact label="Industry" value={job.industry} />
            <Fact label="Found" value={formatDateTime(job.discovered_at)} />
            <Fact label="Posted" value={job.posted_at ? formatDateTime(job.posted_at) : ""} />
            <Fact label="Website" value={job.employer_website ? <a className="text-brand-700 hover:underline" href={job.employer_website} target="_blank" rel="noreferrer noopener">{job.employer_website}</a> : ""} />
            <Fact label="Apply via" value={<ApplyViaBadge via={job.apply_via} />} />
            <Fact label="Apply link" value={job.application_url ? <a className="break-all text-brand-700 hover:underline" href={job.application_url} target="_blank" rel="noreferrer noopener">{job.application_url}</a> : ""} />
          </dl>
          {job.contacts.length > 0 && (
            <div className="mt-5 border-t border-slate-100 pt-4">
              <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Contacts in the posting</p>
              <ul className="space-y-0.5 text-sm text-slate-800">
                {job.contacts.map((c, i) => <li key={i}>{[c.name, c.email, c.phone, c.value].filter(Boolean).join(" · ")}</li>)}
              </ul>
            </div>
          )}
        </Card>
      )}

      {tab === "description" && (
        <Card title="Job description">
          {job.description || job.responsibilities ? (
            <div className="max-h-[40rem] space-y-6 overflow-y-auto">
              {job.description && <JdText text={job.description} />}
              {job.responsibilities && (
                <div>
                  <h3 className="mb-2 text-sm font-semibold text-slate-900">Responsibilities</h3>
                  <JdText text={job.responsibilities} />
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              The full description has not been read yet. Use “Re-check with AI” to fetch it from the posting.
            </p>
          )}
          <div className="mt-4 space-y-3">
            <SkillChips title="Required skills" skills={job.required_skills} tone="slate" />
            <SkillChips title="Preferred skills" skills={job.preferred_skills} tone="slate" />
          </div>
        </Card>
      )}

      {tab === "match" && (
        <Card title="Match for this candidate">
          {job.match ? (
            <div className="space-y-4">
              <p className="text-sm font-semibold text-slate-900">Match score: {job.match.score}%</p>
              {job.match.explanation && <p className="text-sm text-slate-600">{job.match.explanation}</p>}
              <dl className="grid gap-4 sm:grid-cols-3">
                <Fact label="Experience" value={job.match.experience} />
                <Fact label="Location" value={job.match.location} />
                <Fact label="Education" value={job.match.education} />
              </dl>
              <SkillChips title="Skills they have" skills={job.match.matched_skills} tone="green" />
              <SkillChips title="Skills missing" skills={job.match.missing_skills} tone="amber" />
            </div>
          ) : (
            <p className="text-sm text-slate-500">Not scored against this candidate’s brief yet. Refresh scores from the jobs list.</p>
          )}
        </Card>
      )}

      {tab === "application" && (
        <div className="space-y-4">
          {pipeline && (
            <ApplicationProgress
              pipeline={pipeline}
              packageRow={packageRow}
              candidateId={id}
              onRefresh={refresh}
            />
          )}
          {packageRow ? (
            <PackageActions packageRow={packageRow} onRefresh={refresh} />
          ) : (
            <Card title="Start application">
              <p className="mb-3 text-sm text-slate-600">
                No package yet. Build a tailored resume and start the apply flow for this candidate.
              </p>
              <Button loading={apply.isPending} disabled={busy || v?.status === "scam" || v?.status === "rejected"} onClick={() => apply.mutate()}>
                <Send className="h-4 w-4" aria-hidden /> Build resume &amp; apply
              </Button>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}
