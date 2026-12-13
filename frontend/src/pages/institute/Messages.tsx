import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Headset, MessageCircle, Search, Send, Users } from "lucide-react";
import { Alert, Button, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDateTime, formatRelative } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { instituteChat } from "../../services/endpoints";
import type { SupportMessage } from "../../types";

type Channel = "admin" | "agent" | "students";

const CHANNELS: { id: Channel; label: string; hint: string; icon: typeof Headset }[] = [
  { id: "admin", label: "ApplyXAI admin", hint: "Billing, approvals, campus status", icon: Building2 },
  { id: "agent", label: "Internal agent", hint: "Placement ops and student support", icon: Headset },
  { id: "students", label: "Students", hint: "Chat with candidates on your roster", icon: Users },
];

const MAX_LENGTH = 4000;

function senderLabel(message: SupportMessage): string {
  if (message.sender === "institute") return "You";
  if (message.sender === "admin") return "ApplyXAI admin";
  if (message.sender === "agent") return message.meta.staff_name || "Internal agent";
  if (message.sender === "user") return "Student";
  return "Team";
}

function Bubble({ message }: { message: SupportMessage }) {
  const mine = message.sender === "institute";
  return (
    <div className={cx("flex", mine ? "justify-end" : "justify-start")}>
      <div
        className={cx(
          "max-w-[85%] rounded-2xl px-4 py-2.5 text-sm sm:max-w-[32rem]",
          mine ? "rounded-br-md bg-brand-600 text-white" : "rounded-bl-md bg-slate-100 text-slate-800",
        )}
      >
        <p className={cx("text-xs font-semibold", mine ? "text-brand-100" : "text-slate-500")}>
          {senderLabel(message)}
        </p>
        <p className="mt-0.5 whitespace-pre-wrap break-words">{message.body}</p>
        {message.created_at && (
          <p className={cx("mt-1 text-[11px]", mine ? "text-brand-100" : "text-slate-400")}>
            {formatDateTime(message.created_at)}
          </p>
        )}
      </div>
    </div>
  );
}

function OpsPanel({ channel }: { channel: "admin" | "agent" }) {
  const client = useQueryClient();
  const [draft, setDraft] = useState("");
  const scroller = useRef<HTMLDivElement>(null);
  const key = ["institute", "ops", channel];
  const chat = useQuery({
    queryKey: key,
    queryFn: () => instituteChat.opsThread(channel),
    refetchInterval: 4000,
  });
  const send = useMutation({
    mutationFn: (body: string) => instituteChat.opsSend(channel, body),
    onSuccess: async () => {
      setDraft("");
      await client.invalidateQueries({ queryKey: key });
    },
  });
  const messages = chat.data?.messages ?? [];
  useEffect(() => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages.length]);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (text && !send.isPending) send.mutate(text);
  }

  const title = channel === "admin" ? "ApplyXAI admin" : "Internal agent";
  return (
    <Card title={`Chat with ${title}`}>
      {chat.isPending ? <Spinner /> : chat.error ? <Alert kind="error">{errorMessage(chat.error)}</Alert> : (
        <div
          ref={scroller}
          role="log"
          aria-label={`${title} conversation`}
          className="flex max-h-[28rem] min-h-[14rem] flex-col gap-3 overflow-y-auto rounded-xl bg-slate-50/60 p-3 ring-1 ring-slate-100"
        >
          {messages.length === 0 ? (
            <EmptyState icon={<MessageCircle className="h-8 w-8" aria-hidden />} title="No messages yet">
              <p>Start the conversation. {title} will see it in their inbox.</p>
            </EmptyState>
          ) : messages.map((m) => <Bubble key={m.id} message={m} />)}
        </div>
      )}
      {send.error && <div className="mt-3"><Alert kind="error">{errorMessage(send.error)}</Alert></div>}
      <form onSubmit={onSubmit} className="mt-3 flex items-end gap-2">
        <label className="sr-only" htmlFor={`ops-draft-${channel}`}>Message</label>
        <textarea
          id={`ops-draft-${channel}`}
          value={draft}
          onChange={(e) => setDraft(e.target.value.slice(0, MAX_LENGTH))}
          rows={2}
          placeholder="Write a message"
          className="min-w-0 flex-1 resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200"
        />
        <Button type="submit" loading={send.isPending} disabled={!draft.trim()}>
          <Send className="h-4 w-4" aria-hidden /> Send
        </Button>
      </form>
    </Card>
  );
}

