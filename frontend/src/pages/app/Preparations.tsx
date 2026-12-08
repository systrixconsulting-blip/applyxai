import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import {
  ArrowRight, CheckCircle2, ClipboardList, History, PenLine, RefreshCw, RotateCcw, ShieldAlert, Sparkles, UserCheck, UserRound, XCircle,
} from "lucide-react";
import { Pagination } from "../../components/Pagination";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner, StatCard } from "../../components/ui";
import { formatDateTime, formatRelative } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { preparations } from "../../services/endpoints";
import { PAGE_SIZE, Table, Td, UserLink } from "../admin/shared";

type StatusTone = "green" | "blue" | "amber" | "red" | "slate" | "brand";

const prettyName = (value: string) => (value || "").replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());

function statusTone(status: string): StatusTone {
  const value = status.toLowerCase();
  if (/(fail|invalid|reject|error|cancel|revok)/.test(value)) return "red";
  if (/(submitted|approved|complete|confirmed)/.test(value) && !/(pending|not_)/.test(value)) return "green";
  if (/(pending|review|validation|required|waiting)/.test(value)) return "amber";
  if (/(draft|new|created|none)/.test(value)) return "slate";
  return "blue";
}

const TONE_BAR: Record<StatusTone, string> = {
  green: "bg-emerald-500", red: "bg-red-400", amber: "bg-amber-400", blue: "bg-sky-500", slate: "bg-slate-400", brand: "bg-brand-600",
};

