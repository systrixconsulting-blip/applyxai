import type { ReactNode } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Ban, CircleHelp, Clock, Copy, FlaskConical, Globe, Hand, ListChecks, Play, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import { TextInput } from "../../components/form";
import { ConfirmDialog } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner, StatCard } from "../../components/ui";
import { formatDateTime, formatRelative } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { executions, type ExecutionMonitorRow } from "../../services/endpoints";
import { PAGE_SIZE, Table, Td, UserLink } from "../admin/shared";
import { ExecutionBadge } from "../internal/shared";

const CANCELLABLE = new Set([
  "awaiting_authorization", "authorized", "queued", "claimed", "browser_starting", "context_created", "preflight",
  "navigating", "executing", "running", "resuming", "human_intervention_required",
]);

function canCancel(row: ExecutionMonitorRow) {
  return CANCELLABLE.has(row.status) && !row.cancel_requested;
}

type Tone = "green" | "blue" | "amber" | "red" | "slate" | "brand";

function permissionTone(status: string): Tone {
  const value = status.toLowerCase();
  if (/(verified|granted|approved|registered)/.test(value) && !/un(registered|verified)/.test(value)) return "green";
  if (/(denied|revoked|blocked)/.test(value)) return "red";
  return "amber";
}

function OnOff({ on }: { on: boolean }) {
  return <Badge tone={on ? "green" : "slate"}>{on ? "On" : "Off"}</Badge>;
}

function RuntimeFact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-1 text-sm font-medium text-slate-900">{children}</dd>
    </div>
  );
}

const METHODS = ["official_api", "employer_api", "authorized_portal", "oauth", "authorized_browser", "local_mock"] as const;
const BLOCKED_REASON = "LinkedIn and Naukri stay blocked by policy — those jobs are manual-apply only.";

