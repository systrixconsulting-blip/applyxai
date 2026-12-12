import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { MessageCircle, Send } from "lucide-react";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDateTime, formatRelative } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { staff } from "../../services/endpoints";
import type { SupportMessage } from "../../types";
import { PersonCell, matchesQuery } from "./shared";

const MAX_LENGTH = 4000;

function senderLabel(message: SupportMessage, mine: boolean, candidateName: string): string {
  if (mine) return "You";
  if (message.sender === "agent") return message.meta.staff_name || "Internal agent";
  if (message.sender === "admin" || message.sender === "system") return "Team";
  if (message.sender === "institute") return candidateName;
  return candidateName;
}

function Bubble({ message, mine, candidateName }: { message: SupportMessage; mine: boolean; candidateName: string }) {
  const fromOther = message.sender === "user" || message.sender === "institute";
  return (
    <div className={cx("flex", mine ? "justify-end" : "justify-start")}>
      <div
        className={cx(
          "max-w-[85%] rounded-2xl px-4 py-2.5 text-sm sm:max-w-[32rem]",
          mine ? "rounded-br-md bg-brand-600 text-white" : fromOther ? "rounded-bl-md bg-slate-100 text-slate-800" : "rounded-bl-md bg-brand-50 text-slate-800 ring-1 ring-brand-100",
        )}
      >
        <p className={cx("text-xs font-semibold", mine ? "text-brand-100" : "text-slate-500")}>{senderLabel(message, mine, candidateName)}</p>
        <p className="mt-0.5 whitespace-pre-wrap break-words">{message.body}</p>
        {message.meta.answer_request && (
          <p className={cx("mt-1 text-xs font-medium", mine ? "text-brand-100" : "text-slate-600")}>
            {message.meta.answer_request.status === "answered" ? "Answered. Saved in the package."
              : message.meta.answer_request.status === "replaced" ? "Replaced by a newer request."
                : "Waiting for the candidate's answers."}
          </p>
        )}
        {message.created_at && (
          <p className={cx("mt-1 text-[11px]", mine ? "text-brand-100" : "text-slate-400")}>{formatDateTime(message.created_at)}</p>
        )}
      </div>
    </div>
  );
}

export function AgentChatPanel({ candidateId, candidateName }: { candidateId: string; candidateName: string }) {
  const client = useQueryClient();
  const [draft, setDraft] = useState("");
  const scroller = useRef<HTMLDivElement>(null);
  const key = ["staff", "chat", candidateId];

  const chat = useQuery({ queryKey: key, queryFn: () => staff.chat(candidateId), refetchInterval: 4000 });
  const send = useMutation({
    mutationFn: (body: string) => staff.sendChat(candidateId, body),
    onSuccess: async () => {
      setDraft("");
      await client.invalidateQueries({ queryKey: key });
      await client.invalidateQueries({ queryKey: ["staff", "chats"] });
    },
  });

  const messages = chat.data?.messages ?? [];
  useEffect(() => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages.length]);

  const text = draft.trim();
  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (text && !send.isPending) send.mutate(text);
  }
  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  }

  return (
    <Card title={`Chat with ${candidateName}`}>
      {chat.isPending ? <Spinner /> : chat.error ? <Alert kind="error">{errorMessage(chat.error)}</Alert> : (
        <div
          ref={scroller}
          role="log"
          aria-label="Conversation"
          aria-live="polite"
          className="flex max-h-[26rem] min-h-[14rem] flex-col gap-3 overflow-y-auto rounded-xl bg-slate-50/60 p-3 ring-1 ring-slate-100"
        >
          {messages.length === 0 ? (
            <EmptyState icon={<MessageCircle className="h-8 w-8" aria-hidden />} title="No messages yet">
              <p>Say hello. {candidateName} sees your messages under Support in their account.</p>
            </EmptyState>
          ) : messages.map((m) => (
            <Bubble key={m.id} message={m} mine={m.sender === "agent" && m.meta.staff_user_id === chat.data?.me} candidateName={candidateName} />
          ))}
        </div>
      )}
      {send.error && <div className="mt-3"><Alert kind="error">{errorMessage(send.error)}</Alert></div>}
      <form onSubmit={submit} className="mt-3 flex items-end gap-2">
        <label className="sr-only" htmlFor="agent-chat-draft">Message</label>
        <textarea
          id="agent-chat-draft"
          value={draft}
          onChange={(e) => setDraft(e.target.value.slice(0, MAX_LENGTH))}
          onKeyDown={onKeyDown}
          rows={2}
          placeholder="Write a message — Enter to send, Shift+Enter for a new line"
          className="min-w-0 flex-1 resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200"
        />
        <Button type="submit" loading={send.isPending} disabled={!text}>
          <Send className="h-4 w-4" aria-hidden /> Send
        </Button>
      </form>
      <p className="mt-2 text-xs text-slate-500">
        Visible to the candidate and the ApplyXAI support team. Never ask for passwords or card numbers.
      </p>
    </Card>
  );
}

