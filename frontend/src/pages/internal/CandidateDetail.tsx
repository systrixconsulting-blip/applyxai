import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Briefcase, CalendarDays, ClipboardCheck, Clock, MessageCircle, Play, RefreshCw, ShieldCheck, Sparkles } from "lucide-react";
import { useToast } from "../../components/Toast";
import { Modal } from "../../components/Modal";
import { AdminTabNav, Alert, Badge, Button, Card, EmptyState, Spinner, StatCard } from "../../components/ui";
import { TextInput } from "../../components/form";
import { formatDate, formatDateTime, formatRelative } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { staff, staffPortals } from "../../services/endpoints";
import type { JobSearchRun } from "../../types";
import { Table, Td } from "../admin/shared";
import { AgentBriefPanel } from "./Brief";
import { AgentLoginsPanel } from "./Logins";
import { AgentChatPanel } from "./Chat";
import { MailboxPanel } from "./Mailbox";
import {
  CandidateApplicationsPanel, CandidateInterviewsPanel, CandidateJobsPanel, CandidateOffersPanel, RunJobsList,
} from "./CandidatePipeline";
import { ServiceModePanel } from "./ServiceMode";
import {
  ExecutionBadge, Fact, PersonCell, candidateSubline, isActiveExecution, needsMyReview, personName, scopeLabel,
  useExecutionQueue,
} from "./shared";

const TABS = [
  "overview", "brief", "logins", "chat", "jobs", "applications", "interviews", "offers", "reviews", "runs", "portals", "mailbox", "service",
] as const;
type Tab = (typeof TABS)[number];

const SCOPE_DESCRIPTIONS: Record<string, string> = {
  support: "General help with applications, resumes, and account questions.",
  placement: "Job search support — matches, packages, and submission runs.",
  billing_inquiry: "Billing and plan questions for this candidate.",
};

