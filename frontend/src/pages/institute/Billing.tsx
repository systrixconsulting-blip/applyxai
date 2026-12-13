import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CreditCard, FileText, Wallet } from "lucide-react";
import { useState } from "react";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { PAYMENT_STATUS } from "../../features/billing/PaymentHistoryTable";
import { capsSummary, includesForPlan } from "../../lib/campusPlanIncludes";
import { formatDate, formatMoney } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import type { Plan } from "../../types";

const PAGE_SIZE = 20;

const TIER_ORDER = ["campus_free", "campus_learning", "campus_growth", "campus_commerce"];

function openRazorpayCheckout(checkout: Record<string, unknown> | null | undefined, onDone: () => void) {
  if (!checkout) {
    onDone();
    return;
  }
  const key = String(checkout.key || checkout.key_id || "");
  const subscriptionId = String(checkout.subscription_id || "");
  const w = window as unknown as { Razorpay?: new (opts: Record<string, unknown>) => { open: () => void } };
  if (!w.Razorpay || !key || !subscriptionId) {
    onDone();
    return;
  }
  const rzp = new w.Razorpay({
    key,
    subscription_id: subscriptionId,
    name: String(checkout.name || "ApplyXAI Campus"),
    description: String(checkout.description || "Campus plan"),
    handler: () => onDone(),
  });
  rzp.open();
}