function CandidateMessagesList() {
  const [query, setQuery] = useState("");
  const chats = useQuery({ queryKey: ["staff", "chats"], queryFn: staff.chats, refetchInterval: 8000 });
  const rows = (chats.data ?? []).filter((c) => matchesQuery([c.name, c.email, c.last_message], query));
  const waiting = (chats.data ?? []).filter((c) => c.awaiting_reply).length;

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <label className="sr-only" htmlFor="chat-search">Search messages</label>
        <input
          id="chat-search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search by candidate or message"
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm sm:max-w-sm"
        />
        {waiting > 0 ? <Badge tone="amber">{waiting} waiting for you</Badge> : null}
      </div>
      {chats.isLoading ? <Spinner /> : chats.error ? <Alert kind="error">{errorMessage(chats.error)}</Alert> : rows.length === 0 ? (
        <Card>
          <EmptyState icon={<MessageCircle className="h-8 w-8" aria-hidden />} title={query ? "No matching chats" : "No candidates to message"}>
            <p>{query ? "Try a different search." : "Chats appear here once a candidate is assigned to you."}</p>
          </EmptyState>
        </Card>
      ) : (
        <Card>
          <ul className="-my-2 divide-y divide-slate-100">
            {rows.map((c) => (
              <li key={c.candidate_id}>
                <Link
                  to={`/internal/candidates/${c.candidate_id}?tab=chat`}
                  className="-mx-2 flex flex-col gap-2 rounded-lg px-2 py-3 hover:bg-slate-50 sm:flex-row sm:items-center sm:justify-between sm:gap-4"
                >
                  <div className="min-w-0 sm:w-64 sm:shrink-0">
                    <PersonCell name={c.name || c.email} email={c.email} />
                  </div>
                  <div className="min-w-0 flex-1 text-sm">
                    {c.last_message ? (
                      <>
                        <p className="truncate text-slate-700">
                          {c.last_sender === "user" ? "" : <span className="text-slate-400">You: </span>}
                          {c.last_message}
                        </p>
                        {c.last_message_at && <p className="text-xs text-slate-400">{formatRelative(c.last_message_at)}</p>}
                      </>
                    ) : <p className="text-slate-400">No messages yet</p>}
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    {c.awaiting_reply && <Badge tone="amber">Waiting for reply</Badge>}
                    <span className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-700">
                      <MessageCircle className="h-4 w-4" aria-hidden /> Open chat
                    </span>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}

function InstituteMessagesPanel({ initialInstituteId }: { initialInstituteId: string | null }) {
  const client = useQueryClient();
  const [selected, setSelected] = useState<string | null>(initialInstituteId);
  const [draft, setDraft] = useState("");
  const scroller = useRef<HTMLDivElement>(null);
  const inbox = useQuery({
    queryKey: ["staff", "institute-ops"],
    queryFn: staff.instituteOpsInbox,
    refetchInterval: 8000,
  });
  const chat = useQuery({
    queryKey: ["staff", "institute-ops", selected],
    queryFn: () => staff.instituteOpsThread(selected as string),
    enabled: Boolean(selected),
    refetchInterval: 4000,
  });
  const send = useMutation({
    mutationFn: (body: string) => staff.instituteOpsReply(selected as string, body),
    onSuccess: async () => {
      setDraft("");
      await client.invalidateQueries({ queryKey: ["staff", "institute-ops", selected] });
      await client.invalidateQueries({ queryKey: ["staff", "institute-ops"] });
    },
  });

  useEffect(() => {
    if (initialInstituteId) setSelected(initialInstituteId);
  }, [initialInstituteId]);

  const messages = chat.data?.messages ?? [];
  useEffect(() => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages.length]);

  const selectedRow = (inbox.data ?? []).find((row) => row.institute.id === selected);
  const name = selectedRow?.institute.name || chat.data?.thread.institute_name || "Institute";

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    const text = draft.trim();
    if (selected && text && !send.isPending) send.mutate(text);
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[18rem_minmax(0,1fr)]">
      <Card title="Institute inbox">
        {inbox.isPending ? <Spinner /> : inbox.error ? <Alert kind="error">{errorMessage(inbox.error)}</Alert> : (
          inbox.data?.length ? (
            <ul className="divide-y divide-slate-100">
              {inbox.data.map((row) => (
                <li key={row.institute.id}>
                  <button
                    type="button"
                    onClick={() => setSelected(row.institute.id)}
                    className={cx("w-full rounded-lg px-2 py-2 text-left", selected === row.institute.id ? "bg-slate-100" : "hover:bg-slate-50")}
                  >
                    <p className="flex items-center gap-2 text-sm font-medium text-slate-900">
                      {row.institute.name}
                      {row.awaiting_reply ? <Badge tone="amber">Waiting</Badge> : null}
                    </p>
                    <p className="truncate text-xs text-slate-500">{row.last_message?.body || "No messages yet"}</p>
                  </button>
                </li>
              ))}
            </ul>
          ) : <EmptyState title="No institute chats yet" />
        )}
      </Card>
      <Card title={selected ? `Chat with ${name}` : "Conversation"}>
        {!selected ? (
          <p className="text-sm text-slate-500">Choose an institute.</p>
        ) : chat.isPending ? <Spinner /> : chat.error ? <Alert kind="error">{errorMessage(chat.error)}</Alert> : (
          <>
            <div
              ref={scroller}
              className="flex max-h-[26rem] min-h-[14rem] flex-col gap-3 overflow-y-auto rounded-xl bg-slate-50/60 p-3 ring-1 ring-slate-100"
            >
              {messages.length === 0 ? (
                <EmptyState icon={<MessageCircle className="h-8 w-8" aria-hidden />} title="No messages yet">
                  <p>Start the conversation with {name}.</p>
                </EmptyState>
              ) : messages.map((m) => (
                <Bubble key={m.id} message={m} mine={m.sender === "agent"} candidateName={name} />
              ))}
            </div>
            {send.error && <div className="mt-3"><Alert kind="error">{errorMessage(send.error)}</Alert></div>}
            <form onSubmit={onSubmit} className="mt-3 flex gap-2">
              <input
                value={draft}
                onChange={(e) => setDraft(e.target.value.slice(0, MAX_LENGTH))}
                placeholder="Reply to institute"
                className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <Button type="submit" loading={send.isPending} disabled={!draft.trim()}>Send</Button>
            </form>
          </>
        )}
      </Card>
    </div>
  );
}

export function InternalMessagesPage() {
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab") === "institutes" ? "institutes" : "candidates";
  const instituteId = params.get("institute");

  return (
    <>
      <PageHeader
        title="Messages"
        description="Chats with assigned candidates and campus institutes."
      />
      <div className="mb-4 flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setParams({}, { replace: true })}
          className={cx(
            "rounded-lg px-3 py-1.5 text-sm font-medium ring-1",
            tab === "candidates" ? "bg-brand-600 text-white ring-brand-600" : "bg-white text-slate-700 ring-slate-200",
          )}
        >
          Candidates
        </button>
        <button
          type="button"
          onClick={() => setParams({ tab: "institutes" }, { replace: true })}
          className={cx(
            "rounded-lg px-3 py-1.5 text-sm font-medium ring-1",
            tab === "institutes" ? "bg-brand-600 text-white ring-brand-600" : "bg-white text-slate-700 ring-slate-200",
          )}
        >
          Institutes
        </button>
      </div>
      {tab === "institutes" ? (
        <InstituteMessagesPanel initialInstituteId={instituteId} />
      ) : (
        <CandidateMessagesList />
      )}
    </>
  );
}
