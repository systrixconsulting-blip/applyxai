import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Select, TextInput } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, EmptyState, Spinner } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { errorMessage, fieldErrors } from "../../services/api";
import { admin } from "../../services/endpoints";
import type {
  DomainChallenge,
  EdgeWildcardPlan,
  InstituteDomain,
  InstituteDomainType,
} from "../../types";

const TYPES: { value: InstituteDomainType; label: string }[] = [
  { value: "platform_subdomain", label: "Platform subdomain" },
  { value: "custom_apex", label: "Custom apex" },
  { value: "custom_subdomain", label: "Custom subdomain" },
];

const TYPE_LABELS: Record<string, string> = Object.fromEntries(TYPES.map((item) => [item.value, item.label]));

const VERIFICATION_LABELS: Record<string, string> = {
  not_required: "Not required",
  pending: "Pending verification",
  verification_pending: "Pending verification",
  verified: "Verified",
  expired: "Expired",
  failed: "Verification failed",
  revoked: "Verification revoked",
};

const ROUTING_LABELS: Record<string, string> = {
  not_configured: "Routing not configured",
  pending: "Routing pending",
  ready: "Routing ready",
  failed: "Routing failed",
  suspended: "Routing suspended",
};

const SSL_LABELS: Record<string, string> = {
  not_required: "SSL not required",
  pending: "SSL pending",
  provisioning: "SSL provisioning",
  active: "SSL active",
  renewal_pending: "SSL renewal pending",
  failed: "SSL failed",
  expired: "SSL expired",
  revoked: "SSL revoked",
};

type Tone = "green" | "amber" | "red" | "slate" | "blue" | "brand";
type OperatorNote = { kind: "info" | "success" | "error"; text: string };

function labelOf(map: Record<string, string>, value: string) {
  return map[value] ?? value;
}

function toneFor(value: string): Tone {
  if (value === "verified" || value === "ready" || value === "active" || value === "not_required") return "green";
  if (value === "failed" || value === "revoked" || value === "expired" || value === "suspended") return "red";
  if (value === "pending" || value === "verification_pending" || value === "provisioning" || value === "renewal_pending") return "amber";
  return "slate";
}

function servingOf(domain: InstituteDomain): { label: string; tone: Tone } {
  if (domain.released_at) return { label: "Released", tone: "slate" };
  if (domain.removed_at) return { label: "Removed", tone: "slate" };
  if (domain.suspended_at || domain.routing_status === "suspended") return { label: "Suspended", tone: "red" };
  if (domain.is_active) return { label: "Active", tone: "green" };
  return { label: "Not serving", tone: "amber" };
}

function removed(domain: InstituteDomain) {
  return Boolean(domain.removed_at || domain.released_at);
}

function suspended(domain: InstituteDomain) {
  return Boolean(domain.suspended_at) || domain.routing_status === "suspended";
}

function releaseReady(domain: InstituteDomain) {
  if (!domain.removed_at || domain.released_at || !domain.reuse_after) return false;
  const at = Date.parse(domain.reuse_after);
  return Number.isFinite(at) && at <= Date.now();
}

function needsTxt(domain: InstituteDomain) {
  return domain.verification_status !== "not_required" && !removed(domain) && !suspended(domain);
}

