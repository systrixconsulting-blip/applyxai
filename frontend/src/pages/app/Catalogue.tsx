import { useQuery } from "@tanstack/react-query";
import { Alert, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { formatMoney } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { catalogue } from "../../services/endpoints";

export function CandidateCataloguePage() {
  const { data, isLoading, error } = useQuery({ queryKey: ["catalogue", "products"], queryFn: catalogue.products });
  if (isLoading) return <Spinner />;
  if (error) return <Alert kind="error">{errorMessage(error)}</Alert>;
  const items = data ?? [];
  return (
    <>
      <PageHeader
        title="Services catalogue"
        description="Individual services with approved pricing. Checkout uses your existing billing until the new order flow is enabled."
      />
      {items.length === 0 ? (
        <EmptyState title="No services available">
          <p className="text-sm text-slate-500">New catalogue offerings will appear here when published. Your current plans and billing are unchanged.</p>
        </EmptyState>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {items.map((p) => (
            <Card key={p.id} className="p-4">
              <p className="text-xs font-medium uppercase text-slate-500">{p.sku}</p>
              <h3 className="text-lg font-semibold text-slate-900">{p.name}</h3>
              <p className="mt-1 text-sm text-slate-600">{p.description || "—"}</p>
              <p className="mt-3 text-sm font-medium text-slate-900">
                {p.price_cents != null && p.currency ? formatMoney(p.price_cents, p.currency) : "—"}
              </p>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
