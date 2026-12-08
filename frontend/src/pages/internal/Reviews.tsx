import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft, Check, CheckCircle2, ChevronRight, Circle, Download, ExternalLink, FileText, MessageCircle, MessageSquareWarning, Pause,
  Play, Search, ShieldAlert, ShieldCheck, ShieldQuestion, Sparkles, XCircle,
} from "lucide-react";
import { TextArea, TextInput } from "../../components/form";
import { ConfirmDialog } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { AdminTabNav, Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDateTime, formatRelative } from "../../lib/format";
import { errorMessage } from "../../services/api";
import {
  executions, staff, staffPortals, type ApplicationPipeline, type PipelineStage, type PreparationDetail, type PreparationStage,
} from "../../services/endpoints";
import { JobDescriptionCard } from "./JobDescription";
import {
  Fact, PersonCell, PreparationBadge, matchesQuery, needsMyReview, personName, staffKeys, usePreparationQueue,
} from "./shared";

/** What the agent has to do, not just where the package sits. */
type Group = "review" | "apply" | "candidate" | "applied" | "closed" | "all";

const GROUPS: { id: Group; label: string; hint: string; tone: string }[] = [
  { id: "review", label: "To review", hint: "The candidate approved these. Your decision is next.", tone: "text-amber-700" },
  { id: "apply", label: "To apply", hint: "You approved these. Run them, or apply by hand where a site cannot be automated.", tone: "text-blue-700" },
  { id: "candidate", label: "With candidate", hint: "Waiting on the candidate. Nothing for you to do yet.", tone: "text-slate-700" },
  { id: "applied", label: "Applied", hint: "Sent to the employer.", tone: "text-emerald-700" },
  { id: "closed", label: "Closed", hint: "On hold, rejected, cancelled, or blocked because the job looks unsafe.", tone: "text-slate-700" },
  { id: "all", label: "All", hint: "Every package for your candidates.", tone: "text-slate-700" },
];

const STAGE_TO_GROUP: Record<PreparationStage, Exclude<Group, "all">> = {
  review: "review", ready: "apply", applying: "apply", with_candidate: "candidate", applied: "applied", simulated: "applied", blocked: "closed", closed: "closed",
};

const STAGE_BADGE: Record<PreparationStage, { label: string; tone: "amber" | "blue" | "slate" | "green" | "red" }> = {
  review: { label: "Needs your review", tone: "amber" },
  ready: { label: "Ready to apply", tone: "blue" },
  applying: { label: "Applying", tone: "blue" },
  with_candidate: { label: "With candidate", tone: "slate" },
  applied: { label: "Applied", tone: "green" },
  simulated: { label: "Simulated, not sent", tone: "amber" },
  blocked: { label: "Blocked — unsafe job", tone: "red" },
  closed: { label: "Closed", tone: "slate" },
};

const CLOSED = new Set(["on_hold", "rejected", "cancelled"]);

/** The server decides the stage; this only covers an older response that does not carry one. */
function stageOf(p: PreparationDetail): PreparationStage {
  if (p.stage) return p.stage;
  if (p.application_status === "applied") return "applied";
  if (CLOSED.has(p.status)) return "closed";
  if (needsMyReview(p)) return "review";
  if (p.status === "agent_approved") return "ready";
  return "with_candidate";
}

function StageBadge({ p }: { p: PreparationDetail }) {
  const stage = stageOf(p);
  if (stage === "closed") return <PreparationBadge status={p.status} />;
  const { label, tone } = STAGE_BADGE[stage];
  return <Badge tone={tone}>{label}</Badge>;
}

const VERIFY_ICON = {
  green: <ShieldCheck className="h-3.5 w-3.5" aria-hidden />,
  amber: <ShieldQuestion className="h-3.5 w-3.5" aria-hidden />,
  red: <ShieldAlert className="h-3.5 w-3.5" aria-hidden />,
  slate: <ShieldQuestion className="h-3.5 w-3.5" aria-hidden />,
} as const;

function VerifyChip({ p }: { p: PreparationDetail }) {
  const v = p.verification;
  if (!v) return null;
  return (
    <span title={v.summary}>
      <Badge tone={v.tone}><span className="inline-flex items-center gap-1">{VERIFY_ICON[v.tone]}{v.status === "genuine" ? "Genuine" : v.status === "approved" ? "Approved" : v.status === "doubt" ? "Doubt" : v.status === "rejected" ? "Rejected" : v.status === "scam" ? "Scam" : "Unchecked"}</span></Badge>
    </span>
  );
}

const time = (iso?: string) => (iso ? new Date(iso).getTime() : 0);

