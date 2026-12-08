import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Pagination } from "../../components/Pagination";
import { Alert, Card, PageHeader, Spinner, cx } from "../../components/ui";
import { PaymentHistoryTable } from "../../features/billing/PaymentHistoryTable";
import { formatMoney } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";

const PAGE_SIZE = 20;

/** Student advance payments and the GST invoices issued for them. */
export function InstituteBillingPage() {
  const [page, setPage] = useState(1);
  const [invoicePage, setInvoicePage] = useState(1);
  const payments = useQuery({
    queryKey: ["institute", "payments", page], queryFn: () => institute.payments({ page, page_size: PAGE_SIZE }), placeholderData: keepPreviousData,
  });
  const invoices = useQuery({
    queryKey: ["institute", "invoices", invoicePage], queryFn: () => institute.invoices({ page: invoicePage, page_size: PAGE_SIZE }), placeholderData: keepPreviousData,
  });
  return (
    <>
      <PageHeader title="Billing" description="Student advance payments and the tax invoices issued for them." />
      <Card title="Payments">
        {payments.isLoading ? <Spinner /> : payments.error || !payments.data ? <Alert kind="error">{errorMessage(payments.error)}</Alert> : payments.data.total === 0 ? (
          <p className="text-sm text-slate-500">No payments yet. They appear here after you pay a student-type advance when adding someone.</p>
        ) : (
          <div className={cx(payments.isFetching && "opacity-70 transition-opacity")}>
            <PaymentHistoryTable payments={payments.data.items} />
            <Pagination page={payments.data.page} pageSize={payments.data.page_size} total={payments.data.total} onPage={setPage} />
          </div>
        )}
      </Card>
      <Card title="Tax invoices" className="mt-6">
        {invoices.isLoading ? <Spinner /> : invoices.error || !invoices.data ? <Alert kind="error">{errorMessage(invoices.error)}</Alert> : invoices.data.total === 0 ? (
          <p className="text-sm text-slate-500">GST invoices appear here after a captured payment when GST is enabled.</p>
        ) : (
          <>
            <ul className="divide-y divide-slate-100 text-sm">
              {invoices.data.items.map((inv) => (
                <li key={inv.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <span>
                    <span className="font-mono">{inv.invoice_number}</span>
                    <span className="ml-2 capitalize text-slate-500">{inv.status}</span>
                  </span>
                  <span className="flex items-center gap-3">
                    <span>{formatMoney(inv.total_cents, inv.currency)}</span>
                    <a href={institute.invoicePdfUrl(inv.id)} className="font-medium text-brand-600 hover:underline" download>PDF</a>
                  </span>
                </li>
              ))}
            </ul>
            <Pagination page={invoices.data.page} pageSize={invoices.data.page_size} total={invoices.data.total} onPage={setInvoicePage} />
          </>
        )}
      </Card>
    </>
  );
}
