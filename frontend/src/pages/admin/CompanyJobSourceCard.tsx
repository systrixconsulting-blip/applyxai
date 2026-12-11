import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2 } from "lucide-react";
import { useEffect, useState } from "react";
import { ApplyInstructionsStepEditor } from "../../components/ApplyInstructionsGuide";
import { TextArea, TextInput } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, Spinner } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { admin, adminJobSources, type JobSourceRow } from "../../services/endpoints";
import type { AdminCompanyDetail, JobSourceApplyInstructions } from "../../types";

function formatJobSourceError(raw: string): string {
  const text = raw.trim();
  if (!text) return "An unknown error occurred while checking this source.";
  const lower = text.toLowerCase();
  if (lower.includes("timeout") || lower.includes("exceeded")) {
    return "Could not open this career site in time. The site was slow, unreachable, or blocked the browser.";
  }
  if (
    lower.includes("target page, context or browser has been closed")
    || lower.includes("browser has been closed")
    || lower.includes("target closed")
  ) {
    return "The browser session closed while opening this career site. Run discovery again to retry.";
  }
  if (lower.includes("blocked by site protection") || lower.includes("login wall")) {
    return "This career site blocked automated access or requires a signed-in account.";
  }
  if (lower.includes("net::err_") || lower.includes("name_not_resolved") || lower.includes("err_connection")) {
    return "Could not reach this career site. Check the URL or try again later.";
  }
  const firstLine = text.split(/\r?\n/)[0]?.trim() || text;
  return firstLine.length > 180 ? `${firstLine.slice(0, 177)}…` : firstLine;
}

function emptyInstr(): JobSourceApplyInstructions {
  return {
    summary: "",
    steps: [],
    login_required_to_search: false,
    login_required_to_apply: true,
    apply_modes: ["manual"],
    notes: "",
  };
}

function asSourceRow(source: NonNullable<AdminCompanyDetail["job_source"]>): JobSourceRow {
  return {
    key: source.key,
    name: source.name,
    access_method: source.access_method || "browser_search",
    permission_status: "operator_recorded",
    authorization_status: source.authorization_status || "approved",
    permission_basis: "",
    terms_reference: "",
    authorized_url: source.authorized_url || "",
    website_url: source.website_url,
    career_page_url: source.career_page_url,
    review_due_at: null,
    suspension_reason: source.suspension_reason || "",
    robots_decision: "unchecked",
    enabled: source.enabled,
    capabilities: {},
    settings: {},
    apply_instructions: source.apply_instructions,
    credential_configured: false,
    last_success_at: source.last_success_at || null,
    last_failure_at: null,
    last_error: source.last_error || "",
    discovered_count: source.discovered_count ?? 0,
    duplicate_count: source.duplicate_count ?? 0,
    failure_count: source.failure_count ?? 0,
    crawl_tier: source.crawl_tier,
    crawl_status: source.crawl_status,
    crawl_priority: source.crawl_priority,
    crawl_interval_hours: source.crawl_interval_hours,
    crawl_started_at: source.crawl_started_at,
    next_crawl_at: source.next_crawl_at,
    admin_verified: source.admin_verified,
    verified_company: source.verified_company,
    company_name: source.company_name,
  };
}

