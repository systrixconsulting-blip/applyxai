import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Building, CheckCircle2, Clock3, Download, ExternalLink, FileDown, GitMerge, Image, IndianRupee, Laptop, ListChecks, Pencil, Radar, Receipt, Search, Sparkles, Square, Trash2, Undo2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Select, TextInput } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, ButtonLink, Card, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { formatDate, formatDateTime, formatMoney, formatRelative, safeExternalUrl, STATUS_LABELS, STATUS_TONES } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { ApiError, buildUrl, errorMessage } from "../../services/api";
import { admin, plans as plansApi } from "../../services/endpoints";
import { APPLICATION_STATUSES, type AdminPayment, type AdminRun, type ApplicationStatus, type SubscriptionStatus } from "../../types";
import { CompanyEditModal, CompanyMergeModal } from "./CompanyModals";
import { FilterChip, FilterChipBrand, PAGE_SIZE, providerLabel, RUN_LABELS, RUN_TONES, SUB_LABELS, SubBadge, Table, Td, UserLink } from "./shared";

// ------------------------------------------------------------------------------------------ subscriptions
const SUB_STATUSES: SubscriptionStatus[] = ["active", "pending", "past_due", "trialing", "cancelled", "expired"];

function AdminSubscriptionFilters({ status, plan, onStatus, onPlan }: {
  status: SubscriptionStatus | "";
  plan: string;
  onStatus: (v: SubscriptionStatus | "") => void;
  onPlan: (v: string) => void;
}) {
  const { data: plans } = useQuery({ queryKey: ["plans"], queryFn: plansApi.list, staleTime: 5 * 60 * 1000 });
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_minmax(0,14rem)] lg:items-end">
      <div>
        <span className="mb-2 block text-sm font-medium text-slate-700">Status</span>
        <div className="flex flex-wrap gap-2">
          <FilterChip active={status === ""} onClick={() => onStatus("")}>All</FilterChip>
          {SUB_STATUSES.map((s) => (
            <FilterChipBrand key={s} active={status === s} onClick={() => onStatus(status === s ? "" : s)}>
              {SUB_LABELS[s]}
            </FilterChipBrand>
          ))}
        </div>
      </div>
      <Select label="Plan" value={plan} onChange={onPlan}
              options={[{ value: "", label: "All plans" }, ...(plans ?? []).map((p) => ({ value: p.code, label: p.name }))]} />
    </div>
  );
}

function ProviderBadge({ provider }: { provider: string }) {
  const tone = provider === "admin" ? "blue" : provider === "null" ? "amber" : "slate";
  return <Badge tone={tone}>{providerLabel(provider)}</Badge>;
}

export function AdminSubscriptionsPage() {
  const [status, setStatus] = useState<SubscriptionStatus | "">("");
  const [plan, setPlan] = useState("");
  const [page, setPage] = useState(1);
  const query = { status, plan: plan || undefined, page, page_size: PAGE_SIZE };
  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: ["admin", "subscriptions", query], queryFn: () => admin.subscriptions(query), placeholderData: keepPreviousData,
  });
  const hasFilters = Boolean(status || plan);
  const resetPage = () => setPage(1);

  return (
    <>
      <PageHeader title="Subscriptions" description="Paid, trial, and complimentary plans across all accounts." />
      <Card>
        <AdminSubscriptionFilters
          status={status}
          plan={plan}
          onStatus={(v) => { setStatus(v); resetPage(); }}
          onPlan={(v) => { setPlan(v); resetPage(); }}
        />
        {hasFilters && (
          <p className="mt-3 text-xs text-slate-500">
            Filtering{status ? ` · ${SUB_LABELS[status]}` : ""}{plan ? ` · ${plan}` : ""}.{" "}
            <button type="button" className="font-medium text-brand-700 hover:underline"
                    onClick={() => { setStatus(""); setPlan(""); resetPage(); }}>Clear filters</button>
          </p>
        )}
      </Card>

      <div className="mt-6">
        {isLoading ? <Spinner /> : error || !data ? <Alert kind="error">{errorMessage(error)}</Alert> : data.total === 0 ? (
          <Card>
            <EmptyState icon={<Receipt className="h-10 w-10" />} title="No subscriptions found">
              {hasFilters ? "Try different filters." : "Subscriptions appear when users upgrade or receive a complimentary plan."}
            </EmptyState>
          </Card>
        ) : (
          <Card className={cx(isFetching && "opacity-70 transition-opacity")}>
            <p className="mb-4 text-sm text-slate-600">
              Showing <span className="font-medium text-slate-900">{data.items.length}</span> of{" "}
              <span className="font-medium text-slate-900">{data.total.toLocaleString()}</span> subscriptions
            </p>
            <Table head={["User", "Plan", "Status", "Source", "Current period"]} dim={isFetching}>
              {data.items.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50/80">
                  <Td className="whitespace-nowrap"><UserLink id={s.user_id} email={s.user_email} /></Td>
                  <Td>
                    <p className="font-medium text-slate-900">{s.plan.name}</p>
                    <p className="text-xs text-slate-500">
                      {formatMoney(s.plan.price_cents, s.plan.currency)} / {s.plan.interval}
                    </p>
                  </Td>
                  <Td>
                    <div className="flex flex-wrap gap-1">
                      <SubBadge sub={s} />
                      {s.cancel_at_period_end && s.provider !== "admin" && s.status === "active" && (
                        <Badge tone="amber">Won&apos;t renew</Badge>
                      )}
                    </div>
                  </Td>
                  <Td><ProviderBadge provider={s.provider} /></Td>
                  <Td className="whitespace-nowrap text-slate-600">
                    <p>{formatDate(s.current_period_start ?? s.created_at)}</p>
                    <p className="text-xs text-slate-500">through {formatDate(s.current_period_end) || "—"}</p>
                  </Td>
                </tr>
              ))}
            </Table>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </Card>
        )}
      </div>
    </>
  );
}

// ------------------------------------------------------------------------------------------ payments
const PAYMENT_STATUSES = ["captured", "failed", "authorized", "refunded"] as const;

function AdminPaymentFilters({ status, q, onStatus, onQ }: {
  status: string;
  q: string;
  onStatus: (v: string) => void;
  onQ: (v: string) => void;
}) {
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_minmax(0,14rem)] lg:items-end">
      <div>
        <span className="mb-2 block text-sm font-medium text-slate-700">Status</span>
        <div className="flex flex-wrap gap-2">
          <FilterChip active={status === ""} onClick={() => onStatus("")}>All</FilterChip>
          {PAYMENT_STATUSES.map((s) => (
            <FilterChipBrand key={s} active={status === s} onClick={() => onStatus(status === s ? "" : s)}>
              {s === "captured" ? "Paid" : s.charAt(0).toUpperCase() + s.slice(1)}
            </FilterChipBrand>
          ))}
        </div>
      </div>
      <TextInput label="User email" value={q} onChange={onQ} placeholder="Search by email" />
    </div>
  );
}

