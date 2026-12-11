import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { formatDateTime, formatRelative } from "../../lib/format";
import { ApiError, errorMessage, request } from "../../services/api";

type ChannelKind = "internal" | "candidate_private";

type Channel = {
  id: string;
  slug: string;
  name: string;
  kind: ChannelKind | string;
  candidate_user_id: string | null;
  created_by_user_id: string | null;
  created_by: string | null;
  member_count: number;
  created_at: string | null;
};

type Message = {
  id: string;
  body: string;
  author_user_id: string | null;
  author: string | null;
  created_at: string | null;
  is_ai: boolean;
  is_internal_note: boolean;
};

const KIND_LABELS: Record<string, string> = {
  internal: "Internal",
  candidate_private: "Candidate private",
};

const connectApi = {
  channels: () => request<{ items: Channel[] }>("/connect/channels").then((d) => d.items),
  create: (body: { name: string; kind: ChannelKind; candidate_user_id?: string }) =>
    request<Channel>("/connect/channels", { method: "POST", body }),
  archive: (id: string) => request<Channel>(`/connect/channels/${id}/archive`, { method: "POST" }),
  messages: (id: string) =>
    request<{ items: Message[] }>(`/connect/channels/${id}/messages`).then((d) => d.items),
  post: (id: string, body: string, is_internal_note: boolean) =>
    request<Message>(`/connect/channels/${id}/messages`, {
      method: "POST",
      body: { body, is_internal_note },
    }),
};