export function InstituteDomains({ instituteId }: { instituteId: string }) {
  const toast = useToast();
  const client = useQueryClient();
  const [page, setPage] = useState(1);
  const [registering, setRegistering] = useState(false);
  const [hostname, setHostname] = useState("");
  const [domainType, setDomainType] = useState<InstituteDomainType | "">("");
  const [formError, setFormError] = useState("");
  const [challenge, setChallenge] = useState<DomainChallenge | null>(null);
  const [notice, setNotice] = useState("");
  const [confirm, setConfirm] = useState<{ title: string; message: string; confirm: string; danger?: boolean; run: () => void } | null>(null);
  const [reasonFor, setReasonFor] = useState<{ domain: InstituteDomain; action: "suspend" | "remove" } | null>(null);
  const [reason, setReason] = useState("");
  const [domainNotes, setDomainNotes] = useState<Record<string, OperatorNote>>({});
  const [edgeInstallNote, setEdgeInstallNote] = useState<OperatorNote | null>(null);
  const key = ["admin", "institute", instituteId, "domains", page];
  const edgePlanKey = ["admin", "edge", "wildcard-plan"];
  const edgePlan = useQuery({
    queryKey: edgePlanKey,
    queryFn: () => admin.edgeWildcardPlan(),
  });
  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: key,
    queryFn: () => admin.instituteDomains(instituteId, { page, page_size: 20 }),
  });

  function refresh() {
    void client.invalidateQueries({ queryKey: ["admin", "institute", instituteId, "domains"] });
  }

  function fail(error: unknown) {
    const message = errorMessage(error);
    setNotice(message);
    toast.error(message);
  }

  const register = useMutation({
    mutationFn: () => admin.registerInstituteDomain(instituteId, {
      hostname: hostname.trim(),
      domain_type: domainType as InstituteDomainType,
    }),
    onSuccess: (domain) => {
      setRegistering(false);
      setHostname("");
      setDomainType("");
      setFormError("");
      refresh();
      toast.success(`${domain.hostname} was registered. It is not serving until it is activated.`);
    },
    onError: (error) => {
      const fields = fieldErrors(error);
      setFormError(fields.hostname || fields.domain_type || errorMessage(error));
    },
  });

  const issue = useMutation({
    mutationFn: (domainId: string) => admin.instituteDomainChallenge(instituteId, domainId),
    onSuccess: (issued) => {
      setChallenge(issued);
      refresh();
    },
    onError: fail,
  });

  const verify = useMutation({
    mutationFn: (domainId: string) => admin.verifyInstituteDomain(instituteId, domainId),
    onSuccess: (domain) => {
      setChallenge(null);
      setNotice("");
      refresh();
      toast.success(`${domain.hostname} verification is ${labelOf(VERIFICATION_LABELS, domain.verification_status)}.`);
    },
    onError: fail,
  });

  const activate = useMutation({
    mutationFn: (domainId: string) => admin.activateInstituteDomain(instituteId, domainId),
    onSuccess: (domain) => { refresh(); toast.success(`${domain.hostname} is now serving.`); },
    onError: fail,
  });

  const primary = useMutation({
    mutationFn: (domainId: string) => admin.primaryInstituteDomain(instituteId, domainId),
    onSuccess: (domain) => {
      setConfirm(null);
      refresh();
      toast.success(`${domain.hostname} is the primary domain. Other serving names stay active.`);
    },
    onError: (error) => { setConfirm(null); fail(error); },
  });

  const suspend = useMutation({
    mutationFn: ({ domain, why }: { domain: InstituteDomain; why: string }) =>
      admin.suspendInstituteDomain(instituteId, domain.id, why),
    onSuccess: (domain) => {
      setReasonFor(null);
      setReason("");
      refresh();
      toast.success(`${domain.hostname} is suspended and will not serve.`);
    },
    onError: fail,
  });

  const reinstate = useMutation({
    mutationFn: (domainId: string) => admin.reinstateInstituteDomain(instituteId, domainId),
    onSuccess: (domain) => {
      setConfirm(null);
      refresh();
      toast.success(`${domain.hostname} is serving again.`);
    },
    onError: (error) => { setConfirm(null); fail(error); },
  });

  const remove = useMutation({
    mutationFn: ({ domain, why }: { domain: InstituteDomain; why: string }) =>
      admin.removeInstituteDomain(instituteId, domain.id, why),
    onSuccess: (domain) => {
      setReasonFor(null);
      setReason("");
      refresh();
      toast.success(`${domain.hostname} was removed from serving. The campus and its students were not deleted.`);
    },
    onError: fail,
  });

  const release = useMutation({
    mutationFn: (domainId: string) => admin.releaseInstituteDomain(instituteId, domainId),
    onSuccess: (domain) => {
      setConfirm(null);
      refresh();
      toast.success(`${domain.hostname} can be registered again. A new custom name still needs TXT verification.`);
    },
    onError: (error) => { setConfirm(null); fail(error); },
  });

  const dnsCheck = useMutation({
    mutationFn: (domainId: string) => admin.instituteDomainDnsCheck(instituteId, domainId),
    onSuccess: (result) => {
      setNotice("");
      const kind = result.outcome === "matches_edge" ? "success" : "info";
      const changed = result.changed ? " Routing status was updated." : "";
      setDomainNotes((prev) => ({
        ...prev,
        [result.domain_id]: {
          kind,
          text: `${result.outcome}: ${result.message}${changed}`,
        },
      }));
      refresh();
    },
    onError: fail,
  });

  const certificateIssue = useMutation({
    mutationFn: (domainId: string) => admin.instituteDomainCertificateIssue(instituteId, domainId),
    onSuccess: (result, domainId) => {
      setNotice("");
      if (result.issued) {
        setDomainNotes((prev) => ({
          ...prev,
          [domainId]: { kind: "success", text: "ACME reported that a certificate was issued." },
        }));
        toast.success("Certificate issue completed.");
      } else {
        setDomainNotes((prev) => ({
          ...prev,
          [domainId]: {
            kind: "info",
            text: "ACME did not issue a certificate (issued: false). SSL was not marked active.",
          },
        }));
      }
      refresh();
    },
    onError: fail,
  });

  const certificateReview = useMutation({
    mutationFn: (domainId: string) => admin.instituteDomainCertificateReview(instituteId, domainId),
    onSuccess: (result) => {
      setNotice("");
      const expiry = result.expires_at ? ` Expires ${formatDateTime(result.expires_at)}.` : "";
      setDomainNotes((prev) => ({
        ...prev,
        [result.domain_id]: {
          kind: result.outcome === "not_issued" || result.outcome === "expired" ? "info" : "success",
          text: `Certificate review: ${result.outcome}. SSL is ${labelOf(SSL_LABELS, result.ssl_status)}.${expiry}`,
        },
      }));
      refresh();
    },
    onError: fail,
  });

  const edgeInstallCheck = useMutation({
    mutationFn: () => admin.edgeInstallCheck(),
    onSuccess: () => {
      setEdgeInstallNote({ kind: "success", text: "Edge install check passed. The configuration is installable." });
    },
    onError: (error) => {
      const message = errorMessage(error);
      setEdgeInstallNote({ kind: "error", text: message });
    },
  });

  async function copy(value: string, label: string) {
    try {
      await navigator.clipboard.writeText(value);
      toast.success(`${label} copied.`);
    } catch {
      toast.error(`Could not copy the ${label.toLowerCase()}.`);
    }
  }

  function submitRegistration() {
    if (!hostname.trim()) {
      setFormError("Enter a hostname.");
      return;
    }
    if (!domainType) {
      setFormError("Choose a domain type.");
      return;
    }
    setFormError("");
    register.mutate();
  }

  return (
    <section aria-label="Domains" className="rounded-xl border border-slate-200 bg-white p-4 sm:p-5">
      <header className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Domains</h2>
          <p className="text-sm text-slate-500">Names that can serve this campus. A registered name is not live until it is activated.</p>
        </div>
        <Button onClick={() => { setRegistering(true); setFormError(""); }}>Register domain</Button>
      </header>

      <EdgeOperatorPanel
        plan={edgePlan.data}
        loading={edgePlan.isLoading}
        error={edgePlan.error}
        installNote={edgeInstallNote}
        installPending={edgeInstallCheck.isPending}
        onInstallCheck={() => {
          setEdgeInstallNote(null);
          edgeInstallCheck.mutate();
        }}
      />

      {notice && <Alert kind="error">{notice}</Alert>}
      {isLoading ? <Spinner label="Loading domains" /> : error ? <Alert kind="error">{errorMessage(error)}</Alert> : !data || data.total === 0 ? (
        <EmptyState title="No domains registered">Register a platform subdomain or a customer-owned name for this campus.</EmptyState>
      ) : (
        <div className={isFetching ? "space-y-3 opacity-70" : "space-y-3"}>
          {data.items.map((domain) => {
            const serving = servingOf(domain);
            const operatorNote = domainNotes[domain.id];
            const operatorBusy = dnsCheck.isPending && dnsCheck.variables === domain.id
              || certificateIssue.isPending && certificateIssue.variables === domain.id
              || certificateReview.isPending && certificateReview.variables === domain.id;
            return (
              <article key={domain.id} className="rounded-lg border border-slate-200 p-4">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <h3 className="break-all font-medium text-slate-900">{domain.hostname}</h3>
                    <p className="text-xs text-slate-500">{labelOf(TYPE_LABELS, domain.domain_type)}</p>
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {domain.is_primary && <Badge tone="brand">Primary</Badge>}
                    {!domain.is_primary && domain.is_active && <Badge tone="blue">Alias</Badge>}
                    <Badge tone={serving.tone}>{serving.label}</Badge>
                  </div>
                </div>
                <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2 xl:grid-cols-4">
                  <Status label="Verification" value={domain.verification_status} text={labelOf(VERIFICATION_LABELS, domain.verification_status)} />
                  <Status label="Routing" value={domain.routing_status} text={labelOf(ROUTING_LABELS, domain.routing_status)} />
                  <Status label="SSL" value={domain.ssl_status} text={labelOf(SSL_LABELS, domain.ssl_status)} />
                  <div>
                    <dt className="text-xs text-slate-500">Created</dt>
                    <dd>{domain.created_at ? formatDateTime(domain.created_at) : "—"}</dd>
                  </div>
                </dl>
                <Lifecycle domain={domain} />
                <div className="mt-3 flex flex-wrap gap-2">
                  {needsTxt(domain) && (
                    <Button size="sm" variant="secondary" onClick={() => issue.mutate(domain.id)} loading={issue.isPending}>
                      {domain.verification_status === "verified" ? "Regenerate TXT challenge" : "Generate TXT challenge"}
                    </Button>
                  )}
                  {needsTxt(domain) && (
                    <Button size="sm" variant="secondary" onClick={() => verify.mutate(domain.id)} loading={verify.isPending}>
                      Check DNS verification
                    </Button>
                  )}
                  {!domain.is_active && !removed(domain) && !suspended(domain) && (
                    <Button size="sm" onClick={() => activate.mutate(domain.id)} loading={activate.isPending}>
                      Activate {domain.hostname}
                    </Button>
                  )}
                  {domain.is_active && !domain.is_primary && !removed(domain) && (
                    <Button size="sm" variant="secondary" onClick={() => setConfirm({
                      title: `Make ${domain.hostname} primary?`,
                      confirm: "Set primary",
                      message: "Other serving names stay active. This does not redirect aliases.",
                      run: () => primary.mutate(domain.id),
                    })}>Set {domain.hostname} as primary</Button>
                  )}
                  {!removed(domain) && !suspended(domain) && (
                    <Button size="sm" variant="secondary" onClick={() => { setReasonFor({ domain, action: "suspend" }); setReason(""); }}>
                      Suspend {domain.hostname}
                    </Button>
                  )}
                  {suspended(domain) && !removed(domain) && (
                    <Button size="sm" onClick={() => setConfirm({
                      title: `Reinstate ${domain.hostname}?`,
                      confirm: "Reinstate",
                      message: "The campus must still be eligible, and verification, routing, and SSL must still meet the serving rules.",
                      run: () => reinstate.mutate(domain.id),
                    })}>Reinstate {domain.hostname}</Button>
                  )}
                  {!domain.removed_at && (
                    <Button size="sm" variant="ghost" onClick={() => { setReasonFor({ domain, action: "remove" }); setReason(""); }}>
                      Remove {domain.hostname}
                    </Button>
                  )}
                  {releaseReady(domain) && (
                    <Button size="sm" variant="secondary" onClick={() => setConfirm({
                      title: `Release ${domain.hostname}?`,
                      confirm: "Release hostname",
                      message: "The reservation period has ended. Releasing the name does not activate a future registration, and a custom name still needs a new TXT check.",
                      run: () => release.mutate(domain.id),
                    })}>Release {domain.hostname}</Button>
                  )}
                  {!removed(domain) && (
                    <Button size="sm" variant="secondary" onClick={() => dnsCheck.mutate(domain.id)} loading={operatorBusy && dnsCheck.isPending}>
                      Check edge DNS routing
                    </Button>
                  )}
                  {!removed(domain) && (
                    <Button size="sm" variant="secondary" onClick={() => certificateIssue.mutate(domain.id)} loading={operatorBusy && certificateIssue.isPending}>
                      Request certificate issue
                    </Button>
                  )}
                  {!removed(domain) && (
                    <Button size="sm" variant="secondary" onClick={() => certificateReview.mutate(domain.id)} loading={operatorBusy && certificateReview.isPending}>
                      Review stored certificate
                    </Button>
                  )}
                </div>
                {operatorNote && <div className="mt-3"><Alert kind={operatorNote.kind}>{operatorNote.text}</Alert></div>}
              </article>
            );
          })}
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </div>
      )}

      <Modal open={registering} onClose={() => setRegistering(false)} title="Register a domain"
             footer={<>
               <Button variant="ghost" onClick={() => setRegistering(false)}>Cancel</Button>
               <Button onClick={submitRegistration} loading={register.isPending}>Register</Button>
             </>}>
        <div className="space-y-3">
          <TextInput label="Hostname" value={hostname} onChange={setHostname} maxLength={253}
                     placeholder="campus.applyxai.com" error={formError && !domainType ? undefined : undefined} />
          <Select label="Domain type" value={domainType} onChange={(value) => setDomainType(value as InstituteDomainType)}
                  options={[{ value: "", label: "Choose a type" }, ...TYPES]} />
          <p className="text-xs text-slate-500">The server checks the name and the type. Registering a name does not make it serve traffic.</p>
          {formError && <Alert kind="error">{formError}</Alert>}
        </div>
      </Modal>

      <Modal open={challenge !== null} onClose={() => setChallenge(null)} title="DNS verification" size="lg"
             footer={<Button variant="ghost" onClick={() => setChallenge(null)}>Done</Button>}>
        {challenge && (
          <div className="space-y-3">
            <p>Create this {challenge.record_type} record at the DNS host for this name. Propagation can take time. This value is shown only in this dialog and is not stored in the browser.</p>
            <CopyRow label="Record name" value={challenge.host} onCopy={() => void copy(challenge.host, "Record name")} />
            <CopyRow label="Record value" value={challenge.value} onCopy={() => void copy(challenge.value, "Record value")} />
            <p className="text-xs text-slate-500">Expires {formatDateTime(challenge.expires_at)}.</p>
            <Button onClick={() => verify.mutate(challenge.domain_id)} loading={verify.isPending}>Check DNS verification</Button>
          </div>
        )}
      </Modal>

      <Modal open={reasonFor !== null} onClose={() => setReasonFor(null)}
             title={reasonFor?.action === "remove" ? `Remove ${reasonFor.domain.hostname}?` : `Suspend ${reasonFor?.domain.hostname ?? ""}?`}
             footer={<>
               <Button variant="ghost" onClick={() => setReasonFor(null)}>Cancel</Button>
               <Button variant={reasonFor?.action === "remove" ? "danger" : "primary"}
                       loading={suspend.isPending || remove.isPending}
                       onClick={() => {
                         if (!reasonFor) return;
                         if (reasonFor.action === "remove") remove.mutate({ domain: reasonFor.domain, why: reason });
                         else suspend.mutate({ domain: reasonFor.domain, why: reason });
                       }}>
                 {reasonFor?.action === "remove" ? "Remove domain" : "Suspend domain"}
               </Button>
             </>}>
        {reasonFor?.action === "remove" ? (
          <p>This name stops serving. The campus, its students, and their records stay in place. The hostname stays reserved until the cooldown ends and a Super Admin releases it.</p>
        ) : (
          <p>A suspended name does not serve. Other names for this campus are left as they are.</p>
        )}
        <div className="mt-3">
          <TextInput label="Reason" value={reason} onChange={setReason} maxLength={500} />
        </div>
      </Modal>

      <ConfirmDialog open={confirm !== null} title={confirm?.title ?? ""} message={confirm?.message ?? ""}
                     confirmLabel={confirm?.confirm} danger={confirm?.danger}
                     loading={primary.isPending || reinstate.isPending || release.isPending}
                     onClose={() => setConfirm(null)} onConfirm={() => confirm?.run()} />
    </section>
  );
}