export function InternalCandidatePage() {
  const { id = "" } = useParams();
  const client = useQueryClient();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const requested = params.get("tab");
  // "matches" was the old top-100 list; it now lives inside the Jobs tab.
  const tab: Tab = requested && (TABS as readonly string[]).includes(requested)
    ? requested as Tab
    : requested === "matches" ? "jobs" : "overview";
  const setTab = (next: Tab) => setParams(next === "overview" ? {} : { tab: next }, { replace: true });

  const candidate = useQuery({ queryKey: ["staff", "candidate", id], queryFn: () => staff.candidate(id) });
  const relevant = useQuery({
    queryKey: ["staff", "candidate", id, "jobs", "relevant-count"],
    queryFn: () => staff.jobs(id, { scope: "relevant", sort: "match", page: 1, page_size: 1 }),
    enabled: Boolean(candidate.data),
  });
  const brief = useQuery({
    queryKey: ["staff", "candidate", id, "brief"],
    queryFn: () => staff.brief(id),
    enabled: Boolean(candidate.data),
    refetchInterval: (q) => (q.state.data?.runs?.some((r) => r.status === "running") ? 3000 : false),
  });
  const packages = useQuery({
    queryKey: ["staff", "candidate", id, "preparations"],
    queryFn: () => staff.preparations({ candidate_id: id }),
    enabled: Boolean(id),
    refetchInterval: 15_000,
  });
  const runs = useExecutionQueue(true);

  const refresh = useMutation({
    mutationFn: () => staff.refreshMatches(id),
    onSuccess: (result) => {
      void client.invalidateQueries({ queryKey: ["staff", "candidate", id] });
      toast.success(result.refreshed ? `Scores refreshed (${result.refreshed}).` : "Scores are already up to date.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const runSearch = useMutation({
    mutationFn: () => staff.approveAndRun(id),
    onSuccess: (run) => {
      void client.invalidateQueries({ queryKey: ["staff", "candidate", id] });
      void client.invalidateQueries({ queryKey: ["staff-executions"] });
      setTab("brief");
      toast.success(
        run.status === "running"
          ? `Approved & started searching ${run.sources.length} job source(s)...`
          : `Job search finished: ${run.jobs_found || run.scanned} jobs searched, ${run.matched} matched, ${run.prepared} prepared.`,
      );
    },
    onError: (e) => {
      toast.error(errorMessage(e));
      setTab("brief");
    },
  });

  if (candidate.isLoading) return <Spinner />;
  if (candidate.error || !candidate.data) {
    return (
      <>
        <BackLink />
        <Alert kind="error">{errorMessage(candidate.error)}</Alert>
      </>
    );
  }
  const c = candidate.data;
  const theirPackages = packages.data ?? [];
  const theirRuns = (runs.data ?? []).filter((r) => r.candidate_user_id === id);
  const searchRuns = brief.data?.runs ?? [];
  const runsCount = brief.data?.runs_total ?? searchRuns.length;
  const pending = theirPackages.filter(needsMyReview).length;
  const active = theirRuns.filter(isActiveExecution).length;
  const relevantTotal = relevant.data?.total;
  const bestMatch = relevant.data?.items[0]?.score ?? null;
  const tabs: { id: Tab; label: string }[] = [
    { id: "overview", label: "Overview" },
    { id: "brief", label: "Job brief" },
    { id: "logins", label: "Logins" },
    { id: "chat", label: "Chat" },
    { id: "jobs", label: `Jobs${relevantTotal != null ? ` (${relevantTotal.toLocaleString()})` : ""}` },
    { id: "applications", label: "Applications" },
    { id: "interviews", label: "Interviews" },
    { id: "offers", label: "Offers" },
    { id: "reviews", label: `Reviews${relevantTotal != null ? ` (${relevantTotal.toLocaleString()})` : ""}` },
    { id: "runs", label: `Runs (${runsCount})` },
    { id: "portals", label: "Portals" },
    { id: "mailbox", label: "Mailbox" },
    { id: "service", label: "Service mode" },
  ];

  return (
    <>
      <BackLink />

      <section className="mb-6 overflow-hidden rounded-xl bg-white shadow-sm ring-1 ring-slate-200/80">
        <div className="bg-gradient-to-r from-brand-50 via-white to-white px-4 pb-4 pt-5 sm:px-5">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div className="min-w-0">
              <PersonCell name={personName(c)} email={c.email} inactive={c.is_active === false}
                          sub={candidateSubline(c) ? <p className="mt-0.5 truncate text-sm text-slate-500">{candidateSubline(c)}</p> : null} />
              <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
                <span className="inline-flex items-center gap-1.5">
                  <CalendarDays className="h-3.5 w-3.5" aria-hidden /> Joined {formatDate(c.joined_at)}
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Clock className="h-3.5 w-3.5" aria-hidden />
                  {c.last_login_at ? `Last sign-in ${formatRelative(c.last_login_at)}` : "Never signed in"}
                </span>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone="brand">{scopeLabel(c.assignment_scope)}</Badge>
              <Badge tone={c.is_active === false ? "red" : "green"}>{c.is_active === false ? "Account disabled" : "Active"}</Badge>
            </div>
          </div>
        </div>
        <div className="flex flex-wrap gap-2 border-t border-slate-100 px-4 py-3 sm:px-5">
          <Button size="sm" loading={runSearch.isPending} onClick={() => runSearch.mutate()}>
            <Play className="h-4 w-4" aria-hidden /> Approve &amp; Run Job Search
          </Button>
          <Button variant="secondary" size="sm" onClick={() => setTab("chat")}>
            <MessageCircle className="h-4 w-4" aria-hidden /> Message {personName(c)}
          </Button>
          <Button variant="secondary" size="sm" loading={refresh.isPending} onClick={() => refresh.mutate()}>
            <RefreshCw className="h-4 w-4" aria-hidden /> Refresh scores
          </Button>
          <Link
            to="/internal/preparations"
            className="inline-flex items-center gap-2 rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 transition-colors hover:bg-slate-50 hover:text-slate-900"
          >
            <ClipboardCheck className="h-4 w-4" aria-hidden /> Review queue
          </Link>
          <Link
            to="/internal/executions"
            className="inline-flex items-center gap-2 rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 transition-colors hover:bg-slate-50 hover:text-slate-900"
          >
            <Play className="h-4 w-4" aria-hidden /> Submission runs
          </Link>
        </div>
      </section>

      <AdminTabNav tabs={tabs} value={tab} onChange={setTab} ariaLabel="Candidate sections" />

      {tab === "overview" && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard
              icon={<ClipboardCheck className="h-4 w-4" aria-hidden />} label="To review" value={pending}
              sub={pending > 0 ? (
                <Link to="/internal/preparations" className="font-medium text-brand-700 hover:underline">
                  Open {theirPackages.length} package{theirPackages.length === 1 ? "" : "s"} →
                </Link>
              ) : relevantTotal ? (
                <button type="button" onClick={() => setTab("reviews")} className="font-medium text-brand-700 hover:underline">
                  Review {relevantTotal.toLocaleString()} relevant job{relevantTotal === 1 ? "" : "s"} →
                </button>
              ) : "Nothing waiting for you"}
              className={pending > 0 ? "ring-amber-300" : undefined}
            />
            <StatCard
              icon={<Play className="h-4 w-4" aria-hidden />} label="Active runs" value={active}
              sub={active > 0 ? (
                <button type="button" onClick={() => setTab("runs")} className="font-medium text-brand-700 hover:underline">
                  Open {theirRuns.length} run{theirRuns.length === 1 ? "" : "s"} →
                </button>
              ) : "Nothing running"}
            />
            <StatCard
              icon={<Sparkles className="h-4 w-4" aria-hidden />} label="Relevant jobs" value={relevant.data ? relevant.data.total : "…"}
              sub={bestMatch != null ? (
                <button type="button" onClick={() => setTab("jobs")} className="font-medium text-brand-700 hover:underline">
                  Best score {Math.round(bestMatch)} · open Jobs →
                </button>
              ) : (
                <button type="button" onClick={() => refresh.mutate()} className="font-medium text-brand-700 hover:underline">
                  Refresh to find some
                </button>
              )}
            />
          </div>
          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Profile">
              <dl className="grid gap-x-4 gap-y-5 sm:grid-cols-2">
                <Fact label="Headline" icon={<Sparkles className="h-3.5 w-3.5" aria-hidden />}>{c.headline || "—"}</Fact>
                <Fact label="Current role" icon={<Briefcase className="h-3.5 w-3.5" aria-hidden />}>
                  {[c.current_title, c.current_company].filter(Boolean).join(" at ") || "—"}
                </Fact>
                <Fact label="Experience" icon={<Briefcase className="h-3.5 w-3.5" aria-hidden />}>
                  {c.experience_years != null ? `${c.experience_years} year${c.experience_years === 1 ? "" : "s"}` : "—"}
                </Fact>
                <Fact label="Last sign-in" icon={<Clock className="h-3.5 w-3.5" aria-hidden />}>
                  {c.last_login_at ? formatRelative(c.last_login_at) : "Never"}
                </Fact>
                <Fact label="Joined" icon={<CalendarDays className="h-3.5 w-3.5" aria-hidden />}>{formatDate(c.joined_at)}</Fact>
              </dl>
              <ChipRow title="Skills" items={c.skills} />
              <ChipRow title="Looking for" items={c.preferred_roles} />
              <ChipRow title="Preferred locations" items={c.preferred_locations} />
            </Card>
            <Card title="Your assignment">
              <div className="flex items-start gap-3 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-brand-600" aria-hidden />
                <div>
                  <p className="text-sm font-medium text-slate-900">{scopeLabel(c.assignment_scope)}</p>
                  <p className="mt-0.5 text-sm text-slate-600">{SCOPE_DESCRIPTIONS[c.assignment_scope] ?? "Assigned to you for review and follow-up."}</p>
                </div>
              </div>
              <dl className="mt-5 grid gap-x-4 gap-y-5 sm:grid-cols-2">
                <Fact label="Assigned" icon={<CalendarDays className="h-3.5 w-3.5" aria-hidden />}>{formatDate(c.assigned_at)}</Fact>
                <Fact label="Ends" icon={<Clock className="h-3.5 w-3.5" aria-hidden />}>
                  {c.assignment_ends_at ? formatDate(c.assignment_ends_at) : "No end date"}
                </Fact>
              </dl>
              <p className="mt-5 text-sm leading-relaxed text-slate-500">
                You can see this candidate&apos;s profile summary, matches, and the packages and runs tied to them.
                Passwords, answers to private questions, and billing are never shown.
              </p>
            </Card>
          </div>
        </div>
      )}

      {tab === "brief" && <AgentBriefPanel candidateId={id} onChat={() => setTab("chat")} />}

      {tab === "logins" && <AgentLoginsPanel candidateId={id} candidateName={personName(c)} onChat={() => setTab("chat")} />}

      {tab === "chat" && <AgentChatPanel candidateId={id} candidateName={personName(c)} />}

      {tab === "jobs" && <CandidateJobsPanel candidateId={id} />}

      {tab === "applications" && <CandidateApplicationsPanel candidateId={id} onOpen={setTab} />}

      {tab === "interviews" && <CandidateInterviewsPanel candidateId={id} />}

      {tab === "offers" && <CandidateOffersPanel candidateId={id} />}

      {tab === "reviews" && (
        <CandidateJobsPanel candidateId={id} lockedScope="relevant" title="Relevant jobs to review" />
      )}

      {tab === "portals" && <PortalsPanel candidateId={id} candidateName={personName(c)} />}
      {tab === "mailbox" && <MailboxPanel candidateId={id} candidateName={personName(c)} />}
      {tab === "service" && <ServiceModePanel candidateId={id} />}

      {tab === "runs" && (
        <div className="space-y-6">
          <Card title="Job search runs">
            {brief.isLoading ? <Spinner /> : brief.error ? <Alert kind="error">{errorMessage(brief.error)}</Alert> : searchRuns.length === 0 ? (
              <EmptyState icon={<Play className="h-8 w-8" aria-hidden />} title="No job searches yet">
                <p>Approve and run a job search to scan every admin job source for this candidate.</p>
                <Button size="sm" loading={runSearch.isPending} onClick={() => runSearch.mutate()} className="mt-4">
                  <Play className="h-4 w-4" aria-hidden /> Approve &amp; Run Job Search
                </Button>
              </EmptyState>
            ) : (
              <SearchRunTable runs={searchRuns} candidateId={id} />
            )}
          </Card>
          {theirRuns.length > 0 && (
            <Card title="Application submissions">
              <ul className="divide-y divide-slate-100">
                {theirRuns.map((r) => (
                  <li key={r.id}>
                    <Link to={`/internal/executions?id=${r.id}`} className="flex flex-wrap items-center justify-between gap-3 py-3 hover:bg-slate-50/80">
                      <span className="min-w-0">
                        <span className="block truncate font-medium text-slate-900">{r.job_title} · {r.employer_name}</span>
                        <span className="block text-sm text-slate-500">{r.updated_at ? `Updated ${formatRelative(r.updated_at)}` : `Version ${r.version}`}</span>
                      </span>
                      <span className="flex items-center gap-2">
                        <ExecutionBadge status={r.status} />
                        <ArrowRight className="h-4 w-4 text-slate-400" aria-hidden />
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
      )}
    </>
  );
}

const RUN_STATUS: Record<string, { label: string; tone: "blue" | "green" | "red" | "slate" }> = {
  running: { label: "Searching", tone: "blue" },
  completed: { label: "Completed", tone: "green" },
  failed: { label: "Failed", tone: "red" },
};

function SearchRunTable({ runs, candidateId }: { runs: JobSearchRun[]; candidateId: string }) {
  const navigate = useNavigate();
  const [open, setOpen] = useState<JobSearchRun | null>(null);
  return (
    <>
      <Table head={["Started", "Status", "Sources", "Jobs searched", "Companies", "Matched", "Prepared", ""]}>
        {runs.map((run) => {
          const status = RUN_STATUS[run.status] ?? { label: run.status || "Unknown", tone: "slate" as const };
          return (
            <tr key={run.id} className="transition-colors hover:bg-slate-50/80 [&>td]:align-middle">
              <Td className="whitespace-nowrap">{formatDateTime(run.created_at)}</Td>
              <Td><Badge tone={status.tone}>{status.label}</Badge></Td>
              <Td>{run.sources.length}</Td>
              <Td className="tabular-nums">{run.jobs_found || run.scanned}</Td>
              <Td className="tabular-nums">{run.companies_found || "—"}</Td>
              <Td className="tabular-nums">{run.matched}</Td>
              <Td className="tabular-nums">{run.prepared}</Td>
              <Td className="text-right">
                <Button size="sm" variant="secondary" onClick={() => setOpen(run)}>View</Button>
              </Td>
            </tr>
          );
        })}
      </Table>
      <Modal open={open != null} onClose={() => setOpen(null)} title={open ? `Job search · ${formatDateTime(open.created_at)}` : "Job search"} size="xl">
        {open && (
          <div className="space-y-3 text-sm text-slate-700">
            <p>
              {open.jobs_found || open.scanned} jobs searched · {open.companies_found ?? 0} companies · {open.scanned} scored · {open.matched} matched · {open.prepared} prepared · {open.applied} applied · {open.skipped} skipped
            </p>
            {open.notes.map((note) => <p key={note} className="text-slate-600">{note}</p>)}
            {(open.source_stats ?? []).length > 0 && (
              <Table head={["Source", "Status", "Jobs searched", "New"]}>
                {(open.source_stats ?? []).map((s) => (
                  <tr key={s.key} className="[&>td]:align-middle">
                    <Td>{s.name || sourceLabel(s.key)}</Td>
                    <Td><Badge tone={s.status === "ok" ? "green" : "amber"}>{s.status === "ok" ? "Searched" : "Blocked"}</Badge></Td>
                    <Td className="tabular-nums">{s.found ?? 0}</Td>
                    <Td className="tabular-nums">{s.ingested ?? 0}</Td>
                  </tr>
                ))}
              </Table>
            )}
            <RunJobsList candidateId={candidateId} runId={open.id} onOpenPackage={(id) => navigate(`/internal/preparations?id=${id}`)} />
          </div>
        )}
      </Modal>
    </>
  );
}

function BackLink() {
  return (
    <Link to="/internal/candidates" className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700">
      <ArrowLeft className="h-4 w-4" aria-hidden /> All candidates
    </Link>
  );
}

function ChipRow({ title, items }: { title: string; items?: string[] }) {
  if (!items?.length) return null;
  return (
    <div className="mt-5">
      <p className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">{title}</p>
      <div className="flex flex-wrap gap-1.5">{items.map((s) => <Badge key={s} tone="slate">{s}</Badge>)}</div>
    </div>
  );
}

function sourceLabel(key: string | undefined): string {
  if (!key) return "—";
  return key.replace(/[-_]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function PortalsPanel({ candidateId, candidateName }: { candidateId: string; candidateName: string }) {
  const client = useQueryClient();
  const toast = useToast();
  const [pasteUrl, setPasteUrl] = useState("");
  const [pasteCompany, setPasteCompany] = useState("");
  const [taskUser, setTaskUser] = useState("");
  const [taskPass, setTaskPass] = useState("");
  const tasks = useQuery({ queryKey: ["staff", "portals", "tasks", candidateId], queryFn: () => staffPortals.tasks(candidateId) });
  const catalog = useQuery({ queryKey: ["staff", "portals", "catalog"], queryFn: () => staffPortals.catalog() });
  const trust = useQuery({ queryKey: ["staff", "portals", "trust"], queryFn: () => staffPortals.trust() });
  const breaker = useQuery({ queryKey: ["staff", "portals", "breaker"], queryFn: () => staffPortals.breaker() });
  const telegram = useQuery({ queryKey: ["staff", "portals", "telegram"], queryFn: () => staffPortals.telegram() });
  const reveals = useQuery({ queryKey: ["staff", "portals", "reveals"], queryFn: () => staffPortals.revealApprovals() });
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ["staff", "portals"] });
  };
  const paste = useMutation({
    mutationFn: () => staffPortals.paste({ url: pasteUrl.trim(), company_name: pasteCompany.trim() }),
    onSuccess: (r) => { toast.success(r.portal ? "Portal captured." : r.message ?? "Not captured."); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const complete = useMutation({
    mutationFn: (taskId: string) => staffPortals.completeTask(taskId, { username: taskUser.trim(), password: taskPass }),
    onSuccess: () => { toast.success("Account task completed."); setTaskUser(""); setTaskPass(""); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <div className="space-y-6">
      <Card title="Paste employer URL">
        <TextInput label="Application or careers URL" value={pasteUrl} onChange={setPasteUrl} placeholder="https://…" />
        <TextInput label="Company name (optional)" value={pasteCompany} onChange={setPasteCompany} className="mt-3" />
        <Button className="mt-4" loading={paste.isPending} disabled={!pasteUrl.trim()} onClick={() => paste.mutate()}>
          Capture portal
        </Button>
      </Card>

      <Card title={`Account tasks for ${candidateName}`}>
        {tasks.isLoading ? <Spinner /> : (tasks.data ?? []).length === 0 ? (
          <EmptyState title="No account tasks">Tasks appear when a portal needs an account created for this candidate.</EmptyState>
        ) : (
          <ul className="space-y-3">
            {(tasks.data ?? []).map((t: any) => (
              <li key={t.id} className="rounded-xl bg-white p-4 ring-1 ring-slate-200/80">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-medium text-slate-900">{t.username || "No username yet"}</p>
                  <Badge tone={t.status === "created" ? "green" : "slate"}>{t.status}</Badge>
                </div>
                {t.status !== "created" && (
                  <div className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]">
                    <TextInput label="Username" value={taskUser} onChange={setTaskUser} placeholder="name@example.com" />
                    <TextInput label="Password" type="password" value={taskPass} onChange={setTaskPass} />
                    <div className="flex items-end">
                      <Button loading={complete.isPending} disabled={!taskUser.trim() || !taskPass.trim()} onClick={() => complete.mutate(t.id)}>
                        Complete
                      </Button>
                    </div>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title="Portal catalog & trust">
        <p className="mb-2 text-sm text-slate-600">Breaker: <strong>{(breaker.data as any)?.open ? "open (rate-limited)" : "closed"}</strong> · Telegram bot: <strong>{(telegram.data as any)?.configured ? "configured" : "not configured"}</strong> · Allowed: {(telegram.data as any)?.allowlist?.join(", ") || "none"}</p>
        <p className="mb-3 text-sm"><Link to="/internal/executions" className="font-medium text-brand-700 hover:underline">Open live takeover viewer (executions) →</Link></p>
        {(reveals.data ?? []).length > 0 && <p className="mb-3 text-sm text-amber-700">{reveals.data?.length} Gmail reveal approval(s) pending.</p>}
        {catalog.isLoading ? <Spinner /> : (catalog.data ?? []).length === 0 ? <EmptyState title="No portals yet" /> : (
          <ul className="space-y-2">{(catalog.data ?? []).slice(0, 10).map((p: any) => (
            <li key={p.id} className="flex justify-between rounded-lg bg-white p-3 ring-1 ring-slate-200/80"><span>{p.host} · {p.ats_type}</span><Badge tone="slate">{p.status}</Badge></li>
          ))}</ul>
        )}
        <div className="mt-4 space-y-2">{(trust.data ?? []).slice(0, 5).map((t: any) => (
          <p key={t.id} className="text-sm text-slate-700">{t.company_key}: <strong>{t.verdict}</strong> score {t.trust_score}{t.red_flags?.length ? ` · flags: ${t.red_flags.join(", ")}` : ""}</p>
        ))}</div>
      </Card>
    </div>
  );
}