function StudentPanel({ studentId, onSelect }: { studentId: string | null; onSelect: (id: string) => void }) {
  const client = useQueryClient();
  const [inboxFilter, setInboxFilter] = useState("");
  const [draft, setDraft] = useState("");
  const [asSecret, setAsSecret] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);
  const inbox = useQuery({
    queryKey: ["institute", "chat", "inbox"],
    queryFn: instituteChat.inbox,
    refetchInterval: 8000,
  });
  const chat = useQuery({
    queryKey: ["institute", "chat", studentId],
    queryFn: () => instituteChat.staffThread(studentId as string),
    enabled: Boolean(studentId),
    refetchInterval: 4000,
  });
  const send = useMutation({
    mutationFn: () => instituteChat.staffSend(studentId as string, draft.trim(), { secret: asSecret }),
    onSuccess: async () => {
      setDraft("");
      setAsSecret(false);
      await client.invalidateQueries({ queryKey: ["institute", "chat", studentId] });
      await client.invalidateQueries({ queryKey: ["institute", "chat", "inbox"] });
    },
  });
  const messages = chat.data?.messages ?? [];
  useEffect(() => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages.length]);

  const filteredInbox = useMemo(() => {
    const rows = inbox.data ?? [];
    const needle = inboxFilter.trim().toLowerCase();
    if (!needle) return rows;
    return rows.filter((row) => {
      const hay = [
        row.candidate.name || "",
        row.candidate.email || "",
        row.last_message?.body || "",
      ]
        .join(" ")
        .toLowerCase();
      return hay.includes(needle);
    });
  }, [inbox.data, inboxFilter]);

  const selected = useMemo(
    () => filteredInbox.find((row) => row.candidate.id === studentId) ?? null,
    [filteredInbox, studentId],
  );

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (studentId && draft.trim()) send.mutate();
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[16rem_minmax(0,1fr)]">
      <Card title="Student inbox">
        <label className="relative mb-3 block">
          <span className="sr-only">Search inbox</span>
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
          <input
            value={inboxFilter}
            onChange={(e) => setInboxFilter(e.target.value)}
            placeholder="Search students or messages…"
            className="w-full rounded-lg border border-slate-200 py-2 pl-9 pr-3 text-sm"
          />
        </label>
        {inbox.isPending ? <Spinner /> : inbox.error ? <Alert kind="error">{errorMessage(inbox.error)}</Alert> : (
          filteredInbox.length > 0 ? (
            <ul className="divide-y divide-slate-100">
              {filteredInbox.map((row) => (
                <li key={row.candidate.id}>
                  <button
                    type="button"
                    onClick={() => onSelect(row.candidate.id)}
                    className={cx(
                      "w-full rounded-lg px-2 py-2 text-left",
                      studentId === row.candidate.id ? "bg-slate-100" : "hover:bg-slate-50",
                    )}
                  >
                    <p className="truncate text-sm font-medium text-slate-900">
                      {row.candidate.name || row.candidate.email || "Student"}
                    </p>
                    <p className="truncate text-xs text-slate-500">
                      {row.last_message?.body || "No messages yet"}
                    </p>
                    {row.thread.last_message_at && (
                      <p className="text-[11px] text-slate-400">{formatRelative(row.thread.last_message_at)}</p>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          ) : (inbox.data?.length ?? 0) > 0 ? (
            <p className="text-sm text-slate-500">No inbox rows match your search.</p>
          ) : (
            <EmptyState title="No students on roster">
              <p>Add students, then message them here. Conversations also appear when a student writes first.</p>
              <Link to="/institute/students" className="mt-2 inline-block text-sm font-medium text-brand-700">
                Open students
              </Link>
            </EmptyState>
          )
        )}
      </Card>
      <Card title={selected ? (selected.candidate.name || selected.candidate.email) : "Conversation"}>
        {!studentId ? (
          <p className="text-sm text-slate-500">Choose a student to start or continue a conversation.</p>
        ) : chat.isPending ? <Spinner /> : chat.error ? <Alert kind="error">{errorMessage(chat.error)}</Alert> : (
          <>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-slate-500">{selected?.candidate.email}</p>
              {selected?.candidate.assignment_id ? (
                <Link
                  to={`/institute/students/${selected.candidate.assignment_id}?tab=chat`}
                  className="text-xs font-medium text-brand-700 hover:underline"
                >
                  Open student profile
                </Link>
              ) : null}
            </div>
            <div
              ref={scroller}
              className="flex max-h-[26rem] min-h-[12rem] flex-col gap-3 overflow-y-auto rounded-xl bg-slate-50/60 p-3 ring-1 ring-slate-100"
            >
              {messages.length === 0 ? (
                <EmptyState title="No messages yet"><p>Say hello. The student sees this in Career Connect and on the web.</p></EmptyState>
              ) : messages.map((m) => <Bubble key={m.id} message={m} />)}
            </div>
            {send.error && <div className="mt-3"><Alert kind="error">{errorMessage(send.error)}</Alert></div>}
            <form onSubmit={onSubmit} className="mt-3 space-y-2">
              <label className="flex items-center gap-2 text-xs text-slate-600">
                <input type="checkbox" checked={asSecret} onChange={(e) => setAsSecret(e.target.checked)} />
                Send as OTP / password (hidden after 5 minutes)
              </label>
              <div className="flex gap-2">
                <input
                  value={draft}
                  onChange={(e) => setDraft(e.target.value.slice(0, MAX_LENGTH))}
                  placeholder="Write a message"
                  className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <Button type="submit" loading={send.isPending} disabled={!draft.trim()}>Send</Button>
              </div>
            </form>
          </>
        )}
      </Card>
    </div>
  );
}

export function InstituteMessagesPage() {
  const [params, setParams] = useSearchParams();
  const raw = params.get("channel");
  const channel: Channel = raw === "admin" || raw === "agent" || raw === "students" ? raw : "admin";
  const studentId = params.get("student");

  function setChannel(next: Channel) {
    const nextParams = new URLSearchParams(params);
    nextParams.set("channel", next);
    if (next !== "students") nextParams.delete("student");
    setParams(nextParams, { replace: true });
  }

  function setStudent(id: string) {
    const nextParams = new URLSearchParams(params);
    nextParams.set("channel", "students");
    nextParams.set("student", id);
    setParams(nextParams, { replace: true });
  }

  return (
    <>
      <PageHeader
        title="Messages"
        description="Chat with ApplyXAI admin, your internal agent, and students on this campus."
      />
      <div className="mb-4 flex flex-wrap gap-2">
        {CHANNELS.map((item) => {
          const Icon = item.icon;
          const active = channel === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setChannel(item.id)}
              className={cx(
                "inline-flex items-center gap-2 rounded-xl px-3 py-2 text-left text-sm ring-1 transition",
                active
                  ? "bg-brand-600 text-white ring-brand-600"
                  : "bg-white text-slate-700 ring-slate-200 hover:bg-slate-50",
              )}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden />
              <span>
                <span className="block font-medium">{item.label}</span>
                <span className={cx("block text-xs", active ? "text-brand-100" : "text-slate-500")}>{item.hint}</span>
              </span>
            </button>
          );
        })}
      </div>
      {channel === "students" ? (
        <StudentPanel studentId={studentId} onSelect={setStudent} />
      ) : (
        <OpsPanel channel={channel} />
      )}
    </>
  );
}
