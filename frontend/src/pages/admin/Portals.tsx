import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { TextInput } from "../../components/form";
import { ConfirmDialog } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { admin } from "../../services/endpoints";
import type { CompanyTrust, EmployerPortal } from "../../types";
import { PortalCompanyModal } from "./PortalCompanyModal";

export default function PortalsPage() {
  const client = useQueryClient();
  const toast = useToast();
  const { data, isLoading, error } = useQuery({ queryKey: ["admin", "portals"], queryFn: () => admin.portals() });
  const pending = useQuery({ queryKey: ["admin", "portals", "pending"], queryFn: () => admin.pendingPortals() });
  const trust = useQuery({ queryKey: ["admin", "trust"], queryFn: () => admin.trustList() });
  const [breakerHost, setBreakerHost] = useState("general");
  const [breakerCheck, setBreakerCheck] = useState<{ open: boolean; host: string; [k: string]: unknown } | null>(null);
  const [filter, setFilter] = useState("");
  const [viewing, setViewing] = useState<EmployerPortal | null>(null);
  // Every state-changing click asks first, and records the reason or basis the admin gives.
  const [action, setAction] = useState<{ kind: "approve" | "reject" | "manual" | "suspend" | "breaker"; portal?: EmployerPortal } | null>(null);
  const [reason, setReason] = useState("");
  const [basis, setBasis] = useState("Employer careers page public listing reviewed by admin");
  const [terms, setTerms] = useState("Public careers page terms reviewed by admin");
  const [days, setDays] = useState("90");

  const invalidate = () => {
    void client.invalidateQueries({ queryKey: ["admin", "portals"] });
    void client.invalidateQueries({ queryKey: ["admin", "trust"] });
  };
  const approve = useMutation({
    mutationFn: (p: EmployerPortal) => admin.approvePortal(p.id, {
      permission_basis: basis.trim(),
      terms_reference: terms.trim(),
      review_due_at: new Date(Date.now() + (Number(days) || 90) * 24 * 60 * 60 * 1000).toISOString(),
      account_policy: p.account_policy || undefined,
    }),
    onSuccess: () => { toast.success("Portal approved."); invalidate(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const quick = useMutation({
    mutationFn: (arg: { id: string; kind: "reject" | "manual" | "suspend" }) => {
      const body = { reason: reason.trim() || `${arg.kind} from admin portals` };
      if (arg.kind === "reject") return admin.rejectPortal(arg.id, body);
      if (arg.kind === "manual") return admin.manualPortal(arg.id, body);
      return admin.suspendPortal(arg.id, body);
    },
    onSuccess: (_r, arg) => { toast.success(`Portal ${arg.kind}ed.`); invalidate(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const review = useMutation({
    mutationFn: (arg: { id: string; verdict: string }) => admin.reviewTrust(arg.id, { reason: arg.verdict }),
    onSuccess: () => { toast.success("Trust verdict saved."); invalidate(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const breaker = useMutation({
    mutationFn: (host: string) => admin.resetBreaker(host),
    onSuccess: (r) => { toast.success(`Breaker reset for ${r.host}.`); setBreakerCheck(null); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const checkBreaker = useMutation({
    mutationFn: (host: string) => admin.breakerStatus(host),
    onSuccess: (r) => setBreakerCheck(r as any),
    onError: (e) => toast.error(errorMessage(e)),
  });

  const closeAction = () => { setAction(null); setReason(""); };
  const confirmAction = () => {
    if (!action) return;
    const done = { onSuccess: closeAction, onError: closeAction };
    if (action.kind === "approve" && action.portal) approve.mutate(action.portal, done);
    else if (action.kind === "breaker") breaker.mutate(breakerHost.trim() || "general", done);
    else if (action.portal && (action.kind === "reject" || action.kind === "manual" || action.kind === "suspend")) {
      quick.mutate({ id: action.portal.id, kind: action.kind }, done);
    }
  };
  const actionCopy = action && ({
    approve: { title: "Approve this portal?", confirm: "Approve", danger: false },
    reject: { title: "Reject this portal?", confirm: "Reject", danger: true },
    manual: { title: "Make this portal manual-only?", confirm: "Make manual only", danger: false },
    suspend: { title: "Suspend this portal?", confirm: "Suspend", danger: true },
    breaker: { title: "Reset the browser-pool breaker?", confirm: "Reset breaker", danger: true },
  } as const)[action.kind];

  const pendingList = pending.data ?? [];
  const all = (data ?? []).filter((p) => !filter.trim() || p.host.toLowerCase().includes(filter.trim().toLowerCase()) || p.ats_type.toLowerCase().includes(filter.trim().toLowerCase()));

  return (
    <>
      <PageHeader
        title="Employer portals"
        description="Review discovered employer portals, set company trust, and reset browser-pool breakers."
      />
      {isLoading ? <Spinner /> : null}
      {error ? <Alert kind="error">{errorMessage(error)}</Alert> : null}
      {!isLoading && !error ? (
      <div className="space-y-6">
        <Card title="Filter portals">
          <TextInput label="Host / ATS" value={filter} onChange={setFilter} placeholder="greenhouse, lever, custom…" />
        </Card>
        <Card title="Pending review">
          {pending.isLoading ? <Spinner /> : pendingList.length === 0 ? (
            <EmptyState title="Nothing pending">New employer portals will show up here for approval.</EmptyState>
          ) : (
            <ul className="space-y-3">
              {pendingList.map((p) => (
                <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-4 ring-1 ring-slate-200/80">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-slate-900">{p.host} · {p.ats_type}</p>
                    <p className="truncate text-sm text-slate-600">{p.company_name || p.company_key} · via {p.discovered_via}</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" variant="secondary" onClick={() => setViewing(p)}>View</Button>
                    <Button size="sm" loading={approve.isPending} onClick={() => setAction({ kind: "approve", portal: p })}>Approve</Button>
                    <Button size="sm" variant="secondary" loading={quick.isPending} onClick={() => setAction({ kind: "reject", portal: p })}>Reject</Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="All portals">
          {all.length === 0 ? (
            <EmptyState title="No portals yet">Discovered portals appear after job-source discovery runs.</EmptyState>
          ) : (
            <ul className="space-y-3">
              {all.map((p) => (
                <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-4 ring-1 ring-slate-200/80">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-slate-900">{p.host}</p>
                    <p className="truncate text-sm text-slate-600">{p.status} · {p.success_count} ok · {p.fail_count} fail</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Badge tone="slate">{p.status}</Badge>
                    <Button size="sm" variant="secondary" onClick={() => setViewing(p)}>View</Button>
                    <Button size="sm" variant="secondary" loading={approve.isPending} onClick={() => setAction({ kind: "approve", portal: p })}>Approve</Button>
                    <Button size="sm" variant="secondary" loading={quick.isPending} onClick={() => setAction({ kind: "manual", portal: p })}>Manual only</Button>
                    <Button size="sm" variant="danger" loading={quick.isPending} onClick={() => setAction({ kind: "suspend", portal: p })}>Suspend</Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Company trust">
          {(trust.data ?? []).length === 0 ? (
            <EmptyState title="No trust entries">Trust verdicts appear after the trust review runs.</EmptyState>
          ) : (
            <ul className="space-y-3">
              {(trust.data ?? []).map((t: CompanyTrust) => (
                <li key={t.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white p-4 ring-1 ring-slate-200/80">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-slate-900">{t.company_key} <Badge tone={t.verdict === "verified" ? "green" : t.verdict === "rejected" ? "red" : "amber"}>{t.verdict}</Badge></p>
                    <p className="text-sm text-slate-600">score {t.trust_score}{t.summary ? ` · ${t.summary}` : ""}</p>
                    {t.red_flags?.length ? <p className="text-xs text-red-600">Flags: {t.red_flags.join(", ")}</p> : null}
                    {t.positive_signals?.length ? <p className="text-xs text-emerald-700">Signals: {t.positive_signals.join(", ")}</p> : null}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {(["verified", "review", "rejected"] as const).map((v) => (
                      <Button
                        key={v} size="sm" variant="secondary" loading={review.isPending}
                        onClick={() => review.mutate({ id: t.id, verdict: v })}
                      >
                        {v}
                      </Button>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Browser-pool breaker">
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-0 flex-1">
              <TextInput label="Host" value={breakerHost} onChange={setBreakerHost} />
            </div>
            <Button variant="secondary" loading={checkBreaker.isPending} onClick={() => checkBreaker.mutate(breakerHost.trim() || "general")}>
              Check status
            </Button>
            <Button variant="danger" loading={breaker.isPending} onClick={() => setAction({ kind: "breaker" })}>
              Reset breaker
            </Button>
          </div>
          {breakerCheck && (
            <div className="mt-3 rounded-lg bg-slate-50 p-3 text-sm ring-1 ring-slate-200/80">
              <p>Host: <strong>{String(breakerCheck.host)}</strong> · Open: <strong>{breakerCheck.open ? "yes" : "no"}</strong></p>
              {Object.entries(breakerCheck).filter(([k]) => !["host", "open"].includes(k)).map(([k, v]) => (
                <p key={k} className="text-xs text-slate-600">{k}: {String(v)}</p>
              ))}
            </div>
          )}
        </Card>

        <MergedQueues />
      </div>
      ) : null}
      <PortalCompanyModal portal={viewing} onClose={() => setViewing(null)} />
      <ConfirmDialog
        open={Boolean(action && actionCopy)}
        title={actionCopy?.title ?? ""}
        confirmLabel={actionCopy?.confirm}
        danger={actionCopy?.danger}
        loading={approve.isPending || quick.isPending || breaker.isPending}
        onClose={closeAction}
        onConfirm={confirmAction}
        message={action?.kind === "approve" ? (
          <div className="space-y-3">
            <p className="text-sm text-slate-600">{action.portal?.host} will be used for applications until the review date. The basis you give is saved in the audit log.</p>
            <TextInput label="Permission basis" value={basis} onChange={setBasis} />
            <TextInput label="Terms reference" value={terms} onChange={setTerms} />
            <TextInput label="Review again in (days)" value={days} onChange={setDays} />
          </div>
        ) : action?.kind === "breaker" ? (
          <p className="text-sm text-slate-600">Browser sessions for {breakerHost.trim() || "general"} resume right away. Only reset it once the cause of the failures is fixed.</p>
        ) : (
          <div className="space-y-3">
            <p className="text-sm text-slate-600">{action?.portal?.host}. Say why; it is saved in the audit log.</p>
            <TextInput label="Reason" value={reason} onChange={setReason} />
          </div>
        )}
      />
    </>
  );
}

function PlatformAccountsCard() {
  const toast = useToast();
  const client = useQueryClient();
  const accounts = useQuery({ queryKey: ["admin", "portals", "platform-accounts"], queryFn: () => admin.platformAccounts() });
  const [platform, setPlatform] = useState("linkedin");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [notes, setNotes] = useState("");

  const invalidate = () => void client.invalidateQueries({ queryKey: ["admin", "portals", "platform-accounts"] });

  const create = useMutation({
    mutationFn: () =>
      admin.createPlatformAccount({
        platform: platform.trim(),
        username: username.trim(),
        password: password.trim() || undefined,
        notes: notes.trim() || undefined,
        is_active: true,
      }),
    onSuccess: () => {
      toast.success("Platform account saved.");
      setUsername("");
      setPassword("");
      setNotes("");
      invalidate();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const deactivate = useMutation({
    mutationFn: (id: string) => admin.deactivatePlatformAccount(id),
    onSuccess: () => {
      toast.success("Platform account deactivated.");
      invalidate();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const items = accounts.data?.items ?? [];

  return (
    <Card title="Platform accounts">
      <form
        className="mb-4 grid gap-3 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (!platform.trim() || !username.trim()) {
            toast.error("Platform and username are required.");
            return;
          }
          create.mutate();
        }}
      >
        <TextInput label="Platform" value={platform} onChange={setPlatform} placeholder="linkedin" />
        <TextInput label="Username" value={username} onChange={setUsername} />
        <TextInput label="Password" type="password" value={password} onChange={setPassword} placeholder="Optional" />
        <TextInput label="Notes" value={notes} onChange={setNotes} placeholder="Optional" />
        <div className="sm:col-span-2">
          <Button type="submit" size="sm" disabled={create.isPending}>
            {create.isPending ? "Saving…" : "Add account"}
          </Button>
        </div>
      </form>
      {accounts.isLoading ? (
        <Spinner />
      ) : items.length === 0 ? (
        <EmptyState title="No platform accounts">Admin Facebook/LinkedIn/Telegram logins appear here.</EmptyState>
      ) : (
        <ul className="space-y-2">
          {items.map((a: any) => (
            <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
              <span className="text-sm">
                {a.platform} · {a.username || "—"}
              </span>
              <div className="flex items-center gap-2">
                <Badge tone={a.is_active ? "green" : "slate"}>{a.is_active ? "active" : "inactive"}</Badge>
                {a.is_active ? (
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={deactivate.isPending}
                    onClick={() => deactivate.mutate(a.id)}
                  >
                    Deactivate
                  </Button>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function MergedQueues() {
  const sources = useQuery({ queryKey: ["admin", "portals", "job-sources"], queryFn: () => admin.jobSourcesView() });
  const telegram = useQuery({ queryKey: ["admin", "portals", "telegram"], queryFn: () => admin.telegramView() });
  const tasks = useQuery({ queryKey: ["admin", "portals", "global-tasks"], queryFn: () => admin.globalTasks() });
  const mail = useQuery({ queryKey: ["admin", "portals", "mail-log"], queryFn: () => admin.mailLog() });
  const destinations = useQuery({ queryKey: ["admin", "portals", "destinations"], queryFn: () => admin.destinationsView() });

  return (
    <>
      <Card title="Job sources (merged queue)">
        {sources.isLoading ? <Spinner /> : (sources.data?.items ?? []).length === 0 ? <EmptyState title="No sources">Job sources appear after discovery registration.</EmptyState> : (
          <ul className="space-y-2">{(sources.data?.items ?? []).map((s: any, i: number) => <li key={i} className="flex flex-wrap justify-between gap-2 rounded-lg bg-white p-3 ring-1 ring-slate-200/80"><span className="text-sm font-medium">{s.key} · {s.name || ""}</span><Badge tone="slate">{s.permission_status}</Badge></li>)}</ul>
        )}
      </Card>
      <Card title="Telegram job channels">
        {telegram.isLoading ? <Spinner /> : (
          <div className="space-y-2 text-sm text-slate-600">
            <p>
              Bot configured: <strong>{telegram.data?.configured ? "yes" : "no"}</strong>
              {" · "}
              Job discovery flag: <strong>{telegram.data?.telegram_job_discovery_enabled ? "on" : "off"}</strong>
              {" · "}
              Master discovery: <strong>{telegram.data?.discovery_master_enabled ? "on" : "off"}</strong>
            </p>
            <p className="text-xs">
              Env bootstrap allowlist: {telegram.data?.allowlist?.length ? telegram.data.allowlist.join(", ") : "none"}.
              Manage channels under Admin → Job sources.
            </p>
            {(telegram.data?.sources ?? []).length === 0 ? (
              <EmptyState title="No Telegram sources">Register channels on Job sources.</EmptyState>
            ) : (
              <ul className="space-y-2">
                {(telegram.data?.sources ?? []).map((s: any) => (
                  <li key={s.key} className="flex flex-wrap justify-between gap-2 rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
                    <span className="text-sm font-medium">@{s.channel || s.key} · {s.name}</span>
                    <Badge tone={s.enabled ? "green" : "slate"}>{s.crawl_tier} · {s.enabled ? "enabled" : s.authorization_status}</Badge>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </Card>
      <PlatformAccountsCard />

      <Card title="Global account tasks">
        {(tasks.data?.items ?? []).length === 0 ? <EmptyState title="No tasks" /> : (
          <ul className="space-y-2">{(tasks.data?.items ?? []).map((t: any) => <li key={t.id} className="flex justify-between rounded-lg bg-white p-3 ring-1 ring-slate-200/80"><span>{t.candidate_user_id} · {t.portal_id}</span><Badge tone="slate">{t.status}</Badge></li>)}</ul>
        )}
      </Card>
      <Card title="Mail apply log">
        {(mail.data?.items ?? []).length === 0 ? <EmptyState title="No mail applies" /> : (
          <ul className="space-y-2">{(mail.data?.items ?? []).map((m: any) => <li key={m.id} className="flex justify-between rounded-lg bg-white p-3 ring-1 ring-slate-200/80"><span>{m.to_email} · {m.subject}</span><Badge tone="slate">{m.status}</Badge></li>)}</ul>
        )}
      </Card>
      <Card title="Destinations">
        {(destinations.data?.items ?? []).length === 0 ? <EmptyState title="No destinations" /> : (
          <ul className="space-y-2">{(destinations.data?.items ?? []).map((d: any) => <li key={d.id} className="flex justify-between rounded-lg bg-white p-3 ring-1 ring-slate-200/80"><span>{d.host || d.id}</span><Badge tone="slate">{d.status}</Badge></li>)}</ul>
        )}
      </Card>
    </>
  );
}
