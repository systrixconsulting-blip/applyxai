import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pagination } from "../../components/Pagination";
import { useDebounced } from "../../lib/useDebounced";
import {
  ArrowRight,
  BookOpen,
  CalendarDays,
  ClipboardCheck,
  CreditCard,
  ExternalLink,
  Download,
  Eye,
  FileText,
  GraduationCap,
  Image as ImageIcon,
  Layers3,
  MapPin,
  Megaphone,
  Pencil,
  Plus,
  Search,
  Share2,
  Trash2,
  Users,
  UserRound,
  Video,
} from "lucide-react";
import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Select, TextInput, TextArea, Toggle } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, ButtonLink, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDate, formatDateTime, formatMoney } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import { AssessmentWizard } from "./AssessmentWizard";
import {
  CampusDataTable,
  useCampusPagedList,
  type CampusBulkAction,
  type CampusFilterOption,
  type CampusListQuery,
} from "./CampusDataTable";
import { FilterChips, prettyStatus } from "./campusUi";
import { CourseWizard } from "./CourseWizard";
import { EventWizard } from "./EventWizard";
import { LiveClassWizard } from "./LiveClassWizard";
import { TrainerWizard } from "./TrainerWizard";

type CourseAttachment = { id: string; kind: "image" | "video" | "pdf"; url: string; name: string };

