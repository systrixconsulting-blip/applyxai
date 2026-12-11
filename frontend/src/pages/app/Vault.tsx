import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { AgentCredentialsPanel } from "../../components/AgentCredentialsPanel";
import { TextInput } from "../../components/form";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { JobLoginsCard } from "../../features/JobLoginsCard";
import { isDesktop } from "../../lib/desktop";
import { errorMessage } from "../../services/api";
import { gmail, resumes } from "../../services/endpoints";

/** Credentials vault: Gmail, job-site logins, and related agent handover tools. */
export function VaultPage() {
  return (
    <>
      <PageHeader
        title="Vault"
        description="Gmail, LinkedIn, Naukri, and other job-site logins in one place. Passwords are stored encrypted and are never shown again."
      />
      <GmailCard />
      <PortalTasksCard />
      <MailViewerCard />
      <SkipReasonsCard />
      <AutoResumeCard />
      <JobLoginsCard />
      {isDesktop ? (
        <div className="mt-6">
          <AgentCredentialsPanel />
        </div>
      ) : (
        <Card className="mt-6">
          <p className="text-sm text-slate-600">
            Portal and board logins used by <strong>server automation</strong> are stored in Job logins / vault above.
            Desktop is only needed for live interview and optional local viewing — not for applying.
          </p>
        </Card>
      )}
    </>
  );
}

function GmailCard() {
  const client = useQueryClient();
  const toast = useToast();
  const [address, setAddress] = useState("");
  const [appPassword, setAppPassword] = useState("");
  const query = useQuery({ queryKey: ["gmail"], queryFn: () => gmail.status() });

  const store = useMutation({
    mutationFn: () => gmail.store({ address: address.trim(), app_password: appPassword }),
    onSuccess: () => {
      toast.success("Gmail address stored.");
      setAddress("");
      setAppPassword("");
      void client.invalidateQueries({ queryKey: ["gmail"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const handover = useMutation({
    mutationFn: () => gmail.handoverComplete(),
    onSuccess: () => {
      toast.success("Handover complete. Rotate your Gmail password and save a new app password above.");
      void client.invalidateQueries({ queryKey: ["gmail"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <Card title="Dedicated Gmail" className="mb-6">
      {query.isLoading ? <Spinner /> : query.error ? (
        <Alert kind="error">{errorMessage(query.error)}</Alert>
      ) : (
        <div className="space-y-3">
          <Alert kind="info">Create a NEW Gmail only for job applications — not your personal Gmail. Steps: Google Account → Security → 2-Step Verification → App passwords → generate a 16-char password.</Alert>
          {query.data?.configured ? (
            <p className="text-sm text-slate-700">
              Connected as <strong>{query.data.address}</strong> · Status: <strong>{query.data.status || "active"}</strong>. Your agent can use it to contact employers on your behalf.
            </p>
          ) : (
            <p className="text-sm text-slate-700">
              Add a dedicated Gmail address and an app password so your agent can contact employers for you. The password is stored encrypted and never shown again.
            </p>
          )}
          <TextInput label="Gmail address" value={address} onChange={setAddress} placeholder="you@gmail.com" />
          <TextInput label="App password" value={appPassword} onChange={setAppPassword} type="password" placeholder="16-character app password" />
          <div className="flex flex-wrap gap-2">
            <Button loading={store.isPending} disabled={!address.trim() || !appPassword.trim()} onClick={() => store.mutate()}>
              Save Gmail
            </Button>
            {query.data?.configured && (query.data.status === "handed_over" || query.data.status === "pending_reveal") && (
              <Button variant="secondary" loading={handover.isPending} onClick={() => handover.mutate()}>
                Confirm handover complete
              </Button>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}

function PortalTasksCard() {
  const tasks = useQuery({ queryKey: ["gmail", "tasks"], queryFn: () => gmail.portalTasks() });
  if (tasks.isLoading) return <Card title="Portal logins needed" className="mb-6"><Spinner /></Card>;
  return (
    <Card title="Portal logins needed" className="mb-6">
      {(tasks.data ?? []).length === 0 ? <EmptyState title="No portal logins needed">When a job needs an account, it will appear here.</EmptyState> : (
        <ul className="space-y-2">{(tasks.data ?? []).map((t: any) => (
          <li key={t.id} className="flex justify-between rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200/80"><span>Portal {String(t.portal_id).slice(0, 8)} · {t.username || "account pending"}</span><Badge tone={t.status === "created" ? "green" : "amber"}>{t.status}</Badge></li>
        ))}</ul>
      )}
      <div className="mt-3 rounded-lg bg-blue-50 p-3 text-sm text-slate-700 ring-1 ring-blue-200">If your agent pauses for a login or OTP, use <strong>Executions → takeover</strong> in the internal panel — you will see an "action needed" ping in Discussions.</div>
    </Card>
  );
}

function MailViewerCard() {
  const mail = useQuery({ queryKey: ["gmail", "mail"], queryFn: () => gmail.mailLog() });
  return (
    <Card title="Mail applications sent" className="mb-6">
      {(mail.data ?? []).length === 0 ? <EmptyState title="No mail applies yet" /> : (
        <ul className="space-y-2">{(mail.data ?? []).map((m: any) => <li key={m.id} className="flex justify-between rounded-lg bg-white p-3 ring-1 ring-slate-200/80"><span>{m.to_email} · {m.subject}</span><Badge tone="slate">{m.status}</Badge></li>)}</ul>
      )}
    </Card>
  );
}

function SkipReasonsCard() {
  const skips = useQuery({ queryKey: ["gmail", "skips"], queryFn: () => gmail.skipReasons() });
  const items = skips.data ?? [];
  if (!items.length) return null;
  return (
    <Card title="Why jobs were skipped" className="mb-6">
      <ul className="space-y-2">{items.map((s: any) => <li key={s.id} className="rounded-lg bg-white p-3 text-sm ring-1 ring-slate-200/80"><span>Job {String(s.job_id).slice(0, 8)}</span><p className="text-slate-600">{s.reason}</p></li>)}</ul>
    </Card>
  );
}

function AutoResumeCard() {
  const toast = useToast();
  const client = useQueryClient();
  const [building, setBuilding] = useState(false);
  const build = async () => {
    setBuilding(true);
    try {
      const data = await resumes.list();
      const list = data.resumes ?? [];
      if (!list.length) { toast.error("Add a master resume first, or upload your CV in Resumes."); return; }
      await resumes.aiPreview({ resume_id: list[0].id, job_description: "Auto-build from profile" });
      toast.success("Auto-resume built from your profile. The agent will use tailored versions per job.");
      void client.invalidateQueries({ queryKey: ["resumes"] });
    } catch (e) { toast.error(errorMessage(e)); } finally { setBuilding(false); }
  };
  return (
    <Card title="Auto resume" className="mb-6">
      <p className="mb-3 text-sm text-slate-600">The system auto-builds a tailored resume per job from your profile — no manual upload needed per job.</p>
      <Button loading={building} onClick={build}>Auto-build from my profile</Button>
    </Card>
  );
}
