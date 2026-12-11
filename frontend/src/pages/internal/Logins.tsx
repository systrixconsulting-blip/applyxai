import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, ExternalLink, FlaskConical, KeyRound, Sparkles } from "lucide-react";
import { ApplyInstructionsGuide } from "../../components/ApplyInstructionsGuide";
import { TextInput } from "../../components/form";
import { Modal } from "../../components/Modal";
import { Alert, Badge, Button, Card, EmptyState, Spinner } from "../../components/ui";
import { ApplyChip, SearchChip } from "../../features/LoginStatus";
import { formatDate, formatRelative } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { staff } from "../../services/endpoints";
import type { JobSiteLogin, JobSiteSignupJob, JobSourceApplyInstructions } from "../../types";

type RegFilter = "required" | "not_required" | "all";
type StatusFilter = "" | "missing" | "added" | "ready" | "attention";

function needsRegistration(site: JobSiteLogin): boolean {
  if (typeof site.registration_required === "boolean") return site.registration_required;
  const tip = site.apply_instructions;
  return Boolean(tip?.login_required_to_search || tip?.login_required_to_apply);
}

function needsSignupAttention(site: JobSiteLogin): boolean {
  const status = site.signup_job?.status;
  return status === "needs_agent" || status === "failed"
    || status === "waiting_sms_otp" || status === "waiting_email_otp";
}