function Status({ label, value, text }: { label: string; value: string; text: string }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-1"><Badge tone={toneFor(value)}>{text}</Badge></dd>
    </div>
  );
}

function Lifecycle({ domain }: { domain: InstituteDomain }) {
  const rows = [
    ["Verified", domain.verified_at],
    ["Activated", domain.activated_at],
    ["Suspended", domain.suspended_at],
    ["Removed", domain.removed_at],
    ["Reusable after", domain.reuse_after],
    ["Released", domain.released_at],
  ].filter((row): row is [string, string] => Boolean(row[1]));
  if (rows.length === 0) return null;
  return (
    <dl className="mt-3 grid gap-2 text-xs text-slate-600 sm:grid-cols-2">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt className="text-slate-500">{label}</dt>
          <dd>{formatDateTime(value)}</dd>
        </div>
      ))}
    </dl>
  );
}

function CopyRow({ label, value, onCopy }: { label: string; value: string; onCopy: () => void }) {
  return (
    <div>
      <p className="text-xs font-medium text-slate-500">{label}</p>
      <div className="mt-1 flex flex-col gap-2 sm:flex-row sm:items-center">
        <code className="block flex-1 break-all rounded bg-slate-50 px-2 py-1 text-xs text-slate-800">{value}</code>
        <Button size="sm" variant="secondary" onClick={onCopy}>Copy {label.toLowerCase()}</Button>
      </div>
    </div>
  );
}

