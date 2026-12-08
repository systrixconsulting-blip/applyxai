import { useEffect, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertOctagon, ChevronLeft, ChevronRight, Inbox, KeyRound, Mail, Paperclip, PenSquare, RefreshCw, Reply, Search, Send, Upload,
} from "lucide-react";
import { Modal } from "../../components/Modal";
import { Alert, Badge, Button, EmptyState, Spinner, cx } from "../../components/ui";
import { Select, TextArea, TextInput } from "../../components/form";
import { useToast } from "../../components/Toast";
import { formatDateTime, formatRelative } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { staffPortals } from "../../services/endpoints";
import type { MailFolder, MailMessage, MailSummary, SentMail } from "../../types";

type Folder = MailFolder | "outbox";

const FOLDERS: { id: Folder; label: string; icon: typeof Inbox; hint: string }[] = [
  { id: "inbox", label: "Inbox", icon: Inbox, hint: "Mail received by the candidate's Gmail" },
  { id: "sent", label: "Sent", icon: Send, hint: "Mail sent from the candidate's Gmail" },
  { id: "spam", label: "Spam", icon: AlertOctagon, hint: "Gmail's spam folder — portals sometimes land here" },
  { id: "outbox", label: "Applications sent", icon: Upload, hint: "Application emails sent from ApplyXAI" },
];

function sender(from: { name: string; email: string }): string {
  return from.name || from.email || "Unknown sender";
}

function initials(text: string): string {
  const parts = text.replace(/@.*/, "").split(/[\s._-]+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "?") + (parts[1]?.[0] ?? "")).toUpperCase();
}

function when(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  const sameDay = d.toDateString() === new Date().toDateString();
  return sameDay ? d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : d.toLocaleDateString([], { month: "short", day: "numeric" });
}

function size(bytes: number): string {
  return bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}