function RefundModal({ payment, onClose }: { payment: AdminPayment | null; onClose: () => void }) {
  const client = useQueryClient();
  const toast = useToast();
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [recordOnly, setRecordOnly] = useState(false);
  const remaining = payment ? payment.amount_cents - (payment.refunded_cents ?? 0) : 0;
  const cents = amount.trim() ? Math.round(Number(amount) * 100) : remaining;
  const refund = useMutation({
    mutationFn: () => admin.refundPayment(payment!.id, { amount_cents: amount.trim() ? cents : undefined, reason: reason.trim(), record_only: recordOnly }),
    onSuccess: () => {
      toast.success(recordOnly ? "Refund recorded." : "Refund sent to the payment provider.");
      void client.invalidateQueries({ queryKey: ["admin"] });
      setAmount(""); setReason(""); setRecordOnly(false);
      onClose();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const invalid = !(cents > 0 && cents <= remaining) || reason.trim().length < 4;
  return (
    <Modal open={payment !== null} onClose={onClose} title="Refund payment" footer={(
      <>
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button variant="danger" loading={refund.isPending} disabled={invalid} onClick={() => refund.mutate()}>
          {recordOnly ? "Record refund" : "Refund"} {Number.isFinite(cents) && cents > 0 ? formatMoney(cents, payment?.currency ?? "INR") : ""}
        </Button>
      </>
    )}>
      {payment && (
        <div className="space-y-3">
          <p className="text-sm text-slate-600">
            {payment.user_email} paid {formatMoney(payment.amount_cents, payment.currency)}.
            {(payment.refunded_cents ?? 0) > 0 && <> Already refunded {formatMoney(payment.refunded_cents ?? 0, payment.currency)}.</>}
            {" "}You can refund up to {formatMoney(remaining, payment.currency)}.
          </p>
          <TextInput label={`Amount (leave blank to refund ${formatMoney(remaining, payment.currency)})`} value={amount} onChange={setAmount} inputMode="decimal" />
          <TextInput label="Reason (saved in the audit log)" value={reason} onChange={setReason} />
          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input type="checkbox" className="mt-1" checked={recordOnly} onChange={(e) => setRecordOnly(e.target.checked)} />
            <span>I already refunded this in the provider&apos;s dashboard. Only record it here; do not send money again.</span>
          </label>
        </div>
      )}
    </Modal>
  );
}

export function AdminPaymentsPage() {
  const [refunding, setRefunding] = useState<AdminPayment | null>(null);
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");
  const search = useDebounced(q.trim());
  const [page, setPage] = useState(1);
  const query = { status: status || undefined, q: search || undefined, page, page_size: PAGE_SIZE };
  const analytics = useQuery({ queryKey: ["admin", "analytics"], queryFn: admin.analytics, staleTime: 60_000 });
  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: ["admin", "payments", query], queryFn: () => admin.payments(query), placeholderData: keepPreviousData,
  });
  const hasFilters = Boolean(status || search);
  const resetPage = () => setPage(1);

  return (
    <>
      <PageHeader
        title="Payment history"
        description="Every charge reported by Razorpay or your configured provider — same totals as the billing overview."
      />
      {analytics.data && (
        <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Card className="!py-4">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Collected (30 days)</p>
            <p className="mt-1 flex items-center gap-2 text-lg font-semibold text-slate-900">
              <IndianRupee className="h-4 w-4 text-brand-600" aria-hidden />
              {Object.entries(analytics.data.revenue_30d_cents).filter(([, v]) => v > 0).map(([c, v]) => formatMoney(v, c)).join(" + ") || formatMoney(0, "INR")}
            </p>
          </Card>
          <Card className="!py-4">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Past-due subscriptions</p>
            <p className="mt-1 text-lg font-semibold text-slate-900">{analytics.data.subscriptions.past_due.toLocaleString()}</p>
          </Card>
          <Card className="!py-4">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">On a paid plan</p>
            <p className="mt-1 text-lg font-semibold text-slate-900">
              {analytics.data.subscriptions.by_plan.reduce((n, p) => n + p.count, 0).toLocaleString()}
            </p>
          </Card>
        </div>
      )}
      <Card>
        <AdminPaymentFilters
          status={status}
          q={q}
          onStatus={(v) => { setStatus(v); resetPage(); }}
          onQ={(v) => { setQ(v); resetPage(); }}
        />
        {hasFilters && (
          <p className="mt-3 text-xs text-slate-500">
            Filtering{status ? ` · ${status}` : ""}{search ? ` · ${search}` : ""}.{" "}
            <button type="button" className="font-medium text-brand-700 hover:underline"
                    onClick={() => { setStatus(""); setQ(""); resetPage(); }}>Clear filters</button>
          </p>
        )}
      </Card>

      <div className="mt-6">
        {isLoading ? <Spinner /> : error || !data ? <Alert kind="error">{errorMessage(error)}</Alert> : data.total === 0 ? (
          <Card>
            <EmptyState icon={<Receipt className="h-10 w-10" />} title="No payments found">
              {hasFilters ? "Try different filters." : "Payments appear when users complete checkout or renewals are charged."}
            </EmptyState>
          </Card>
        ) : (
          <Card className={cx(isFetching && "opacity-70 transition-opacity")}>
            <p className="mb-4 text-sm text-slate-600">
              Showing <span className="font-medium text-slate-900">{data.items.length}</span> of{" "}
              <span className="font-medium text-slate-900">{data.total.toLocaleString()}</span> payments
            </p>
            <Table head={["User", "Date", "Description", "Amount", "Status", "Provider", ""]} dim={isFetching}>
              {data.items.map((p: AdminPayment) => (
                <tr key={p.id} className="hover:bg-slate-50/80">
                  <Td className="whitespace-nowrap"><UserLink id={p.user_id} email={p.user_email} /></Td>
                  <Td className="whitespace-nowrap text-slate-600">{formatDateTime(p.paid_at)}</Td>
                  <Td>
                    {p.description || "Subscription"}
                    {p.method ? <span className="text-slate-500"> ({p.method.toUpperCase()})</span> : null}
                  </Td>
                  <Td className="whitespace-nowrap font-medium">{formatMoney(p.amount_cents, p.currency)}</Td>
                  <Td>
                    <Badge tone={p.status === "captured" ? "green" : p.status === "failed" ? "red" : "slate"}>{p.status || "—"}</Badge>
                  </Td>
                  <Td><ProviderBadge provider={p.provider} /></Td>
                  <Td className="whitespace-nowrap">
                    {(p.refunded_cents ?? 0) > 0 && <p className="mb-1 text-xs text-slate-500">Refunded {formatMoney(p.refunded_cents ?? 0, p.currency)}</p>}
                    {p.status === "captured" && p.amount_cents > (p.refunded_cents ?? 0) && (
                      <Button size="sm" variant="secondary" onClick={() => setRefunding(p)}><Undo2 className="h-4 w-4" aria-hidden /> Refund</Button>
                    )}
                  </Td>
                </tr>
              ))}
            </Table>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </Card>
        )}
      </div>
      <RefundModal payment={refunding} onClose={() => setRefunding(null)} />
    </>
  );
}

// ------------------------------------------------------------------------------------------ runs
const RUN_FILTERS = [
  { value: "", label: "All runs" },
  { value: "active", label: "In progress" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Stopped" },
] as const;

const STOP_REASONS: Record<AdminRun["stop_reason"], string> = {
  "": "", user: "Stopped by the user", plan_limit: "Stopped at the monthly limit", admin: "Stopped by ApplyXAI support",
};

function AdminRunFilters({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div>
      <span className="mb-2 block text-sm font-medium text-slate-700">Status</span>
      <div className="flex flex-wrap gap-2">
        {RUN_FILTERS.map((f) => {
          const active = value === f.value;
          const Chip = f.value === "" ? FilterChip : FilterChipBrand;
          return (
            <Chip
              key={f.value || "all"}
              active={active}
              onClick={() => onChange(f.value === "" ? "" : value === f.value ? "" : f.value)}
            >
              {f.label}
            </Chip>
          );
        })}
      </div>
    </div>
  );
}

function RunResults({ applied, failed, skipped }: { applied: number; failed: number; skipped: number }) {
  return (
    <div className="flex flex-wrap gap-x-3 gap-y-1 text-xs">
      <span className="font-medium text-emerald-700">{applied} applied</span>
      <span className="text-red-700">{failed} failed</span>
      <span className="text-slate-600">{skipped} skipped</span>
    </div>
  );
}

function runErrorTitle(message: string): string {
  const line = message.trim().split(/\n/)[0] ?? "";
  const named = line.match(/\b([A-Z][A-Za-z0-9_]*(?:Error|Exception))\b/);
  if (named) return named[1];
  const colon = line.indexOf(":");
  if (colon > 0 && colon < 72) return line.slice(0, colon).trim();
  return line.length > 64 ? `${line.slice(0, 64)}…` : line || "Error";
}

function RunErrorBlock({ message }: { message: string }) {
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const title = runErrorTitle(message);
  const long = message.length > 96 || message.includes("\n");

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(message);
      toast.success("Copied to clipboard.");
    } catch {
      toast.error("Could not copy.");
    }
  };

  return (
    <>
      <div className="mt-2 max-w-xs rounded-md bg-red-50 px-2 py-1.5 ring-1 ring-red-100">
        <p className="text-xs font-medium text-red-900">{title}</p>
        <p className="mt-0.5 line-clamp-2 break-all text-xs leading-snug text-red-800">{message}</p>
        {long && (
          <button type="button" className="mt-1 text-xs font-medium text-red-900 underline decoration-red-300 hover:decoration-red-900"
                  onClick={() => setOpen(true)}>
            View full error
          </button>
        )}
      </div>
      {open && (
        <Modal open title="Run error" wide onClose={() => setOpen(false)} footer={
          <>
            <Button variant="secondary" onClick={() => void copy()}>Copy</Button>
            <Button onClick={() => setOpen(false)}>Close</Button>
          </>
        }>
          <pre className="max-h-[min(24rem,60vh)] overflow-auto whitespace-pre-wrap break-all rounded-lg bg-slate-900 p-4 text-xs leading-relaxed text-slate-100">
            {message}
          </pre>
        </Modal>
      )}
    </>
  );
}

