import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { UserCheck } from "lucide-react";
import { LiveInterviewFlow } from "../../features/LiveInterviewFlow";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { support } from "../../services/endpoints";
import type { SupportMessage } from "../../types";

function AnswerRequestForm({ message }: { message: SupportMessage }) {
  const request = message.meta.answer_request;
  const queryClient = useQueryClient();
  const [values, setValues] = useState<Record<string, string>>({});
  const send = useMutation({
    mutationFn: () => support.answerRequest(message.id, request!.questions.map((q) => ({ key: q.key, answer: (values[q.key] ?? "").trim() }))),
    onSuccess: () => Promise.all([
      queryClient.invalidateQueries({ queryKey: ["support", "thread"] }),
      queryClient.invalidateQueries({ queryKey: ["preparations"] }),
    ]),
  });
  if (!request) return null;
  if (request.status === "answered") {
    return <p className="mt-3 text-xs font-medium text-emerald-700">You answered this. Your agent has the answers.</p>;
  }
  if (request.status === "replaced") {
    return <p className="mt-3 text-xs text-slate-500">Replaced by a newer request.</p>;
  }
  const complete = request.questions.every((q) => (values[q.key] ?? "").trim() !== "");
  return (
    <form
      className="mt-3 space-y-3 rounded-xl bg-white p-3 ring-1 ring-slate-200"
      onSubmit={(e) => {
        e.preventDefault();
        if (complete) send.mutate();
      }}
    >
      {send.error && <Alert kind="error">{errorMessage(send.error)}</Alert>}
      {request.questions.map((q) => (
        <label key={q.key} className="block text-sm">
          <span className="mb-1 block font-medium text-slate-800">{q.question}</span>
          {q.answer_type === "yes_no" ? (
            <select
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={values[q.key] ?? ""}
              onChange={(e) => setValues((v) => ({ ...v, [q.key]: e.target.value }))}
            >
              <option value="">Select</option>
              <option value="yes">Yes</option>
              <option value="no">No</option>
            </select>
          ) : (
            <input
              type={q.answer_type === "date" ? "date" : q.answer_type === "numeric" ? "number" : "text"}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={values[q.key] ?? ""}
              onChange={(e) => setValues((v) => ({ ...v, [q.key]: e.target.value }))}
            />
          )}
        </label>
      ))}
      <Button type="submit" loading={send.isPending} disabled={!complete}>Send my answers</Button>
    </form>
  );
}

function Bubble({ message }: { message: SupportMessage }) {
  const mine = message.sender === "user";
  const system = message.sender === "system";
  const agent = message.sender === "agent";
  const [copied, setCopied] = useState(false);
  const token = message.kind === "token" ? message.meta.token : undefined;
  const used = message.meta.token_status === "used";
  const reserved = message.meta.token_status === "reserved";

  async function copyToken() {
    if (!token) return;
    await navigator.clipboard.writeText(token);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div className={mine ? "flex justify-end" : "flex justify-start"}>
      <div className={
        system
          ? "max-w-[36rem] rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950"
          : mine
            ? "max-w-[36rem] rounded-2xl bg-brand-600 px-4 py-3 text-sm text-white"
            : agent
              ? "max-w-[36rem] rounded-2xl bg-brand-50 px-4 py-3 text-sm text-slate-800 ring-1 ring-brand-100"
              : "max-w-[36rem] rounded-2xl bg-slate-100 px-4 py-3 text-sm text-slate-800"
      }>
        <p className={`text-xs font-semibold uppercase tracking-wide ${mine && !system ? "text-brand-100" : "text-slate-500"}`}>
          {mine
            ? "You"
            : system
              ? "Team"
              : agent
                ? `Internal agent${message.meta.staff_name ? ` · ${message.meta.staff_name}` : ""}`
                : "Team"}
        </p>
        <p className="mt-1 whitespace-pre-wrap">{message.body}</p>
        {message.meta.answer_request && <AnswerRequestForm message={message} />}
        {message.kind === "payment_link" && message.meta.url && (
          <a className="mt-3 inline-flex rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-medium text-white" href={message.meta.url} target="_blank" rel="noreferrer">
            Pay for this interview
          </a>
        )}
        {token && (
          <div className="mt-3 flex items-center gap-3 rounded-xl bg-white px-3 py-2 text-slate-900">
            <span className={`font-mono text-xl font-semibold tracking-[0.3em] ${used ? "text-slate-400 line-through" : ""}`}>{token}</span>
            {used ? (
              <Badge tone="slate">Used</Badge>
            ) : (
              <>
                {reserved && <Badge tone="amber">In progress</Badge>}
                <button type="button" onClick={() => void copyToken()} className="text-xs font-medium text-brand-700 underline">
                  {copied ? "Copied" : "Copy"}
                </button>
              </>
            )}
          </div>
        )}
        {message.created_at && (
          <p className={`mt-2 text-xs ${mine && !system ? "text-brand-100" : "text-slate-500"}`}>{formatDateTime(message.created_at)}</p>
        )}
      </div>
    </div>
  );
}

