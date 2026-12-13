import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, Pencil, Search, Share2, Trash2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { TextInput, TextArea } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, ButtonLink, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDateTime } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import { useCampusPagedList, type CampusListQuery } from "./CampusDataTable";
import { FilterChips, prettyStatus } from "./campusUi";

const SOCIAL_NETWORKS = [
  "whatsapp",
  "instagram",
  "youtube",
  "facebook",
  "linkedin",
  "telegram",
  "sharechat",
  "google_business",
  "x",
  "threads",
  "snapchat",
  "pinterest",
] as const;
type SocialNetwork = (typeof SOCIAL_NETWORKS)[number];

const NETWORK_LABEL: Record<SocialNetwork, string> = {
  whatsapp: "WhatsApp",
  instagram: "Instagram",
  youtube: "YouTube",
  facebook: "Facebook",
  linkedin: "LinkedIn",
  telegram: "Telegram",
  sharechat: "ShareChat",
  google_business: "Google Business",
  x: "X",
  threads: "Threads",
  snapchat: "Snapchat",
  pinterest: "Pinterest",
};

const STATUS_TONE: Record<string, "slate" | "amber" | "green" | "red" | "brand"> = {
  draft: "slate",
  pending_approval: "amber",
  approved: "brand",
  scheduled: "brand",
  published: "green",
  simulated: "amber",
  partial: "amber",
  failed: "red",
};

function statusLabel(status: string) {
  if (status === "pending_approval") return "Pending approval";
  return status.replace(/_/g, " ");
}

function variantText(v: unknown): string {
  if (!v || typeof v !== "object") return "";
  const o = v as Record<string, unknown>;
  if (typeof o.text === "string") return o.text;
  if (typeof o.caption === "string") {
    const tags = Array.isArray(o.hashtags) ? ` ${(o.hashtags as string[]).join(" ")}` : "";
    return `${o.caption}${tags}`;
  }
  return "";
}

function mediaSrc(url: string) {
  if (!url) return "";
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("blob:") || url.startsWith("data:")) return url;
  return url;
}

