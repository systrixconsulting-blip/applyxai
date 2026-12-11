import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ArrowLeft, ExternalLink, Radio, RefreshCw, Search } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Pagination } from "../../components/Pagination";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { adminJobSources, type JobSourceRow } from "../../services/endpoints";
import { PAGE_SIZE } from "./shared";

function shortHost(url?: string) {
  if (!url) return "";
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url.replace(/^https?:\/\//, "").replace(/\/$/, "");
  }
}

function CrawlTimer({ row }: { row: JobSourceRow }) {
  const started = row.crawl_started_at ? Date.parse(row.crawl_started_at) : NaN;
  if (!Number.isFinite(started)) return <span className="text-slate-500">In progress</span>;
  const elapsed = Math.max(0, Date.now() - started);
  const total = Math.floor(elapsed / 1000);
  const m = Math.floor(total / 60);
  const s = total % 60;
  return <span className="tabular-nums text-emerald-700">{m}:{s.toString().padStart(2, "0")}</span>;
}

export function AdminJobSourcesLivePage() {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const search = useDebounced(q.trim());
  const listQuery = {
    q: search || undefined,
    monitor: "active" as const,
    page,
    page_size: PAGE_SIZE,
  };
  const sources = useQuery({
    queryKey: ["admin", "job-sources", "live", listQuery],
    queryFn: () => adminJobSources.list(listQuery),
    placeholderData: keepPreviousData,
    refetchInterval: 3000,
  });
  const health = useQuery({
    queryKey: ["admin", "job-sources", "health"],
    queryFn: adminJobSources.health,
    refetchInterval: 3000,
  });
  const rows = sources.data?.items ?? [];
  const total = sources.data?.total ?? 0;

  return (
    <>
      <PageHeader
        title="Live scraping"
        description="Job sources currently crawling. This list refreshes every few seconds."
        actions={
          <div className="flex flex-wrap gap-2">
            <Link
              to="/admin/job-sources"
              className="inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden /> Job sources
            </Link>
            <Button variant="secondary" size="sm" loading={sources.isFetching} onClick={() => void sources.refetch()}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden /> Refresh
            </Button>
          </div>
        }
      />

      <div className="mb-4 grid gap-2 sm:grid-cols-2">
        <div className="rounded-xl bg-white px-4 py-3.5 shadow-sm ring-1 ring-slate-200/80">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Crawling now</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
            {(health.data?.sources_crawling ?? total).toLocaleString()}
          </p>
        </div>
        <div className="rounded-xl bg-white px-4 py-3.5 shadow-sm ring-1 ring-slate-200/80">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Discovery runs</p>
          <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
            {(health.data?.running ?? 0).toLocaleString()}
          </p>
        </div>
      </div>

      <Card className={cx("overflow-hidden !p-0", sources.isFetching && "opacity-70 transition-opacity")}>
        <div className="border-b border-slate-100 bg-slate-50/40 px-3 py-3 sm:px-4">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" aria-hidden />
            <input
              type="search"
              aria-label="Search live sources"
              value={q}
              onChange={(e) => { setQ(e.target.value); setPage(1); }}
              placeholder="Search name, key, or URL"
              maxLength={200}
              className="block w-full rounded-lg border-0 bg-white py-1.5 pl-8 pr-3 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-inset focus:ring-brand-600"
            />
          </div>
        </div>

        {sources.isLoading ? <Spinner /> : null}
        {sources.error && !sources.data ? (
          <div className="p-4"><Alert kind="error">{errorMessage(sources.error)}</Alert></div>
        ) : null}
        {sources.data && total === 0 ? (
          <div className="p-6">
            <EmptyState icon={<Radio className="h-10 w-10" />} title="No live scrapes">
              Nothing is crawling right now. Enable sources on Job sources to start discovery.
            </EmptyState>
          </div>
        ) : null}

        {rows.length > 0 ? (
          <ul className="divide-y divide-slate-100">
            {rows.map((s) => (
              <li key={s.key} className="px-3 py-3 sm:px-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="truncate font-medium text-slate-900">{s.name || s.key}</p>
                      <Badge tone="green">Crawling</Badge>
                    </div>
                    <p className="mt-0.5 truncate text-xs text-slate-500">
                      {s.key}
                      {s.authorized_url ? ` · ${shortHost(s.authorized_url)}` : ""}
                    </p>
                    <dl className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
                      <div><dt className="inline text-slate-400">Elapsed </dt><dd className="inline"><CrawlTimer row={s} /></dd></div>
                      <div><dt className="inline text-slate-400">Jobs found </dt><dd className="inline font-semibold tabular-nums">{s.discovered_count.toLocaleString()}</dd></div>
                      {s.crawl_started_at ? (
                        <div><dt className="inline text-slate-400">Started </dt><dd className="inline">{formatDateTime(s.crawl_started_at)}</dd></div>
                      ) : null}
                    </dl>
                  </div>
                  {s.authorized_url ? (
                    <a
                      href={s.authorized_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"
                    >
                      Open <ExternalLink className="h-3 w-3" aria-hidden />
                    </a>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        ) : null}

        {total > 0 ? (
          <div className="border-t border-slate-100 px-3 py-3 sm:px-4">
            <Pagination page={sources.data?.page ?? page} pageSize={sources.data?.page_size ?? PAGE_SIZE} total={total} onPage={setPage} />
          </div>
        ) : null}
      </Card>
    </>
  );
}
