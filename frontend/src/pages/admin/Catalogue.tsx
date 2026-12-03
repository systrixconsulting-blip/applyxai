import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { TextInput } from "../../components/form";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { formatMoney } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { adminCatalogue } from "../../services/endpoints";
import type { CataloguePrice, CatalogueProduct, PriceBook } from "../../types";
import { Table, Td } from "./shared";

export function AdminCataloguePage() {
  const qc = useQueryClient();
  const toast = useToast();
  const [sku, setSku] = useState("");
  const [name, setName] = useState("");
  const products = useQuery({ queryKey: ["admin", "catalogue", "products"], queryFn: adminCatalogue.products });
  const books = useQuery({ queryKey: ["admin", "catalogue", "price-books"], queryFn: adminCatalogue.priceBooks });
  const createProduct = useMutation({
    mutationFn: () => adminCatalogue.createProduct({ sku, name, segment: "candidate", product_type: "one_time" }),
    onSuccess: () => {
      toast.success("Draft product created");
      setSku("");
      setName("");
      qc.invalidateQueries({ queryKey: ["admin", "catalogue", "products"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (products.isLoading || books.isLoading) return <Spinner />;
  if (products.error || books.error) {
    return <Alert kind="error">{errorMessage(products.error ?? books.error)}</Alert>;
  }

  return (
    <>
      <PageHeader title="Product catalogue" description="Draft SKUs and prices only. Publish requires approved price and active price book." />
      <Card className="mb-6 space-y-3 p-4">
        <h2 className="text-sm font-semibold text-slate-900">New draft product</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <TextInput label="SKU" value={sku} onChange={setSku} />
          <TextInput label="Name" value={name} onChange={setName} />
        </div>
        <Button disabled={!sku || !name || createProduct.isPending} onClick={() => createProduct.mutate()}>
          Create draft
        </Button>
      </Card>
      <ProductTable products={products.data ?? []} books={books.data ?? []} />
      <PriceBookSection books={books.data ?? []} onRefresh={() => books.refetch()} />
    </>
  );
}

function ProductTable({ products, books }: { products: CatalogueProduct[]; books: PriceBook[] }) {
  const qc = useQueryClient();
  const toast = useToast();
  if (products.length === 0) return <EmptyState title="No products"><p className="text-sm text-slate-500">Create a draft SKU to get started.</p></EmptyState>;

  return (
    <Table head={["SKU", "Name", "Status", "Actions"]}>
      {products.map((p) => (
        <ProductRow key={p.id} product={p} books={books} onChange={() => qc.invalidateQueries({ queryKey: ["admin", "catalogue"] })} toast={toast} />
      ))}
    </Table>
  );
}

function ProductRow({
  product, books, onChange, toast,
}: {
  product: CatalogueProduct;
  books: PriceBook[];
  onChange: () => void;
  toast: ReturnType<typeof useToast>;
}) {
  const [cents, setCents] = useState("");
  const prices = useQuery({
    queryKey: ["admin", "catalogue", "prices", product.id],
    queryFn: () => adminCatalogue.productPrices(product.id),
  });
  const setStatus = useMutation({
    mutationFn: (status: "draft" | "active" | "archived") => adminCatalogue.setProductStatus(product.id, status),
    onSuccess: () => { toast.success("Product status updated"); onChange(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const addPrice = useMutation({
    mutationFn: () => adminCatalogue.createDraftPrice(product.id, { amount_cents: Number(cents) || 0, currency: "INR" }),
    onSuccess: () => { toast.success("Draft price added"); setCents(""); prices.refetch(); onChange(); },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <tr>
        <Td>{product.sku}</Td>
        <Td>{product.name}</Td>
        <Td><Badge>{product.status}</Badge></Td>
        <Td className="space-x-2">
          {product.status !== "active" && (
            <Button size="sm" variant="secondary" onClick={() => setStatus.mutate("active")}>Activate</Button>
          )}
        </Td>
      </tr>
      <tr className="bg-slate-50">
        <td colSpan={4} className="px-5 py-3">
          <div className="flex flex-wrap items-end gap-2 py-2">
            <TextInput label="Draft price (paise)" value={cents} onChange={setCents} className="w-40" />
            <Button size="sm" onClick={() => addPrice.mutate()}>Add draft price</Button>
          </div>
          <PriceActions prices={prices.data ?? []} toast={toast} onChange={() => { prices.refetch(); onChange(); }} />
          {books.length === 0 && <p className="text-xs text-amber-700">Activate a price book before publishing prices.</p>}
        </td>
      </tr>
    </>
  );
}

function PriceActions({ prices, toast, onChange }: { prices: CataloguePrice[]; toast: ReturnType<typeof useToast>; onChange: () => void }) {
  const approve = useMutation({
    mutationFn: adminCatalogue.approvePrice,
    onSuccess: () => { toast.success("Price approved"); onChange(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const publish = useMutation({
    mutationFn: adminCatalogue.publishPrice,
    onSuccess: () => { toast.success("Price published"); onChange(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  if (prices.length === 0) return <p className="text-xs text-slate-500">No prices yet.</p>;
  return (
    <ul className="mt-2 space-y-1 text-sm">
      {prices.map((pr) => (
        <li key={pr.id} className="flex flex-wrap items-center gap-2">
          <span>{formatMoney(pr.amount_cents, pr.currency)}</span>
          <Badge>{pr.status}</Badge>
          {pr.status === "draft" && <Button size="sm" variant="secondary" onClick={() => approve.mutate(pr.id)}>Approve</Button>}
          {pr.status === "approved" && <Button size="sm" onClick={() => publish.mutate(pr.id)}>Publish</Button>}
        </li>
      ))}
    </ul>
  );
}

function PriceBookSection({ books, onRefresh }: { books: PriceBook[]; onRefresh: () => void }) {
  const toast = useToast();
  const [code, setCode] = useState("default");
  const [bookName, setBookName] = useState("Default");
  const create = useMutation({
    mutationFn: () => adminCatalogue.createPriceBook({ code, name: bookName, currency: "INR" }),
    onSuccess: () => { toast.success("Price book created"); onRefresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const activate = useMutation({
    mutationFn: (id: string) => adminCatalogue.setPriceBookStatus(id, "active"),
    onSuccess: () => { toast.success("Price book active"); onRefresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <Card className="mt-8 space-y-3 p-4">
      <h2 className="text-sm font-semibold">Price books</h2>
      <div className="flex flex-wrap gap-2">
        <TextInput label="Code" value={code} onChange={setCode} className="w-32" />
        <TextInput label="Name" value={bookName} onChange={setBookName} className="w-48" />
        <Button onClick={() => create.mutate()}>Create draft book</Button>
      </div>
      <ul className="text-sm text-slate-700">
        {books.map((b) => (
          <li key={b.id} className="flex items-center gap-2 py-1">
            {b.code} · {b.status}
            {b.status !== "active" && <Button size="sm" variant="secondary" onClick={() => activate.mutate(b.id)}>Activate</Button>}
          </li>
        ))}
      </ul>
    </Card>
  );
}
