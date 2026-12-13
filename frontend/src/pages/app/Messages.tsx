import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, Headset, MessageCircle, Send } from "lucide-react";
import { Alert, Button, ButtonLink, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { useSession } from "../../auth/session";
import { errorMessage } from "../../services/api";
import { instituteChat, support } from "../../services/endpoints";
import type { SupportMessage } from "../../types";

type Channel = "campus" | "agent";

const MAX_LENGTH = 4000;

function senderLabel(message: SupportMessage, channel: Channel): string {
  if (message.sender === "user") return "You";
  if (message.sender === "institute") return "Campus team";
  if (message.sender === "agent") {
    return message.meta.staff_name ? `Agent · ${message.meta.staff_name}` : "Career agent";
  }
  if (message.sender === "admin") return "ApplyXAI team";
  if (message.sender === "system") return "System";
  return channel === "campus" ? "Campus team" : "Team";
}

function Bubble({ message, channel }: { message: SupportMessage; channel: Channel }) {
  const mine = message.sender === "user";
  const system = message.sender === "system";
  return (
    <div className={cx("flex", mine ? "justify-end" : "justify-start")}>
      <div
        className={cx(
          "max-w-[85%] rounded-2xl px-4 py-2.5 text-sm sm:max-w-[32rem]",
          system
            ? "rounded-2xl border border-amber-200 bg-amber-50 text-amber-950"
            : mine
              ? "rounded-br-md bg-brand-600 text-white"
              : "rounded-bl-md bg-slate-100 text-slate-800",
        )}
      >
        <p className={cx("text-xs font-semibold", mine && !system ? "text-brand-100" : "text-slate-500")}>
          {senderLabel(message, channel)}
        </p>
        <p className="mt-0.5 whitespace-pre-wrap break-words">{message.body}</p>
        {message.kind === "attachment" && message.meta.filename ? (
          <p className={cx("mt-1 text-xs font-medium", mine && !system ? "text-brand-100" : "text-slate-600")}>
            Attachment: {message.meta.filename}
          </p>
        ) : null}
        {message.created_at ? (
          <p className={cx("mt-1 text-[11px]", mine && !system ? "text-brand-100" : "text-slate-400")}>
            {formatDateTime(message.created_at)}
          </p>
        ) : null}
      </div>
    </div>
  );
}

function CampusChatPanel() {
  const client = useQueryClient();
  const [draft, setDraft] = useState("");
  const [asSecret, setAsSecret] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);
  const chat = useQuery({
    queryKey: ["institute-chat", "thread"],
    queryFn: instituteChat.thread,
    refetchInterval: 4000,
  });
  const send = useMutation({
    mutationFn: () => instituteChat.send(draft.trim(), { secret: asSecret }),
    onSuccess: async () => {
      setDraft("");
      setAsSecret(false);
      await client.invalidateQueries({ queryKey: ["institute-chat", "thread"] });
    },
  });
  const messages = chat.data?.messages ?? [];
  const instituteName = chat.data?.institute?.name || "your campus";

  useEffect(() => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages.length]);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (draft.trim() && !send.isPending) send.mutate();
  }

  if (chat.isPending) return <Spinner />;
  if (chat.error) return <Alert kind="error">{errorMessage(chat.error)}</Alert>;

  if (!chat.data?.institute) {
    return (
      <EmptyState icon={<Building2 className="h-8 w-8" aria-hidden />} title="No campus chat yet">
        <p>
          Campus chat is available when your account is linked to a training institute seat.
          For career-team help, open the Agent tab or{" "}
          <Link to="/app/support" className="font-medium text-brand-700 hover:underline">Help</Link>.
        </p>
      </EmptyState>
    );
  }

  return (
    <Card title={`Chat with ${instituteName}`}>
      <p className="mb-3 text-sm text-slate-600">
        Message your campus placement team. They also see this conversation in the institute panel.
      </p>
      <div
        ref={scroller}
        role="log"
        aria-label="Campus conversation"
        className="flex max-h-[28rem] min-h-[14rem] flex-col gap-3 overflow-y-auto rounded-xl bg-slate-50/60 p-3 ring-1 ring-slate-100"
      >
        {messages.length === 0 ? (
          <EmptyState icon={<MessageCircle className="h-8 w-8" aria-hidden />} title="No messages yet">
            <p>Say hello — your campus team will reply here.</p>
          </EmptyState>
        ) : (
          messages.map((m) => <Bubble key={m.id} message={m} channel="campus" />)
        )}
      </div>
      {send.error ? (
        <div className="mt-3">
          <Alert kind="error">{errorMessage(send.error)}</Alert>
        </div>
      ) : null}
      <form onSubmit={onSubmit} className="mt-3 space-y-2">
        <label className="flex items-center gap-2 text-xs text-slate-600">
          <input type="checkbox" checked={asSecret} onChange={(e) => setAsSecret(e.target.checked)} />
          Send as OTP / password (hidden after 5 minutes)
        </label>
        <div className="flex items-end gap-2">
          <label className="sr-only" htmlFor="campus-chat-draft">Message</label>
          <textarea
            id="campus-chat-draft"
            value={draft}
            onChange={(e) => setDraft(e.target.value.slice(0, MAX_LENGTH))}
            rows={2}
            placeholder={`Message ${instituteName}`}
            className="min-w-0 flex-1 resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200"
          />
          <Button type="submit" loading={send.isPending} disabled={!draft.trim()}>
            <Send className="h-4 w-4" aria-hidden /> Send
          </Button>
        </div>
      </form>
    </Card>
  );
}