function runIsActive(r: AdminRun) {
  return r.status === "queued" || r.status === "running" || r.status === "paused";
}

function runStatusLabel(r: AdminRun): string {
  if (r.control === "stop" && runIsActive(r)) return "Stopping";
  if (r.status === "paused") return RUN_LABELS.paused;
  return RUN_LABELS[r.status];
}

export function AdminRunsPage() {
  const client = useQueryClient();
  const toast = useToast();
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [stopping, setStopping] = useState<AdminRun | null>(null);
  const query = { status: status || undefined, page, page_size: PAGE_SIZE };
  const { data, isLoading, isFetching, error, dataUpdatedAt } = useQuery({
    queryKey: ["admin", "runs", query], queryFn: () => admin.runs(query), placeholderData: keepPreviousData,
    refetchInterval: 15_000,
  });
  const stop = useMutation({
    mutationFn: (id: string) => admin.stopRun(id),
    onSuccess: () => {
      setStopping(null);
      toast.success("The run stops after its current job.");
      void client.invalidateQueries({ queryKey: ["admin", "runs"] });
    },
    onError: (e) => { setStopping(null); toast.error(errorMessage(e)); },
  });

  return (
    <>
      <PageHeader title="Automation runs" description="Runs on users' computers. The list refreshes every 15 seconds while this page is open." />
      <Card>
        <AdminRunFilters value={status} onChange={(v) => { setStatus(v); setPage(1); }} />
        {status && (
          <p className="mt-3 text-xs text-slate-500">
            Showing {RUN_FILTERS.find((f) => f.value === status)?.label ?? status} runs.{" "}
            <button type="button" className="font-medium text-brand-700 hover:underline" onClick={() => { setStatus(""); setPage(1); }}>
              Show all
            </button>
          </p>
        )}
      </Card>

      <div className="mt-6">
        {isLoading ? <Spinner /> : error || !data ? <Alert kind="error">{errorMessage(error)}</Alert> : data.total === 0 ? (
          <Card>
            <EmptyState icon={<Bot className="h-10 w-10" />} title="No runs yet">
              {status ? "Try another status filter." : "Runs appear here when users start automation."}
            </EmptyState>
          </Card>
        ) : (
          <Card className={cx(isFetching && "opacity-70 transition-opacity")}>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2 text-sm text-slate-600">
              <p>
                Showing <span className="font-medium text-slate-900">{data.items.length}</span> of{" "}
                <span className="font-medium text-slate-900">{data.total.toLocaleString()}</span> runs
              </p>
              <p className="text-xs text-slate-500">Last updated {formatDateTime(new Date(dataUpdatedAt).toISOString())}</p>
            </div>
            <Table head={["User", "Started", "Status", "Results", "Computer", ""]} dim={isFetching}>
              {data.items.map((r) => {
                const active = runIsActive(r);
                const tone = r.control === "stop" && active ? "amber" : RUN_TONES[r.status];
                return (
                  <tr key={r.id} className="align-top hover:bg-slate-50/80">
                    <Td className="whitespace-nowrap">
                      <UserLink id={r.user_id} email={r.user_email} />
                      <div className="mt-1 flex flex-wrap gap-1">
                        {r.dry_run && <Badge tone="amber">Practice</Badge>}
                        {!r.claimed && r.status === "queued" && <Badge tone="slate">Unclaimed</Badge>}
                      </div>
                    </Td>
                    <Td className="whitespace-nowrap text-slate-600">
                      <p>{formatDateTime(r.started_at ?? r.created_at)}</p>
                      {r.finished_at && <p className="mt-0.5 text-xs text-slate-500">Ended {formatDateTime(r.finished_at)}</p>}
                    </Td>
                    <Td className="min-w-[9rem] max-w-xs">
                      <Badge tone={tone}>{runStatusLabel(r)}</Badge>
                      {r.current_job && active && (
                        <p className="mt-1 line-clamp-2 text-xs text-slate-600" title={r.current_job}>Now: {r.current_job}</p>
                      )}
                      {STOP_REASONS[r.stop_reason] && (
                        <p className="mt-1 text-xs text-amber-800">{STOP_REASONS[r.stop_reason]}</p>
                      )}
                      {r.error_message && <RunErrorBlock message={r.error_message} />}
                    </Td>
                    <Td><RunResults applied={r.successful_count} failed={r.failed_count} skipped={r.skipped_count} /></Td>
                    <Td className="max-w-[8rem]">
                      {r.device ? (
                        <span className="inline-flex items-start gap-1.5 text-slate-700">
                          <Laptop className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" aria-hidden />
                          <span className="line-clamp-2 text-xs" title={r.device}>{r.device}</span>
                        </span>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </Td>
                    <Td className="whitespace-nowrap">
                      {active && r.control !== "stop" && (
                        <Button size="sm" variant="secondary" onClick={() => setStopping(r)}>Stop</Button>
                      )}
                    </Td>
                  </tr>
                );
              })}
            </Table>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </Card>
        )}
      </div>
      {stopping && (
        <ConfirmDialog open title="Stop this run?" danger confirmLabel="Stop run" loading={stop.isPending}
                       message={`${stopping.user_email}'s run finishes the job it's on, then stops. They'll see that ApplyXAI support stopped it.`}
                       onConfirm={() => stop.mutate(stopping.id)} onClose={() => setStopping(null)} />
      )}
    </>
  );
}

// ------------------------------------------------------------------------------------------ applications
function AdminStatusFilters({ value, onChange }: { value: ApplicationStatus | ""; onChange: (v: ApplicationStatus | "") => void }) {
  return (
    <div>
      <span className="mb-2 block text-sm font-medium text-slate-700">Status</span>
      <div className="flex flex-wrap gap-2">
        <FilterChip active={value === ""} onClick={() => onChange("")}>All</FilterChip>
        {APPLICATION_STATUSES.map((s) => (
          <FilterChipBrand key={s} active={value === s} onClick={() => onChange(value === s ? "" : s)}>
            {STATUS_LABELS[s]}
          </FilterChipBrand>
        ))}
      </div>
    </div>
  );
}

export function AdminApplicationsPage() {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<ApplicationStatus | "">("");
  const [page, setPage] = useState(1);
  const search = useDebounced(q.trim());
  const query = { q: search || undefined, status, page, page_size: PAGE_SIZE };
  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: ["admin", "applications", query], queryFn: () => admin.applications(query), placeholderData: keepPreviousData,
  });
  const resetPage = () => setPage(1);
  const hasFilters = Boolean(search || status);

  return (
    <>
      <PageHeader title="Applications" description="Every application across all accounts, newest updates first." />
      <Card>
        <div className="grid gap-4 lg:grid-cols-[1fr_minmax(0,2fr)] lg:items-end">
          <div className="relative">
            <TextInput label="Search" value={q} onChange={(v) => { setQ(v); resetPage(); }}
                       placeholder="Job title, company, or user email" maxLength={200} className="pl-9" />
            <Search className="pointer-events-none absolute bottom-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden />
          </div>
          <AdminStatusFilters value={status} onChange={(v) => { setStatus(v); resetPage(); }} />
        </div>
        {hasFilters && (
          <p className="mt-3 text-xs text-slate-500">
            Filtering{search ? ` for “${search}”` : ""}{status ? ` · ${STATUS_LABELS[status]}` : ""}.
            <button type="button" className="ml-2 font-medium text-brand-700 hover:underline"
                    onClick={() => { setQ(""); setStatus(""); resetPage(); }}>Clear filters</button>
          </p>
        )}
      </Card>

      <div className="mt-6">
        {isLoading ? <Spinner /> : error || !data ? <Alert kind="error">{errorMessage(error)}</Alert> : data.total === 0 ? (
          <Card>
            <EmptyState icon={<ListChecks className="h-10 w-10" />} title="No applications found">
              {hasFilters ? "Try different search terms or clear filters." : "Applications appear here once users run automation."}
            </EmptyState>
          </Card>
        ) : (
          <Card className={cx(isFetching && "opacity-70 transition-opacity")}>
            <p className="mb-4 text-sm text-slate-600">
              Showing <span className="font-medium text-slate-900">{data.items.length}</span> of{" "}
              <span className="font-medium text-slate-900">{data.total.toLocaleString()}</span> applications
            </p>
            <Table head={["Job", "Location", "User", "Status", "Applied", "Updated"]} dim={isFetching}>
              {data.items.map((a) => {
                const url = safeExternalUrl(a.job.job_url);
                return (
                  <tr key={a.id} className="hover:bg-slate-50/80">
                    <Td className="max-w-[14rem] sm:max-w-xs">
                      <div className="flex items-start gap-1.5">
                        <div className="min-w-0 flex-1">
                          {url ? (
                            <a href={url} target="_blank" rel="noopener noreferrer"
                               className="group inline-flex max-w-full items-center gap-1 font-medium text-slate-900 hover:text-brand-700">
                              <span className="truncate">{a.job.title}</span>
                              <ExternalLink className="h-3.5 w-3.5 shrink-0 opacity-0 transition-opacity group-hover:opacity-100" aria-hidden />
                            </a>
                          ) : (
                            <span className="block truncate font-medium text-slate-900">{a.job.title}</span>
                          )}
                          <span className="block truncate text-slate-500">{a.job.company}</span>
                        </div>
                      </div>
                    </Td>
                    <Td className="max-w-[10rem] text-slate-600">
                      <span className="line-clamp-2" title={a.job.location}>{a.job.location || "—"}</span>
                    </Td>
                    <Td className="whitespace-nowrap"><UserLink id={a.user_id} email={a.user_email} /></Td>
                    <Td>
                      <Badge tone={STATUS_TONES[a.status]}>{STATUS_LABELS[a.status]}</Badge>
                      {a.failure_reason && (a.status === "failed" || a.status === "skipped") && (
                        <p className="mt-1 max-w-[12rem] truncate text-xs text-slate-500" title={a.failure_reason}>{a.failure_reason}</p>
                      )}
                    </Td>
                    <Td className="whitespace-nowrap text-slate-600">{a.applied_at ? formatDate(a.applied_at) : "—"}</Td>
                    <Td className="whitespace-nowrap text-slate-600">{formatDateTime(a.updated_at)}</Td>
                  </tr>
                );
              })}
            </Table>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </Card>
        )}
      </div>
    </>
  );
}

