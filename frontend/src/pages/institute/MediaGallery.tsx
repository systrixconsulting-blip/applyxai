import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ExternalLink,
  Eye,
  Image as ImageIcon,
  LayoutGrid,
  List,
  Search,
  Trash2,
  Upload,
  Video,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Toggle } from "../../components/form";
import { ConfirmDialog } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import { useCampusPagedList, type CampusListQuery } from "./CampusDataTable";
import { FilterChips } from "./campusUi";

type MediaRow = {
  id: string;
  kind: string;
  url: string;
  title: string;
  alt: string;
  is_public: boolean;
};

const PAGE_SIZE = 20;

const KIND_FILTERS = [
  { value: "all", label: "All" },
  { value: "image", label: "Images" },
  { value: "video", label: "Videos" },
];

function mediaSrc(url: string) {
  if (!url) return "";
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("blob:") || url.startsWith("data:")) {
    return url;
  }
  return url.startsWith("/") ? url : `/${url}`;
}

function MediaPreview({
  item,
  className,
}: {
  item: MediaRow;
  className?: string;
}) {
  const src = mediaSrc(item.url);
  const isVideo = String(item.kind || "") === "video";
  return (
    <div className={cx("overflow-hidden bg-slate-100 ring-1 ring-slate-200/80", className)}>
      {isVideo ? (
        <video
          src={src}
          className="h-full w-full object-cover"
          muted
          preload="metadata"
          aria-label={item.alt || item.title || "Video"}
        />
      ) : src ? (
        <img
          src={src}
          alt={item.alt || item.title || ""}
          className="h-full w-full object-cover"
          loading="lazy"
        />
      ) : (
        <div className="flex h-full w-full items-center justify-center text-slate-400">
          <ImageIcon className="h-6 w-6" aria-hidden />
        </div>
      )}
    </div>
  );
}

