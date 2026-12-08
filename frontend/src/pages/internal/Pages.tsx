import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertTriangle, ArrowRight, Briefcase, ClipboardCheck, Clock, Eye, Play, Search, Users } from "lucide-react";
import { useSession } from "../../auth/session";
import { Alert, Badge, ButtonLink, Card, EmptyState, PageHeader, Spinner, StatCard, cx } from "../../components/ui";
import { formatDate, formatRelative } from "../../lib/format";
import { useMediaQuery } from "../../lib/useMediaQuery";
import { errorMessage } from "../../services/api";
import {
  ExecutionBadge, PersonCell, SCOPE_LABELS, SectionTitle, candidateSubline, can, isActiveExecution, matchesQuery,
  needsMyReview, needsPerson, personName, scopeLabel, useAssignedCandidates, useExecutionQueue, usePreparationQueue, useStaffMe,
} from "./shared";

export { InternalPreparationsPage } from "./Reviews";
export { InternalExecutionsPage } from "./Executions";
export { InternalCandidatePage } from "./CandidateDetail";
export { InternalMessagesPage } from "./Chat";

const ROLE_LABELS: Record<string, string> = {
  internal_agent: "Internal agent",
  internal_agent_lead: "Agent lead",
  internal_ops: "Internal ops",
};

const PERMISSION_LABELS: Record<string, string> = {
  "candidates.assigned.read": "View assigned candidates",
  "crm.leads.read": "View leads",
  "crm.leads.write": "Edit leads",
  "crm.accounts.read": "View accounts",
  "orders.read": "View orders",
  "fulfilment.tasks": "Fulfilment tasks",
};