export function MailboxPanel({ candidateId, candidateName }: { candidateId: string; candidateName: string }) {
  const client = useQueryClient();
  const toast = useToast();
  const [folder, setFolder] = useState<Folder>("inbox");
  const [draftQ, setDraftQ] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<string | null>(null);
  const [compose, setCompose] = useState<{ to: string; subject: string; body: string } | null>(null);
  const [setup, setSetup] = useState(false);

  const gmail = useQuery({ queryKey: ["staff", "portals", "gmail", candidateId], queryFn: () => staffPortals.gmailStatus(candidateId) });
  const configured = Boolean(gmail.data?.configured);
  const outbox = useQuery({ queryKey: ["staff", "portals", "mail", candidateId], queryFn: () => staffPortals.mailHistory(candidateId) });
  const live = folder !== "outbox";
  const list = useQuery({
    queryKey: ["staff", "mailbox", candidateId, folder, q, page],
    queryFn: () => staffPortals.mailbox(candidateId, { folder, q, page }),
    enabled: configured && live,
    retry: false,
  });
  const message = useQuery({
    queryKey: ["staff", "mailbox", candidateId, "message", folder, selected],
    queryFn: () => staffPortals.mailMessage(candidateId, selected as string, folder),
    enabled: configured && live && Boolean(selected),
    retry: false,
  });

  useEffect(() => { setSelected(null); setPage(1); }, [folder, q]);

  const choose = (next: Folder) => { setFolder(next); setDraftQ(""); setQ(""); };
  const search = (e: FormEvent) => { e.preventDefault(); setQ(draftQ.trim()); };
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ["staff", "mailbox", candidateId] });
    void client.invalidateQueries({ queryKey: ["staff", "portals", "mail", candidateId] });
  };

  const sentMail = outbox.data ?? [];
  const outboxRows = sentMail.filter((m) => {
    const needle = q.toLowerCase();
    return !needle || `${m.subject} ${m.to_email} ${m.body}`.toLowerCase().includes(needle);
  });
  const outboxSelected = outboxRows.find((m) => m.id === selected) ?? null;

  const replyTo = (m: MailMessage) => setCompose({
    to: m.from.email,
    subject: /^re:/i.test(m.subject) ? m.subject : `Re: ${m.subject}`,
    body: `\n\n— On ${formatDateTime(m.date)}, ${sender(m.from)} wrote:\n${m.body.split("\n").map((l) => `> ${l}`).join("\n")}`,
  });

  if (gmail.isLoading) return <Spinner />;

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 rounded-xl bg-white p-4 shadow-sm ring-1 ring-slate-200/80 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-center gap-3">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-brand-50 text-brand-700"><Mail className="h-5 w-5" aria-hidden /></span>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-900">{configured ? gmail.data?.address : `${candidateName}'s mailbox`}</p>
            <p className="text-xs text-slate-500">
              {configured ? "Dedicated job Gmail — read only here, opening mail never marks it as read." : "No dedicated Gmail connected yet."}
            </p>
          </div>
          {configured && <Badge tone="green">Connected</Badge>}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => setCompose({ to: "", subject: "", body: "" })}><PenSquare className="h-4 w-4" aria-hidden /> Compose</Button>
          {configured && <Button size="sm" variant="secondary" onClick={refresh}><RefreshCw className="h-4 w-4" aria-hidden /> Refresh</Button>}
          <Button size="sm" variant="secondary" onClick={() => setSetup(true)}><KeyRound className="h-4 w-4" aria-hidden /> {configured ? "Gmail settings" : "Connect Gmail"}</Button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-[13rem_minmax(0,22rem)_minmax(0,1fr)]">
        <nav aria-label="Mail folders" className="flex gap-1 overflow-x-auto rounded-xl bg-white p-2 shadow-sm ring-1 ring-slate-200/80 lg:flex-col">
          {FOLDERS.map(({ id, label, icon: Icon, hint }) => {
            const disabled = id !== "outbox" && !configured;
            return (
              <button key={id} type="button" disabled={disabled} title={hint} onClick={() => choose(id)} aria-current={folder === id ? "page" : undefined}
                      className={cx("flex shrink-0 items-center gap-2 rounded-lg px-3 py-2 text-left text-sm font-medium transition-colors disabled:opacity-40",
                        folder === id ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-50")}>
                <Icon className="h-4 w-4" aria-hidden />
                <span className="flex-1 whitespace-nowrap">{label}</span>
                {id === "outbox" && sentMail.length > 0 && <span className="text-xs tabular-nums text-slate-500">{sentMail.length}</span>}
                {id === "inbox" && folder === "inbox" && list.data && list.data.folder_total > 0 && <span className="text-xs tabular-nums text-slate-500">{list.data.folder_total}</span>}
              </button>
            );
          })}
        </nav>

        <section aria-label="Messages" className="flex min-h-[28rem] flex-col overflow-hidden rounded-xl bg-white shadow-sm ring-1 ring-slate-200/80">
          <form onSubmit={search} className="relative border-b border-slate-100 p-2">
            <Search className="pointer-events-none absolute left-5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
            <input aria-label="Search mail" value={draftQ} onChange={(e) => setDraftQ(e.target.value)}
                   placeholder={live ? "Search this folder" : "Search sent applications"}
                   className="w-full rounded-lg bg-slate-50 py-2 pl-9 pr-3 text-sm ring-1 ring-slate-200 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-500" />
          </form>
          <div className="flex-1 overflow-y-auto">
            {live ? (
              !configured ? (
                <EmptyState icon={<Mail className="h-8 w-8" />} title="Connect a Gmail first">
                  Store the candidate&apos;s dedicated Gmail and app password to read its mail here.
                </EmptyState>
              ) : list.isLoading ? <Spinner /> : list.error ? (
                <div className="p-3"><Alert kind="error">{errorMessage(list.error)}</Alert></div>
              ) : (list.data?.items ?? []).length === 0 ? (
                <EmptyState icon={<Inbox className="h-8 w-8" />} title={q ? "No messages match" : "This folder is empty"}>
                  {q ? "Try different words." : "New mail appears here after you refresh."}
                </EmptyState>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {(list.data?.items ?? []).map((m: MailSummary) => (
                    <li key={m.uid}>
                      <button type="button" onClick={() => setSelected(m.uid)} aria-current={selected === m.uid ? "true" : undefined}
                              className={cx("flex w-full gap-3 px-3 py-3 text-left transition-colors hover:bg-slate-50", selected === m.uid && "bg-brand-50/60")}>
                        <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-100 text-xs font-semibold text-slate-600">{initials(sender(m.from))}</span>
                        <span className="min-w-0 flex-1">
                          <span className="flex items-baseline justify-between gap-2">
                            <span className={cx("truncate text-sm", m.unread ? "font-semibold text-slate-900" : "text-slate-700")}>{folder === "sent" ? `To: ${m.to || "—"}` : sender(m.from)}</span>
                            <span className="shrink-0 text-xs text-slate-500">{when(m.date)}</span>
                          </span>
                          <span className={cx("block truncate text-sm", m.unread ? "font-medium text-slate-900" : "text-slate-600")}>{m.subject}</span>
                        </span>
                        {m.unread && <span className="mt-2 h-2 w-2 shrink-0 rounded-full bg-brand-600" aria-label="Unread" />}
                      </button>
                    </li>
                  ))}
                </ul>
              )
            ) : outbox.isLoading ? <Spinner /> : outboxRows.length === 0 ? (
              <EmptyState icon={<Upload className="h-8 w-8" />} title={q ? "No messages match" : "No applications emailed yet"}>
                Application emails sent from ApplyXAI for this candidate are kept here.
              </EmptyState>
            ) : (
              <ul className="divide-y divide-slate-100">
                {outboxRows.map((m: SentMail) => (
                  <li key={m.id}>
                    <button type="button" onClick={() => setSelected(m.id)} aria-current={selected === m.id ? "true" : undefined}
                            className={cx("flex w-full flex-col gap-0.5 px-3 py-3 text-left transition-colors hover:bg-slate-50", selected === m.id && "bg-brand-50/60")}>
                      <span className="flex items-baseline justify-between gap-2">
                        <span className="truncate text-sm font-medium text-slate-800">To: {m.to_email}</span>
                        <span className="shrink-0 text-xs text-slate-500">{m.created_at ? when(m.created_at) : ""}</span>
                      </span>
                      <span className="truncate text-sm text-slate-600">{m.subject}</span>
                      <span><Badge tone={m.status === "sent" ? "green" : m.status === "failed" ? "red" : "slate"}>{m.status}</Badge></span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          {live && configured && list.data && list.data.total > list.data.page_size && (
            <div className="flex items-center justify-between border-t border-slate-100 px-3 py-2 text-xs text-slate-600">
              <span>{(page - 1) * list.data.page_size + 1}–{Math.min(page * list.data.page_size, list.data.total)} of {list.data.total}</span>
              <span className="flex gap-1">
                <Button size="sm" variant="secondary" aria-label="Newer" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft className="h-4 w-4" aria-hidden /></Button>
                <Button size="sm" variant="secondary" aria-label="Older" disabled={page * list.data.page_size >= list.data.total} onClick={() => setPage(page + 1)}><ChevronRight className="h-4 w-4" aria-hidden /></Button>
              </span>
            </div>
          )}
        </section>

        <section aria-label="Message" className="min-h-[28rem] rounded-xl bg-white shadow-sm ring-1 ring-slate-200/80">
          {live ? (
            !selected ? <EmptyState icon={<Mail className="h-8 w-8" />} title="Select a message">Pick a message on the left to read it.</EmptyState>
              : message.isLoading ? <Spinner /> : message.error ? <div className="p-4"><Alert kind="error">{errorMessage(message.error)}</Alert></div>
              : message.data ? (
                <article className="flex h-full flex-col">
                  <header className="border-b border-slate-100 p-4">
                    <div className="flex items-start justify-between gap-3">
                      <h3 className="text-lg font-semibold leading-snug text-slate-900">{message.data.subject}</h3>
                      {folder !== "sent" && <Button size="sm" variant="secondary" onClick={() => replyTo(message.data as MailMessage)}><Reply className="h-4 w-4" aria-hidden /> Reply</Button>}
                    </div>
                    <dl className="mt-3 grid grid-cols-[3rem_minmax(0,1fr)] gap-y-1 text-sm">
                      <dt className="text-slate-500">From</dt><dd className="truncate text-slate-800">{sender(message.data.from)}{message.data.from.name && <span className="text-slate-500"> &lt;{message.data.from.email}&gt;</span>}</dd>
                      <dt className="text-slate-500">To</dt><dd className="truncate text-slate-800">{message.data.to || "—"}</dd>
                      {message.data.cc && (<><dt className="text-slate-500">Cc</dt><dd className="truncate text-slate-800">{message.data.cc}</dd></>)}
                      <dt className="text-slate-500">Date</dt><dd className="text-slate-800">{formatDateTime(message.data.date)}{message.data.date ? ` · ${formatRelative(message.data.date)}` : ""}</dd>
                    </dl>
                  </header>
                  <div className="flex-1 overflow-y-auto whitespace-pre-wrap break-words p-4 text-sm leading-relaxed text-slate-800">
                    {message.data.body || <span className="text-slate-500">This message has no readable text.</span>}
                    {message.data.truncated && <p className="mt-3 text-xs text-slate-500">Long message — shortened here.</p>}
                  </div>
                  {message.data.attachments.length > 0 && (
                    <footer className="border-t border-slate-100 p-3">
                      <ul className="flex flex-wrap gap-2">
                        {message.data.attachments.map((a, i) => (
                          <li key={`${a.name}-${i}`} className="inline-flex items-center gap-1.5 rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs text-slate-700 ring-1 ring-slate-200">
                            <Paperclip className="h-3.5 w-3.5" aria-hidden /> {a.name} <span className="text-slate-400">{size(a.size)}</span>
                          </li>
                        ))}
                      </ul>
                    </footer>
                  )}
                </article>
              ) : null
          ) : !outboxSelected ? (
            <EmptyState icon={<Upload className="h-8 w-8" />} title="Select a message">Pick an application email to see exactly what was sent.</EmptyState>
          ) : (
            <article className="flex h-full flex-col">
              <header className="border-b border-slate-100 p-4">
                <div className="flex items-start justify-between gap-3">
                  <h3 className="text-lg font-semibold leading-snug text-slate-900">{outboxSelected.subject}</h3>
                  <Badge tone={outboxSelected.status === "sent" ? "green" : outboxSelected.status === "failed" ? "red" : "slate"}>{outboxSelected.status}</Badge>
                </div>
                <p className="mt-2 text-sm text-slate-600">To <strong className="text-slate-800">{outboxSelected.to_email}</strong>{outboxSelected.created_at ? ` · ${formatDateTime(outboxSelected.created_at)}` : ""}</p>
              </header>
              {outboxSelected.error_message && <div className="p-4 pb-0"><Alert kind="error">{outboxSelected.error_message}</Alert></div>}
              <div className="flex-1 overflow-y-auto whitespace-pre-wrap break-words p-4 text-sm leading-relaxed text-slate-800">
                {outboxSelected.body || <span className="text-slate-500">The text of this message was not kept (sent before mail history was saved).</span>}
              </div>
              {outboxSelected.attachment_name && (
                <footer className="border-t border-slate-100 p-3">
                  <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs text-slate-700 ring-1 ring-slate-200"><Paperclip className="h-3.5 w-3.5" aria-hidden /> {outboxSelected.attachment_name}</span>
                </footer>
              )}
            </article>
          )}
        </section>
      </div>

      <ComposeModal state={compose} candidateId={candidateId} onClose={() => setCompose(null)}
                    onSent={() => { setCompose(null); choose("outbox"); refresh(); }} toast={toast} />
      <GmailModal open={setup} onClose={() => setSetup(false)} candidateId={candidateId} configured={configured} address={gmail.data?.address ?? ""}
                  onChanged={() => { void client.invalidateQueries({ queryKey: ["staff", "portals"] }); refresh(); }} />
    </div>
  );
}

function ComposeModal({ state, candidateId, onClose, onSent, toast }: {
  state: { to: string; subject: string; body: string } | null; candidateId: string; onClose: () => void; onSent: () => void;
  toast: ReturnType<typeof useToast>;
}) {
  const [to, setTo] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [jobId, setJobId] = useState("");
  const [resumeId, setResumeId] = useState("");
  const options = useQuery({
    queryKey: ["staff", "portals", "mail-apply-options", candidateId],
    queryFn: () => staffPortals.mailApplyOptions(candidateId),
    enabled: state !== null,
  });
  useEffect(() => { if (state) { setTo(state.to); setSubject(state.subject); setBody(state.body); setJobId(""); } }, [state]);
  useEffect(() => {
    // Attach the candidate's default resume unless the agent picks another.
    const first = options.data?.resumes.find((r) => r.is_default) ?? options.data?.resumes[0];
    if (state && first) setResumeId((cur) => cur || first.id);
  }, [state, options.data]);
  const pickJob = (id: string) => {
    setJobId(id);
    const job = options.data?.jobs.find((j) => j.id === id);
    if (job && !subject.trim()) setSubject(`Application for ${job.title} at ${job.company}`);
  };
  const send = useMutation({
    mutationFn: () => staffPortals.mailApply({
      candidate_id: candidateId, to_email: to.trim(), subject: subject.trim(), body,
      job_id: jobId || undefined, resume_id: resumeId || undefined,
    }),
    onSuccess: (r) => {
      if (r.status === "sent") toast.success("Message sent."); else toast.error(r.error_message || `Message ${r.status}.`);
      onSent();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Modal open={state !== null} onClose={onClose} title="New message" size="lg"
           footer={(<>
             <Button variant="secondary" onClick={onClose}>Cancel</Button>
             <Button loading={send.isPending} disabled={!to.includes("@") || !subject.trim() || !body.trim() || options.data?.gmail.configured === false} onClick={() => send.mutate()}><Send className="h-4 w-4" aria-hidden /> Send</Button>
           </>)}>
      <div className="space-y-3">
        <p className="text-xs text-slate-500">
          Sent from the candidate&apos;s own Gmail{options.data?.gmail.address ? ` (${options.data.gmail.address})` : ""} and saved under “Applications sent”.
        </p>
        {options.data && !options.data.gmail.configured && (
          <Alert kind="error">Connect the candidate&apos;s Gmail first. Applications are never sent from the platform address.</Alert>
        )}
        <TextInput label="To" value={to} onChange={setTo} placeholder="hr@company.com" />
        <div className="grid gap-3 sm:grid-cols-2">
          <Select label="Job (optional)" value={jobId} onChange={pickJob}
                  options={[{ value: "", label: "No job" }, ...(options.data?.jobs ?? []).map((j) => ({ value: j.id, label: `${j.title} · ${j.company} (${j.score}%)` }))]} />
          <Select label="Attach resume" value={resumeId} onChange={setResumeId}
                  options={[{ value: "", label: "No attachment" }, ...(options.data?.resumes ?? []).map((r) => ({ value: r.id, label: `${r.name}${r.is_default ? " (default)" : ""}` }))]} />
        </div>
        <TextInput label="Subject" value={subject} onChange={setSubject} />
        <TextArea label="Message" value={body} onChange={setBody} rows={10} />
      </div>
    </Modal>
  );
}

function GmailModal({ open, onClose, candidateId, configured, address, onChanged }: {
  open: boolean; onClose: () => void; candidateId: string; configured: boolean; address: string; onChanged: () => void;
}) {
  const toast = useToast();
  const [addr, setAddr] = useState("");
  const [pass, setPass] = useState("");
  const store = useMutation({
    mutationFn: () => staffPortals.gmailStore(candidateId, { address: addr.trim(), app_password: pass }),
    onSuccess: () => { toast.success("Gmail connected."); setAddr(""); setPass(""); onChanged(); onClose(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const handover = useMutation({
    mutationFn: () => staffPortals.gmailHandover(candidateId),
    onSuccess: () => { toast.success("Handover started. The candidate rotates the Google password."); onChanged(); onClose(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Modal open={open} onClose={onClose} title={configured ? "Gmail settings" : "Connect Gmail"}
           footer={(<>
             {configured && <Button variant="secondary" loading={handover.isPending} onClick={() => handover.mutate()}>Hand over to candidate</Button>}
             <Button loading={store.isPending} disabled={!addr.trim() || !pass.trim()} onClick={() => store.mutate()}>{configured ? "Replace app password" : "Connect"}</Button>
           </>)}>
      <div className="space-y-3">
        {configured && <Alert kind="info">Connected as <strong>{address}</strong>. Enter a new address and app password to replace it.</Alert>}
        <TextInput label="Gmail address" value={addr} onChange={setAddr} placeholder="candidate@gmail.com" />
        <TextInput label="App password" type="password" value={pass} onChange={setPass} hint="A 16-character Google app password (2-step verification must be on). It is stored encrypted and never shown again." />
        {configured && <p className="text-xs text-slate-500">Handing over revokes the stored password so it can no longer be read here; the candidate then rotates their Google password.</p>}
      </div>
    </Modal>
  );
}