// ----------------------------------------------------------------------------- queue page
export function InternalPreparationsPage() {
  const queue = usePreparationQueue();
  const [params, setParams] = useSearchParams();
  const selected = params.get("id") ?? "";
  const [chosen, setChosen] = useState<Group | null>(null);
  const [q, setQ] = useState("");

  const items = queue.data ?? [];
  const counts = useMemo(() => {
    const c: Record<Group, number> = { review: 0, apply: 0, candidate: 0, applied: 0, closed: 0, all: items.length };
    for (const p of items) c[STAGE_TO_GROUP[stageOf(p)]] += 1;
    return c;
  }, [items]);
  // Open on the first list that has work in it, so the page never lands on an empty tab while packages wait elsewhere.
  const group: Group = chosen ?? (counts.review ? "review" : counts.apply ? "apply" : counts.candidate ? "candidate" : "all");
  const visible = useMemo(() => {
    const rows = items.filter((p) => (group === "all" || STAGE_TO_GROUP[stageOf(p)] === group)
      && matchesQuery([p.job_title, p.job_company, personName(p), p.candidate_email, p.job_source], q));
    // Work waiting for a person goes oldest first so nothing sits; everything else shows the latest first.
    const oldestFirst = group === "review" || group === "apply";
    return [...rows].sort((a, b) => (oldestFirst ? time(a.updated_at) - time(b.updated_at) : time(b.updated_at) - time(a.updated_at)));
  }, [items, group, q]);

  const select = (id: string) => setParams(id ? { id } : {}, { replace: true });
  const active = GROUPS.find((g) => g.id === group)!;

  if (queue.isLoading) return <Spinner />;
  if (queue.error) return <Alert kind="error">{errorMessage(queue.error)}</Alert>;

  return (
    <>
      <PageHeader
        title="Application reviews"
        description="Check each package an assigned candidate has approved. Approving a package does not send it: applying is a separate step, and jobs that look like scams are blocked."
      />

      {items.length === 0 ? (
        <Card>
          <EmptyState icon={<FileText className="h-10 w-10" aria-hidden />} title="No packages yet">
            Packages appear after an assigned candidate sends one for review.
          </EmptyState>
        </Card>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,24rem)_minmax(0,1fr)]">
          <div className={cx("space-y-4", selected && "hidden lg:block")}>
            <Card>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                <input
                  type="search" value={q} onChange={(e) => setQ(e.target.value)} maxLength={200} aria-label="Search"
                  placeholder="Job, company or candidate"
                  className="block w-full rounded-lg border-0 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-brand-600"
                />
              </div>
              <div role="tablist" aria-label="Package stage" className="mt-3 grid grid-cols-3 gap-1 rounded-lg bg-slate-100 p-1">
                {GROUPS.map((g) => {
                  const on = group === g.id;
                  return (
                    <button
                      key={g.id} type="button" role="tab" aria-selected={on} onClick={() => setChosen(g.id)}
                      className={cx(
                        "rounded-md px-2 py-1.5 text-center text-xs font-medium leading-tight transition-colors",
                        on ? cx("bg-white shadow-sm ring-1 ring-slate-200", g.tone) : "text-slate-600 hover:bg-white/60",
                      )}
                    >
                      {g.label}
                      <span className={cx("mt-0.5 block text-sm font-semibold tabular-nums", !on && counts[g.id] === 0 && "text-slate-400")}>{counts[g.id]}</span>
                    </button>
                  );
                })}
              </div>
              <p className="mt-3 text-xs text-slate-500">{active.hint}</p>
            </Card>

            {visible.length === 0 ? (
              <Card>
                <EmptyState title={group === "review" ? "Nothing to review" : "No packages here"}>
                  {group === "review" ? "You're all caught up." : q ? "No package matches that search." : "Try another tab."}
                  {counts.apply > 0 && group === "review" && (
                    <button type="button" className="mt-3 block text-sm font-medium text-brand-700 hover:underline" onClick={() => setChosen("apply")}>
                      {counts.apply} ready to apply →
                    </button>
                  )}
                </EmptyState>
              </Card>
            ) : (
              <ul className="space-y-2">
                {visible.map((p) => (
                  <li key={p.id}>
                    <button
                      type="button"
                      onClick={() => select(p.id)}
                      aria-current={selected === p.id}
                      className={cx(
                        "w-full rounded-xl bg-white p-4 text-left shadow-sm ring-1 transition hover:shadow-md",
                        selected === p.id ? "ring-2 ring-brand-600" : "ring-slate-200/80",
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="min-w-0">
                          <span className="block truncate font-medium text-slate-900">{p.job_title || "Job"}</span>
                          <span className="block truncate text-sm text-slate-600">{p.job_company || "Company not named"}</span>
                        </span>
                        <span className="flex shrink-0 items-center gap-2">
                          {p.match_score != null && (
                            <span className={cx("text-sm font-semibold tabular-nums", p.match_score >= 70 ? "text-emerald-700" : "text-slate-500")} title="Match with the candidate">
                              {Math.round(p.match_score)}%
                            </span>
                          )}
                          <ChevronRight className="h-4 w-4 text-slate-400 lg:hidden" aria-hidden />
                        </span>
                      </div>
                      <p className="mt-1 truncate text-xs text-slate-500">{personName(p)}</p>
                      <div className="mt-3 flex flex-wrap items-center gap-2">
                        <StageBadge p={p} />
                        <VerifyChip p={p} />
                        <span className="text-xs text-slate-500">v{p.version}</span>
                        {p.updated_at && <span className="text-xs text-slate-400">· {formatRelative(p.updated_at)}</span>}
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className={cx(!selected && "hidden lg:block")}>
            {selected ? (
              <ReviewDetail id={selected} onBack={() => select("")} />
            ) : (
              <Card>
                <EmptyState icon={<ShieldCheck className="h-10 w-10" aria-hidden />} title="Select a package">
                  Choose one from the list to read the assessment, compare the resumes, and decide.
                </EmptyState>
              </Card>
            )}
          </div>
        </div>
      )}
    </>
  );
}

/** Where this package is on its way to the employer. */
const STAGE_STYLE: Record<PipelineStage["state"], { ring: string; text: string; chip: string; chipLabel: string }> = {
  done: { ring: "bg-emerald-600 text-white", text: "text-slate-900", chip: "bg-emerald-50 text-emerald-800 ring-emerald-200", chipLabel: "Done" },
  current: { ring: "bg-brand-600 text-white ring-4 ring-brand-100", text: "font-medium text-brand-700", chip: "bg-brand-50 text-brand-800 ring-brand-200", chipLabel: "In progress" },
  attention: { ring: "bg-amber-500 text-white ring-4 ring-amber-100", text: "font-medium text-amber-900", chip: "bg-amber-50 text-amber-900 ring-amber-200", chipLabel: "Needs you" },
  blocked: { ring: "bg-red-600 text-white", text: "font-medium text-red-700", chip: "bg-red-50 text-red-800 ring-red-200", chipLabel: "Blocked" },
  pending: { ring: "bg-slate-200 text-slate-500", text: "text-slate-400", chip: "bg-slate-100 text-slate-500 ring-slate-200", chipLabel: "Waiting" },
};

/** The five steps every application goes through on its own. The agent only steps in where a step asks for it. */
function ApplicationStages({ p }: { p: PreparationDetail }) {
  const client = useQueryClient();
  const toast = useToast();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const pipeline = p.pipeline as ApplicationPipeline;
  const creds = pipeline.credentials;
  const applyStage = pipeline.stages.find((s) => s.key === "applied");
  const submitted = Boolean(pipeline.submitted || applyStage?.state === "done");
  const save = useMutation({
    mutationFn: async () => {
      if (!creds || !p.candidate_user_id) return null;
      if (creds.kind === "portal_task" && creds.task_id) {
        return staffPortals.completeTask(creds.task_id, { username: username.trim(), password });
      }
      await staff.saveLogin(p.candidate_user_id, { site_key: creds.site_key ?? "", username: username.trim(), password });
      return null;
    },
    onSuccess: (result) => {
      const resumed = result?.resumed ?? [];
      toast.success(resumed.length ? "Login saved. The application went out automatically." : "Login saved.");
      setUsername("");
      setPassword("");
      void client.invalidateQueries({ queryKey: staffKeys.preparations });
      void client.invalidateQueries({ queryKey: ["staff", "portals"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <div className="mt-5 border-t border-slate-100 pt-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Application progress</p>
        <p className={cx("rounded-full px-2.5 py-0.5 text-xs font-medium ring-1", submitted ? "bg-emerald-50 text-emerald-800 ring-emerald-200" : "bg-slate-100 text-slate-600 ring-slate-200")}>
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
                {s.key === "resume" && s.state === "done" && p.customized_document?.download_path && (
                  <a
                    href={p.customized_document.download_path}
                    className="mt-2 inline-flex items-center gap-1 rounded-lg bg-brand-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-brand-700"
                  >
                    <Download className="h-3 w-3" aria-hidden />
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
          {pipeline.register_url && (
            <a
              href={pipeline.register_url} target="_blank" rel="noreferrer noopener"
              className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-amber-900 underline"
            >
              Register the account on {creds.site} <ExternalLink className="h-3 w-3" aria-hidden />
            </a>
          )}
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
    </div>
  );
}

function Progress({ p }: { p: PreparationDetail }) {
  if (p.pipeline) return <ApplicationStages p={p} />;
  const stage = stageOf(p);
  const steps = [
    { label: "Prepared", done: !["job_selected", "eligibility_check", "preparation_in_progress", "validation_required"].includes(p.status) },
    { label: "Candidate approved", done: p.candidate_approval_status === "approved" },
    { label: "You approved", done: p.agent_approval_status === "approved" },
    { label: "Applied", done: stage === "applied" },
  ];
  const current = steps.findIndex((s) => !s.done);
  return (
    <ol className="mt-5 grid grid-cols-2 gap-3 border-t border-slate-100 pt-4 sm:grid-cols-4" aria-label="Progress">
      {steps.map((s, i) => (
        <li key={s.label} className="flex items-center gap-2 text-sm">
          {s.done
            ? <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" aria-hidden />
            : <Circle className={cx("h-5 w-5 shrink-0", i === current ? "text-brand-600" : "text-slate-300")} aria-hidden />}
          <span className={cx(s.done ? "text-slate-900" : i === current ? "font-medium text-brand-700" : "text-slate-400")}>{s.label}</span>
        </li>
      ))}
    </ol>
  );
}

function VerificationBanner({ p }: { p: PreparationDetail }) {
  const v = p.verification;
  if (!v || v.status === "unchecked") return null;
  const box = {
    green: "border-emerald-200 bg-emerald-50 text-emerald-900",
    amber: "border-amber-200 bg-amber-50 text-amber-900",
    red: "border-red-200 bg-red-50 text-red-900",
    slate: "border-slate-200 bg-slate-50 text-slate-700",
  }[v.tone];
  return (
    <div className={cx("rounded-lg border p-4 text-sm", box)}>
      <p className="flex items-center gap-2 font-semibold">{VERIFY_ICON[v.tone]} Job check: {v.label}{v.score != null && ` · trust score ${v.score}/100`}</p>
      {v.summary && <p className="mt-1">{v.summary}</p>}
      {v.ai?.checked && v.ai.summary && (
        <p className="mt-2 flex gap-1.5 rounded-md bg-white/70 p-2 ring-1 ring-black/5">
          <Sparkles className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
          <span><strong>AI company check</strong>{v.ai.confidence != null ? ` (${v.ai.confidence}% sure)` : ""}: {v.ai.summary}</span>
        </p>
      )}
      {v.flags.length > 0 && <ul className="mt-2 list-disc space-y-0.5 pl-5">{v.flags.map((f) => <li key={f.code}>{f.label}</li>)}</ul>}
      {v.blocked && <p className="mt-2 font-medium">This package cannot be approved or applied while the job is blocked.</p>}
      {p.candidate_user_id && (
        <Link to={`/internal/candidates/${p.candidate_user_id}?tab=jobs`} className="mt-2 inline-block text-xs font-medium underline">
          See this job in the candidate&apos;s Jobs tab
        </Link>
      )}
    </div>
  );
}

// ----------------------------------------------------------------------------- detail
type Tab = "summary" | "jd" | "resumes" | "answers" | "history";
type Decision = "approve" | "changes" | "hold" | "reject";

const DECISION_COPY: Record<Decision, { title: string; message: string; confirm: string; danger: boolean; done: string }> = {
  approve: {
    title: "Approve this version?",
    message: "The candidate can then authorize a submission. Approving does not send anything to an employer.",
    confirm: "Approve", danger: false, done: "Package approved.",
  },
  changes: { title: "Send back for corrections?", message: "The candidate sees your correction note and can edit the package.", confirm: "Request corrections", danger: false, done: "Corrections requested." },
  hold: { title: "Put this package on hold?", message: "It leaves your review queue until it is reopened.", confirm: "Hold", danger: false, done: "Package put on hold." },
  reject: { title: "Reject this package?", message: "Rejection is final for this package.", confirm: "Reject", danger: true, done: "Package rejected." },
};

function resultTone(result: string): "green" | "amber" | "red" | "slate" {
  const v = result.toLowerCase();
  if (/(not|no |missing|fail|mismatch|gap)/.test(v)) return "red";
  if (/(partial|unclear|unknown|verify|review)/.test(v)) return "amber";
  if (/(meet|match|yes|pass|strong|good|ok)/.test(v)) return "green";
  return "slate";
}

function ReviewDetail({ id, onBack }: { id: string; onBack: () => void }) {
  const client = useQueryClient();
  const toast = useToast();
  const detail = useQuery({ queryKey: [...staffKeys.preparations, id], queryFn: () => staff.preparation(id) });
  const events = useQuery({ queryKey: [...staffKeys.preparations, id, "events"], queryFn: () => staff.preparationEvents(id) });
  const [tab, setTab] = useState<Tab>("summary");
  const [correction, setCorrection] = useState("");
  const [internalNote, setInternalNote] = useState("");
  const [pending, setPending] = useState<Decision | null>(null);

  const askCandidate = useMutation({
    mutationFn: () => staff.askCandidate(id),
    onSuccess: () => {
      toast.success("Asked in the candidate's chat.");
      void client.invalidateQueries({ queryKey: ["staff", "chat"] });
    },
  });

  const navigate = useNavigate();
  const run = useMutation({
    mutationFn: () => executions.staffRun(id),
    onSuccess: (result) => {
      void client.invalidateQueries({ queryKey: staffKeys.preparations });
      void client.invalidateQueries({ queryKey: staffKeys.executions });
      toast.success(
        result.status === "queued"
          ? "Run queued for the Playwright worker."
          : "Run started. Open Runs to follow it.",
      );
      navigate(`/internal/executions?id=${result.id}`);
    },
  });

  const manualApplied = useMutation({
    mutationFn: () => executions.staffManualApplied(id),
    onSuccess: () => {
      toast.success("Marked as applied.");
      void client.invalidateQueries({ queryKey: staffKeys.preparations });
      void client.invalidateQueries({ queryKey: staffKeys.executions });
    },
  });

  const captureJd = useMutation({
    mutationFn: () => staff.captureJd(id),
    onSuccess: (row) => {
      client.setQueryData([...staffKeys.preparations, id], row);
      if (row.job_description?.status === "captured") toast.success("Job description captured from the link.");
    },
  });

  const useBrief = useMutation({
    mutationFn: () => staff.useBrief(id),
    onSuccess: () => {
      toast.success("Approved from the candidate's job brief and ready for your review.");
      void client.invalidateQueries({ queryKey: staffKeys.preparations });
    },
  });

  const decide = useMutation({
    mutationFn: (decision: Decision) => staff.decide(id, {
      decision, note: correction.trim(), internal_note: internalNote.trim(), expected_version: detail.data?.version ?? 0,
    }),
    onSuccess: (_row, decision) => {
      toast.success(DECISION_COPY[decision].done);
      setPending(null);
      setCorrection("");
      setInternalNote("");
      void client.invalidateQueries({ queryKey: staffKeys.preparations });
    },
    onError: () => setPending(null),
  });

  if (detail.isLoading) return <Spinner />;
  if (detail.error || !detail.data) return <Alert kind="error">{errorMessage(detail.error)}</Alert>;
  const p = detail.data;
  const blocked = Boolean(p.verification?.blocked);
  const applied = stageOf(p) === "applied";
  const open = needsMyReview(p);
  const missing = [...(p.missing_information ?? []), ...(p.assessment?.missing ?? [])];
  const unconfirmed = p.unsupported ?? [];
  const tabs: { id: Tab; label: string }[] = [
    { id: "summary", label: "Assessment" },
    { id: "jd", label: "Job description" },
    { id: "resumes", label: "Resumes" },
    { id: "answers", label: `Answers (${(p.answers ?? []).length})` },
    { id: "history", label: "History" },
  ];

  return (
    <div className="space-y-6">
      <Card>
        <button type="button" onClick={onBack} className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700 lg:hidden">
          <ArrowLeft className="h-4 w-4" aria-hidden /> Back to queue
        </button>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <h2 className="text-lg font-semibold text-slate-900">{p.job_title || "Job"}{p.job_company ? ` at ${p.job_company}` : ""}</h2>
            <div className="mt-2">
              {p.candidate_user_id ? (
                <Link to={`/internal/candidates/${p.candidate_user_id}`} className="inline-block hover:opacity-80">
                  <PersonCell name={personName(p)} email={p.candidate_email} />
                </Link>
              ) : <PersonCell name={personName(p)} email={p.candidate_email} />}
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <PreparationBadge status={p.status} />
            <VerifyChip p={p} />
            <Badge tone="slate">Version {p.version}</Badge>
            {applied ? <Badge tone="green">Applied</Badge> : <Badge tone="slate">Not submitted</Badge>}
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-slate-600">
          {p.match_score != null && <span>Match <strong className={cx("tabular-nums", p.match_score >= 70 ? "text-emerald-700" : "text-slate-800")}>{Math.round(p.match_score)}%</strong></span>}
          {p.job_source && <span>Source <strong className="text-slate-800">{p.job_source.replace(/[-_]/g, " ")}</strong></span>}
          {p.updated_at && <span>Updated {formatRelative(p.updated_at)}</span>}
          {p.job_url && (
            <a href={p.job_url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 font-medium text-brand-700 hover:underline">
              Open job <ExternalLink className="h-3.5 w-3.5" aria-hidden />
            </a>
          )}
        </div>
        <Progress p={p} />
        <dl className="mt-5 grid gap-4 border-t border-slate-100 pt-4 sm:grid-cols-3">
          <Fact label="Candidate approval"><ApprovalBadge value={p.candidate_approval_status} /></Fact>
          <Fact label="Your approval"><ApprovalBadge value={p.agent_approval_status} /></Fact>
          <Fact label="Checks">
            {p.run_readiness && p.status === "agent_approved" ? (
              <>
                <span>{p.run_readiness.ready ? "Ready to run" : p.run_readiness.run_id ? "Run in progress" : "Not ready to run"}</span>
                {!p.run_readiness.ready && p.run_readiness.reason && (
                  <span className="mt-1 block text-xs font-normal text-slate-500">{p.run_readiness.reason}</span>
                )}
              </>
            ) : p.validation_status ? p.validation_status.replaceAll("_", " ") : "—"}
          </Fact>
        </dl>
      </Card>

      <VerificationBanner p={p} />

      {unconfirmed.length > 0 && (
        <Alert kind="error">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p>
              {unconfirmed.length} required answer{unconfirmed.length === 1 ? " is" : "s are"} not confirmed: {unconfirmed.map((u) => u.question).join("; ")}.
              {askCandidate.isSuccess && " Asked in the candidate's chat. Their answers are saved here when they reply."}
            </p>
            <div className="flex shrink-0 flex-wrap items-center gap-2">
              <Button
                variant="secondary"
                loading={askCandidate.isPending}
                disabled={!p.candidate_user_id}
                onClick={() => askCandidate.mutate()}
              >
                <MessageCircle className="h-4 w-4" aria-hidden /> {askCandidate.isSuccess ? "Ask again" : "Ask in chat"}
              </Button>
              {p.candidate_user_id && (
                <Link to={`/internal/candidates/${p.candidate_user_id}?tab=chat`} className="text-sm font-medium underline">Open chat</Link>
              )}
            </div>
          </div>
          {askCandidate.error && <p className="mt-2">{errorMessage(askCandidate.error)}</p>}
        </Alert>
      )}

      <div>
        <AdminTabNav tabs={tabs} value={tab} onChange={setTab} ariaLabel="Package sections" />

        {tab === "summary" && (
          <div className="space-y-4">
            {p.assessment?.decision_support && (
              <Card title="Decision support"><p className="text-sm leading-relaxed text-slate-700">{p.assessment.decision_support}</p></Card>
            )}
            <Card title={`Assessment (${(p.assessment?.items ?? []).length})`}>
              {(p.assessment?.items ?? []).length === 0 ? (
                <p className="text-sm text-slate-500">No assessment is stored for this version.</p>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {(p.assessment?.items ?? []).map((item) => (
                    <li key={item.dimension} className="py-4 first:pt-0 last:pb-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-medium capitalize text-slate-900">{item.dimension.replaceAll("_", " ")}</p>
                        <Badge tone={resultTone(item.result)}>{item.result}</Badge>
                        {item.manual_verification && <Badge tone="amber">Verify manually</Badge>}
                      </div>
                      <dl className="mt-2 grid gap-3 text-sm sm:grid-cols-2">
                        <Fact label="Employer needs">{item.requirement || "None stored"}</Fact>
                        <Fact label="Candidate has">{item.candidate_information || "None stored"}</Fact>
                      </dl>
                      {item.missing_information && <p className="mt-2 text-sm text-amber-700">Missing: {item.missing_information}</p>}
                      {item.explanation && <p className="mt-2 text-sm text-slate-600">{item.explanation}</p>}
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            {missing.length > 0 && (
              <Card title="Missing information">
                <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">{[...new Set(missing)].map((m) => <li key={m}>{m}</li>)}</ul>
              </Card>
            )}
          </div>
        )}

        {tab === "jd" && (
          <JobDescriptionCard
            jd={p.job_description}
            title={`${p.job_title || "Job"}${p.job_company ? ` at ${p.job_company}` : ""}`}
            loading={captureJd.isPending}
            error={captureJd.error ? errorMessage(captureJd.error) : ""}
            onCapture={() => captureJd.mutate()}
          />
        )}

        {tab === "resumes" && (
          <div className="space-y-4">
            <div className="grid gap-4 xl:grid-cols-2">
              <ResumeCard
                title={p.original_resume?.fallback ? "Master resume (the candidate's default)" : "Original resume"}
                subtitle={p.original_resume ? `${p.original_resume.name} (${p.original_resume.filename})` : "The candidate has not uploaded a resume"}
                text={p.original_document?.text || p.original_resume?.preview || "No original resume preview is stored."}
                href={p.original_document?.download_path}
                label="Download original PDF"
              />
              <ResumeCard
                title="Customized resume"
                subtitle={[
                  p.customized_document?.name || p.customized_resume?.customized_text?.split("\n")[0],
                  `Provider ${p.package?.provider || "not prepared"} · Live AI ${p.package?.ai_live ? "yes" : "no"}`,
                ].filter(Boolean).join(" · ")}
                text={p.customized_document?.text || p.customized_resume?.customized_text
                  || "Not prepared yet. It is built from the master resume when the package is prepared."}
                href={p.customized_document?.download_path}
                label={p.customized_document?.name ? `Download ${p.customized_document.name}` : "Download customized PDF"}
              />
            </div>
            <Card title={`All of the candidate's resumes (${(p.candidate_resumes ?? []).length})`}>
              {(p.candidate_resumes ?? []).length === 0 ? (
                <p className="text-sm text-slate-500">The candidate has not uploaded any resume yet.</p>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {(p.candidate_resumes ?? []).map((r) => (
                    <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-2 first:pt-0 last:pb-0">
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium text-slate-900">{r.name}</p>
                        <p className="truncate text-xs text-slate-500">{r.filename} · {formatDateTime(r.created_at)}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        {r.is_default && <Badge tone="green">Master</Badge>}
                        {r.generated && <Badge tone="slate">Generated</Badge>}
                        <a href={r.download_path} className="text-sm font-medium text-brand-700 hover:underline">Download</a>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            {p.customized_resume?.comparison && <Card title="What changed"><p className="text-sm leading-relaxed text-slate-700">{p.customized_resume.comparison}</p></Card>}
          </div>
        )}

        {tab === "answers" && (
          <Card>
            {(p.answers ?? []).length === 0 ? <p className="text-sm text-slate-500">No application questions for this job.</p> : (
              <ul className="divide-y divide-slate-100">
                {(p.answers ?? []).map((a) => (
                  <li key={a.key} className="py-3 first:pt-0 last:pb-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-medium text-slate-900">{a.question}</p>
                      {a.required && <Badge tone="slate">Required</Badge>}
                      <Badge tone={/confirm|verified|prefilled/.test(a.verification_status) && !/un/.test(a.verification_status) ? "green" : "amber"}>
                        {a.verification_status.replaceAll("_", " ") || "unverified"}
                      </Badge>
                    </div>
                    <p className={cx("mt-1 text-sm", a.answer ? "text-slate-700" : "italic text-slate-400")}>{a.answer || "Unanswered"}</p>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}

        {tab === "history" && (
          <div className="space-y-4">
            <Card title="Versions and approvals">
              <ul className="space-y-2 text-sm text-slate-700">
                {(p.versions ?? []).map((v) => (
                  <li key={`v${v.version}`} className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">Version {v.version}</span>
                    <Badge tone={v.current ? "green" : "slate"}>{v.current ? "Current" : "Earlier"}</Badge>
                    <span className="text-slate-500">{v.provider} · live AI {v.ai_live ? "yes" : "no"}</span>
                  </li>
                ))}
                {(p.approvals ?? []).map((a) => (
                  <li key={a.id} className="flex flex-wrap items-center gap-2">
                    <span className="font-medium capitalize">{a.role} approved v{a.version}</span>
                    <Badge tone={a.invalidated ? "red" : a.current ? "green" : "slate"}>{a.invalidated ? "Replaced by a later edit" : a.current ? "Current" : "Withdrawn"}</Badge>
                    <span className="text-slate-500">{formatDateTime(a.created_at)}</span>
                  </li>
                ))}
                {(p.versions ?? []).length + (p.approvals ?? []).length === 0 && <li className="text-slate-500">No versions yet.</li>}
              </ul>
            </Card>
            <Card title="Review log">
              {events.isLoading ? <Spinner /> : (events.data ?? []).length === 0 ? <p className="text-sm text-slate-500">Nothing logged yet.</p> : (
                <ol className="space-y-3 border-l border-slate-200 pl-4">
                  {(events.data ?? []).map((e) => (
                    <li key={e.id} className="relative text-sm">
                      <span className="absolute -left-[1.3rem] top-1.5 h-2 w-2 rounded-full bg-slate-300" aria-hidden />
                      <p className="font-medium capitalize text-slate-900">{e.action.replaceAll("_", " ")}</p>
                      <p className="text-slate-600">
                        {e.from_status.replaceAll("_", " ")} → {e.to_status.replaceAll("_", " ")}
                        {e.detail?.correction ? ` · “${e.detail.correction}”` : ""}
                      </p>
                      <p className="text-xs text-slate-400">{formatDateTime(e.created_at)}</p>
                    </li>
                  ))}
                </ol>
              )}
            </Card>
          </div>
        )}
      </div>

      {stageOf(p) === "simulated" && (
        <Alert kind="info">
          This was a simulated run: no employer was contacted and nothing was submitted. Open the apply portal above, apply by hand, then mark it applied.
        </Alert>
      )}

      {applied && (
        <Card title="Application sent">
          <p className="text-sm text-emerald-800">
            This application has been sent{p.run_status === "submission_pending_confirmation" ? " and is waiting for the employer's confirmation" : ""}. There is nothing left to run.
          </p>
          {p.run_readiness?.run_id && (
            <Link to={`/internal/executions?id=${p.run_readiness.run_id}`} className="mt-2 inline-block text-sm font-medium text-brand-700 hover:underline">Open the run</Link>
          )}
        </Card>
      )}

      {!applied && p.status === "agent_approved" && p.run_readiness && (
        <Card title="Run this application">
          <div className="space-y-3">
            {run.error && <Alert kind="error">{errorMessage(run.error)}</Alert>}
            <p className={cx("text-sm", p.run_readiness.ready ? "text-emerald-800" : "text-slate-700")}>
              {p.run_readiness.ready ? "Ready. " : "Not ready: "}{p.run_readiness.reason}
            </p>
            {manualApplied.error && <Alert kind="error">{errorMessage(manualApplied.error)}</Alert>}
            <div className="flex flex-wrap items-center gap-3">
              {p.run_readiness.manual_only ? (
                <>
                  {p.run_readiness.job_url && (
                    <a href={p.run_readiness.job_url} target="_blank" rel="noreferrer"
                       className="inline-flex items-center gap-2 rounded-lg bg-white px-3 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50">
                      Open job
                    </a>
                  )}
                  <Button loading={manualApplied.isPending} onClick={() => manualApplied.mutate()}>
                    Mark applied manually
                  </Button>
                </>
              ) : (
              <Button loading={run.isPending} disabled={!p.run_readiness.ready} onClick={() => run.mutate()}>
                <Play className="h-4 w-4" aria-hidden /> Run
              </Button>
              )}
              {p.run_readiness.run_id && (
                <Link to={`/internal/executions?id=${p.run_readiness.run_id}`} className="text-sm font-medium text-brand-700 hover:underline">
                  Open the run
                </Link>
              )}
            </div>
            <p className="text-xs text-slate-500">
              {p.run_readiness.live
                ? "The Playwright worker opens the employer apply page, fills the package, and submits. Captcha or login walls pause the run for you."
                : p.run_readiness.manual_only
                  ? "This site cannot be automated. Apply by hand, then mark it applied."
                  : "This destination uses the local mock path: nothing is sent to an employer."}
            </p>
          </div>
        </Card>
      )}

      {p.brief_can_approve && !blocked && (
        <Card title="Candidate approval">
          <div className="space-y-3">
            {useBrief.error && <Alert kind="error">{errorMessage(useBrief.error)}</Alert>}
            <p className="text-sm text-slate-700">
              The candidate sent you their job brief, which is their approval for you to review packages for matching jobs.
              Apply it to this package: it is prepared if needed, answers the candidate already stated are filled in, and it
              moves to your review. Nothing is submitted.
            </p>
            <Button loading={useBrief.isPending} onClick={() => useBrief.mutate()}>
              <Check className="h-4 w-4" aria-hidden /> Approve from the job brief
            </Button>
          </div>
        </Card>
      )}

      <Card title="Your decision">
        {!open ? (
          <p className="text-sm text-slate-600">
            This package is <strong>{p.status.replaceAll("_", " ")}</strong>, so there is nothing to decide right now.
            {p.status === "ready_for_candidate_review" || p.status === "candidate_changes_requested"
              ? " It comes back to you once the candidate approves it." : ""}
          </p>
        ) : (
          <div className="space-y-4">
            {decide.error && <Alert kind="error">{errorMessage(decide.error)}</Alert>}
            <TextArea label="Note for the candidate" value={correction} onChange={setCorrection} maxLength={500}
                      hint="Shown to the candidate. Required when you request corrections." />
            <TextArea label="Internal note" value={internalNote} onChange={setInternalNote} maxLength={500} rows={3}
                      hint="Private to staff. The candidate never sees this." />
            <div className="flex flex-wrap gap-2">
              <Button disabled={blocked} title={blocked ? "This job is blocked, so it cannot be approved" : undefined}
                      onClick={() => setPending("approve")}><Check className="h-4 w-4" aria-hidden /> Approve this version</Button>
              <Button variant="secondary" disabled={!correction.trim()} title={correction.trim() ? undefined : "Write a note for the candidate first"}
                      onClick={() => setPending("changes")}>
                <MessageSquareWarning className="h-4 w-4" aria-hidden /> Request corrections
              </Button>
              <Button variant="secondary" onClick={() => setPending("hold")}><Pause className="h-4 w-4" aria-hidden /> Hold</Button>
              <Button variant="danger" onClick={() => setPending("reject")}><XCircle className="h-4 w-4" aria-hidden /> Reject</Button>
            </div>
          </div>
        )}
      </Card>

      {pending && (
        <ConfirmDialog
          open
          title={DECISION_COPY[pending].title}
          message={DECISION_COPY[pending].message}
          confirmLabel={DECISION_COPY[pending].confirm}
          danger={DECISION_COPY[pending].danger}
          loading={decide.isPending}
          onConfirm={() => decide.mutate(pending)}
          onClose={() => setPending(null)}
        />
      )}
    </div>
  );
}

function ApprovalBadge({ value }: { value: string }) {
  const tone = value === "approved" ? "green" : value === "invalidated" ? "red" : value === "agent_review_pending" ? "amber" : "slate";
  const label = value === "none" || !value ? "Not yet" : value === "agent_review_pending" ? "Waiting for you" : value.replaceAll("_", " ");
  return <Badge tone={tone}>{label}</Badge>;
}

type ResumePreviewSection = { title: string; lines: string[] };

function parseResumePreview(text: string): { name: string; contact: string; target: string; sections: ResumePreviewSection[] } {
  const SECTION = /^(objective|summary|profile|professional summary|about(?: me)?|skills|technical skills|core competencies|technologies|tools|experience|work experience|employment(?: history)?|professional experience|work history|education|academic|projects|personal projects|certifications?|achievements|accomplishments|awards|languages|interests|hobbies|declaration|references)\s*:?$/i;
  const lines = text.replace(/\r\n/g, "\n").split("\n").map((l) => l.trim()).filter(Boolean);
  let name = "";
  let contact = "";
  let target = "";
  const rest: string[] = [];
  for (const line of lines) {
    if (/ updated for /i.test(line) || /^target role:/i.test(line)) {
      if (/^target role:/i.test(line)) target = line.replace(/^target role:\s*/i, "");
      continue;
    }
    rest.push(line);
  }
  if (rest.length) {
    name = rest.shift() || "";
    const contactParts: string[] = [];
    while (rest[0] && !SECTION.test(rest[0]) && (/@|email|phone|contact|\+\d/i.test(rest[0]) || contactParts.length === 0 && rest[0].length < 90)) {
      contactParts.push(rest.shift() || "");
      if (contactParts.length >= 2) break;
    }
    contact = contactParts.join(" · ");
  }
  const sections: ResumePreviewSection[] = [];
  let current = "Profile";
  let body: string[] = [];
  const push = () => {
    if (body.length) sections.push({ title: current, lines: body });
    body = [];
  };
  for (const line of rest) {
    if (SECTION.test(line)) {
      push();
      current = line.replace(/:$/, "").replace(/\b\w/g, (c) => c.toUpperCase());
      continue;
    }
    body.push(line);
  }
  push();
  return { name, contact, target, sections: sections.length ? sections : [{ title: "Resume", lines: rest }] };
}

function ResumeCard({ title, subtitle, text, href, label }: { title: string; subtitle: string; text: string; href?: string; label: string }) {
  const preview = parseResumePreview(text || "");
  const formatted = Boolean(preview.name && preview.sections.some((s) => s.lines.length > 0));
  return (
    <Card title={title}>
      <p className="mb-3 text-xs text-slate-500">{subtitle}</p>
      {formatted ? (
        <div className="max-h-96 overflow-auto rounded-lg bg-white p-5 text-slate-800 shadow-inner ring-1 ring-slate-200/80">
          <div className="text-center">
            <h3 className="text-lg font-semibold tracking-wide text-slate-900">{preview.name}</h3>
            {preview.contact && <p className="mt-1 text-xs text-slate-600">{preview.contact}</p>}
            {preview.target && <p className="mt-1 text-xs italic text-slate-500">{preview.target}</p>}
          </div>
          <div className="mt-3 border-t-2 border-slate-900" />
          {preview.sections.map((section) => (
            <section key={section.title} className="mt-4">
              <h4 className="border-b border-slate-300 pb-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-900">
                {section.title}
              </h4>
              <div className="mt-2 space-y-1.5 text-sm leading-relaxed text-slate-700">
                {section.lines.map((line, i) => (
                  <p key={`${section.title}-${i}`}>{line}</p>
                ))}
              </div>
            </section>
          ))}
        </div>
      ) : (
        <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-sm leading-relaxed text-slate-800 ring-1 ring-slate-200/80">{text}</pre>
      )}
      {href && (
        <a href={href} className="mt-3 inline-flex items-center gap-1.5 text-sm font-medium text-brand-700 hover:underline">
          <Download className="h-4 w-4" aria-hidden /> {label}
        </a>
      )}
    </Card>
  );
}
