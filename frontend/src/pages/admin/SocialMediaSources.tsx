import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, ExternalLink, Plus, RefreshCw, Search, Share2, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Select, TextInput } from "../../components/form";
import { Modal } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { adminSocialMediaSources } from "../../services/endpoints";
import type { SocialMediaPlatform, SocialMediaSource, SocialMediaSourceKind, SocialMediaSourceStatus } from "../../types";
import { AdminMiniStat, FilterChip, PAGE_SIZE } from "./shared";

type Scope = "" | SocialMediaSourceStatus;
type PlatformFilter = "" | SocialMediaPlatform;

const PLATFORMS: { value: SocialMediaPlatform; label: string }[] = [
  { value: "facebook", label: "Facebook" },
  { value: "instagram", label: "Instagram" },
  { value: "telegram", label: "Telegram" },
  { value: "linkedin", label: "LinkedIn" },
];

const KINDS: { value: SocialMediaSourceKind; label: string }[] = [
  { value: "group", label: "Group" },
  { value: "channel", label: "Channel" },
  { value: "page", label: "Page" },
];

function platformTone(platform: string): "blue" | "green" | "amber" | "slate" | "red" {
  if (platform === "facebook") return "blue";
  if (platform === "instagram") return "amber";
  if (platform === "telegram") return "blue";
  if (platform === "linkedin") return "green";
  return "slate";
}

function shortHost(url?: string) {
  if (!url) return "";
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url.replace(/^https?:\/\//, "").replace(/\/$/, "");
  }
}

const emptyForm = {
  url: "",
  name: "",
  platform: "" as "" | SocialMediaPlatform,
  source_kind: "" as "" | SocialMediaSourceKind,
  notes: "",
  attest: false,
};