/** Campus SaaS tiers (yearly) + student advance payments / GST invoices. */
export function InstituteBillingPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const [page, setPage] = useState(1);
  const [invoicePage, setInvoicePage] = useState(1);

  const plansQ = useQuery({
    queryKey: ["institute", "plans"],
    queryFn: () => institute.plans(),
  });
  const subQ = useQuery({
    queryKey: ["institute", "subscription"],
    queryFn: () => institute.subscription(),
  });
  const payments = useQuery({
    queryKey: ["institute", "payments", page],
    queryFn: () => institute.payments({ page, page_size: PAGE_SIZE }),
  });
  const invoices = useQuery({
    queryKey: ["institute", "invoices", invoicePage],
    queryFn: () => institute.invoices({ page: invoicePage, page_size: PAGE_SIZE }),
  });

  const checkout = useMutation({
    mutationFn: (code: string) => institute.checkout(code),
    onSuccess: (data) => {
      openRazorpayCheckout(data.checkout as Record<string, unknown> | null, () => {
        void qc.invalidateQueries({ queryKey: ["institute"] });
        toast.success("Checkout started. Your Campus plan updates after payment.");
      });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const downgrade = useMutation({
    mutationFn: (code: string) => institute.scheduleDowngrade(code),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["institute", "subscription"] });
      toast.success("Downgrade scheduled for the end of your paid year. All data is kept.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const clearDown = useMutation({
    mutationFn: () => institute.clearDowngrade(),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["institute", "subscription"] });
      toast.success("Scheduled downgrade cancelled.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const saas = (plansQ.data?.saas_tiers || []).slice().sort(
    (a, b) => TIER_ORDER.indexOf(a.code) - TIER_ORDER.indexOf(b.code),
  );
  const entitlements = subQ.data?.entitlements as Record<string, unknown> | undefined;
  const currentCode = String(entitlements?.institute_plan_code || "campus_free");
  const pending = entitlements?.saas_pending_plan_code as string | null | undefined;
  const currentTier = String(entitlements?.institute_tier || "free");
  const periodEnd = entitlements?.saas_period_end ? String(entitlements.saas_period_end).slice(0, 10) : "";
  const paymentsTotal = Number(payments.data?.total ?? 0);
  const invoicesTotal = Number(invoices.data?.total ?? 0);

  return (
    <>
      <PageHeader
        title="Billing"
        description="Campus OS yearly plans (stacked Free → Learning → Growth → Commerce) and student advance payments."
      />

      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="ax-inst-panel px-5 py-4">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
              <Wallet className="h-4 w-4" aria-hidden />
            </span>
            <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Current tier</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 capitalize">{currentTier}</p>
            <p className="mt-1 text-sm text-slate-500">{periodEnd ? `Renews / ends ${periodEnd}` : "No renewal date"}</p>
          </div>
          <div className="ax-inst-panel px-5 py-4">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
              <CreditCard className="h-4 w-4" aria-hidden />
            </span>
            <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Advance payments</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{paymentsTotal.toLocaleString()}</p>
            <p className="mt-1 text-sm text-slate-500">Student-type charges</p>
          </div>
          <div className="ax-inst-panel px-5 py-4">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
              <FileText className="h-4 w-4" aria-hidden />
            </span>
            <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Tax invoices</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{invoicesTotal.toLocaleString()}</p>
            <p className="mt-1 text-sm text-slate-500">GST records</p>
          </div>
        </div>

        <section className="ax-inst-panel overflow-hidden">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Campus OS plan</h2>
                <p className="mt-0.5 text-sm text-slate-600">
                  Current tier: <Badge tone="brand">{currentTier}</Badge>
                  {periodEnd ? (
                    <span className="ml-2 text-slate-500">Renews / ends {periodEnd}</span>
                  ) : null}
                  {pending ? (
                    <span className="ml-2 text-amber-700">
                      Downgrade to {pending} scheduled
                      <Button size="sm" variant="ghost" className="ml-2" onClick={() => clearDown.mutate()} disabled={clearDown.isPending}>
                        Keep current plan
                      </Button>
                    </span>
                  ) : null}
                </p>
              </div>
            </div>
          </div>

          {plansQ.isLoading || subQ.isLoading ? (
            <div className="p-6"><Spinner /></div>
          ) : plansQ.error || subQ.error ? (
            <div className="p-6"><Alert kind="error">{errorMessage(plansQ.error || subQ.error)}</Alert></div>
          ) : !saas.length ? (
            <div className="p-6">
              <EmptyState icon={<Wallet className="h-8 w-8" aria-hidden />} title="No Campus OS plans available" />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[56rem] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    <th className="px-4 py-3 sm:px-5">Plan</th>
                    <th className="px-3 py-3">Price</th>
                    <th className="px-3 py-3">Includes</th>
                    <th className="px-3 py-3">Limits</th>
                    <th className="px-4 py-3 text-right sm:px-5">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {saas.map((plan: Plan) => {
                    const isCurrent =
                      plan.code === currentCode ||
                      (currentCode === "campus_free" && plan.code === "campus_free" && !subQ.data?.subscription);
                    const rank = TIER_ORDER.indexOf(plan.code);
                    const currentRank = Math.max(0, TIER_ORDER.indexOf(currentCode));
                    const isUpgrade = rank > currentRank && plan.price_cents > 0;
                    const isDowngrade = rank < currentRank;
                    const includes = includesForPlan(plan);
                    const caps = capsSummary(plan.limits as Record<string, unknown>);
                    return (
                      <tr
                        key={plan.code}
                        className={cx("align-top hover:bg-slate-50/80", isCurrent && "bg-brand-50/40")}
                      >
                        <td className="px-4 py-4 sm:px-5">
                          <p className="font-semibold text-slate-900">{plan.name}</p>
                          <div className="mt-1 flex flex-wrap gap-1.5">
                            {isCurrent ? <Badge tone="green">Current</Badge> : null}
                            {plan.limits?.white_label ? <Badge tone="brand">White-label</Badge> : null}
                          </div>
                          <p className="mt-1 text-[11px] text-slate-400">Expiry keeps data; Free features remain.</p>
                        </td>
                        <td className="px-3 py-4 whitespace-nowrap text-slate-800">
                          {plan.price_cents <= 0
                            ? "Free"
                            : `${formatMoney(plan.price_cents, plan.currency)} / ${plan.interval === "year" ? "year" : plan.interval}`}
                        </td>
                        <td className="px-3 py-4">
                          <ul className="space-y-1 text-xs text-slate-600">
                            {includes.slice(0, 4).map((line) => (
                              <li key={line}>{line}</li>
                            ))}
                            {includes.length > 4 ? (
                              <li className="text-slate-400">+{includes.length - 4} more</li>
                            ) : null}
                          </ul>
                        </td>
                        <td className="px-3 py-4 text-xs text-slate-500">
                          {caps.length ? caps.join(" · ") : "—"}
                        </td>
                        <td className="px-4 py-4 text-right sm:px-5">
                          <div className="flex flex-wrap items-center justify-end gap-1.5">
                            {isUpgrade ? (
                              <Button size="sm" onClick={() => checkout.mutate(plan.code)} disabled={checkout.isPending}>
                                Upgrade
                              </Button>
                            ) : null}
                            {isDowngrade && plan.code !== currentCode ? (
                              <Button
                                size="sm"
                                variant="secondary"
                                onClick={() => downgrade.mutate(plan.code)}
                                disabled={downgrade.isPending}
                              >
                                Schedule downgrade
                              </Button>
                            ) : null}
                            {isCurrent && !isUpgrade && !isDowngrade ? (
                              <span className="text-xs font-medium text-slate-500">Active plan</span>
                            ) : null}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="ax-inst-panel overflow-hidden">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <h2 className="text-base font-semibold text-slate-900">Student advance payments</h2>
            <p className="mt-0.5 text-sm text-slate-500">
              {paymentsTotal.toLocaleString()} total · page {page}
            </p>
          </div>
          {payments.isLoading ? (
            <div className="p-6"><Spinner /></div>
          ) : payments.error || !payments.data ? (
            <div className="p-6"><Alert kind="error">{errorMessage(payments.error)}</Alert></div>
          ) : payments.data.total === 0 ? (
            <div className="p-6">
              <p className="text-sm text-slate-500">
                No payments yet. They appear here after you pay a student-type advance when adding someone.
              </p>
            </div>
          ) : (
            <div className={cx(payments.isFetching && "opacity-70 transition-opacity")}>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[44rem] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <th className="px-4 py-3 sm:px-5">Date</th>
                      <th className="px-3 py-3">Description</th>
                      <th className="px-3 py-3">Amount</th>
                      <th className="px-4 py-3 sm:px-5">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {payments.data.items.map((p) => {
                      const status = PAYMENT_STATUS[p.status] ?? {
                        label: p.status || "Unknown",
                        tone: "slate" as const,
                      };
                      return (
                        <tr key={p.id} className="hover:bg-slate-50/80">
                          <td className="whitespace-nowrap px-4 py-3 text-slate-600 sm:px-5">
                            {formatDate(p.paid_at)}
                          </td>
                          <td className="px-3 py-3 text-slate-800">
                            {p.description || "Subscription"}
                            {p.method ? ` (${p.method.toUpperCase()})` : ""}
                          </td>
                          <td className="whitespace-nowrap px-3 py-3 tabular-nums text-slate-800">
                            {formatMoney(p.amount_cents, p.currency)}
                          </td>
                          <td className="px-4 py-3 sm:px-5">
                            <Badge tone={status.tone}>{status.label}</Badge>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
              <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
                <Pagination
                  page={payments.data.page}
                  pageSize={payments.data.page_size}
                  total={payments.data.total}
                  onPage={setPage}
                />
              </div>
            </div>
          )}
        </section>

        <section className="ax-inst-panel overflow-hidden">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <h2 className="text-base font-semibold text-slate-900">Tax invoices</h2>
            <p className="mt-0.5 text-sm text-slate-500">
              {invoicesTotal.toLocaleString()} total · page {invoicePage}
            </p>
          </div>
          {invoices.isLoading ? (
            <div className="p-6"><Spinner /></div>
          ) : invoices.error || !invoices.data ? (
            <div className="p-6"><Alert kind="error">{errorMessage(invoices.error)}</Alert></div>
          ) : invoices.data.total === 0 ? (
            <div className="p-6">
              <p className="text-sm text-slate-500">
                GST invoices appear here after a captured payment when GST is enabled.
              </p>
            </div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[44rem] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <th className="px-4 py-3 sm:px-5">Invoice</th>
                      <th className="px-3 py-3">Status</th>
                      <th className="px-3 py-3">Taxable</th>
                      <th className="px-3 py-3">Total</th>
                      <th className="px-4 py-3 text-right sm:px-5">PDF</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {invoices.data.items.map((inv) => (
                      <tr key={inv.id} className="hover:bg-slate-50/80">
                        <td className="px-4 py-3 sm:px-5">
                          <span className="font-mono text-slate-900">{inv.invoice_number}</span>
                        </td>
                        <td className="px-3 py-3">
                          <Badge tone={inv.status === "issued" ? "green" : "slate"}>
                            {String(inv.status || "issued")}
                          </Badge>
                        </td>
                        <td className="px-3 py-3 tabular-nums text-slate-700">
                          {formatMoney(inv.taxable_cents, inv.currency)}
                        </td>
                        <td className="px-3 py-3 tabular-nums font-medium text-slate-900">
                          {formatMoney(inv.total_cents, inv.currency)}
                        </td>
                        <td className="px-4 py-3 text-right sm:px-5">
                          <a
                            href={institute.invoicePdfUrl(inv.id)}
                            className="font-medium text-brand-600 hover:underline"
                            download
                          >
                            PDF
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
                <Pagination
                  page={invoices.data.page}
                  pageSize={invoices.data.page_size}
                  total={invoices.data.total}
                  onPage={setInvoicePage}
                />
              </div>
            </>
          )}
        </section>
      </div>
    </>
  );
}