// ----------------------------------------------------------------------------- dashboard
export function InternalDashboardPage() {
  const { data: user } = useSession();
  const me = useStaffMe();
  const candidates = useAssignedCandidates();
  const reviews = usePreparationQueue();
  const runs = useExecutionQueue();

  if (me.isLoading) return <Spinner />;
  if (me.error) return <Alert kind="error">{errorMessage(me.error)}</Alert>;

  const canSeeCandidates = can(me.data?.permissions, "candidates.assigned.read");
  const people = candidates.data ?? [];
  const pending = (reviews.data ?? []).filter(needsMyReview);
  const active = (runs.data ?? []).filter(isActiveExecution);
  const waiting = (runs.data ?? []).filter(needsPerson);
  const firstName = user?.first_name || user?.email?.split("@")[0] || "there";
  const loading = candidates.isLoading || reviews.isLoading || runs.isLoading;
  const failed = candidates.error || reviews.error || runs.error;

  return (
    <>
      <PageHeader
        title={`Welcome back, ${firstName}`}
        description="Your assigned candidates, the application packages waiting for your review, and runs that need a person."
        actions={
          <>
            <ButtonLink to="/internal/preparations" variant="secondary"><ClipboardCheck className="h-4 w-4" aria-hidden /> Review queue</ButtonLink>
            <ButtonLink to="/internal/candidates"><Users className="h-4 w-4" aria-hidden /> My candidates</ButtonLink>
          </>
        }
      />

      <div className="mb-6 flex flex-wrap items-center gap-2 text-sm">
        <Badge tone="brand">{ROLE_LABELS[me.data?.role ?? ""] ?? me.data?.role}</Badge>
        {(me.data?.permissions ?? []).map((code) => <Badge key={code} tone="slate">{PERMISSION_LABELS[code] ?? code}</Badge>)}
      </div>

      {failed && <div className="mb-6"><Alert kind="error">{errorMessage(failed)}</Alert></div>}
      {!canSeeCandidates && (
        <div className="mb-6">
          <Alert kind="info">Your role does not include assigned candidates. Ask an admin if you need access.</Alert>
        </div>
      )}
      {canSeeCandidates && !loading && !failed && people.length === 0 && (
        <div className="mb-6">
          <Alert kind="info">No candidates are assigned to you yet. An admin assigns candidates from Internal staff.</Alert>
        </div>
      )}

      <div className="mb-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard icon={<Users className="h-4 w-4" aria-hidden />} label="Assigned candidates" value={loading ? "…" : people.length}
                  sub={people.length ? `${people.filter((c) => c.is_active !== false).length} active accounts` : "None yet"} />
        <StatCard icon={<ClipboardCheck className="h-4 w-4" aria-hidden />} label="Awaiting your review" value={loading ? "…" : pending.length}
                  sub={pending.length ? "Candidate has approved, your decision is next" : "Nothing waiting"} />
        <StatCard icon={<Play className="h-4 w-4" aria-hidden />} label="Active runs" value={loading ? "…" : active.length}
                  sub={`${(runs.data ?? []).length} in total`} />
        <StatCard icon={<AlertTriangle className="h-4 w-4" aria-hidden />} label="Need a person" value={loading ? "…" : waiting.length}
                  sub={waiting.length ? "A run is paused for you" : "No runs paused"}
                  className={waiting.length ? "ring-amber-300" : undefined} />
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <Card title="Needs your review" actions={<Link to="/internal/preparations" className="text-sm font-medium text-brand-700 hover:underline">Open queue</Link>}>
          {reviews.isLoading ? <Spinner /> : pending.length === 0 ? (
            <EmptyState icon={<ClipboardCheck className="h-8 w-8" aria-hidden />} title="Review queue is clear">
              Packages appear here after an assigned candidate approves one and sends it to you.
            </EmptyState>
          ) : (
            <ul className="divide-y divide-slate-100">
              {pending.slice(0, 5).map((item) => (
                <li key={item.id}>
                  <Link to={`/internal/preparations?id=${item.id}`} className="flex items-center justify-between gap-3 py-3 hover:bg-slate-50/80">
                    <span className="min-w-0">
                      <span className="block truncate font-medium text-slate-900">{item.job_title || "Job"} · {item.job_company}</span>
                      <span className="block truncate text-sm text-slate-500">{personName(item)} · version {item.version}</span>
                    </span>
                    <ArrowRight className="h-4 w-4 shrink-0 text-slate-400" aria-hidden />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Runs that need attention" actions={<Link to="/internal/executions" className="text-sm font-medium text-brand-700 hover:underline">Open runs</Link>}>
          {runs.isLoading ? <Spinner /> : (runs.data ?? []).length === 0 ? (
            <EmptyState icon={<Play className="h-8 w-8" aria-hidden />} title="No runs yet">
              Runs appear after an assigned candidate authorizes a submission.
            </EmptyState>
          ) : (
            <ul className="divide-y divide-slate-100">
              {[...waiting, ...active.filter((r) => !needsPerson(r))].slice(0, 5).map((item) => (
                <li key={item.id}>
                  <Link to={`/internal/executions?id=${item.id}`} className="flex items-center justify-between gap-3 py-3 hover:bg-slate-50/80">
                    <span className="min-w-0">
                      <span className="block truncate font-medium text-slate-900">{item.job_title} · {item.employer_name}</span>
                      <span className="block truncate text-sm text-slate-500">{personName(item)}</span>
                    </span>
                    <ExecutionBadge status={item.status} />
                  </Link>
                </li>
              ))}
              {waiting.length + active.length === 0 && (
                <li className="py-6 text-center text-sm text-slate-500">Nothing is running or waiting right now.</li>
              )}
            </ul>
          )}
        </Card>
      </div>

      {canSeeCandidates && people.length > 0 && (
        <div className="mt-8">
          <SectionTitle count={people.length}>Your candidates</SectionTitle>
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {people.slice(0, 6).map((c) => (
              <li key={c.id}>
                <Link to={`/internal/candidates/${c.id}`} className="block rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200/80 transition hover:shadow-md">
                  <PersonCell name={personName(c)} email={c.email} inactive={c.is_active === false}
                              sub={candidateSubline(c) ? <p className="truncate text-xs text-slate-500">{candidateSubline(c)}</p> : null} />
                  <div className="mt-3"><Badge tone="slate">{scopeLabel(c.assignment_scope)}</Badge></div>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}

// ----------------------------------------------------------------------------- candidates
type SortKey = "attention" | "name" | "signin" | "assigned";
const SORTS: { value: SortKey; label: string }[] = [
  { value: "attention", label: "Needs attention first" },
  { value: "name", label: "Name A–Z" },
  { value: "signin", label: "Recently signed in" },
  { value: "assigned", label: "Recently assigned" },
];
const DAY_MS = 86_400_000;

function daysSince(iso: string | null | undefined): number | null {
  return iso ? (Date.now() - new Date(iso).getTime()) / DAY_MS : null;
}

export function InternalCandidatesPage() {
  const candidates = useAssignedCandidates();
  const reviews = usePreparationQueue();
  const runs = useExecutionQueue();
  const navigate = useNavigate();
  const compact = useMediaQuery("(max-width: 767px)");
  const [q, setQ] = useState("");
  const [scope, setScope] = useState("");
  const [attentionOnly, setAttentionOnly] = useState(false);
  const [sort, setSort] = useState<SortKey>("attention");

  const pendingBy = useMemo(() => {
    const map = new Map<string, number>();
    for (const p of reviews.data ?? []) if (needsMyReview(p) && p.candidate_user_id) map.set(p.candidate_user_id, (map.get(p.candidate_user_id) ?? 0) + 1);
    return map;
  }, [reviews.data]);
  const activeBy = useMemo(() => {
    const map = new Map<string, number>();
    for (const r of runs.data ?? []) if (isActiveExecution(r) && r.candidate_user_id) map.set(r.candidate_user_id, (map.get(r.candidate_user_id) ?? 0) + 1);
    return map;
  }, [runs.data]);

  const workloadLoading = reviews.isLoading || runs.isLoading;
  const workloadFailed = Boolean(reviews.error || runs.error);

  const all = candidates.data ?? [];
  const scopes = useMemo(() => [...new Set(all.map((c) => c.assignment_scope).filter(Boolean))], [all]);
  const attention = (id: string) => (pendingBy.get(id) ?? 0) * 10 + (activeBy.get(id) ?? 0);
  const items = useMemo(() => {
    const filtered = all.filter((c) =>
      (!scope || c.assignment_scope === scope)
      && (!attentionOnly || attention(c.id) > 0)
      && matchesQuery([personName(c), c.email, c.headline, c.current_title, c.current_company, ...(c.skills ?? [])], q));
    const time = (iso?: string | null) => (iso ? new Date(iso).getTime() : 0);
    return [...filtered].sort((a, b) => {
      if (sort === "name") return personName(a).localeCompare(personName(b));
      if (sort === "signin") return time(b.last_login_at) - time(a.last_login_at);
      if (sort === "assigned") return time(b.assigned_at) - time(a.assigned_at);
      return attention(b.id) - attention(a.id) || personName(a).localeCompare(personName(b));
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [all, scope, attentionOnly, q, sort, pendingBy, activeBy]);

  if (candidates.isLoading) return <Spinner />;
  if (candidates.error) return <Alert kind="error">{errorMessage(candidates.error)}</Alert>;

  const totalPending = [...pendingBy.values()].reduce((a, b) => a + b, 0);
  const totalActive = [...activeBy.values()].reduce((a, b) => a + b, 0);
  const activeThisWeek = all.filter((c) => (daysSince(c.last_login_at) ?? Infinity) <= 7).length;
  const needAttention = all.filter((c) => attention(c.id) > 0).length;
  const scopeCount = (s: string) => (s ? all.filter((c) => c.assignment_scope === s).length : all.length);
  const filtering = Boolean(q || scope || attentionOnly);

  return (
    <>
      <PageHeader title="Assigned candidates" description="Candidates an admin has assigned to you. You can only see and act on these." />
      {workloadFailed && (
        <div className="mb-6">
          <Alert kind="error">Could not load reviews and runs, so Workload may be incomplete. Refresh to try again.</Alert>
        </div>
      )}

      {all.length === 0 ? (
        <Card>
          <EmptyState icon={<Users className="h-10 w-10" aria-hidden />} title="No assignments yet">
            Candidates appear here when an admin assigns them to you.
          </EmptyState>
        </Card>
      ) : (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard icon={<Users className="h-4 w-4" aria-hidden />} label="Assigned candidates" value={all.length}
                      sub={`${all.filter((c) => c.is_active !== false).length} active accounts`} />
            <StatCard icon={<ClipboardCheck className="h-4 w-4" aria-hidden />} label="Packages to review" value={workloadLoading ? "…" : totalPending}
                      sub={totalPending ? `Across ${pendingBy.size} candidate${pendingBy.size === 1 ? "" : "s"}` : "Nothing waiting"}
                      className={totalPending ? "ring-amber-300" : undefined} />
            <StatCard icon={<Play className="h-4 w-4" aria-hidden />} label="Runs in progress" value={workloadLoading ? "…" : totalActive}
                      sub={totalActive ? `Across ${activeBy.size} candidate${activeBy.size === 1 ? "" : "s"}` : "No active runs"} />
            <StatCard icon={<Clock className="h-4 w-4" aria-hidden />} label="Signed in this week" value={activeThisWeek}
                      sub={all.length - activeThisWeek ? `${all.length - activeThisWeek} quiet for 7+ days` : "Everyone is active"} />
          </div>

          <Card className="mb-6">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div className="relative w-full lg:max-w-md">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                <input
                  type="search" value={q} onChange={(e) => setQ(e.target.value)} maxLength={200} aria-label="Search"
                  placeholder="Search name, email, title or skill"
                  className="block w-full rounded-lg border-0 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-brand-600"
                />
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <button
                  type="button" aria-pressed={attentionOnly} onClick={() => setAttentionOnly((v) => !v)}
                  className={cx(
                    "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ring-1 ring-inset transition-colors",
                    attentionOnly ? "bg-amber-50 text-amber-800 ring-amber-300" : "bg-white text-slate-600 ring-slate-300 hover:bg-slate-50",
                  )}
                >
                  <AlertTriangle className="h-4 w-4" aria-hidden /> Needs attention
                  <span className="tabular-nums text-xs opacity-70">{needAttention}</span>
                </button>
                <label className="flex items-center gap-2 text-sm text-slate-600">
                  Sort
                  <select
                    value={sort} onChange={(e) => setSort(e.target.value as SortKey)}
                    className="rounded-lg border-0 py-1.5 pl-3 pr-8 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-brand-600"
                  >
                    {SORTS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                  </select>
                </label>
              </div>
            </div>
            {scopes.length > 1 && (
              <div role="tablist" aria-label="Filter by assignment" className="mt-4 inline-flex flex-wrap gap-1 rounded-lg bg-slate-100 p-1">
                {["", ...scopes].map((s) => {
                  const active = scope === s;
                  return (
                    <button
                      key={s || "all"} type="button" role="tab" aria-selected={active} onClick={() => setScope(s)}
                      className={cx(
                        "rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
                        active ? "bg-white text-brand-700 shadow-sm ring-1 ring-slate-200" : "text-slate-600 hover:bg-white/60",
                      )}
                    >
                      {s ? (SCOPE_LABELS[s] ?? scopeLabel(s)) : "All"}
                      <span className="ml-1.5 text-xs tabular-nums text-slate-500">{scopeCount(s)}</span>
                    </button>
                  );
                })}
              </div>
            )}
          </Card>

          {items.length === 0 ? (
            <Card>
              <EmptyState icon={<Search className="h-10 w-10" aria-hidden />} title="No matching candidates">
                Try a different search or clear the filters.
                {filtering && (
                  <button type="button" className="mt-3 block text-sm font-medium text-brand-700 hover:underline"
                          onClick={() => { setQ(""); setScope(""); setAttentionOnly(false); }}>
                    Clear filters
                  </button>
                )}
              </EmptyState>
            </Card>
          ) : (
            <Card>
              <p className="mb-4 text-sm text-slate-600">
                Showing <span className="font-medium text-slate-900">{items.length}</span> of <span className="font-medium text-slate-900">{all.length}</span> candidates
              </p>
              {compact ? (
                <ul className="space-y-3">
                  {items.map((c) => (
                    <li key={c.id}>
                      <Link to={`/internal/candidates/${c.id}`} className="block rounded-xl bg-white p-4 ring-1 ring-slate-200 transition hover:shadow-md">
                        <PersonCell name={personName(c)} email={c.email} inactive={c.is_active === false}
                                    sub={candidateSubline(c) ? <p className="truncate text-xs text-slate-500">{candidateSubline(c)}</p> : null} />
                        <div className="mt-3 flex flex-wrap items-center gap-2">
                          <Badge tone="slate">{scopeLabel(c.assignment_scope)}</Badge>
                          <Workload pending={pendingBy.get(c.id) ?? 0} active={activeBy.get(c.id) ?? 0} loading={workloadLoading} failed={workloadFailed} />
                        </div>
                        <p className="mt-3 flex items-center justify-between text-xs text-slate-500">
                          <SignIn iso={c.last_login_at} />
                          <ArrowRight className="h-4 w-4 text-slate-400" aria-hidden />
                        </p>
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <div className="-mx-4 overflow-x-auto sm:-mx-5">
                  <table className="w-full min-w-[60rem] text-sm">
                    <thead>
                      <tr className="border-y border-slate-200 bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                        <th className="px-5 py-2.5">Candidate</th>
                        <th className="px-3 py-2.5">Profile</th>
                        <th className="px-3 py-2.5">Assignment</th>
                        <th className="px-3 py-2.5">Workload</th>
                        <th className="whitespace-nowrap px-3 py-2.5">Last sign-in</th>
                        <th className="px-5 py-2.5 text-right"><span className="sr-only">Actions</span></th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {items.map((c) => {
                        const skills = c.skills ?? [];
                        return (
                          <tr
                            key={c.id} onClick={() => navigate(`/internal/candidates/${c.id}`)}
                            className="cursor-pointer transition-colors hover:bg-brand-50/40 [&>td]:align-middle"
                          >
                            <td className="max-w-xs px-5 py-3.5">
                              <PersonCell name={personName(c)} email={c.email} inactive={c.is_active === false} />
                            </td>
                            <td className="max-w-xs px-3 py-3.5">
                              {candidateSubline(c) || c.experience_years != null ? (
                                <p className="truncate text-slate-800">
                                  {candidateSubline(c) || "—"}
                                  {c.experience_years != null && <span className="text-slate-500"> · {c.experience_years} yr{c.experience_years === 1 ? "" : "s"}</span>}
                                </p>
                              ) : <p className="text-slate-400">Profile not filled in</p>}
                              {skills.length > 0 && (
                                <p className="mt-1 flex flex-wrap gap-1">
                                  {skills.slice(0, 3).map((s) => <span key={s} className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600">{s}</span>)}
                                  {skills.length > 3 && <span className="px-1 py-0.5 text-[11px] text-slate-400">+{skills.length - 3}</span>}
                                </p>
                              )}
                            </td>
                            <td className="whitespace-nowrap px-3 py-3.5">
                              <Badge tone="slate">{scopeLabel(c.assignment_scope)}</Badge>
                              <p className="mt-1 text-xs text-slate-500">
                                Since {formatDate(c.assigned_at)}
                                {c.assignment_ends_at && <> · ends {formatDate(c.assignment_ends_at)}</>}
                              </p>
                            </td>
                            <td className="px-3 py-3.5">
                              <Workload pending={pendingBy.get(c.id) ?? 0} active={activeBy.get(c.id) ?? 0} loading={workloadLoading} failed={workloadFailed} />
                            </td>
                            <td className="whitespace-nowrap px-3 py-3.5 text-slate-600"><SignIn iso={c.last_login_at} /></td>
                            <td className="whitespace-nowrap px-5 py-3.5">
                              <div className="flex items-center justify-end gap-1.5" onClick={(e) => e.stopPropagation()}>
                                <Link
                                  to={`/internal/candidates/${c.id}?tab=jobs`}
                                  className="inline-flex h-8 items-center gap-1 rounded-lg px-2.5 text-sm font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                                  title="Jobs found for this candidate"
                                >
                                  <Briefcase className="h-4 w-4" aria-hidden /> Jobs
                                </Link>
                                <ButtonLink to={`/internal/candidates/${c.id}`} variant="secondary" size="sm">
                                  <Eye className="h-4 w-4" aria-hidden /> Open
                                </ButtonLink>
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </Card>
          )}
        </>
      )}
    </>
  );
}

function SignIn({ iso }: { iso: string | null | undefined }) {
  const days = daysSince(iso);
  if (!iso || days == null) return <span className="inline-flex items-center gap-1.5 text-slate-400"><span className="h-2 w-2 rounded-full bg-slate-300" aria-hidden />Never</span>;
  const dot = days <= 2 ? "bg-emerald-500" : days <= 7 ? "bg-amber-400" : "bg-slate-300";
  return (
    <span className="inline-flex items-center gap-1.5" title={new Date(iso).toLocaleString("en-IN")}>
      <span className={cx("h-2 w-2 rounded-full", dot)} aria-hidden />
      {formatRelative(iso)}
    </span>
  );
}

function Workload({ pending, active, loading, failed }: { pending: number; active: number; loading?: boolean; failed?: boolean }) {
  if (loading) return <span className="text-sm text-slate-400" aria-label="Loading workload">…</span>;
  if (failed) return <span className="text-sm text-slate-400" title="Reviews and runs did not load">—</span>;
  if (!pending && !active) return <span className="text-sm text-slate-400" title="No packages waiting for your review and no active runs">Nothing open</span>;
  return (
    <div className="flex flex-wrap gap-1">
      {pending > 0 && <Badge tone="amber">{pending} to review</Badge>}
      {active > 0 && <Badge tone="blue">{active} running</Badge>}
    </div>
  );
}