export function AdminExecutionsPage() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [host, setHost] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [providerName, setProviderName] = useState("");
  const [termsRef, setTermsRef] = useState("");
  const [method, setMethod] = useState<(typeof METHODS)[number]>("local_mock");
  const [ask, setAsk] = useState<{ kind: "evidence" | "approve" | "reject" | "suspend" | "expire"; id: string } | null>(null);
  const [reference, setReference] = useState("");
  const [requestsPage, setRequestsPage] = useState(1);
  const [cancelTarget, setCancelTarget] = useState<ExecutionMonitorRow | null>(null);
  const monitor = useQuery({ queryKey: ["execution-monitor"], queryFn: executions.monitoring });
  const requestRows = useQuery({
    queryKey: ["execution-monitor", "requests", requestsPage],
    queryFn: () => executions.adminRequests({ page: requestsPage, page_size: PAGE_SIZE }),
    placeholderData: keepPreviousData,
  });
  const workers = useQuery({ queryKey: ["execution-workers"], queryFn: executions.workers });
  const destinations = useQuery({ queryKey: ["execution-destinations"], queryFn: executions.destinations });
  const data = monitor.data;
  const runtime = workers.data;
  const rows = destinations.data?.items ?? [];
  const fetching = monitor.isFetching || workers.isFetching || destinations.isFetching || requestRows.isFetching;
  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["execution-monitor"] });
    void queryClient.invalidateQueries({ queryKey: ["execution-workers"] });
    void queryClient.invalidateQueries({ queryKey: ["execution-destinations"] });
  };
  const adminCancel = useMutation({
    mutationFn: (id: string) => executions.adminCancel(id),
    onSuccess: () => { toast.success("Execution cancelled."); setCancelTarget(null); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const done = (message: string) => {
    toast.success(message);
    refresh();
  };
  const register = useMutation({
    mutationFn: () => executions.destinationRegister({
      host: host.trim(), display_name: displayName.trim(), provider_name: providerName.trim(),
      terms_reference: termsRef.trim(), method,
    }),
    onSuccess: () => {
      done("Destination registered. Record evidence, then approve.");
      setHost(""); setDisplayName(""); setProviderName(""); setTermsRef("");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const evidence = useMutation({
    mutationFn: (arg: { id: string; reference: string }) => {
      if (!arg.reference.trim()) throw new Error("A reference is required.");
      return executions.destinationEvidence(arg.id, { terms_reference: arg.reference.trim() });
    },
    onSuccess: () => { setAsk(null); done("Evidence recorded. You can approve now."); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const approve = useMutation({
    mutationFn: (id: string) => executions.destinationApprove(id),
    onSuccess: () => done("Destination approved."),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const reject = useMutation({
    mutationFn: (id: string) => executions.destinationReject(id, { note: "Rejected from execution monitor" }),
    onSuccess: () => done("Destination rejected."),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const suspend = useMutation({
    mutationFn: (id: string) => executions.destinationSuspend(id, { note: "Suspended from execution monitor" }),
    onSuccess: () => done("Destination suspended."),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const reinstate = useMutation({
    mutationFn: (id: string) => executions.destinationReinstate(id),
    onSuccess: () => done("Destination returned to review."),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const expire = useMutation({
    mutationFn: (id: string) => executions.destinationExpire(id),
    onSuccess: () => done("Destination expired."),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const mutating = register.isPending || evidence.isPending || approve.isPending
    || reject.isPending || suspend.isPending || reinstate.isPending || expire.isPending || adminCancel.isPending;

  return (
    <>
      <PageHeader
        title="Execution monitor"
        description="Counts only. Resume text, answers, and credentials are not included."
        actions={
          <Button variant="secondary" size="sm" loading={fetching} onClick={refresh}>
            <RefreshCw className="h-4 w-4" aria-hidden /> Refresh
          </Button>
        }
      />
      <ConfirmDialog
        open={cancelTarget !== null}
        title="Cancel this execution?"
        confirmLabel="Cancel execution"
        danger
        loading={adminCancel.isPending}
        onClose={() => setCancelTarget(null)}
        onConfirm={() => { if (cancelTarget) adminCancel.mutate(cancelTarget.id); }}
        message={<p className="text-sm text-slate-600">Stops the run before submission when possible. Answers and credentials are not shown here.</p>}
      />
      <ConfirmDialog
        open={ask !== null}
        title={ask ? { evidence: "Record permission evidence", approve: "Approve this destination?", reject: "Reject this destination?", suspend: "Suspend this destination?", expire: "Expire this destination?" }[ask.kind] : ""}
        confirmLabel={ask?.kind === "evidence" ? "Save evidence" : ask ? ask.kind[0].toUpperCase() + ask.kind.slice(1) : "Confirm"}
        danger={ask !== null && ask.kind !== "evidence" && ask.kind !== "approve"}
        loading={mutating}
        onClose={() => setAsk(null)}
        onConfirm={() => {
          if (!ask) return;
          const settled = { onSettled: () => setAsk(null) };
          if (ask.kind === "evidence") evidence.mutate({ id: ask.id, reference });
          else if (ask.kind === "approve") approve.mutate(ask.id, settled);
          else if (ask.kind === "reject") reject.mutate(ask.id, settled);
          else if (ask.kind === "suspend") suspend.mutate(ask.id, settled);
          else expire.mutate(ask.id, settled);
        }}
        message={ask?.kind === "evidence" ? (
          <TextInput label="Terms or permission reference" value={reference} onChange={setReference} />
        ) : (
          <p className="text-sm text-slate-600">
            {ask?.kind === "approve"
              ? "Automatic applications can then run against this destination."
              : "Automatic applications to this destination stop straight away."}
          </p>
        )}
      />

      {monitor.error && !data ? <Alert kind="error">{errorMessage(monitor.error)}</Alert> : null}
      {monitor.isLoading ? <Spinner /> : null}

      {data ? (
        <>
          <h2 className="mb-3 text-base font-semibold text-slate-900">Pipeline</h2>
          <div className="mb-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard icon={<ListChecks className="h-4 w-4" aria-hidden />} label="Total" value={data.total} sub="All execution requests" />
            <StatCard icon={<Clock className="h-4 w-4" aria-hidden />} label="Queued" value={data.queued} sub="Waiting for a worker" />
            <StatCard icon={<Play className="h-4 w-4" aria-hidden />} label="Running" value={data.running} sub="In a browser right now" />
            <StatCard icon={<Hand className="h-4 w-4" aria-hidden />} label="Interventions" value={data.human_interventions} sub="Needs a person to step in" />
          </div>

          <h2 className="mb-3 text-base font-semibold text-slate-900">Outcomes</h2>
          <div className="mb-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            <StatCard icon={<ShieldCheck className="h-4 w-4" aria-hidden />} label="Employer confirmed" value={data.confirmed_submissions} sub="Confirmed by the employer" />
            <StatCard icon={<FlaskConical className="h-4 w-4" aria-hidden />} label="Simulated" value={data.simulated_confirmations ?? 0} sub="Mock confirmations, nothing sent" />
            <StatCard icon={<CircleHelp className="h-4 w-4" aria-hidden />} label="Uncertain" value={data.uncertain} sub="Outcome unknown, never retried" />
            <StatCard icon={<XCircle className="h-4 w-4" aria-hidden />} label="Failed" value={data.failed} sub="Did not go through" />
            <StatCard icon={<Ban className="h-4 w-4" aria-hidden />} label="Cancelled" value={data.cancelled} sub="Stopped before submission" />
            <StatCard icon={<Copy className="h-4 w-4" aria-hidden />} label="Duplicates prevented" value={data.duplicates_prevented} sub="Blocked repeat submissions" />
          </div>
        </>
      ) : null}

      <h2 className="mb-3 text-base font-semibold text-slate-900">Recent execution requests</h2>
      {requestRows.isLoading ? <Spinner /> : requestRows.error && !requestRows.data ? (
        <Alert kind="error">{errorMessage(requestRows.error)}</Alert>
      ) : requestRows.data && requestRows.data.total === 0 ? (
        <Card className="mb-8">
          <EmptyState icon={<ListChecks className="h-8 w-8" aria-hidden />} title="No execution requests yet">
            Requests appear here after a candidate authorizes submission.
          </EmptyState>
        </Card>
      ) : requestRows.data ? (
        <Card className="mb-8">
          <Table head={["Status", "Destination", "Candidate", "Simulated", "Updated", ""]} dim={requestRows.isFetching}>
            {requestRows.data.items.map((row) => (
              <tr key={row.id} className="hover:bg-slate-50/80">
                <Td><ExecutionBadge status={row.status} /></Td>
                <Td className="font-mono text-xs text-slate-700">{row.destination || "—"}</Td>
                <Td className="whitespace-nowrap">
                  <UserLink id={row.candidate_user_id} email={row.candidate_email || row.candidate_name || row.candidate_user_id} />
                </Td>
                <Td><Badge tone={row.simulated_confirmation ? "blue" : "slate"}>{row.simulated_confirmation ? "Yes" : "No"}</Badge></Td>
                <Td className="whitespace-nowrap text-slate-600">
                  <span title={formatDateTime(row.updated_at)}>{formatRelative(row.updated_at)}</span>
                </Td>
                <Td>
                  {canCancel(row) ? (
                    <Button size="sm" variant="danger" loading={mutating} onClick={() => setCancelTarget(row)}>Cancel</Button>
                  ) : row.cancel_requested ? (
                    <span className="text-xs text-slate-500">Cancel pending</span>
                  ) : null}
                </Td>
              </tr>
            ))}
          </Table>
          <Pagination page={requestRows.data.page} pageSize={requestRows.data.page_size} total={requestRows.data.total} onPage={setRequestsPage} />
        </Card>
      ) : null}

      <div className="grid gap-6 xl:grid-cols-3">
        <Card title="Runtime" className="xl:col-span-1">
          {workers.error && !runtime ? <Alert kind="error">{errorMessage(workers.error)}</Alert> : null}
          {workers.isLoading ? <Spinner /> : null}
          {runtime ? (
            <>
              <dl className="grid grid-cols-2 gap-4">
                <RuntimeFact label="Playwright runtime"><OnOff on={runtime.runtime_enabled} /></RuntimeFact>
                <RuntimeFact label="Browser workers"><OnOff on={runtime.browser_workers_enabled} /></RuntimeFact>
                <RuntimeFact label="Healthy workers">{runtime.healthy_workers}</RuntimeFact>
                <RuntimeFact label="Unhealthy workers">
                  <span className={runtime.unhealthy_workers > 0 ? "text-red-700" : undefined}>{runtime.unhealthy_workers}</span>
                </RuntimeFact>
                <RuntimeFact label="Active contexts">{runtime.active_contexts}</RuntimeFact>
                <RuntimeFact label="Submitted">{runtime.submitted}</RuntimeFact>
                <RuntimeFact label="Simulated confirmations">{runtime.simulated_confirmations}</RuntimeFact>
              </dl>
              <div className="mt-5 border-t border-slate-100 pt-4">
                <p className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">Workers</p>
                {runtime.workers.length === 0 ? (
                  <p className="text-sm text-slate-500">No browser workers have reported in.</p>
                ) : (
                  <ul className="divide-y divide-slate-100 text-sm">
                    {runtime.workers.map((worker) => (
                      <li key={worker.name} className="flex items-center justify-between gap-3 py-2">
                        <span className="min-w-0">
                          <span className="block truncate font-medium text-slate-900">{worker.name}</span>
                          <span className="block truncate text-xs text-slate-500">
                            {worker.browser_version || "Browser version unknown"}
                            {worker.failure_count > 0 ? ` · ${worker.failure_count} ${worker.failure_count === 1 ? "failure" : "failures"}` : ""}
                          </span>
                        </span>
                        <Badge tone={worker.state === "healthy" || worker.state === "idle" || worker.state === "busy" ? "green" : "amber"}>
                          {worker.state}
                        </Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          ) : null}
        </Card>

        <Card title="Destination registry" className="xl:col-span-2">
          <div className="mb-4 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
            <p className="text-sm font-medium text-slate-900">Register employer destination</p>
            <p className="mt-1 text-xs text-slate-600">{BLOCKED_REASON}</p>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <TextInput label="Host (required)" value={host} onChange={setHost} placeholder="careers.example.com" />
              <TextInput label="Display name" value={displayName} onChange={setDisplayName} placeholder="Example careers" />
              <TextInput label="Provider name" value={providerName} onChange={setProviderName} placeholder="Company" />
              <TextInput label="Terms reference" value={termsRef} onChange={setTermsRef} placeholder="Terms URL or policy id" />
            </div>
            <label className="mt-3 block text-sm">
              <span className="mb-1 block font-medium text-slate-700">Integration method</span>
              <select
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                value={method}
                onChange={(e) => setMethod(e.target.value as typeof method)}
              >
                {METHODS.map((m) => <option key={m} value={m}>{m}</option>)}
              </select>
            </label>
            <Button className="mt-4" loading={register.isPending} disabled={!host.trim()} onClick={() => register.mutate()}>
              Register destination
            </Button>
          </div>
          {destinations.error && !destinations.data ? <Alert kind="error">{errorMessage(destinations.error)}</Alert> : null}
          {destinations.isLoading ? <Spinner /> : null}
          {destinations.data && rows.length === 0 ? (
            <EmptyState icon={<Globe className="h-8 w-8" aria-hidden />} title="No destinations registered">
              Register one above: record evidence, then approve it.
            </EmptyState>
          ) : null}
          {rows.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[42rem] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    <th scope="col" className="py-2 pr-4">Host</th>
                    <th scope="col" className="py-2 pr-4">Integration</th>
                    <th scope="col" className="py-2 pr-4">Permission</th>
                    <th scope="col" className="py-2 pr-4">Enabled</th>
                    <th scope="col" className="py-2 pr-4">Credentials</th>
                    <th scope="col" className="py-2">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {rows.map((item) => {
                    const permission = item.permission_status || "unregistered";
                    return (
                      <tr key={item.id} className="align-top">
                        <td className="py-3 pr-4">
                          <span className="block font-medium text-slate-900">{item.host}</span>
                          <span className="block text-xs text-slate-500">
                            {item.capability}{item.mock_only ? " · mock only" : ""}
                          </span>
                        </td>
                        <td className="py-3 pr-4 text-slate-700">{item.integration_method || "Unspecified"}</td>
                        <td className="py-3 pr-4">
                          <Badge tone={permissionTone(permission)}>{permission}</Badge>
                          {item.provider_permission_verified ? (
                            <span className="mt-1 block text-xs text-emerald-700">Provider verified</span>
                          ) : item.operator_recorded ? (
                            <span className="mt-1 block text-xs text-slate-500">Operator recorded, not provider verified</span>
                          ) : null}
                        </td>
                        <td className="py-3 pr-4"><Badge tone={item.enabled ? "green" : "slate"}>{item.enabled ? "Yes" : "No"}</Badge></td>
                        <td className="py-3 pr-4"><Badge tone={item.credential_configured ? "blue" : "slate"}>{item.credential_configured ? "Configured" : "None"}</Badge></td>
                        <td className="py-3">
                          <div className="flex flex-wrap gap-1.5">
                            {permission === "pending_review" && (
                              <Button size="sm" variant="secondary" loading={mutating} onClick={() => { setReference(""); setAsk({ kind: "evidence", id: item.id }); }}>Record evidence</Button>
                            )}
                            {(permission === "operator_recorded" || permission === "provider_verified") && (
                              <Button size="sm" loading={mutating} onClick={() => setAsk({ kind: "approve", id: item.id })}>Approve</Button>
                            )}
                            {(permission === "pending_review" || permission === "operator_recorded" || permission === "provider_verified") && (
                              <Button size="sm" variant="danger" loading={mutating} onClick={() => setAsk({ kind: "reject", id: item.id })}>Reject</Button>
                            )}
                            {permission === "approved" && (
                              <>
                                <Button size="sm" variant="secondary" loading={mutating} onClick={() => setAsk({ kind: "suspend", id: item.id })}>Suspend</Button>
                                <Button size="sm" variant="danger" loading={mutating} onClick={() => setAsk({ kind: "expire", id: item.id })}>Expire</Button>
                              </>
                            )}
                            {(permission === "suspended" || permission === "expired" || permission === "rejected") && (
                              <Button size="sm" variant="secondary" loading={mutating} onClick={() => reinstate.mutate(item.id)}>Reinstate</Button>
                            )}
                            {permission === "unregistered" && <span className="text-xs text-slate-500">Register above first</span>}
                          </div>
                          {permission === "pending_review" && (
                            <p className="mt-1 text-xs text-slate-500">Record evidence before it can be approved.</p>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : null}
        </Card>
      </div>
    </>
  );
}