export function AdminSocialMediaSourcesPage() {
  const client = useQueryClient();
  const toast = useToast();
  const [q, setQ] = useState("");
  const [scope, setScope] = useState<Scope>("");
  const [platform, setPlatform] = useState<PlatformFilter>("");
  const [page, setPage] = useState(1);
  const [addOpen, setAddOpen] = useState(false);
  const [form, setForm] = useState(emptyForm);
  const autoSynced = useRef(false);
  const search = useDebounced(q.trim());
  const resetPage = () => setPage(1);

  const listQuery = {
    q: search || undefined,
    status: scope || undefined,
    platform: platform || undefined,
    page,
    page_size: PAGE_SIZE,
  };
  const list = useQuery({
    queryKey: ["admin", "social-media-sources", listQuery],
    queryFn: () => adminSocialMediaSources.list(listQuery),
    placeholderData: keepPreviousData,
  });

  const sync = useMutation({
    mutationFn: () => adminSocialMediaSources.syncFromJobSources(),
    onSuccess: (r) => {
      toast.success(`Synced ${r.created} new · ${r.updated} updated from Job sources.`);
      void client.invalidateQueries({ queryKey: ["admin", "social-media-sources"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const create = useMutation({
    mutationFn: () =>
      adminSocialMediaSources.create({
        url: form.url.trim(),
        name: form.name.trim() || undefined,
        platform: form.platform || undefined,
        source_kind: form.source_kind || undefined,
        notes: form.notes.trim() || undefined,
        public_listing_attestation: form.attest,
      }),
    onSuccess: (row) => {
      toast.success(`${row.name} added for review.`);
      setAddOpen(false);
      setForm(emptyForm);
      void client.invalidateQueries({ queryKey: ["admin", "social-media-sources"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  useEffect(() => {
    if (autoSynced.current || list.isLoading || list.error || !list.isFetched) return;
    if ((list.data?.counts?.all ?? 0) > 0) {
      autoSynced.current = true;
      return;
    }
    autoSynced.current = true;
    void adminSocialMediaSources.syncFromJobSources()
      .then((r) => {
        if (r.created || r.updated) {
          toast.success(`Loaded ${r.created + r.updated} channels from Job sources.`);
        }
        void client.invalidateQueries({ queryKey: ["admin", "social-media-sources"] });
      })
      .catch(() => {
        /* keep empty state; user can click Sync channels */
      });
  }, [list.isLoading, list.isFetched, list.error, list.data?.counts?.all, client, toast]);

  const approve = useMutation({
    mutationFn: (id: string) => adminSocialMediaSources.approve(id),
    onSuccess: (row) => {
      toast.success(`${row.name} approved.`);
      void client.invalidateQueries({ queryKey: ["admin", "social-media-sources"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const reject = useMutation({
    mutationFn: (id: string) => adminSocialMediaSources.reject(id, { reason: "Rejected by admin" }),
    onSuccess: (row) => {
      toast.success(`${row.name} rejected.`);
      void client.invalidateQueries({ queryKey: ["admin", "social-media-sources"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const remove = useMutation({
    mutationFn: (id: string) => adminSocialMediaSources.remove(id),
    onSuccess: () => {
      toast.success("Source removed.");
      void client.invalidateQueries({ queryKey: ["admin", "social-media-sources"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const rows = list.data?.items ?? [];
  const counts = list.data?.counts;
  const pendingN = counts?.pending ?? 0;
  const approvedN = counts?.approved ?? 0;
  const rejectedN = counts?.rejected ?? 0;
  const total = list.data?.total ?? 0;
  const hasFilters = Boolean(search || scope || platform);
  const canAdd =
    form.url.trim().length >= 8
    && form.attest
    && !create.isPending;

  return (
    <>
      <PageHeader
        title="Social media sources"
        description="Facebook, Instagram, Telegram, and LinkedIn groups or channels. Add a public link, review it, then approve."
        actions={(
          <div className="flex flex-wrap items-center gap-2">
            <Button size="sm" variant="secondary" loading={sync.isPending} onClick={() => sync.mutate()}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden /> Sync channels
            </Button>
            <Button size="sm" onClick={() => setAddOpen(true)}>
              <Plus className="h-3.5 w-3.5" aria-hidden /> Add source link
            </Button>
          </div>
        )}
      />

      <div className="mb-6 grid gap-3 sm:grid-cols-4">
        <AdminMiniStat label="All sources">{(counts?.all ?? total).toLocaleString()}</AdminMiniStat>
        <AdminMiniStat label="Pending">{pendingN.toLocaleString()}</AdminMiniStat>
        <AdminMiniStat label="Approved">{approvedN.toLocaleString()}</AdminMiniStat>
        <AdminMiniStat label="Rejected">{rejectedN.toLocaleString()}</AdminMiniStat>
      </div>

      <Card className="mb-4">
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_220px_auto] lg:items-end">
          <div className="relative">
            <TextInput
              label="Search"
              value={q}
              onChange={(v) => { setQ(v); resetPage(); }}
              placeholder="Name, URL, or notes"
              maxLength={200}
              className="pl-9"
            />
            <Search className="pointer-events-none absolute bottom-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden />
          </div>
          <Select
            label="Platform"
            value={platform}
            onChange={(v) => { setPlatform(v as PlatformFilter); resetPage(); }}
            options={[
              { value: "", label: "All platforms" },
              ...PLATFORMS.map((p) => ({ value: p.value, label: p.label })),
            ]}
          />
          {hasFilters ? (
            <button
              type="button"
              className="justify-self-start text-sm font-medium text-brand-700 hover:underline lg:mb-2.5"
              onClick={() => { setQ(""); setScope(""); setPlatform(""); resetPage(); }}
            >
              Clear all
            </button>
          ) : <span />}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <FilterChip active={scope === ""} onClick={() => { setScope(""); resetPage(); }}>All</FilterChip>
          <FilterChip active={scope === "pending"} onClick={() => { setScope("pending"); resetPage(); }}>
            Pending ({pendingN.toLocaleString()})
          </FilterChip>
          <FilterChip active={scope === "approved"} onClick={() => { setScope("approved"); resetPage(); }}>
            Approved ({approvedN.toLocaleString()})
          </FilterChip>
          <FilterChip active={scope === "rejected"} onClick={() => { setScope("rejected"); resetPage(); }}>
            Rejected ({rejectedN.toLocaleString()})
          </FilterChip>
        </div>
      </Card>

      <Card className={cx(list.isFetching && "opacity-70 transition-opacity")} title={`Sources (${total.toLocaleString()})`}>
        {list.isLoading ? <Spinner /> : null}
        {list.error && !list.data ? <Alert kind="error">{errorMessage(list.error)}</Alert> : null}
        {list.data && total === 0 ? (
          <EmptyState icon={<Share2 className="h-10 w-10" />} title="No social media sources yet">
            Add a Facebook group, Instagram page, Telegram channel, or LinkedIn group link to start the review queue.
          </EmptyState>
        ) : null}
        {list.data && total > 0 && rows.length === 0 ? (
          <EmptyState title="No matches">Try a different search or filter.</EmptyState>
        ) : null}
        {rows.length > 0 ? (
          <ul className="divide-y divide-slate-100">
            {rows.map((s: SocialMediaSource) => (
              <li key={s.id} className="flex flex-wrap items-start justify-between gap-3 py-4 first:pt-0 last:pb-0">
                <div className="min-w-0">
                  <p className="truncate font-medium text-slate-900">{s.name}</p>
                  <p className="mt-0.5 truncate text-xs text-slate-500">
                    {shortHost(s.url)} · {s.source_kind}
                    {s.created_at ? <> · added {formatDateTime(s.created_at)}</> : null}
                  </p>
                  <a
                    className="mt-1.5 inline-flex items-center gap-1 text-xs font-medium text-brand-700 hover:underline"
                    href={s.url}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <ExternalLink className="h-3 w-3" aria-hidden /> Open link
                  </a>
                  {s.notes ? <p className="mt-2 text-xs text-slate-600">{s.notes}</p> : null}
                  {s.status === "rejected" && s.rejection_reason ? (
                    <p className="mt-1 text-xs text-red-700">{s.rejection_reason}</p>
                  ) : null}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={platformTone(s.platform)}>{s.platform}</Badge>
                  {s.status === "approved" ? (
                    <Badge tone="green">
                      <span className="inline-flex items-center gap-1">
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden /> Approved
                      </span>
                    </Badge>
                  ) : s.status === "rejected" ? (
                    <Badge tone="red">Rejected</Badge>
                  ) : (
                    <Badge tone="amber">Pending approval</Badge>
                  )}
                  {s.status !== "approved" ? (
                    <Button size="sm" loading={approve.isPending} onClick={() => approve.mutate(s.id)}>
                      Approve
                    </Button>
                  ) : null}
                  {s.status === "pending" ? (
                    <Button size="sm" variant="secondary" loading={reject.isPending} onClick={() => reject.mutate(s.id)}>
                      Reject
                    </Button>
                  ) : null}
                  <Button
                    size="sm"
                    variant="secondary"
                    loading={remove.isPending}
                    onClick={() => remove.mutate(s.id)}
                    title="Remove source"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        ) : null}
        {total > PAGE_SIZE ? (
          <div className="mt-4 border-t border-slate-100 pt-4">
            <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} />
          </div>
        ) : null}
      </Card>

      <Modal
        open={addOpen}
        onClose={() => { if (!create.isPending) setAddOpen(false); }}
        title="Add social media source"
        footer={(
          <>
            <Button variant="secondary" disabled={create.isPending} onClick={() => setAddOpen(false)}>Cancel</Button>
            <Button loading={create.isPending} disabled={!canAdd} onClick={() => create.mutate()}>
              Add for review
            </Button>
          </>
        )}
      >
        <div className="space-y-3">
          <p className="text-sm text-slate-600">
            Paste a public Facebook group/page, Instagram page, Telegram channel, or LinkedIn group link. It lands in Pending until you approve it.
          </p>
          <TextInput
            label="Source link"
            value={form.url}
            onChange={(v) => setForm((f) => ({ ...f, url: v }))}
            placeholder="https://www.facebook.com/groups/… or https://t.me/…"
            required
            maxLength={1024}
          />
          <TextInput
            label="Display name (optional)"
            value={form.name}
            onChange={(v) => setForm((f) => ({ ...f, name: v }))}
            placeholder="e.g. Bangalore IT Jobs"
            maxLength={255}
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <Select
              label="Platform (optional)"
              value={form.platform}
              onChange={(v) => setForm((f) => ({ ...f, platform: v as "" | SocialMediaPlatform }))}
              options={[
                { value: "", label: "Detect from URL" },
                ...PLATFORMS.map((p) => ({ value: p.value, label: p.label })),
              ]}
            />
            <Select
              label="Type (optional)"
              value={form.source_kind}
              onChange={(v) => setForm((f) => ({ ...f, source_kind: v as "" | SocialMediaSourceKind }))}
              options={[
                { value: "", label: "Detect from URL" },
                ...KINDS.map((k) => ({ value: k.value, label: k.label })),
              ]}
            />
          </div>
          <TextInput
            label="Notes (optional)"
            value={form.notes}
            onChange={(v) => setForm((f) => ({ ...f, notes: v }))}
            placeholder="Why this source is useful"
            maxLength={500}
          />
          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              className="mt-1"
              checked={form.attest}
              onChange={(e) => setForm((f) => ({ ...f, attest: e.target.checked }))}
            />
            <span>I confirm this is a public group/channel link and we are allowed to use it as a job source.</span>
          </label>
        </div>
      </Modal>
    </>
  );
}