const COMPANY_SORTS = [
  { value: "-last_seen", label: "Last activity (newest)" },
  { value: "last_seen", label: "Last activity (oldest)" },
  { value: "-jobs", label: "Most jobs found" },
  { value: "-applied", label: "Most applications" },
  { value: "-users", label: "Most candidates" },
  { value: "-search_filters", label: "Most search filters" },
  { value: "company", label: "Company name (A–Z)" },
  { value: "-company", label: "Company name (Z–A)" },
] as const;

type CompanyListFilter = "" | "applied" | "search" | "jobs" | "ai_genuine" | "ai_doubt" | "ai_scam" | "ai_unchecked";
type CompanyApprovalTab = "pending" | "approved";

const COMPANY_FILTER_LABELS: Record<CompanyListFilter, string> = {
  "": "All",
  applied: "Applications",
  search: "Search filters",
  jobs: "Jobs",
  ai_genuine: "AI: genuine",
  ai_doubt: "AI: doubt",
  ai_scam: "AI: scam",
  ai_unchecked: "Unchecked",
};

function companyHostname(website?: string): string {
  if (!website) return "";
  return website.replace(/^https?:\/\//i, "").replace(/\/$/, "");
}

function companyInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return `${parts[0]![0] ?? ""}${parts[1]![0] ?? ""}`.toUpperCase();
  return name.trim().slice(0, 2).toUpperCase() || "?";
}

