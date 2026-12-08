import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Ban, CheckCircle2, Eye, Hand, Play, RefreshCw, Search } from "lucide-react";
import { TextInput } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner, StatCard, UserAvatar, cx } from "../../components/ui";
import { formatDateTime, formatRelative } from "../../lib/format";
import { useMediaQuery } from "../../lib/useMediaQuery";
import { errorMessage } from "../../services/api";
import { executions, staff, type ExecutionRequest } from "../../services/endpoints";
import { FilterChipBrand, Table } from "../admin/shared";
import {
  ExecutionBadge, Fact, candidateSubline, isActiveExecution, isCancellable, matchesQuery, needsPerson, personName, staffKeys, useAssignedCandidates, useExecutionQueue,
} from "./shared";

type Filter = "active" | "person" | "finished" | "all";

const FILTERS: { id: Filter; label: string }[] = [
  { id: "active", label: "Active" },
  { id: "person", label: "Needs a person" },
  { id: "finished", label: "Finished" },
  { id: "all", label: "All" },
];

const PROBLEM = new Set(["submission_failed", "worker_lost", "blocked", "outcome_uncertain"]);

function inFilter(item: ExecutionRequest, filter: Filter): boolean {
  if (filter === "all") return true;
  if (filter === "person") return needsPerson(item);
  if (filter === "active") return isActiveExecution(item);
  return !isActiveExecution(item);
}

type Action = { kind: "cancel" | "resolve"; item: ExecutionRequest };