function AgentChatPanel() {
  const client = useQueryClient();
  const [draft, setDraft] = useState("");
  const [asSecret, setAsSecret] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);
  const chat = useQuery({
    queryKey: ["support", "thread"],
    queryFn: support.thread,
    refetchInterval: 4000,
  });
  const send = useMutation({
    mutationFn: () => support.send(draft.trim(), { secret: asSecret }),
    onSuccess: async () => {
      setDraft("");
      setAsSecret(false);
      await client.invalidateQueries({ queryKey: ["support", "thread"] });
    },
  });
  const messages = chat.data?.messages ?? [];
  const agents = chat.data?.agents ?? [];
  const agentLine = agents.map((a) => a.name).join(", ");

  useEffect(() => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages.length]);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (draft.trim() && !send.isPending) send.mutate();
  }

  return (
    <Card title={agents.length ? `Chat with ${agentLine}` : "Chat with career team"}>
      <p className="mb-3 text-sm text-slate-600">
        {agents.length
          ? "Messages here go to your assigned internal agent and the ApplyXAI team."
          : "Message the ApplyXAI career team. Live interview requests stay under Help."}
        {" "}
        <Link to="/app/support" className="font-medium text-brand-700 hover:underline">
          Open Help
        </Link>
      </p>
      {chat.isPending ? <Spinner /> : chat.error ? <Alert kind="error">{errorMessage(chat.error)}</Alert> : (
        <div
          ref={scroller}
          role="log"
          aria-label="Career team conversation"
          className="flex max-h-[28rem] min-h-[14rem] flex-col gap-3 overflow-y-auto rounded-xl bg-slate-50/60 p-3 ring-1 ring-slate-100"
        >
          {messages.length === 0 ? (
            <EmptyState icon={<Headset className="h-8 w-8" aria-hidden />} title="No messages yet">
              <p>Ask a question about applications, interviews, or your profile.</p>
            </EmptyState>
          ) : (
            messages.map((m) => <Bubble key={m.id} message={m} channel="agent" />)
          )}
        </div>
      )}
      {send.error ? (
        <div className="mt-3">
          <Alert kind="error">{errorMessage(send.error)}</Alert>
        </div>
      ) : null}
      <form onSubmit={onSubmit} className="mt-3 space-y-2">
        <label className="flex items-center gap-2 text-xs text-slate-600">
          <input type="checkbox" checked={asSecret} onChange={(e) => setAsSecret(e.target.checked)} />
          Send as OTP / password (hidden after 5 minutes)
        </label>
        <div className="flex items-end gap-2">
          <label className="sr-only" htmlFor="agent-chat-draft">Message</label>
          <textarea
            id="agent-chat-draft"
            value={draft}
            onChange={(e) => setDraft(e.target.value.slice(0, MAX_LENGTH))}
            rows={2}
            placeholder="Write a message"
            className="min-w-0 flex-1 resize-none rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-200"
          />
          <Button type="submit" loading={send.isPending} disabled={!draft.trim()}>
            <Send className="h-4 w-4" aria-hidden /> Send
          </Button>
        </div>
      </form>
    </Card>
  );
}

export function CandidateMessagesPage() {
  const { data: user } = useSession();
  const campusStudent = Boolean(user?.institute_chat_available || user?.institute_managed);
  const [params, setParams] = useSearchParams();
  const raw = params.get("channel");
  const channel: Channel =
    raw === "agent" ? "agent" : raw === "campus" ? "campus" : campusStudent ? "campus" : "agent";

  function setChannel(next: Channel) {
    const nextParams = new URLSearchParams(params);
    nextParams.set("channel", next);
    setParams(nextParams, { replace: true });
  }

  const channels: { id: Channel; label: string; hint: string; icon: typeof Building2 }[] = [
    ...(campusStudent
      ? [{ id: "campus" as const, label: "Campus team", hint: "Your institute placement office", icon: Building2 }]
      : []),
    { id: "agent", label: "Career agent", hint: "Internal agent and ApplyXAI team", icon: Headset },
  ];

  return (
    <>
      <PageHeader
        title="Messages"
        description={
          campusStudent
            ? "Chat with your campus placement team and your career agent."
            : "Chat with your career agent and the ApplyXAI team."
        }
        actions={
          <ButtonLink to="/app/support" variant="secondary">
            Help & live interviews
          </ButtonLink>
        }
      />

      {channels.length > 1 ? (
        <div className="mb-4 flex flex-wrap gap-2" role="tablist" aria-label="Chat channel">
          {channels.map((item) => {
            const Icon = item.icon;
            const active = channel === item.id;
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={active}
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
                  <span className={cx("block text-xs", active ? "text-brand-100" : "text-slate-500")}>
                    {item.hint}
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      ) : null}

      {channel === "campus" ? <CampusChatPanel /> : <AgentChatPanel />}
    </>
  );
}
