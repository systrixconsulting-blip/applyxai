import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ExternalLink, LayoutGrid, Search } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { TextInput } from "../../components/form";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, ButtonLink, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { adminJobSources } from "../../services/endpoints";
import { AdminMiniStat, FilterChip, PAGE_SIZE } from "./shared";

type Scope = "" | "pending" | "approved";

function shortHost(url?: string) {
  if (!url) return "";
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url.replace(/^https?:\/\//, "").replace(/\/$/, "");
  }
}

export function AdminJobPortalsPage() {
  const client = useQueryClient();
  const toast = useToast();
  const [q, setQ] = useState("");
  const [scope, setScope] = useState<Scope>("pending");
  const [page, setPage] = useState(1);
  const search = useDebounced(q.trim());
  const resetPage = () => setPage(1);

  const listQuery = {
    q: search || undefined,
    listing: "portals" as const,
    status: scope || undefined,
    page,
    page_size: PAGE_SIZE,
  };
  const portals = useQuery({
    queryKey: ["admin", "job-portals", listQuery],
    queryFn: () => adminJobSources.list(listQuery),
    placeholderData: keepPreviousData,
  });

  const approve = useMutation({
    mutationFn: (key: string) => adminJobSources.approvePortal(key),
    onSuccess: (row) => {
      toast.success(`${row.name || row.key} approved — enable it on Job sources when ready.`);
      void client.invalidateQueries({ queryKey: ["admin", "job-portals"] });
      void client.invalidateQueries({ queryKey: ["admin", "job-sources"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const rows = portals.data?.items ?? [];
  const counts = portals.data?.counts;
  const pendingN = counts?.job_portal_pending ?? 0;
  const approvedN = counts?.job_portal_approved ?? 0;
  const total = portals.data?.total ?? 0;
  const hasFilters = Boolean(search || scope);

  return (
    <>
      <PageHeader
        title="Job portals"
        description="Every public job board (Naukri, AICTE, LinkedIn search, …). Approve each one here; only approved portals appear on Job sources for enable, crawl interval, instructions, and runs."
        actions={
          <Link
            to="/admin/job-sources"
            className="inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
          >
            Open Job sources
          </Link>
        }
      />

      <div className="mb-6 grid gap-3 sm:grid-cols-3">
        <AdminMiniStat label="All portals">{(counts?.job_portal ?? total).toLocaleString()}</AdminMiniStat>
        <AdminMiniStat label="Pending approval">{pendingN.toLocaleString()}</AdminMiniStat>
        <AdminMiniStat label="Approved">{approvedN.toLocaleString()}</AdminMiniStat>
      </div>

      <Card className="mb-4">
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end">
          <div className="relative">
            <TextInput
              label="Search"
              value={q}
              onChange={(v) => { setQ(v); resetPage(); }}
              placeholder="Name, key, or URL"
              maxLength={200}
              className="pl-9"
            />
            <Search className="pointer-events-none absolute bottom-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden />
          </div>
          {hasFilters && (
            <button
              type="button"
              className="justify-self-start text-sm font-medium text-brand-700 hover:underline lg:mb-2.5"
              onClick={() => { setQ(""); setScope(""); resetPage(); }}
            >
              Clear all
            </button>
          )}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <FilterChip active={scope === ""} onClick={() => { setScope(""); resetPage(); }}>
            All
          </FilterChip>
          <FilterChip active={scope === "pending"} onClick={() => { setScope("pending"); resetPage(); }}>
            Pending ({pendingN.toLocaleString()})
          </FilterChip>
          <FilterChip active={scope === "approved"} onClick={() => { setScope("approved"); resetPage(); }}>
            Approved ({approvedN.toLocaleString()})
          </FilterChip>
        </div>
      </Card>

      <Card className={cx(portals.isFetching && "opacity-70 transition-opacity")} title={`Job portals (${total.toLocaleString()})`}>
        {portals.isLoading ? <Spinner /> : null}
        {portals.error && !portals.data ? <Alert kind="error">{errorMessage(portals.error)}</Alert> : null}
        {portals.data && total === 0 ? (
          <EmptyState icon={<LayoutGrid className="h-10 w-10" />} title="No job portals yet">
            Add a public job board URL from Job sources — it lands here for approval first.
          </EmptyState>
        ) : null}
        {portals.data && total > 0 && rows.length === 0 ? (
          <EmptyState title="No matches">Try a different search or filter.</EmptyState>
        ) : null}
        {rows.length > 0 ? (
          <ul className="divide-y divide-slate-100">
            {rows.map((s) => {
              const approved = Boolean(s.admin_verified || s.verified_company);
              const url = s.authorized_url || s.website_url || s.career_page_url || "";
              return (
                <li key={s.key} className="flex flex-wrap items-start justify-between gap-3 py-4 first:pt-0 last:pb-0">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-slate-900">{s.name || s.key}</p>
                    <p className="mt-0.5 truncate text-xs text-slate-500">
                      {s.key}
                      {url ? <> · {shortHost(url)}</> : null}
                    </p>
                    {url ? (
                      <a
                        className="mt-1.5 inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"
                        href={url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <ExternalLink className="h-3 w-3" aria-hidden /> Open job portal
                      </a>
                    ) : null}
                    <dl className="mt-3 grid gap-x-4 gap-y-1 text-xs text-slate-600 sm:grid-cols-3">
                      <div>
                        <dt className="text-slate-400">Jobs found</dt>
                        <dd className="font-medium text-slate-800">{s.discovered_count.toLocaleString()}</dd>
                      </div>
                      <div>
                        <dt className="text-slate-400">Failures</dt>
                        <dd className="font-medium text-slate-800">{s.failure_count.toLocaleString()}</dd>
                      </div>
                      <div>
                        <dt className="text-slate-400">Last success</dt>
                        <dd className="font-medium text-slate-800">
                          {s.last_success_at ? formatDateTime(s.last_success_at) : "Never"}
                        </dd>
                      </div>
                    </dl>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="blue">Job portal</Badge>
                    {approved ? (
                      <Badge tone="green">
                        <span className="inline-flex items-center gap-1">
                          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden /> Approved
                        </span>
                      </Badge>
                    ) : (
                      <Badge tone="amber">Pending approval</Badge>
                    )}
                    <Badge tone={s.enabled ? "green" : "slate"}>{s.enabled ? "Enabled" : "Disabled"}</Badge>
                    <ButtonLink to={`/admin/jobs?source=${encodeURIComponent(s.key)}`} size="sm" variant="secondary">
                      View
                    </ButtonLink>
                    {!approved ? (
                      <Button size="sm" loading={approve.isPending} onClick={() => approve.mutate(s.key)}>
                        Approve
                      </Button>
                    ) : (
                      <Link
                        to="/admin/job-sources"
                        className="inline-flex items-center justify-center rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
                      >
                        Manage on Job sources
                      </Link>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        ) : null}
        {total > 0 ? (
          <Pagination
            page={portals.data?.page ?? page}
            pageSize={portals.data?.page_size ?? PAGE_SIZE}
            total={total}
            onPage={setPage}
          />
        ) : null}
      </Card>
    </>
  );
}
