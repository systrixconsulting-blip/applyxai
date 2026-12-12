import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Inbox, Mail, Phone } from "lucide-react";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner, StatCard } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { formatDateTime } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import type { InstituteContactRequest } from "../../types";

type StatusFilter = "all" | "new" | "read" | "archived";

const STATUS_TONE: Record<string, "brand" | "blue" | "slate" | "green" | "amber"> = {
  new: "brand",
  read: "blue",
  archived: "slate",
};

function StatusActions({
  row,
  onUpdate,
  pending,
}: {
  row: InstituteContactRequest;
  onUpdate: (status: "new" | "read" | "archived") => void;
  pending: boolean;
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {row.status !== "read" ? (
        <Button type="button" size="sm" variant="secondary" loading={pending} onClick={() => onUpdate("read")}>
          Mark read
        </Button>
      ) : null}
      {row.status !== "new" ? (
        <Button type="button" size="sm" variant="ghost" loading={pending} onClick={() => onUpdate("new")}>
          Mark new
        </Button>
      ) : null}
      {row.status !== "archived" ? (
        <Button type="button" size="sm" variant="ghost" loading={pending} onClick={() => onUpdate("archived")}>
          Archive
        </Button>
      ) : null}
    </div>
  );
}

export function InstituteContactRequestsPage() {
  const toast = useToast();
  const client = useQueryClient();
  const [filter, setFilter] = useState<StatusFilter>("all");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const summary = useQuery({
    queryKey: ["institute", "contact-requests", "summary"],
    queryFn: institute.contactRequestSummary,
  });
  const list = useQuery({
    queryKey: ["institute", "contact-requests", filter],
    queryFn: () =>
      institute.contactRequests({
        page: 1,
        page_size: 50,
        ...(filter === "all" ? {} : { status: filter }),
      }),
  });

  const update = useMutation({
    mutationFn: ({ id, status }: { id: string; status: "new" | "read" | "archived" }) =>
      institute.updateContactRequest(id, status),
    onSuccess: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: ["institute", "contact-requests"] }),
      ]);
      toast.success("Updated.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const items = list.data?.items ?? [];
  const selected = useMemo(
    () => items.find((row) => row.id === selectedId) ?? items[0] ?? null,
    [items, selectedId],
  );

  const loading = summary.isLoading || list.isLoading;
  const err = (summary.error && !summary.data ? summary.error : null)
    ?? (list.error && !list.data ? list.error : null);

  return (
    <>
      <PageHeader
        title="Contact requests"
        description="Messages sent from your public campus contact page."
      />

      {loading ? <Spinner /> : err ? (
        <Alert kind="error">{errorMessage(err)}</Alert>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-4">
            <StatCard icon={<Inbox className="h-4 w-4" aria-hidden />} label="Total" value={(summary.data?.total ?? 0).toLocaleString()} sub="All messages" />
            <StatCard icon={<Mail className="h-4 w-4" aria-hidden />} label="New" value={(summary.data?.new ?? 0).toLocaleString()} sub="Needs attention" />
            <StatCard icon={<Mail className="h-4 w-4" aria-hidden />} label="Read" value={(summary.data?.read ?? 0).toLocaleString()} sub="Reviewed" />
            <StatCard icon={<Inbox className="h-4 w-4" aria-hidden />} label="Archived" value={(summary.data?.archived ?? 0).toLocaleString()} sub="Closed" />
          </div>

          <div className="flex flex-wrap gap-2" role="tablist" aria-label="Filter by status">
            {([
              ["all", "All"],
              ["new", "New"],
              ["read", "Read"],
              ["archived", "Archived"],
            ] as const).map(([id, label]) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={filter === id}
                onClick={() => { setFilter(id); setSelectedId(null); }}
                className={
                  filter === id
                    ? "rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-medium text-white"
                    : "rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
                }
              >
                {label}
              </button>
            ))}
          </div>

          {items.length === 0 ? (
            <Card>
              <EmptyState icon={<Inbox className="h-8 w-8" aria-hidden />} title="No contact requests yet">
                <p>
                  When someone submits the form on your campus <strong>/contact</strong> page, it appears here.
                </p>
              </EmptyState>
            </Card>
          ) : (
            <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
              <Card title="Inbox">
                <ul className="divide-y divide-slate-100">
                  {items.map((row) => {
                    const active = selected?.id === row.id;
                    return (
                      <li key={row.id}>
                        <button
                          type="button"
                          onClick={() => {
                            setSelectedId(row.id);
                            if (row.status === "new") {
                              update.mutate({ id: row.id, status: "read" });
                            }
                          }}
                          className={
                            active
                              ? "flex w-full flex-col gap-1 rounded-xl bg-brand-50 px-3 py-3 text-left ring-1 ring-brand-200"
                              : "flex w-full flex-col gap-1 rounded-xl px-3 py-3 text-left hover:bg-slate-50"
                          }
                        >
                          <div className="flex items-start justify-between gap-2">
                            <p className="truncate text-sm font-semibold text-slate-900">{row.name}</p>
                            <Badge tone={STATUS_TONE[row.status] ?? "slate"}>{row.status}</Badge>
                          </div>
                          <p className="truncate text-xs text-slate-500">{row.subject || "Campus enquiry"}</p>
                          <p className="text-[11px] text-slate-400">{formatDateTime(row.created_at)}</p>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </Card>

              {selected ? (
                <Card
                  title={selected.subject || "Campus enquiry"}
                  actions={
                    <StatusActions
                      row={selected}
                      pending={update.isPending}
                      onUpdate={(status) => update.mutate({ id: selected.id, status })}
                    />
                  }
                >
                  <div className="space-y-4">
                    <div className="flex flex-wrap gap-3 text-sm text-slate-600">
                      <span className="inline-flex items-center gap-1.5">
                        <Mail className="h-3.5 w-3.5 text-brand-600" aria-hidden />
                        <a className="font-medium text-slate-900 hover:underline" href={`mailto:${selected.email}`}>
                          {selected.email}
                        </a>
                      </span>
                      {selected.phone ? (
                        <span className="inline-flex items-center gap-1.5">
                          <Phone className="h-3.5 w-3.5 text-brand-600" aria-hidden />
                          {selected.phone}
                        </span>
                      ) : null}
                    </div>
                    <p className="text-xs text-slate-400">
                      From {selected.name} · {formatDateTime(selected.created_at)}
                      {selected.hostname ? ` · ${selected.hostname}` : ""}
                    </p>
                    <div className="rounded-xl bg-slate-50 p-4 text-sm leading-7 text-slate-800 ring-1 ring-slate-200/80 whitespace-pre-wrap break-words">
                      {selected.message}
                    </div>
                  </div>
                </Card>
              ) : null}
            </div>
          )}
        </div>
      )}
    </>
  );
}
