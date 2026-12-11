import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { formatMoney } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { catalogue, orders } from "../../services/endpoints";

function idempotencyKey(productId: string): string {
  return `cat-${productId}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export function CandidateCataloguePage() {
  const toast = useToast();
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({ queryKey: ["catalogue", "products"], queryFn: catalogue.products });
  const checkout = useMutation({
    mutationFn: (productId: string) =>
      orders.checkout({ product_id: productId, idempotency_key: idempotencyKey(productId), quantity: 1 }),
    onSuccess: (result) => {
      void qc.invalidateQueries({ queryKey: ["orders"] });
      const url = result.checkout?.url;
      if (url) {
        window.location.assign(url);
        return;
      }
      if (result.checkout?.mode === "instant" || result.order?.status === "fulfilled") {
        toast.success(`Order ${result.order.order_number} fulfilled.`);
        return;
      }
      toast.success(`Order ${result.order.order_number} created (${result.order.status}).`);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (isLoading) return <Spinner />;
  if (error) return <Alert kind="error">{errorMessage(error)}</Alert>;
  const items = data?.items ?? [];
  const catalogueDisabled = data?.enabled === false;
  return (
    <>
      <PageHeader
        title="Services catalogue"
        description="Individual services with approved pricing. Order checkout opens when ENABLE_MONETIZATION_CHECKOUT_V2 is on."
      />
      {catalogueDisabled ? (
        <EmptyState title="Catalogue disabled">
          <p className="text-sm text-slate-500">
            The services catalogue is turned off in platform settings
            {data?.reason ? ` (${data.reason})` : ""}. Your current plans and billing are unchanged.
          </p>
        </EmptyState>
      ) : items.length === 0 ? (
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
              <Button
                className="mt-3"
                size="sm"
                disabled={checkout.isPending}
                onClick={() => checkout.mutate(p.id)}
              >
                {checkout.isPending ? "Starting…" : "Order"}
              </Button>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
