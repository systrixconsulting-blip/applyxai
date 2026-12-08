import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Alert, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { formatMoney } from "../../lib/format";
import { errorMessage, request } from "../../services/api";

type LedgerEntry = {
  id: string;
  entry_number: string;
  posted_at: string | null;
  currency: string;
  debit_account: string;
  credit_account: string;
  amount_cents: number;
  memo: string;
  source_type: string;
};

const adminFinance = {
  list: () => request<{ items: LedgerEntry[] }>("/admin/finance/ledger").then((d) => d.items),
  post: (body: {
    debit_account: string;
    credit_account: string;
    amount_cents: number;
    currency?: string;
    memo?: string;
    idempotency_key?: string;
  }) => request<LedgerEntry>("/admin/finance/ledger", { method: "POST", body }),
};

export function AdminFinancePage() {
  const toast = useToast();
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({ queryKey: ["admin", "finance", "ledger"], queryFn: adminFinance.list });
  const [debit, setDebit] = useState("cash");
  const [credit, setCredit] = useState("revenue");
  const [cents, setCents] = useState("10000");
  const [memo, setMemo] = useState("");
  const post = useMutation({
    mutationFn: () =>
      adminFinance.post({
        debit_account: debit,
        credit_account: credit,
        amount_cents: Number(cents) || 0,
        memo,
        idempotency_key: `manual-${Date.now()}`,
      }),
    onSuccess: () => {
      toast.success("Ledger entry posted");
      void qc.invalidateQueries({ queryKey: ["admin", "finance", "ledger"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (isLoading) return <Spinner />;
  if (error) return <Alert kind="error">{errorMessage(error)}</Alert>;
  const items = data ?? [];

  return (
    <>
      <PageHeader title="Finance ledger" description="Double-entry journal for order payments and manual adjustments." />
      <Card className="mb-4 p-4">
        <div className="grid gap-3 sm:grid-cols-4">
          <label className="text-sm">
            Debit
            <input className="mt-1 w-full rounded border px-2 py-1" value={debit} onChange={(e) => setDebit(e.target.value)} />
          </label>
          <label className="text-sm">
            Credit
            <input className="mt-1 w-full rounded border px-2 py-1" value={credit} onChange={(e) => setCredit(e.target.value)} />
          </label>
          <label className="text-sm">
            Amount (cents)
            <input className="mt-1 w-full rounded border px-2 py-1" value={cents} onChange={(e) => setCents(e.target.value)} />
          </label>
          <label className="text-sm">
            Memo
            <input className="mt-1 w-full rounded border px-2 py-1" value={memo} onChange={(e) => setMemo(e.target.value)} />
          </label>
        </div>
        <Button className="mt-3" size="sm" disabled={post.isPending} onClick={() => post.mutate()}>
          Post entry
        </Button>
      </Card>
      {items.length === 0 ? (
        <EmptyState title="No ledger entries yet" />
      ) : (
        <div className="overflow-x-auto rounded border border-slate-200">
          <table className="min-w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-3 py-2">Entry</th>
                <th className="px-3 py-2">Posted</th>
                <th className="px-3 py-2">Debit</th>
                <th className="px-3 py-2">Credit</th>
                <th className="px-3 py-2">Amount</th>
                <th className="px-3 py-2">Source</th>
                <th className="px-3 py-2">Memo</th>
              </tr>
            </thead>
            <tbody>
              {items.map((row) => (
                <tr key={row.id} className="border-t border-slate-100">
                  <td className="px-3 py-2 font-mono text-xs">{row.entry_number}</td>
                  <td className="px-3 py-2">{row.posted_at ? new Date(row.posted_at).toLocaleString() : "—"}</td>
                  <td className="px-3 py-2">{row.debit_account}</td>
                  <td className="px-3 py-2">{row.credit_account}</td>
                  <td className="px-3 py-2">{formatMoney(row.amount_cents, row.currency)}</td>
                  <td className="px-3 py-2">{row.source_type || "—"}</td>
                  <td className="px-3 py-2">{row.memo || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