export function CompanyApplyInstructionsModal({
  companyName,
  sourceKey,
  applyInstructions,
  open,
  onClose,
}: {
  companyName: string;
  sourceKey: string | null | undefined;
  applyInstructions?: JobSourceApplyInstructions | null;
  open: boolean;
  onClose: () => void;
}) {
  const client = useQueryClient();
  const toast = useToast();
  const [instr, setInstr] = useState<JobSourceApplyInstructions>(emptyInstr);
  const [instrSteps, setInstrSteps] = useState<string[]>([""]);

  useEffect(() => {
    if (!open) return;
    const tip = applyInstructions || emptyInstr();
    setInstr({
      summary: tip.summary || "",
      steps: tip.steps || [],
      login_required_to_search: Boolean(tip.login_required_to_search),
      login_required_to_apply: tip.login_required_to_apply !== false,
      apply_modes: tip.apply_modes?.length ? tip.apply_modes : ["manual"],
      notes: tip.notes || "",
    });
    setInstrSteps(tip.steps?.length ? tip.steps : [""]);
  }, [open, applyInstructions]);

  const saveInstructions = useMutation({
    mutationFn: () =>
      adminJobSources.saveInstructions(sourceKey!, {
        ...instr,
        steps: instrSteps.map((s) => s.trim()).filter(Boolean),
      }),
    onSuccess: () => {
      toast.success("Apply instructions saved.");
      onClose();
      void client.invalidateQueries({ queryKey: ["admin", "company", companyName] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (!sourceKey) return null;

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Apply instructions · ${sourceKey}`}
      size="xl"
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button loading={saveInstructions.isPending} onClick={() => saveInstructions.mutate()}>
            Save instructions
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        <TextInput
          label="Summary"
          value={instr.summary}
          onChange={(v) => setInstr((prev) => ({ ...prev, summary: v }))}
        />
        <ApplyInstructionsStepEditor steps={instrSteps} onChange={setInstrSteps} />
        <TextArea
          label="Notes"
          value={instr.notes}
          onChange={(v) => setInstr((prev) => ({ ...prev, notes: v }))}
          rows={2}
        />
      </div>
    </Modal>
  );
}

export function CompanyJobSourceCard({
  companyName,
  detail,
}: {
  companyName: string;
  detail: AdminCompanyDetail;
}) {
  const client = useQueryClient();
  const toast = useToast();
  const source = detail.job_source ?? null;
  const [confirmDisable, setConfirmDisable] = useState(false);
  const [runsOpen, setRunsOpen] = useState(false);

  const refreshCompany = () => void client.invalidateQueries({ queryKey: ["admin", "company", companyName] });

  const add = useMutation({
    mutationFn: () => admin.addCompanyJobSource(companyName),
    onSuccess: (updated) => {
      client.setQueryData(["admin", "company", companyName], updated);
      void client.invalidateQueries({ queryKey: ["admin", "job-sources"] });
      toast.success("Company approved — crawl, interval, instructions and runs are controlled here.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const toggle = useMutation({
    mutationFn: async () => {
      if (!source) return null;
      return source.enabled ? adminJobSources.disable(source.key) : adminJobSources.enable(source.key);
    },
    onSuccess: () => {
      toast.success(source?.enabled ? "Job source disabled." : "Job source enabled.");
      setConfirmDisable(false);
      refreshCompany();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const setTier = useMutation({
    mutationFn: (tier: string) => adminJobSources.setCrawlTier(source!.key, tier),
    onSuccess: () => {
      toast.success("Crawl interval updated.");
      refreshCompany();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const discover = useMutation({
    mutationFn: () => adminJobSources.discover(source!.key),
    onSuccess: (r) => {
      toast.success(`Discovery finished · ${r.discovered_count ?? r.jobs_discovered ?? 0} jobs found.`);
      refreshCompany();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const runs = useQuery({
    queryKey: ["admin", "job-sources", "runs", source?.key],
    queryFn: () => adminJobSources.runs(source!.key),
    enabled: runsOpen && Boolean(source?.key),
  });

  const busy = add.isPending || toggle.isPending || setTier.isPending || discover.isPending;

  if (!source) return null;

  const row = asSourceRow(source);
  const verified = Boolean(source.verified_company || source.admin_verified);

  return (
    <>
      <Card
        title="Job source"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {verified ? (
              <Badge tone="green">
                <span className="inline-flex items-center gap-1">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden /> Verified company
                </span>
              </Badge>
            ) : (
              <Badge tone="amber">Linked · not verified</Badge>
            )}
            <Badge tone={source.enabled ? "green" : "slate"}>{source.enabled ? "Enabled" : "Disabled"}</Badge>
          </div>
        }
      >
        <p className="text-sm text-slate-600">
          Source key <span className="font-medium text-slate-800">{source.key}</span>
          {(source.website_url || source.career_page_url || source.authorized_url) ? (
            <>
              {" · "}
              <a
                href={source.career_page_url || source.website_url || source.authorized_url}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-brand-700 hover:underline"
              >
                Open career site
              </a>
            </>
          ) : null}
        </p>

        <dl className="mt-3 grid gap-x-4 gap-y-2 text-xs text-slate-600 sm:grid-cols-4">
          <div>
            <dt className="text-slate-400">Jobs found</dt>
            <dd className="font-medium text-slate-800">{(source.discovered_count ?? 0).toLocaleString()}</dd>
          </div>
          <div>
            <dt className="text-slate-400">Duplicates</dt>
            <dd className="font-medium text-slate-800">{(source.duplicate_count ?? 0).toLocaleString()}</dd>
          </div>
          <div>
            <dt className="text-slate-400">Failures</dt>
            <dd className="font-medium text-slate-800">{(source.failure_count ?? 0).toLocaleString()}</dd>
          </div>
          <div>
            <dt className="text-slate-400">Next crawl</dt>
            <dd className="font-medium text-slate-800">
              {source.crawl_status === "crawling"
                ? "In progress…"
                : source.next_crawl_at
                  ? formatDateTime(source.next_crawl_at)
                  : source.enabled
                    ? "When due"
                    : "—"}
            </dd>
          </div>
        </dl>

        {source.last_error ? (
          <div className="mt-3">
            <Alert kind="error">
              <p className="font-medium">Last scrape failed</p>
              <p className="mt-0.5">{formatJobSourceError(source.last_error)}</p>
            </Alert>
          </div>
        ) : null}
        {source.suspension_reason ? (
          <div className="mt-3">
            <Alert kind="warning">
              <p className="font-medium">Suspended</p>
              <p className="mt-0.5">{source.suspension_reason}</p>
            </Alert>
          </div>
        ) : null}

        <div className="mt-3 flex flex-wrap gap-2">
          {!verified ? (
            <Button size="sm" loading={add.isPending} onClick={() => add.mutate()}>
              Approve company
            </Button>
          ) : null}
          <Button
            size="sm"
            variant="secondary"
            loading={busy}
            onClick={() => (source.enabled ? setConfirmDisable(true) : toggle.mutate())}
          >
            {source.enabled ? "Disable" : "Enable"}
          </Button>
          <Button size="sm" variant="secondary" loading={busy} disabled={!source.enabled} onClick={() => discover.mutate()}>
            Run discovery now
          </Button>
          <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
            <span className="font-medium">Crawl interval</span>
            <select
              aria-label={`Crawl interval for ${source.key}`}
              className="rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs text-slate-800"
              value={source.crawl_tier || "normal"}
              disabled={busy}
              onChange={(e) => setTier.mutate(e.target.value)}
            >
              <option value="hot">Hot · every 3h · P1</option>
              <option value="normal">Normal · every 24h · P2</option>
              <option value="quiet">Quiet · every 7d · P3</option>
              <option value="paused">Paused · no auto crawl</option>
            </select>
          </label>
          <Button size="sm" variant="ghost" onClick={() => setRunsOpen(true)}>
            Runs
          </Button>
        </div>
      </Card>

      <ConfirmDialog
        open={confirmDisable}
        title="Disable this job source?"
        confirmLabel="Disable"
        danger
        loading={toggle.isPending}
        onClose={() => setConfirmDisable(false)}
        onConfirm={() => toggle.mutate()}
        message={<p className="text-sm text-slate-600">{row.name} will leave the crawl queue until you enable it again.</p>}
      />

      <Modal open={runsOpen} onClose={() => setRunsOpen(false)} title={`Discovery runs · ${source.key}`} size="lg">
        {runs.isLoading ? (
          <Spinner />
        ) : runs.error ? (
          <Alert kind="error">{errorMessage(runs.error)}</Alert>
        ) : !runs.data?.length ? (
          <EmptyState title="No runs yet">Run discovery on this enabled source.</EmptyState>
        ) : (
          <ul className="divide-y divide-slate-100 text-sm">
            {runs.data.map((r) => (
              <li key={String(r.id)} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>
                  <Badge tone={r.status === "succeeded" || r.status === "completed" ? "green" : r.status === "failed" ? "red" : "slate"}>
                    {r.status}
                  </Badge>
                  <span className="ml-2 text-slate-600">
                    {r.jobs_discovered} discovered · {r.duplicates} dupes
                  </span>
                </span>
                <span className="text-xs text-slate-500">
                  {r.finished_at ? formatDateTime(r.finished_at) : r.started_at ? formatDateTime(r.started_at) : "—"}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Modal>

    </>
  );
}