function CompanyListLogo({ name, logoUrl, size = "md" }: { name: string; logoUrl?: string; size?: "md" | "lg" }) {
  const [failed, setFailed] = useState(false);
  const showImg = Boolean(logoUrl) && !failed;
  const box = size === "lg" ? "h-11 w-11 rounded-xl text-xs" : "h-9 w-9 rounded-lg text-[11px]";
  return (
    <span
      className={cx(
        "inline-flex shrink-0 items-center justify-center overflow-hidden bg-slate-100 font-semibold tracking-wide text-slate-600 ring-1 ring-slate-200/80",
        box,
      )}
      title={name}
    >
      {showImg ? (
        <img
          src={logoUrl}
          alt=""
          className="h-full w-full object-contain p-1"
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
        />
      ) : (
        <span aria-hidden>{companyInitials(name)}</span>
      )}
    </span>
  );
}

function CompanySourceBadge({ verified }: { verified?: boolean }) {
  if (verified) {
    return (
      <Badge tone="green">
        <span className="inline-flex items-center gap-1">
          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden /> Verified
        </span>
      </Badge>
    );
  }
  return (
    <Badge tone="amber">
      <span className="inline-flex items-center gap-1">
        <Clock3 className="h-3.5 w-3.5" aria-hidden /> Pending
      </span>
    </Badge>
  );
}

const MAPS_SCRAPE_LIMITS = [100, 500, 1000, 5000] as const;

/** Human labels used as Maps search queries (aligned with company classification taxonomy). */
const MAPS_SCRAPE_INDUSTRIES = [
  "Information Technology",
  "IT Services & Consulting",
  "Software Products",
  "Banking & Financial Services",
  "Healthcare & Pharma",
  "Manufacturing & Industrial",
  "Engineering & Construction",
  "Automotive",
  "Telecom",
  "E-commerce & Retail",
  "Media & Entertainment",
  "Education & EdTech",
  "Staffing & HR",
  "Energy & Utilities",
  "Travel & Hospitality",
  "Logistics & Supply Chain",
  "Government & Public Sector",
  "Professional Services",
] as const;

const INDIA_STATES = [
  "Andhra Pradesh",
  "Arunachal Pradesh",
  "Assam",
  "Bihar",
  "Chhattisgarh",
  "Goa",
  "Gujarat",
  "Haryana",
  "Himachal Pradesh",
  "Jharkhand",
  "Karnataka",
  "Kerala",
  "Madhya Pradesh",
  "Maharashtra",
  "Manipur",
  "Meghalaya",
  "Mizoram",
  "Nagaland",
  "Odisha",
  "Punjab",
  "Rajasthan",
  "Sikkim",
  "Tamil Nadu",
  "Telangana",
  "Tripura",
  "Uttar Pradesh",
  "Uttarakhand",
  "West Bengal",
  "Andaman and Nicobar Islands",
  "Chandigarh",
  "Dadra and Nagar Haveli and Daman and Diu",
  "Delhi",
  "Jammu and Kashmir",
  "Ladakh",
  "Lakshadweep",
  "Puducherry",
] as const;

