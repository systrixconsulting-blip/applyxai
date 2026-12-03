import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, EmptyState, PageHeader, Spinner, buttonClass } from "../../components/ui";
import { errorMessage } from "../../services/api";
import {
  AUTHORIZATION_STATEMENT, executions, preparations, type ExecutionAuthorization, type PreparationDetail,
} from "../../services/endpoints";

export function ExecutionsPage() {
  const queryClient = useQueryClient();
  const [authorization, setAuthorization] = useState<ExecutionAuthorization | null>(null);
  const [error, setError] = useState("");
  const list = useQuery({ queryKey: ["executions"], queryFn: executions.list });
  const prepared = useQuery({ queryKey: ["preparations"], queryFn: preparations.list });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["executions"] });
  const run = useMutation({
    mutationFn: (action: () => Promise<unknown>) => action(),
    onSuccess: () => { setError(""); refresh(); },
    onError: (reason) => setError(errorMessage(reason)),
  });
  const approved = (prepared.data?.items ?? []).filter((item) => item.status === "agent_approved");
  return (
    <div>
      <PageHeader title="Submission authorization" description="Approval of a preparation does not authorize submission. This screen uses a mock destination only." />
      {error ? <Alert kind="error">{error}</Alert> : null}
      {prepared.isLoading ? <Spinner /> : null}
      <ul className="mt-4 space-y-2">
        {approved.map((item) => (
          <li key={item.id} className="rounded border border-slate-200 p-3 text-sm">
            <div>{item.job_title} · version {item.version} · not submitted</div>
            <button className={`${buttonClass("primary")} mt-2`} type="button" onClick={() => run.mutate(async () => {
              const resumeId = (item as PreparationDetail).customized_resume?.customized_resume_id;
              if (!resumeId) throw new Error("No approved resume is linked.");
              setAuthorization(await executions.begin(item.id, resumeId));
            })}>Review authorization</button>
          </li>
        ))}
      </ul>
      {!approved.length && !prepared.isLoading ? <EmptyState title="No approved preparations">An Internal Agent approval is required before authorization.</EmptyState> : null}
      {authorization ? (
        <section className="mt-6 rounded border border-slate-200 p-4 text-sm">
          <h2 className="text-base font-semibold">This authorization applies only to this application</h2>
          <p className="mt-2">{authorization.employer_name} · {authorization.job_title} · {authorization.job_location}</p>
          <p>Destination: {authorization.destination_url}</p>
          <p>Integration: {authorization.integration_method || "local_mock"}. Permission: {authorization.permission_status || "unregistered"}.</p>
          <p>Information that can be shared: {(authorization.data_categories || []).filter(Boolean).join(", ") || "job and approved resume"}.</p>
          <p>Resume: {authorization.resume_name}</p>
          <p>Mode: {authorization.mode}. Human assistance: {authorization.human_assistance ? "yes" : "no"}.</p>
          <p>Expires: {authorization.expires_at}</p>
          <p>Shared: {authorization.shared.join(", ")}</p>
          <ul className="mt-2 list-disc pl-5">
            {authorization.answers.filter((item) => item.answer).map((item) => <li key={item.key}>{item.question}: {item.answer}</li>)}
          </ul>
          <p className="mt-3">{AUTHORIZATION_STATEMENT}</p>
          <div className="mt-3 flex gap-2">
            <button className={buttonClass("primary")} type="button" onClick={() => run.mutate(async () => {
              const granted = await executions.grant(authorization.id, AUTHORIZATION_STATEMENT);
              setAuthorization(granted);
              const request = await executions.requestExecution(granted.id);
              await executions.mockRun(request.id, "success");
            })}>Authorize and run mock execution</button>
            <button className={buttonClass("secondary")} type="button" onClick={() => run.mutate(() => executions.revoke(authorization.id))}>Revoke</button>
          </div>
        </section>
      ) : null}
      <h2 className="mt-6 text-base font-semibold">Execution progress</h2>
      <ul className="mt-2 space-y-2 text-sm">
        {(list.data?.items ?? []).map((item) => (
          <li key={item.id} className="rounded border border-slate-200 p-3">
            {item.job_title} · {item.status} · submitted: {item.submitted ? "yes" : "no"}
            {item.simulated_confirmation ? " · simulated mock confirmation" : ""}
            {item.confirmation_ref ? ` · confirmation ${item.confirmation_ref}` : ""}
            {item.outcome_uncertain ? " · outcome uncertain, no automatic retry" : ""}
            {["queued", "claimed", "browser_starting", "context_created"].includes(item.status) ? (
              <button className={`${buttonClass("secondary")} ml-2`} type="button" onClick={() => run.mutate(() => executions.cancel(item.id))}>Cancel</button>
            ) : null}
            <ul className="mt-2 list-disc pl-5">
              {(item.events ?? []).map((event, index) => (
                <li key={`${item.id}-${index}`}>{event.from_status} to {event.to_status} · {event.reason} · {event.actor_type || "system"}</li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function InternalExecutionsPage() {
  const queryClient = useQueryClient();
  const list = useQuery({ queryKey: ["staff-executions"], queryFn: executions.staffList });
  const cancel = useMutation({
    mutationFn: (id: string) => executions.staffCancel(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["staff-executions"] }),
  });
  return (
    <div>
      <PageHeader title="Execution queue" description="Assigned candidates only. Answers and credentials are not shown." />
      {list.isError ? <Alert kind="error">{errorMessage(list.error)}</Alert> : null}
      {cancel.isError ? <Alert kind="error">{errorMessage(cancel.error)}</Alert> : null}
      {list.isLoading ? <Spinner /> : null}
      <ul className="mt-4 space-y-2 text-sm">
        {(list.data?.items ?? []).map((item) => (
          <li key={item.id} className="rounded border border-slate-200 p-3">
            {item.employer_name} · {item.job_title} · version {item.version} · {item.status}
            {item.simulated_confirmation ? " · simulated mock confirmation" : ""}
            {item.outcome_uncertain ? " · outcome uncertain, no automatic retry" : ""}
            {["queued", "claimed", "browser_starting", "context_created", "navigating", "executing", "human_intervention_required"].includes(item.status) ? (
              <button className={`${buttonClass("secondary")} ml-2`} type="button" onClick={() => cancel.mutate(item.id)}>Cancel</button>
            ) : null}
          </li>
        ))}
      </ul>
      {!list.isLoading && !(list.data?.items ?? []).length ? <EmptyState title="No assigned executions">Executions appear after a candidate authorizes a mock submission.</EmptyState> : null}
    </div>
  );
}

export function AdminExecutionsPage() {
  const monitor = useQuery({ queryKey: ["execution-monitor"], queryFn: executions.monitoring });
  const workers = useQuery({ queryKey: ["execution-workers"], queryFn: executions.workers });
  const destinations = useQuery({ queryKey: ["execution-destinations"], queryFn: executions.destinations });
  const data = monitor.data;
  return (
    <div>
      <PageHeader title="Execution monitor" description="Counts only. Resume text, answers, and credentials are not included." />
      {monitor.isLoading ? <Spinner /> : null}
      {data ? (
        <dl className="mt-4 grid grid-cols-2 gap-3 text-sm md:grid-cols-4">
          {[
            ["Total", data.total], ["Queued", data.queued], ["Running", data.running],
            ["Interventions", data.human_interventions], ["Simulated", data.simulated_confirmations ?? 0],
            ["Employer confirmed", data.confirmed_submissions],
            ["Uncertain", data.uncertain], ["Cancelled", data.cancelled], ["Failed", data.failed],
            ["Duplicates prevented", data.duplicates_prevented],
          ].map(([label, value]) => (
            <div key={String(label)} className="rounded border border-slate-200 p-3"><dt>{label}</dt><dd className="text-xl">{value}</dd></div>
          ))}
        </dl>
      ) : null}
      {workers.data ? (
        <p className="mt-4 text-sm">
          Playwright runtime: {workers.data.runtime_enabled ? "on" : "off"}. Browser workers: {workers.data.browser_workers_enabled ? "on" : "off"}.
          Healthy workers: {workers.data.healthy_workers}. Contexts: {workers.data.active_contexts}. Simulated confirmations: {workers.data.simulated_confirmations}.
        </p>
      ) : null}
      <h2 className="mt-6 text-base font-semibold">Destination registry</h2>
      <ul className="mt-2 space-y-1 text-sm">
        {(destinations.data?.items ?? []).map((item) => (
          <li key={item.id}>
            {item.host} · {item.integration_method || "unspecified"} · {item.capability} · permission: {item.permission_status || "unregistered"}
            {item.provider_permission_verified ? " · provider verified" : ""}
            {item.operator_recorded ? " · operator recorded, not provider verified" : ""}
            · enabled: {item.enabled ? "yes" : "no"} · credentials: {item.credential_configured ? "configured" : "none"}
          </li>
        ))}
      </ul>
    </div>
  );
}
