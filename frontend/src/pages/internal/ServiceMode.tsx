import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, Spinner } from "../../components/ui";
import { TextInput } from "../../components/form";
import { errorMessage } from "../../services/api";
import { staff } from "../../services/endpoints";

const MODES = ["STANDARD", "HYBRID", "WORKFORCE"] as const;
const HYBRID_DEFAULT = ["career_analyst", "resume_specialist", "quality_control"];

export function ServiceModePanel({ candidateId }: { candidateId: string }) {
  const client = useQueryClient();
  const toast = useToast();
  const [mode, setMode] = useState<(typeof MODES)[number]>("STANDARD");
  const [reason, setReason] = useState("");
  const [workers, setWorkers] = useState(HYBRID_DEFAULT.join(", "));
  const [budget, setBudget] = useState("0");

  const query = useQuery({
    queryKey: ["staff", "candidate", candidateId, "service-mode"],
    queryFn: () => staff.serviceMode(candidateId),
  });

  const assign = useMutation({
    mutationFn: () =>
      staff.assignServiceMode(candidateId, {
        operating_mode: mode,
        reason,
        enabled_workers: mode === "HYBRID" ? workers.split(",").map((w) => w.trim()).filter(Boolean) : undefined,
        candidate_budget_usd_monthly: Number(budget) || 0,
      }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "service-mode"] });
      toast.success("Operating mode updated.");
      setReason("");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const pause = useMutation({
    mutationFn: (paused: boolean) => staff.pauseServiceMode(candidateId, paused),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["staff", "candidate", candidateId, "service-mode"] });
      toast.success("Execution state updated.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (query.isLoading) return <Spinner />;
  if (query.isError) return <Alert kind="error">{errorMessage(query.error)}</Alert>;
  const data = query.data as {
    config: {
      operating_mode: string;
      consent_state: string;
      execution_paused?: boolean;
      config_revision: number;
      candidate_budget_usd_monthly?: number;
    };
    history: { id: string; previous_mode: string; new_mode: string; reason: string }[];
    pending_approvals: { id: string; action_type: string; status: string }[];
    quality_findings: { id: string; decision: string; stage: string }[];
    portal_readiness: { id: string; portal_key: string; account_state: string; mock: boolean }[];
    worker_activity: { id: string; task_type: string; status: string }[];
    provider?: { execution_mode?: string; live_flag?: boolean; workforce_compatible?: boolean; global_budget_usd_monthly?: number };
    usage?: { month_spend_usd?: number; remaining_budget_usd?: number; recent?: unknown[] };
    budget_policy?: { candidate_budget_usd_monthly?: number; global_budget_usd_monthly?: number; note?: string };
  } | undefined;
  if (!data) return <EmptyState title="No service configuration" />;

  const cfg = data.config;
  const globalCap = Number(data.budget_policy?.global_budget_usd_monthly ?? data.provider?.global_budget_usd_monthly ?? 0);

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-center gap-3">
          <h3 className="text-lg font-semibold">Candidate Service Management</h3>
          <Badge>{cfg.operating_mode}</Badge>
          <Badge>{cfg.consent_state}</Badge>
          {cfg.execution_paused ? <Badge>Paused</Badge> : null}
          <Badge>{String(data.provider?.execution_mode || "BLOCKED")}</Badge>
          <span className="text-sm text-muted">Revision {cfg.config_revision}</span>
        </div>
        <p className="mt-2 text-sm text-muted">
          Internal Agents assign STANDARD, HYBRID, or WORKFORCE. Candidate consent is separate and still required for AI execution.
          Live OpenAI requires administrator global budget and live flag — IAs cannot enable global live access.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button size="sm" variant="secondary" onClick={() => pause.mutate(!cfg.execution_paused)} disabled={pause.isPending}>
            {cfg.execution_paused ? "Resume workforce" : "Pause workforce"}
          </Button>
        </div>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h4 className="font-medium">Provider & budget</h4>
          <ul className="mt-2 space-y-1 text-sm">
            <li>Provider mode: {String(data.provider?.execution_mode || "—")}</li>
            <li>Live flag: {data.provider?.live_flag ? "on" : "off"}</li>
            <li>Compatible: {data.provider?.workforce_compatible ? "yes" : "no"}</li>
            <li>Candidate budget: ${Number(cfg.candidate_budget_usd_monthly || 0).toFixed(2)}</li>
            <li>Global ceiling: ${globalCap.toFixed(2)}</li>
            <li>Candidate month spend: ${Number(data.usage?.month_spend_usd || 0).toFixed(4)}</li>
            <li>Global remaining: ${Number(data.usage?.remaining_budget_usd || 0).toFixed(4)}</li>
          </ul>
          {data.budget_policy?.note ? <p className="mt-2 text-xs text-muted">{data.budget_policy.note}</p> : null}
        </Card>
        <Card>
          <h4 className="font-medium">Assign operating mode</h4>
          <div className="mt-3 grid gap-3">
            <label className="text-sm">
              Mode
              <select className="mt-1 w-full rounded border px-2 py-2" value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}>
                {MODES.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </label>
            <TextInput label="Reason" value={reason} onChange={setReason} placeholder="Why this mode?" />
            <TextInput
              label={`Candidate monthly AI budget (USD, max ${globalCap.toFixed(2)})`}
              value={budget}
              onChange={setBudget}
              placeholder="0"
            />
            {mode === "HYBRID" ? (
              <TextInput
                label="Enabled workers (comma-separated)"
                value={workers}
                onChange={setWorkers}
                placeholder="career_analyst, resume_specialist"
              />
            ) : null}
          </div>
          <div className="mt-3">
            <Button onClick={() => assign.mutate()} disabled={assign.isPending || reason.trim().length < 3}>
              Apply assignment
            </Button>
          </div>
        </Card>
      </div>

      <Card>
        <h4 className="font-medium">Assignment history</h4>
        <ul className="mt-2 space-y-1 text-sm">
          {data.history.length === 0 ? <li className="text-muted">No history yet.</li> : null}
          {data.history.map((h) => (
            <li key={h.id}>{h.previous_mode} → {h.new_mode}: {h.reason}</li>
          ))}
        </ul>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h4 className="font-medium">Pending approvals</h4>
          <ul className="mt-2 space-y-1 text-sm">
            {data.pending_approvals.length === 0 ? <li className="text-muted">None</li> : null}
            {data.pending_approvals.map((a) => <li key={a.id}>{a.action_type} ({a.status})</li>)}
          </ul>
        </Card>
        <Card>
          <h4 className="font-medium">Worker activity</h4>
          <ul className="mt-2 space-y-1 text-sm">
            {data.worker_activity.length === 0 ? <li className="text-muted">None</li> : null}
            {data.worker_activity.slice(0, 12).map((t) => <li key={t.id}>{t.task_type}: {t.status}</li>)}
          </ul>
        </Card>
      </div>
    </div>
  );
}
