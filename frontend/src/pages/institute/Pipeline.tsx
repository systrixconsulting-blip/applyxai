import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Briefcase,
  Building2,
  CalendarCheck,
  ExternalLink,
  Eye,
  Mail,
  Phone,
  Search,
  Send,
  Trash2,
  Trophy,
  UserRound,
  Wallet,
} from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ConfirmDialog } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import {
  Alert,
  Badge,
  Button,
  ButtonLink,
  EmptyState,
  PageHeader,
  Spinner,
  StatCard,
  cx,
} from "../../components/ui";
import { formatDate, formatDateTime } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import { FilterChips, prettyStatus } from "./campusUi";

const APPLICATION_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  applied: "green",
  external: "blue",
  failed: "red",
  skipped: "slate",
  discovered: "slate",
  queued: "amber",
  running: "brand",
  cancelled: "slate",
};

const APP_FILTERS = [
  { value: "all", label: "All" },
  { value: "applied", label: "Applied" },
  { value: "queued", label: "Queued" },
  { value: "running", label: "Running" },
  { value: "failed", label: "Failed" },
  { value: "skipped", label: "Skipped" },
];

const PAGE_SIZE = 20;

export function InstituteApplicationsPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const search = useDebounced(q.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [deleteId, setDeleteId] = useState<string | null>(null);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const query = useMemo(
    () => ({
      q: search || undefined,
      status: status === "all" ? undefined : status,
      page,
      page_size: PAGE_SIZE,
    }),
    [search, status, page],
  );

  const dashboard = useQuery({
    queryKey: ["institute", "dashboard"],
    queryFn: institute.dashboard,
    placeholderData: keepPreviousData,
  });

  const list = useQuery({
    queryKey: ["institute", "applications", query],
    queryFn: () => institute.applications(query),
    placeholderData: keepPreviousData,
  });

  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? 0);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));

  const deleteMut = useMutation({
    mutationFn: (id: string) => institute.deleteApplication(id),
    onSuccess: () => {
      toast.success("Application removed.");
      setDeleteId(null);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "applications"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkMut = useMutation({
    mutationFn: (ids: string[]) => institute.bulkDeleteApplications(ids),
    onSuccess: (res) => {
      toast.success(`Removed ${res.deleted} application(s).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "applications"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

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

  const applied = dashboard.data?.activity?.applied ?? 0;

  return (
    <>
      <PageHeader
        title="Applications"
        description="Applications submitted for campus students across job runs."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/interviews" variant="secondary">Interviews</ButtonLink>
            <ButtonLink to="/institute/offers" variant="secondary">Offers</ButtonLink>
          </div>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <StatCard icon={<Send className="h-4 w-4" aria-hidden />} label="Applied" value={applied.toLocaleString()} sub="Submitted applications" />
        <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="Jobs found" value={(dashboard.data?.activity?.searched ?? 0).toLocaleString()} sub="Campus search matches" />
        <StatCard icon={<UserRound className="h-4 w-4" aria-hidden />} label="In this list" value={total.toLocaleString()} sub={status === "all" ? "Matching filters" : `Status: ${prettyStatus(status)}`} />
      </div>

      <section className="ax-inst-panel overflow-hidden">
        <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Application list</h2>
              <p className="mt-0.5 text-sm text-slate-500">
                {total.toLocaleString()} total · page {page}
              </p>
            </div>
            <div className="flex w-full flex-col gap-3 sm:flex-row sm:items-center lg:w-auto lg:min-w-[28rem]">
              <label className="relative block min-w-0 flex-1">
                <span className="sr-only">Search applications</span>
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                <input
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder="Search role, company, student…"
                  className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                />
              </label>
            </div>
          </div>
          <div className="mt-3">
            <FilterChips options={APP_FILTERS} value={status} onChange={setStatus} />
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
          {list.isLoading ? (
            <div className="p-6"><Spinner /></div>
          ) : list.error ? (
            <div className="p-6"><Alert kind="error">{errorMessage(list.error)}</Alert></div>
          ) : !items.length ? (
            <div className="p-6">
              <EmptyState icon={<Briefcase className="h-8 w-8" aria-hidden />} title="No applications yet">
                Applications appear after campus students start Easy Apply runs.
              </EmptyState>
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
                      <th className="px-3 py-3">Role</th>
                      <th className="px-3 py-3">Company</th>
                      <th className="px-3 py-3">Student</th>
                      <th className="px-3 py-3">Status</th>
                      <th className="px-3 py-3">Date</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {items.map((row) => {
                      const id = String(row.id || "");
                      const statusKey = String(row.status || "");
                      const isSelected = selected.has(id);
                      const assignmentId = row.assignment_id ? String(row.assignment_id) : "";
                      const jobUrl = String(row.job_url || "").trim();
                      return (
                        <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                          <td className="px-4 py-3">
                            <input
                              type="checkbox"
                              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={isSelected}
                              onChange={() => toggle(id)}
                              aria-label={`Select ${String(row.job_title || "application")}`}
                            />
                          </td>
                          <td className="px-3 py-3">
                            <p className="font-medium text-slate-900">{String(row.job_title || "Untitled role")}</p>
                            {row.location ? (
                              <p className="mt-0.5 text-xs text-slate-500">{String(row.location)}</p>
                            ) : null}
                            {statusKey === "failed" && row.failure_reason ? (
                              <p className="mt-1 max-w-xs truncate text-xs text-red-600" title={String(row.failure_reason)}>
                                {String(row.failure_reason)}
                              </p>
                            ) : null}
                          </td>
                          <td className="px-3 py-3 text-slate-700">{String(row.company || "—")}</td>
                          <td className="px-3 py-3">
                            <p className="font-medium text-slate-900">{String(row.student_name || "Student")}</p>
                            <p className="mt-0.5 text-xs text-slate-500">{String(row.student_email || "")}</p>
                          </td>
                          <td className="px-3 py-3">
                            <Badge tone={APPLICATION_STATUS_TONE[statusKey] ?? "slate"}>
                              {prettyStatus(statusKey)}
                            </Badge>
                          </td>
                          <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                            {formatDate(String(row.applied_at || row.updated_at || ""))}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap items-center justify-end gap-1.5">
                              {assignmentId ? (
                                <ButtonLink
                                  to={`/institute/students/${assignmentId}`}
                                  size="sm"
                                  variant="secondary"
                                >
                                  <Eye className="h-3.5 w-3.5" aria-hidden />
                                  <span className="sr-only sm:not-sr-only sm:ml-1.5">Student</span>
                                </ButtonLink>
                              ) : null}
                              {jobUrl ? (
                                <a
                                  href={jobUrl}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1.5 rounded-lg bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                                >
                                  <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                                  Job
                                </a>
                              ) : null}
                              <Button
                                size="sm"
                                variant="danger"
                                title="Delete application"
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
                <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} />
              </div>
            </>
          )}
        </div>
      </section>

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete application?"
        message="This removes the application record for this campus student. It cannot be undone."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteId && deleteMut.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete selected applications?"
        message={`Permanently remove ${selected.size} application record(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkMut.isPending}
        onConfirm={() => bulkMut.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

const INTERVIEW_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  scheduled: "blue",
  completed: "green",
  cancelled: "slate",
  no_show: "red",
};

const INTERVIEW_MODE: Record<string, string> = {
  video: "Video call",
  phone: "Phone",
  onsite: "On-site",
  assessment: "Assessment",
};

const INTERVIEW_FILTERS = [
  { value: "all", label: "All" },
  { value: "scheduled", label: "Scheduled" },
  { value: "completed", label: "Completed" },
  { value: "cancelled", label: "Cancelled" },
  { value: "no_show", label: "No show" },
];

export function InstituteInterviewsPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const search = useDebounced(q.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [deleteId, setDeleteId] = useState<string | null>(null);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const query = useMemo(
    () => ({
      q: search || undefined,
      status: status === "all" ? undefined : status,
      page,
      page_size: PAGE_SIZE,
    }),
    [search, status, page],
  );

  const list = useQuery({
    queryKey: ["institute", "interviews", query],
    queryFn: () => institute.interviews(query),
    placeholderData: keepPreviousData,
  });

  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? 0);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const scheduledCount = items.filter((row) => String(row.status || "") === "scheduled").length;

  const deleteMut = useMutation({
    mutationFn: (id: string) => institute.deleteInterview(id),
    onSuccess: () => {
      toast.success("Interview removed.");
      setDeleteId(null);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "interviews"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkMut = useMutation({
    mutationFn: (ids: string[]) => institute.bulkDeleteInterviews(ids),
    onSuccess: (res) => {
      toast.success(`Removed ${res.deleted} interview(s).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "interviews"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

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

  return (
    <>
      <PageHeader
        title="Interviews"
        description="Interviews tracked for students on this campus roster."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/applications" variant="secondary">Applications</ButtonLink>
            <ButtonLink to="/institute/offers" variant="secondary">Offers</ButtonLink>
          </div>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <StatCard icon={<CalendarCheck className="h-4 w-4" aria-hidden />} label="All interviews" value={total.toLocaleString()} sub="Matching filters" />
        <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="On this page" value={items.length.toLocaleString()} sub={status === "all" ? "Current page" : `Status: ${prettyStatus(status)}`} />
        <StatCard icon={<UserRound className="h-4 w-4" aria-hidden />} label="Scheduled here" value={scheduledCount.toLocaleString()} sub="On current page" />
      </div>

      <section className="ax-inst-panel overflow-hidden">
        <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Interview list</h2>
              <p className="mt-0.5 text-sm text-slate-500">
                {total.toLocaleString()} total · page {page}
              </p>
            </div>
            <div className="flex w-full flex-col gap-3 sm:flex-row sm:items-center lg:w-auto lg:min-w-[28rem]">
              <label className="relative block min-w-0 flex-1">
                <span className="sr-only">Search interviews</span>
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                <input
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder="Search role, company, student…"
                  className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                />
              </label>
            </div>
          </div>
          <div className="mt-3">
            <FilterChips options={INTERVIEW_FILTERS} value={status} onChange={setStatus} />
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
          {list.isLoading ? (
            <div className="p-6"><Spinner /></div>
          ) : list.error ? (
            <div className="p-6"><Alert kind="error">{errorMessage(list.error)}</Alert></div>
          ) : !items.length ? (
            <div className="p-6">
              <EmptyState icon={<CalendarCheck className="h-8 w-8" aria-hidden />} title="No interview activity yet">
                Interviews appear when campus students track interview rounds.
              </EmptyState>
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
                      <th className="px-3 py-3">Role</th>
                      <th className="px-3 py-3">Company</th>
                      <th className="px-3 py-3">Student</th>
                      <th className="px-3 py-3">Round</th>
                      <th className="px-3 py-3">Status</th>
                      <th className="px-3 py-3">Scheduled</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {items.map((row) => {
                      const id = String(row.id || "");
                      const statusKey = String(row.status || "");
                      const modeKey = String(row.mode || "");
                      const isSelected = selected.has(id);
                      const assignmentId = row.assignment_id ? String(row.assignment_id) : "";
                      return (
                        <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                          <td className="px-4 py-3">
                            <input
                              type="checkbox"
                              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={isSelected}
                              onChange={() => toggle(id)}
                              aria-label={`Select ${String(row.job_title || "interview")}`}
                            />
                          </td>
                          <td className="px-3 py-3">
                            <p className="font-medium text-slate-900">{String(row.job_title || "Interview")}</p>
                            {modeKey ? (
                              <p className="mt-0.5 text-xs text-slate-500">
                                {INTERVIEW_MODE[modeKey] ?? prettyStatus(modeKey)}
                              </p>
                            ) : null}
                          </td>
                          <td className="px-3 py-3 text-slate-700">{String(row.company || "—")}</td>
                          <td className="px-3 py-3">
                            <p className="font-medium text-slate-900">{String(row.student_name || "Student")}</p>
                            <p className="mt-0.5 text-xs text-slate-500">{String(row.student_email || "")}</p>
                          </td>
                          <td className="px-3 py-3 text-slate-700">
                            {String(row.round_name || "—")}
                          </td>
                          <td className="px-3 py-3">
                            <Badge tone={INTERVIEW_STATUS_TONE[statusKey] ?? "slate"}>
                              {prettyStatus(statusKey)}
                            </Badge>
                          </td>
                          <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                            {row.scheduled_at ? formatDate(String(row.scheduled_at)) : "Unscheduled"}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap items-center justify-end gap-1.5">
                              {assignmentId ? (
                                <ButtonLink
                                  to={`/institute/students/${assignmentId}`}
                                  size="sm"
                                  variant="secondary"
                                >
                                  <Eye className="h-3.5 w-3.5" aria-hidden />
                                  <span className="sr-only sm:not-sr-only sm:ml-1.5">Student</span>
                                </ButtonLink>
                              ) : null}
                              <Button
                                size="sm"
                                variant="danger"
                                title="Delete interview"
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
                <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} />
              </div>
            </>
          )}
        </div>
      </section>

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete interview?"
        message="This removes the interview record for this campus student. It cannot be undone."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteId && deleteMut.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete selected interviews?"
        message={`Permanently remove ${selected.size} interview record(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkMut.isPending}
        onConfirm={() => bulkMut.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

const OFFER_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  offered: "blue",
  negotiating: "amber",
  accepted: "green",
  declined: "red",
  withdrawn: "slate",
};

const OFFER_FILTERS = [
  { value: "all", label: "All" },
  { value: "offered", label: "Offered" },
  { value: "negotiating", label: "Negotiating" },
  { value: "accepted", label: "Accepted" },
  { value: "declined", label: "Declined" },
  { value: "withdrawn", label: "Withdrawn" },
];

export function InstituteOffersPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const search = useDebounced(q.trim(), 300);
  const [status, setStatus] = useState("all");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [confirmBulk, setConfirmBulk] = useState(false);
  const [deleteId, setDeleteId] = useState<string | null>(null);

  useEffect(() => {
    setPage(1);
    setSelected(new Set());
  }, [search, status]);

  const query = useMemo(
    () => ({
      q: search || undefined,
      status: status === "all" ? undefined : status,
      page,
      page_size: PAGE_SIZE,
    }),
    [search, status, page],
  );

  const list = useQuery({
    queryKey: ["institute", "offers", query],
    queryFn: () => institute.offers(query),
    placeholderData: keepPreviousData,
  });

  const items = list.data?.items ?? [];
  const total = Number(list.data?.total ?? 0);
  const idsOnPage = items.map((row) => String(row.id || "")).filter(Boolean);
  const allOnPageSelected = idsOnPage.length > 0 && idsOnPage.every((id) => selected.has(id));
  const acceptedCount = items.filter((row) => String(row.status || "") === "accepted").length;

  const deleteMut = useMutation({
    mutationFn: (id: string) => institute.deleteOffer(id),
    onSuccess: () => {
      toast.success("Offer removed.");
      setDeleteId(null);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "offers"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkMut = useMutation({
    mutationFn: (ids: string[]) => institute.bulkDeleteOffers(ids),
    onSuccess: (res) => {
      toast.success(`Removed ${res.deleted} offer(s).`);
      setConfirmBulk(false);
      setSelected(new Set());
      void qc.invalidateQueries({ queryKey: ["institute", "offers"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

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

  return (
    <>
      <PageHeader
        title="Offers"
        description="Offers recorded for campus students."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/applications" variant="secondary">Applications</ButtonLink>
            <ButtonLink to="/institute/interviews" variant="secondary">Interviews</ButtonLink>
          </div>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <StatCard icon={<Trophy className="h-4 w-4" aria-hidden />} label="All offers" value={total.toLocaleString()} sub="Matching filters" />
        <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="On this page" value={items.length.toLocaleString()} sub={status === "all" ? "Current page" : `Status: ${prettyStatus(status)}`} />
        <StatCard icon={<UserRound className="h-4 w-4" aria-hidden />} label="Accepted here" value={acceptedCount.toLocaleString()} sub="On current page" />
      </div>

      <section className="ax-inst-panel overflow-hidden">
        <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Offer list</h2>
              <p className="mt-0.5 text-sm text-slate-500">
                {total.toLocaleString()} total · page {page}
              </p>
            </div>
            <div className="flex w-full flex-col gap-3 sm:flex-row sm:items-center lg:w-auto lg:min-w-[28rem]">
              <label className="relative block min-w-0 flex-1">
                <span className="sr-only">Search offers</span>
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                <input
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder="Search role, company, student…"
                  className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                />
              </label>
            </div>
          </div>
          <div className="mt-3">
            <FilterChips options={OFFER_FILTERS} value={status} onChange={setStatus} />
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
          {list.isLoading ? (
            <div className="p-6"><Spinner /></div>
          ) : list.error ? (
            <div className="p-6"><Alert kind="error">{errorMessage(list.error)}</Alert></div>
          ) : !items.length ? (
            <div className="p-6">
              <EmptyState icon={<Trophy className="h-8 w-8" aria-hidden />} title="No offers recorded yet">
                Offers appear when campus students log offer outcomes.
              </EmptyState>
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
                      <th className="px-3 py-3">Role</th>
                      <th className="px-3 py-3">Company</th>
                      <th className="px-3 py-3">Student</th>
                      <th className="px-3 py-3">Compensation</th>
                      <th className="px-3 py-3">Status</th>
                      <th className="px-3 py-3">Offered</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {items.map((row) => {
                      const id = String(row.id || "");
                      const statusKey = String(row.status || "");
                      const isSelected = selected.has(id);
                      const assignmentId = row.assignment_id ? String(row.assignment_id) : "";
                      return (
                        <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                          <td className="px-4 py-3">
                            <input
                              type="checkbox"
                              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                              checked={isSelected}
                              onChange={() => toggle(id)}
                              aria-label={`Select ${String(row.job_title || "offer")}`}
                            />
                          </td>
                          <td className="px-3 py-3">
                            <p className="font-medium text-slate-900">{String(row.job_title || "Offer")}</p>
                          </td>
                          <td className="px-3 py-3 text-slate-700">{String(row.company || "—")}</td>
                          <td className="px-3 py-3">
                            <p className="font-medium text-slate-900">{String(row.student_name || "Student")}</p>
                            <p className="mt-0.5 text-xs text-slate-500">{String(row.student_email || "")}</p>
                          </td>
                          <td className="px-3 py-3 text-slate-700">
                            {String(row.compensation || "—")}
                          </td>
                          <td className="px-3 py-3">
                            <Badge tone={OFFER_STATUS_TONE[statusKey] ?? "slate"}>
                              {prettyStatus(statusKey)}
                            </Badge>
                          </td>
                          <td className="px-3 py-3 whitespace-nowrap text-slate-600">
                            {row.offered_on ? formatDate(String(row.offered_on)) : "—"}
                          </td>
                          <td className="px-4 py-3">
                            <div className="flex flex-wrap items-center justify-end gap-1.5">
                              <ButtonLink
                                to={`/institute/offers/${id}`}
                                size="sm"
                                variant="secondary"
                              >
                                <Eye className="h-3.5 w-3.5" aria-hidden />
                                <span className="sr-only sm:not-sr-only sm:ml-1.5">View</span>
                              </ButtonLink>
                              {assignmentId ? (
                                <ButtonLink
                                  to={`/institute/students/${assignmentId}`}
                                  size="sm"
                                  variant="ghost"
                                >
                                  <UserRound className="h-3.5 w-3.5" aria-hidden />
                                  <span className="sr-only sm:not-sr-only sm:ml-1.5">Student</span>
                                </ButtonLink>
                              ) : null}
                              <Button
                                size="sm"
                                variant="danger"
                                title="Delete offer"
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
                <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} />
              </div>
            </>
          )}
        </div>
      </section>

      <ConfirmDialog
        open={Boolean(deleteId)}
        title="Delete offer?"
        message="This removes the offer record for this campus student. It cannot be undone."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteId && deleteMut.mutate(deleteId)}
        onClose={() => setDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulk}
        title="Delete selected offers?"
        message={`Permanently remove ${selected.size} offer record(s)?`}
        confirmLabel="Delete selected"
        danger
        loading={bulkMut.isPending}
        onConfirm={() => bulkMut.mutate([...selected])}
        onClose={() => setConfirmBulk(false)}
      />
    </>
  );
}

function OfferDetailRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-1 break-words text-sm text-slate-800">{children || <span className="text-slate-400">Not set</span>}</dd>
    </div>
  );
}

export function InstituteOfferPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const qc = useQueryClient();
  const [confirmDelete, setConfirmDelete] = useState(false);

  const detail = useQuery({
    queryKey: ["institute", "offers", id],
    queryFn: () => institute.offer(id),
    enabled: Boolean(id),
  });

  const deleteMut = useMutation({
    mutationFn: () => institute.deleteOffer(id),
    onSuccess: () => {
      toast.success("Offer removed.");
      void qc.invalidateQueries({ queryKey: ["institute", "offers"] });
      navigate("/institute/offers");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (detail.isLoading) return <Spinner />;
  if (detail.error || !detail.data) {
    return (
      <>
        <PageHeader
          title="Offer"
          description="Offer details for a campus student."
          actions={
            <ButtonLink to="/institute/offers" variant="secondary">
              <ArrowLeft className="h-4 w-4" aria-hidden /> Back to offers
            </ButtonLink>
          }
        />
        <Alert kind="error">{detail.error ? errorMessage(detail.error) : "Offer not found."}</Alert>
      </>
    );
  }

  const row = detail.data;
  const statusKey = String(row.status || "");
  const assignmentId = row.assignment_id ? String(row.assignment_id) : "";
  const studentName = String(row.student_name || "Student");
  const studentEmail = String(row.student_email || "");
  const studentPhone = String(row.student_phone || "");
  const notes = String(row.notes || "").trim();

  return (
    <>
      <PageHeader
        title={String(row.job_title || "Offer")}
        description={`${String(row.company || "Company")} · offer for ${studentName}`}
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/offers" variant="secondary">
              <ArrowLeft className="h-4 w-4" aria-hidden /> Back
            </ButtonLink>
            {assignmentId ? (
              <ButtonLink to={`/institute/students/${assignmentId}`} variant="secondary">
                <UserRound className="h-4 w-4" aria-hidden /> Student
              </ButtonLink>
            ) : null}
            <Button variant="danger" onClick={() => setConfirmDelete(true)}>
              <Trash2 className="h-4 w-4" aria-hidden /> Delete
            </Button>
          </div>
        }
      />

      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          icon={<Trophy className="h-4 w-4" aria-hidden />}
          label="Status"
          value={prettyStatus(statusKey)}
          sub="Current offer stage"
        />
        <StatCard
          icon={<Wallet className="h-4 w-4" aria-hidden />}
          label="Compensation"
          value={String(row.compensation || "—")}
          sub="Recorded package"
        />
        <StatCard
          icon={<CalendarCheck className="h-4 w-4" aria-hidden />}
          label="Offered on"
          value={row.offered_on ? formatDate(String(row.offered_on)) : "—"}
          sub="Offer date"
        />
        <StatCard
          icon={<Briefcase className="h-4 w-4" aria-hidden />}
          label="Joining on"
          value={row.joining_on ? formatDate(String(row.joining_on)) : "—"}
          sub="Start date"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <section className="ax-inst-panel overflow-hidden">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-slate-900">Offer details</h2>
              <Badge tone={OFFER_STATUS_TONE[statusKey] ?? "slate"}>{prettyStatus(statusKey)}</Badge>
            </div>
            <p className="mt-0.5 text-sm text-slate-500">Role, employer, and timeline for this offer.</p>
          </div>
          <div className="px-4 py-5 sm:px-5">
            <dl className="grid gap-5 sm:grid-cols-2">
              <OfferDetailRow label="Role">
                <span className="inline-flex items-center gap-1.5 font-medium text-slate-900">
                  <Briefcase className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                  {String(row.job_title || "Untitled role")}
                </span>
              </OfferDetailRow>
              <OfferDetailRow label="Company">
                <span className="inline-flex items-center gap-1.5 font-medium text-slate-900">
                  <Building2 className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                  {String(row.company || "—")}
                </span>
              </OfferDetailRow>
              <OfferDetailRow label="Compensation">{String(row.compensation || "")}</OfferDetailRow>
              <OfferDetailRow label="Status">
                <Badge tone={OFFER_STATUS_TONE[statusKey] ?? "slate"}>{prettyStatus(statusKey)}</Badge>
              </OfferDetailRow>
              <OfferDetailRow label="Offered on">
                {row.offered_on ? formatDate(String(row.offered_on)) : ""}
              </OfferDetailRow>
              <OfferDetailRow label="Joining on">
                {row.joining_on ? formatDate(String(row.joining_on)) : ""}
              </OfferDetailRow>
              <OfferDetailRow label="Recorded">
                {row.created_at ? formatDateTime(String(row.created_at)) : ""}
              </OfferDetailRow>
              <OfferDetailRow label="Updated">
                {row.updated_at ? formatDateTime(String(row.updated_at)) : ""}
              </OfferDetailRow>
            </dl>

            <div className="mt-6">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">Notes</p>
              {notes ? (
                <div className="rounded-2xl bg-gradient-to-br from-slate-50 via-white to-slate-50/60 px-5 py-5 text-sm leading-7 text-slate-800 shadow-sm ring-1 ring-slate-200/80 whitespace-pre-wrap break-words">
                  {notes}
                </div>
              ) : (
                <p className="rounded-xl bg-slate-50 px-4 py-3 text-sm text-slate-500 ring-1 ring-slate-200/70">
                  No notes recorded for this offer.
                </p>
              )}
            </div>
          </div>
        </section>

        <aside className="space-y-6">
          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 px-4 py-4 sm:px-5">
              <h2 className="text-base font-semibold text-slate-900">Student</h2>
              <p className="mt-0.5 text-sm text-slate-500">Campus candidate linked to this offer.</p>
            </div>
            <div className="px-4 py-5 sm:px-5">
              <p className="text-lg font-semibold text-slate-900">{studentName}</p>
              <div className="mt-3 space-y-2 text-sm">
                {studentEmail ? (
                  <a className="flex items-center gap-2 text-brand-700 hover:underline" href={`mailto:${studentEmail}`}>
                    <Mail className="h-3.5 w-3.5" aria-hidden />
                    {studentEmail}
                  </a>
                ) : (
                  <p className="text-slate-400">No email on file</p>
                )}
                {studentPhone ? (
                  <a className="flex items-center gap-2 text-slate-700 hover:underline" href={`tel:${studentPhone}`}>
                    <Phone className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                    {studentPhone}
                  </a>
                ) : null}
              </div>
              {assignmentId ? (
                <div className="mt-4">
                  <ButtonLink to={`/institute/students/${assignmentId}`} size="sm">
                    <Eye className="h-3.5 w-3.5" aria-hidden /> Open student profile
                  </ButtonLink>
                </div>
              ) : null}
            </div>
          </section>

          <section className="ax-inst-panel px-4 py-4 sm:px-5">
            <h2 className="text-base font-semibold text-slate-900">Pipeline</h2>
            <p className="mt-1 text-sm text-slate-500">Jump back to related campus lists.</p>
            <div className="mt-4 flex flex-wrap gap-2">
              <ButtonLink to="/institute/offers" size="sm" variant="secondary">All offers</ButtonLink>
              <ButtonLink to="/institute/interviews" size="sm" variant="secondary">Interviews</ButtonLink>
              <ButtonLink to="/institute/applications" size="sm" variant="secondary">Applications</ButtonLink>
            </div>
            <p className="mt-4 text-xs text-slate-400">
              Offer id <Link to={`/institute/offers/${id}`} className="font-mono text-slate-500 hover:underline">{id}</Link>
            </p>
          </section>
        </aside>
      </div>

      <ConfirmDialog
        open={confirmDelete}
        title="Delete offer?"
        message="This removes the offer record for this campus student. It cannot be undone."
        confirmLabel="Delete"
        danger
        loading={deleteMut.isPending}
        onConfirm={() => deleteMut.mutate()}
        onClose={() => setConfirmDelete(false)}
      />
    </>
  );
}
