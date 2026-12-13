import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Search, Trash2 } from "lucide-react";
import { type ReactNode, useEffect, useMemo, useState } from "react";
import { ConfirmDialog } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Button, ButtonLink, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import type { Page } from "../../types";
import { FilterChips } from "./campusUi";

export type CampusListQuery = {
  q?: string;
  status?: string;
  page?: number;
  page_size?: number;
  [key: string]: string | number | undefined;
};

export type CampusFilterOption = { value: string; label: string };

export type CampusBulkAction = {
  key: string;
  label: string;
  danger?: boolean;
  confirmTitle?: string;
  confirmMessage?: string;
  run: (ids: string[]) => Promise<unknown>;
};

const DEFAULT_PAGE_SIZE = 20;

export function useCampusPagedList<T extends { id?: string }>(
  key: string,
  load: (query: CampusListQuery) => Promise<Page<T> | { items: T[]; total?: number; page?: number; page_size?: number }>,
  query: CampusListQuery,
) {
  return useQuery({
    queryKey: ["institute", "campus", key, query],
    queryFn: () => load(query),
    placeholderData: keepPreviousData,
  });
}

export function CampusDataTable<T extends Record<string, unknown>>({
  title,
  description,
  createTo,
  createLabel,
  queryKey,
  load,
  renderItem,
  emptyTitle,
  filters,
  filterKey = "status",
  extraFilters,
  searchPlaceholder = "Search…",
  pageSize = DEFAULT_PAGE_SIZE,
  bulkActions,
  rowId = (row) => String(row.id || ""),
  footer,
  toolbarExtra,
  listClassName,
  embedded,
}: {
  title: string;
  description?: string;
  createTo?: string;
  createLabel?: string;
  queryKey: string;
  load: (query: CampusListQuery) => Promise<Page<T> | { items: T[]; total?: number; page?: number; page_size?: number }>;
  renderItem: (row: T, ctx: { selected: boolean; toggle: () => void }) => ReactNode;
  emptyTitle?: string;
  filters?: CampusFilterOption[];
  filterKey?: string;
  extraFilters?: ReactNode;
  searchPlaceholder?: string;
  pageSize?: number;
  bulkActions?: CampusBulkAction[];
  rowId?: (row: T) => string;
  footer?: ReactNode;
  toolbarExtra?: ReactNode;
  listClassName?: string;
  /** Omit page header; render only the list card (for pages with custom chrome). */
  embedded?: boolean;
}) {
  const toast = useToast();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const search = useDebounced(q.trim(), 300);
  const [filterValue, setFilterValue] = useState("all");
  const [extra] = useState<Record<string, string>>({});
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [pendingBulk, setPendingBulk] = useState<CampusBulkAction | null>(null);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, filterValue, JSON.stringify(extra)]);

  const query: CampusListQuery = useMemo(() => {
    const out: CampusListQuery = {
      q: search || undefined,
      page,
      page_size: pageSize,
      ...extra,
    };
    if (filterValue && filterValue !== "all") out[filterKey] = filterValue;
    return out;
  }, [search, filterValue, filterKey, page, pageSize, extra]);

  const list = useCampusPagedList(queryKey, load, query);
  const items = (list.data?.items ?? []) as T[];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => rowId(row)).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const someSelected = selected.size > 0;

  const toggle = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleAllOnPage = () => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (allOnPageSelected) {
        for (const id of idsOnPage) next.delete(id);
      } else {
        for (const id of idsOnPage) next.add(id);
      }
      return next;
    });
  };

  const bulkMut = useMutation({
    mutationFn: async (action: CampusBulkAction) => action.run([...selected]),
    onSuccess: () => {
      toast.success("Updated selected rows.");
      setSelected(new Set());
      setPendingBulk(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", queryKey] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const listCard = (
      <Card
        title={`All ${title.toLowerCase()}`}
        actions={
          <span className="text-sm tabular-nums text-slate-500">
            {total.toLocaleString()} total
          </span>
        }
      >
        <div className="mb-4 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <label className="relative block min-w-0 flex-1 lg:max-w-md">
            <span className="sr-only">Search</span>
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder={searchPlaceholder}
              className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
            />
          </label>
          <div className="flex flex-wrap items-center gap-2">
            {filters?.length ? (
              <FilterChips options={[{ value: "all", label: "All" }, ...filters]} value={filterValue} onChange={setFilterValue} />
            ) : null}
            {toolbarExtra}
            {extraFilters}
          </div>
        </div>

        {someSelected && bulkActions?.length ? (
          <div className="mb-4 flex flex-wrap items-center gap-2 rounded-xl border border-brand-200 bg-brand-50/40 px-3 py-2.5">
            <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
            {bulkActions.map((action) => (
              <Button
                key={action.key}
                size="sm"
                variant={action.danger ? "danger" : "secondary"}
                loading={bulkMut.isPending && pendingBulk?.key === action.key}
                disabled={bulkMut.isPending}
                onClick={() => {
                  if (action.confirmTitle || action.danger) setPendingBulk(action);
                  else bulkMut.mutate(action);
                }}
              >
                {action.danger ? <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden /> : null}
                {action.label}
              </Button>
            ))}
            <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>
              Clear
            </Button>
          </div>
        ) : null}

        {list.isLoading ? (
          <Spinner />
        ) : list.error ? (
          <Alert kind="error">{errorMessage(list.error)}</Alert>
        ) : !items.length ? (
          <EmptyState title={emptyTitle || `No ${title.toLowerCase()} yet`}>
            {createTo && createLabel ? (
              <ButtonLink to={createTo} className="mt-3">
                {createLabel}
              </ButtonLink>
            ) : null}
          </EmptyState>
        ) : (
          <>
            {bulkActions?.length ? (
              <label className="mb-2 flex items-center gap-2 text-sm text-slate-600">
                <input
                  type="checkbox"
                  className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                  checked={allOnPageSelected}
                  onChange={toggleAllOnPage}
                />
                Select page
              </label>
            ) : null}
            <ul className={cx("divide-y divide-slate-100 text-sm", listClassName)}>
              {items.map((row) => {
                const id = rowId(row);
                const isSelected = selected.has(id);
                return (
                  <li key={id || JSON.stringify(row)} className={cx("py-2", isSelected && "bg-brand-50/40")}>
                    <div className="flex items-start gap-3">
                      {bulkActions?.length ? (
                        <input
                          type="checkbox"
                          className="mt-1 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                          checked={isSelected}
                          onChange={() => toggle(id)}
                          aria-label="Select row"
                        />
                      ) : null}
                      <div className="min-w-0 flex-1">
                        {renderItem(row, { selected: isSelected, toggle: () => toggle(id) })}
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
            <Pagination page={page} pageSize={pageSize} total={total} onPage={setPage} />
          </>
        )}
      </Card>
  );

  return (
    <>
      {!embedded ? (
        <>
          <PageHeader
            title={title}
            description={description}
            actions={
              createTo && createLabel ? <ButtonLink to={createTo}>{createLabel}</ButtonLink> : undefined
            }
          />
          {footer}
        </>
      ) : null}
      {embedded ? footer : null}
      {listCard}

      <ConfirmDialog
        open={Boolean(pendingBulk)}
        title={pendingBulk?.confirmTitle || "Confirm action"}
        message={
          pendingBulk?.confirmMessage
          || `Apply “${pendingBulk?.label || "action"}” to ${selected.size} selected row(s)?`
        }
        confirmLabel={pendingBulk?.label || "Confirm"}
        danger={pendingBulk?.danger}
        loading={bulkMut.isPending}
        onConfirm={() => pendingBulk && bulkMut.mutate(pendingBulk)}
        onClose={() => setPendingBulk(null)}
      />
    </>
  );
}

/** Optional helper for card grids that still need server paging + selection. */
export function CampusListToolbar({
  q,
  onQ,
  searchPlaceholder,
  filters,
  filterValue,
  onFilter,
  children,
}: {
  q: string;
  onQ: (v: string) => void;
  searchPlaceholder?: string;
  filters?: CampusFilterOption[];
  filterValue?: string;
  onFilter?: (v: string) => void;
  children?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
      <label className="relative block min-w-0 flex-1 lg:max-w-md">
        <span className="sr-only">Search</span>
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
        <input
          value={q}
          onChange={(e) => onQ(e.target.value)}
          placeholder={searchPlaceholder || "Search…"}
          className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
        />
      </label>
      <div className="flex flex-wrap items-center gap-2">
        {filters?.length && onFilter ? (
          <FilterChips
            options={[{ value: "all", label: "All" }, ...filters]}
            value={filterValue || "all"}
            onChange={onFilter}
          />
        ) : null}
        {children}
      </div>
    </div>
  );
}