function EdgeOperatorPanel({
  plan,
  loading,
  error,
  installNote,
  installPending,
  onInstallCheck,
}: {
  plan: EdgeWildcardPlan | undefined;
  loading: boolean;
  error: unknown;
  installNote: OperatorNote | null;
  installPending: boolean;
  onInstallCheck: () => void;
}) {
  return (
    <div className="mb-4 rounded-lg border border-dashed border-slate-300 bg-slate-50 p-4">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Edge operator</h3>
          <p className="text-xs text-slate-600">Wildcard DNS plan and install readiness. The app does not publish DNS or install certificates from this screen.</p>
        </div>
        <Button size="sm" variant="secondary" onClick={onInstallCheck} loading={installPending}>
          Check edge install readiness
        </Button>
      </div>
      {loading ? <Spinner label="Loading edge plan" /> : error ? (
        <div className="mt-3"><Alert kind="error">{errorMessage(error)}</Alert></div>
      ) : plan ? (
        <dl className="mt-3 grid gap-3 text-sm sm:grid-cols-2">
          <div className="sm:col-span-2">
            <dt className="text-xs text-slate-500">Operator message</dt>
            <dd>{plan.message}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">DNS provider</dt>
            <dd>{plan.provider}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Published by app</dt>
            <dd><Badge tone={plan.publish ? "green" : "amber"}>{plan.publish ? "Yes" : "No"}</Badge></dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-xs text-slate-500">Suggested change ({plan.zone})</dt>
            <dd>
              <code className="block break-all rounded bg-white px-2 py-1 text-xs text-slate-800">
                {plan.change.name} {plan.change.type} {plan.change.value}
              </code>
            </dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="text-xs text-slate-500">Preserve existing records</dt>
            <dd className="text-xs text-slate-700">{plan.preserve.join(" · ")}</dd>
          </div>
        </dl>
      ) : null}
      {installNote && <div className="mt-3"><Alert kind={installNote.kind}>{installNote.text}</Alert></div>}
    </div>
  );
}