function newAttachmentId() {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `att-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function CourseAttachmentsEditor({
  items,
  onChange,
}: {
  items: CourseAttachment[];
  onChange: (next: CourseAttachment[]) => void;
}) {
  const toast = useToast();
  const imageRef = useRef<HTMLInputElement>(null);
  const videoRef = useRef<HTMLInputElement>(null);
  const pdfRef = useRef<HTMLInputElement>(null);
  const [urlKind, setUrlKind] = useState<"image" | "video" | "pdf">("image");
  const [urlValue, setUrlValue] = useState("");
  const [urlName, setUrlName] = useState("");

  const upload = useMutation({
    mutationFn: async ({ file, kind }: { file: File; kind: "image" | "video" | "pdf" }) => {
      const res = await institute.campus.uploadCourseMedia(file, kind);
      return { ...res, kind, name: file.name };
    },
    onSuccess: (res) => {
      onChange([
        ...items,
        { id: newAttachmentId(), kind: res.kind as CourseAttachment["kind"], url: res.url, name: res.name || "" },
      ]);
      toast.success("Attachment added.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const addUrl = () => {
    const url = urlValue.trim();
    if (!url) {
      toast.error("Paste a URL first.");
      return;
    }
    onChange([
      ...items,
      { id: newAttachmentId(), kind: urlKind, url, name: urlName.trim() || urlKind },
    ]);
    setUrlValue("");
    setUrlName("");
    toast.success("Attachment added.");
  };

  const removeAt = (id: string) => onChange(items.filter((a) => a.id !== id));
  const move = (id: string, dir: -1 | 1) => {
    const idx = items.findIndex((a) => a.id === id);
    if (idx < 0) return;
    const next = [...items];
    const j = idx + dir;
    if (j < 0 || j >= next.length) return;
    [next[idx], next[j]] = [next[j], next[idx]];
    onChange(next);
  };

  return (
    <div className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80 md:col-span-2">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-sm font-medium text-slate-800">Attachments</p>
          <p className="text-xs text-slate-500">Add multiple images, videos, and PDFs. First image becomes the cover.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <input
            ref={imageRef}
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif"
            multiple
            className="hidden"
            onChange={(e) => {
              const files = Array.from(e.target.files || []);
              files.forEach((file) => upload.mutate({ file, kind: "image" }));
              e.target.value = "";
            }}
          />
          <input
            ref={videoRef}
            type="file"
            accept="video/mp4,video/webm"
            multiple
            className="hidden"
            onChange={(e) => {
              const files = Array.from(e.target.files || []);
              files.forEach((file) => upload.mutate({ file, kind: "video" }));
              e.target.value = "";
            }}
          />
          <input
            ref={pdfRef}
            type="file"
            accept="application/pdf"
            multiple
            className="hidden"
            onChange={(e) => {
              const files = Array.from(e.target.files || []);
              files.forEach((file) => upload.mutate({ file, kind: "pdf" }));
              e.target.value = "";
            }}
          />
          <Button type="button" size="sm" variant="secondary" loading={upload.isPending} onClick={() => imageRef.current?.click()}>
            Add images
          </Button>
          <Button type="button" size="sm" variant="secondary" loading={upload.isPending} onClick={() => videoRef.current?.click()}>
            Add videos
          </Button>
          <Button type="button" size="sm" variant="secondary" loading={upload.isPending} onClick={() => pdfRef.current?.click()}>
            Add PDFs
          </Button>
        </div>
      </div>

      <div className="mb-4 grid gap-2 md:grid-cols-[8rem_1fr_1fr_auto]">
        <select
          className="rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm"
          value={urlKind}
          onChange={(e) => setUrlKind(e.target.value as CourseAttachment["kind"])}
        >
          <option value="image">Image URL</option>
          <option value="video">Video URL</option>
          <option value="pdf">PDF URL</option>
        </select>
        <TextInput label="URL" value={urlValue} onChange={setUrlValue} placeholder="https://…" />
        <TextInput label="Label (optional)" value={urlName} onChange={setUrlName} />
        <div className="flex items-end">
          <Button type="button" size="sm" variant="secondary" onClick={addUrl}>
            Add URL
          </Button>
        </div>
      </div>

      {!items.length ? (
        <p className="text-sm text-slate-500">No attachments yet.</p>
      ) : (
        <ul className="space-y-3">
          {items.map((att, index) => (
            <li key={att.id} className="rounded-lg bg-white p-3 ring-1 ring-slate-200/80">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-sm font-medium text-slate-900">
                    {att.name || att.kind}
                    <span className="ml-2 text-xs font-normal uppercase text-slate-500">{att.kind}</span>
                    {att.kind === "image" && index === items.findIndex((a) => a.kind === "image") ? (
                      <span className="ml-2 text-xs font-medium text-emerald-700">Cover</span>
                    ) : null}
                  </p>
                  <p className="truncate text-xs text-slate-500">{att.url}</p>
                </div>
                <div className="flex flex-wrap gap-1">
                  <Button type="button" size="sm" variant="secondary" onClick={() => move(att.id, -1)} disabled={index === 0}>
                    Up
                  </Button>
                  <Button type="button" size="sm" variant="secondary" onClick={() => move(att.id, 1)} disabled={index === items.length - 1}>
                    Down
                  </Button>
                  <Button type="button" size="sm" variant="secondary" onClick={() => removeAt(att.id)}>
                    Remove
                  </Button>
                </div>
              </div>
              {att.kind === "image" ? (
                <img src={att.url} alt="" className="mt-2 max-h-32 rounded-md object-cover ring-1 ring-slate-100" onError={(e) => ((e.target as HTMLImageElement).style.display = "none")} />
              ) : null}
              {att.kind === "video" ? (
                att.url.includes("youtube") || att.url.includes("youtu.be") || att.url.includes("vimeo") ? (
                  <p className="mt-2 text-xs text-slate-500">External video link</p>
                ) : (
                  <video src={att.url} controls className="mt-2 max-h-40 w-full rounded-md bg-black" />
                )
              ) : null}
              {att.kind === "pdf" ? (
                <a className="mt-2 inline-block text-sm text-sky-700 hover:underline" href={att.url} target="_blank" rel="noreferrer">
                  Open PDF
                </a>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function CampusListPage({
  title,
  description,
  createTo,
  createLabel,
  queryKey,
  load,
  renderItem,
  emptyTitle,
  footer,
  filters,
  searchPlaceholder,
  bulkDelete,
  bulkLabel = "Delete selected",
}: {
  title: string;
  description: string;
  createTo?: string;
  createLabel?: string;
  queryKey: string;
  load: (query: CampusListQuery) => Promise<{ items: Record<string, unknown>[]; total?: number; page?: number; page_size?: number }>;
  renderItem: (row: Record<string, unknown>) => ReactNode;
  emptyTitle?: string;
  footer?: ReactNode;
  filters?: CampusFilterOption[];
  searchPlaceholder?: string;
  bulkDelete?: (ids: string[]) => Promise<unknown>;
  bulkLabel?: string;
}) {
  const bulkActions: CampusBulkAction[] | undefined = bulkDelete
    ? [{
        key: "delete",
        label: bulkLabel,
        danger: true,
        confirmTitle: bulkLabel,
        confirmMessage: "This permanently removes the selected rows.",
        run: bulkDelete,
      }]
    : undefined;
  return (
    <CampusDataTable
      title={title}
      description={description}
      createTo={createTo}
      createLabel={createLabel}
      queryKey={queryKey}
      load={load}
      renderItem={(row) => renderItem(row)}
      emptyTitle={emptyTitle}
      footer={footer}
      filters={filters}
      searchPlaceholder={searchPlaceholder}
      bulkActions={bulkActions}
    />
  );
}

function CreateShell({
  title,
  description,
  backTo,
  children,
  onSave,
  saving,
  saveLabel = "Save",
  disabled,
}: {
  title: string;
  description: string;
  backTo: string;
  children: ReactNode;
  onSave: () => void;
  saving: boolean;
  saveLabel?: string;
  disabled?: boolean;
}) {
  return (
    <>
      <PageHeader
        title={title}
        description={description}
        actions={
          <ButtonLink to={backTo} variant="secondary">
            Cancel
          </ButtonLink>
        }
      />
      <Card>
        {children}
        <div className="mt-6 flex flex-wrap gap-2">
          <Button onClick={onSave} disabled={saving || disabled} loading={saving}>
            {saveLabel}
          </Button>
          <ButtonLink to={backTo} variant="secondary">
            Cancel
          </ButtonLink>
        </div>
      </Card>
    </>
  );
}

/* ---------- Courses ---------- */
function courseCoverUrl(row: Record<string, unknown>): string {
  const cover = String(row.cover_url || "").trim();
  if (cover) return cover;
  const attachments = Array.isArray(row.attachments) ? row.attachments : [];
  for (const item of attachments) {
    if (!item || typeof item !== "object") continue;
    const bag = item as Record<string, unknown>;
    if (String(bag.kind || "") === "image" && String(bag.url || "").trim()) return String(bag.url).trim();
  }
  return "";
}

function courseStatusLabel(row: Record<string, unknown>): string {
  const status = String(row.status || "").trim().toLowerCase();
  if (status) return status;
  return row.is_published ? "active" : "draft";
}

function courseStatusTone(status: string): "green" | "amber" | "slate" | "red" {
  if (status === "active" || status === "published") return "green";
  if (status === "draft" || status === "upcoming") return "amber";
  if (status === "archived" || status === "inactive") return "slate";
  return "slate";
}

const COURSES_PAGE_SIZE = 20;

const COURSE_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "active", label: "Active" },
  { value: "published", label: "Published" },
  { value: "draft", label: "Draft" },
  { value: "archived", label: "Archived" },
];

export function InstituteCoursesPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [confirmBulkDelete, setConfirmBulkDelete] = useState(false);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, category, status]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: COURSES_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    const cat = category.trim();
    if (cat) out.category = cat;
    return out;
  }, [search, category, status, page]);

  const list = useCampusPagedList("courses", (query) => institute.campus.courses(query), listQuery);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);

  const analytics = useQuery({
    queryKey: ["institute", "campus", "analytics"],
    queryFn: () => institute.campus.analytics(),
  });
  const ad = (analytics.data || {}) as Record<string, unknown>;
  const coursesTotal = Number(ad.courses) || total;
  const publishedCount = Number(ad.courses_published) || 0;
  const draftCount = Math.max(0, coursesTotal - publishedCount);

  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const toggleSelect = (id: string) => {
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

  const deleteOne = useMutation({
    mutationFn: (id: string) => institute.campus.deleteCourse(id),
    onSuccess: () => {
      toast.success("Course deleted.");
      setDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "courses"] });
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "analytics"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkDelete = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteCourses(ids),
    onSuccess: () => {
      toast.success("Deleted selected courses.");
      setConfirmBulkDelete(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "courses"] });
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "analytics"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Courses"
        description="Build and publish the learning catalogue students see on your campus site."
        actions={<ButtonLink to="/institute/courses/new">Add course</ButtonLink>}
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
                <BookOpen className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Total courses</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{coursesTotal.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">In learning catalogue</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Eye className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Published</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{publishedCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Visible on public site</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <FileText className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Draft / other</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{draftCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Not published on site</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Course list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <div className="flex w-full flex-col gap-3 sm:flex-row sm:items-center lg:w-auto lg:min-w-[32rem]">
                  <label className="relative block min-w-0 flex-1">
                    <span className="sr-only">Search courses</span>
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                    <input
                      value={qRaw}
                      onChange={(event) => setQRaw(event.target.value)}
                      placeholder="Search title, code, level…"
                      className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                    />
                  </label>
                  <label className="block shrink-0">
                    <span className="sr-only">Filter by category</span>
                    <input
                      value={category}
                      onChange={(event) => setCategory(event.target.value)}
                      placeholder="Category"
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 shadow-sm outline-none ring-brand-500/30 focus:border-brand-300 focus:ring-2 sm:min-w-[9.5rem]"
                    />
                  </label>
                </div>
              </div>
              <div className="mt-3">
                <FilterChips options={COURSE_STATUS_FILTERS} value={status} onChange={setStatus} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button
                  size="sm"
                  variant="danger"
                  loading={bulkDelete.isPending}
                  onClick={() => setConfirmBulkDelete(true)}
                >
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>
                  Clear
                </Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<BookOpen className="h-8 w-8" aria-hidden />} title="No courses yet">
                    <ButtonLink to="/institute/courses/new" className="mt-3">
                      Add course
                    </ButtonLink>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No courses match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[64rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allOnPageSelected}
                              onChange={toggleAllOnPage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Course</th>
                          <th className="px-3 py-3">Code</th>
                          <th className="px-3 py-3">Category</th>
                          <th className="px-3 py-3">Level</th>
                          <th className="px-3 py-3">Fee</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-3 py-3">Site</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const title = String(row.title || "Untitled course").trim() || "Untitled course";
                          const code = String(row.course_code || "").trim();
                          const summary = String(row.summary || "").trim();
                          const rowCategory = String(row.category || "").trim();
                          const level = String(row.level || "").trim();
                          const duration = String(row.duration_label || "").trim();
                          const feeCents = Number(row.fee_cents || 0);
                          const currency = String(row.currency || "INR");
                          const cover = courseCoverUrl(row);
                          const rowStatus = courseStatusLabel(row);
                          const feeLabel =
                            Number.isFinite(feeCents) && feeCents > 0 ? formatMoney(feeCents, currency) : "On request";
                          const isSelected = selected.has(id);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggleSelect(id)}
                                  aria-label={`Select ${title}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <div className="flex min-w-0 items-start gap-3">
                                  <div className="h-12 w-16 shrink-0 overflow-hidden rounded-lg bg-gradient-to-br from-brand-50 via-slate-50 to-slate-100 ring-1 ring-slate-200/80">
                                    {cover ? (
                                      <img src={cover} alt="" className="h-full w-full object-cover" loading="lazy" />
                                    ) : (
                                      <div className="flex h-full w-full items-center justify-center text-brand-700/70">
                                        <Layers3 className="h-5 w-5" aria-hidden />
                                      </div>
                                    )}
                                  </div>
                                  <div className="min-w-0">
                                    <Link
                                      to={`/institute/courses/${id}/edit`}
                                      className="font-medium text-slate-900 hover:text-brand-700"
                                    >
                                      {title}
                                    </Link>
                                    {summary ? (
                                      <p className="mt-0.5 line-clamp-1 text-xs text-slate-500">{summary}</p>
                                    ) : duration ? (
                                      <p className="mt-0.5 text-xs text-slate-500">{duration}</p>
                                    ) : null}
                                  </div>
                                </div>
                              </td>
                              <td className="px-3 py-3">
                                {code ? (
                                  <span className="font-mono text-xs text-slate-700">{code}</span>
                                ) : (
                                  <span className="text-slate-400">—</span>
                                )}
                              </td>
                              <td className="px-3 py-3 text-slate-700">{rowCategory || "—"}</td>
                              <td className="px-3 py-3 text-slate-700">{level || "—"}</td>
                              <td className="px-3 py-3 whitespace-nowrap tabular-nums text-slate-700">{feeLabel}</td>
                              <td className="px-3 py-3">
                                <Badge tone={courseStatusTone(rowStatus)}>{prettyStatus(rowStatus)}</Badge>
                              </td>
                              <td className="px-3 py-3">
                                {row.is_published ? (
                                  <Badge tone="green">On site</Badge>
                                ) : (
                                  <Badge tone="amber">Hidden</Badge>
                                )}
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  <ButtonLink
                                    to={`/institute/courses/${id}/edit`}
                                    size="sm"
                                    variant="secondary"
                                  >
                                    <Eye className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">View</span>
                                  </ButtonLink>
                                  <ButtonLink
                                    to={`/institute/courses/${id}/edit`}
                                    size="sm"
                                    variant="ghost"
                                  >
                                    <Pencil className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Edit</span>
                                  </ButtonLink>
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    title={`Delete ${title}`}
                                    loading={deleteOne.isPending && deleteId === id}
                                    onClick={() => setDeleteId(id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Delete</span>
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
                    <Pagination page={page} pageSize={COURSES_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}
      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete course?"
        message="This permanently removes the course from your catalogue."
        confirmLabel="Delete"
        danger
        loading={deleteOne.isPending}
        onConfirm={() => deleteId && deleteOne.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulkDelete}
        title="Delete selected courses?"
        message={`Permanently delete ${selected.size} selected course(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkDelete.isPending}
        onConfirm={() => bulkDelete.mutate([...selected])}
        onClose={() => setConfirmBulkDelete(false)}
      />
    </>
  );
}

export { CourseWizard as InstituteCourseCreatePage } from "./CourseWizard";

export function InstituteCourseEditPage() {
  const { id } = useParams();
  if (!id) return <Alert kind="error">Missing course id.</Alert>;
  return <CourseWizard editId={id} />;
}

/* ---------- Trainers ---------- */
function trainerAdminSkills(row: Record<string, unknown>): string[] {
  const details = (row.details as { skills?: unknown } | undefined) || {};
  const skills = details.skills;
  if (Array.isArray(skills)) {
    return skills.map((item) => String(item || "").trim()).filter(Boolean).slice(0, 3);
  }
  if (skills && typeof skills === "object") {
    const bag = skills as Record<string, unknown>;
    const primary = Array.isArray(bag.primary)
      ? bag.primary.map((item) => String(item || "").trim()).filter(Boolean)
      : [];
    if (primary.length) return primary.slice(0, 3);
    const programming = Array.isArray(bag.programming)
      ? bag.programming.map((item) => String(item || "").trim()).filter(Boolean)
      : [];
    return programming.slice(0, 3);
  }
  return [];
}

function trainerAdminYears(row: Record<string, unknown>): number | null {
  const details = (row.details as { experience_years?: unknown; professional?: Record<string, unknown> } | undefined) || {};
  const years = Number(details.experience_years ?? details.professional?.industry_years);
  return Number.isFinite(years) && years > 0 ? years : null;
}

function trainerAdminSpecialty(row: Record<string, unknown>): string {
  const details = (row.details as { professional?: Record<string, unknown> } | undefined) || {};
  const fromDetails = String(details.professional?.primary_specialization || "").trim();
  if (fromDetails) return fromDetails;
  const title = String(row.title || "").trim();
  if (!title) return "";
  return title.replace(/\s+(Mentor|Coach|Lead)$/i, "").replace(/^Lead\s+/i, "").trim();
}

function trainerAdminInitials(name: string): string {
  const parts = name.split(/\s+/).filter(Boolean);
  if (!parts.length) return "T";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0] || ""}${parts[parts.length - 1][0] || ""}`.toUpperCase();
}

function trainerStatusTone(status: string): "green" | "amber" | "slate" | "red" {
  if (status === "active") return "green";
  if (status === "draft" || status === "pending") return "amber";
  if (status === "inactive" || status === "archived") return "slate";
  return "slate";
}

const TRAINER_ADMIN_TONES = [
  "from-rose-100 via-rose-50 to-orange-50",
  "from-violet-100 via-fuchsia-50 to-slate-50",
  "from-emerald-100 via-teal-50 to-cyan-50",
  "from-sky-100 via-blue-50 to-indigo-50",
  "from-amber-100 via-orange-50 to-rose-50",
] as const;

const TRAINERS_PAGE_SIZE = 12;

export function InstituteTrainersPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [specialty, setSpecialty] = useState("");
  const [status, setStatus] = useState("all");
  const [visibility, setVisibility] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [confirmBulkDelete, setConfirmBulkDelete] = useState(false);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, specialty, status, visibility]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: TRAINERS_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    const spec = specialty.trim();
    if (spec) out.specialty = spec;
    if (visibility === "public") out.visibility = "public";
    if (visibility === "hidden") out.visibility = "hidden";
    return out;
  }, [search, specialty, status, visibility, page]);

  const list = useCampusPagedList("trainers", (query) => institute.campus.trainers(query), listQuery);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);

  const analytics = useQuery({
    queryKey: ["institute", "campus", "analytics"],
    queryFn: () => institute.campus.analytics(),
  });
  const ad = (analytics.data || {}) as Record<string, unknown>;
  const trainersTotal = Number(ad.trainers) || total;
  const publicCount = Number(ad.trainers_public) || 0;
  const activeCount = trainersTotal;

  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const toggleSelect = (id: string) => {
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

  const deleteOne = useMutation({
    mutationFn: (id: string) => institute.campus.deleteTrainer(id),
    onSuccess: () => {
      toast.success("Trainer deleted.");
      setDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "trainers"] });
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "analytics"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkDelete = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteTrainers(ids),
    onSuccess: () => {
      toast.success("Deleted selected trainers.");
      setConfirmBulkDelete(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "trainers"] });
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "analytics"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Trainers"
        description="Manage faculty profiles for courses, live classes, and the public trainers page."
        actions={<ButtonLink to="/institute/trainers/new">Add trainer</ButtonLink>}
      />

      {list.isLoading && !list.data ? (
        <Spinner />
      ) : list.error ? (
        <Alert kind="error">{errorMessage(list.error)}</Alert>
      ) : (
        <div className="space-y-6">
          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-brand-50/90 via-white to-white px-5 py-5 sm:px-6">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-700">Faculty</p>
                  <h2 className="mt-1 text-lg font-semibold tracking-tight text-slate-900">Trainer roster</h2>
                  <p className="mt-1 text-sm text-slate-500">
                    {trainersTotal.toLocaleString()} mentors · {publicCount.toLocaleString()} public
                  </p>
                </div>
                <ButtonLink to="/institute/trainers/new" size="sm">
                  Add trainer
                </ButtonLink>
              </div>
            </div>
            <div className="grid gap-px bg-slate-100 sm:grid-cols-2 xl:grid-cols-3">
              {[
                {
                  label: "Total trainers",
                  value: trainersTotal.toLocaleString(),
                  hint: "In campus roster",
                  icon: <GraduationCap className="h-4 w-4" aria-hidden />,
                },
                {
                  label: "Active",
                  value: activeCount.toLocaleString(),
                  hint: "On roster",
                  icon: <Users className="h-4 w-4" aria-hidden />,
                },
                {
                  label: "Public on site",
                  value: publicCount.toLocaleString(),
                  hint: "Shown on /trainers",
                  icon: <Eye className="h-4 w-4" aria-hidden />,
                },
              ].map((item) => (
                <div key={item.label} className="bg-white px-5 py-5">
                  <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                    {item.icon}
                  </span>
                  <p className="mt-4 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">{item.label}</p>
                  <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{item.value}</p>
                  <p className="mt-1 text-sm text-slate-500">{item.hint}</p>
                </div>
              ))}
            </div>
          </section>

          <section className="ax-inst-panel p-4 sm:p-5">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">All trainers</h2>
                <p className="mt-0.5 text-sm text-slate-500">
                  Showing {items.length.toLocaleString()} of {total.toLocaleString()}
                </p>
              </div>
              <div className="flex w-full flex-col gap-3 sm:flex-row sm:items-center lg:w-auto lg:min-w-[38rem]">
                <label className="relative block min-w-0 flex-1">
                  <span className="sr-only">Search trainers</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(event) => setQRaw(event.target.value)}
                    placeholder="Search name, title, skills…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
                <label className="block shrink-0">
                  <span className="sr-only">Filter by specialty</span>
                  <input
                    value={specialty}
                    onChange={(event) => setSpecialty(event.target.value)}
                    placeholder="Specialty"
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 shadow-sm outline-none ring-brand-500/30 focus:border-brand-300 focus:ring-2 sm:min-w-[9.5rem]"
                  />
                </label>
                <label className="block shrink-0">
                  <span className="sr-only">Filter by status</span>
                  <select
                    value={status}
                    onChange={(event) => setStatus(event.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 shadow-sm outline-none ring-brand-500/30 focus:border-brand-300 focus:ring-2 sm:min-w-[8rem]"
                  >
                    <option value="all">All status</option>
                    <option value="active">Active</option>
                    <option value="draft">Draft</option>
                    <option value="inactive">Inactive</option>
                    <option value="archived">Archived</option>
                  </select>
                </label>
                <label className="block shrink-0">
                  <span className="sr-only">Filter by visibility</span>
                  <select
                    value={visibility}
                    onChange={(event) => setVisibility(event.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 shadow-sm outline-none ring-brand-500/30 focus:border-brand-300 focus:ring-2 sm:min-w-[8.5rem]"
                  >
                    <option value="all">All visibility</option>
                    <option value="public">Public</option>
                    <option value="hidden">Hidden</option>
                  </select>
                </label>
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="mt-4 flex flex-wrap items-center gap-2 rounded-xl border border-brand-200 bg-brand-50/40 px-3 py-2.5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button
                  size="sm"
                  variant="danger"
                  loading={bulkDelete.isPending}
                  onClick={() => setConfirmBulkDelete(true)}
                >
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>
                  Clear
                </Button>
              </div>
            ) : null}

            {items.length ? (
              <label className="mt-4 flex items-center gap-2 text-sm text-slate-600">
                <input
                  type="checkbox"
                  className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                  checked={allOnPageSelected}
                  onChange={toggleAllOnPage}
                />
                Select page
              </label>
            ) : null}

            {!total && !list.isFetching ? (
              <div className="mt-6">
                <EmptyState title="No trainers yet">
                  <ButtonLink to="/institute/trainers/new" className="mt-3">
                    Add trainer
                  </ButtonLink>
                </EmptyState>
              </div>
            ) : !items.length ? (
              <div className="mt-6">
                <EmptyState title="No trainers match your filters" />
              </div>
            ) : (
              <ul className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {items.map((row, index) => {
                  const id = String(row.id || "");
                  const name = String(row.name || "Trainer").trim() || "Trainer";
                  const title = String(row.title || "").trim();
                  const bio = String(row.bio || "").trim();
                  const code = String(row.trainer_code || "").trim();
                  const photo = String(row.photo_url || "").trim();
                  const email = String(row.email || "").trim();
                  const rowStatus = String(row.status || "active").trim().toLowerCase() || "active";
                  const isPublic = row.is_public !== false;
                  const skills = trainerAdminSkills(row);
                  const years = trainerAdminYears(row);
                  const specialtyLabel = trainerAdminSpecialty(row);
                  const tone = TRAINER_ADMIN_TONES[index % TRAINER_ADMIN_TONES.length];
                  const isSelected = selected.has(id);
                  return (
                    <li key={id}>
                      <article
                        className={cx(
                          "group relative flex h-full flex-col overflow-hidden rounded-[1.25rem] bg-white shadow-[0_10px_28px_rgba(15,23,42,0.04)] ring-1 transition hover:-translate-y-0.5 hover:ring-brand-200",
                          isSelected ? "ring-brand-300" : "ring-slate-200/80",
                        )}
                      >
                        <label className="absolute left-3 top-3 z-[3] flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-white/95 shadow-sm ring-1 ring-slate-200/80">
                          <input
                            type="checkbox"
                            className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                            checked={isSelected}
                            onChange={() => toggleSelect(id)}
                            aria-label={`Select ${name}`}
                          />
                        </label>
                        <Link
                          to={`/institute/trainers/${id}/edit`}
                          className={cx("relative block aspect-[4/3] overflow-hidden bg-gradient-to-br", tone)}
                        >
                          <div
                            className="pointer-events-none absolute inset-0 opacity-35"
                            style={{
                              backgroundImage:
                                "linear-gradient(135deg, rgba(255,255,255,0.55) 1px, transparent 1px), linear-gradient(45deg, rgba(255,255,255,0.35) 1px, transparent 1px)",
                              backgroundSize: "28px 28px, 36px 36px",
                            }}
                            aria-hidden
                          />
                          {photo ? (
                            <img
                              src={photo}
                              alt={name}
                              className="relative z-[1] h-full w-full object-cover object-top transition duration-300 group-hover:scale-[1.03]"
                              loading="lazy"
                            />
                          ) : (
                            <div className="relative z-[1] flex h-full w-full items-center justify-center text-3xl font-semibold text-brand-800/80">
                              {trainerAdminInitials(name)}
                            </div>
                          )}
                          <div className="absolute left-3 top-3 z-[2] flex flex-wrap gap-1.5">
                            <Badge tone={trainerStatusTone(rowStatus)}>{rowStatus}</Badge>
                            <span
                              className={cx(
                                "rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1",
                                isPublic
                                  ? "bg-emerald-50 text-emerald-700 ring-emerald-100"
                                  : "bg-white/95 text-slate-600 ring-slate-200/80",
                              )}
                            >
                              {isPublic ? "Public" : "Hidden"}
                            </span>
                          </div>
                          {years != null ? (
                            <span className="absolute bottom-3 left-3 z-[2] inline-flex items-center gap-1.5 rounded-full bg-white/95 px-2.5 py-1 text-[11px] font-semibold text-slate-700 shadow-sm ring-1 ring-slate-200/80">
                              {years}+ years
                            </span>
                          ) : null}
                        </Link>

                        <div className="flex flex-1 flex-col px-4 pb-4 pt-3.5">
                          <h3 className="truncate text-base font-semibold tracking-tight text-slate-900">
                            <Link to={`/institute/trainers/${id}/edit`} className="hover:text-brand-700">
                              {name}
                            </Link>
                          </h3>
                          {title ? <p className="mt-1 text-sm font-semibold text-brand-700">{title}</p> : null}
                          <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
                            {specialtyLabel ? <span>{specialtyLabel}</span> : null}
                            {code ? <span className="font-mono text-slate-600">{code}</span> : null}
                            {email ? <span className="truncate">{email}</span> : null}
                          </p>
                          {bio ? <p className="mt-2 line-clamp-2 text-sm leading-6 text-slate-600">{bio}</p> : null}
                          {skills.length ? (
                            <ul className="mt-3 flex flex-wrap gap-1.5">
                              {skills.map((skill) => (
                                <li
                                  key={skill}
                                  className="rounded-full bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 ring-1 ring-slate-200/80"
                                >
                                  {skill}
                                </li>
                              ))}
                            </ul>
                          ) : null}
                          <div className="mt-4 flex items-center gap-2">
                            <ButtonLink
                              to={`/institute/trainers/${id}/edit`}
                              size="sm"
                              variant="secondary"
                              className="inline-flex flex-1 items-center justify-center gap-1.5"
                            >
                              <Pencil className="h-3.5 w-3.5" aria-hidden />
                              Edit
                            </ButtonLink>
                            <Button
                              size="sm"
                              variant="ghost"
                              aria-label={`Delete ${name}`}
                              onClick={() => setDeleteId(id)}
                            >
                              <Trash2 className="h-4 w-4 text-red-600" aria-hidden />
                            </Button>
                            <Link
                              to={`/institute/trainers/${id}/edit`}
                              className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200 text-slate-500 transition hover:border-brand-200 hover:text-brand-700"
                              aria-label={`Open ${name}`}
                            >
                              <ArrowRight className="h-4 w-4" aria-hidden />
                            </Link>
                          </div>
                        </div>
                      </article>
                    </li>
                  );
                })}
              </ul>
            )}
            {total > TRAINERS_PAGE_SIZE ? (
              <Pagination page={page} pageSize={TRAINERS_PAGE_SIZE} total={total} onPage={setPage} />
            ) : null}
          </section>
        </div>
      )}
      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete trainer?"
        message="This permanently removes the trainer profile."
        confirmLabel="Delete"
        danger
        loading={deleteOne.isPending}
        onConfirm={() => deleteId && deleteOne.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulkDelete}
        title="Delete selected trainers?"
        message={`Permanently delete ${selected.size} selected trainer(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkDelete.isPending}
        onConfirm={() => bulkDelete.mutate([...selected])}
        onClose={() => setConfirmBulkDelete(false)}
      />
    </>
  );
}

export { TrainerWizard as InstituteTrainerCreatePage } from "./TrainerWizard";

export function InstituteTrainerEditPage() {
  const { id } = useParams();
  if (!id) return <Alert kind="error">Missing trainer id.</Alert>;
  return <TrainerWizard editId={id} />;
}

/* ---------- Live classes ---------- */
const LIVE_PAGE_SIZE = 20;

const LIVE_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  scheduled: "blue",
  live: "green",
  completed: "slate",
  cancelled: "red",
};

const LIVE_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "scheduled", label: "Scheduled" },
  { value: "live", label: "Live" },
  { value: "completed", label: "Completed" },
  { value: "cancelled", label: "Cancelled" },
];

export function InstituteLiveClassesPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: LIVE_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    return out;
  }, [search, status, page]);

  const list = useCampusPagedList("live", (query) => institute.campus.liveClasses(query), listQuery);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const liveCount = items.filter((row) => String(row.status || "") === "live").length;
  const scheduledCount = items.filter((row) => String(row.status || "") === "scheduled").length;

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
      if (allOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  };

  const deleteMut = useMutation({
    mutationFn: (id: string) => institute.campus.deleteLiveClass(id),
    onSuccess: () => {
      toast.success("Live class deleted.");
      setDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "live"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkMut = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteLiveClasses(ids),
    onSuccess: () => {
      toast.success("Deleted selected live classes.");
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "live"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Live classes"
        description="Schedule course sessions and invite enrolled students."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/settings?section=zoom" variant="secondary">
              Zoom settings
            </ButtonLink>
            <ButtonLink to="/institute/live-classes/new">Schedule live class</ButtonLink>
          </div>
        }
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
                <Video className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All sessions</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <CalendarDays className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Scheduled here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{scheduledCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Users className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Live now</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{liveCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Live class list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search live classes</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search title or agenda…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={LIVE_STATUS_FILTERS} value={status} onChange={setStatus} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkMut.isPending} onClick={() => setConfirmBulk(true)}>
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<Video className="h-8 w-8" aria-hidden />} title="No live classes yet">
                    <p className="mb-4">Schedule a session and invite enrolled students.</p>
                    <ButtonLink to="/institute/live-classes/new">Schedule live class</ButtonLink>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No live classes match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[64rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allOnPageSelected}
                              onChange={togglePage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Session</th>
                          <th className="px-3 py-3">Starts</th>
                          <th className="px-3 py-3">Mode</th>
                          <th className="px-3 py-3">Students</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const title = String(row.title || "Untitled session").trim() || "Untitled session";
                          const statusKey = String(row.status || "scheduled");
                          const mode = String(row.meeting_mode || "online");
                          const agenda = String(row.agenda || "").trim();
                          const joinUrl = String(row.join_url || "").trim();
                          const invitees = Number(row.invitee_count ?? 0);
                          const isSelected = selected.has(id);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(id)}
                                  aria-label={`Select ${title}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <Link
                                  to={`/institute/live-classes/${id}/edit`}
                                  className="font-medium text-slate-900 hover:text-brand-700"
                                >
                                  {title}
                                </Link>
                                {agenda ? (
                                  <p className="mt-0.5 line-clamp-1 text-xs text-slate-500">{agenda}</p>
                                ) : null}
                              </td>
                              <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                                {row.starts_at ? formatDateTime(String(row.starts_at)) : "Unscheduled"}
                                {row.ends_at ? (
                                  <p className="mt-0.5 text-xs text-slate-400">
                                    Ends {formatDateTime(String(row.ends_at))}
                                  </p>
                                ) : null}
                              </td>
                              <td className="px-3 py-3 text-slate-700">{prettyStatus(mode)}</td>
                              <td className="px-3 py-3 tabular-nums text-slate-700">
                                {invitees.toLocaleString()}
                              </td>
                              <td className="px-3 py-3">
                                <Badge tone={LIVE_STATUS_TONE[statusKey] ?? "slate"}>
                                  {prettyStatus(statusKey)}
                                </Badge>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  <ButtonLink
                                    to={`/institute/live-classes/${id}/edit`}
                                    size="sm"
                                    variant="secondary"
                                  >
                                    <Eye className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">View</span>
                                  </ButtonLink>
                                  <ButtonLink
                                    to={`/institute/live-classes/${id}/edit`}
                                    size="sm"
                                    variant="ghost"
                                  >
                                    <Pencil className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Edit</span>
                                  </ButtonLink>
                                  {joinUrl ? (
                                    <a
                                      href={joinUrl}
                                      target="_blank"
                                      rel="noreferrer"
                                      className="inline-flex items-center gap-1.5 rounded-lg bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                                    >
                                      <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                                      Join
                                    </a>
                                  ) : null}
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    title={`Delete ${title}`}
                                    loading={deleteMut.isPending && deleteId === id}
                                    onClick={() => setDeleteId(id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Delete</span>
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
                    <Pagination page={page} pageSize={LIVE_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete live class?"
        message="This permanently removes the session from your schedule."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteId && deleteMut.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete selected live classes?"
        message={`Permanently delete ${selected.size} selected session(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkMut.isPending}
        onConfirm={() => bulkMut.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

export { LiveClassWizard as InstituteLiveClassCreatePage } from "./LiveClassWizard";

export function InstituteLiveClassEditPage() {
  const { id } = useParams();
  if (!id) return <Alert kind="error">Missing live class id.</Alert>;
  return <LiveClassWizard editId={id} />;
}

/* ---------- Assessments ---------- */
const ASSESSMENT_PAGE_SIZE = 20;

const ASSESSMENT_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  draft: "amber",
  published: "green",
  archived: "slate",
};

const ASSESSMENT_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "draft", label: "Draft" },
  { value: "published", label: "Published" },
  { value: "archived", label: "Archived" },
];

function assessmentStatusLabel(row: Record<string, unknown>): string {
  const status = String(row.status || "").trim().toLowerCase();
  if (status) return status;
  return row.is_published ? "published" : "draft";
}

export function InstituteAssessmentsPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: ASSESSMENT_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    return out;
  }, [search, status, page]);

  const list = useCampusPagedList("assessments", (query) => institute.campus.assessments(query), listQuery);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const publishedCount = items.filter((row) => assessmentStatusLabel(row) === "published").length;
  const draftCount = items.filter((row) => assessmentStatusLabel(row) === "draft").length;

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
      if (allOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  };

  const deleteMut = useMutation({
    mutationFn: (id: string) => institute.campus.deleteAssessment(id),
    onSuccess: () => {
      toast.success("Assessment deleted.");
      setDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "assessments"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkMut = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteAssessments(ids),
    onSuccess: () => {
      toast.success("Deleted selected assessments.");
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "assessments"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Tests"
        description="Course assessments with scheduling, questions, and grading."
        actions={<ButtonLink to="/institute/assessments/new">Create assessment</ButtonLink>}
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
                <ClipboardCheck className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All tests</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Eye className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Published here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{publishedCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <FileText className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Drafts here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{draftCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Test list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search tests</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search title, code, category…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={ASSESSMENT_STATUS_FILTERS} value={status} onChange={setStatus} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkMut.isPending} onClick={() => setConfirmBulk(true)}>
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<ClipboardCheck className="h-8 w-8" aria-hidden />} title="No tests yet">
                    <p className="mb-4">Create an assessment with questions, pass mark, and schedule.</p>
                    <ButtonLink to="/institute/assessments/new">Create assessment</ButtonLink>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No tests match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[64rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allOnPageSelected}
                              onChange={togglePage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Test</th>
                          <th className="px-3 py-3">Code</th>
                          <th className="px-3 py-3">Type</th>
                          <th className="px-3 py-3">Pass</th>
                          <th className="px-3 py-3">Duration</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const title = String(row.title || "Untitled test").trim() || "Untitled test";
                          const code = String(row.assessment_code || "").trim();
                          const type = String(row.assessment_type || row.category || "").trim();
                          const difficulty = String(row.difficulty || "").trim();
                          const passPercent = Number(row.pass_percent ?? 0);
                          const timeLimit = Number(row.time_limit_minutes ?? 0);
                          const statusKey = assessmentStatusLabel(row);
                          const isSelected = selected.has(id);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(id)}
                                  aria-label={`Select ${title}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <Link
                                  to={`/institute/assessments/${id}/edit`}
                                  className="font-medium text-slate-900 hover:text-brand-700"
                                >
                                  {title}
                                </Link>
                                {difficulty ? (
                                  <p className="mt-0.5 text-xs text-slate-500">{prettyStatus(difficulty)}</p>
                                ) : null}
                              </td>
                              <td className="px-3 py-3">
                                {code ? (
                                  <span className="font-mono text-xs text-slate-700">{code}</span>
                                ) : (
                                  <span className="text-slate-400">—</span>
                                )}
                              </td>
                              <td className="px-3 py-3 text-slate-700">
                                {type ? prettyStatus(type) : "—"}
                              </td>
                              <td className="px-3 py-3 tabular-nums text-slate-700">
                                {Number.isFinite(passPercent) ? `${passPercent}%` : "—"}
                              </td>
                              <td className="px-3 py-3 whitespace-nowrap text-slate-700">
                                {Number.isFinite(timeLimit) && timeLimit > 0 ? `${timeLimit} min` : "—"}
                              </td>
                              <td className="px-3 py-3">
                                <Badge tone={ASSESSMENT_STATUS_TONE[statusKey] ?? "slate"}>
                                  {prettyStatus(statusKey)}
                                </Badge>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  <ButtonLink
                                    to={`/institute/assessments/${id}/edit`}
                                    size="sm"
                                    variant="secondary"
                                  >
                                    <Eye className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">View</span>
                                  </ButtonLink>
                                  <ButtonLink
                                    to={`/institute/assessments/${id}/edit`}
                                    size="sm"
                                    variant="ghost"
                                  >
                                    <Pencil className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Edit</span>
                                  </ButtonLink>
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    title={`Delete ${title}`}
                                    loading={deleteMut.isPending && deleteId === id}
                                    onClick={() => setDeleteId(id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Delete</span>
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
                    <Pagination page={page} pageSize={ASSESSMENT_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete assessment?"
        message="This permanently removes the test and its questions from your catalogue."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteId && deleteMut.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete selected assessments?"
        message={`Permanently delete ${selected.size} selected test(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkMut.isPending}
        onConfirm={() => bulkMut.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

export { AssessmentWizard as InstituteAssessmentCreatePage } from "./AssessmentWizard";

export function InstituteAssessmentEditPage() {
  const { id } = useParams();
  if (!id) return <Alert kind="error">Missing assessment id.</Alert>;
  return <AssessmentWizard editId={id} />;
}

/* ---------- Certificates ---------- */
const CERT_PAGE_SIZE = 20;

const CERT_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  issued: "green",
  revoked: "red",
};

const CERT_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "issued", label: "Issued" },
  { value: "revoked", label: "Revoked" },
];

function CertificateDetailRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-1 break-words text-sm text-slate-800">{children || <span className="text-slate-400">Not set</span>}</dd>
    </div>
  );
}

export function InstituteCertificatesPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [viewRow, setViewRow] = useState<Record<string, unknown> | null>(null);
  const [revokeId, setRevokeId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [downloading, setDownloading] = useState<"image" | "pdf" | null>(null);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: CERT_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    return out;
  }, [search, status, page]);

  const list = useCampusPagedList("certs", (query) => institute.campus.certificates(query), listQuery);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const issuedCount = items.filter((row) => String(row.status || "") === "issued").length;
  const revokedCount = items.filter((row) => String(row.status || "") === "revoked").length;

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
      if (allOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  };

  const revokeMut = useMutation({
    mutationFn: (id: string) => institute.campus.revokeCertificate(id, "Revoked by admin"),
    onSuccess: () => {
      toast.success("Certificate revoked.");
      setRevokeId(null);
      if (viewRow && String(viewRow.id || "") === revokeId) setViewRow(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "certs"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkRevoke = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkRevokeCertificates(ids, "Bulk revoke"),
    onSuccess: (res) => {
      toast.success(`Revoked ${res.revoked} certificate(s).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "certs"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const viewId = viewRow?.id ? String(viewRow.id) : "";
  const viewPdfUrl = viewId ? institute.campus.certificatePdfUrl(viewId) : "";
  const viewImageUrl = viewId ? institute.campus.certificateImageUrl(viewId) : "";
  const viewPublicCode = viewRow ? String(viewRow.public_code || "").trim() : "";
  const downloadBase = viewPublicCode || viewId || "certificate";

  async function downloadCert(kind: "image" | "pdf") {
    if (!viewId) return;
    setDownloading(kind);
    try {
      if (kind === "image") {
        await institute.campus.downloadCertificateImage(viewId, `${downloadBase}.png`);
        toast.success("Certificate image downloaded.");
      } else {
        await institute.campus.downloadCertificatePdf(viewId, `${downloadBase}.pdf`);
        toast.success("Certificate PDF downloaded.");
      }
    } catch (e) {
      toast.error(errorMessage(e));
    } finally {
      setDownloading(null);
    }
  }

  return (
    <>
      <PageHeader
        title="Certificates"
        description="Issue and revoke campus certificates. Public verify uses the certificate code."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/settings?section=certificates" variant="secondary">
              Templates
            </ButtonLink>
            <ButtonLink to="/institute/certificates/new">Issue certificate</ButtonLink>
          </div>
        }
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
                <GraduationCap className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All certificates</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Eye className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Issued here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{issuedCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <FileText className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Revoked here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{revokedCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Certificate list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search certificates</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search student, course, code…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={CERT_STATUS_FILTERS} value={status} onChange={setStatus} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkRevoke.isPending} onClick={() => setConfirmBulk(true)}>
                  Revoke selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<GraduationCap className="h-8 w-8" aria-hidden />} title="No certificates yet">
                    <p className="mb-4">Issue the first certificate for a campus student.</p>
                    <ButtonLink to="/institute/certificates/new">Issue certificate</ButtonLink>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No certificates match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[68rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allOnPageSelected}
                              onChange={togglePage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Student</th>
                          <th className="px-3 py-3">Course</th>
                          <th className="px-3 py-3">Number</th>
                          <th className="px-3 py-3">Code</th>
                          <th className="px-3 py-3">Issued</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const student = String(row.student_name || "Student").trim() || "Student";
                          const course = String(row.course_title || "—").trim() || "—";
                          const number = String(row.certificate_number || "").trim();
                          const code = String(row.public_code || "").trim();
                          const statusKey = String(row.status || "").trim() || "issued";
                          const isSelected = selected.has(id);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(id)}
                                  aria-label={`Select ${student}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <p className="font-medium text-slate-900">{student}</p>
                                {row.batch_name ? (
                                  <p className="mt-0.5 text-xs text-slate-500">{String(row.batch_name)}</p>
                                ) : null}
                              </td>
                              <td className="px-3 py-3 text-slate-700">{course}</td>
                              <td className="px-3 py-3">
                                {number ? (
                                  <span className="font-mono text-xs text-slate-700">{number}</span>
                                ) : (
                                  <span className="text-slate-400">—</span>
                                )}
                              </td>
                              <td className="px-3 py-3">
                                {code ? (
                                  <code className="rounded bg-slate-50 px-1.5 py-0.5 text-xs text-slate-700 ring-1 ring-slate-200/80">
                                    {code}
                                  </code>
                                ) : (
                                  <span className="text-slate-400">—</span>
                                )}
                              </td>
                              <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                                {row.issued_at ? formatDate(String(row.issued_at)) : "—"}
                              </td>
                              <td className="px-3 py-3">
                                <Badge tone={CERT_STATUS_TONE[statusKey] ?? "slate"}>
                                  {prettyStatus(statusKey)}
                                </Badge>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  <Button
                                    size="sm"
                                    variant="secondary"
                                    onClick={() => setViewRow(row)}
                                  >
                                    <Eye className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">View</span>
                                  </Button>
                                  {statusKey === "issued" ? (
                                    <Button
                                      size="sm"
                                      variant="danger"
                                      onClick={() => setRevokeId(id)}
                                    >
                                      Revoke
                                    </Button>
                                  ) : null}
                                </div>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
                    <Pagination page={page} pageSize={CERT_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <Modal
        open={Boolean(viewRow)}
        onClose={() => setViewRow(null)}
        title="Certificate"
        size="xl"
        footer={
          <>
            <Button variant="secondary" onClick={() => setViewRow(null)}>Close</Button>
            <Button
              variant="secondary"
              loading={downloading === "image"}
              disabled={!viewId || Boolean(downloading)}
              onClick={() => void downloadCert("image")}
            >
              <Download className="h-4 w-4" aria-hidden />
              Download image
            </Button>
            <Button
              loading={downloading === "pdf"}
              disabled={!viewId || Boolean(downloading)}
              onClick={() => void downloadCert("pdf")}
            >
              <FileText className="h-4 w-4" aria-hidden />
              Download PDF
            </Button>
            {viewRow && String(viewRow.status || "") === "issued" ? (
              <Button variant="danger" onClick={() => setRevokeId(String(viewRow.id || ""))}>
                Revoke
              </Button>
            ) : null}
          </>
        }
      >
        {viewRow ? (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={CERT_STATUS_TONE[String(viewRow.status || "")] ?? "slate"}>
                {prettyStatus(String(viewRow.status || ""))}
              </Badge>
              {viewPublicCode ? (
                <code className="rounded bg-slate-50 px-2 py-1 text-xs text-slate-700 ring-1 ring-slate-200/80">
                  {viewPublicCode}
                </code>
              ) : null}
            </div>

            {viewImageUrl ? (
              <div className="overflow-hidden rounded-2xl bg-slate-50 ring-1 ring-slate-200/80">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 px-4 py-3">
                  <p className="text-sm font-semibold text-slate-900">Certificate preview</p>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      loading={downloading === "image"}
                      disabled={Boolean(downloading)}
                      onClick={() => void downloadCert("image")}
                    >
                      <ImageIcon className="h-3.5 w-3.5" aria-hidden />
                      Image
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      loading={downloading === "pdf"}
                      disabled={Boolean(downloading)}
                      onClick={() => void downloadCert("pdf")}
                    >
                      <FileText className="h-3.5 w-3.5" aria-hidden />
                      PDF
                    </Button>
                    {viewPdfUrl ? (
                      <a
                        href={viewPdfUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1.5 rounded-lg bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                      >
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                        Open PDF
                      </a>
                    ) : null}
                  </div>
                </div>
                <div className="bg-[linear-gradient(45deg,#f8fafc_25%,transparent_25%),linear-gradient(-45deg,#f8fafc_25%,transparent_25%),linear-gradient(45deg,transparent_75%,#f8fafc_75%),linear-gradient(-45deg,transparent_75%,#f8fafc_75%)] bg-[length:20px_20px] bg-[position:0_0,0_10px,10px_-10px,-10px_0] p-3 sm:p-4">
                  <img
                    key={viewImageUrl}
                    src={viewImageUrl}
                    alt={`Certificate for ${String(viewRow.student_name || "student")}`}
                    className="mx-auto max-h-[28rem] w-full rounded-lg object-contain shadow-sm ring-1 ring-slate-200/80"
                  />
                </div>
              </div>
            ) : null}

            <dl className="grid gap-4 sm:grid-cols-2">
              <CertificateDetailRow label="Student">{String(viewRow.student_name || "")}</CertificateDetailRow>
              <CertificateDetailRow label="Course">{String(viewRow.course_title || "")}</CertificateDetailRow>
              <CertificateDetailRow label="Certificate number">{String(viewRow.certificate_number || "")}</CertificateDetailRow>
              <CertificateDetailRow label="Public code">{viewPublicCode}</CertificateDetailRow>
              <CertificateDetailRow label="Batch">{String(viewRow.batch_name || "")}</CertificateDetailRow>
              <CertificateDetailRow label="Trainer">{String(viewRow.trainer_name || "")}</CertificateDetailRow>
              <CertificateDetailRow label="Grade">{String(viewRow.grade || "")}</CertificateDetailRow>
              <CertificateDetailRow label="Score">
                {Number(viewRow.score_percent || 0) > 0 ? `${Number(viewRow.score_percent)}%` : ""}
              </CertificateDetailRow>
              <CertificateDetailRow label="Completion">{String(viewRow.completion_date || "")}</CertificateDetailRow>
              <CertificateDetailRow label="Issued">
                {viewRow.issued_at ? formatDate(String(viewRow.issued_at)) : ""}
              </CertificateDetailRow>
              <CertificateDetailRow label="Validity">{String(viewRow.validity || "")}</CertificateDetailRow>
              <CertificateDetailRow label="Duration">{String(viewRow.duration_text || "")}</CertificateDetailRow>
            </dl>
            {String(viewRow.skills_text || "").trim() ? (
              <div>
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">Skills</p>
                <p className="text-sm leading-6 text-slate-700">{String(viewRow.skills_text)}</p>
              </div>
            ) : null}
            {String(viewRow.remarks || "").trim() ? (
              <div>
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">Remarks</p>
                <p className="text-sm leading-6 text-slate-700 whitespace-pre-wrap">{String(viewRow.remarks)}</p>
              </div>
            ) : null}
            {String(viewRow.revoke_reason || "").trim() ? (
              <Alert kind="error">Revoked: {String(viewRow.revoke_reason)}</Alert>
            ) : null}
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={Boolean(revokeId)}
        title="Revoke certificate?"
        message="This marks the certificate as revoked. Employers verifying the code will see it as revoked."
        confirmLabel="Revoke"
        danger
        loading={revokeMut.isPending}
        onConfirm={() => revokeId && revokeMut.mutate(revokeId)}
        onClose={() => setRevokeId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Revoke selected certificates?"
        message={`Mark ${selected.size} selected certificate(s) as revoked?`}
        confirmLabel="Revoke selected"
        danger
        loading={bulkRevoke.isPending}
        onConfirm={() => bulkRevoke.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

export { CertificateIssueWizard as InstituteCertificateCreatePage } from "./CertificateIssueWizard";

/* ---------- Blog ---------- */
export function InstituteBlogPage() {
  return (
    <CampusListPage
      title="Blog"
      description="Posts on your custom domain."
      createTo="/institute/cms/blog/new"
      createLabel="Add post"
      queryKey="blog"
      load={(query) => institute.campus.blog(query)}
      filters={[
        { value: "draft", label: "Draft" },
        { value: "published", label: "Published" },
        { value: "archived", label: "Archived" },
      ]}
      searchPlaceholder="Search posts…"
      bulkDelete={(ids) => institute.campus.bulkDeleteBlog(ids)}
      renderItem={(r) => (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span>
            {String(r.title)}
            {r.category ? ` · ${String(r.category)}` : ""} ·{" "}
            {r.is_published || r.status === "published" ? "Live" : String(r.status || "Draft")}
            {Array.isArray(r.gallery) && r.gallery.length ? ` · ${r.gallery.length} images` : ""}
          </span>
          <ButtonLink to={`/institute/cms/blog/${String(r.id)}/edit`} size="sm" variant="secondary">
            Edit
          </ButtonLink>
        </div>
      )}
    />
  );
}

function BlogPostForm({ postId }: { postId?: string }) {
  const toast = useToast();
  const nav = useNavigate();
  const coverRef = useRef<HTMLInputElement>(null);
  const galleryRef = useRef<HTMLInputElement>(null);
  const [form, setForm] = useState({
    title: "",
    slug: "",
    excerpt: "",
    body_html: "",
    cover_url: "",
    author_name: "",
    category: "",
    tags: "",
    status: "draft",
    seo_title: "",
    seo_description: "",
    featured: false,
    allow_comments: false,
    is_published: false,
    gallery: [] as { url: string; alt: string }[],
  });

  const existing = useQuery({
    queryKey: ["institute", "campus", "blog", postId],
    queryFn: () => institute.campus.getBlog(String(postId)),
    enabled: Boolean(postId),
  });

  useEffect(() => {
    const p = existing.data;
    if (!p) return;
    const tags = Array.isArray(p.tags) ? (p.tags as string[]).join(", ") : String(p.tags || "");
    setForm({
      title: String(p.title || ""),
      slug: String(p.slug || ""),
      excerpt: String(p.excerpt || ""),
      body_html: String(p.body_html || ""),
      cover_url: String(p.cover_url || ""),
      author_name: String(p.author_name || ""),
      category: String(p.category || ""),
      tags,
      status: String(p.status || (p.is_published ? "published" : "draft")),
      seo_title: String(p.seo_title || ""),
      seo_description: String(p.seo_description || ""),
      featured: Boolean(p.featured),
      allow_comments: Boolean(p.allow_comments),
      is_published: Boolean(p.is_published),
      gallery: Array.isArray(p.gallery) ? (p.gallery as { url: string; alt: string }[]) : [],
    });
  }, [existing.data]);

  const uploadCover = useMutation({
    mutationFn: (file: File) => institute.campus.uploadCourseMedia(file, "image"),
    onSuccess: (res) => {
      setForm((f) => ({ ...f, cover_url: res.url }));
      toast.success("Cover image uploaded.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const uploadGallery = useMutation({
    mutationFn: (file: File) => institute.campus.uploadCourseMedia(file, "image"),
    onSuccess: (res) => {
      setForm((f) => ({ ...f, gallery: [...f.gallery, { url: res.url, alt: "" }] }));
      toast.success("Gallery image added.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const save = useMutation({
    mutationFn: () =>
      institute.campus.saveBlog({
        ...form,
        is_published: form.status === "published" || form.is_published,
        tags: form.tags,
        gallery: form.gallery,
      }, postId),
    onSuccess: () => {
      toast.success(postId ? "Post updated." : "Post saved.");
      nav("/institute/cms/blog");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (postId && existing.isLoading) return <Spinner />;
  if (postId && existing.error) return <Alert kind="error">{errorMessage(existing.error)}</Alert>;

  return (
    <CreateShell
      title={postId ? "Edit blog post" : "Add blog post"}
      description="Write a campus blog post with cover image, gallery, and SEO."
      backTo="/institute/cms/blog"
      onSave={() => save.mutate()}
      saving={save.isPending}
      disabled={!form.title.trim()}
      saveLabel={postId ? "Save changes" : "Save"}
    >
      <div className="grid gap-3 md:grid-cols-2">
        <TextInput label="Title" value={form.title} onChange={(v) => setForm((f) => ({ ...f, title: v }))} />
        <TextInput
          label="URL slug"
          value={form.slug}
          onChange={(v) => setForm((f) => ({ ...f, slug: v }))}
          hint="Leave blank to auto-generate from title."
        />
        <TextInput label="Author" value={form.author_name} onChange={(v) => setForm((f) => ({ ...f, author_name: v }))} />
        <TextInput label="Category" value={form.category} onChange={(v) => setForm((f) => ({ ...f, category: v }))} />
        <Select
          label="Status"
          value={form.status}
          onChange={(v) => setForm((f) => ({ ...f, status: v, is_published: v === "published" }))}
          options={[
            { value: "draft", label: "Draft" },
            { value: "scheduled", label: "Scheduled" },
            { value: "published", label: "Published" },
            { value: "archived", label: "Archived" },
          ]}
        />
        <TextInput
          label="Tags"
          value={form.tags}
          onChange={(v) => setForm((f) => ({ ...f, tags: v }))}
          hint="Comma-separated"
        />
        <div className="md:col-span-2">
          <TextArea label="Excerpt" value={form.excerpt} onChange={(v) => setForm((f) => ({ ...f, excerpt: v }))} />
        </div>
        <div className="md:col-span-2">
          <TextArea label="Body HTML" value={form.body_html} onChange={(v) => setForm((f) => ({ ...f, body_html: v }))} />
        </div>

        <div className="md:col-span-2 space-y-2 rounded-lg border border-slate-200 p-3">
          <p className="text-sm font-medium text-slate-800">Cover image</p>
          <input
            ref={coverRef}
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) uploadCover.mutate(file);
            }}
          />
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" variant="secondary" loading={uploadCover.isPending} onClick={() => coverRef.current?.click()}>
              Upload cover
            </Button>
            {form.cover_url ? (
              <Button type="button" size="sm" variant="ghost" onClick={() => setForm((f) => ({ ...f, cover_url: "" }))}>
                Remove
              </Button>
            ) : null}
          </div>
          {form.cover_url ? (
            <img src={form.cover_url} alt="" className="max-h-40 rounded-lg object-cover ring-1 ring-slate-200" />
          ) : null}
          <TextInput label="Or paste cover URL" value={form.cover_url} onChange={(v) => setForm((f) => ({ ...f, cover_url: v }))} />
        </div>

        <div className="md:col-span-2 space-y-2 rounded-lg border border-slate-200 p-3">
          <p className="text-sm font-medium text-slate-800">Gallery images</p>
          <input
            ref={galleryRef}
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) uploadGallery.mutate(file);
            }}
          />
          <Button type="button" size="sm" variant="secondary" loading={uploadGallery.isPending} onClick={() => galleryRef.current?.click()}>
            Add gallery image
          </Button>
          {form.gallery.length ? (
            <ul className="grid gap-2 sm:grid-cols-3">
              {form.gallery.map((img, idx) => (
                <li key={`${img.url}-${idx}`} className="relative overflow-hidden rounded-lg ring-1 ring-slate-200">
                  <img src={img.url} alt={img.alt || ""} className="h-28 w-full object-cover" />
                  <button
                    type="button"
                    className="absolute right-1 top-1 rounded bg-white/90 px-2 py-0.5 text-xs font-medium text-red-700"
                    onClick={() => setForm((f) => ({ ...f, gallery: f.gallery.filter((_, i) => i !== idx) }))}
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-slate-500">Optional extra images shown with the post.</p>
          )}
        </div>

        <TextInput label="SEO title" value={form.seo_title} onChange={(v) => setForm((f) => ({ ...f, seo_title: v }))} />
        <TextInput
          label="SEO description"
          value={form.seo_description}
          onChange={(v) => setForm((f) => ({ ...f, seo_description: v }))}
        />
        <Toggle label="Featured post" checked={form.featured} onChange={(v) => setForm((f) => ({ ...f, featured: v }))} />
        <Toggle label="Allow comments" checked={form.allow_comments} onChange={(v) => setForm((f) => ({ ...f, allow_comments: v }))} />
        <Toggle
          label="Published"
          checked={form.status === "published" || form.is_published}
          onChange={(v) => setForm((f) => ({ ...f, is_published: v, status: v ? "published" : "draft" }))}
        />
      </div>
    </CreateShell>
  );
}

export function InstituteBlogCreatePage() {
  return <BlogPostForm />;
}

export function InstituteBlogEditPage() {
  const { id } = useParams();
  if (!id) return <Alert kind="error">Missing post id.</Alert>;
  return <BlogPostForm postId={id} />;
}

/* ---------- Legal ---------- */
const LEGAL_KEY_LABEL: Record<string, string> = {
  privacy: "Privacy Policy",
  terms: "Terms of Use",
  refund: "Refund Policy",
};

export function InstituteLegalPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const keysQ = useQuery({
    queryKey: ["institute", "campus", "legal", "all-keys"],
    queryFn: () => institute.campus.legal({ page: 1, page_size: 100 }),
  });
  const [viewPage, setViewPage] = useState<Record<string, unknown> | null>(null);
  const [deleteKey, setDeleteKey] = useState<string | null>(null);

  const remove = useMutation({
    mutationFn: (pageKey: string) => institute.campus.deleteLegal(pageKey),
    onSuccess: () => {
      toast.success("Legal page deleted.");
      setDeleteKey(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "legal"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const keyItems = keysQ.data?.items || [];
  const existingKeys = new Set(keyItems.map((p) => String(p.page_key)));
  const missingKeys = (["privacy", "terms", "refund"] as const).filter((k) => !existingKeys.has(k));

  return (
    <>
      <PageHeader
        title="Legal pages"
        description="Privacy, terms, and refund pages shown on your campus site footer."
        actions={<ButtonLink to="/institute/cms/legal/new">Add legal page</ButtonLink>}
      />
      {missingKeys.length ? (
        <p className="mb-4 text-sm text-slate-600">
          Missing templates: {missingKeys.map((k) => LEGAL_KEY_LABEL[k] || k).join(", ")}.{" "}
          <Link className="font-medium text-sky-700 hover:underline" to="/institute/cms/legal/new">
            Add a page
          </Link>
        </p>
      ) : null}
      <CampusDataTable
        embedded
        title="Legal pages"
        createTo="/institute/cms/legal/new"
        createLabel="Add legal page"
        queryKey="legal"
        load={(query) => institute.campus.legal(query)}
        searchPlaceholder="Search title or page key…"
        filters={[
          { value: "published", label: "Published" },
          { value: "draft", label: "Draft" },
        ]}
        rowId={(row) => String(row.page_key || row.id || "")}
        bulkActions={[
          {
            key: "delete",
            label: "Delete selected",
            danger: true,
            confirmTitle: "Delete legal pages?",
            confirmMessage: "Selected pages will be removed from your campus site.",
            run: (ids) => institute.campus.bulkDeleteLegal(ids),
          },
        ]}
        emptyTitle="No legal pages yet"
        listClassName="divide-y-0"
        renderItem={(p) => {
          const key = String(p.page_key || "");
          const live = Boolean(p.is_published);
          return (
            <div className="flex flex-wrap items-center justify-between gap-2 py-1">
              <div>
                <p className="font-medium text-slate-900">{LEGAL_KEY_LABEL[key] || key}</p>
                <p className="text-xs text-slate-500">
                  {key} · {String(p.title || "—")}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {live ? <Badge tone="green">Published</Badge> : <Badge tone="amber">Draft</Badge>}
                <Button size="sm" variant="secondary" onClick={() => setViewPage(p)} aria-label={`View ${key}`}>
                  <Eye className="h-4 w-4" aria-hidden /> View
                </Button>
                <ButtonLink to={`/institute/cms/legal/${encodeURIComponent(key)}/edit`} size="sm" variant="secondary">
                  <Pencil className="h-4 w-4" aria-hidden /> Edit
                </ButtonLink>
                <Button size="sm" variant="ghost" onClick={() => setDeleteKey(key)} aria-label={`Delete ${key}`}>
                  <Trash2 className="h-4 w-4 text-red-600" aria-hidden /> Delete
                </Button>
              </div>
            </div>
          );
        }}
      />

      {viewPage ? (
        <Modal
          open
          onClose={() => setViewPage(null)}
          title={String(viewPage.title || LEGAL_KEY_LABEL[String(viewPage.page_key)] || "Legal page")}
          size="xl"
          footer={<Button variant="secondary" onClick={() => setViewPage(null)}>Close</Button>}
        >
          <div className="mb-3 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <span className="font-mono">{String(viewPage.page_key)}</span>
            {viewPage.is_published ? <Badge tone="green">Published</Badge> : <Badge tone="amber">Draft</Badge>}
          </div>
          <div
            className="prose prose-sm max-w-none rounded-lg border border-slate-200 bg-slate-50 p-4 text-slate-800"
            dangerouslySetInnerHTML={{ __html: String(viewPage.body_html || "<p>No content yet.</p>") }}
          />
        </Modal>
      ) : null}

      {deleteKey ? (
        <ConfirmDialog
          open
          danger
          title={`Delete ${LEGAL_KEY_LABEL[deleteKey] || deleteKey}?`}
          message="This removes the page from your campus site. You can add it again later from the template."
          confirmLabel="Delete page"
          loading={remove.isPending}
          onClose={() => setDeleteKey(null)}
          onConfirm={() => remove.mutate(deleteKey)}
        />
      ) : null}
    </>
  );
}

function LegalPageForm({
  mode,
  initialKey,
}: {
  mode: "create" | "edit";
  initialKey?: string;
}) {
  const toast = useToast();
  const nav = useNavigate();
  const qc = useQueryClient();
  const existing = useQuery({
    queryKey: ["institute", "campus", "legal"],
    queryFn: () => institute.campus.legal(),
    enabled: mode === "create",
  });
  const pageQ = useQuery({
    queryKey: ["institute", "campus", "legal", initialKey],
    queryFn: () => institute.campus.legalPage(String(initialKey)),
    enabled: mode === "edit" && Boolean(initialKey),
  });
  const profile = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const aiKeys = useQuery({ queryKey: ["institute", "campus", "ai-keys"], queryFn: () => institute.campus.aiKeys() });
  const aiReady = Boolean(aiKeys.data?.api_key_configured && aiKeys.data?.enabled !== false);

  const today = useMemo(() => new Date().toISOString().slice(0, 10), []);
  const [key, setKey] = useState(initialKey || "privacy");
  const [form, setForm] = useState({
    title: "",
    summary: "",
    body_html: "",
    version: "1.0",
    effective_on: today,
    last_reviewed_on: today,
    legal_entity_name: "",
    jurisdiction: "",
    contact_email: "",
    contact_phone: "",
    seo_title: "",
    seo_description: "",
    governing_law: "",
    data_controller: "",
    retention_note: "",
    complaint_process: "",
    is_published: false,
  });
  const [aiBrief, setAiBrief] = useState("");
  const [showPreview, setShowPreview] = useState(false);

  const patch = (partial: Partial<typeof form>) => setForm((f) => ({ ...f, ...partial }));

  useEffect(() => {
    if (!pageQ.data) return;
    setKey(String(pageQ.data.page_key || initialKey || "privacy"));
    patch({
      title: String(pageQ.data.title || ""),
      summary: String(pageQ.data.summary || ""),
      body_html: String(pageQ.data.body_html || ""),
      version: String(pageQ.data.version || "1.0"),
      effective_on: String(pageQ.data.effective_on || today),
      last_reviewed_on: String(pageQ.data.last_reviewed_on || today),
      legal_entity_name: String(pageQ.data.legal_entity_name || ""),
      jurisdiction: String(pageQ.data.jurisdiction || ""),
      contact_email: String(pageQ.data.contact_email || ""),
      contact_phone: String(pageQ.data.contact_phone || ""),
      seo_title: String(pageQ.data.seo_title || ""),
      seo_description: String(pageQ.data.seo_description || ""),
      governing_law: String(pageQ.data.governing_law || ""),
      data_controller: String(pageQ.data.data_controller || ""),
      retention_note: String(pageQ.data.retention_note || ""),
      complaint_process: String(pageQ.data.complaint_process || ""),
      is_published: Boolean(pageQ.data.is_published),
    });
  }, [pageQ.data, initialKey, today]);

  useEffect(() => {
    if (mode !== "create" || pageQ.data) return;
    const name = String(profile.data?.name || "");
    const email = String((profile.data as { email?: string } | undefined)?.email || "");
    if (!form.legal_entity_name && name) patch({ legal_entity_name: name, data_controller: name });
    if (!form.contact_email && email) patch({ contact_email: email });
    if (!form.title) patch({ title: LEGAL_KEY_LABEL[key] || "", seo_title: LEGAL_KEY_LABEL[key] || "" });
    // eslint-disable-next-line react-hooks/exhaustive-deps -- hydrate defaults once profile loads
  }, [profile.data, mode, key]);

  const taken = new Set((existing.data?.items || []).map((p) => String(p.page_key)));
  const keyOptions = (["privacy", "terms", "refund"] as const)
    .filter((k) => mode === "edit" || !taken.has(k) || k === key)
    .map((k) => ({ value: k, label: LEGAL_KEY_LABEL[k] }));

  const save = useMutation({
    mutationFn: () =>
      institute.campus.saveLegal(key, {
        title: form.title,
        summary: form.summary,
        body_html: form.body_html,
        version: form.version,
        effective_on: form.effective_on,
        last_reviewed_on: form.last_reviewed_on,
        legal_entity_name: form.legal_entity_name,
        jurisdiction: form.jurisdiction,
        contact_email: form.contact_email,
        contact_phone: form.contact_phone,
        seo_title: form.seo_title,
        seo_description: form.seo_description,
        governing_law: form.governing_law,
        data_controller: form.data_controller,
        retention_note: form.retention_note,
        complaint_process: form.complaint_process,
        is_published: form.is_published,
      }),
    onSuccess: () => {
      toast.success(mode === "edit" ? "Legal page updated." : "Legal page saved.");
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "legal"] });
      nav("/institute/cms/legal");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const aiDraft = useMutation({
    mutationFn: () =>
      institute.campus.aiLegalDraft(key, {
        brief: aiBrief,
        legal_entity_name: form.legal_entity_name,
        contact_email: form.contact_email,
        jurisdiction: form.jurisdiction || form.governing_law,
      }),
    onSuccess: (res) => {
      patch({
        title: res.title || form.title,
        summary: res.summary || form.summary,
        body_html: res.body_html || form.body_html,
        seo_title: res.seo_title || form.seo_title,
        seo_description: res.seo_description || form.seo_description,
        governing_law: res.governing_law || form.governing_law,
        retention_note: res.retention_note || form.retention_note,
        complaint_process: res.complaint_process || form.complaint_process,
      });
      toast.success(res.ai ? "AI draft applied — review before publishing." : "Template draft applied — review before publishing.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (mode === "edit" && pageQ.isLoading) return <Spinner />;
  if (mode === "edit" && pageQ.error) return <Alert kind="error">{errorMessage(pageQ.error)}</Alert>;

  return (
    <CreateShell
      title={mode === "edit" ? `Edit ${LEGAL_KEY_LABEL[key] || key}` : "Add legal page"}
      description="Complete policy details for your campus site footer. Draft with AI, then review and publish."
      backTo="/institute/cms/legal"
      onSave={() => save.mutate()}
      saving={save.isPending}
      disabled={!key.trim() || !form.title.trim() || (mode === "create" && !keyOptions.length)}
      saveLabel={mode === "edit" ? "Save changes" : "Save"}
    >
      <div className="space-y-8">
        <fieldset className="space-y-3">
          <legend className="text-sm font-semibold text-slate-900">Page identity</legend>
          <div className="grid gap-3 md:grid-cols-2">
            {mode === "create" ? (
              <Select
                label="Page"
                value={key}
                onChange={(v) => {
                  setKey(v);
                  if (!form.title.trim()) patch({ title: LEGAL_KEY_LABEL[v] || "", seo_title: LEGAL_KEY_LABEL[v] || "" });
                }}
                options={keyOptions.length ? keyOptions : [{ value: "", label: "All pages already exist" }]}
              />
            ) : (
              <TextInput label="Page key" value={key} onChange={() => undefined} disabled hint="Fixed for this template." />
            )}
            <TextInput label="Title *" value={form.title} onChange={(v) => patch({ title: v })} />
            <TextInput label="Version" value={form.version} onChange={(v) => patch({ version: v })} hint="e.g. 1.0" />
            <TextInput label="Effective date" type="date" value={form.effective_on} onChange={(v) => patch({ effective_on: v })} />
            <TextInput label="Last reviewed" type="date" value={form.last_reviewed_on} onChange={(v) => patch({ last_reviewed_on: v })} />
            <div className="md:col-span-2">
              <TextArea label="Summary" value={form.summary} onChange={(v) => patch({ summary: v })} hint="Short intro shown above the policy body." />
            </div>
          </div>
        </fieldset>

        <fieldset className="space-y-3">
          <legend className="text-sm font-semibold text-slate-900">Legal & contact details</legend>
          <div className="grid gap-3 md:grid-cols-2">
            <TextInput label="Legal entity name" value={form.legal_entity_name} onChange={(v) => patch({ legal_entity_name: v })} />
            <TextInput label="Data controller" value={form.data_controller} onChange={(v) => patch({ data_controller: v })} />
            <TextInput label="Jurisdiction / city" value={form.jurisdiction} onChange={(v) => patch({ jurisdiction: v })} hint="e.g. Bengaluru, Karnataka, India" />
            <TextInput label="Governing law" value={form.governing_law} onChange={(v) => patch({ governing_law: v })} />
            <TextInput label="Contact email" value={form.contact_email} onChange={(v) => patch({ contact_email: v })} />
            <TextInput label="Contact phone" value={form.contact_phone} onChange={(v) => patch({ contact_phone: v })} />
          </div>
        </fieldset>

        <fieldset className="space-y-3 rounded-xl border border-slate-200 bg-slate-50/60 p-4">
          <legend className="px-1 text-sm font-semibold text-slate-900">AI draft</legend>
          {aiReady ? (
            <Alert kind="info">Uses your institute OpenAI key from Settings → OpenAI. Always review legal copy before publishing.</Alert>
          ) : (
            <Alert kind="info">
              No OpenAI key configured — Generate still fills an expanded template. Add a key in{" "}
              <Link className="font-medium underline" to="/institute/settings?section=openai">
                Settings → OpenAI
              </Link>{" "}
              for AI drafts.
            </Alert>
          )}
          <TextArea
            label="Brief for AI (optional)"
            value={aiBrief}
            onChange={setAiBrief}
            hint="Mention courses sold, data you collect, refund windows, or local rules to include."
          />
          <Button type="button" variant="secondary" loading={aiDraft.isPending} onClick={() => aiDraft.mutate()}>
            {aiReady ? "Generate with AI" : "Generate template draft"}
          </Button>
        </fieldset>

        <fieldset className="space-y-3">
          <legend className="text-sm font-semibold text-slate-900">Policy content</legend>
          <TextArea label="Body HTML *" value={form.body_html} onChange={(v) => patch({ body_html: v })} hint="Use headings and paragraphs. Avoid scripts." />
          <TextArea label="Data retention note" value={form.retention_note} onChange={(v) => patch({ retention_note: v })} />
          <TextArea label="Complaint / grievance process" value={form.complaint_process} onChange={(v) => patch({ complaint_process: v })} />
        </fieldset>

        <fieldset className="space-y-3">
          <legend className="text-sm font-semibold text-slate-900">SEO & publishing</legend>
          <div className="grid gap-3 md:grid-cols-2">
            <TextInput label="SEO title" value={form.seo_title} onChange={(v) => patch({ seo_title: v })} />
            <div className="md:col-span-2">
              <TextArea label="SEO description" value={form.seo_description} onChange={(v) => patch({ seo_description: v })} />
            </div>
            <Toggle
              label="Published"
              checked={form.is_published}
              onChange={(v) => patch({ is_published: v })}
              hint="Draft pages stay hidden on the public site."
            />
            <div className="flex items-end">
              <Button type="button" size="sm" variant="secondary" onClick={() => setShowPreview(true)}>
                Preview page
              </Button>
            </div>
          </div>
        </fieldset>
      </div>

      {showPreview ? (
        <Modal
          open
          onClose={() => setShowPreview(false)}
          title={form.title || LEGAL_KEY_LABEL[key] || "Legal page"}
          size="xl"
          footer={<Button variant="secondary" onClick={() => setShowPreview(false)}>Close</Button>}
        >
          <div className="mb-3 space-y-1 text-xs text-slate-500">
            <p>
              Version {form.version || "—"}
              {form.effective_on ? ` · Effective ${form.effective_on}` : ""}
              {form.last_reviewed_on ? ` · Reviewed ${form.last_reviewed_on}` : ""}
            </p>
            {form.legal_entity_name ? <p>{form.legal_entity_name}</p> : null}
            {form.summary ? <p className="text-sm text-slate-700">{form.summary}</p> : null}
          </div>
          <div
            className="prose prose-sm max-w-none rounded-lg border border-slate-200 bg-slate-50 p-4 text-slate-800"
            dangerouslySetInnerHTML={{ __html: form.body_html || "<p>No content yet.</p>" }}
          />
        </Modal>
      ) : null}
    </CreateShell>
  );
}

export function InstituteLegalCreatePage() {
  return <LegalPageForm mode="create" />;
}

export function InstituteLegalEditPage() {
  const { pageKey } = useParams();
  if (!pageKey) return <Alert kind="error">Missing page key.</Alert>;
  return <LegalPageForm mode="edit" initialKey={pageKey} />;
}

/* ---------- Events ---------- */
const EVENTS_PAGE_SIZE = 20;

const EVENT_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  draft: "amber",
  published: "green",
  cancelled: "red",
  archived: "slate",
};

const EVENT_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "draft", label: "Draft" },
  { value: "published", label: "Published" },
  { value: "cancelled", label: "Cancelled" },
  { value: "archived", label: "Archived" },
];

export function InstituteEventsPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: EVENTS_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    return out;
  }, [search, status, page]);

  const list = useCampusPagedList("events", (query) => institute.campus.events(query), listQuery);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const publishedCount = items.filter((row) => {
    const key = String(row.status || (row.is_published ? "published" : "draft"));
    return key === "published";
  }).length;
  const draftCount = items.filter((row) => {
    const key = String(row.status || (row.is_published ? "published" : "draft"));
    return key === "draft";
  }).length;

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
      if (allOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  };

  const deleteMut = useMutation({
    mutationFn: (id: string) => institute.campus.deleteEvent(id),
    onSuccess: () => {
      toast.success("Event deleted.");
      setDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "events"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkMut = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteEvents(ids),
    onSuccess: (res) => {
      toast.success(`Deleted ${res.deleted} event(s).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "events"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Events"
        description="Job drives, workshops, and campus events on your site."
        actions={<ButtonLink to="/institute/events/new">Add event</ButtonLink>}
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
                <CalendarDays className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All events</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Eye className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Published here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{publishedCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Pencil className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Drafts here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{draftCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Event list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search events</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search title, summary, code…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={EVENT_STATUS_FILTERS} value={status} onChange={setStatus} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkMut.isPending} onClick={() => setConfirmBulk(true)}>
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<CalendarDays className="h-8 w-8" aria-hidden />} title="No events yet">
                    <p className="mb-4">Add a job drive, workshop, or campus event for your site.</p>
                    <ButtonLink to="/institute/events/new">Add event</ButtonLink>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No events match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[68rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-700 focus:ring-brand-500"
                              checked={allOnPageSelected}
                              onChange={togglePage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Event</th>
                          <th className="px-3 py-3">Code</th>
                          <th className="px-3 py-3">Type</th>
                          <th className="px-3 py-3">When</th>
                          <th className="px-3 py-3">Venue</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const title = String(row.title || "Untitled event").trim() || "Untitled event";
                          const code = String(row.event_code || "").trim();
                          const summary = String(row.summary || "").trim();
                          const eventType = String(row.event_type || row.category || "").trim();
                          const venue = String(row.venue || "").trim();
                          const cover = String(row.cover_url || "").trim();
                          const statusKey = String(row.status || (row.is_published ? "published" : "draft"));
                          const isSelected = selected.has(id);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(id)}
                                  aria-label={`Select ${title}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <div className="flex min-w-0 items-start gap-3">
                                  <div className="h-12 w-16 shrink-0 overflow-hidden rounded-lg bg-gradient-to-br from-brand-50 via-slate-50 to-slate-100 ring-1 ring-slate-200/80">
                                    {cover ? (
                                      <img src={cover} alt="" className="h-full w-full object-cover" loading="lazy" />
                                    ) : (
                                      <div className="flex h-full w-full items-center justify-center text-brand-700/70">
                                        <CalendarDays className="h-5 w-5" aria-hidden />
                                      </div>
                                    )}
                                  </div>
                                  <div className="min-w-0">
                                    <Link
                                      to={`/institute/events/${id}/edit`}
                                      className="font-medium text-slate-900 hover:text-brand-700"
                                    >
                                      {title}
                                    </Link>
                                    {summary ? (
                                      <p className="mt-0.5 line-clamp-1 text-xs text-slate-500">{summary}</p>
                                    ) : null}
                                  </div>
                                </div>
                              </td>
                              <td className="px-3 py-3">
                                {code ? (
                                  <span className="font-mono text-xs text-slate-700">{code}</span>
                                ) : (
                                  <span className="text-slate-400">—</span>
                                )}
                              </td>
                              <td className="px-3 py-3 text-slate-700">
                                {eventType ? prettyStatus(eventType) : "—"}
                              </td>
                              <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                                {row.starts_at ? formatDateTime(String(row.starts_at)) : "Unscheduled"}
                              </td>
                              <td className="px-3 py-3">
                                <p className="line-clamp-2 text-slate-700">{venue || "—"}</p>
                              </td>
                              <td className="px-3 py-3">
                                <Badge tone={EVENT_STATUS_TONE[statusKey] ?? "slate"}>
                                  {prettyStatus(statusKey)}
                                </Badge>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  <ButtonLink
                                    to={`/institute/events/${id}/edit`}
                                    size="sm"
                                    variant="secondary"
                                  >
                                    <Pencil className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Edit</span>
                                  </ButtonLink>
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    title={`Delete ${title}`}
                                    loading={deleteMut.isPending && deleteId === id}
                                    onClick={() => setDeleteId(id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Delete</span>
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
                    <Pagination page={page} pageSize={EVENTS_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete event?"
        message="This permanently removes the event from your campus site."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteId && deleteMut.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete events?"
        message={`Permanently delete ${selected.size} selected event(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkMut.isPending}
        onConfirm={() => bulkMut.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

export { EventWizard as InstituteEventCreatePage } from "./EventWizard";

export function InstituteEventEditPage() {
  const { id } = useParams();
  if (!id) return <Alert kind="error">Missing event id.</Alert>;
  return <EventWizard editId={id} />;
}

/* ---------- Analytics, referrals, attendance ---------- */
function analyticsNum(data: Record<string, unknown>, key: string): number {
  const value = Number(data[key] ?? 0);
  return Number.isFinite(value) ? value : 0;
}

function analyticsPct(part: number, whole: number): number {
  if (whole <= 0) return 0;
  return Math.min(100, Math.round((part / whole) * 100));
}

function AnalyticsBar({ value, tone = "brand" }: { value: number; tone?: "brand" | "amber" | "green" | "slate" }) {
  const fill =
    tone === "amber"
      ? "bg-amber-500"
      : tone === "green"
        ? "bg-emerald-500"
        : tone === "slate"
          ? "bg-slate-400"
          : "bg-brand-600";
  return (
    <div className="h-1.5 w-full max-w-[7rem] overflow-hidden rounded-full bg-slate-100">
      <div className={cx("h-full rounded-full transition-all", fill)} style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
    </div>
  );
}

type AnalyticsRow = {
  label: string;
  total: number;
  live: number;
  liveLabel: string;
  hint?: string;
  to: string;
  tone?: "brand" | "amber" | "green" | "slate";
};

function AnalyticsMetricTable({
  title,
  description,
  actionTo,
  actionLabel,
  rows,
}: {
  title: string;
  description: string;
  actionTo?: string;
  actionLabel?: string;
  rows: AnalyticsRow[];
}) {
  return (
    <section className="ax-inst-panel overflow-hidden">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
        <div>
          <h2 className="text-base font-semibold text-slate-900">{title}</h2>
          <p className="mt-0.5 text-sm text-slate-500">{description}</p>
        </div>
        {actionTo && actionLabel ? (
          <Link to={actionTo} className="text-sm font-medium text-brand-600 hover:text-brand-800">
            {actionLabel}
          </Link>
        ) : null}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[40rem] text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
              <th className="px-4 py-3 sm:px-5">Metric</th>
              <th className="px-3 py-3">Total</th>
              <th className="px-3 py-3">Live / ready</th>
              <th className="px-3 py-3">Coverage</th>
              <th className="px-4 py-3 text-right sm:px-5">Open</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((row) => {
              const pct = analyticsPct(row.live, row.total);
              return (
                <tr key={row.label} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3.5 sm:px-5">
                    <p className="font-medium text-slate-900">{row.label}</p>
                    {row.hint ? <p className="mt-0.5 text-xs text-slate-500">{row.hint}</p> : null}
                  </td>
                  <td className="px-3 py-3.5 tabular-nums text-slate-800">{row.total.toLocaleString()}</td>
                  <td className="px-3 py-3.5">
                    <p className="tabular-nums text-slate-800">{row.live.toLocaleString()}</p>
                    <p className="text-xs text-slate-500">{row.liveLabel}</p>
                  </td>
                  <td className="px-3 py-3.5">
                    <div className="flex items-center gap-2">
                      <AnalyticsBar value={pct} tone={row.tone || "brand"} />
                      <span className="tabular-nums text-xs text-slate-500">{pct}%</span>
                    </div>
                  </td>
                  <td className="px-4 py-3.5 text-right sm:px-5">
                    <ButtonLink to={row.to} size="sm" variant="secondary">
                      View
                      <ArrowRight className="ml-1.5 h-3.5 w-3.5" aria-hidden />
                    </ButtonLink>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function InstituteAnalyticsPage() {
  const q = useQuery({ queryKey: ["institute", "campus", "analytics"], queryFn: () => institute.campus.analytics() });
  const d = (q.data || {}) as Record<string, unknown>;

  const courses = analyticsNum(d, "courses");
  const coursesPublished = analyticsNum(d, "courses_published");
  const trainers = analyticsNum(d, "trainers");
  const trainersPublic = analyticsNum(d, "trainers_public");
  const blogPosts = analyticsNum(d, "blog_posts");
  const blogPublished = analyticsNum(d, "blog_published");
  const certificates = analyticsNum(d, "certificates");
  const socialPosts = analyticsNum(d, "social_posts");
  const socialDrafts = analyticsNum(d, "social_drafts");
  const socialLive = Math.max(0, socialPosts - socialDrafts);
  const events = analyticsNum(d, "events");
  const eventsPublished = analyticsNum(d, "events_published");
  const feesDue = analyticsNum(d, "fees_due");
  const feesPaid = analyticsNum(d, "fees_paid");
  const feesOverdue = analyticsNum(d, "fees_overdue");
  const feesDueCents = analyticsNum(d, "fees_due_cents");
  const contactRequests = analyticsNum(d, "contact_requests");
  const contactNew = analyticsNum(d, "contact_new");
  const studentsActive = analyticsNum(d, "students_active");
  const studentsInvited = analyticsNum(d, "students_invited");
  const liveClasses = analyticsNum(d, "live_classes");
  const assessments = analyticsNum(d, "assessments");
  const batches = analyticsNum(d, "batches");
  const enrollments = analyticsNum(d, "enrollments");
  const referrals = analyticsNum(d, "referrals");
  const referralsActive = analyticsNum(d, "referrals_active");
  const locations = analyticsNum(d, "locations");
  const mediaAssets = analyticsNum(d, "media_assets");
  const galleryPublic = analyticsNum(d, "gallery_public");

  const openFees = feesDue + feesOverdue;
  const studentsTotal = studentsActive + studentsInvited;
  const feesTotal = feesPaid + openFees;
  const publishReady = coursesPublished + trainersPublic + blogPublished + eventsPublished;

  const learningRows: AnalyticsRow[] = [
    {
      label: "Courses",
      total: courses,
      live: coursesPublished,
      liveLabel: "Published on site",
      hint: `${batches.toLocaleString()} batches · ${enrollments.toLocaleString()} enrollments`,
      to: "/institute/courses",
      tone: "brand",
    },
    {
      label: "Trainers",
      total: trainers,
      live: trainersPublic,
      liveLabel: "Public profiles",
      to: "/institute/trainers",
      tone: "brand",
    },
    {
      label: "Live classes",
      total: liveClasses,
      live: liveClasses,
      liveLabel: "Scheduled sessions",
      to: "/institute/live-classes",
      tone: "slate",
    },
    {
      label: "Assessments",
      total: assessments,
      live: assessments,
      liveLabel: "Tests in catalogue",
      to: "/institute/assessments",
      tone: "slate",
    },
    {
      label: "Certificates",
      total: certificates,
      live: certificates,
      liveLabel: "Issued",
      to: "/institute/certificates",
      tone: "green",
    },
  ];

  const growthRows: AnalyticsRow[] = [
    {
      label: "Blog",
      total: blogPosts,
      live: blogPublished,
      liveLabel: "Published posts",
      to: "/institute/cms/blog",
    },
    {
      label: "Social Studio",
      total: socialPosts,
      live: socialLive,
      liveLabel: "Non-draft posts",
      hint: `${socialDrafts.toLocaleString()} drafts`,
      to: "/institute/social",
      tone: "amber",
    },
    {
      label: "Events",
      total: events,
      live: eventsPublished,
      liveLabel: "Published events",
      to: "/institute/events",
      tone: "amber",
    },
    {
      label: "Referrals",
      total: referrals,
      live: referralsActive,
      liveLabel: "Active codes",
      to: "/institute/referrals",
    },
    {
      label: "Contact / enquiries",
      total: contactRequests,
      live: contactNew,
      liveLabel: "New / waiting",
      hint: "Promote leads in Enquiry CRM",
      to: "/institute/enquiries",
      tone: contactNew > 0 ? "amber" : "green",
    },
    {
      label: "Media library",
      total: mediaAssets,
      live: galleryPublic,
      liveLabel: "Public gallery",
      to: "/institute/media",
      tone: "slate",
    },
  ];

  const peopleRows: AnalyticsRow[] = [
    {
      label: "Students",
      total: studentsTotal,
      live: studentsActive,
      liveLabel: "Active roster",
      hint: `${studentsInvited.toLocaleString()} invited / pending`,
      to: "/institute/students",
      tone: "brand",
    },
    {
      label: "Fee records",
      total: feesTotal,
      live: feesPaid,
      liveLabel: "Paid",
      hint: `${feesDue.toLocaleString()} due · ${feesOverdue.toLocaleString()} overdue`,
      to: "/institute/fees",
      tone: openFees > 0 ? "amber" : "green",
    },
    {
      label: "Campus locations",
      total: locations,
      live: locations,
      liveLabel: "Listed locations",
      to: "/institute/locations",
      tone: "slate",
    },
  ];

  return (
    <>
      <PageHeader
        title="Analytics"
        description="Live snapshot of learning, growth, students, and fees across your campus."
        actions={
          <Button variant="secondary" size="sm" onClick={() => void q.refetch()} loading={q.isFetching}>
            Refresh
          </Button>
        }
      />

      {q.isLoading ? (
        <Spinner />
      ) : q.error ? (
        <Alert kind="error">{errorMessage(q.error)}</Alert>
      ) : (
        <div className="space-y-6">
          {(contactNew > 0 || feesOverdue > 0) && (
            <div className="space-y-3">
              {contactNew > 0 ? (
                <Alert kind="warning">
                  {contactNew.toLocaleString()} new enquir{contactNew === 1 ? "y" : "ies"} waiting.{" "}
                  <Link className="font-medium underline" to="/institute/enquiries">Open Enquiry CRM</Link>
                </Alert>
              ) : null}
              {feesOverdue > 0 ? (
                <Alert kind="warning">
                  {feesOverdue.toLocaleString()} overdue fee record{feesOverdue === 1 ? "" : "s"} ·{" "}
                  {formatMoney(feesDueCents, "INR")} outstanding.{" "}
                  <Link className="font-medium underline" to="/institute/fees">Review fees</Link>
                </Alert>
              ) : null}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Link to="/institute/students" className="ax-inst-panel block px-5 py-4 transition hover:ring-brand-200">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Users className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Active students</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{studentsActive.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">{studentsInvited.toLocaleString()} invited</p>
            </Link>
            <Link to="/institute/courses" className="ax-inst-panel block px-5 py-4 transition hover:ring-brand-200">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <BookOpen className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Published courses</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{coursesPublished.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">{courses.toLocaleString()} in catalogue</p>
            </Link>
            <Link to="/institute/enquiries" className="ax-inst-panel block px-5 py-4 transition hover:ring-brand-200">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Megaphone className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">New enquiries</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{contactNew.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">{contactRequests.toLocaleString()} total contacts</p>
            </Link>
            <Link to="/institute/fees" className="ax-inst-panel block px-5 py-4 transition hover:ring-brand-200">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <CreditCard className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Fees outstanding</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{formatMoney(feesDueCents, "INR")}</p>
              <p className="mt-1 text-sm text-slate-500">
                {openFees > 0 ? `${openFees.toLocaleString()} open records` : "All clear"}
              </p>
            </Link>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-brand-50/80 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-wrap items-end justify-between gap-3">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-700">Campus pulse</p>
                  <h2 className="mt-1 text-base font-semibold text-slate-900">Publish & payment health</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {publishReady.toLocaleString()} live public items · {feesPaid.toLocaleString()} fees paid ·{" "}
                    {locations.toLocaleString()} locations
                  </p>
                </div>
                {openFees > 0 ? (
                  <Badge tone="amber">{openFees.toLocaleString()} fees open</Badge>
                ) : (
                  <Badge tone="green">Fees clear</Badge>
                )}
              </div>
            </div>
            <div className="grid gap-px bg-slate-100 sm:grid-cols-2 xl:grid-cols-4">
              {[
                {
                  label: "Site catalogue live",
                  value: `${analyticsPct(coursesPublished + trainersPublic, Math.max(1, courses + trainers))}%`,
                  hint: `${coursesPublished + trainersPublic} of ${courses + trainers} courses & trainers`,
                },
                {
                  label: "Content published",
                  value: `${analyticsPct(blogPublished + eventsPublished, Math.max(1, blogPosts + events))}%`,
                  hint: `${blogPublished + eventsPublished} of ${blogPosts + events} blog & events`,
                },
                {
                  label: "Student activation",
                  value: `${analyticsPct(studentsActive, Math.max(1, studentsTotal))}%`,
                  hint: `${studentsActive} active of ${studentsTotal} seats`,
                },
                {
                  label: "Fee collection",
                  value: `${analyticsPct(feesPaid, Math.max(1, feesTotal))}%`,
                  hint: `${feesPaid} paid of ${feesTotal} fee records`,
                },
              ].map((item) => (
                <div key={item.label} className="bg-white px-5 py-4">
                  <p className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">{item.label}</p>
                  <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{item.value}</p>
                  <p className="mt-1 text-sm text-slate-500">{item.hint}</p>
                </div>
              ))}
            </div>
          </section>

          <AnalyticsMetricTable
            title="Learning & delivery"
            description="Courses, faculty, live sessions, tests, and certificates"
            actionTo="/institute/courses"
            actionLabel="Manage courses"
            rows={learningRows}
          />

          <AnalyticsMetricTable
            title="Growth & outreach"
            description="Blog, social, events, referrals, inbound, and media"
            actionTo="/institute/social"
            actionLabel="Open Social Studio"
            rows={growthRows}
          />

          <AnalyticsMetricTable
            title="Students & fees"
            description="Roster activation, payment health, and campus locations"
            actionTo="/institute/fees"
            actionLabel="Open fees"
            rows={peopleRows}
          />

          <nav aria-label="Analytics shortcuts" className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 px-4 py-3 sm:px-5">
              <h2 className="text-sm font-semibold text-slate-900">Jump to</h2>
            </div>
            <ul className="grid gap-px bg-slate-100 sm:grid-cols-2 lg:grid-cols-4">
              {[
                { to: "/institute", label: "Dashboard", icon: <Eye className="h-4 w-4" aria-hidden /> },
                { to: "/institute/students", label: "Students", icon: <Users className="h-4 w-4" aria-hidden /> },
                { to: "/institute/enquiries", label: "Enquiry CRM", icon: <Megaphone className="h-4 w-4" aria-hidden /> },
                { to: "/institute/locations", label: "Locations", icon: <MapPin className="h-4 w-4" aria-hidden /> },
                { to: "/institute/cms/blog", label: "Blog CMS", icon: <FileText className="h-4 w-4" aria-hidden /> },
                { to: "/institute/media", label: "Media", icon: <ImageIcon className="h-4 w-4" aria-hidden /> },
                { to: "/institute/referrals", label: "Referrals", icon: <Share2 className="h-4 w-4" aria-hidden /> },
                { to: "/institute/events", label: "Events", icon: <CalendarDays className="h-4 w-4" aria-hidden /> },
              ].map((item) => (
                <li key={item.to} className="bg-white">
                  <Link
                    to={item.to}
                    className="flex items-center justify-between gap-2 px-4 py-3 text-sm font-medium text-slate-700 transition hover:bg-brand-50/60 hover:text-brand-800"
                  >
                    <span className="inline-flex items-center gap-2">
                      <span className="text-brand-700">{item.icon}</span>
                      {item.label}
                    </span>
                    <ArrowRight className="h-3.5 w-3.5 text-slate-300" aria-hidden />
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </div>
      )}
    </>
  );
}

const REFERRALS_PAGE_SIZE = 20;

const REFERRAL_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "active", label: "Active" },
  { value: "inactive", label: "Inactive" },
];

export function InstituteReferralsPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({ code: "", label: "", partner_name: "" });

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: REFERRALS_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    return out;
  }, [search, status, page]);

  const list = useCampusPagedList("referrals", (query) => institute.campus.referrals(query), listQuery);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const activeCount = items.filter((row) => Boolean(row.is_active)).length;
  const usesOnPage = items.reduce((sum, row) => sum + Number(row.uses || 0), 0);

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
      if (allOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  };

  function resetForm() {
    setForm({ code: "", label: "", partner_name: "" });
  }

  const create = useMutation({
    mutationFn: () =>
      institute.campus.createReferral({
        code: form.code.trim() || undefined,
        label: form.label.trim() || undefined,
        partner_name: form.partner_name.trim() || undefined,
      }),
    onSuccess: (row) => {
      toast.success(`Referral ${String(row.code || "")} created.`);
      resetForm();
      setCreateOpen(false);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "referrals"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => institute.campus.deleteReferral(id),
    onSuccess: () => {
      toast.success("Referral deleted.");
      setDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "referrals"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkMut = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteReferrals(ids),
    onSuccess: (res) => {
      toast.success(`Deleted ${res.deleted} referral(s).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "referrals"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  async function copyCode(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      toast.success("Code copied.");
    } catch {
      toast.error("Could not copy code.");
    }
  }

  return (
    <>
      <PageHeader
        title="Referrals"
        description="Partner and campaign referral codes for your campus."
        actions={
          <Button onClick={() => { resetForm(); setCreateOpen(true); }}>
            <Plus className="h-4 w-4" aria-hidden /> Create referral
          </Button>
        }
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
                <Share2 className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All referrals</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Eye className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Active here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{activeCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Users className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Uses here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{usesOnPage.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Referral list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search referrals</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search code, label, partner…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={REFERRAL_STATUS_FILTERS} value={status} onChange={setStatus} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkMut.isPending} onClick={() => setConfirmBulk(true)}>
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<Share2 className="h-8 w-8" aria-hidden />} title="No referral codes yet">
                    <p className="mb-4">Create a partner or campaign code to start tracking referrals.</p>
                    <Button onClick={() => { resetForm(); setCreateOpen(true); }}>
                      <Plus className="h-4 w-4" aria-hidden /> Create referral
                    </Button>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No referrals match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[56rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allOnPageSelected}
                              onChange={togglePage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Code</th>
                          <th className="px-3 py-3">Label</th>
                          <th className="px-3 py-3">Partner</th>
                          <th className="px-3 py-3">Uses</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const code = String(row.code || "").trim();
                          const label = String(row.label || "").trim();
                          const partner = String(row.partner_name || "").trim();
                          const uses = Number(row.uses || 0);
                          const active = Boolean(row.is_active);
                          const isSelected = selected.has(id);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(id)}
                                  aria-label={`Select ${code || "referral"}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                {code ? (
                                  <code className="rounded bg-slate-50 px-2 py-1 font-mono text-xs text-sky-800 ring-1 ring-slate-200/80">
                                    {code}
                                  </code>
                                ) : (
                                  <span className="text-slate-400">—</span>
                                )}
                              </td>
                              <td className="px-3 py-3 text-slate-800">{label || "—"}</td>
                              <td className="px-3 py-3 text-slate-700">{partner || "—"}</td>
                              <td className="px-3 py-3 tabular-nums text-slate-800">{uses.toLocaleString()}</td>
                              <td className="px-3 py-3">
                                <Badge tone={active ? "green" : "amber"}>{active ? "Active" : "Inactive"}</Badge>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  {code ? (
                                    <Button size="sm" variant="secondary" onClick={() => void copyCode(code)}>
                                      Copy
                                    </Button>
                                  ) : null}
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    title={`Delete ${code || "referral"}`}
                                    loading={deleteMut.isPending && deleteId === id}
                                    onClick={() => setDeleteId(id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Delete</span>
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
                    <Pagination page={page} pageSize={REFERRALS_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create referral"
        footer={
          <>
            <Button variant="secondary" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button loading={create.isPending} onClick={() => create.mutate()}>
              Create referral
            </Button>
          </>
        }
      >
        <div className="grid gap-3 sm:grid-cols-2">
          <TextInput
            label="Code (optional)"
            value={form.code}
            onChange={(v) => setForm((f) => ({ ...f, code: v }))}
            hint="Auto-generated if empty"
          />
          <TextInput
            label="Label"
            value={form.label}
            onChange={(v) => setForm((f) => ({ ...f, label: v }))}
          />
          <div className="sm:col-span-2">
            <TextInput
              label="Partner name"
              value={form.partner_name}
              onChange={(v) => setForm((f) => ({ ...f, partner_name: v }))}
            />
          </div>
        </div>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete referral?"
        message="This permanently removes the referral code."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteId && deleteMut.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete referrals?"
        message={`Permanently delete ${selected.size} selected referral(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkMut.isPending}
        onConfirm={() => bulkMut.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

const ATTENDANCE_PAGE_SIZE = 20;

const ATTENDANCE_FILTERS = [
  { value: "all", label: "All" },
  { value: "present", label: "Present" },
  { value: "absent", label: "Absent" },
];

export function InstituteAttendancePage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [presentFilter, setPresentFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const [batchId, setBatchId] = useState("");
  const [userId, setUserId] = useState("");
  const [sessionDate, setSessionDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [present, setPresent] = useState(true);
  const [note, setNote] = useState("");

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, presentFilter]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: ATTENDANCE_PAGE_SIZE };
    if (search) out.q = search;
    if (presentFilter !== "all") out.present = presentFilter;
    return out;
  }, [search, presentFilter, page]);

  const list = useCampusPagedList("attendance", (query) => institute.campus.attendance({
    q: query.q,
    present: query.present ? String(query.present) : undefined,
    page: query.page,
    page_size: query.page_size,
  }), listQuery);

  const batches = useQuery({
    queryKey: ["institute", "campus", "batches", "attendance-picker"],
    queryFn: () => institute.campus.batches(),
    enabled: addOpen,
  });
  const students = useQuery({
    queryKey: ["institute", "students", "attendance-picker", batchId],
    queryFn: () => institute.students({ page: 1, page_size: 100, status: "active" }),
    enabled: addOpen,
  });

  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const presentCount = items.filter((row) => Boolean(row.present)).length;
  const absentCount = items.filter((row) => !Boolean(row.present)).length;

  const batchOptions = useMemo(() => {
    const rows = batches.data?.items ?? [];
    return [
      { value: "", label: "Choose a batch" },
      ...rows.map((row) => ({
        value: String(row.id || ""),
        label: String(row.name || "Untitled batch"),
      })),
    ];
  }, [batches.data]);

  const studentOptions = useMemo(() => {
    const rows = students.data?.items ?? [];
    return [
      { value: "", label: "Choose a student" },
      ...rows.map((row) => {
        const name = String(row.candidate_name || "").trim();
        const email = String(row.candidate_email || "").trim();
        const uid = String(row.student_user_id || "").trim();
        return {
          value: uid,
          label: name ? `${name}${email ? ` · ${email}` : ""}` : (email || uid || "Student"),
        };
      }).filter((row) => row.value),
    ];
  }, [students.data]);

  function resetForm() {
    setBatchId("");
    setUserId("");
    setSessionDate(new Date().toISOString().slice(0, 10));
    setPresent(true);
    setNote("");
  }

  function openAdd() {
    resetForm();
    setAddOpen(true);
  }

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
      if (allOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  };

  const save = useMutation({
    mutationFn: () =>
      institute.campus.markAttendance({
        batch_id: batchId.trim(),
        user_id: userId.trim(),
        session_date: sessionDate,
        present,
        note: note.trim() || undefined,
      }),
    onSuccess: () => {
      toast.success("Attendance recorded.");
      setAddOpen(false);
      resetForm();
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "attendance"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => institute.campus.deleteAttendance(id),
    onSuccess: () => {
      toast.success("Attendance removed.");
      setDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "attendance"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkMut = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteAttendance(ids),
    onSuccess: (res) => {
      toast.success(`Removed ${res.deleted} attendance record(s).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "attendance"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const canSave = Boolean(batchId.trim() && userId.trim() && sessionDate);

  return (
    <>
      <PageHeader
        title="Attendance"
        description="Mark session attendance for a batch and student."
        actions={
          <Button onClick={openAdd}>
            <Plus className="h-4 w-4" aria-hidden /> Add attendance
          </Button>
        }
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
                <ClipboardCheck className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Records</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Users className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Present here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{presentCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <UserRound className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Absent here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{absentCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Attendance list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search attendance</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search student, batch, date, note…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={ATTENDANCE_FILTERS} value={presentFilter} onChange={setPresentFilter} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkMut.isPending} onClick={() => setConfirmBulk(true)}>
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<ClipboardCheck className="h-8 w-8" aria-hidden />} title="No attendance yet">
                    <p className="mb-4">Mark the first session for a batch student.</p>
                    <Button onClick={openAdd}>
                      <Plus className="h-4 w-4" aria-hidden /> Add attendance
                    </Button>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No attendance matches your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[60rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allOnPageSelected}
                              onChange={togglePage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Student</th>
                          <th className="px-3 py-3">Batch</th>
                          <th className="px-3 py-3">Session</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-3 py-3">Note</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const studentName = String(row.student_name || "Student").trim() || "Student";
                          const studentEmail = String(row.student_email || "").trim();
                          const batchName = String(row.batch_name || "—").trim() || "—";
                          const session = String(row.session_date || "");
                          const isPresent = Boolean(row.present);
                          const rowNote = String(row.note || "").trim();
                          const isSelected = selected.has(id);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(id)}
                                  aria-label={`Select ${studentName}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <p className="font-medium text-slate-900">{studentName}</p>
                                {studentEmail ? <p className="mt-0.5 text-xs text-slate-500">{studentEmail}</p> : null}
                              </td>
                              <td className="px-3 py-3 text-slate-700">{batchName}</td>
                              <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                                {session ? formatDate(session) : "—"}
                              </td>
                              <td className="px-3 py-3">
                                <Badge tone={isPresent ? "green" : "red"}>
                                  {isPresent ? "Present" : "Absent"}
                                </Badge>
                              </td>
                              <td className="px-3 py-3 text-slate-600">
                                {rowNote ? (
                                  <span className="line-clamp-2" title={rowNote}>{rowNote}</span>
                                ) : (
                                  <span className="text-slate-400">—</span>
                                )}
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    title="Delete attendance"
                                    loading={deleteMut.isPending && deleteId === id}
                                    onClick={() => setDeleteId(id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Delete</span>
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
                    <Pagination page={page} pageSize={ATTENDANCE_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <Modal
        open={addOpen}
        onClose={() => { if (!save.isPending) setAddOpen(false); }}
        title="Add attendance"
        size="lg"
        footer={
          <>
            <Button variant="secondary" onClick={() => setAddOpen(false)} disabled={save.isPending}>Cancel</Button>
            <Button
              onClick={() => save.mutate()}
              loading={save.isPending}
              disabled={!canSave}
            >
              Save attendance
            </Button>
          </>
        }
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <Select
            label="Batch"
            value={batchId}
            onChange={(value) => {
              setBatchId(value);
              setUserId("");
            }}
            options={batchOptions}
            required
            hint={batches.isLoading ? "Loading batches…" : undefined}
          />
          <Select
            label="Student"
            value={userId}
            onChange={setUserId}
            options={studentOptions}
            required
            hint={students.isLoading ? "Loading students…" : undefined}
          />
          <TextInput label="Session date" type="date" value={sessionDate} onChange={setSessionDate} required />
          <div className="flex items-end pb-1">
            <Toggle label="Present" checked={present} onChange={setPresent} hint="Turn off to mark absent." />
          </div>
          <div className="sm:col-span-2">
            <TextArea label="Note (optional)" value={note} onChange={setNote} rows={3} placeholder="Late arrival, makeup class…" />
          </div>
        </div>
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete attendance?"
        message="This permanently removes the attendance record."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteId && deleteMut.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete selected attendance?"
        message={`Permanently delete ${selected.size} selected record(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkMut.isPending}
        onConfirm={() => bulkMut.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

/* ---------- Locations ---------- */
const LOCATIONS_PAGE_SIZE = 20;

const LOCATION_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  active: "green",
  inactive: "amber",
  archived: "slate",
};

const LOCATION_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "active", label: "Active" },
  { value: "inactive", label: "Inactive" },
  { value: "archived", label: "Archived" },
];

export function InstituteLocationsPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: LOCATIONS_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    return out;
  }, [search, status, page]);

  const list = useCampusPagedList("locations", (query) => institute.campus.locations(query), listQuery);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const activeCount = items.filter((row) => String(row.status || "active") === "active").length;
  const primaryCount = items.filter((row) => Boolean(row.is_primary)).length;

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
      if (allOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  };

  const deleteMut = useMutation({
    mutationFn: (id: string) => institute.campus.deleteLocation(id),
    onSuccess: () => {
      toast.success("Location deleted.");
      setDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "locations"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkMut = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteLocations(ids),
    onSuccess: (res) => {
      toast.success(`Deleted ${res.deleted} location(s).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "locations"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Locations"
        description="Multi-branch (Commerce). Free/Learning/Growth stay at 1 location."
        actions={<ButtonLink to="/institute/locations/new">Add location</ButtonLink>}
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
                <MapPin className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All locations</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Eye className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Active here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{activeCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <MapPin className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Primary here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{primaryCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Location list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search locations</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search name, city, phone…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={LOCATION_STATUS_FILTERS} value={status} onChange={setStatus} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkMut.isPending} onClick={() => setConfirmBulk(true)}>
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<MapPin className="h-8 w-8" aria-hidden />} title="No locations yet">
                    <p className="mb-4">Add your campus branch or studio address.</p>
                    <ButtonLink to="/institute/locations/new">Add location</ButtonLink>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No locations match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[64rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allOnPageSelected}
                              onChange={togglePage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Location</th>
                          <th className="px-3 py-3">City / state</th>
                          <th className="px-3 py-3">Postal</th>
                          <th className="px-3 py-3">Phone</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const name = String(row.name || "Untitled location").trim() || "Untitled location";
                          const address = String(row.address_line || "").trim();
                          const city = String(row.city || "").trim();
                          const state = String(row.state || "").trim();
                          const postal = String(row.postal_code || "").trim();
                          const phone = String(row.phone || "").trim();
                          const hostname = String(row.hostname || "").trim();
                          const statusKey = String(row.status || "active");
                          const isPrimary = Boolean(row.is_primary);
                          const isSelected = selected.has(id);
                          const cityState = [city, state].filter(Boolean).join(", ");
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(id)}
                                  aria-label={`Select ${name}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <div className="min-w-0">
                                  <Link
                                    to={`/institute/locations/${id}/edit`}
                                    className="font-medium text-slate-900 hover:text-brand-700"
                                  >
                                    {name}
                                  </Link>
                                  <div className="mt-1 flex flex-wrap gap-1.5">
                                    {isPrimary ? <Badge tone="brand">Primary</Badge> : null}
                                    {hostname ? <Badge tone="slate">{hostname}</Badge> : null}
                                  </div>
                                  {address ? (
                                    <p className="mt-1 line-clamp-1 text-xs text-slate-500">{address}</p>
                                  ) : null}
                                </div>
                              </td>
                              <td className="px-3 py-3 text-slate-700">{cityState || "—"}</td>
                              <td className="px-3 py-3 tabular-nums text-slate-700">{postal || "—"}</td>
                              <td className="px-3 py-3 text-slate-700">{phone || "—"}</td>
                              <td className="px-3 py-3">
                                <Badge tone={LOCATION_STATUS_TONE[statusKey] ?? "slate"}>
                                  {prettyStatus(statusKey)}
                                </Badge>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  <ButtonLink
                                    to={`/institute/locations/${id}/edit`}
                                    size="sm"
                                    variant="secondary"
                                  >
                                    <Pencil className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Edit</span>
                                  </ButtonLink>
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    title={`Delete ${name}`}
                                    loading={deleteMut.isPending && deleteId === id}
                                    onClick={() => setDeleteId(id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Delete</span>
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
                    <Pagination page={page} pageSize={LOCATIONS_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete location?"
        message="This permanently removes the location from your campus."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteId && deleteMut.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete locations?"
        message={`Permanently delete ${selected.size} selected location(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkMut.isPending}
        onConfirm={() => bulkMut.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

function LocationForm({ editId }: { editId?: string } = {}) {
  const toast = useToast();
  const nav = useNavigate();
  const hydratedRef = useRef(false);
  const [form, setForm] = useState({
    name: "",
    address_line: "",
    city: "",
    state: "",
    postal_code: "",
    phone: "",
    hostname: "",
    is_primary: false,
    status: "active",
  });
  const locationQ = useQuery({
    queryKey: ["campus", "location", editId],
    queryFn: async () => {
      try {
        return await institute.campus.getLocation(String(editId));
      } catch {
        const { items } = await institute.campus.locations();
        const found = items.find((r) => String(r.id) === editId);
        if (!found) throw new Error("Location not found.");
        return found;
      }
    },
    enabled: Boolean(editId),
  });
  useEffect(() => {
    if (!editId || !locationQ.data || hydratedRef.current) return;
    const r = locationQ.data;
    hydratedRef.current = true;
    setForm({
      name: String(r.name || ""),
      address_line: String(r.address_line || ""),
      city: String(r.city || ""),
      state: String(r.state || ""),
      postal_code: String(r.postal_code || ""),
      phone: String(r.phone || ""),
      hostname: String(r.hostname || ""),
      is_primary: Boolean(r.is_primary),
      status: String(r.status || "active"),
    });
  }, [editId, locationQ.data]);
  const save = useMutation({
    mutationFn: () => institute.campus.saveLocation(form, editId),
    onSuccess: () => {
      toast.success(editId ? "Location updated." : "Location created.");
      nav("/institute/locations");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  if (editId && locationQ.isLoading) return <Spinner />;
  if (editId && locationQ.error) return <Alert kind="error">{errorMessage(locationQ.error)}</Alert>;
  return (
    <CreateShell
      title={editId ? "Edit location" : "Add location"}
      description="Branch details for multi-location campuses (Commerce)."
      backTo="/institute/locations"
      onSave={() => save.mutate()}
      saving={save.isPending}
      disabled={!form.name.trim()}
    >
      <div className="grid gap-3 md:grid-cols-2">
        <TextInput label="Branch name" value={form.name} onChange={(v) => setForm((f) => ({ ...f, name: v }))} />
        <Select
          label="Status"
          value={form.status}
          onChange={(v) => setForm((f) => ({ ...f, status: v }))}
          options={[
            { value: "active", label: "Active" },
            { value: "inactive", label: "Inactive" },
            { value: "archived", label: "Archived" },
          ]}
        />
        <div className="md:col-span-2">
          <TextInput
            label="Street address"
            value={form.address_line}
            onChange={(v) => setForm((f) => ({ ...f, address_line: v }))}
          />
        </div>
        <TextInput label="City" value={form.city} onChange={(v) => setForm((f) => ({ ...f, city: v }))} />
        <TextInput label="State / province" value={form.state} onChange={(v) => setForm((f) => ({ ...f, state: v }))} />
        <TextInput
          label="Postal / PIN code"
          value={form.postal_code}
          onChange={(v) => setForm((f) => ({ ...f, postal_code: v }))}
        />
        <TextInput label="Phone" value={form.phone} onChange={(v) => setForm((f) => ({ ...f, phone: v }))} />
        <div className="md:col-span-2">
          <TextInput
            label="Branch hostname (optional)"
            value={form.hostname}
            onChange={(v) => setForm((f) => ({ ...f, hostname: v }))}
            hint="e.g. hyderabad.yourcampus.com — used when routing a branch site."
          />
        </div>
        <div className="md:col-span-2">
          <Toggle
            label="Primary branch"
            checked={form.is_primary}
            onChange={(v) => setForm((f) => ({ ...f, is_primary: v }))}
            hint="Shown as the main campus location. Only one branch can be primary."
          />
        </div>
      </div>
    </CreateShell>
  );
}

export function InstituteLocationCreatePage() {
  return <LocationForm />;
}

export function InstituteLocationEditPage() {
  const { id } = useParams();
  if (!id) return <Alert kind="error">Missing location id.</Alert>;
  return <LocationForm editId={id} />;
}

/* ---------- Fees ---------- */
const FEES_PAGE_SIZE = 20;

const FEE_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  due: "amber",
  overdue: "red",
  paid: "green",
  cancelled: "slate",
  refunded: "blue",
};

const FEE_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "due", label: "Due" },
  { value: "overdue", label: "Overdue" },
  { value: "paid", label: "Paid" },
  { value: "cancelled", label: "Cancelled" },
  { value: "refunded", label: "Refunded" },
];

export function InstituteFeesPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [refundId, setRefundId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [payLinkId, setPayLinkId] = useState<string | null>(null);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: FEES_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    return out;
  }, [search, status, page]);

  const list = useCampusPagedList("student-fees", (query) => institute.campus.studentFees(query), listQuery);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const dueCount = items.filter((row) => ["due", "overdue"].includes(String(row.status || ""))).length;
  const paidCount = items.filter((row) => String(row.status || "") === "paid").length;
  const openCents = items
    .filter((row) => ["due", "overdue"].includes(String(row.status || "")))
    .reduce((sum, row) => sum + Number(row.amount_cents || 0), 0);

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
      if (allOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  };

  const payLink = useMutation({
    mutationFn: (id: string) => institute.campus.feePayLink(id),
    onSuccess: (res) => {
      const url = String((res as { payment_url?: string }).payment_url || "").trim();
      if (url) {
        window.open(url, "_blank", "noopener,noreferrer");
        toast.success("Pay link opened.");
      } else {
        toast.success("Pay link ready.");
      }
      setPayLinkId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "student-fees"] });
    },
    onError: (e) => {
      setPayLinkId(null);
      toast.error(errorMessage(e));
    },
  });

  const refundMut = useMutation({
    mutationFn: (id: string) => institute.campus.refundFee(id, { refund_note: "Institute refund" }),
    onSuccess: () => {
      toast.success("Refund recorded.");
      setRefundId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "student-fees"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkCancel = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkCancelFees(ids),
    onSuccess: (res) => {
      toast.success(`Cancelled ${res.cancelled} fee(s)${res.skipped ? ` · ${res.skipped} skipped` : ""}.`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "student-fees"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Payments"
        description="Student dues, pay links, and refunds. Course charges are set when you add or edit a course."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/settings?section=payments" variant="secondary">
              Payment settings
            </ButtonLink>
            <ButtonLink to="/institute/courses/new">Add course</ButtonLink>
          </div>
        }
      />
      <p className="mb-4 text-sm text-slate-600">
        Course pricing lives on each course (Fees tab). Gateway:{" "}
        <Link className="font-medium text-sky-700 hover:underline" to="/institute/settings?section=payments">
          Settings → Payments
        </Link>
        {" · "}
        <Link className="font-medium text-sky-700 hover:underline" to="/institute/courses">
          Courses
        </Link>
      </p>

      {list.isLoading && !list.data ? (
        <Spinner />
      ) : list.error ? (
        <Alert kind="error">{errorMessage(list.error)}</Alert>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <CreditCard className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All student fees</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Eye className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Open here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{dueCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">{formatMoney(openCents, "INR")} on this page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <ClipboardCheck className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Paid here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{paidCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Fee list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search fees</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search student, course, or fee label…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={FEE_STATUS_FILTERS} value={status} onChange={setStatus} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkCancel.isPending} onClick={() => setConfirmBulk(true)}>
                  Cancel unpaid
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<CreditCard className="h-8 w-8" aria-hidden />} title="No student fees yet">
                    <p className="mb-4">Fees appear when students register for paid courses or you create dues.</p>
                    <ButtonLink to="/institute/courses">Open courses</ButtonLink>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No fees match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[68rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allOnPageSelected}
                              onChange={togglePage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Fee</th>
                          <th className="px-3 py-3">Student</th>
                          <th className="px-3 py-3">Amount</th>
                          <th className="px-3 py-3">Due</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const label = String(row.label || "Fee").trim() || "Fee";
                          const student = String(row.student_name || "Student").trim() || "Student";
                          const email = String(row.student_email || "").trim();
                          const course = String(row.course_title || "").trim();
                          const amount = Number(row.amount_cents || 0);
                          const currency = String(row.currency || "INR");
                          const statusKey = String(row.status || "due");
                          const isSelected = selected.has(id);
                          const canPay = statusKey === "due" || statusKey === "overdue";
                          const canRefund = statusKey === "paid" || statusKey === "due" || statusKey === "overdue";
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(id)}
                                  aria-label={`Select ${label}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <p className="font-medium text-slate-900">{label}</p>
                                {course ? <p className="mt-0.5 text-xs text-slate-500">{course}</p> : null}
                              </td>
                              <td className="px-3 py-3">
                                <p className="text-slate-900">{student}</p>
                                {email ? <p className="mt-0.5 text-xs text-slate-500">{email}</p> : null}
                              </td>
                              <td className="px-3 py-3 whitespace-nowrap tabular-nums text-slate-800">
                                {formatMoney(amount, currency)}
                                {Number(row.refunded_cents || 0) > 0 ? (
                                  <p className="mt-0.5 text-xs text-slate-500">
                                    Refunded {formatMoney(Number(row.refunded_cents || 0), currency)}
                                  </p>
                                ) : null}
                              </td>
                              <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                                {row.due_at ? formatDate(String(row.due_at)) : "—"}
                                {row.paid_at ? (
                                  <p className="mt-0.5 text-xs text-slate-500">Paid {formatDate(String(row.paid_at))}</p>
                                ) : null}
                              </td>
                              <td className="px-3 py-3">
                                <Badge tone={FEE_STATUS_TONE[statusKey] ?? "slate"}>
                                  {prettyStatus(statusKey)}
                                </Badge>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  {canPay ? (
                                    <Button
                                      size="sm"
                                      loading={payLink.isPending && payLinkId === id}
                                      onClick={() => {
                                        setPayLinkId(id);
                                        payLink.mutate(id);
                                      }}
                                    >
                                      Pay link
                                    </Button>
                                  ) : null}
                                  {canRefund ? (
                                    <Button
                                      size="sm"
                                      variant="secondary"
                                      onClick={() => setRefundId(id)}
                                    >
                                      Refund
                                    </Button>
                                  ) : null}
                                </div>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
                    <Pagination page={page} pageSize={FEES_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(refundId)}
        title="Record refund?"
        message="This marks the fee as refunded in campus records. Gateway refunds still happen in your Razorpay dashboard when needed."
        confirmLabel="Record refund"
        danger
        loading={refundMut.isPending}
        onConfirm={() => refundId && refundMut.mutate(refundId)}
        onClose={() => setRefundId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Cancel unpaid fees?"
        message={`Cancel unpaid dues for ${selected.size} selected fee(s)? Paid and refunded rows are skipped.`}
        confirmLabel="Cancel unpaid"
        danger
        loading={bulkCancel.isPending}
        onConfirm={() => bulkCancel.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

/* ---------- Parents & docs ---------- */
const DOCS_PAGE_SIZE = 20;
const PARENTS_PAGE_SIZE = 20;

const DOC_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  active: "green",
  archived: "slate",
  expired: "amber",
  revoked: "red",
};

const DOC_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "active", label: "Active" },
  { value: "archived", label: "Archived" },
  { value: "expired", label: "Expired" },
];

const PARENT_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "active", label: "Active" },
  { value: "inactive", label: "Inactive" },
  { value: "revoked", label: "Revoked" },
];

export function InstituteParentsDocsPage() {
  const toast = useToast();
  const qc = useQueryClient();

  const [docQRaw, setDocQRaw] = useState("");
  const docSearch = useDebounced(docQRaw.trim(), 300);
  const [docStatus, setDocStatus] = useState("all");
  const [docPage, setDocPage] = useState(1);
  const [docSelected, setDocSelected] = useState<Set<string>>(new Set());
  const [docDeleteId, setDocDeleteId] = useState<string | null>(null);
  const [docConfirmBulk, setDocConfirmBulk] = useState(false);

  const [parentQRaw, setParentQRaw] = useState("");
  const parentSearch = useDebounced(parentQRaw.trim(), 300);
  const [parentStatus, setParentStatus] = useState("all");
  const [parentPage, setParentPage] = useState(1);
  const [parentSelected, setParentSelected] = useState<Set<string>>(new Set());
  const [parentDeleteId, setParentDeleteId] = useState<string | null>(null);
  const [parentConfirmBulk, setParentConfirmBulk] = useState(false);

  useEffect(() => {
    setDocPage(1);
    setDocSelected(new Set());
  }, [docSearch, docStatus]);

  useEffect(() => {
    setParentPage(1);
    setParentSelected(new Set());
  }, [parentSearch, parentStatus]);

  const docQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page: docPage, page_size: DOCS_PAGE_SIZE };
    if (docSearch) out.q = docSearch;
    if (docStatus !== "all") out.status = docStatus;
    return out;
  }, [docSearch, docStatus, docPage]);

  const parentQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page: parentPage, page_size: PARENTS_PAGE_SIZE };
    if (parentSearch) out.q = parentSearch;
    if (parentStatus !== "all") out.status = parentStatus;
    return out;
  }, [parentSearch, parentStatus, parentPage]);

  const docs = useCampusPagedList("documents", (query) => institute.campus.documents(query), docQuery);
  const parents = useCampusPagedList("parent-links", (query) => institute.campus.parentLinks(query), parentQuery);

  const docItems = docs.data?.items ?? [];
  const docTotal = Number(docs.data?.total ?? docItems.length);
  const docIds = docItems.map((row) => String(row.id || "")).filter(Boolean);
  const allDocsSelected = docIds.length > 0 && docIds.every((id) => docSelected.has(id));
  const docActive = docItems.filter((row) => String(row.status || "") === "active").length;
  const docShared = docItems.filter((row) => Boolean(row.shared_with_parent)).length;

  const parentItems = parents.data?.items ?? [];
  const parentTotal = Number(parents.data?.total ?? parentItems.length);
  const parentIds = parentItems.map((row) => String(row.id || "")).filter(Boolean);
  const allParentsSelected = parentIds.length > 0 && parentIds.every((id) => parentSelected.has(id));
  const parentActive = parentItems.filter((row) => String(row.status || "") === "active").length;

  const toggleDoc = (id: string) => {
    setDocSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };
  const toggleDocPage = () => {
    setDocSelected((prev) => {
      const next = new Set(prev);
      if (allDocsSelected) for (const id of docIds) next.delete(id);
      else for (const id of docIds) next.add(id);
      return next;
    });
  };

  const toggleParent = (id: string) => {
    setParentSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };
  const toggleParentPage = () => {
    setParentSelected((prev) => {
      const next = new Set(prev);
      if (allParentsSelected) for (const id of parentIds) next.delete(id);
      else for (const id of parentIds) next.add(id);
      return next;
    });
  };

  const deleteDoc = useMutation({
    mutationFn: (id: string) => institute.campus.deleteDocument(id),
    onSuccess: () => {
      toast.success("Document deleted.");
      setDocDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "documents"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkDeleteDocs = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteDocuments(ids),
    onSuccess: (res) => {
      toast.success(`Deleted ${res.deleted} document(s).`);
      setDocConfirmBulk(false);
      setDocSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "documents"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const deleteParent = useMutation({
    mutationFn: (id: string) => institute.campus.deleteParentLink(id),
    onSuccess: () => {
      toast.success("Parent link deleted.");
      setParentDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "parent-links"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkDeleteParents = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteParentLinks(ids),
    onSuccess: (res) => {
      toast.success(`Deleted ${res.deleted} parent link(s).`);
      setParentConfirmBulk(false);
      setParentSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "parent-links"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  async function copyToken(token: string) {
    try {
      await navigator.clipboard.writeText(token);
      toast.success("Access token copied.");
    } catch {
      toast.error("Could not copy token.");
    }
  }

  const loading = (docs.isLoading && !docs.data) || (parents.isLoading && !parents.data);
  const error = docs.error || parents.error;

  return (
    <>
      <PageHeader
        title="Parents & documents"
        description="Commerce vault and parent portal access tokens."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/parents-docs/new-document">Add document</ButtonLink>
            <ButtonLink to="/institute/parents-docs/new-parent" variant="secondary">
              Add parent link
            </ButtonLink>
          </div>
        }
      />

      {loading ? (
        <Spinner />
      ) : error ? (
        <Alert kind="error">{errorMessage(error)}</Alert>
      ) : (
        <div className="space-y-8">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <FileText className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Documents</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{docTotal.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">{docActive.toLocaleString()} active on this page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Users className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Parent links</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{parentTotal.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">{parentActive.toLocaleString()} active on this page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Share2 className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Shared with parents</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{docShared.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Documents on this page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Document vault</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {docTotal.toLocaleString()} total · page {docPage}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search documents</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={docQRaw}
                    onChange={(e) => setDocQRaw(e.target.value)}
                    placeholder="Search title, type, student…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={DOC_STATUS_FILTERS} value={docStatus} onChange={setDocStatus} />
              </div>
            </div>

            {docSelected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{docSelected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkDeleteDocs.isPending} onClick={() => setDocConfirmBulk(true)}>
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setDocSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!docTotal && !docs.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<FileText className="h-8 w-8" aria-hidden />} title="No documents yet">
                    <p className="mb-4">Upload ID proofs, marksheets, and other student files.</p>
                    <ButtonLink to="/institute/parents-docs/new-document">Add document</ButtonLink>
                  </EmptyState>
                </div>
              ) : !docItems.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No documents match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[64rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allDocsSelected}
                              onChange={toggleDocPage}
                              aria-label="Select documents page"
                            />
                          </th>
                          <th className="px-3 py-3">Document</th>
                          <th className="px-3 py-3">Student</th>
                          <th className="px-3 py-3">Type</th>
                          <th className="px-3 py-3">Visibility</th>
                          <th className="px-3 py-3">Expires</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {docItems.map((row) => {
                          const id = String(row.id || "");
                          const title = String(row.title || "Untitled").trim() || "Untitled";
                          const student = String(row.student_name || "Student").trim() || "Student";
                          const email = String(row.student_email || "").trim();
                          const docType = String(row.doc_type || "").trim();
                          const visibility = String(row.visibility || "staff").trim() || "staff";
                          const statusKey = String(row.status || "active");
                          const fileUrl = String(row.file_url || "").trim();
                          const isSelected = docSelected.has(id);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggleDoc(id)}
                                  aria-label={`Select ${title}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <p className="font-medium text-slate-900">{title}</p>
                                <div className="mt-1 flex flex-wrap gap-1.5">
                                  {row.shared_with_parent ? <Badge tone="brand">Shared</Badge> : null}
                                  {row.file_kind ? <Badge tone="slate">{String(row.file_kind)}</Badge> : null}
                                </div>
                              </td>
                              <td className="px-3 py-3">
                                <p className="text-slate-900">{student}</p>
                                {email ? <p className="mt-0.5 text-xs text-slate-500">{email}</p> : null}
                              </td>
                              <td className="px-3 py-3 text-slate-700">{docType ? prettyStatus(docType) : "—"}</td>
                              <td className="px-3 py-3 text-slate-700">{prettyStatus(visibility)}</td>
                              <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                                {row.expires_on ? String(row.expires_on) : "—"}
                              </td>
                              <td className="px-3 py-3">
                                <Badge tone={DOC_STATUS_TONE[statusKey] ?? "slate"}>
                                  {prettyStatus(statusKey)}
                                </Badge>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  {fileUrl ? (
                                    <a
                                      href={fileUrl}
                                      target="_blank"
                                      rel="noreferrer"
                                      className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-white px-2.5 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                                    >
                                      <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                                      <span className="sr-only sm:not-sr-only">Open</span>
                                    </a>
                                  ) : null}
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    loading={deleteDoc.isPending && docDeleteId === id}
                                    onClick={() => setDocDeleteId(id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Delete</span>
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
                    <Pagination page={docPage} pageSize={DOCS_PAGE_SIZE} total={docTotal} onPage={setDocPage} />
                  </div>
                </>
              )}
            </div>
          </section>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Parent links</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {parentTotal.toLocaleString()} total · page {parentPage}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search parent links</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={parentQRaw}
                    onChange={(e) => setParentQRaw(e.target.value)}
                    placeholder="Search guardian, student, phone…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={PARENT_STATUS_FILTERS} value={parentStatus} onChange={setParentStatus} />
              </div>
            </div>

            {parentSelected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{parentSelected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkDeleteParents.isPending} onClick={() => setParentConfirmBulk(true)}>
                  <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                  Delete selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setParentSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!parentTotal && !parents.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<Users className="h-8 w-8" aria-hidden />} title="No parent links yet">
                    <p className="mb-4">Create a guardian access link for a campus student.</p>
                    <ButtonLink to="/institute/parents-docs/new-parent">Add parent link</ButtonLink>
                  </EmptyState>
                </div>
              ) : !parentItems.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No parent links match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[64rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allParentsSelected}
                              onChange={toggleParentPage}
                              aria-label="Select parents page"
                            />
                          </th>
                          <th className="px-3 py-3">Guardian</th>
                          <th className="px-3 py-3">Student</th>
                          <th className="px-3 py-3">Relationship</th>
                          <th className="px-3 py-3">Contact</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {parentItems.map((row) => {
                          const id = String(row.id || "");
                          const guardian = String(row.guardian_name || "Guardian").trim() || "Guardian";
                          const student = String(row.student_name || "Student").trim() || "Student";
                          const studentEmail = String(row.student_email || "").trim();
                          const relationship = String(row.relationship || "guardian").trim() || "guardian";
                          const email = String(row.guardian_email || "").trim();
                          const phone = String(row.guardian_phone || "").trim();
                          const token = String(row.access_token || "").trim();
                          const statusKey = String(row.status || "active");
                          const isSelected = parentSelected.has(id);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggleParent(id)}
                                  aria-label={`Select ${guardian}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <p className="font-medium text-slate-900">{guardian}</p>
                                {row.is_primary_contact ? (
                                  <div className="mt-1"><Badge tone="brand">Primary</Badge></div>
                                ) : null}
                              </td>
                              <td className="px-3 py-3">
                                <p className="text-slate-900">{student}</p>
                                {studentEmail ? <p className="mt-0.5 text-xs text-slate-500">{studentEmail}</p> : null}
                              </td>
                              <td className="px-3 py-3 text-slate-700">{prettyStatus(relationship)}</td>
                              <td className="px-3 py-3">
                                {email ? <p className="text-slate-800">{email}</p> : <span className="text-slate-400">—</span>}
                                {phone ? <p className="mt-0.5 text-xs text-slate-500">{phone}</p> : null}
                              </td>
                              <td className="px-3 py-3">
                                <Badge tone={statusKey === "active" ? "green" : statusKey === "revoked" ? "red" : "amber"}>
                                  {prettyStatus(statusKey)}
                                </Badge>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  {token ? (
                                    <Button size="sm" variant="secondary" onClick={() => void copyToken(token)}>
                                      Copy token
                                    </Button>
                                  ) : null}
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    loading={deleteParent.isPending && parentDeleteId === id}
                                    onClick={() => setParentDeleteId(id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Delete</span>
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
                    <Pagination page={parentPage} pageSize={PARENTS_PAGE_SIZE} total={parentTotal} onPage={setParentPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(docDeleteId)}
        title="Delete document?"
        message="This permanently removes the document from the vault."
        confirmLabel="Delete"
        danger
        loading={deleteDoc.isPending}
        onConfirm={() => docDeleteId && deleteDoc.mutate(docDeleteId)}
        onClose={() => setDocDeleteId(null)}
      />
      <ConfirmDialog
        open={docConfirmBulk}
        title="Delete documents?"
        message={`Permanently delete ${docSelected.size} selected document(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkDeleteDocs.isPending}
        onConfirm={() => bulkDeleteDocs.mutate([...docSelected])}
        onClose={() => setDocConfirmBulk(false)}
      />
      <ConfirmDialog
        open={Boolean(parentDeleteId)}
        title="Delete parent link?"
        message="This permanently removes the guardian access link."
        confirmLabel="Delete"
        danger
        loading={deleteParent.isPending}
        onConfirm={() => parentDeleteId && deleteParent.mutate(parentDeleteId)}
        onClose={() => setParentDeleteId(null)}
      />
      <ConfirmDialog
        open={parentConfirmBulk}
        title="Delete parent links?"
        message={`Permanently delete ${parentSelected.size} selected parent link(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkDeleteParents.isPending}
        onConfirm={() => bulkDeleteParents.mutate([...parentSelected])}
        onClose={() => setParentConfirmBulk(false)}
      />
    </>
  );
}

export function InstituteDocumentCreatePage() {
  const toast = useToast();
  const nav = useNavigate();
  const fileRef = useRef<HTMLInputElement>(null);
  const students = useQuery({
    queryKey: ["institute", "students", "doc-picker"],
    queryFn: () => institute.students({ page_size: 200, status: "active" }),
  });
  const [doc, setDoc] = useState({
    user_id: "",
    title: "",
    description: "",
    doc_type: "id_proof",
    file_url: "",
    file_name: "",
    file_kind: "",
    status: "active",
    issued_on: "",
    expires_on: "",
    visibility: "staff",
    tags: "",
    notes: "",
    shared_with_parent: false,
  });

  const studentOptions = useMemo(() => {
    const items = students.data?.items || [];
    return items
      .filter((s) => s.student_user_id)
      .map((s) => ({
        value: String(s.student_user_id),
        label: `${s.candidate_name || "Student"} · ${s.candidate_email || s.student_user_id}`,
      }));
  }, [students.data]);

  const upload = useMutation({
    mutationFn: async (file: File) => {
      const kind = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf") ? "pdf" : "image";
      const res = await institute.campus.uploadCourseMedia(file, kind);
      return { ...res, name: file.name, kind };
    },
    onSuccess: (res) => {
      setDoc((d) => ({
        ...d,
        file_url: res.url,
        file_name: res.name || d.file_name,
        file_kind: String(res.kind || d.file_kind),
      }));
      toast.success("File uploaded.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const save = useMutation({
    mutationFn: () =>
      institute.campus.addDocument({
        ...doc,
        tags: doc.tags,
      }),
    onSuccess: () => {
      toast.success("Document added.");
      nav("/institute/parents-docs");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <CreateShell
      title="Add document"
      description="Upload or link a student document in the campus vault."
      backTo="/institute/parents-docs"
      onSave={() => save.mutate()}
      saving={save.isPending}
      disabled={!doc.title.trim() || !doc.user_id.trim() || !doc.file_url.trim()}
    >
      <div className="grid gap-3 md:grid-cols-2">
        <Select
          label="Student"
          value={doc.user_id}
          onChange={(v) => setDoc((d) => ({ ...d, user_id: v }))}
          options={[{ value: "", label: students.isLoading ? "Loading students…" : "Select student" }, ...studentOptions]}
          hint={!studentOptions.length && !students.isLoading ? "No active students with accounts yet." : undefined}
        />
        <Select
          label="Document type"
          value={doc.doc_type}
          onChange={(v) => setDoc((d) => ({ ...d, doc_type: v }))}
          options={[
            { value: "id_proof", label: "ID proof" },
            { value: "address_proof", label: "Address proof" },
            { value: "marksheet", label: "Marksheet / transcript" },
            { value: "certificate", label: "Certificate" },
            { value: "offer_letter", label: "Offer letter" },
            { value: "fee_receipt", label: "Fee receipt" },
            { value: "photo", label: "Photo" },
            { value: "other", label: "Other" },
          ]}
        />
        <TextInput label="Title" value={doc.title} onChange={(v) => setDoc((d) => ({ ...d, title: v }))} />
        <Select
          label="Status"
          value={doc.status}
          onChange={(v) => setDoc((d) => ({ ...d, status: v }))}
          options={[
            { value: "active", label: "Active" },
            { value: "archived", label: "Archived" },
            { value: "expired", label: "Expired" },
          ]}
        />
        <div className="md:col-span-2">
          <TextArea label="Description" value={doc.description} onChange={(v) => setDoc((d) => ({ ...d, description: v }))} />
        </div>
        <TextInput label="Issued on" type="date" value={doc.issued_on} onChange={(v) => setDoc((d) => ({ ...d, issued_on: v }))} />
        <TextInput label="Expires on" type="date" value={doc.expires_on} onChange={(v) => setDoc((d) => ({ ...d, expires_on: v }))} />
        <Select
          label="Visibility"
          value={doc.visibility}
          onChange={(v) => setDoc((d) => ({ ...d, visibility: v }))}
          options={[
            { value: "staff", label: "Staff only" },
            { value: "student", label: "Student + staff" },
            { value: "parent", label: "Parent + staff" },
            { value: "all", label: "Staff, student & parent" },
          ]}
        />
        <TextInput
          label="Tags"
          value={doc.tags}
          onChange={(v) => setDoc((d) => ({ ...d, tags: v }))}
          hint="Comma-separated, e.g. kyc, admission"
        />
        <div className="md:col-span-2 space-y-2">
          <p className="text-sm font-medium text-slate-800">File</p>
          <input
            ref={fileRef}
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif,application/pdf"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) upload.mutate(file);
            }}
          />
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" size="sm" variant="secondary" loading={upload.isPending} onClick={() => fileRef.current?.click()}>
              Upload PDF or image
            </Button>
            {doc.file_url ? (
              <Button type="button" size="sm" variant="ghost" onClick={() => setDoc((d) => ({ ...d, file_url: "", file_name: "", file_kind: "" }))}>
                Remove file
              </Button>
            ) : null}
          </div>
          {doc.file_url ? (
            <p className="text-xs text-slate-600">
              {doc.file_name || "Uploaded file"}
              {doc.file_kind ? ` · ${doc.file_kind}` : ""} ·{" "}
              <a className="font-medium text-sky-700 hover:underline" href={doc.file_url} target="_blank" rel="noreferrer">
                Open
              </a>
            </p>
          ) : null}
          <TextInput
            label="Or paste file URL"
            value={doc.file_url}
            onChange={(v) => setDoc((d) => ({ ...d, file_url: v }))}
          />
        </div>
        <div className="md:col-span-2">
          <TextArea label="Internal notes" value={doc.notes} onChange={(v) => setDoc((d) => ({ ...d, notes: v }))} />
        </div>
        <Toggle
          label="Share with parent portal"
          checked={doc.shared_with_parent}
          onChange={(v) => setDoc((d) => ({ ...d, shared_with_parent: v }))}
          hint="When enabled, linked guardians can see this document."
        />
      </div>
    </CreateShell>
  );
}

export function InstituteParentCreatePage() {
  const toast = useToast();
  const nav = useNavigate();
  const students = useQuery({
    queryKey: ["institute", "students", "parent-picker"],
    queryFn: () => institute.students({ page_size: 200, status: "active" }),
  });
  const [parent, setParent] = useState({
    student_user_id: "",
    guardian_name: "",
    guardian_email: "",
    guardian_phone: "",
    alt_phone: "",
    relationship: "guardian",
    occupation: "",
    address_line: "",
    city: "",
    state: "",
    postal_code: "",
    notes: "",
    status: "active",
    is_primary_contact: true,
    notify_email: true,
    notify_sms: false,
  });
  const studentOptions = useMemo(() => {
    const items = students.data?.items || [];
    return items
      .filter((s) => s.student_user_id)
      .map((s) => ({
        value: String(s.student_user_id),
        label: `${s.candidate_name || "Student"} · ${s.candidate_email || s.student_user_id}`,
      }));
  }, [students.data]);

  const save = useMutation({
    mutationFn: () => institute.campus.createParentLink(parent),
    onSuccess: () => {
      toast.success("Parent link created.");
      nav("/institute/parents-docs");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <CreateShell
      title="Add parent link"
      description="Guardian details and portal access for a campus student."
      backTo="/institute/parents-docs"
      onSave={() => save.mutate()}
      saving={save.isPending}
      disabled={!parent.student_user_id.trim() || !parent.guardian_name.trim()}
    >
      <div className="grid gap-3 md:grid-cols-2">
        <Select
          label="Student"
          value={parent.student_user_id}
          onChange={(v) => setParent((p) => ({ ...p, student_user_id: v }))}
          options={[{ value: "", label: students.isLoading ? "Loading students…" : "Select student" }, ...studentOptions]}
          hint={!studentOptions.length && !students.isLoading ? "No active students with accounts yet." : undefined}
        />
        <Select
          label="Relationship"
          value={parent.relationship}
          onChange={(v) => setParent((p) => ({ ...p, relationship: v }))}
          options={[
            { value: "father", label: "Father" },
            { value: "mother", label: "Mother" },
            { value: "guardian", label: "Guardian" },
            { value: "other", label: "Other" },
          ]}
        />
        <TextInput label="Guardian name" value={parent.guardian_name} onChange={(v) => setParent((p) => ({ ...p, guardian_name: v }))} />
        <TextInput label="Occupation" value={parent.occupation} onChange={(v) => setParent((p) => ({ ...p, occupation: v }))} />
        <TextInput label="Guardian email" value={parent.guardian_email} onChange={(v) => setParent((p) => ({ ...p, guardian_email: v }))} />
        <TextInput label="Guardian phone" value={parent.guardian_phone} onChange={(v) => setParent((p) => ({ ...p, guardian_phone: v }))} />
        <TextInput label="Alternate phone" value={parent.alt_phone} onChange={(v) => setParent((p) => ({ ...p, alt_phone: v }))} />
        <Select
          label="Status"
          value={parent.status}
          onChange={(v) => setParent((p) => ({ ...p, status: v }))}
          options={[
            { value: "active", label: "Active" },
            { value: "inactive", label: "Inactive" },
            { value: "revoked", label: "Revoked" },
          ]}
        />
        <div className="md:col-span-2">
          <TextInput label="Address" value={parent.address_line} onChange={(v) => setParent((p) => ({ ...p, address_line: v }))} />
        </div>
        <TextInput label="City" value={parent.city} onChange={(v) => setParent((p) => ({ ...p, city: v }))} />
        <TextInput label="State / province" value={parent.state} onChange={(v) => setParent((p) => ({ ...p, state: v }))} />
        <TextInput label="Postal / PIN code" value={parent.postal_code} onChange={(v) => setParent((p) => ({ ...p, postal_code: v }))} />
        <div className="md:col-span-2">
          <TextArea label="Notes" value={parent.notes} onChange={(v) => setParent((p) => ({ ...p, notes: v }))} />
        </div>
        <Toggle
          label="Primary contact"
          checked={parent.is_primary_contact}
          onChange={(v) => setParent((p) => ({ ...p, is_primary_contact: v }))}
          hint="Main guardian for fee reminders and portal messages."
        />
        <Toggle
          label="Email notifications"
          checked={parent.notify_email}
          onChange={(v) => setParent((p) => ({ ...p, notify_email: v }))}
        />
        <Toggle
          label="SMS notifications"
          checked={parent.notify_sms}
          onChange={(v) => setParent((p) => ({ ...p, notify_sms: v }))}
        />
      </div>
    </CreateShell>
  );
}

/* ---------- Social Studio ---------- */
export { InstituteSocialPage, InstituteSocialCreatePage, InstituteSocialEditPage } from "./SocialStudio";

/* ---------- Enquiry CRM ---------- */
const ENQUIRY_PAGE_SIZE = 20;

const ENQUIRY_STAGES = [
  { value: "new", label: "New" },
  { value: "contacted", label: "Contacted" },
  { value: "qualified", label: "Qualified" },
  { value: "enrolled", label: "Enrolled" },
  { value: "lost", label: "Lost" },
  { value: "archived", label: "Archived" },
] as const;

const ENQUIRY_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  new: "blue",
  contacted: "amber",
  qualified: "brand",
  enrolled: "green",
  lost: "red",
  archived: "slate",
};

const ENQUIRY_STATUS_FILTERS = [
  { value: "all", label: "All" },
  ...ENQUIRY_STAGES.map((s) => ({ value: s.value, label: s.label })),
];

export function InstituteEnquiriesPage() {
  const qc = useQueryClient();
  const toast = useToast();
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [viewRow, setViewRow] = useState<Record<string, unknown> | null>(null);
  const [archiveId, setArchiveId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: ENQUIRY_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    return out;
  }, [search, status, page]);

  const list = useCampusPagedList(
    "enquiries",
    async (query) => {
      const res = await institute.campus.enquiries({ ...query, board: false });
      const raw = res.items;
      const items = Array.isArray(raw) ? raw : [];
      return { items, total: res.total ?? items.length, page: res.page, page_size: res.page_size };
    },
    listQuery,
  );

  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const newCount = items.filter((row) => String(row.status || "") === "new").length;
  const enrolledCount = items.filter((row) => String(row.status || "") === "enrolled").length;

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
      if (allOnPageSelected) for (const id of idsOnPage) next.delete(id);
      else for (const id of idsOnPage) next.add(id);
      return next;
    });
  };

  const stageMove = useMutation({
    mutationFn: ({ id, status: next }: { id: string; status: string }) =>
      institute.campus.setEnquiryStage(id, next),
    onSuccess: (_res, vars) => {
      toast.success("Stage updated.");
      if (viewRow && String(viewRow.id || "") === vars.id) {
        setViewRow({ ...viewRow, status: vars.status });
      }
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "enquiries"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const archiveMut = useMutation({
    mutationFn: (id: string) => institute.campus.bulkArchiveEnquiries([id]),
    onSuccess: () => {
      toast.success("Enquiry archived.");
      setArchiveId(null);
      if (viewRow && String(viewRow.id || "") === archiveId) setViewRow(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "enquiries"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkArchive = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkArchiveEnquiries(ids),
    onSuccess: (res) => {
      toast.success(`Archived ${res.archived} enquiry(ies).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "enquiries"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Enquiry CRM"
        description="Search and manage admissions enquiries. Promote contact requests from Contact requests when needed."
        actions={<ButtonLink to="/institute/contact-requests" variant="secondary">Contact requests</ButtonLink>}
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
                <Megaphone className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All enquiries</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Users className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">New here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{newCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <GraduationCap className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Enrolled here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{enrolledCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Enquiry list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search enquiries</span>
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
                <FilterChips options={ENQUIRY_STATUS_FILTERS} value={status} onChange={setStatus} />
              </div>
            </div>

            {selected.size > 0 ? (
              <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
                <span className="text-sm font-medium text-slate-800">{selected.size} selected</span>
                <Button size="sm" variant="danger" loading={bulkArchive.isPending} onClick={() => setConfirmBulk(true)}>
                  Archive selected
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
              </div>
            ) : null}

            <div className="p-0">
              {!total && !list.isFetching ? (
                <div className="p-6">
                  <EmptyState icon={<Megaphone className="h-8 w-8" aria-hidden />} title="No enquiries yet">
                    <p className="mb-4">Promote a contact request or wait for new admissions leads.</p>
                    <ButtonLink to="/institute/contact-requests" variant="secondary">Contact requests</ButtonLink>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No enquiries match your filters" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[68rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="w-10 px-4 py-3">
                            <input
                              type="checkbox"
                              className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={allOnPageSelected}
                              onChange={togglePage}
                              aria-label="Select page"
                            />
                          </th>
                          <th className="px-3 py-3">Lead</th>
                          <th className="px-3 py-3">Contact</th>
                          <th className="px-3 py-3">Subject</th>
                          <th className="px-3 py-3">Received</th>
                          <th className="px-3 py-3">Stage</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const name = String(row.name || "Lead").trim() || "Lead";
                          const email = String(row.email || "").trim();
                          const phone = String(row.phone || "").trim();
                          const subject = String(row.subject || "").trim();
                          const message = String(row.message || "").trim();
                          const statusKey = String(row.status || "new");
                          const isSelected = selected.has(id);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(id)}
                                  aria-label={`Select ${name}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <p className="font-medium text-slate-900">{name}</p>
                                <div className="mt-1">
                                  <Badge tone={ENQUIRY_STATUS_TONE[statusKey] ?? "slate"}>
                                    {prettyStatus(statusKey)}
                                  </Badge>
                                </div>
                              </td>
                              <td className="px-3 py-3">
                                {email ? (
                                  <a className="text-sky-700 hover:underline" href={`mailto:${email}`}>{email}</a>
                                ) : (
                                  <span className="text-slate-400">—</span>
                                )}
                                {phone ? <p className="mt-0.5 text-xs text-slate-500">{phone}</p> : null}
                              </td>
                              <td className="px-3 py-3">
                                <p className="line-clamp-2 text-slate-800">{subject || message || "—"}</p>
                                {subject && message ? (
                                  <p className="mt-0.5 line-clamp-1 text-xs text-slate-500">{message}</p>
                                ) : null}
                              </td>
                              <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                                {row.created_at ? formatDateTime(String(row.created_at)) : "—"}
                              </td>
                              <td className="px-3 py-3">
                                <select
                                  className="rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-xs text-slate-800 shadow-sm outline-none focus:border-brand-300 focus:ring-2 focus:ring-brand-500/30"
                                  value={statusKey}
                                  disabled={stageMove.isPending}
                                  onChange={(e) => stageMove.mutate({ id, status: e.target.value })}
                                  aria-label={`Stage for ${name}`}
                                >
                                  {ENQUIRY_STAGES.map((s) => (
                                    <option key={s.value} value={s.value}>{s.label}</option>
                                  ))}
                                </select>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  <Button size="sm" variant="secondary" onClick={() => setViewRow(row)}>
                                    <Eye className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">View</span>
                                  </Button>
                                  {statusKey !== "archived" ? (
                                    <Button size="sm" variant="danger" onClick={() => setArchiveId(id)}>
                                      Archive
                                    </Button>
                                  ) : null}
                                </div>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
                    <Pagination page={page} pageSize={ENQUIRY_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <Modal
        open={Boolean(viewRow)}
        onClose={() => setViewRow(null)}
        title="Enquiry"
        size="lg"
        footer={
          <>
            <Button variant="secondary" onClick={() => setViewRow(null)}>Close</Button>
            {viewRow && String(viewRow.status || "") !== "archived" ? (
              <Button variant="danger" onClick={() => setArchiveId(String(viewRow.id || ""))}>
                Archive
              </Button>
            ) : null}
          </>
        }
      >
        {viewRow ? (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={ENQUIRY_STATUS_TONE[String(viewRow.status || "")] ?? "slate"}>
                {prettyStatus(String(viewRow.status || "new"))}
              </Badge>
              {viewRow.created_at ? (
                <span className="text-xs text-slate-500">{formatDateTime(String(viewRow.created_at))}</span>
              ) : null}
            </div>
            <dl className="grid gap-4 sm:grid-cols-2">
              <div>
                <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Name</dt>
                <dd className="mt-1 text-sm text-slate-800">{String(viewRow.name || "—")}</dd>
              </div>
              <div>
                <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Email</dt>
                <dd className="mt-1 text-sm text-slate-800">
                  {viewRow.email ? (
                    <a className="text-sky-700 hover:underline" href={`mailto:${String(viewRow.email)}`}>
                      {String(viewRow.email)}
                    </a>
                  ) : "—"}
                </dd>
              </div>
              <div>
                <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Phone</dt>
                <dd className="mt-1 text-sm text-slate-800">{String(viewRow.phone || "—")}</dd>
              </div>
              <div>
                <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Stage</dt>
                <dd className="mt-1">
                  <select
                    className="rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-sm text-slate-800 shadow-sm outline-none focus:border-brand-300 focus:ring-2 focus:ring-brand-500/30"
                    value={String(viewRow.status || "new")}
                    disabled={stageMove.isPending}
                    onChange={(e) => stageMove.mutate({ id: String(viewRow.id || ""), status: e.target.value })}
                    aria-label="Enquiry stage"
                  >
                    {ENQUIRY_STAGES.map((s) => (
                      <option key={s.value} value={s.value}>{s.label}</option>
                    ))}
                  </select>
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Subject</dt>
                <dd className="mt-1 text-sm text-slate-800">{String(viewRow.subject || "—")}</dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Message</dt>
                <dd className="mt-1 whitespace-pre-wrap text-sm text-slate-800">{String(viewRow.message || "—")}</dd>
              </div>
            </dl>
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={Boolean(archiveId)}
        title="Archive enquiry?"
        message="This moves the enquiry to Archived. You can still find it with the Archived filter."
        confirmLabel="Archive"
        danger
        loading={archiveMut.isPending}
        onConfirm={() => archiveId && archiveMut.mutate(archiveId)}
        onClose={() => setArchiveId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Archive enquiries?"
        message={`Archive ${selected.size} selected enquiry(ies)?`}
        confirmLabel="Archive selected"
        danger
        loading={bulkArchive.isPending}
        onConfirm={() => bulkArchive.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}