export function SupportPage() {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState("");
  const [asSecret, setAsSecret] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);
  const query = useQuery({
    queryKey: ["support", "thread"],
    queryFn: support.thread,
    refetchInterval: 4000,
  });
  const send = useMutation({
    mutationFn: () => support.send(draft.trim(), { secret: asSecret }),
    onSuccess: async () => {
      setDraft("");
      setAsSecret(false);
      await queryClient.invalidateQueries({ queryKey: ["support", "thread"] });
    },
  });

  const messages = query.data?.messages ?? [];
  const agents = query.data?.agents ?? [];
  const agentLine = agents.map((a) => a.name).join(", ");
  useEffect(() => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages.length]);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (draft.trim()) send.mutate();
  }

  return (
    <>
      <PageHeader
        title="Chat & support"
        description={agents.length
          ? "Message your Internal agent or Team, and run live interview coaching from one place."
          : "Chat with Team and run live interview coaching from one place when using the desktop app."}
      />
      {send.error && <Alert kind="error">{errorMessage(send.error)}</Alert>}
      <div className="mb-6">
        <LiveInterviewFlow />
      </div>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <Card>
          {agents.length > 0 && (
            <div className="mb-4 flex items-center gap-3 rounded-xl bg-brand-50 px-4 py-3 ring-1 ring-brand-100">
              <UserCheck className="h-5 w-5 shrink-0 text-brand-600" aria-hidden />
              <p className="text-sm text-slate-700">
                <span className="font-medium text-slate-900">{agentLine}</span>{" "}
                {agents.length === 1 ? "is your Internal agent" : "are your Internal agents"}. Messages here go to them and Team.
              </p>
            </div>
          )}
          {query.isPending ? <Spinner /> : query.error ? <Alert kind="error">{errorMessage(query.error)}</Alert> : (
            <div ref={scroller} className="flex max-h-[32rem] min-h-[16rem] flex-col gap-3 overflow-y-auto">
              {messages.length ? messages.map((m) => <Bubble key={m.id} message={m} />) : (
                <EmptyState title="No messages yet">
                  Ask a question or use Request above to get a live interview token.
                </EmptyState>
              )}
            </div>
          )}
          <form onSubmit={onSubmit} className="mt-4 space-y-2">
            <label className="flex items-center gap-2 text-xs text-slate-600">
              <input type="checkbox" checked={asSecret} onChange={(e) => setAsSecret(e.target.checked)} />
              Send as OTP / password (hidden for everyone after 5 minutes)
            </label>
            <div className="flex gap-2">
              <input
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                placeholder="Write a message"
                className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <Button type="submit" loading={send.isPending} disabled={!draft.trim()}>Send</Button>
            </div>
          </form>
        </Card>
        <Card title="Tips">
          <p className="text-sm text-slate-600">
            After payment, your token appears in the chat and in the live interview panel above. In ApplyXAI Desktop, click{" "}
            <strong>Start mock interview</strong> and use the floating coach during the call.
          </p>
          <p className="mt-3 text-sm text-slate-500">
            Reports are saved under{" "}
            <Link to="/app/live-interviews" className="font-medium text-brand-700 underline">
              Live interviews
            </Link>
            .
          </p>
        </Card>
      </div>
    </>
  );
}
