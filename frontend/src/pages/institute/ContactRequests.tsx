import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  CheckCircle2,
  Inbox,
  Mail,
  MailOpen,
  Phone,
  RotateCcw,
  Search,
  Trash2,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { ConfirmDialog } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import {
  Alert,
  Badge,
  Button,
  cx,
  EmptyState,
  PageHeader,
  Spinner,
  StatCard,
} from "../../components/ui";
import { Pagination } from "../../components/Pagination";
import { formatDateTime } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import type { InstituteContactRequest } from "../../types";
import { FilterChips, prettyStatus } from "./campusUi";

type StatusFilter = "all" | "new" | "read" | "archived";

const STATUS_TONE: Record<string, "brand" | "blue" | "slate" | "green" | "amber"> = {
  new: "brand",
  read: "blue",
  archived: "slate",
};

const FILTERS = [
  { value: "all", label: "All" },
  { value: "new", label: "New" },
  { value: "read", label: "Read" },
  { value: "archived", label: "Archived" },
];

const PAGE_SIZE = 20;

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
    <div className="flex flex-wrap items-center justify-end gap-1.5">
      {row.status !== "read" ? (
        <Button type="button" size="sm" variant="secondary" loading={pending} onClick={() => onUpdate("read")}>
          <MailOpen className="h-3.5 w-3.5" aria-hidden />
          Mark read
        </Button>
      ) : null}
      {row.status !== "new" ? (
        <Button type="button" size="sm" variant="ghost" loading={pending} onClick={() => onUpdate("new")}>
          <RotateCcw className="h-3.5 w-3.5" aria-hidden />
          Mark new
        </Button>
      ) : null}
      {row.status !== "archived" ? (
        <Button type="button" size="sm" variant="danger" loading={pending} onClick={() => onUpdate("archived")}>
          <Archive className="h-3.5 w-3.5" aria-hidden />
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
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [page, setPage] = useState(1);
  const [checked, setChecked] = useState<Set<string>>(new Set());
  const [confirmBulkArchive, setConfirmBulkArchive] = useState(false);

  useEffect(() => {
    setPage(1);
    setChecked(new Set());
  }, [filter, search]);

  const summary = useQuery({
    queryKey: ["institute", "contact-requests", "summary"],
    queryFn: institute.contactRequestSummary,
    placeholderData: keepPreviousData,
  });
  const list = useQuery({
    queryKey: ["institute", "contact-requests", filter, search, page],
    queryFn: () =>
      institute.contactRequests({
        page,
        page_size: PAGE_SIZE,
        ...(filter === "all" ? {} : { status: filter }),
        ...(search ? { q: search } : {}),
      }),
    placeholderData: keepPreviousData,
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

  const bulkArchive = useMutation({
    mutationFn: (ids: string[]) => institute.bulkArchiveContactRequests(ids),
    onSuccess: async () => {
      setConfirmBulkArchive(false);
      setChecked(new Set());
      await client.invalidateQueries({ queryKey: ["institute", "contact-requests"] });
      toast.success("Archived selected messages.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? 0);
  const selected = useMemo(
    () => items.find((row) => row.id === selectedId) ?? items[0] ?? null,
    [items, selectedId],
  );
  const idsOnPage = items.map((row) => row.id);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => checked.has(id));

  const loading = summary.isLoading || list.isLoading;
  const err = (summary.error && !summary.data ? summary.error : null)
    ?? (list.error && !list.data ? list.error : null);

  function toggleChecked(id: string) {
    setChecked((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function togglePage() {
    setChecked((prev) => {
      const next = new Set(prev);
      if (allOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  }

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
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard icon={<Inbox className="h-4 w-4" aria-hidden />} label="Total" value={(summary.data?.total ?? 0).toLocaleString()} sub="All messages" />
            <StatCard icon={<Mail className="h-4 w-4" aria-hidden />} label="New" value={(summary.data?.new ?? 0).toLocaleString()} sub="Needs attention" />
            <StatCard icon={<CheckCircle2 className="h-4 w-4" aria-hidden />} label="Read" value={(summary.data?.read ?? 0).toLocaleString()} sub="Reviewed" />
            <StatCard icon={<Archive className="h-4 w-4" aria-hidden />} label="Archived" value={(summary.data?.archived ?? 0).toLocaleString()} sub="Closed" />
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Inbox</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search contact requests</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search name, email, subject…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips
                  options={FILTERS}
                  value={filter}
                  onChange={(next) => {
                    setFilter(next as StatusFilter);
                    setSelectedId(null);
                  }}
                />
              </div>
            </div>

            {checked.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{checked.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkArchive.isPending} onClick={() => setConfirmBulkArchive(true)}>
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Archive selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setChecked(new Set())}>
                  Clear
                </Button>
              </div>
            ) : null}

            {items.length === 0 ? (
              <div className="p-6">
                {search ? (
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No matching messages">
                    <p>Try a different name, email, or subject, or clear the search.</p>
                  </EmptyState>
                ) : (
                  <EmptyState icon={<Inbox className="h-8 w-8" aria-hidden />} title="No contact requests yet">
                    <p>
                      When someone submits the form on your campus <strong>/contact</strong> page, it appears here.
                    </p>
                  </EmptyState>
                )}
              </div>
            ) : (
              <div className="grid lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)] xl:grid-cols-[minmax(0,24rem)_minmax(0,1fr)]">
                <div className="border-b border-slate-100 lg:border-b-0 lg:border-r lg:border-slate-100">
                  <div className="flex items-center gap-2 border-b border-slate-100 px-4 py-2.5 text-xs font-medium text-slate-500">
                    <input
                      type="checkbox"
                      className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                      checked={allOnPageSelected}
                      onChange={togglePage}
                      aria-label="Select page"
                    />
                    Select page
                  </div>
                  <ul className="max-h-[28rem] divide-y divide-slate-100 overflow-y-auto lg:max-h-[36rem]">
                    {items.map((row) => {
                      const active = selected?.id === row.id;
                      const isChecked = checked.has(row.id);
                      return (
                        <li key={row.id} className={cx("flex items-stretch gap-0", active && "bg-brand-50/50")}>
                          <div className="flex items-start px-3 pt-3.5">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={isChecked}
                              onChange={() => toggleChecked(row.id)}
                              aria-label={`Select ${row.name}`}
                            />
                          </div>
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedId(row.id);
                              if (row.status === "new") {
                                update.mutate({ id: row.id, status: "read" });
                              }
                            }}
                            className={cx(
                              "min-w-0 flex-1 px-2 py-3 text-left transition-colors",
                              active ? "bg-brand-50/80" : "hover:bg-slate-50/80",
                            )}
                          >
                            <div className="flex items-start justify-between gap-2">
                              <p className={cx(
                                "truncate text-sm text-slate-900",
                                row.status === "new" ? "font-semibold" : "font-medium",
                              )}>
                                {row.name}
                              </p>
                              <Badge tone={STATUS_TONE[row.status] ?? "slate"}>
                                {prettyStatus(row.status)}
                              </Badge>
                            </div>
                            <p className="mt-0.5 truncate text-xs text-slate-600">
                              {row.subject || "Campus enquiry"}
                            </p>
                            <p className="mt-1 line-clamp-2 text-xs leading-5 text-slate-500">
                              {row.message}
                            </p>
                            <p className="mt-1.5 text-[11px] text-slate-400">
                              {formatDateTime(row.created_at)}
                            </p>
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                  {total > PAGE_SIZE ? (
                    <div className="border-t border-slate-100 px-3 py-3">
                      <Pagination
                        page={list.data?.page ?? page}
                        pageSize={PAGE_SIZE}
                        total={total}
                        onPage={setPage}
                      />
                    </div>
                  ) : null}
                </div>

                {selected ? (
                  <article className="flex min-h-[24rem] flex-col">
                    <header className="border-b border-slate-100 px-4 py-4 sm:px-6">
                      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3 className="text-lg font-semibold tracking-tight text-slate-900">
                              {selected.subject || "Campus enquiry"}
                            </h3>
                            <Badge tone={STATUS_TONE[selected.status] ?? "slate"}>
                              {prettyStatus(selected.status)}
                            </Badge>
                          </div>
                          <p className="mt-1 text-sm text-slate-500">
                            From <span className="font-medium text-slate-800">{selected.name}</span>
                            {" · "}
                            {formatDateTime(selected.created_at)}
                            {selected.hostname ? ` · ${selected.hostname}` : ""}
                          </p>
                        </div>
                        <StatusActions
                          row={selected}
                          pending={update.isPending}
                          onUpdate={(status) => update.mutate({ id: selected.id, status })}
                        />
                      </div>

                      <dl className="mt-4 grid gap-3 sm:grid-cols-2">
                        <div className="rounded-xl bg-slate-50/80 px-3.5 py-3 ring-1 ring-slate-200/70">
                          <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Email</dt>
                          <dd className="mt-1">
                            <a
                              className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-700 hover:underline"
                              href={`mailto:${selected.email}`}
                            >
                              <Mail className="h-3.5 w-3.5 shrink-0" aria-hidden />
                              {selected.email}
                            </a>
                          </dd>
                        </div>
                        <div className="rounded-xl bg-slate-50/80 px-3.5 py-3 ring-1 ring-slate-200/70">
                          <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Phone</dt>
                          <dd className="mt-1">
                            {selected.phone ? (
                              <a
                                className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-800 hover:underline"
                                href={`tel:${selected.phone}`}
                              >
                                <Phone className="h-3.5 w-3.5 shrink-0 text-slate-500" aria-hidden />
                                {selected.phone}
                              </a>
                            ) : (
                              <span className="text-sm text-slate-400">Not provided</span>
                            )}
                          </dd>
                        </div>
                      </dl>
                    </header>

                    <div className="flex-1 px-4 py-5 sm:px-6">
                      <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Message
                      </p>
                      <div className="rounded-2xl bg-gradient-to-br from-slate-50 via-white to-slate-50/60 px-5 py-5 text-sm leading-7 text-slate-800 shadow-sm ring-1 ring-slate-200/80 whitespace-pre-wrap break-words">
                        {selected.message}
                      </div>
                    </div>
                  </article>
                ) : null}
              </div>
            )}
          </section>
        </div>
      )}
      <ConfirmDialog
        open={confirmBulkArchive}
        title="Archive selected messages?"
        message={`Archive ${checked.size} contact request(s)?`}
        confirmLabel="Archive selected"
        danger
        loading={bulkArchive.isPending}
        onConfirm={() => bulkArchive.mutate([...checked])}
        onClose={() => setConfirmBulkArchive(false)}
      />
    </>
  );
}
