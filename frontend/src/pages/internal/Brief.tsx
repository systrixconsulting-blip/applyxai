import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Check, ExternalLink, MessageCircle, Pause, Play, Search, ShieldCheck, X } from "lucide-react";
import { ApplyInstructionsGuide } from "../../components/ApplyInstructionsGuide";
import { Alert, Badge, Button, Card, Spinner } from "../../components/ui";
import { TextArea } from "../../components/form";
import { Modal } from "../../components/Modal";
import { formatDateTime } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { staff } from "../../services/endpoints";
import type { JobBoardSearchLink, JobBrief, JobSearchRun, JobSourceApplyInstructions, StaffJobJourney } from "../../types";

const STATUS: Record<JobBrief["status"], { label: string; tone: "slate" | "blue" | "amber" | "green" }> = {
  draft: { label: "Candidate is still drafting", tone: "slate" },
  submitted: { label: "Waiting for your review", tone: "blue" },
  clarification: { label: "Waiting for the candidate", tone: "amber" },
  verified: { label: "Verified", tone: "green" },
};

function Row({ label, values }: { label: string; values: (string | number)[] | string | number | null }) {
  const list = Array.isArray(values) ? values : values === null || values === "" ? [] : [values];
  return (
    <div className="grid gap-1 py-2 sm:grid-cols-[12rem_1fr]">
      <dt className="text-sm text-slate-500">{label}</dt>
      <dd className="text-sm text-slate-900">
        {list.length ? list.join(", ") : <span className="text-slate-400">Not set</span>}
      </dd>
    </div>
  );
}