export function InternalExecutionsPage() {
  const client = useQueryClient();
  const toast = useToast();
  const queue = useExecutionQueue(true);
  const candidates = useAssignedCandidates();
  const compact = useMediaQuery("(max-width: 767px)");
  const [params, setParams] = useSearchParams();
  const openId = params.get("id") ?? "";
  const [filter, setFilter] = useState<Filter>("active");
  const [q, setQ] = useState("");
  const [action, setAction] = useState<Action | null>(null);

  const refresh = () => {
    void client.invalidateQueries({ queryKey: staffKeys.executions });
    void client.invalidateQueries({ queryKey: staffKeys.candidates });
  };
  const runJobSearch = useMutation({
    mutationFn: (candidateId: string) => staff.approveAndRun(candidateId),
    onSuccess: (run, candidateId) => {
      void client.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "brief"] });
      void client.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "jobs"] });
      toast.success(
        run.status === "running"
          ? `Started searching ${run.sources.length} job source(s). Open the candidate's Job brief tab to watch live progress.`
          : `Search finished: ${run.jobs_found || run.scanned} jobs searched, ${run.matched} matched, ${run.prepared} prepared.`,
      );
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const cancel = useMutation({
    mutationFn: (id: string) => executions.staffCancel(id),
    onSuccess: () => { toast.success("Run cancelled."); setAction(null); void refresh(); },
    onError: (e) => { setAction(null); toast.error(errorMessage(e)); },
  });
  const resolve = useMutation({
    mutationFn: (id: string) => executions.staffResolve(id),
    onSuccess: () => { toast.success("Marked as done. The run is resuming."); setAction(null); void refresh(); },
    onError: (e) => { setAction(null); toast.error(errorMessage(e)); },
  });

  if (queue.isLoading) return <Spinner />;
  if (queue.error) return <Alert kind="error">{errorMessage(queue.error)}</Alert>;

  const all = queue.data ?? [];
  const counts = {
    active: all.filter(isActiveExecution).length,
    person: all.filter(needsPerson).length,
    submitted: all.filter((e) => e.status === "submitted").length,
    problems: all.filter((e) => PROBLEM.has(e.status)).length,
  };
  const people = candidates.data ?? [];
  const filterCounts: Record<Filter, number> = {
    active: counts.active,
    person: counts.person,
    finished: all.filter((e) => !isActiveExecution(e)).length,
    all: all.length,
  };
  // One list: every assigned candidate, each with their own runs underneath.
  type Group = { key: string; id: string; name: string; email: string; sub: string; total: number; active: number; waiting: number; runs: ExecutionRequest[]; known: boolean };
  const byCandidate = new Map<string, ExecutionRequest[]>();
  for (const e of all) byCandidate.set(e.candidate_user_id ?? "", [...(byCandidate.get(e.candidate_user_id ?? "") ?? []), e]);
  const roster: Group[] = people.map((c) => {
    const mine = byCandidate.get(c.id) ?? [];
    return {
      key: c.id, id: c.id, name: personName(c), email: c.email, sub: candidateSubline(c), known: true,
      total: mine.length, active: mine.filter(isActiveExecution).length, waiting: mine.filter(needsPerson).length, runs: mine,
    };
  });
  for (const [id, mine] of byCandidate) {
    if (!id || people.some((c) => c.id === id)) continue;
    roster.push({
      key: id, id, name: personName(mine[0]!), email: mine[0]!.candidate_email ?? "", sub: "", known: false,
      total: mine.length, active: mine.filter(isActiveExecution).length, waiting: mine.filter(needsPerson).length, runs: mine,
    });
  }
  const searching = q.trim() !== "";
  const groups = roster
    .map((g) => {
      const candidateHit = matchesQuery([g.name, g.email, g.sub], q);
      const runs = g.runs.filter((e) => inFilter(e, filter) && (candidateHit || matchesQuery([e.job_title, e.employer_name], q)));
      return { ...g, runs, candidateHit };
    })
    // Without a search every candidate stays listed (even with no runs); with one, only matches remain.
    .filter((g) => (searching ? g.candidateHit || g.runs.length > 0 : true))
    // Needing a person first, then busiest, then by name.
    .sort((a, b) => b.waiting - a.waiting || b.active - a.active || a.name.localeCompare(b.name));
  const shownRuns = groups.reduce((n, g) => n + g.runs.length, 0);
  const candidateHeader = (g: (typeof groups)[number]) => (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex min-w-0 items-center gap-3">
        <UserAvatar name={g.name} email={g.email} />
        <div className="min-w-0">
          {g.known ? (
            <Link to={`/internal/candidates/${g.id}?tab=brief`} className="block truncate font-medium text-slate-900 hover:text-brand-700 hover:underline">{g.name}</Link>
          ) : <p className="truncate font-medium text-slate-900">{g.name}</p>}
          <p className="truncate text-xs text-slate-500">{g.email}{g.sub ? ` · ${g.sub}` : ""}</p>
        </div>
        <span className="hidden shrink-0 items-center gap-1.5 sm:flex">
          {g.waiting > 0 && <Badge tone="amber">{g.waiting} needs you</Badge>}
          <Badge tone={g.active > 0 ? "blue" : "slate"}>{g.active} active</Badge>
        </span>
      </div>
      {g.known && (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            loading={runJobSearch.isPending && runJobSearch.variables === g.id}
            disabled={runJobSearch.isPending}
            onClick={() => runJobSearch.mutate(g.id)}
          >
            <Play className="h-3.5 w-3.5" aria-hidden /> Approve &amp; Run
          </Button>
          <Link
            to={`/internal/candidates/${g.id}?tab=brief`}
            className="inline-flex items-center rounded-lg bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
          >
            View brief &amp; results
          </Link>
        </div>
      )}
    </div>
  );
  const opened = all.find((e) => e.id === openId) ?? null;
  const close = () => setParams({}, { replace: true });

  const rowActions = (e: ExecutionRequest) => (
    <div className="flex items-center justify-end gap-1">
      {needsPerson(e) && (
        <Button size="sm" onClick={() => setAction({ kind: "resolve", item: e })}><CheckCircle2 className="h-4 w-4" aria-hidden /> Mark done</Button>
      )}
      {isCancellable(e) && (
        <Button size="sm" variant="secondary" onClick={() => setAction({ kind: "cancel", item: e })}><Ban className="h-4 w-4" aria-hidden /> Cancel</Button>
      )}
      <button
        type="button" aria-label="Details" title="Details"
        onClick={() => setParams({ id: e.id }, { replace: true })}
        className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
      >
        <Eye className="h-4 w-4" aria-hidden />
      </button>
    </div>
  );

  return (
    <>
      <PageHeader
        title="Runs"
        description="Submissions your assigned candidates have authorized. Answers and credentials are never shown here."
        actions={
          <Button variant="secondary" size="sm" loading={queue.isFetching} onClick={() => void refresh()}>
            <RefreshCw className="h-4 w-4" aria-hidden /> Refresh
          </Button>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard icon={<Play className="h-4 w-4" aria-hidden />} label="Active" value={counts.active} sub="Queued or running" />
        <StatCard icon={<Hand className="h-4 w-4" aria-hidden />} label="Need a person" value={counts.person}
                  sub={counts.person ? "Paused until you step in" : "None paused"} className={counts.person ? "ring-amber-300" : undefined} />
        <StatCard icon={<CheckCircle2 className="h-4 w-4" aria-hidden />} label="Submitted" value={counts.submitted} sub="Confirmed or simulated" />
        <StatCard icon={<Ban className="h-4 w-4" aria-hidden />} label="Problems" value={counts.problems} sub="Failed, blocked, or uncertain" />
      </div>

      {counts.person > 0 && (
        <div className="mb-6">
          <Alert kind="info">
            {counts.person} run{counts.person === 1 ? " is" : "s are"} paused and waiting for a person. Finish the step in the browser, then choose Mark done.
          </Alert>
        </div>
      )}

      <Card className={cx(queue.isFetching && "opacity-90 transition-opacity")}>
        <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
          <div className="relative w-full max-w-md">
            <TextInput label="Search" value={q} onChange={setQ} placeholder="Candidate, job, or company" maxLength={200} className="pl-9" />
            <Search className="pointer-events-none absolute bottom-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden />
          </div>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Filter runs by status">
            {FILTERS.map((f) => (
              <FilterChipBrand key={f.id} active={filter === f.id} onClick={() => setFilter(f.id)}>
                {f.label}<span className="ml-1.5 tabular-nums text-xs opacity-70">{filterCounts[f.id]}</span>
              </FilterChipBrand>
            ))}
          </div>
        </div>
        <p className="mt-3 text-sm text-slate-500">
          {groups.length} candidate{groups.length === 1 ? "" : "s"} · {shownRuns} run{shownRuns === 1 ? "" : "s"} shown
        </p>

        <div className="mt-4">
          {groups.length === 0 ? (
            <EmptyState icon={<Search className="h-10 w-10" aria-hidden />} title={people.length === 0 && all.length === 0 ? "No candidates yet" : "Nothing here"}>
              {people.length === 0 && all.length === 0 ? "Candidates assigned to you, and their runs, appear here." : "Try another filter or clear the search."}
            </EmptyState>
          ) : compact ? (
            <ul className="space-y-4">
              {groups.map((g) => (
                <li key={g.key} className="rounded-xl bg-white ring-1 ring-slate-200">
                  <div className="p-4">{candidateHeader(g)}</div>
                  {g.runs.length === 0 ? (
                    <p className="border-t border-slate-100 px-4 py-3 text-sm text-slate-500">{g.total === 0 ? "No runs yet." : "No runs match these filters."}</p>
                  ) : (
                    <ul className="divide-y divide-slate-100 border-t border-slate-100">
                      {g.runs.map((e) => (
                        <li key={e.id} className="p-4">
                          <div className="flex items-start justify-between gap-3">
                            <div className="min-w-0">
                              <p className="truncate font-medium text-slate-900">{e.job_title}</p>
                              <p className="truncate text-sm text-slate-600">{e.employer_name}</p>
                            </div>
                            <ExecutionBadge status={e.status} />
                          </div>
                          {e.updated_at && <p className="mt-2 text-xs text-slate-400">Updated {formatRelative(e.updated_at)}</p>}
                          <div className="mt-3">{rowActions(e)}</div>
                        </li>
                      ))}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          ) : (
            <Table
              head={["Candidate", "Job search", "Job", "Status", "Updated", { label: "Run actions", align: "right" }]}
              dim={queue.isFetching}
            >
              {groups.flatMap((g) => {
                const span = Math.max(1, g.runs.length);
                const edge = (first: boolean) => (first ? "border-t border-slate-200" : "border-t border-slate-100");
                const lead = [
                  <td key={`${g.key}-who`} rowSpan={span} className="min-w-[14rem] border-t border-slate-200 px-5 py-3.5 align-top">
                    <div className="flex min-w-0 items-start gap-3">
                      <UserAvatar name={g.name} email={g.email} />
                      <div className="min-w-0">
                        {g.known ? (
                          <Link to={`/internal/candidates/${g.id}?tab=brief`} className="block truncate font-medium text-slate-900 hover:text-brand-700 hover:underline">{g.name}</Link>
                        ) : <p className="truncate font-medium text-slate-900">{g.name}</p>}
                        <p className="truncate text-xs text-slate-500">{g.email}</p>
                        {g.sub && <p className="truncate text-xs text-slate-500">{g.sub}</p>}
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {g.waiting > 0 && <Badge tone="amber">{g.waiting} needs you</Badge>}
                          <Badge tone={g.active > 0 ? "blue" : "slate"}>{g.active} active</Badge>
                        </div>
                      </div>
                    </div>
                  </td>,
                  <td key={`${g.key}-search`} rowSpan={span} className="whitespace-nowrap border-t border-slate-200 px-5 py-3.5 align-top">
                    {g.known ? (
                      <div className="flex flex-col items-start gap-2">
                        <Button
                          size="sm"
                          loading={runJobSearch.isPending && runJobSearch.variables === g.id}
                          disabled={runJobSearch.isPending}
                          onClick={() => runJobSearch.mutate(g.id)}
                        >
                          <Play className="h-3.5 w-3.5" aria-hidden /> Approve &amp; Run
                        </Button>
                        <Link to={`/internal/candidates/${g.id}?tab=brief`} className="text-xs font-medium text-brand-700 hover:underline">
                          View brief &amp; results
                        </Link>
                      </div>
                    ) : <span className="text-slate-400">—</span>}
                  </td>,
                ];
                if (g.runs.length === 0) {
                  return [(
                    <tr key={g.key} className="!border-t-0">
                      {lead}
                      <td colSpan={4} className="border-t border-slate-200 px-5 py-3.5 align-middle text-sm text-slate-500">
                        {g.total === 0 ? "No runs yet. Approve & Run starts their job search." : "No runs match these filters."}
                      </td>
                    </tr>
                  )];
                }
                return g.runs.map((e, i) => (
                  <tr key={e.id} className="!border-t-0 transition-colors hover:bg-slate-50/80">
                    {i === 0 && lead}
                    <td className={cx("px-5 py-3.5 align-middle", edge(i === 0))}>
                      <p className="font-medium text-slate-900">{e.job_title}</p>
                      <p className="text-sm text-slate-500">{e.employer_name}</p>
                    </td>
                    <td className={cx("px-5 py-3.5 align-middle", edge(i === 0))}>
                      <div className="flex flex-col items-start gap-1">
                        <ExecutionBadge status={e.status} />
                        {e.simulated_confirmation && <span className="text-xs text-slate-500">Simulated</span>}
                        {e.outcome_uncertain && <span className="text-xs text-amber-700">Never retried automatically</span>}
                      </div>
                    </td>
                    <td className={cx("whitespace-nowrap px-5 py-3.5 align-middle text-slate-600", edge(i === 0))}>
                      {e.updated_at ? formatRelative(e.updated_at) : "—"}
                    </td>
                    <td className={cx("whitespace-nowrap px-5 py-3.5 align-middle", edge(i === 0))}>{rowActions(e)}</td>
                  </tr>
                ));
              })}
            </Table>
          )}
        </div>
      </Card>

      {opened && (
        <Modal open onClose={close} title={`${opened.job_title} · ${opened.employer_name}`} size="lg" footer={<Button variant="secondary" onClick={close}>Close</Button>}>
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <ExecutionBadge status={opened.status} />
              {opened.simulated_confirmation ? (
                <Badge tone="slate">Simulated confirmation</Badge>
              ) : opened.submitted && opened.confirmation_ref ? (
                <Badge tone="green">Submitted</Badge>
              ) : null}
              {opened.cancel_requested && <Badge tone="amber">Cancel requested</Badge>}
            </div>
            <dl className="grid gap-4 sm:grid-cols-2">
              <Fact label="Candidate">
                {opened.candidate_user_id
                  ? <Link to={`/internal/candidates/${opened.candidate_user_id}`} className="text-brand-700 hover:underline">{personName(opened)}</Link>
                  : personName(opened)}
              </Fact>
              <Fact label="Package version">v{opened.version}</Fact>
              <Fact label="Started">{formatDateTime(opened.created_at)}</Fact>
              <Fact label="Last update">{formatDateTime(opened.updated_at)}</Fact>
              {!opened.simulated_confirmation && opened.confirmation_ref && (
                <Fact label="Confirmation">{opened.confirmation_ref}</Fact>
              )}
              {opened.status === "human_intervention_required" && (() => {
                const last = [...opened.events].reverse().find((ev) => ev.to_status === "human_intervention_required");
                return last?.reason ? <Fact label="Waiting on">{last.reason}</Fact> : null;
              })()}
            </dl>
            <div>
              <p className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">Progress</p>
              {opened.events.length === 0 ? <p className="text-sm text-slate-500">No steps recorded yet.</p> : (
                <ol className="space-y-3 border-l border-slate-200 pl-4">
                  {opened.events.map((ev, i) => (
                    <li key={`${ev.to_status}-${i}`} className="relative text-sm">
                      <span className="absolute -left-[1.3rem] top-1.5 h-2 w-2 rounded-full bg-slate-300" aria-hidden />
                      <p className="font-medium text-slate-900">
                        {ev.from_status ? `${ev.from_status.replaceAll("_", " ")} → ` : ""}{ev.to_status.replaceAll("_", " ")}
                      </p>
                      <p className="text-slate-500">{ev.reason || "—"} · {(ev.actor_type || "system").replaceAll("_", " ")}</p>
                    </li>
                  ))}
                </ol>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              {needsPerson(opened) && <Button onClick={() => setAction({ kind: "resolve", item: opened })}><CheckCircle2 className="h-4 w-4" aria-hidden /> Mark done</Button>}
              {isCancellable(opened) && <Button variant="secondary" onClick={() => setAction({ kind: "cancel", item: opened })}><Ban className="h-4 w-4" aria-hidden /> Cancel run</Button>}
            </div>
          </div>
        </Modal>
      )}

      {action?.kind === "cancel" && (
        <ConfirmDialog
          open danger loading={cancel.isPending}
          title="Cancel this run?"
          message={`${action.item.job_title} at ${action.item.employer_name} will stop. If it already reached the employer it cannot be taken back.`}
          confirmLabel="Cancel run"
          onConfirm={() => cancel.mutate(action.item.id)}
          onClose={() => setAction(null)}
        />
      )}
      {action?.kind === "resolve" && (
        <ConfirmDialog
          open loading={resolve.isPending}
          title="Mark this step as done?"
          message="Only confirm after you have finished the step the run is waiting for. Verification codes are never stored. The run then resumes."
          confirmLabel="Mark done"
          onConfirm={() => resolve.mutate(action.item.id)}
          onClose={() => setAction(null)}
        />
      )}
    </>
  );
}