export function InstituteMediaGalleryPage() {
  const toast = useToast();
  const client = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const [uploadKind, setUploadKind] = useState<"image" | "video">("image");
  const [kindFilter, setKindFilter] = useState("all");
  const [viewMode, setViewMode] = useState<"list" | "grid">("list");
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [drafts, setDrafts] = useState<Record<string, { title: string; alt: string }>>({});

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, kindFilter]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: PAGE_SIZE };
    if (search) out.q = search;
    if (kindFilter !== "all") out.status = kindFilter;
    return out;
  }, [search, kindFilter, page]);

  const list = useCampusPagedList("media-library", (query) => institute.campus.mediaLibrary(query), listQuery);
  const items = (list.data?.items || []) as MediaRow[];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((item) => item.id).filter(Boolean);
  const allOnPage = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const imageCount = items.filter((row) => String(row.kind || "") === "image").length;
  const videoCount = items.filter((row) => String(row.kind || "") === "video").length;
  const publicCount = items.filter((row) => row.is_public !== false).length;

  useEffect(() => {
    setDrafts((prev) => {
      const next = { ...prev };
      for (const item of items) {
        if (!next[item.id]) {
          next[item.id] = { title: item.title || "", alt: item.alt || "" };
        }
      }
      return next;
    });
  }, [items]);

  const toggle = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const togglePage = () => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (allOnPage) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  };

  const upload = useMutation({
    mutationFn: (file: File) => institute.campus.uploadMediaLibrary(file, uploadKind),
    onSuccess: () => {
      toast.success("Uploaded.");
      void client.invalidateQueries({ queryKey: ["institute", "campus", "media-library"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const patch = useMutation({
    mutationFn: ({ id, body }: { id: string; body: Record<string, unknown> }) =>
      institute.campus.updateMediaLibrary(id, body),
    onSuccess: () => void client.invalidateQueries({ queryKey: ["institute", "campus", "media-library"] }),
    onError: (e) => toast.error(errorMessage(e)),
  });

  const remove = useMutation({
    mutationFn: (id: string) => institute.campus.deleteMediaLibrary(id),
    onSuccess: () => {
      toast.success("Deleted.");
      setDeleteId(null);
      void client.invalidateQueries({ queryKey: ["institute", "campus", "media-library"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkDelete = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteMediaLibrary(ids),
    onSuccess: (res) => {
      toast.success(`Deleted ${res.deleted} item(s).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void client.invalidateQueries({ queryKey: ["institute", "campus", "media-library"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  function pickUpload(nextKind: "image" | "video") {
    setUploadKind(nextKind);
    window.setTimeout(() => inputRef.current?.click(), 0);
  }

  function commitField(item: MediaRow, field: "title" | "alt") {
    const draft = drafts[item.id];
    if (!draft) return;
    const nextValue = draft[field];
    const current = field === "title" ? item.title || "" : item.alt || "";
    if (nextValue === current) return;
    patch.mutate({ id: item.id, body: { [field]: nextValue } });
  }

  return (
    <>
      <PageHeader
        title="Media & Gallery"
        description="Upload campus photos and videos. Pick items for the public home Gallery section under CMS."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="secondary" loading={upload.isPending && uploadKind === "image"} onClick={() => pickUpload("image")}>
              <Upload className="h-4 w-4" aria-hidden /> Upload image
            </Button>
            <Button type="button" variant="secondary" loading={upload.isPending && uploadKind === "video"} onClick={() => pickUpload("video")}>
              <Upload className="h-4 w-4" aria-hidden /> Upload video
            </Button>
          </div>
        }
      />
      <input
        ref={inputRef}
        type="file"
        accept={uploadKind === "video" ? "video/mp4,video/webm" : "image/png,image/jpeg,image/webp,image/gif"}
        className="sr-only"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) upload.mutate(file);
          e.target.value = "";
        }}
      />

      {list.isLoading && !list.data ? (
        <Spinner />
      ) : list.error ? (
        <Alert kind="error">{errorMessage(list.error)}</Alert>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <ImageIcon className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All media</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Eye className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">On this page</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">
                {imageCount.toLocaleString()}
                <span className="mx-1 text-slate-300">/</span>
                {videoCount.toLocaleString()}
              </p>
              <p className="mt-1 text-sm text-slate-500">Images / videos</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Video className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Public here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{publicCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Visible to gallery pickers</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Media library</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                  <label className="relative block w-full sm:min-w-[16rem] lg:min-w-[20rem]">
                    <span className="sr-only">Search media</span>
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                    <input
                      value={qRaw}
                      onChange={(e) => setQRaw(e.target.value)}
                      placeholder="Search title or alt text…"
                      className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                    />
                  </label>
                  <div className="inline-flex rounded-xl bg-slate-100 p-1 ring-1 ring-slate-200/80" role="group" aria-label="View mode">
                    <button
                      type="button"
                      onClick={() => setViewMode("list")}
                      className={cx(
                        "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition",
                        viewMode === "list" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800",
                      )}
                      aria-pressed={viewMode === "list"}
                    >
                      <List className="h-3.5 w-3.5" aria-hidden />
                      List
                    </button>
                    <button
                      type="button"
                      onClick={() => setViewMode("grid")}
                      className={cx(
                        "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition",
                        viewMode === "grid" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800",
                      )}
                      aria-pressed={viewMode === "grid"}
                    >
                      <LayoutGrid className="h-3.5 w-3.5" aria-hidden />
                      Grid
                    </button>
                  </div>
                </div>
              </div>
              <div className="mt-3">
                <FilterChips options={KIND_FILTERS} value={kindFilter} onChange={setKindFilter} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkDelete.isPending} onClick={() => setConfirmBulk(true)}>
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<ImageIcon className="h-8 w-8" aria-hidden />} title="No media yet">
                    <p className="mb-4">Upload images for the public gallery and CMS home Gallery section.</p>
                    <Button type="button" onClick={() => pickUpload("image")}>
                      <Upload className="h-4 w-4" aria-hidden /> Upload image
                    </Button>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No media matches your filters" />
                </div>
              ) : viewMode === "list" ? (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[64rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allOnPage}
                              onChange={togglePage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Preview</th>
                          <th className="px-3 py-3">Title</th>
                          <th className="px-3 py-3">Alt text</th>
                          <th className="px-3 py-3">Kind</th>
                          <th className="px-3 py-3">Public</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((item) => {
                          const isSelected = selected.has(item.id);
                          const src = mediaSrc(item.url);
                          const isVideo = String(item.kind || "") === "video";
                          const draft = drafts[item.id] || { title: item.title || "", alt: item.alt || "" };
                          return (
                            <tr key={item.id} className={cx("align-middle hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(item.id)}
                                  aria-label={`Select ${item.title || "media"}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <MediaPreview item={item} className="h-16 w-24 rounded-lg" />
                              </td>
                              <td className="px-3 py-3">
                                <input
                                  value={draft.title}
                                  onChange={(e) =>
                                    setDrafts((prev) => ({
                                      ...prev,
                                      [item.id]: { ...draft, title: e.target.value },
                                    }))
                                  }
                                  onBlur={() => commitField(item, "title")}
                                  className="w-full min-w-[12rem] rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none ring-brand-500/30 focus:border-brand-300 focus:ring-2"
                                  aria-label="Title"
                                />
                              </td>
                              <td className="px-3 py-3">
                                <input
                                  value={draft.alt}
                                  onChange={(e) =>
                                    setDrafts((prev) => ({
                                      ...prev,
                                      [item.id]: { ...draft, alt: e.target.value },
                                    }))
                                  }
                                  onBlur={() => commitField(item, "alt")}
                                  className="w-full min-w-[14rem] rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 outline-none ring-brand-500/30 focus:border-brand-300 focus:ring-2"
                                  aria-label="Alt text"
                                />
                              </td>
                              <td className="px-3 py-3">
                                <Badge tone={isVideo ? "amber" : "brand"}>
                                  {isVideo ? "Video" : "Image"}
                                </Badge>
                              </td>
                              <td className="px-3 py-3">
                                <Toggle
                                  label="Public"
                                  checked={item.is_public !== false}
                                  onChange={(is_public) => patch.mutate({ id: item.id, body: { is_public } })}
                                />
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  {src ? (
                                    <a
                                      href={src}
                                      target="_blank"
                                      rel="noreferrer"
                                      className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-white px-2.5 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                                    >
                                      <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                                      Open
                                    </a>
                                  ) : null}
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    loading={remove.isPending && deleteId === item.id}
                                    onClick={() => setDeleteId(item.id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    Delete
                                  </Button>
                                </div>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
                    <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              ) : (
                <>
                  <div className="grid gap-4 p-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 sm:p-5">
                    {items.map((item) => {
                      const isSelected = selected.has(item.id);
                      const src = mediaSrc(item.url);
                      const isVideo = String(item.kind || "") === "video";
                      const draft = drafts[item.id] || { title: item.title || "", alt: item.alt || "" };
                      return (
                        <article
                          key={item.id}
                          className={cx(
                            "overflow-hidden rounded-2xl bg-white ring-1 ring-slate-200/80 transition",
                            isSelected && "ring-2 ring-brand-400",
                          )}
                        >
                          <div className="relative">
                            <MediaPreview item={item} className="aspect-[4/3] w-full" />
                            <label className="absolute left-3 top-3 inline-flex items-center gap-2 rounded-lg bg-white/95 px-2 py-1 text-xs font-medium text-slate-700 shadow-sm ring-1 ring-slate-200/80">
                              <input
                                type="checkbox"
                                className="h-3.5 w-3.5 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                checked={isSelected}
                                onChange={() => toggle(item.id)}
                                aria-label={`Select ${item.title || "media"}`}
                              />
                              Select
                            </label>
                            <span className="absolute right-3 top-3">
                              <Badge tone={isVideo ? "amber" : "brand"}>{isVideo ? "Video" : "Image"}</Badge>
                            </span>
                          </div>
                          <div className="space-y-3 p-3.5">
                            <input
                              value={draft.title}
                              onChange={(e) =>
                                setDrafts((prev) => ({
                                  ...prev,
                                  [item.id]: { ...draft, title: e.target.value },
                                }))
                              }
                              onBlur={() => commitField(item, "title")}
                              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-900 outline-none ring-brand-500/30 focus:border-brand-300 focus:ring-2"
                              aria-label="Title"
                            />
                            <input
                              value={draft.alt}
                              onChange={(e) =>
                                setDrafts((prev) => ({
                                  ...prev,
                                  [item.id]: { ...draft, alt: e.target.value },
                                }))
                              }
                              onBlur={() => commitField(item, "alt")}
                              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 outline-none ring-brand-500/30 focus:border-brand-300 focus:ring-2"
                              aria-label="Alt text"
                            />
                            <div className="flex items-center justify-between gap-2">
                              <Toggle
                                label="Public"
                                checked={item.is_public !== false}
                                onChange={(is_public) => patch.mutate({ id: item.id, body: { is_public } })}
                              />
                              <div className="flex items-center gap-1.5">
                                {src ? (
                                  <a
                                    href={src}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
                                    aria-label="Open media"
                                  >
                                    <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                                  </a>
                                ) : null}
                                <button
                                  type="button"
                                  className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-red-50 text-red-700 ring-1 ring-red-200 hover:bg-red-100"
                                  onClick={() => setDeleteId(item.id)}
                                  aria-label="Delete media"
                                >
                                  <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                </button>
                              </div>
                            </div>
                          </div>
                        </article>
                      );
                    })}
                  </div>
                  <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
                    <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete media?"
        message="This permanently removes the file from the media library."
        confirmLabel="Delete"
        danger
        loading={remove.isPending}
        onConfirm={() => deleteId && remove.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete selected media?"
        message={`Remove ${selected.size} item(s) from the library?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkDelete.isPending}
        onConfirm={() => bulkDelete.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}