export function AdminCompaniesPage() {
  const [editing, setEditing] = useState<string | null>(null);
  const [merging, setMerging] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<string>("-last_seen");
  const [approval, setApproval] = useState<CompanyApprovalTab>("pending");
  const [scope, setScope] = useState<CompanyListFilter>("");
  const [page, setPage] = useState(1);
  const [scrapeOpen, setScrapeOpen] = useState(false);
  const [bulkProfileOpen, setBulkProfileOpen] = useState(false);
  const [maintainOpen, setMaintainOpen] = useState(false);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [scrapeForm, setScrapeForm] = useState({
    industry: "",
    city: "",
    state: "",
    country: "India",
    limit: 100 as (typeof MAPS_SCRAPE_LIMITS)[number],
    attest: false,
  });
  const search = useDebounced(q.trim());
  const query = {
    q: search || undefined,
    sort,
    filter: scope || undefined,
    status: approval,
    page,
    page_size: PAGE_SIZE,
  };
  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: ["admin", "companies", query], queryFn: () => admin.companies(query), placeholderData: keepPreviousData,
  });
  const hasFilters = Boolean(search || scope || sort !== "-last_seen");
  const resetPage = () => setPage(1);
  const pendingN = data?.counts?.pending;
  const approvedN = data?.counts?.approved;
  const pendingLabel = pendingN == null ? "Pending" : `Pending (${pendingN.toLocaleString()})`;
  const approvedLabel = approvedN == null ? "Approved" : `Approved (${approvedN.toLocaleString()})`;
  const client = useQueryClient();
  const toast = useToast();
  const syncAbortRef = useRef<AbortController | null>(null);

  const activeJob = useQuery({
    queryKey: ["admin", "companies", "maps-scrape", activeJobId],
    queryFn: () => admin.companyMapsScrape(activeJobId!),
    enabled: Boolean(activeJobId),
    refetchInterval: (q) => {
      const status = q.state.data?.status;
      return status === "queued" || status === "running" ? 3000 : false;
    },
  });

  useEffect(() => {
    const job = activeJob.data;
    if (!job) return;
    if (job.status === "completed" || job.status === "completed_with_errors") {
      toast.success(
        `Maps scrape finished: ${job.stats?.created ?? 0} added, ${job.stats?.updated ?? 0} updated.`,
      );
      void client.invalidateQueries({ queryKey: ["admin", "companies"] });
      setActiveJobId(null);
    } else if (job.status === "failed") {
      toast.error(job.error_message || "Maps scrape failed.");
      setActiveJobId(null);
    } else if (job.status === "cancelled") {
      toast.success("Maps scrape stopped.");
      void client.invalidateQueries({ queryKey: ["admin", "companies"] });
      setActiveJobId(null);
    }
  }, [activeJob.data, client, toast]);

  const startMapsScrape = useMutation({
    mutationFn: () =>
      admin.startCompanyMapsScrape({
        industry: scrapeForm.industry.trim(),
        city: scrapeForm.city.trim(),
        state: scrapeForm.state.trim() || undefined,
        country: "India",
        limit: scrapeForm.limit,
        public_listing_attestation: scrapeForm.attest,
      }),
    onSuccess: (job) => {
      setScrapeOpen(false);
      setActiveJobId(job.id);
      toast.success("Maps scrape started.");
      void client.invalidateQueries({ queryKey: ["admin", "companies"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const cancelMapsScrape = useMutation({
    mutationFn: (id: string) => admin.cancelCompanyMapsScrape(id),
    onSuccess: () => {
      toast.success("Stop requested.");
      void client.invalidateQueries({ queryKey: ["admin", "companies", "maps-scrape", activeJobId] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const syncFromJobs = useMutation({
    mutationFn: () => {
      syncAbortRef.current?.abort();
      const ac = new AbortController();
      syncAbortRef.current = ac;
      return admin.importCompanies({ signal: ac.signal });
    },
    onSuccess: (r) => {
      const msg = (r as { message?: string }).message;
      toast.success(
        msg
          || (r.created
            ? `Synced ${r.created} new ${r.created === 1 ? "company" : "companies"} from jobs and career sources.`
            : `Nothing new: all ${r.found} companies are already listed.`),
      );
      client.invalidateQueries({ queryKey: ["admin", "companies"] });
      window.setTimeout(() => client.invalidateQueries({ queryKey: ["admin", "companies"] }), 15_000);
    },
    onError: (e) => {
      if (e instanceof ApiError && e.code === "ABORTED") {
        toast.success("Sync stopped.");
        void client.invalidateQueries({ queryKey: ["admin", "companies"] });
        return;
      }
      toast.error(errorMessage(e));
    },
    onSettled: () => {
      syncAbortRef.current = null;
    },
  });

  const importLogos = useMutation({
    mutationFn: () => admin.importCompanyLogos(false),
    onSuccess: (r) => {
      toast.success(r.message || `Imported logos for ${r.filled} companies.`);
      client.invalidateQueries({ queryKey: ["admin", "companies"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const maintainPending = useMutation({
    mutationFn: () => admin.maintainPendingCompanies({
      purge_incomplete: true,
      enrich: true,
      enrich_limit: 500,
      force_enrich: false,
    }),
    onSuccess: (r) => {
      setMaintainOpen(false);
      toast.success(r.message || `Cleaned pending companies (removed ${r.purged}, queued ${r.enrich_queued}).`);
      client.invalidateQueries({ queryKey: ["admin", "companies"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const bulkProfile = useMutation({
    mutationFn: () => admin.enrichCompaniesBulk({
      q: search || undefined,
      filter: scope || undefined,
      status: approval,
      limit: 10000,
      force: false,
    }),
    onSuccess: (r) => {
      setBulkProfileOpen(false);
      toast.success(r.message || "Bulk profiling started in the background.");
      void client.invalidateQueries({ queryKey: ["admin", "companies", "enrich-bulk-status"] });
      void client.invalidateQueries({ queryKey: ["admin", "companies"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const enrichProgress = useQuery({
    queryKey: ["admin", "companies", "enrich-bulk-status"],
    queryFn: () => admin.enrichCompaniesBulkStatus(),
    refetchInterval: (q) => {
      const status = q.state.data?.status;
      const active = q.state.data?.active;
      return active || status === "queuing" || status === "running" ? 2500 : 15_000;
    },
  });
  const sortLabel = COMPANY_SORTS.find((s) => s.value === sort)?.label ?? sort;
  const activityFilters = ["", "jobs", "applied", "search"] as const;
  const aiFilters = ["ai_genuine", "ai_doubt", "ai_scam", "ai_unchecked"] as const;
  const aiScope = (aiFilters as readonly string[]).includes(scope) ? scope : "";
  const mapsRunning = Boolean(activeJobId) && ["queued", "running"].includes(activeJob.data?.status || "queued");
  const enrichRunning = Boolean(
    enrichProgress.data?.active
    || enrichProgress.data?.status === "queuing"
    || enrichProgress.data?.status === "running"
    || bulkProfile.isPending,
  );
  const busy = mapsRunning || syncFromJobs.isPending || importLogos.isPending || startMapsScrape.isPending || maintainPending.isPending || bulkProfile.isPending;
  const canStartMaps =
    scrapeForm.industry.trim().length >= 2
    && scrapeForm.city.trim().length >= 2
    && scrapeForm.country === "India"
    && scrapeForm.attest
    && !startMapsScrape.isPending;

  const chipClass = (active: boolean, brand?: boolean) =>
    cx(
      "rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset transition-colors",
      active
        ? brand
          ? "bg-brand-600 text-white ring-brand-600"
          : "bg-slate-900 text-white ring-slate-900"
        : "bg-white text-slate-600 ring-slate-300 hover:bg-slate-50",
    );

  return (
    <>
      <PageHeader
        title="Companies"
        description="Approve employers as job sources, review AI checks, and manage crawl."
        actions={(
          <div className="flex flex-wrap items-center gap-2">
            {mapsRunning ? (
              <>
                <Button
                  size="sm"
                  loading
                  disabled
                  title={`Maps scrape ${activeJob.data?.status || "running"}`}
                >
                  <Radar className="h-3.5 w-3.5" aria-hidden /> Running
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  loading={cancelMapsScrape.isPending}
                  onClick={() => activeJobId && cancelMapsScrape.mutate(activeJobId)}
                  title="Stop the in-progress Maps scrape"
                >
                  <Square className="h-3.5 w-3.5" aria-hidden /> Stop
                </Button>
              </>
            ) : (
              <Button
                size="sm"
                disabled={busy}
                onClick={() => setScrapeOpen(true)}
                title="Discover companies from public Google Maps listings"
              >
                <Radar className="h-3.5 w-3.5" aria-hidden /> Scrape companies
              </Button>
            )}
            {enrichRunning ? (
              <Button
                size="sm"
                variant="secondary"
                loading
                disabled
                title={enrichProgress.data?.message || "Company profiling running in the background"}
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden />
                {enrichProgress.data?.status === "queuing"
                  ? "Queuing…"
                  : enrichProgress.data?.total
                    ? `Profiling ${enrichProgress.data.done}/${enrichProgress.data.total}`
                    : "Profiling…"}
              </Button>
            ) : (
              <Button
                size="sm"
                variant="secondary"
                loading={bulkProfile.isPending}
                disabled={busy && !bulkProfile.isPending}
                onClick={() => setBulkProfileOpen(true)}
                title="Queue website profiling for companies in the current tab that still need it"
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden />
                Bulk profiling
              </Button>
            )}
            <a
              href={buildUrl("/admin/export/companies", {
                q: search || undefined,
                filter: scope || undefined,
                status: approval,
              })}
              className="inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50"
            >
              <FileDown className="h-4 w-4" aria-hidden /> Export CSV
            </a>
          </div>
        )}
      />

      {mapsRunning && activeJob.data ? (
        <Alert kind="info">
          Maps scrape {activeJob.data.status}: {activeJob.data.stats?.created ?? 0} added ·{" "}
          {activeJob.data.stats?.parsed ?? 0} parsed · {activeJob.data.industry} in {activeJob.data.city}
        </Alert>
      ) : null}

      {enrichRunning && enrichProgress.data ? (
        <Alert kind={enrichProgress.data.status === "failed" ? "error" : "info"}>
          {enrichProgress.data.message || "Company profiling running in the background."}
          {enrichProgress.data.total > 0 ? (
            <>
              {" "}
              <span className="font-medium tabular-nums">
                {enrichProgress.data.percent}%
              </span>
              {enrichProgress.data.failed > 0 ? ` · ${enrichProgress.data.failed} failed` : null}
            </>
          ) : null}
        </Alert>
      ) : null}

      {!enrichRunning && enrichProgress.data?.status === "completed" && enrichProgress.data.message ? (
        <Alert kind="info">{enrichProgress.data.message}</Alert>
      ) : null}

      <Card className={cx("overflow-hidden !p-0", isFetching && data && "opacity-70 transition-opacity")}>
        <div className="space-y-2.5 border-b border-slate-100 bg-slate-50/40 px-3 py-3 sm:px-4">
          <div className="flex flex-wrap items-center gap-1.5" role="tablist" aria-label="Company approval">
            <button
              type="button"
              role="tab"
              aria-selected={approval === "pending"}
              onClick={() => { setApproval("pending"); resetPage(); }}
              className={chipClass(approval === "pending", true)}
            >
              {pendingLabel}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={approval === "approved"}
              onClick={() => { setApproval("approved"); resetPage(); }}
              className={chipClass(approval === "approved", true)}
            >
              {approvedLabel}
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative min-w-[12rem] flex-1">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" aria-hidden />
              <input
                type="search"
                aria-label="Search companies"
                value={q}
                onChange={(e) => { setQ(e.target.value); resetPage(); }}
                placeholder="Search company or email"
                maxLength={200}
                className="block w-full rounded-lg border-0 bg-white py-1.5 pl-8 pr-3 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-inset focus:ring-brand-600"
              />
            </div>
            <select
              aria-label="Sort by"
              value={sort}
              onChange={(e) => { setSort(e.target.value); resetPage(); }}
              className="w-full rounded-lg border-0 bg-white py-1.5 pl-3 pr-8 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-inset focus:ring-brand-600 sm:w-auto sm:min-w-[12.5rem]"
            >
              {COMPANY_SORTS.map((s) => (
                <option key={s.value} value={s.value}>{s.label}</option>
              ))}
            </select>
            <div className="flex flex-wrap items-center gap-1.5 sm:ml-auto">
              {approval === "pending" ? (
                <Button
                  size="sm"
                  variant="secondary"
                  loading={maintainPending.isPending}
                  disabled={busy && !maintainPending.isPending}
                  onClick={() => setMaintainOpen(true)}
                  title="Remove incomplete pending companies, then scrape full details for the rest"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden />
                  {maintainPending.isPending ? "Cleaning…" : "Clean & profile"}
                </Button>
              ) : null}
              <Button
                size="sm"
                variant="secondary"
                loading={syncFromJobs.isPending}
                disabled={busy && !syncFromJobs.isPending}
                onClick={() => syncFromJobs.mutate()}
                title="Import employers from the Jobs catalogue and company career sources"
              >
                <Download className="h-3.5 w-3.5" aria-hidden /> Sync from jobs
              </Button>
              <Button
                size="sm"
                variant="secondary"
                loading={importLogos.isPending}
                disabled={busy && !importLogos.isPending}
                onClick={() => importLogos.mutate()}
                title="Fill missing logos from each company's website domain"
              >
                <Image className="h-3.5 w-3.5" aria-hidden />
                {importLogos.isPending ? "Importing logos…" : "Import logos"}
              </Button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">Activity</span>
            {activityFilters.map((key) => (
              <button
                key={key || "all"}
                type="button"
                aria-pressed={scope === key}
                onClick={() => { setScope(key); resetPage(); }}
                className={chipClass(scope === key)}
              >
                {COMPANY_FILTER_LABELS[key]}
              </button>
            ))}
            <label className="ml-1 inline-flex items-center gap-1.5">
              <span className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">AI</span>
              <select
                aria-label="AI check filter"
                value={aiScope}
                onChange={(e) => {
                  const next = e.target.value as CompanyListFilter;
                  setScope(next);
                  resetPage();
                }}
                className="rounded-md border-0 bg-white py-0.5 pl-2 pr-7 text-xs font-medium text-slate-700 shadow-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-inset focus:ring-brand-600"
              >
                <option value="">Any AI result</option>
                {aiFilters.map((key) => (
                  <option key={key} value={key}>{COMPANY_FILTER_LABELS[key]}</option>
                ))}
              </select>
            </label>
            {hasFilters && (
              <button
                type="button"
                className="ml-1 text-xs font-medium text-brand-700 hover:underline"
                onClick={() => { setQ(""); setScope(""); setSort("-last_seen"); resetPage(); }}
              >
                Clear
              </button>
            )}
          </div>
        </div>

        {isLoading ? (
          <Spinner />
        ) : error || !data ? (
          <div className="p-4"><Alert kind="error">{errorMessage(error)}</Alert></div>
        ) : data.total === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={<Building className="h-10 w-10" />}
              title={approval === "pending" ? "No pending companies" : "No approved companies"}
            >
              {hasFilters
                ? "Try a different search or filter."
                : approval === "pending"
                  ? "New employers from sync, maps scrape, and jobs land here until you approve them as career sources."
                  : "Approve a company from its profile to list it here."}
            </EmptyState>
          </div>
        ) : (
          <>
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-3 py-2 sm:px-4">
              <p className="text-xs text-slate-500">
                <span className="font-semibold text-slate-800">{data.items.length}</span>
                {" of "}
                <span className="font-semibold text-slate-800">{data.total.toLocaleString()}</span>
                {" · "}
                {approval === "pending" ? "Pending" : "Approved"}
                {" · "}
                {sortLabel}
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[72rem] text-sm">
                <thead>
                  <tr className="border-b border-slate-100 bg-white text-left text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                    <th className="px-4 py-2.5 font-semibold">Company</th>
                    <th className="px-3 py-2.5 font-semibold">Website</th>
                    <th className="px-3 py-2.5 font-semibold">Location</th>
                    <th className="px-3 py-2.5 font-semibold">Users</th>
                    <th className="px-3 py-2.5 text-right font-semibold">Jobs</th>
                    <th className="px-3 py-2.5 text-right font-semibold">Applied</th>
                    <th className="px-3 py-2.5 text-right font-semibold">Filters</th>
                    <th className="px-3 py-2.5 font-semibold">Seen</th>
                    <th className="px-4 py-2.5 text-right font-semibold"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((c) => {
                    const emails = c.user_emails.length
                      ? `${c.user_emails.join(", ")}${c.users > c.user_emails.length ? ` +${c.users - c.user_emails.length}` : ""}`
                      : undefined;
                    const host = companyHostname(c.website);
                    const siteUrl = safeExternalUrl(c.website || "");
                    return (
                      <tr key={c.company} className="group hover:bg-slate-50/70">
                        <td className="px-4 py-2.5 align-middle">
                          <div className="flex min-w-0 max-w-md items-center gap-2.5">
                            <Link
                              to={`/admin/companies/${encodeURIComponent(c.company)}`}
                              className="flex min-w-0 items-center gap-2.5 font-medium text-brand-800 hover:text-brand-700"
                            >
                              <CompanyListLogo name={c.company} logoUrl={c.logo_url} />
                              <span className="truncate group-hover:underline">{c.company}</span>
                            </Link>
                            <CompanySourceBadge verified={c.verified_source} />
                          </div>
                        </td>
                        <td className="px-3 py-2.5 align-middle">
                          {host && siteUrl ? (
                            <a
                              href={siteUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex max-w-[11rem] items-center gap-1 text-brand-700 hover:underline"
                            >
                              <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden />
                              <span className="truncate">{host}</span>
                            </a>
                          ) : (
                            <span className="text-slate-400">—</span>
                          )}
                        </td>
                        <td className="max-w-[10rem] px-3 py-2.5 align-middle">
                          <span className="block truncate text-slate-600" title={c.location || undefined}>
                            {c.location || "—"}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 align-middle">
                          <p className="tabular-nums text-slate-800">{c.users.toLocaleString()}</p>
                          {emails ? (
                            <p className="mt-0.5 max-w-[14rem] truncate text-xs text-slate-500" title={emails}>
                              {emails}
                            </p>
                          ) : null}
                        </td>
                        <td className="px-3 py-2.5 text-right align-middle tabular-nums text-slate-700">
                          {c.jobs.toLocaleString()}
                        </td>
                        <td className="px-3 py-2.5 text-right align-middle tabular-nums font-semibold text-emerald-800">
                          {c.applied.toLocaleString()}
                        </td>
                        <td className="px-3 py-2.5 text-right align-middle tabular-nums text-slate-500">
                          {c.search_filters.toLocaleString()}
                        </td>
                        <td
                          className="px-3 py-2.5 align-middle whitespace-nowrap text-slate-500"
                          title={c.last_seen ? formatDateTime(c.last_seen) : undefined}
                        >
                          {c.last_seen ? formatRelative(c.last_seen) : "—"}
                        </td>
                        <td className="px-4 py-2.5 align-middle">
                          <span className="inline-flex items-center justify-end gap-1">
                            <ButtonLink to={`/admin/companies/${encodeURIComponent(c.company)}`} size="sm" variant="secondary">
                              View
                            </ButtonLink>
                            <Button size="sm" variant="secondary" aria-label={`Edit ${c.company}`} onClick={() => setEditing(c.company)}>
                              <Pencil className="h-3.5 w-3.5" aria-hidden />
                            </Button>
                            <Button size="sm" variant="secondary" aria-label={`Merge ${c.company}`} onClick={() => setMerging(c.company)}>
                              <GitMerge className="h-3.5 w-3.5" aria-hidden />
                            </Button>
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="border-t border-slate-100 px-3 py-3 sm:px-4">
              <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
            </div>
          </>
        )}
      </Card>

      <ConfirmDialog
        open={maintainOpen}
        title="Clean & profile pending companies?"
        danger
        confirmLabel="Clean & profile"
        loading={maintainPending.isPending}
        onClose={() => !maintainPending.isPending && setMaintainOpen(false)}
        onConfirm={() => maintainPending.mutate()}
        message={(
          <p className="text-sm text-slate-600">
            This removes pending directory companies that are missing a real name or website, backfills websites from
            job listings when possible, then queues a full scrape for up to 500 remaining companies. Verified career
            sources are never removed. Profiling continues in the background.
          </p>
        )}
      />

      <ConfirmDialog
        open={bulkProfileOpen}
        title="Start bulk company profiling?"
        confirmLabel="Queue profiling"
        loading={bulkProfile.isPending}
        onClose={() => !bulkProfile.isPending && setBulkProfileOpen(false)}
        onConfirm={() => bulkProfile.mutate()}
        message={(
          <p className="text-sm text-slate-600">
            Queues website profiling for up to 10,000 companies in the current{" "}
            <strong>{approval === "pending" ? "Pending" : "Approved"}</strong> tab
            {search ? <> matching “{search}”</> : null}
            {scope ? <> ({COMPANY_FILTER_LABELS[scope] || scope})</> : null}
            . Already profiled or running companies are skipped. Work continues in the background.
          </p>
        )}
      />

      <Modal
        open={scrapeOpen}
        onClose={() => !startMapsScrape.isPending && setScrapeOpen(false)}
        title="Scrape companies from Google Maps"
        size="md"
        footer={(
          <>
            <Button variant="secondary" disabled={startMapsScrape.isPending} onClick={() => setScrapeOpen(false)}>
              Cancel
            </Button>
            <Button
              loading={startMapsScrape.isPending}
              disabled={!canStartMaps}
              onClick={() => startMapsScrape.mutate()}
            >
              Start scrape
            </Button>
          </>
        )}
      >
        <div className="space-y-3">
          <p className="text-sm text-slate-600">
            Discover public business listings by industry and location using the same local crawl as company profiling
            (no Firecrawl). Results include Maps details, ratings, and social / Glassdoor links when available.
          </p>
          <Select
            label="Industry type"
            value={scrapeForm.industry}
            onChange={(v) => setScrapeForm((f) => ({ ...f, industry: v }))}
            required
            options={[
              { value: "", label: "Select industry" },
              ...MAPS_SCRAPE_INDUSTRIES.map((label) => ({ value: label, label })),
            ]}
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <TextInput
              label="City"
              value={scrapeForm.city}
              onChange={(v) => setScrapeForm((f) => ({ ...f, city: v }))}
              placeholder="e.g. Bangalore"
              maxLength={120}
              required
            />
            <Select
              label="State (optional)"
              value={scrapeForm.state}
              onChange={(v) => setScrapeForm((f) => ({ ...f, state: v }))}
              options={[
                { value: "", label: "Any state" },
                ...INDIA_STATES.map((label) => ({ value: label, label })),
              ]}
            />
          </div>
          <TextInput
            label="Country"
            value="India"
            onChange={() => {}}
            disabled
            readOnly
            hint="Maps scrape is limited to India for now."
          />
          <label className="block text-sm">
            <span className="mb-1 block font-medium text-slate-700">Companies per run</span>
            <select
              aria-label="Scrape limit"
              value={scrapeForm.limit}
              onChange={(e) => setScrapeForm((f) => ({ ...f, limit: Number(e.target.value) as (typeof MAPS_SCRAPE_LIMITS)[number] }))}
              className="w-full rounded-lg border-0 bg-white py-2 pl-3 pr-8 text-sm text-slate-900 shadow-sm ring-1 ring-inset ring-slate-300 focus:ring-2 focus:ring-inset focus:ring-brand-600"
            >
              {MAPS_SCRAPE_LIMITS.map((n) => (
                <option key={n} value={n}>{n.toLocaleString()}</option>
              ))}
            </select>
          </label>
          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              className="mt-1"
              checked={scrapeForm.attest}
              onChange={(e) => setScrapeForm((f) => ({ ...f, attest: e.target.checked }))}
            />
            <span>I confirm these are public business listings and scraping is allowed for this use.</span>
          </label>
        </div>
      </Modal>

      <CompanyEditModal company={editing} onClose={() => setEditing(null)} />
      <CompanyMergeModal company={merging} onClose={() => setMerging(null)} />
    </>
  );
}