function Check1({ done, children }: { done: boolean; children: string }) {
  return (
    <li className="flex items-start gap-2 text-sm">
      {done ? <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" aria-hidden /> : <X className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden />}
      <span className={done ? "text-slate-700" : "text-amber-800"}>{children}</span>
    </li>
  );
}

function RunSummary({ run }: { run: JobSearchRun }) {
  return (
    <li className="rounded-lg bg-slate-50 p-3 ring-1 ring-inset ring-slate-200">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <span className="flex items-center gap-2 font-medium text-slate-900">
          {formatDateTime(run.created_at)}
          {run.status === "running" && <Badge tone="blue">Searching sources…</Badge>}
          {run.status === "failed" && <Badge tone="red">Failed</Badge>}
        </span>
        <span className="text-slate-600">
          {run.jobs_found ? `${run.jobs_found} jobs searched · ${run.companies_found ?? 0} companies · ` : ""}
          {run.scanned} scanned · {run.matched} matched · {run.applied} applied · {run.prepared} prepared
        </span>
      </div>
      {run.notes.map((note) => <p key={note} className="mt-1 text-xs text-slate-600">{note}</p>)}
      {run.results.length > 0 && (
        <ul className="mt-2 divide-y divide-slate-200 text-sm">
          {run.results.map((item) => (
            <li key={`${item.job_id}-${item.outcome}`} className="flex flex-wrap items-center justify-between gap-2 py-1.5">
              <span className="min-w-0 truncate">{item.title} <span className="text-slate-500">· {item.company}</span></span>
              <span className="flex items-center gap-2">
                <span className="tabular-nums text-slate-600">{item.score}</span>
                <Badge tone={item.outcome === "applied" || item.outcome === "prepared" ? "green" : item.outcome === "needs_input" || item.outcome === "needs_approval" || item.outcome === "failed" ? "amber" : item.outcome === "blocked" ? "red" : "slate"}>
                  {item.outcome.replace(/_/g, " ")}
                </Badge>
                {item.preparation_id && (
                  <Link to={`/internal/preparations?id=${item.preparation_id}`} className="text-xs font-medium text-brand-700 hover:underline">
                    Package
                  </Link>
                )}
              </span>
              {item.reason && <span className="basis-full text-xs text-slate-500">{item.reason}</span>}
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

export function AgentBriefPanel({ candidateId, onChat }: { candidateId: string; onChat: () => void }) {
  const qc = useQueryClient();
  const key = ["staff", "candidate", candidateId, "brief"];
  const query = useQuery({
    queryKey: key,
    queryFn: () => staff.brief(candidateId),
    refetchInterval: (q) => (q.state.data?.runs?.some((r) => r.status === "running") ? 3000 : false),
  });
  const [note, setNote] = useState("");
  const [showAllBoards, setShowAllBoards] = useState(false);
  const [boardGuide, setBoardGuide] = useState<{ name: string; tip: JobSourceApplyInstructions } | null>(null);
  const apply = (data: StaffJobJourney) => qc.setQueryData(key, data);
  const review = useMutation({
    mutationFn: (decision: "verify" | "clarify" | "pause" | "resume") =>
      staff.reviewBrief(candidateId, { decision, note: note.trim() || undefined, expected_version: query.data?.brief?.version }),
    onSuccess: (data) => {
      apply(data);
      setNote("");
      qc.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "chat"] });
    },
  });
  const search = useMutation({
    mutationFn: () => staff.runSearch(candidateId),
    onSuccess: () => qc.invalidateQueries({ queryKey: key }),
  });
  const approveRun = useMutation({
    mutationFn: () => staff.approveAndRun(candidateId),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: key });
      void qc.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "jobs"] });
    },
  });

  if (query.isLoading) return <Spinner />;
  if (query.isError || !query.data) return <Alert kind="error">{errorMessage(query.error)}</Alert>;
  const data = query.data;
  const brief = data.brief;
  const status = brief ? STATUS[brief.status] : STATUS.draft;
  const error = review.error ?? search.error ?? approveRun.error;
  const isRunning = Boolean(data.runs?.some((r) => r.status === "running"));

  return (
    <div className="space-y-6">
      {error && <Alert kind="error">{errorMessage(error)}</Alert>}

      <Card
        title="Cross-check"
        actions={brief ? <Badge tone={status.tone}>{status.label}</Badge> : <Badge>No brief yet</Badge>}
      >
        <ul className="space-y-2" aria-label="Cross-check list">
          <Check1 done={data.profile.done}>
            {`Master profile ${data.profile.percent}% (needs ${data.profile.required}%)`}
          </Check1>
          <Check1 done={data.questions.complete && Boolean(brief?.questions_confirmed)}>
            {`Custom questions: ${data.questions.answered} of ${data.questions.total} answered, ${data.questions.pending_count} waiting${brief?.questions_confirmed ? ", confirmed by candidate" : ", not confirmed yet"}`}
          </Check1>
          <Check1 done={Boolean(brief && brief.missing.length === 0)}>
            {brief && brief.missing.length > 0 ? `Brief is missing: ${brief.missing.join("; ")}` : "Brief has the required details"}
          </Check1>
        </ul>
        {data.profile.missing.length > 0 && (
          <p className="mt-3 text-xs text-slate-500">Profile gaps: {data.profile.missing.map((m) => m.label).join(", ")}.</p>
        )}
      </Card>

      {brief && (
        <Card title={`Job brief (version ${brief.version})`}>
          <dl className="divide-y divide-slate-100">
            <Row label="Target titles" values={brief.role_titles} />
            <Row label="Must-have skills" values={brief.must_have_skills} />
            <Row label="Nice-to-have skills" values={brief.nice_to_have_skills} />
            <Row label="Locations" values={brief.locations} />
            <Row label="Work setting" values={brief.work_settings} />
            <Row label="Job type" values={brief.job_types} />
            <Row label="Experience" values={brief.experience_min != null || brief.experience_max != null ? `${brief.experience_min ?? 0} to ${brief.experience_max ?? "any"} years` : ""} />
            <Row label="Salary" values={brief.salary_min != null || brief.salary_max != null ? `${brief.salary_currency} ${brief.salary_min ?? 0} to ${brief.salary_max ?? "any"}` : ""} />
            <Row label="Notice period" values={brief.notice_period_days != null ? `${brief.notice_period_days} days` : ""} />
            <Row label="Only these companies" values={brief.companies_include} />
            <Row label="Never these companies" values={brief.companies_exclude} />
            <Row label="Sources" values={brief.sources} />
            <Row label="In their words" values={brief.description} />
          </dl>
          <p className="mt-3 flex items-center gap-2 text-sm text-slate-600">
            <ShieldCheck className="h-4 w-4" aria-hidden />
            {brief.auto_apply_enabled
              ? `Standing consent given: minimum score ${brief.min_score}.`
              : "No standing consent. Searches only score jobs; nothing is prepared or submitted."}
          </p>
        </Card>
      )}

      {data.can_review && (
        <Card title="Your review">
          <div className="space-y-3">
            <TextArea
              label="Note"
              value={note}
              onChange={setNote}
              maxLength={1000}
              hint="Required to ask for clarification. The candidate sees it in chat."
            />
            <div className="flex flex-wrap gap-2">
              <Button loading={approveRun.isPending} disabled={review.isPending || approveRun.isPending} onClick={() => approveRun.mutate()}>
                <Play className="h-4 w-4" aria-hidden /> Approve &amp; Run
              </Button>
              <Button variant="secondary" loading={review.isPending && review.variables === "verify"} disabled={review.isPending || approveRun.isPending} onClick={() => review.mutate("verify")}>
                <Check className="h-4 w-4" aria-hidden /> Verify brief
              </Button>
              <Button
                variant="secondary"
                disabled={review.isPending || !note.trim()}
                loading={review.isPending && review.variables === "clarify"}
                onClick={() => review.mutate("clarify")}
              >
                <MessageCircle className="h-4 w-4" aria-hidden /> Ask for clarification
              </Button>
              <Button variant="ghost" onClick={onChat}>Open chat</Button>
            </div>
          </div>
        </Card>
      )}

      {brief?.status === "verified" && (
        <Card title="Job search">
          <div className="space-y-3">
            <p className="text-sm text-slate-600">
              {brief.auto_apply_active
                ? "Automatic applying is on. Every match at or above the minimum score is prepared, approved and queued."
                : brief.agent_paused
                  ? "Automatic applying is paused. A search will only score jobs."
                  : "Without standing consent a search only scores jobs and saves the matches."}
            </p>
            <div className="flex flex-wrap gap-2">
              <Button loading={approveRun.isPending || isRunning} disabled={approveRun.isPending || isRunning} onClick={() => approveRun.mutate()}>
                <Play className="h-4 w-4" aria-hidden /> {isRunning ? "Searching sources…" : "Run across all admin sources"}
              </Button>
              <Button variant="secondary" loading={search.isPending} onClick={() => search.mutate()}>
                <Search className="h-4 w-4" aria-hidden /> Run job search
              </Button>
              {brief.auto_apply_enabled && !brief.agent_paused && (
                <Button variant="secondary" loading={review.isPending && review.variables === "pause"} onClick={() => review.mutate("pause")}>
                  <Pause className="h-4 w-4" aria-hidden /> Pause applying
                </Button>
              )}
              {brief.agent_paused && (
                <Button variant="secondary" loading={review.isPending && review.variables === "resume"} onClick={() => review.mutate("resume")}>
                  <Play className="h-4 w-4" aria-hidden /> Resume applying
                </Button>
              )}
            </div>
            {(data.search_links?.length ?? 0) > 0 && (() => {
              const all = data.search_links ?? [];
              const selected = all.filter((l) => l.selected);
              const visible = showAllBoards || selected.length === 0 ? all : selected;
              const sample = visible[0];
              return (
                <div className="border-t border-slate-100 pt-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs font-medium text-slate-700">
                      Search job boards directly
                      {sample?.query ? ` for "${sample.query}"` : ""}
                      {sample?.location ? ` in ${sample.location}` : ""}
                    </p>
                    {selected.length > 0 && selected.length < all.length && (
                      <button
                        type="button"
                        className="text-xs font-medium text-brand-700 hover:underline"
                        onClick={() => setShowAllBoards((v) => !v)}
                      >
                        {showAllBoards ? `Show selected (${selected.length})` : `Show all ${all.length} boards`}
                      </button>
                    )}
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {visible.map((board: JobBoardSearchLink) => (
                      <span key={board.key} className="inline-flex items-center gap-0.5">
                        <a
                          href={board.url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-l-lg bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 ring-1 ring-inset ring-slate-200 hover:bg-brand-50 hover:text-brand-700 hover:ring-brand-200"
                        >
                          {board.name}
                          <ExternalLink className="h-3 w-3" aria-hidden />
                        </a>
                        {board.apply_instructions?.summary ? (
                          <button
                            type="button"
                            title={`Instructions for ${board.name}`}
                            aria-label={`Instructions for ${board.name}`}
                            onClick={() => setBoardGuide({ name: board.name, tip: board.apply_instructions! })}
                            className="inline-flex items-center rounded-r-lg bg-slate-50 px-1.5 py-1 text-slate-500 ring-1 ring-inset ring-slate-200 hover:bg-brand-50 hover:text-brand-700"
                          >
                            <BookOpen className="h-3 w-3" aria-hidden />
                          </button>
                        ) : null}
                      </span>
                    ))}
                  </div>
                </div>
              );
            })()}
          </div>
        </Card>
      )}

      {data.runs.length > 0 && (
        <Card title="Search history">
          <ul className="space-y-2">{data.runs.map((run) => <RunSummary key={run.id} run={run} />)}</ul>
        </Card>
      )}

      <Modal open={Boolean(boardGuide)} onClose={() => setBoardGuide(null)} title={`Apply guide · ${boardGuide?.name || ""}`} size="xl">
        {boardGuide?.tip ? <ApplyInstructionsGuide tip={boardGuide.tip} /> : null}
      </Modal>
    </div>
  );
}