function toLocalInputValue(d: Date) {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function SocialPostPreview({
  network,
  text,
  mediaUrl,
  brandName,
  logoUrl,
}: {
  network: SocialNetwork;
  text: string;
  mediaUrl: string;
  brandName: string;
  logoUrl: string;
}) {
  const handle = brandName.replace(/\s+/g, "").toLowerCase().slice(0, 18) || "campus";
  const initials = (brandName || "C").trim().slice(0, 1).toUpperCase();
  const empty = !text.trim() && !mediaUrl;
  const caption = text.trim();
  const avatar = logoUrl ? (
    <img src={mediaSrc(logoUrl)} alt="" className="h-full w-full object-cover" />
  ) : (
    <span className="flex h-full w-full items-center justify-center bg-slate-200 text-sm font-semibold text-slate-600">{initials}</span>
  );

  if (network === "instagram") {
    return (
      <div className="mx-auto w-full max-w-[340px] overflow-hidden rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
        <div className="flex items-center gap-2 border-b border-slate-100 px-3 py-2.5">
          <div className="h-8 w-8 overflow-hidden rounded-full ring-1 ring-slate-200">{avatar}</div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-slate-900">{handle}</p>
            <p className="text-[10px] text-slate-400">Sponsored · Preview</p>
          </div>
        </div>
        {mediaUrl ? (
          <div className="aspect-square bg-slate-100">
            <img src={mediaSrc(mediaUrl)} alt="" className="h-full w-full object-cover" />
          </div>
        ) : (
          <div className="flex aspect-square items-center justify-center bg-gradient-to-br from-fuchsia-100 via-amber-50 to-sky-100 text-sm text-slate-500">
            Add an image for Instagram
          </div>
        )}
        <div className="space-y-2 px-3 py-2.5">
          <p className="text-sm text-slate-900">
            <span className="font-semibold">{handle}</span>{" "}
            <span className="whitespace-pre-wrap">{caption || (empty ? "Write a caption to preview…" : "")}</span>
          </p>
        </div>
      </div>
    );
  }

  if (network === "x" || network === "threads") {
    return (
      <div className="mx-auto w-full max-w-[420px] rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
        <div className="flex gap-3">
          <div className="h-10 w-10 shrink-0 overflow-hidden rounded-full ring-1 ring-slate-200">{avatar}</div>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-baseline gap-x-1.5">
              <span className="font-semibold text-slate-900">{brandName}</span>
              <span className="text-sm text-slate-500">@{handle}</span>
              {network === "threads" ? <span className="text-[10px] font-medium uppercase tracking-wide text-slate-400">Threads</span> : null}
            </div>
            <p className="mt-1 whitespace-pre-wrap text-[15px] leading-snug text-slate-900">
              {caption || (network === "threads" ? "Start a thread…" : "What’s happening? Write your post to preview.")}
            </p>
            {mediaUrl ? (
              <div className="mt-3 overflow-hidden rounded-2xl ring-1 ring-slate-200">
                <img src={mediaSrc(mediaUrl)} alt="" className="max-h-64 w-full object-cover" />
              </div>
            ) : null}
          </div>
        </div>
      </div>
    );
  }

  if (network === "facebook") {
    return (
      <div className="mx-auto w-full max-w-[420px] overflow-hidden rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
        <div className="flex items-center gap-2.5 px-3 pt-3">
          <div className="h-10 w-10 overflow-hidden rounded-full ring-1 ring-slate-200">{avatar}</div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-slate-900">{brandName}</p>
            <p className="text-[11px] text-slate-500">Just now · Public</p>
          </div>
        </div>
        <p className="whitespace-pre-wrap px-3 py-2.5 text-[15px] leading-snug text-slate-900">
          {caption || "Write something to preview your Facebook post…"}
        </p>
        {mediaUrl ? (
          <div className="bg-slate-100">
            <img src={mediaSrc(mediaUrl)} alt="" className="max-h-72 w-full object-cover" />
          </div>
        ) : (
          <div className="mx-3 mb-3 rounded-lg border border-dashed border-slate-200 bg-slate-50 px-3 py-6 text-center text-xs text-slate-400">
            Optional image appears here
          </div>
        )}
        <div className="flex border-t border-slate-100 text-xs font-medium text-slate-500">
          <span className="flex-1 py-2.5 text-center">Like</span>
          <span className="flex-1 py-2.5 text-center">Comment</span>
          <span className="flex-1 py-2.5 text-center">Share</span>
        </div>
      </div>
    );
  }

  if (network === "whatsapp") {
    return (
      <div className="mx-auto w-full max-w-[360px] overflow-hidden rounded-xl bg-[#ece5dd] p-3 shadow-sm ring-1 ring-slate-200">
        <div className="mb-2 flex items-center gap-2">
          <div className="h-8 w-8 overflow-hidden rounded-full ring-1 ring-white">{avatar}</div>
          <p className="text-sm font-semibold text-slate-900">{brandName}</p>
        </div>
        <div className="ml-auto max-w-[85%] rounded-lg rounded-tr-sm bg-[#dcf8c6] px-3 py-2 shadow-sm">
          <p className="whitespace-pre-wrap text-sm text-slate-900">
            {caption || "Type a WhatsApp broadcast preview…"}
          </p>
          {mediaUrl ? (
            <img src={mediaSrc(mediaUrl)} alt="" className="mt-2 max-h-40 w-full rounded object-cover" />
          ) : null}
          <p className="mt-1 text-right text-[10px] text-slate-500">Preview</p>
        </div>
      </div>
    );
  }

  if (network === "linkedin") {
    return (
      <div className="mx-auto w-full max-w-[420px] overflow-hidden rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
        <div className="flex items-start gap-2.5 px-3 pt-3">
          <div className="h-12 w-12 overflow-hidden rounded-full ring-1 ring-slate-200">{avatar}</div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-slate-900">{brandName}</p>
            <p className="text-[11px] text-slate-500">Training institute · Just now</p>
          </div>
        </div>
        <p className="whitespace-pre-wrap px-3 py-2.5 text-sm leading-relaxed text-slate-900">
          {caption || "Share a professional update for LinkedIn…"}
        </p>
        {mediaUrl ? (
          <div className="bg-slate-100">
            <img src={mediaSrc(mediaUrl)} alt="" className="max-h-72 w-full object-cover" />
          </div>
        ) : null}
        <div className="flex border-t border-slate-100 text-xs font-medium text-slate-500">
          <span className="flex-1 py-2.5 text-center">Like</span>
          <span className="flex-1 py-2.5 text-center">Comment</span>
          <span className="flex-1 py-2.5 text-center">Repost</span>
          <span className="flex-1 py-2.5 text-center">Send</span>
        </div>
      </div>
    );
  }

  if (network === "youtube") {
    return (
      <div className="mx-auto w-full max-w-[420px] overflow-hidden rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
        {mediaUrl ? (
          <div className="relative aspect-video bg-slate-900">
            <img src={mediaSrc(mediaUrl)} alt="" className="h-full w-full object-cover opacity-90" />
            <span className="absolute inset-0 flex items-center justify-center">
              <span className="rounded-full bg-red-600 px-3 py-1 text-xs font-semibold text-white">Play</span>
            </span>
          </div>
        ) : (
          <div className="flex aspect-video items-center justify-center bg-slate-900 text-sm text-slate-300">
            Add a thumbnail / video still for YouTube
          </div>
        )}
        <div className="flex gap-3 p-3">
          <div className="h-9 w-9 shrink-0 overflow-hidden rounded-full ring-1 ring-slate-200">{avatar}</div>
          <div className="min-w-0 flex-1">
            <p className="line-clamp-2 text-sm font-semibold text-slate-900">
              {caption || "Video title / description preview…"}
            </p>
            <p className="mt-0.5 text-xs text-slate-500">{brandName} · Preview</p>
          </div>
        </div>
      </div>
    );
  }

  if (network === "telegram") {
    return (
      <div className="mx-auto w-full max-w-[360px] overflow-hidden rounded-xl bg-[#8bb9e0] p-3 shadow-sm ring-1 ring-slate-200">
        <div className="overflow-hidden rounded-xl bg-white shadow-sm">
          <div className="flex items-center gap-2 border-b border-slate-100 bg-[#5682a3] px-3 py-2 text-white">
            <div className="h-8 w-8 overflow-hidden rounded-full ring-1 ring-white/40">{avatar}</div>
            <p className="truncate text-sm font-semibold">{brandName}</p>
          </div>
          <div className="space-y-2 bg-[#e6ebee] p-3">
            <div className="max-w-[90%] rounded-lg rounded-tl-sm bg-white px-3 py-2 shadow-sm">
              {mediaUrl ? (
                <img src={mediaSrc(mediaUrl)} alt="" className="mb-2 max-h-40 w-full rounded object-cover" />
              ) : null}
              <p className="whitespace-pre-wrap text-sm text-slate-900">
                {caption || "Channel post preview for Telegram…"}
              </p>
              <p className="mt-1 text-right text-[10px] text-slate-400">Preview</p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (network === "pinterest") {
    return (
      <div className="mx-auto w-full max-w-[280px] overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200">
        {mediaUrl ? (
          <div className="aspect-[2/3] bg-slate-100">
            <img src={mediaSrc(mediaUrl)} alt="" className="h-full w-full object-cover" />
          </div>
        ) : (
          <div className="flex aspect-[2/3] items-center justify-center bg-rose-50 text-sm text-rose-400">
            Add a pin image
          </div>
        )}
        <div className="p-3">
          <p className="line-clamp-3 text-sm font-semibold text-slate-900">
            {caption || "Pin title / description…"}
          </p>
          <p className="mt-1 text-xs text-slate-500">{brandName}</p>
        </div>
      </div>
    );
  }

  if (network === "snapchat") {
    return (
      <div className="mx-auto w-full max-w-[280px] overflow-hidden rounded-3xl bg-black shadow-sm ring-1 ring-slate-200">
        <div className="relative aspect-[9/16] bg-slate-900">
          {mediaUrl ? (
            <img src={mediaSrc(mediaUrl)} alt="" className="h-full w-full object-cover opacity-90" />
          ) : (
            <div className="flex h-full items-center justify-center bg-gradient-to-b from-yellow-300/30 to-slate-900 text-sm text-yellow-200">
              Snap preview
            </div>
          )}
          <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/80 to-transparent p-4 pt-16">
            <p className="text-sm font-semibold text-white">{brandName}</p>
            <p className="mt-1 whitespace-pre-wrap text-sm text-white/90">
              {caption || "Add snap caption…"}
            </p>
          </div>
        </div>
      </div>
    );
  }

  // sharechat, google_business, and any future networks
  return (
    <div className="mx-auto w-full max-w-[420px] overflow-hidden rounded-xl bg-white shadow-sm ring-1 ring-slate-200">
      <div className="flex items-start gap-2.5 border-b border-slate-100 px-3 py-2.5">
        <div className="h-10 w-10 overflow-hidden rounded-full ring-1 ring-slate-200">{avatar}</div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold text-slate-900">{brandName}</p>
          <p className="text-[11px] font-medium text-sky-700">{NETWORK_LABEL[network]} preview</p>
        </div>
      </div>
      <p className="whitespace-pre-wrap px-3 py-2.5 text-sm leading-relaxed text-slate-900">
        {caption || `Share an update for ${NETWORK_LABEL[network]}…`}
      </p>
      {mediaUrl ? (
        <div className="bg-slate-100">
          <img src={mediaSrc(mediaUrl)} alt="" className="max-h-72 w-full object-cover" />
        </div>
      ) : (
        <div className="mx-3 mb-3 rounded-lg border border-dashed border-slate-200 bg-slate-50 px-3 py-5 text-center text-xs text-slate-400">
          Optional media for {NETWORK_LABEL[network]}
        </div>
      )}
    </div>
  );
}

const SOCIAL_PAGE_SIZE = 20;

const SOCIAL_STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "draft", label: "Draft" },
  { value: "pending_approval", label: "Pending" },
  { value: "approved", label: "Approved" },
  { value: "scheduled", label: "Scheduled" },
  { value: "published", label: "Published" },
];

function canEditSocialPost(status: string) {
  return !["published", "publishing", "partial"].includes(status);
}

function networksFromPost(row: Record<string, unknown>): SocialNetwork[] {
  const variants = (row.variants && typeof row.variants === "object")
    ? (row.variants as Record<string, unknown>)
    : {};
  return SOCIAL_NETWORKS.filter((n) => Boolean(variantText(variants[n])));
}

export function InstituteSocialPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const pendingQ = useQuery({
    queryKey: ["institute", "campus", "social-posts", "pending-count"],
    queryFn: () => institute.campus.socialPosts({ status: "pending_approval", page: 1, page_size: 1 }),
  });
  const accounts = useQuery({ queryKey: ["institute", "campus", "social-accounts"], queryFn: () => institute.campus.socialAccounts() });
  const aiKeys = useQuery({ queryKey: ["institute", "campus", "ai-keys"], queryFn: () => institute.campus.aiKeys() });
  const aiReady = Boolean(aiKeys.data?.api_key_configured && aiKeys.data?.enabled !== false);
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [approveFor, setApproveFor] = useState<string | null>(null);
  const [approveAction, setApproveAction] = useState<"approve" | "schedule" | "publish_now">("approve");
  const [approveWhen, setApproveWhen] = useState(() => toLocalInputValue(new Date(Date.now() + 60 * 60 * 1000)));
  const [approveAccounts, setApproveAccounts] = useState<string[]>([]);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const listQuery = useMemo((): CampusListQuery => {
    const out: CampusListQuery = { page, page_size: SOCIAL_PAGE_SIZE };
    if (search) out.q = search;
    if (status !== "all") out.status = status;
    return out;
  }, [search, status, page]);

  const list = useCampusPagedList("social-posts", (query) => institute.campus.socialPosts(query), listQuery);
  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? items.length);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const pendingCount = Number(pendingQ.data?.total ?? 0);
  const draftCount = items.filter((row) => String(row.status || "") === "draft").length;
  const publishedCount = items.filter((row) => String(row.status || "") === "published").length;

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

  const approve = useMutation({
    mutationFn: () => {
      if (!approveFor) throw new Error("No post");
      const body: Record<string, unknown> = {
        action: approveAction,
        account_ids: approveAccounts.length
          ? approveAccounts
          : (accounts.data?.items || []).map((a) => String(a.id)),
      };
      if (approveAction === "schedule") {
        body.scheduled_at = new Date(approveWhen).toISOString();
      }
      return institute.campus.approveSocialPost(approveFor, body);
    },
    onSuccess: () => {
      toast.success(
        approveAction === "publish_now"
          ? "Approved and published."
          : approveAction === "schedule"
            ? "Approved and scheduled."
            : "Post approved.",
      );
      setApproveFor(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "social-posts"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const publish = useMutation({
    mutationFn: (id: string) =>
      institute.campus.publishSocialPost(
        id,
        (accounts.data?.items || []).map((a) => String(a.id)),
      ),
    onSuccess: (res) => {
      const deliveries = (res as { deliveries?: { status?: string; simulated?: boolean }[] })?.deliveries || [];
      const simulated = deliveries.filter((d) => d.status === "simulated" || d.simulated).length;
      const live = deliveries.filter((d) => d.status === "published").length;
      const failed = deliveries.filter((d) => d.status === "failed").length;
      if (live && !simulated && !failed) toast.success("Published to connected networks.");
      else if (simulated && !live) toast.success("Saved as simulated delivery — connect live APIs to post publicly.");
      else if (live || simulated) toast.success(`Partial: ${live} live, ${simulated} simulated${failed ? `, ${failed} failed` : ""}.`);
      else toast.error("Publish failed for all accounts.");
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "social-posts"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => institute.campus.deleteSocialPost(id),
    onSuccess: () => {
      toast.success("Post deleted.");
      setDeleteId(null);
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "social-posts"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkMut = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteSocialPosts(ids),
    onSuccess: (res) => {
      toast.success(`Deleted ${res.deleted} post(s).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "social-posts"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Social Studio"
        description="Draft, approve, schedule, and publish across WhatsApp, Instagram, YouTube, Facebook, LinkedIn, and more India-focused networks."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/settings?section=social" variant="secondary">
              Social settings
            </ButtonLink>
            <ButtonLink to="/institute/social/new">Create post</ButtonLink>
          </div>
        }
      />
      <p className="mb-4 text-sm text-slate-600">
        Connect via OAuth or paste tokens in{" "}
        <Link className="font-medium text-sky-700 hover:underline" to="/institute/settings?section=social">
          Settings → Social
        </Link>
        {" "}(add your own app keys first). Live publish never marks{" "}
        <span className="font-medium text-slate-800">published</span> for simulated delivery.
        {aiReady ? (
          <>
            {" "}
            · AI guide is available when you{" "}
            <Link className="font-medium text-sky-700 hover:underline" to="/institute/social/new?guide=ai">
              create a post
            </Link>
          </>
        ) : (
          <>
            {" "}
            · Enable AI drafts under{" "}
            <Link className="font-medium text-sky-700 hover:underline" to="/institute/settings?section=openai">
              Settings → OpenAI
            </Link>
          </>
        )}
      </p>

      {pendingCount > 0 ? (
        <div className="mb-4">
          <Alert kind="warning">
            {pendingCount} post{pendingCount === 1 ? "" : "s"} waiting for institute approval before they can go live.
          </Alert>
        </div>
      ) : null}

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
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All posts</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Pencil className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Drafts here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{draftCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Eye className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Published here</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{publishedCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">On current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Post list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search posts</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search caption or body…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips options={SOCIAL_STATUS_FILTERS} value={status} onChange={setStatus} />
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
                  <EmptyState icon={<Share2 className="h-8 w-8" aria-hidden />} title="No social posts yet">
                    <p className="mb-4">Create a draft, schedule it, or post now to connected networks.</p>
                    <ButtonLink to="/institute/social/new">Create post</ButtonLink>
                  </EmptyState>
                </div>
              ) : !items.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No posts match your filters" />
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
                          <th className="px-3 py-3">Post</th>
                          <th className="px-3 py-3">Networks</th>
                          <th className="px-3 py-3">Media</th>
                          <th className="px-3 py-3">Schedule</th>
                          <th className="px-3 py-3">Status</th>
                          <th className="px-4 py-3 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((row) => {
                          const id = String(row.id || "");
                          const statusKey = String(row.status || "draft");
                          const body = String(row.body || "").trim();
                          const media = Array.isArray(row.media_urls) ? (row.media_urls as string[]) : [];
                          const isSelected = selected.has(id);
                          const editable = canEditSocialPost(statusKey);
                          return (
                            <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                              <td className="px-4 py-3">
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggle(id)}
                                  aria-label={`Select post ${id}`}
                                />
                              </td>
                              <td className="px-3 py-3">
                                <p className="line-clamp-2 font-medium text-slate-900">{body || "(No text)"}</p>
                                <div className="mt-1 flex flex-wrap gap-1.5">
                                  {row.ai_assisted ? <Badge tone="brand">AI assisted</Badge> : null}
                                </div>
                              </td>
                              <td className="px-3 py-3">
                                {(() => {
                                  const nets = networksFromPost(row);
                                  if (!nets.length) return <span className="text-slate-400">—</span>;
                                  return (
                                    <div className="flex flex-wrap gap-1">
                                      {nets.slice(0, 4).map((n) => (
                                        <Badge key={n} tone="slate">{NETWORK_LABEL[n]}</Badge>
                                      ))}
                                      {nets.length > 4 ? (
                                        <Badge tone="slate">+{nets.length - 4}</Badge>
                                      ) : null}
                                    </div>
                                  );
                                })()}
                              </td>
                              <td className="px-3 py-3">
                                {media[0] ? (
                                  <img
                                    src={mediaSrc(String(media[0]))}
                                    alt=""
                                    className="h-12 w-16 rounded-lg object-cover ring-1 ring-slate-200"
                                  />
                                ) : (
                                  <span className="text-slate-400">—</span>
                                )}
                              </td>
                              <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                                {row.scheduled_at ? formatDateTime(String(row.scheduled_at)) : "—"}
                              </td>
                              <td className="px-3 py-3">
                                <Badge tone={STATUS_TONE[statusKey] || "slate"}>
                                  {statusLabel(statusKey)}
                                </Badge>
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  {editable ? (
                                    <ButtonLink
                                      to={`/institute/social/${id}/edit`}
                                      size="sm"
                                      variant="secondary"
                                    >
                                      <Pencil className="h-3.5 w-3.5" aria-hidden />
                                      <span className="sr-only sm:not-sr-only sm:ml-1.5">Edit</span>
                                    </ButtonLink>
                                  ) : null}
                                  {statusKey === "pending_approval" ? (
                                    <Button
                                      size="sm"
                                      onClick={() => {
                                        setApproveFor(id);
                                        setApproveAction("approve");
                                        setApproveAccounts(Array.isArray(row.account_ids) ? (row.account_ids as string[]).map(String) : []);
                                      }}
                                    >
                                      Approve
                                    </Button>
                                  ) : null}
                                  {statusKey === "approved" || statusKey === "draft" ? (
                                    <Button
                                      size="sm"
                                      variant="ghost"
                                      loading={publish.isPending}
                                      onClick={() => publish.mutate(id)}
                                    >
                                      Post now
                                    </Button>
                                  ) : null}
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    title="Delete post"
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
                    <Pagination page={page} pageSize={SOCIAL_PAGE_SIZE} total={total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}

      <Modal
        open={Boolean(approveFor)}
        onClose={() => { if (!approve.isPending) setApproveFor(null); }}
        title="Approve post"
        size="lg"
        footer={
          <>
            <Button variant="secondary" onClick={() => setApproveFor(null)} disabled={approve.isPending}>Cancel</Button>
            <Button loading={approve.isPending} onClick={() => approve.mutate()}>Confirm</Button>
          </>
        }
      >
        <p className="mb-3 text-sm text-slate-600">
          AI-assisted posts need institute approval before publishing. Choose approve only, schedule, or post now.
        </p>
        <div className="mb-3 flex flex-wrap gap-2">
          {(
            [
              ["approve", "Approve only"],
              ["schedule", "Approve & schedule"],
              ["publish_now", "Approve & post now"],
            ] as const
          ).map(([value, label]) => (
            <Button
              key={value}
              size="sm"
              variant={approveAction === value ? "primary" : "secondary"}
              onClick={() => setApproveAction(value)}
            >
              {label}
            </Button>
          ))}
        </div>
        {approveAction === "schedule" ? (
          <div className="mb-3 max-w-sm">
            <TextInput label="Schedule for" type="datetime-local" value={approveWhen} onChange={setApproveWhen} />
          </div>
        ) : null}
        {(approveAction === "publish_now" || approveAction === "schedule") && (accounts.data?.items || []).length > 0 ? (
          <div className="mb-1 space-y-2">
            <p className="text-sm font-medium text-slate-800">Accounts</p>
            {(accounts.data?.items || []).map((a) => {
              const aid = String(a.id);
              const checked = approveAccounts.includes(aid);
              return (
                <label key={aid} className="flex items-center gap-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={checked || approveAccounts.length === 0}
                    onChange={() =>
                      setApproveAccounts((prev) => {
                        const base = prev.length ? prev : (accounts.data?.items || []).map((x) => String(x.id));
                        return checked ? base.filter((x) => x !== aid) : [...base, aid];
                      })
                    }
                  />
                  {prettyStatus(String(a.network))} · {String(a.account_name)}
                </label>
              );
            })}
          </div>
        ) : null}
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete post?"
        message="This permanently removes the social post."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteId && deleteMut.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete selected posts?"
        message={`Permanently delete ${selected.size} selected post(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkMut.isPending}
        onConfirm={() => bulkMut.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

export function InstituteSocialCreatePage({ editId }: { editId?: string } = {}) {
  const toast = useToast();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const accounts = useQuery({ queryKey: ["institute", "campus", "social-accounts"], queryFn: () => institute.campus.socialAccounts() });
  const aiKeys = useQuery({ queryKey: ["institute", "campus", "ai-keys"], queryFn: () => institute.campus.aiKeys() });
  const profile = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const existing = useQuery({
    queryKey: ["institute", "campus", "social-posts", editId],
    queryFn: () => institute.campus.getSocialPost(editId!),
    enabled: Boolean(editId),
  });
  const aiReady = Boolean(aiKeys.data?.api_key_configured && aiKeys.data?.enabled !== false);
  const wantGuide = typeof window !== "undefined" && new URLSearchParams(window.location.search).get("guide") === "ai";
  const isEdit = Boolean(editId);

  const [mode, setMode] = useState<"manual" | "ai">(aiReady && wantGuide && !editId ? "ai" : "manual");
  const [hydrated, setHydrated] = useState(false);
  const [guideStep, setGuideStep] = useState(0);
  const [brief, setBrief] = useState("");
  const [selectedNetworks, setSelectedNetworks] = useState<SocialNetwork[]>(["whatsapp", "instagram", "linkedin"]);
  const [previewNetwork, setPreviewNetwork] = useState<SocialNetwork>("whatsapp");
  const [mediaUrl, setMediaUrl] = useState("");
  const [texts, setTexts] = useState<Record<string, string>>(() =>
    Object.fromEntries(SOCIAL_NETWORKS.map((n) => [n, ""])),
  );
  const [selectedAccounts, setSelectedAccounts] = useState<string[]>([]);
  const [publishMode, setPublishMode] = useState<"draft" | "schedule" | "publish_now" | "pending_approval">("draft");
  const [scheduledAt, setScheduledAt] = useState(() => toLocalInputValue(new Date(Date.now() + 60 * 60 * 1000)));
  const imageRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!isEdit || !existing.data || hydrated) return;
    const row = existing.data;
    const variants = (row.variants && typeof row.variants === "object")
      ? (row.variants as Record<string, unknown>)
      : {};
    const nextTexts = Object.fromEntries(SOCIAL_NETWORKS.map((n) => [n, ""])) as Record<string, string>;
    const nets: SocialNetwork[] = [];
    for (const net of SOCIAL_NETWORKS) {
      const t = variantText(variants[net]);
      if (t) {
        nextTexts[net] = t;
        nets.push(net);
      }
    }
    if (!nets.length) {
      const body = String(row.body || "").trim();
      if (body) {
        nextTexts.linkedin = body;
        nets.push("linkedin");
      }
    }
    setTexts(nextTexts);
    if (nets.length) {
      setSelectedNetworks(nets);
      setPreviewNetwork(nets[0]);
    }
    const media = Array.isArray(row.media_urls) ? row.media_urls.map(String) : [];
    setMediaUrl(media[0] || "");
    const accountsSelected = Array.isArray(row.account_ids) ? row.account_ids.map(String) : [];
    setSelectedAccounts(accountsSelected);
    const statusKey = String(row.status || "draft");
    if (statusKey === "scheduled") {
      setPublishMode("schedule");
      if (row.scheduled_at) setScheduledAt(toLocalInputValue(new Date(String(row.scheduled_at))));
    } else if (statusKey === "pending_approval") {
      setPublishMode("pending_approval");
    } else {
      setPublishMode("draft");
    }
    setBrief(String(row.body || ""));
    setMode("manual");
    setHydrated(true);
  }, [existing.data, hydrated, isEdit]);

  const network = selectedNetworks.includes(previewNetwork) ? previewNetwork : selectedNetworks[0] || "linkedin";
  const previewText = texts[network] || "";
  const charLimit = network === "x" ? 280 : null;
  const settings = (profile.data?.settings || {}) as Record<string, unknown>;
  const brandName = String(settings.brand_name || profile.data?.name || "Your Campus");
  const logoUrl = String(settings.logo_url || "");

  const toggleNetwork = (n: SocialNetwork) => {
    setSelectedNetworks((prev) => {
      if (prev.includes(n)) {
        if (prev.length === 1) return prev; // keep at least one
        const next = prev.filter((x) => x !== n);
        if (previewNetwork === n) setPreviewNetwork(next[0]);
        return next;
      }
      setPreviewNetwork(n);
      return [...prev, n];
    });
  };

  const connectedAccounts = accounts.data?.items || [];
  const accountsForNetworks = connectedAccounts.filter((a) =>
    selectedNetworks.includes(String(a.network).toLowerCase() as SocialNetwork),
  );

  const variantsPayload = useMemo(() => {
    const out: Record<string, Record<string, unknown>> = {};
    for (const net of selectedNetworks) {
      const t = texts[net] || "";
      if (net === "instagram") out[net] = { caption: t, hashtags: [] };
      else out[net] = { text: t };
    }
    return out;
  }, [texts, selectedNetworks]);

  const bodyText =
    selectedNetworks.map((n) => texts[n]).find((t) => (t || "").trim()) ||
    SOCIAL_NETWORKS.map((n) => texts[n]).find((t) => (t || "").trim()) ||
    brief;
  const accountIds =
    selectedAccounts.length > 0
      ? selectedAccounts
      : accountsForNetworks.map((a) => String(a.id));

  const uploadImage = useMutation({
    mutationFn: (file: File) => institute.campus.uploadCourseMedia(file, "image"),
    onSuccess: (res) => {
      setMediaUrl(res.url);
      toast.success("Image uploaded.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const draft = useMutation({
    mutationFn: () => institute.campus.socialAiDraft({ brief, networks: [...selectedNetworks] }),
    onSuccess: (data) => {
      const next = { ...texts };
      for (const net of selectedNetworks) {
        const t = variantText(data.variants?.[net]);
        if (t) next[net] = t;
      }
      setTexts(next);
      setGuideStep(2);
      setPublishMode("pending_approval");
      toast.success(data.ai ? "AI draft ready — review and submit for approval." : "Draft ready");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const save = useMutation({
    mutationFn: (action: "draft" | "schedule" | "publish_now" | "pending_approval") => {
      const payload: Record<string, unknown> = {
        body: bodyText,
        variants: variantsPayload,
        media_urls: mediaUrl ? [mediaUrl] : [],
        account_ids: accountIds,
        action,
        ai_assisted: mode === "ai" || action === "pending_approval",
      };
      if (action === "schedule") {
        payload.scheduled_at = new Date(scheduledAt).toISOString();
      } else if (editId && (action === "draft" || action === "pending_approval")) {
        payload.scheduled_at = null;
      }
      if (editId) return institute.campus.updateSocialPost(editId, payload);
      return institute.campus.createSocialPost(payload);
    },
    onSuccess: (_row, action) => {
      void qc.invalidateQueries({ queryKey: ["institute", "campus", "social-posts"] });
      if (action === "publish_now") toast.success("Posted.");
      else if (action === "schedule") toast.success(isEdit ? "Schedule updated." : "Scheduled.");
      else if (action === "pending_approval") toast.success(isEdit ? "Submitted for approval." : "Submitted for institute approval.");
      else toast.success(isEdit ? "Post updated." : "Draft saved.");
      navigate("/institute/social");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const guideSteps = [
    { title: "1. Brief", body: "Describe the announcement, course, event, or offer. Keep audience and tone clear." },
    { title: "2. Generate", body: "AI writes variants for your selected networks using your institute OpenAI key." },
    { title: "3. Review", body: "Edit each network’s copy and add an image. Preview before submitting." },
    { title: "4. Approve", body: "Submit for institute approval. An admin reviews, then posts now or schedules." },
  ];

  if (isEdit && existing.isLoading) return <Spinner />;
  if (isEdit && (existing.error || !existing.data)) {
    return (
      <>
        <PageHeader
          title="Edit social post"
          description="Update caption, media, and publish options."
          actions={<ButtonLink to="/institute/social" variant="secondary">Back to posts</ButtonLink>}
        />
        <Alert kind="error">{existing.error ? errorMessage(existing.error) : "Post not found."}</Alert>
      </>
    );
  }

  return (
    <>
      <PageHeader
        title={isEdit ? "Edit social post" : "Create social post"}
        description={
          isEdit
            ? "Update caption, media, schedule, or publish options for this post."
            : "Compose once, preview per network, then save a draft, schedule, or post now."
        }
        actions={
          <ButtonLink to="/institute/social" variant="secondary">
            Back to posts
          </ButtonLink>
        }
      />

      {!isEdit && aiReady ? (
        <div className="mb-4 flex flex-wrap gap-2">
          <Button size="sm" variant={mode === "manual" ? "primary" : "secondary"} onClick={() => setMode("manual")}>
            Manual compose
          </Button>
          <Button
            size="sm"
            variant={mode === "ai" ? "primary" : "secondary"}
            onClick={() => {
              setMode("ai");
              setGuideStep(0);
              setPublishMode("pending_approval");
            }}
          >
            AI-guided post
          </Button>
        </div>
      ) : !isEdit ? (
        <div className="mb-4">
          <Alert kind="info">
            Add an OpenAI key in{" "}
            <Link className="font-medium underline" to="/institute/settings?section=openai">
              Settings → OpenAI
            </Link>{" "}
            to unlock the AI-guided create-and-approve flow.
          </Alert>
        </div>
      ) : null}

      {mode === "ai" && aiReady ? (
        <Card title="AI guide" className="mb-6">
          <ol className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {guideSteps.map((step, idx) => (
              <li
                key={step.title}
                className={`rounded-lg p-3 text-sm ring-1 ${
                  guideStep === idx ? "bg-sky-50 ring-sky-200" : "bg-slate-50 ring-slate-200/80"
                }`}
              >
                <p className="font-semibold text-slate-900">{step.title}</p>
                <p className="mt-1 text-xs text-slate-600">{step.body}</p>
              </li>
            ))}
          </ol>
          <Alert kind="info">
            AI drafts always require institute approval before they can be published or scheduled.
          </Alert>
        </Card>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Compose">
          <TextArea
            label={mode === "ai" ? "Brief for AI" : "Brief / notes"}
            value={brief}
            onChange={(v) => {
              setBrief(v);
              if (mode === "ai") setGuideStep(0);
            }}
          />
          {mode === "ai" && aiReady ? (
            <div className="mt-3">
              <Button
                variant="secondary"
                onClick={() => {
                  setGuideStep(1);
                  draft.mutate();
                }}
                disabled={draft.isPending || !brief.trim()}
                loading={draft.isPending}
              >
                Generate with AI
              </Button>
            </div>
          ) : null}

          <div className="mt-3 space-y-2">
            <p className="text-sm font-medium text-slate-800">Networks</p>
            <p className="text-xs text-slate-500">
              Check networks to include. Click a selected name to switch the live preview and copy field.
            </p>
            <div className="flex flex-wrap gap-2">
              {SOCIAL_NETWORKS.map((n) => {
                const on = selectedNetworks.includes(n);
                const previewing = network === n;
                return (
                  <div
                    key={n}
                    className={`flex items-center gap-1.5 rounded-lg px-2 py-1 text-sm ring-1 ${
                      previewing
                        ? "bg-sky-100 text-slate-900 ring-sky-400"
                        : on
                          ? "bg-sky-50 text-slate-900 ring-sky-200"
                          : "bg-white text-slate-700 ring-slate-200"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={on}
                      aria-label={`Include ${NETWORK_LABEL[n]}`}
                      onChange={() => toggleNetwork(n)}
                      className="shrink-0"
                    />
                    <button
                      type="button"
                      className="font-medium"
                      onClick={() => {
                        if (!on) toggleNetwork(n);
                        else setPreviewNetwork(n);
                      }}
                    >
                      {NETWORK_LABEL[n]}
                    </button>
                  </div>
                );
              })}
            </div>
          </div>
          <div className="mt-3">
            <TextArea
              label={`${NETWORK_LABEL[network]} copy`}
              value={texts[network]}
              onChange={(v) => {
                setTexts((t) => ({ ...t, [network]: v }));
                if (mode === "ai") setGuideStep(2);
              }}
            />
            {charLimit != null ? (
              <p className={`mt-1 text-xs ${previewText.length > charLimit ? "text-red-600" : "text-slate-500"}`}>
                {previewText.length}/{charLimit}
              </p>
            ) : null}
          </div>

          <div className="mt-3 space-y-2">
            <p className="text-sm font-medium text-slate-800">Image</p>
            <input
              ref={imageRef}
              type="file"
              accept="image/png,image/jpeg,image/webp,image/gif"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                e.target.value = "";
                if (file) uploadImage.mutate(file);
              }}
            />
            <div className="flex flex-wrap items-center gap-2">
              <Button type="button" size="sm" variant="secondary" loading={uploadImage.isPending} onClick={() => imageRef.current?.click()}>
                Upload image
              </Button>
              {mediaUrl ? (
                <Button type="button" size="sm" variant="ghost" onClick={() => setMediaUrl("")}>
                  Remove
                </Button>
              ) : null}
            </div>
            {mediaUrl ? (
              <div className="overflow-hidden rounded-lg ring-1 ring-slate-200">
                <img src={mediaSrc(mediaUrl)} alt="" className="max-h-36 w-full object-cover" />
              </div>
            ) : null}
            <TextInput label="Or paste media URL" value={mediaUrl} onChange={setMediaUrl} />
          </div>

          <div className="mt-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-medium text-slate-800">Target accounts</p>
              {accountsForNetworks.length > 0 ? (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => {
                    const ids = accountsForNetworks.map((a) => String(a.id));
                    const allSelected = ids.every((id) => selectedAccounts.includes(id));
                    setSelectedAccounts(allSelected ? [] : ids);
                  }}
                >
                  {accountsForNetworks.every((a) => selectedAccounts.includes(String(a.id))) && accountsForNetworks.length
                    ? "Clear"
                    : "Select all"}
                </Button>
              ) : null}
            </div>
            {connectedAccounts.length === 0 ? (
              <p className="text-sm text-slate-500">
                No accounts connected.{" "}
                <Link className="font-medium text-sky-700 hover:underline" to="/institute/settings?section=social">
                  Connect in Settings
                </Link>
              </p>
            ) : accountsForNetworks.length === 0 ? (
              <p className="text-sm text-slate-500">
                No connected accounts for {selectedNetworks.map((n) => NETWORK_LABEL[n]).join(", ")}. Connect those networks in Settings, or select different networks above.
              </p>
            ) : (
              accountsForNetworks.map((a) => {
                const id = String(a.id);
                const checked = selectedAccounts.includes(id);
                return (
                  <label key={id} className="flex items-center gap-2 text-sm text-slate-700">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() =>
                        setSelectedAccounts((prev) => (checked ? prev.filter((x) => x !== id) : [...prev, id]))
                      }
                    />
                    {NETWORK_LABEL[String(a.network).toLowerCase() as SocialNetwork] || String(a.network)} · {String(a.account_name)}
                  </label>
                );
              })
            )}
            <p className="text-xs text-slate-500">
              {selectedAccounts.length
                ? `${selectedAccounts.length} account${selectedAccounts.length === 1 ? "" : "s"} selected`
                : accountsForNetworks.length
                  ? "None selected — all matching accounts will be used"
                  : null}
            </p>
          </div>

          <div className="mt-4 space-y-3 border-t border-slate-100 pt-4">
            <p className="text-sm font-medium text-slate-800">Publish options</p>
            <div className="flex flex-wrap gap-2">
              {(
                mode === "ai"
                  ? [{ value: "pending_approval" as const, label: "Submit for approval" }]
                  : [
                      { value: "draft" as const, label: isEdit ? "Save as draft" : "Save draft" },
                      { value: "schedule" as const, label: "Schedule" },
                      { value: "publish_now" as const, label: "Post now" },
                      ...(isEdit
                        ? [{ value: "pending_approval" as const, label: "Submit for approval" }]
                        : []),
                    ]
              ).map(({ value, label }) => (
                <Button
                  key={value}
                  size="sm"
                  variant={publishMode === value ? "primary" : "secondary"}
                  onClick={() => setPublishMode(value)}
                >
                  {label}
                </Button>
              ))}
            </div>
            {mode === "manual" && publishMode === "schedule" ? (
              <div className="max-w-sm">
                <TextInput label="Schedule for" type="datetime-local" value={scheduledAt} onChange={setScheduledAt} />
              </div>
            ) : null}
            {mode === "ai" ? (
              <p className="text-xs text-slate-500">
                After submit, an institute admin reviews the post on the Social Studio list, then posts now or schedules.
              </p>
            ) : null}
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            <Button
              loading={save.isPending}
              disabled={!bodyText.trim() || ((publishMode === "publish_now" || publishMode === "schedule") && accountIds.length === 0)}
              onClick={() => {
                if (mode === "ai") setGuideStep(3);
                save.mutate(mode === "ai" ? "pending_approval" : publishMode);
              }}
            >
              {mode === "ai"
                ? "Submit for approval"
                : publishMode === "publish_now"
                  ? "Post now"
                  : publishMode === "schedule"
                    ? (isEdit ? "Update schedule" : "Schedule post")
                    : (isEdit ? "Save changes" : "Save draft")}
            </Button>
            <ButtonLink to="/institute/social" variant="secondary">
              Cancel
            </ButtonLink>
          </div>
        </Card>

        <Card title={`${NETWORK_LABEL[network]} preview`}>
          <div
            role="tablist"
            aria-label="Preview social network"
            className="mb-3 flex flex-wrap gap-1 rounded-lg bg-slate-100 p-1"
          >
            {(selectedNetworks.length ? selectedNetworks : [...SOCIAL_NETWORKS]).map((n) => {
              const active = network === n;
              return (
                <button
                  key={n}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setPreviewNetwork(n)}
                  className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                    active ? "bg-white text-slate-900 shadow-sm ring-1 ring-slate-200" : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {NETWORK_LABEL[n]}
                </button>
              );
            })}
          </div>
          <p className="mb-3 text-xs text-slate-500">
            Switch tabs (or click a network on the left) to preview that social layout.
          </p>
          <div
            key={network}
            role="tabpanel"
            aria-label={`${NETWORK_LABEL[network]} layout`}
            className="rounded-xl bg-slate-100 p-4 sm:p-6"
          >
            <SocialPostPreview
              network={network}
              text={previewText}
              mediaUrl={mediaUrl}
              brandName={brandName}
              logoUrl={logoUrl}
            />
          </div>
        </Card>
      </div>
    </>
  );
}

export function InstituteSocialEditPage() {
  const { id } = useParams();
  if (!id) return <Alert kind="error">Missing post id.</Alert>;
  return <InstituteSocialCreatePage editId={id} />;
}
