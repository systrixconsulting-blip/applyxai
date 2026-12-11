import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, Spinner } from "../../components/ui";
import { TextInput } from "../../components/form";
import { errorMessage } from "../../services/api";
import { aiWorkforce } from "../../services/endpoints";

function workerStatusLabel(status?: string): string {
  if (status === "FUNCTIONAL_MOCK") return "Simulation only";
  if (status === "LIVE_INTEGRATED") return "Live";
  if (status === "DEFERRED") return "Deferred";
  return status || "registered";
}

function approvalLabel(actionType: string): string {
  const key = (actionType || "").toLowerCase();
  if (key.includes("signup") || key.includes("registration") || key.includes("account")) {
    return `${actionType} (mock registration unless live flags are on)`;
  }
  if (key.includes("application") || key.includes("submit") || key.includes("apply")) {
    return `${actionType} (mock submit unless live destination flags are on)`;
  }
  return actionType;
}

export function WorkforcePage() {
  const client = useQueryClient();
  const toast = useToast();
  const [objective, setObjective] = useState("");
  const [feedbackComment, setFeedbackComment] = useState("");

  const mode = useQuery({ queryKey: ["ai", "service-mode"], queryFn: () => aiWorkforce.serviceMode() });
  const enabled = Boolean(mode.data && mode.data.config.operating_mode !== "STANDARD");
  const overview = useQuery({ queryKey: ["ai", "workforce"], queryFn: () => aiWorkforce.overview(), enabled });
  const workers = useQuery({ queryKey: ["ai", "workers"], queryFn: () => aiWorkforce.workers(), enabled });
  const matrix = useQuery({ queryKey: ["ai", "portals-matrix"], queryFn: () => aiWorkforce.portalsMatrix(), enabled });
  const approvals = useQuery({ queryKey: ["ai", "approvals"], queryFn: () => aiWorkforce.approvals(), enabled });
  const quality = useQuery({ queryKey: ["ai", "quality"], queryFn: () => aiWorkforce.quality(), enabled });
  const feedback = useQuery({ queryKey: ["ai", "feedback"], queryFn: () => aiWorkforce.feedback(), enabled });

  const consent = useMutation({
    mutationFn: (granted: boolean) => aiWorkforce.consent(granted),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["ai"] });
      toast.success("Consent updated.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const createGoal = useMutation({
    mutationFn: () => aiWorkforce.createGoal(objective.trim()),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["ai", "workforce"] });
      toast.success("Career objective submitted.");
      setObjective("");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const approve = useMutation({
    mutationFn: (id: string) => aiWorkforce.approveTask(id, true),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["ai"] });
      toast.success("Approval recorded.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const sendFeedback = useMutation({
    mutationFn: () => aiWorkforce.postFeedback({ feedback_kind: "satisfaction", rating: 4, comment: feedbackComment }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["ai", "feedback"] });
      toast.success("Feedback saved.");
      setFeedbackComment("");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (mode.isLoading) return <Spinner />;
  if (mode.isError) return <Alert kind="error">{errorMessage(mode.error)}</Alert>;
  const cfg = mode.data?.config;
  if (!cfg) return <EmptyState title="Service mode unavailable" />;

  if (cfg.operating_mode === "STANDARD") {
    return (
      <Card title="AI workforce">
        <p className="text-sm text-slate-600">
          You are on the existing ApplyX AI experience (STANDARD). Your Internal Agent can assign HYBRID or WORKFORCE assistance when eligible.
        </p>
        <div className="mt-3"><Badge>STANDARD</Badge></div>
      </Card>
    );
  }

  const workerRows = (workers.data?.items?.length ? workers.data.items : overview.data?.workers || []).map((w) => ({
    worker_key: w.worker_key,
    display_name: w.display_name,
    implementation_status: w.implementation_status,
    role_summary: "role_summary" in w ? (w as { role_summary?: string }).role_summary : undefined,
  }));

  const mockPortals = matrix.data?.mock_portals
    ?? matrix.data?.mock_hosts
    ?? (Array.isArray(matrix.data?.items) ? matrix.data?.items : undefined);
  const deferred = matrix.data?.external_destinations ?? matrix.data?.deferred_external;

  return (
    <div className="space-y-4">
      <Card title="Workforce workspace">
        <div className="flex flex-wrap items-center gap-2">
          <Badge>{cfg.operating_mode}</Badge>
          <Badge>{cfg.consent_state}</Badge>
          <Badge>
            {String(mode.data?.ai_execution?.distinguisher || "DETERMINISTIC_MOCK")}
          </Badge>
          {cfg.execution_paused ? <Badge>PAUSED</Badge> : null}
          {Number(cfg.candidate_budget_usd_monthly || 0) <= 0 && mode.data?.ai_execution?.live_flag ? (
            <Badge>BUDGET EXHAUSTED</Badge>
          ) : null}
          {mode.data?.ai_execution?.workforce_compatible === false ? <Badge>PROVIDER UNAVAILABLE</Badge> : null}
          {mode.data?.flags?.enable_ai_workforce === false ? <Badge>WORKFORCE OFF</Badge> : null}
          <span className="text-sm text-slate-500">Revision {cfg.config_revision}</span>
        </div>
        <p className="mt-2 text-sm text-slate-600">
          Only persisted backend activity is shown.
          {mode.data?.ai_execution?.distinguisher === "ACTUAL_OPENAI"
            ? " AI replies use the administrator-configured OpenAI provider."
            : mode.data?.ai_execution?.distinguisher === "TEST_FIXTURE"
              ? " AI uses controlled test fixtures (not live OpenAI)."
              : " AI planning/conversation currently uses deterministic mock fixtures (not live OpenAI)."}
          {" "}Candidate budget: ${Number(cfg.candidate_budget_usd_monthly || 0).toFixed(2)}.
        </p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button size="sm" onClick={() => consent.mutate(true)} disabled={consent.isPending || cfg.consent_state === "granted"}>
            Grant consent
          </Button>
          <Button size="sm" variant="secondary" onClick={() => consent.mutate(false)} disabled={consent.isPending}>
            Decline workforce
          </Button>
        </div>
      </Card>

      <Card title="Career objective">
        <TextInput label="What are you aiming for?" value={objective} onChange={setObjective} />
        <div className="mt-3">
          <Button onClick={() => createGoal.mutate()} disabled={createGoal.isPending || objective.trim().length < 3}>
            Ask Career Analyst
          </Button>
        </div>
      </Card>

      <Card title="Approval centre">
        {approvals.isLoading ? <Spinner /> : null}
        <ul className="space-y-2 text-sm">
          {(overview.data?.tasks || [])
            .filter((t) => t.status === "WAITING_FOR_APPROVAL")
            .map((t) => (
              <li key={t.id} className="flex flex-wrap items-center justify-between gap-2">
                <span>{approvalLabel(t.task_type)} awaiting approval</span>
                <Button size="sm" onClick={() => approve.mutate(t.id)} disabled={approve.isPending}>Approve</Button>
              </li>
            ))}
          {(approvals.data?.items || []).map((a) => (
            <li key={a.id}>{approvalLabel(a.action_type)} — {a.status}</li>
          ))}
          {(overview.data?.tasks || []).every((t) => t.status !== "WAITING_FOR_APPROVAL")
            && (approvals.data?.items || []).length === 0 ? (
            <li className="text-slate-500">No approvals yet.</li>
          ) : null}
        </ul>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Assigned workers">
          <ul className="space-y-2 text-sm">
            {workerRows.map((w) => (
              <li key={w.worker_key}>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium">{w.display_name}</span>
                  <Badge>{workerStatusLabel(w.implementation_status)}</Badge>
                </div>
                {w.role_summary ? <p className="text-slate-500">{w.role_summary}</p> : null}
              </li>
            ))}
            {workerRows.length === 0 ? <li className="text-slate-500">No workers listed.</li> : null}
          </ul>
        </Card>
        <Card title="Quality findings">
          <ul className="space-y-1 text-sm">
            {(quality.data?.items || []).length === 0 ? <li className="text-slate-500">None yet.</li> : null}
            {(quality.data?.items || []).map((q) => (
              <li key={q.id}>{q.stage}: {q.decision}{q.blocking ? " (blocking)" : ""}</li>
            ))}
          </ul>
        </Card>
      </div>

      <Card title="Portal matrix">
        {matrix.isLoading ? <Spinner /> : matrix.isError ? (
          <p className="text-sm text-slate-500">Portal matrix unavailable in this mode.</p>
        ) : (
          <div className="space-y-3 text-sm">
            <p className="text-slate-600">
              Mock hosts are simulation-certified. External destinations stay deferred until live flags and evidence packs are approved.
              {matrix.data?.live_certification ? ` Live certification: ${String(matrix.data.live_certification)}.` : ""}
            </p>
            <div>
              <p className="font-medium text-slate-800">Mock / simulation</p>
              <ul className="mt-1 list-disc pl-5 text-slate-600">
                {Array.isArray(mockPortals) && mockPortals.length > 0 ? (
                  mockPortals.slice(0, 12).map((row, idx) => {
                    if (typeof row === "string") return <li key={row}>{row}</li>;
                    const host = (row as { host?: string; portal_key?: string }).host
                      || (row as { portal_key?: string }).portal_key
                      || `portal-${idx}`;
                    const status = (row as { status?: string; capability?: string }).status
                      || (row as { capability?: string }).capability
                      || "mock";
                    return <li key={host}>{host} — {status}</li>;
                  })
                ) : (
                  <li>No mock portals listed.</li>
                )}
              </ul>
            </div>
            <div>
              <p className="font-medium text-slate-800">External (deferred)</p>
              <ul className="mt-1 list-disc pl-5 text-slate-600">
                {Array.isArray(deferred) && deferred.length > 0 ? (
                  deferred.slice(0, 12).map((row, idx) => {
                    if (typeof row === "string") return <li key={row}>{row}</li>;
                    const host = (row as { host?: string; portal_key?: string }).host
                      || (row as { portal_key?: string }).portal_key
                      || `external-${idx}`;
                    return <li key={host}>{host}</li>;
                  })
                ) : (
                  <li>No deferred external destinations listed.</li>
                )}
              </ul>
            </div>
          </div>
        )}
      </Card>

      <Card title="Workflows & activity">
        <ul className="space-y-1 text-sm">
          {(overview.data?.workflows || []).map((w) => (
            <li key={w.id}>{w.goal_summary || w.template_key} — {w.status}</li>
          ))}
          {(overview.data?.tasks || []).map((t) => (
            <li key={t.id}>{t.task_type}: {t.status}</li>
          ))}
          {(overview.data?.workflows || []).length === 0 && (overview.data?.tasks || []).length === 0 ? (
            <li className="text-slate-500">No workflows yet.</li>
          ) : null}
        </ul>
      </Card>

      <Card title="Feedback">
        <TextInput label="How is the workforce helping?" value={feedbackComment} onChange={setFeedbackComment} />
        <div className="mt-3">
          <Button size="sm" onClick={() => sendFeedback.mutate()} disabled={sendFeedback.isPending || feedbackComment.trim().length < 2}>
            Save feedback
          </Button>
        </div>
        <ul className="mt-3 space-y-1 text-sm">
          {(feedback.data?.items || []).map((f) => (
            <li key={f.id}>{f.feedback_kind}: {f.rating}/5 — {f.comment}</li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