export function AdminConnectPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [name, setName] = useState("Ops");
  const [kind, setKind] = useState<ChannelKind>("internal");
  const [candidateUserId, setCandidateUserId] = useState("");
  const [active, setActive] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [internalNote, setInternalNote] = useState(false);

  const channels = useQuery({ queryKey: ["connect", "channels"], queryFn: connectApi.channels });
  const messages = useQuery({
    queryKey: ["connect", "messages", active],
    queryFn: () => connectApi.messages(active!),
    enabled: Boolean(active),
  });

  const activeChannel = useMemo(
    () => (channels.data ?? []).find((ch) => ch.id === active) ?? null,
    [channels.data, active],
  );

  const create = useMutation({
    mutationFn: () => {
      const body: { name: string; kind: ChannelKind; candidate_user_id?: string } = { name, kind };
      if (kind === "candidate_private" && candidateUserId.trim()) {
        body.candidate_user_id = candidateUserId.trim();
      }
      return connectApi.create(body);
    },
    onSuccess: (ch) => {
      toast.success("Channel created");
      setActive(ch.id);
      void qc.invalidateQueries({ queryKey: ["connect", "channels"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const send = useMutation({
    mutationFn: () => connectApi.post(active!, draft, internalNote),
    onSuccess: () => {
      setDraft("");
      void qc.invalidateQueries({ queryKey: ["connect", "messages", active] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const archive = useMutation({
    mutationFn: () => connectApi.archive(active!),
    onSuccess: () => {
      toast.success("Channel archived");
      setActive(null);
      void qc.invalidateQueries({ queryKey: ["connect", "channels"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (channels.isLoading) return <Spinner />;
  if (channels.error) {
    const disabled =
      channels.error instanceof ApiError &&
      (channels.error.status === 404 || channels.error.code === "NOT_AVAILABLE");
    if (disabled) {
      return (
        <>
          <PageHeader title="ApplyX Connect" description="Internal collaboration channels." />
          <Card className="p-6">
            <EmptyState title="Connect is disabled">
              <p className="text-sm text-slate-500">
                ApplyX Connect is turned off in platform settings. Enable{" "}
                <code>ENABLE_APPLYX_CONNECT</code> when you are ready to use internal channels.
              </p>
            </EmptyState>
          </Card>
        </>
      );
    }
    return (
      <>
        <PageHeader title="ApplyX Connect" description="Internal collaboration channels." />
        <Alert kind="error">{errorMessage(channels.error)}</Alert>
      </>
    );
  }
  const items = channels.data ?? [];

  return (
    <>
      <PageHeader title="ApplyX Connect" description="Internal channels for staff collaboration (MVP)." />
      <Card className="mb-4 flex flex-wrap items-end gap-3 p-4">
        <label className="text-sm">
          Channel name
          <input
            className="mt-1 block rounded border px-2 py-1"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </label>
        <label className="text-sm">
          Kind
          <select
            className="mt-1 block rounded border px-2 py-1"
            value={kind}
            onChange={(e) => setKind(e.target.value as ChannelKind)}
          >
            <option value="internal">Internal</option>
            <option value="candidate_private">Candidate private</option>
          </select>
        </label>
        {kind === "candidate_private" ? (
          <label className="text-sm">
            Candidate user ID
            <input
              className="mt-1 block min-w-[16rem] rounded border px-2 py-1 font-mono text-xs"
              value={candidateUserId}
              onChange={(e) => setCandidateUserId(e.target.value)}
              placeholder="UUID of candidate"
            />
          </label>
        ) : null}
        <Button
          size="sm"
          disabled={create.isPending || !name.trim() || (kind === "candidate_private" && !candidateUserId.trim())}
          onClick={() => create.mutate()}
        >
          Create channel
        </Button>
      </Card>
      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="p-3 lg:col-span-1">
          {items.length === 0 ? (
            <EmptyState title="No channels" />
          ) : (
            <ul className="space-y-1">
              {items.map((ch) => (
                <li key={ch.id}>
                  <button
                    type="button"
                    className={`w-full rounded px-2 py-1.5 text-left text-sm ${
                      active === ch.id ? "bg-slate-900 text-white" : "hover:bg-slate-100"
                    }`}
                    onClick={() => setActive(ch.id)}
                  >
                    <span className="flex items-center justify-between gap-2">
                      <span className="truncate font-medium">{ch.name}</span>
                      <span className={`shrink-0 text-xs ${active === ch.id ? "opacity-80" : "text-slate-500"}`}>
                        {ch.member_count} {ch.member_count === 1 ? "member" : "members"}
                      </span>
                    </span>
                    <span className={`mt-0.5 block text-xs ${active === ch.id ? "opacity-70" : "text-slate-500"}`}>
                      {KIND_LABELS[ch.kind] ?? ch.kind}
                      {ch.created_at ? ` · ${formatRelative(ch.created_at)}` : ""}
                      {ch.created_by ? ` · ${ch.created_by}` : ""}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card className="p-3 lg:col-span-2">
          {!active ? (
            <p className="text-sm text-slate-500">Select a channel.</p>
          ) : messages.isLoading ? (
            <Spinner />
          ) : (
            <>
              {activeChannel ? (
                <div className="mb-3 flex flex-wrap items-center gap-2 border-b border-slate-100 pb-2 text-sm">
                  <span className="font-medium text-slate-900">{activeChannel.name}</span>
                  <Badge tone="slate">{KIND_LABELS[activeChannel.kind] ?? activeChannel.kind}</Badge>
                  <span className="text-xs text-slate-500">
                    {activeChannel.member_count} {activeChannel.member_count === 1 ? "member" : "members"}
                  </span>
                  {activeChannel.created_by ? (
                    <span className="text-xs text-slate-500">Created by {activeChannel.created_by}</span>
                  ) : null}
                  {activeChannel.created_at ? (
                    <span className="text-xs text-slate-500">{formatDateTime(activeChannel.created_at)}</span>
                  ) : null}
                  <Button
                    size="sm"
                    variant="secondary"
                    className="ml-auto"
                    loading={archive.isPending}
                    onClick={() => archive.mutate()}
                  >
                    Archive
                  </Button>
                </div>
              ) : null}
              <div className="mb-3 max-h-80 space-y-2 overflow-y-auto">
                {(messages.data ?? []).length === 0 ? (
                  <p className="text-sm text-slate-500">No messages yet.</p>
                ) : (
                  (messages.data ?? []).map((m) => (
                    <div
                      key={m.id}
                      className={`rounded px-3 py-2 text-sm ${
                        m.is_internal_note ? "border border-amber-200 bg-amber-50" : "bg-slate-50"
                      }`}
                    >
                      <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                        <span className="font-medium text-slate-700">
                          {m.author ?? (m.is_ai ? "AI" : "Unknown")}
                        </span>
                        {m.is_internal_note ? <Badge tone="amber">Internal note</Badge> : null}
                        {m.created_at ? (
                          <span title={formatDateTime(m.created_at)}>{formatRelative(m.created_at)}</span>
                        ) : null}
                      </div>
                      <p className="whitespace-pre-wrap text-slate-800">{m.body}</p>
                    </div>
                  ))
                )}
              </div>
              <div className="space-y-2">
                <label className="flex items-center gap-2 text-sm text-slate-600">
                  <input
                    type="checkbox"
                    checked={internalNote}
                    onChange={(e) => setInternalNote(e.target.checked)}
                  />
                  Post as internal note
                </label>
                <div className="flex gap-2">
                  <input
                    className="flex-1 rounded border px-2 py-1 text-sm"
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    placeholder={internalNote ? "Write an internal note" : "Write a message"}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && draft.trim() && !send.isPending) send.mutate();
                    }}
                  />
                  <Button size="sm" disabled={!draft.trim() || send.isPending} onClick={() => send.mutate()}>
                    Send
                  </Button>
                </div>
              </div>
            </>
          )}
        </Card>
      </div>
    </>
  );
}
