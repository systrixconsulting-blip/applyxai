import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Alert, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { errorMessage, request } from "../../services/api";

type Channel = {
  id: string;
  slug: string;
  name: string;
  kind: string;
  member_count: number;
};

type Message = {
  id: string;
  body: string;
  created_at: string | null;
  is_internal_note: boolean;
};

const connectApi = {
  channels: () => request<{ items: Channel[] }>("/connect/channels").then((d) => d.items),
  create: (body: { name: string; kind?: string }) =>
    request<Channel>("/connect/channels", { method: "POST", body }),
  messages: (id: string) =>
    request<{ items: Message[] }>(`/connect/channels/${id}/messages`).then((d) => d.items),
  post: (id: string, body: string) =>
    request<Message>(`/connect/channels/${id}/messages`, { method: "POST", body: { body } }),
};

export function AdminConnectPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [name, setName] = useState("Ops");
  const [active, setActive] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const channels = useQuery({ queryKey: ["connect", "channels"], queryFn: connectApi.channels });
  const messages = useQuery({
    queryKey: ["connect", "messages", active],
    queryFn: () => connectApi.messages(active!),
    enabled: Boolean(active),
  });
  const create = useMutation({
    mutationFn: () => connectApi.create({ name, kind: "internal" }),
    onSuccess: () => {
      toast.success("Channel created");
      void qc.invalidateQueries({ queryKey: ["connect", "channels"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const send = useMutation({
    mutationFn: () => connectApi.post(active!, draft),
    onSuccess: () => {
      setDraft("");
      void qc.invalidateQueries({ queryKey: ["connect", "messages", active] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (channels.isLoading) return <Spinner />;
  if (channels.error) {
    return (
      <>
        <PageHeader title="ApplyX Connect" description="Internal collaboration channels." />
        <Alert kind="info">
          Connect is off until <code>ENABLE_APPLYX_CONNECT</code> is enabled. {errorMessage(channels.error)}
        </Alert>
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
          <input className="mt-1 block rounded border px-2 py-1" value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <Button size="sm" disabled={create.isPending} onClick={() => create.mutate()}>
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
                    className={`w-full rounded px-2 py-1.5 text-left text-sm ${active === ch.id ? "bg-slate-900 text-white" : "hover:bg-slate-100"}`}
                    onClick={() => setActive(ch.id)}
                  >
                    {ch.name}
                    <span className="ml-2 text-xs opacity-70">{ch.member_count}</span>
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
              <div className="mb-3 max-h-80 space-y-2 overflow-y-auto">
                {(messages.data ?? []).map((m) => (
                  <div key={m.id} className="rounded bg-slate-50 px-3 py-2 text-sm">
                    {m.body}
                  </div>
                ))}
              </div>
              <div className="flex gap-2">
                <input
                  className="flex-1 rounded border px-2 py-1 text-sm"
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder="Write a message"
                />
                <Button size="sm" disabled={!draft.trim() || send.isPending} onClick={() => send.mutate()}>
                  Send
                </Button>
              </div>
            </>
          )}
        </Card>
      </div>
    </>
  );
}