export function AdminPreparationMonitorPage() {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const { data, isLoading, isFetching, error } = useQuery({ queryKey: ["admin", "preparations"], queryFn: preparations.adminOverview });
  const recent = useQuery({
    queryKey: ["admin", "preparations", "recent", page],
    queryFn: () => preparations.adminRecent({ page, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });
  if (isLoading) return <Spinner />;
  if (error && !data) return <Alert kind="error">{errorMessage(error)}</Alert>;
  const total = data?.total ?? 0;
  const breakdown = Object.entries(data?.counts ?? {}).sort((a, b) => b[1] - a[1]);
  const events = data?.recent_events ?? [];
  return (
    <>
      <PageHeader
        title="Preparation monitor"
        description="Operational counts and recent audit events. Answers, documents, and internal notes are not included."
        actions={
          <Button variant="secondary" size="sm" loading={isFetching || recent.isFetching} onClick={() => {
            void queryClient.invalidateQueries({ queryKey: ["admin", "preparations"] });
          }}>
            <RefreshCw className="h-4 w-4" aria-hidden /> Refresh
          </Button>
        }
      />

      <h2 className="mb-3 text-base font-semibold text-slate-900">Overview</h2>
      <div className="mb-8 grid gap-4 sm:grid-cols-3">
        <StatCard icon={<ClipboardList className="h-4 w-4" aria-hidden />} label="Total" value={total} sub="All preparations" />
        <StatCard icon={<CheckCircle2 className="h-4 w-4" aria-hidden />} label="Submitted" value={data?.submitted ?? 0} sub="Sent to the employer" />
        <StatCard icon={<XCircle className="h-4 w-4" aria-hidden />} label="Failures" value={data?.failures ?? 0} sub="Did not complete" />
      </div>

      <h2 className="mb-3 text-base font-semibold text-slate-900">Waiting on someone</h2>
      <div className="mb-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard icon={<ShieldAlert className="h-4 w-4" aria-hidden />} label="Validation required" value={data?.validation_required ?? 0} sub="Checks need attention" />
        <StatCard icon={<UserRound className="h-4 w-4" aria-hidden />} label="Candidate review" value={data?.candidate_review_pending ?? 0} sub="Waiting on the candidate" />
        <StatCard icon={<UserCheck className="h-4 w-4" aria-hidden />} label="Agent review" value={data?.agent_review_pending ?? 0} sub="Waiting on an internal agent" />
        <StatCard icon={<RotateCcw className="h-4 w-4" aria-hidden />} label="Invalidated approvals" value={data?.invalidated_approvals ?? 0} sub="Approval no longer valid" />
      </div>

      <h2 className="mb-3 text-base font-semibold text-slate-900">How they were prepared</h2>
      <div className="mb-8 grid gap-4 sm:grid-cols-2">
        <StatCard icon={<Sparkles className="h-4 w-4" aria-hidden />} label="Live AI results" value={data?.ai_live_results ?? 0} sub="Prepared with live AI" />
        <StatCard icon={<PenLine className="h-4 w-4" aria-hidden />} label="Manual or AI unavailable" value={data?.manual_preparations ?? 0} sub="Prepared without AI" />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Status breakdown" actions={total > 0 ? <span className="text-sm text-slate-500">{total} total</span> : undefined}>
          {breakdown.length === 0 ? (
            <EmptyState icon={<ClipboardList className="h-8 w-8" aria-hidden />} title="No preparations yet">
              Preparations appear here once candidates start applying with an internal agent.
            </EmptyState>
          ) : (
            <ul className="space-y-4">
              {breakdown.map(([status, count]) => {
                const tone = statusTone(status);
                const share = total > 0 ? Math.round((count / total) * 100) : 0;
                return (
                  <li key={status}>
                    <div className="mb-1.5 flex items-center justify-between gap-3 text-sm">
                      <Badge tone={tone}>{prettyName(status)}</Badge>
                      <span className="text-slate-600"><span className="font-semibold text-slate-900">{count}</span> · {share}%</span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-slate-100" aria-hidden>
                      <div className={`h-full rounded-full ${TONE_BAR[tone]}`} style={{ width: `${share}%` }} />
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        <Card title="Recent audit events">
          {events.length === 0 ? (
            <EmptyState icon={<History className="h-8 w-8" aria-hidden />} title="No audit events yet">
              Status changes will be listed here as they happen.
            </EmptyState>
          ) : (
            <ol className="space-y-4">
              {events.map((event) => (
                <li key={event.id} className="border-l-2 border-brand-200 pl-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-medium text-slate-900">{prettyName(event.action)}</p>
                    {event.created_at ? (
                      <span className="text-xs text-slate-500" title={formatDateTime(event.created_at)}>{formatRelative(event.created_at)}</span>
                    ) : null}
                  </div>
                  <p className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                    {event.from_status ? <Badge tone={statusTone(event.from_status)}>{prettyName(event.from_status)}</Badge> : <span>Start</span>}
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden />
                    <Badge tone={statusTone(event.to_status)}>{prettyName(event.to_status)}</Badge>
                  </p>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>

      <h2 className="mb-3 mt-8 text-base font-semibold text-slate-900">Recent preparations</h2>
      {recent.isLoading ? <Spinner /> : recent.error && !recent.data ? (
        <Alert kind="error">{errorMessage(recent.error)}</Alert>
      ) : recent.data && recent.data.total === 0 ? (
        <Card>
          <EmptyState icon={<ClipboardList className="h-8 w-8" aria-hidden />} title="No preparations yet">
            Rows appear here as candidates prepare applications. Answers and documents are not shown.
          </EmptyState>
        </Card>
      ) : recent.data ? (
        <Card>
          <Table head={["ID", "Candidate", "Job", "Status", "Updated"]} dim={recent.isFetching}>
            {recent.data.items.map((row) => (
              <tr key={row.id} className="hover:bg-slate-50/80">
                <Td className="font-mono text-xs text-slate-600">{String(row.id).slice(0, 8)}…</Td>
                <Td className="whitespace-nowrap">
                  <UserLink id={row.candidate_user_id} email={row.candidate_email || row.candidate_name || row.candidate_user_id} />
                </Td>
                <Td>
                  <span className="block font-medium text-slate-900">{row.job_title || "—"}</span>
                  {row.job_company ? <span className="block text-xs text-slate-500">{row.job_company}</span> : null}
                </Td>
                <Td><Badge tone={statusTone(row.status)}>{prettyName(row.status)}</Badge></Td>
                <Td className="whitespace-nowrap text-slate-600">
                  <span title={formatDateTime(row.updated_at)}>{formatRelative(row.updated_at)}</span>
                </Td>
              </tr>
            ))}
          </Table>
          <Pagination page={recent.data.page} pageSize={recent.data.page_size} total={recent.data.total} onPage={setPage} />
        </Card>
      ) : null}
    </>
  );
}
