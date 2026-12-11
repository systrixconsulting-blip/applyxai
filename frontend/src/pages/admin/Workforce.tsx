import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, Spinner } from "../../components/ui";
import { TextInput } from "../../components/form";
import { errorMessage } from "../../services/api";
import { adminWorkforce } from "../../services/endpoints";

export function AdminWorkforcePage() {
  const client = useQueryClient();
  const toast = useToast();
  const [reason, setReason] = useState("Emergency operational suspension");

  const control = useQuery({ queryKey: ["admin", "workforce", "control"], queryFn: () => adminWorkforce.control() });
  const registry = useQuery({ queryKey: ["admin", "workforce", "registry"], queryFn: () => adminWorkforce.registry() });
  const monitor = useQuery({ queryKey: ["admin", "workforce", "monitor"], queryFn: () => adminWorkforce.monitor() });
  const usage = useQuery({ queryKey: ["admin", "workforce", "usage"], queryFn: () => adminWorkforce.usage() });

  const suspend = useMutation({
    mutationFn: (suspended: boolean) => adminWorkforce.suspend(suspended, reason),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["admin", "workforce"] });
      toast.success("Workforce control updated.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const providerTest = useMutation({
    mutationFn: () => adminWorkforce.providerTest(false),
    onSuccess: (data) => {
      void client.invalidateQueries({ queryKey: ["admin", "workforce"] });
      toast.success(`Provider test: ${data.mode} (${data.billable ? "billable" : "non-billable"})`);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (control.isLoading || registry.isLoading || monitor.isLoading) return <Spinner />;
  if (control.isError) return <Alert kind="error">{errorMessage(control.error)}</Alert>;

  const suspended = Boolean(control.data?.emergency_suspended || monitor.data?.emergency_suspended);
  const flags = control.data?.flags || monitor.data?.flags || {};
  const provider = control.data?.provider || usage.data?.provider || monitor.data?.provider;
  type UsageBlock = {
    month_spend_usd?: number;
    open_reservations_usd?: number;
    global_budget_usd_monthly?: number;
    remaining_budget_usd?: number;
    recent?: { id: string; mode: string; provider: string; model: string; cost_usd: number; billable: boolean }[];
  };
  const usageBlock: UsageBlock = (control.data?.usage || usage.data?.usage || monitor.data?.usage || {}) as UsageBlock;
  const recentUsage = usageBlock.recent || [];

  return (
    <div className="space-y-4">
      <Card title="AI workforce control centre">
        <div className="flex flex-wrap items-center gap-2">
          <Badge>{suspended ? "SUSPENDED" : "ACTIVE"}</Badge>
          <Badge>{String(provider?.execution_mode || "BLOCKED")}</Badge>
          <span className="text-sm text-slate-500">Existing STANDARD services remain available when suspended.</span>
        </div>
        <div className="mt-3 max-w-xl">
          <TextInput label="Suspension reason" value={reason} onChange={setReason} />
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button size="sm" variant="danger" onClick={() => suspend.mutate(true)} disabled={suspend.isPending || suspended}>
            Emergency suspend
          </Button>
          <Button size="sm" variant="secondary" onClick={() => suspend.mutate(false)} disabled={suspend.isPending || !suspended}>
            Resume workforce
          </Button>
          <Button size="sm" variant="secondary" onClick={() => providerTest.mutate()} disabled={providerTest.isPending}>
            Non-billable provider test
          </Button>
        </div>
        <p className="mt-2 text-xs text-slate-500">
          Billable LIVE tests require owner-authorized budget and live flags — not enabled from this button.
        </p>
      </Card>

      <div className="grid gap-4 md:grid-cols-3">
        <Card title="Provider status">
          <ul className="text-sm space-y-1">
            <li>Mode: {String(provider?.execution_mode || "—")}</li>
            <li>Platform: {String(provider?.platform_provider || "—")} {provider?.platform_ai_configured ? "(key set)" : "(no key)"}</li>
            <li>Model: {String(provider?.platform_model || "—")}</li>
            <li>Compatible: {provider?.workforce_compatible ? "yes" : "no"}</li>
            <li>Live flag: {provider?.live_flag ? "on" : "off"}</li>
            <li>External actions unlocked by LIVE AI: no</li>
          </ul>
        </Card>
        <Card title="Budget & usage">
          <ul className="text-sm space-y-1">
            <li>Global budget: ${Number(usageBlock?.global_budget_usd_monthly ?? flags.budget_usd_monthly ?? 0).toFixed(2)}</li>
            <li>Month spend: ${Number(usageBlock?.month_spend_usd ?? 0).toFixed(4)}</li>
            <li>Open reservations: ${Number(usageBlock?.open_reservations_usd ?? 0).toFixed(4)}</li>
            <li>Remaining: ${Number(usageBlock?.remaining_budget_usd ?? 0).toFixed(4)}</li>
            <li>Recent calls: {recentUsage.length}</li>
          </ul>
        </Card>
        <Card title="Feature flags">
          <ul className="text-sm space-y-1">
            <li>Workforce: {flags.enable_ai_workforce ? "on" : "off"}</li>
            <li>Live provider: {flags.live_provider_enabled ? "on" : "off"}</li>
            <li>Schedules: {flags.schedules_enabled ? "on" : "off"}</li>
            <li>Portal create: {flags.portal_account_creation_enabled ? "on" : "off"}</li>
            <li>Outbound email: {flags.outbound_email_enabled ? "on" : "off"}</li>
            <li>Monetization checkout: {flags.monetization_checkout_v2 ? "on" : "off"}</li>
          </ul>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card title="Mode distribution">
          <ul className="text-sm space-y-1">
            {Object.entries(monitor.data?.mode_distribution || {}).map(([k, v]) => (
              <li key={k}>{k}: {v}</li>
            ))}
            {Object.keys(monitor.data?.mode_distribution || {}).length === 0 ? <li className="text-slate-500">No assignments yet.</li> : null}
          </ul>
        </Card>
        <Card title="Task queue">
          <ul className="text-sm space-y-1">
            {Object.entries(monitor.data?.task_statuses || {}).map(([k, v]) => (
              <li key={k}>{k}: {v}</li>
            ))}
            <li>Workflows: {monitor.data?.workflow_count ?? 0}</li>
            <li>Open ledger claims: {monitor.data?.open_ledger_claims ?? 0}</li>
          </ul>
        </Card>
        <Card title="Failed tasks">
          <ul className="text-sm space-y-1">
            {(monitor.data?.failed_tasks || []).length === 0 ? <li className="text-slate-500">None</li> : null}
            {(monitor.data?.failed_tasks || []).map((t) => (
              <li key={t.id}>{t.task_type}: {t.error_code}</li>
            ))}
          </ul>
        </Card>
      </div>

      <Card title="Recent provider usage">
        <ul className="text-sm space-y-1">
          {recentUsage.slice(0, 12).map((r) => (
            <li key={r.id}>
              {r.mode}/{r.provider} · {r.model} · ${Number(r.cost_usd).toFixed(4)} · {r.billable ? "billable" : "non-billable"}
            </li>
          ))}
          {recentUsage.length === 0 ? <li className="text-slate-500">No usage recorded this month.</li> : null}
        </ul>
      </Card>

      <Card title="Worker registry">
        <ul className="space-y-2 text-sm">
          {(registry.data?.items || []).map((w) => (
            <li key={w.worker_key} className="flex flex-wrap items-center gap-2">
              <span className="font-medium text-slate-800">{w.display_name}</span>
              <span className="text-slate-400">({w.worker_key})</span>
              <Badge tone="slate">{w.implementation_status || "REGISTRY_ONLY"}</Badge>
            </li>
          ))}
          {(registry.data?.items || []).length === 0 ? <li className="text-slate-500">Workforce flag disabled or empty registry.</li> : null}
        </ul>
      </Card>
    </div>
  );
}