function shortHost(url: string): string {
  try {
    return new URL(url).host.replace(/^www\./, "");
  } catch {
    return url.replace(/^https?:\/\//, "").replace(/\/$/, "").slice(0, 40);
  }
}

function signupTone(status: JobSiteSignupJob["status"] | undefined): "green" | "amber" | "red" | "blue" | "slate" {
  if (status === "succeeded") return "green";
  if (status === "needs_agent" || status === "failed") return "red";
  if (status === "waiting_email_otp" || status === "waiting_sms_otp") return "amber";
  if (status === "running" || status === "queued") return "blue";
  return "slate";
}

function signupLabel(job: JobSiteSignupJob | null | undefined): string {
  if (!job) return "";
  const map: Record<JobSiteSignupJob["status"], string> = {
    queued: "Signup queued",
    running: "Creating account…",
    waiting_email_otp: "Waiting for email OTP",
    waiting_sms_otp: "Waiting for SMS OTP (chat)",
    succeeded: "Signup succeeded",
    needs_agent: "Needs agent",
    failed: "Signup failed",
  };
  return map[job.status] || job.status;
}

/**
 * The agent creates the candidate's account on each job site (the sign-up link is listed), stores the login here and
 * tests it. A tested login shows Connected and is ready to apply on. Passwords and user names are never shown to staff.
 */
export function AgentLoginsPanel({ candidateId, candidateName, onChat }: {
  candidateId: string; candidateName: string; onChat: () => void;
}) {
  const client = useQueryClient();
  const key = ["staff", "logins", candidateId] as const;
  const logins = useQuery({ queryKey: key, queryFn: () => staff.logins(candidateId), refetchInterval: 15000 });
  const [editing, setEditing] = useState<string | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [guide, setGuide] = useState<{ name: string; tip: JobSourceApplyInstructions } | null>(null);
  const [regFilter, setRegFilter] = useState<RegFilter>("required");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("");
  const [q, setQ] = useState("");
  const search = useDebounced(q.trim().toLowerCase());

  const done = (items: JobSiteLogin[]) => client.setQueryData(key, items);
  const close = () => { setEditing(null); setUsername(""); setPassword(""); };
  const save = useMutation({
    mutationFn: () => staff.saveLogin(candidateId, { site_key: editing ?? "", username, password }),
    onSuccess: (items) => { done(items); close(); },
  });
  const test = useMutation({ mutationFn: (siteKey: string) => staff.testLogin(candidateId, siteKey), onSuccess: done });
  const confirm = useMutation({
    mutationFn: (v: { siteKey: string; connected: boolean }) => staff.confirmLogin(candidateId, v.siteKey, v.connected),
    onSuccess: done,
  });
  const autoSignup = useMutation({
    mutationFn: (siteKey: string) => staff.autoSignup(candidateId, siteKey),
    onSuccess: (res) => done(res.items),
  });
  const retrySignup = useMutation({
    mutationFn: (siteKey: string) => staff.retryAutoSignup(candidateId, siteKey),
    onSuccess: (res) => done(res.items),
  });
  const completions = useQuery({
    queryKey: ["staff", "profile-completions", candidateId],
    queryFn: () => staff.profileCompletions(candidateId),
    refetchInterval: 20000,
  });
  const profileFill = useMutation({
    mutationFn: (siteKey: string) => staff.profileFill(candidateId, siteKey),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ["staff", "profile-completions", candidateId] });
    },
  });
  const completionBySite = useMemo(() => {
    const map = new Map<string, { percent: number; status: string; missing_sections: string[] }>();
    for (const row of completions.data?.items ?? []) {
      map.set(row.site_key, row);
    }
    return map;
  }, [completions.data]);

  const items = useMemo(
    () => (logins.data ?? []).filter((i) => i.added || !i.custom),
    [logins.data],
  );
  const required = useMemo(() => items.filter((i) => needsRegistration(i)), [items]);
  const notRequired = useMemo(() => items.filter((i) => !needsRegistration(i)), [items]);
  const statusCounts = useMemo(() => {
    const pool = regFilter === "required" ? required
      : regFilter === "not_required" ? notRequired
        : items;
    let missing = 0;
    let added = 0;
    let ready = 0;
    let attention = 0;
    for (const site of pool) {
      if (!site.added) missing += 1;
      else added += 1;
      if (site.ready_to_apply) ready += 1;
      if (needsSignupAttention(site)) attention += 1;
    }
    return { missing, added, ready, attention, total: pool.length };
  }, [items, required, notRequired, regFilter]);

  const rows = useMemo(() => {
    return items.filter((site) => {
      const needsAccount = needsRegistration(site);
      if (regFilter === "required" && !needsAccount) return false;
      if (regFilter === "not_required" && needsAccount) return false;
      if (statusFilter === "missing" && site.added) return false;
      if (statusFilter === "added" && !site.added) return false;
      if (statusFilter === "ready" && !site.ready_to_apply) return false;
      if (statusFilter === "attention" && !needsSignupAttention(site)) return false;
      if (!search) return true;
      const hay = [
        site.site_name,
        site.site_key,
        site.website_url || "",
        site.career_page_url || "",
        site.signup_url || "",
        site.signup_job?.status || "",
        site.test_status || "",
      ].join(" ").toLowerCase();
      return hay.includes(search);
    });
  }, [items, regFilter, statusFilter, search]);

  const added = items.filter((i) => i.added).length;
  const connected = items.filter((i) => i.ready_to_apply).length;
  const needsAttention = required.filter((i) => needsSignupAttention(i));
  const missing = required.filter((i) => !i.added && !i.custom);
  const error = save.error ?? test.error ?? confirm.error ?? autoSignup.error ?? retrySignup.error;
  const editingSite = editing ? items.find((s) => s.site_key === editing) : null;

  const filterBtn = (active: boolean, activeClass: string) =>
    active
      ? `rounded-lg ${activeClass} px-3 py-1.5 text-xs font-medium text-white`
      : "rounded-lg bg-white px-3 py-1.5 text-xs font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50";

  return (
    <>
    <Card
      title="Job site logins"
      actions={(
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={connected > 0 ? "green" : "slate"}>{connected} ready to apply</Badge>
          <Badge tone={added > 0 ? "green" : "red"}>{added > 0 ? `${added} added` : "None added"}</Badge>
        </div>
      )}
    >
      <p className="mb-4 text-sm text-slate-600">
        Sources are split by whether {candidateName} needs a board account. Auto-create uses a strong password saved in the
        vault, email OTP from dedicated Gmail, and SMS OTP via chat. Passwords are never shown here.
      </p>

      {needsAttention.length > 0 ? (
        <div className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-950">
          <p className="font-medium">Signup needs attention</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-amber-900/90">
            {needsAttention.slice(0, 5).map((s) => (
              <li key={s.site_key}>
                {s.site_name}: {signupLabel(s.signup_job)}
                {s.signup_job?.error_summary ? ` — ${s.signup_job.error_summary}` : ""}
              </li>
            ))}
          </ul>
          {needsAttention.some((s) => s.signup_job?.status === "waiting_sms_otp") ? (
            <p className="mt-2 text-xs">
              Waiting on SMS OTP — ask the candidate in{" "}
              <button type="button" onClick={onChat} className="font-medium text-brand-700 hover:underline">chat</button>
              {" "}to reply with the code.
            </p>
          ) : null}
        </div>
      ) : null}

      <div className="mb-4 flex flex-wrap items-end gap-3">
        <div className="min-w-[14rem] flex-1">
          <TextInput
            label="Search sources"
            value={q}
            onChange={setQ}
            placeholder="Name, key, website, or career URL"
          />
        </div>
        <div className="flex flex-wrap gap-2 pb-0.5">
          {(
            [
              { id: "required" as RegFilter, label: `Needs account (${required.length})`, active: "bg-amber-600" },
              { id: "not_required" as RegFilter, label: `No account needed (${notRequired.length})`, active: "bg-brand-600" },
              { id: "all" as RegFilter, label: `All (${items.length})`, active: "bg-slate-800" },
            ]
          ).map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setRegFilter(opt.id)}
              className={filterBtn(regFilter === opt.id, opt.active)}
            >
              {opt.label}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap gap-2 pb-0.5">
          {(
            [
              { id: "" as StatusFilter, label: `Any status (${statusCounts.total})` },
              { id: "missing" as StatusFilter, label: `Not added (${statusCounts.missing})` },
              { id: "added" as StatusFilter, label: `Added (${statusCounts.added})` },
              { id: "ready" as StatusFilter, label: `Ready (${statusCounts.ready})` },
              { id: "attention" as StatusFilter, label: `Needs attention (${statusCounts.attention})` },
            ]
          ).map((opt) => (
            <button
              key={opt.id || "status-all"}
              type="button"
              onClick={() => setStatusFilter(opt.id)}
              className={filterBtn(statusFilter === opt.id, "bg-slate-700")}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {error && <div className="mb-3"><Alert kind="error">{errorMessage(error)}</Alert></div>}
      {logins.isPending ? <Spinner /> : logins.error ? <Alert kind="error">{errorMessage(logins.error)}</Alert> : (
        <>
          {rows.length === 0 ? (
            <EmptyState title="No matches">
              {items.length === 0
                ? "No job sources in this list yet."
                : "Try a different search or filter."}
            </EmptyState>
          ) : (
            <div className="overflow-x-auto rounded-lg ring-1 ring-slate-200">
              <div className="max-h-[560px] overflow-y-auto">
                <table className="min-w-[72rem] w-full text-sm">
                  <thead className="sticky top-0 z-10">
                    <tr className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <th className="px-3 py-2">Source</th>
                      <th className="px-3 py-2">Links</th>
                      <th className="px-3 py-2">Account</th>
                      <th className="px-3 py-2">Login status</th>
                      <th className="px-3 py-2">Signup</th>
                      <th className="px-3 py-2">Profile</th>
                      <th className="px-3 py-2 text-right"><span className="sr-only">Actions</span></th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {rows.map((site) => {
                      const open = editing === site.site_key;
                      const testing = test.isPending && test.variables === site.site_key;
                      const job = site.signup_job;
                      const autoBusy =
                        (autoSignup.isPending && autoSignup.variables === site.site_key)
                        || (retrySignup.isPending && retrySignup.variables === site.site_key);
                      const showAccountActions = needsRegistration(site);
                      return (
                        <tr key={site.site_key} className="align-top transition-colors hover:bg-brand-50/30 [&>td]:align-top">
                          <td className="max-w-[16rem] px-3 py-3">
                            <p className="font-medium text-slate-900">{site.site_name}</p>
                            <p className="mt-0.5 truncate text-xs text-slate-500">{site.site_key}</p>
                            <p className="mt-1 text-xs text-slate-500">
                              {site.added
                                ? `${site.added_by === "agent" || site.added_by === "system" ? "Added by automation/agent" : "Added by the candidate"}${site.updated_at ? ` · ${formatDate(site.updated_at)}` : ""}`
                                : "No login saved"}
                              {site.tested_at && site.test_status !== "untested" ? ` · tested ${formatRelative(site.tested_at)}` : ""}
                            </p>
                            {site.test_error && site.test_status !== "connected" ? (
                              <p className="mt-0.5 text-xs text-amber-700">{site.test_error}</p>
                            ) : null}
                          </td>
                          <td className="px-3 py-3">
                            <div className="flex flex-col gap-1">
                              {site.website_url ? (
                                <a
                                  className="inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"
                                  href={site.website_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  title={site.website_url}
                                >
                                  <ExternalLink className="h-3 w-3 shrink-0" aria-hidden />
                                  Website
                                  <span className="font-normal text-slate-500">· {shortHost(site.website_url)}</span>
                                </a>
                              ) : (
                                <span className="text-xs text-slate-400">Website not set</span>
                              )}
                              {site.career_page_url ? (
                                <a
                                  className="inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"
                                  href={site.career_page_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  title={site.career_page_url}
                                >
                                  <ExternalLink className="h-3 w-3 shrink-0" aria-hidden />
                                  Career page
                                  <span className="font-normal text-slate-500">· {shortHost(site.career_page_url)}</span>
                                </a>
                              ) : (
                                <span className="text-xs text-slate-400">No career page</span>
                              )}
                            </div>
                          </td>
                          <td className="whitespace-nowrap px-3 py-3">
                            <div className="flex flex-col gap-1.5">
                              <Badge tone={needsRegistration(site) ? "amber" : "green"}>
                                {needsRegistration(site) ? "Needs account" : "No account needed"}
                              </Badge>
                              <SearchChip site={site} />
                            </div>
                          </td>
                          <td className="px-3 py-3">
                            <ApplyChip site={site} />
                          </td>
                          <td className="px-3 py-3">
                            {job ? (
                              <div>
                                <Badge tone={signupTone(job.status)}>{signupLabel(job)}</Badge>
                                {job.error_summary && job.status !== "succeeded" ? (
                                  <p className="mt-1 max-w-[14rem] text-xs text-amber-800" title={job.error_summary}>
                                    {job.error_summary}
                                  </p>
                                ) : null}
                              </div>
                            ) : (
                              <span className="text-xs text-slate-400">—</span>
                            )}
                          </td>
                          <td className="px-3 py-3">
                            {(() => {
                              const c = completionBySite.get(site.site_key);
                              if (!site.added) return <span className="text-xs text-slate-400">—</span>;
                              if (!c) return <span className="text-xs text-slate-400">Not filled</span>;
                              return (
                                <div>
                                  <Badge tone={c.percent >= (completions.data?.apply_gate_percent ?? 40) ? "green" : "amber"}>
                                    {c.percent}% · {c.status}
                                  </Badge>
                                  {c.missing_sections?.length ? (
                                    <p className="mt-1 max-w-[12rem] truncate text-xs text-slate-500" title={c.missing_sections.join(", ")}>
                                      Missing: {c.missing_sections.slice(0, 3).join(", ")}
                                      {c.missing_sections.length > 3 ? "…" : ""}
                                    </p>
                                  ) : null}
                                </div>
                              );
                            })()}
                          </td>
                          <td className="px-3 py-3 text-right">
                            <div className="flex flex-wrap items-center justify-end gap-1.5">
                              {site.apply_instructions?.summary ? (
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => setGuide({ name: site.site_name, tip: site.apply_instructions! })}
                                  aria-label={`Instructions for ${site.site_name}`}
                                >
                                  <BookOpen className="h-4 w-4" aria-hidden /> Instructions
                                </Button>
                              ) : null}
                              {site.signup_url && needsRegistration(site) ? (
                                <a
                                  href={site.signup_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  title={site.signup_exact ? "Open the site's sign-up page" : "Open the site to find its sign-up page"}
                                  aria-label={`${site.signup_exact ? "Create account on" : "Open"} ${site.site_name}`}
                                  className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-brand-700 ring-1 ring-brand-200 hover:bg-brand-50"
                                >
                                  <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                                  {site.signup_exact ? "Create account" : "Open site"}
                                </a>
                              ) : null}
                              {showAccountActions && site.auto_signup_supported && !site.ready_to_apply ? (
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  loading={autoBusy}
                                  disabled={autoSignup.isPending || retrySignup.isPending}
                                  onClick={() => {
                                    if (job && (job.status === "waiting_email_otp" || job.status === "needs_agent" || job.status === "failed")) {
                                      retrySignup.mutate(site.site_key);
                                    } else {
                                      autoSignup.mutate(site.site_key);
                                    }
                                  }}
                                  aria-label={`Auto create ${site.site_name} account`}
                                >
                                  <Sparkles className="h-4 w-4" aria-hidden />
                                  {job?.status === "waiting_email_otp"
                                    ? "Poll email OTP"
                                    : job?.status === "needs_agent" || job?.status === "failed"
                                      ? "Retry auto create"
                                      : "Auto create"}
                                </Button>
                              ) : null}
                              {showAccountActions && site.auto_signup_assisted_only && !site.auto_signup_supported && !site.ready_to_apply ? (
                                <Badge tone="slate">Assisted only</Badge>
                              ) : null}
                              {site.added ? (
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  loading={profileFill.isPending && profileFill.variables === site.site_key}
                                  disabled={profileFill.isPending}
                                  onClick={() => profileFill.mutate(site.site_key)}
                                  aria-label={`Fill ${site.site_name} profile from Master Profile`}
                                >
                                  <Sparkles className="h-4 w-4" aria-hidden /> Fill profile
                                </Button>
                              ) : null}
                              {site.added && !site.ready_to_apply ? (
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  loading={testing}
                                  disabled={test.isPending}
                                  onClick={() => test.mutate(site.site_key)}
                                  aria-label={`Test ${site.site_name} login`}
                                >
                                  <FlaskConical className="h-4 w-4" aria-hidden /> Test login
                                </Button>
                              ) : null}
                              {site.added && (site.test_status === "failed" || site.test_status === "blocked") ? (
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  loading={confirm.isPending && confirm.variables?.siteKey === site.site_key}
                                  onClick={() => confirm.mutate({ siteKey: site.site_key, connected: true })}
                                  aria-label={`Mark ${site.site_name} connected`}
                                >
                                  Mark connected
                                </Button>
                              ) : null}
                              {showAccountActions ? (
                                <Button
                                  size="sm"
                                  variant="secondary"
                                  onClick={() => { close(); if (!open) setEditing(site.site_key); }}
                                  aria-label={`${site.added ? "Change" : "Add"} ${site.site_name} login`}
                                >
                                  <KeyRound className="h-4 w-4" aria-hidden /> {site.added ? "Change" : "Add login"}
                                </Button>
                              ) : null}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {editingSite ? (
            <form
              className="mt-4 space-y-3 rounded-lg bg-slate-50 p-4 ring-1 ring-inset ring-slate-200"
              onSubmit={(e) => { e.preventDefault(); save.mutate(); }}
            >
              <p className="text-sm font-medium text-slate-900">
                {editingSite.added ? "Change" : "Add"} the {editingSite.site_name} login you created for {candidateName}
              </p>
              <div className="grid gap-3 sm:grid-cols-2">
                <TextInput label="User name or email" value={username} maxLength={255} autoComplete="off" onChange={setUsername} />
                <TextInput
                  label="Password" type="password" value={password} maxLength={256} autoComplete="new-password"
                  configured={editingSite.added} configuredMessage="Saved. Leave blank to keep it." onChange={setPassword}
                />
              </div>
              <div className="flex gap-2">
                <Button type="submit" loading={save.isPending} disabled={!username.trim() || (!editingSite.added && !password)}>
                  Save login
                </Button>
                <Button type="button" variant="ghost" onClick={close}>Cancel</Button>
              </div>
            </form>
          ) : null}

          <p className="mt-3 text-xs text-slate-500">
            Showing {rows.length.toLocaleString()} of {statusCounts.total.toLocaleString()}
            {regFilter === "all" ? " sources" : regFilter === "required" ? " account-required sources" : " no-account sources"}
            {search ? ` matching “${q.trim()}”` : ""}
          </p>

          {regFilter !== "not_required" && missing.length > 0 && (
            <p className="mt-2 text-sm text-slate-600">
              {missing.slice(0, 2).map((m) => m.site_name).join(" and ")} {missing.length > 2 ? "and others " : ""}
              {missing.length === 1 ? "is" : "are"} not added yet — use Auto create when supported, or finish manually.
            </p>
          )}
        </>
      )}
    </Card>
    <Modal open={Boolean(guide)} onClose={() => setGuide(null)} title={`Apply guide · ${guide?.name || ""}`} size="xl">
      {guide?.tip ? <ApplyInstructionsGuide tip={guide.tip} /> : null}
    </Modal>
    </>
  );
}
