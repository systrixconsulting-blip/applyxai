import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound } from "lucide-react";
import { useState } from "react";
import { TextInput } from "../../components/form";
import { ConfirmDialog } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { formatDate } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { admin } from "../../services/endpoints";
import type { AdminEntitlement } from "../../types";
import { FilterChip, PAGE_SIZE, Table, Td, UserLink } from "./shared";

const STATUSES = ["active", "pending", "expired", "revoked"] as const;
const TONES = { active: "green", pending: "amber", expired: "slate", revoked: "red" } as const;

export function AdminEntitlementsPage() {
  const client = useQueryClient();
  const toast = useToast();
  const [status, setStatus] = useState("");
  const [term, setTerm] = useState("");
  const q = useDebounced(term.trim());
  const [page, setPage] = useState(1);
  const [grant, setGrant] = useState({ user_id: "", sku: "", ends_at: "", note: "" });
  const [revoking, setRevoking] = useState<AdminEntitlement | null>(null);
  const [reason, setReason] = useState("");
  const query = { status: status || undefined, q: q || undefined, page, page_size: PAGE_SIZE };
  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: ["admin", "entitlements", query], queryFn: () => admin.entitlements(query), placeholderData: keepPreviousData,
  });
  const refresh = () => void client.invalidateQueries({ queryKey: ["admin", "entitlements"] });
  const give = useMutation({
    mutationFn: () => admin.grantEntitlement({
      user_id: grant.user_id.trim(), sku: grant.sku.trim(), note: grant.note.trim() || undefined,
      ends_at: grant.ends_at ? new Date(grant.ends_at).toISOString() : undefined,
    }),
    onSuccess: () => { toast.success("Entitlement granted."); setGrant({ user_id: "", sku: "", ends_at: "", note: "" }); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const revoke = useMutation({
    mutationFn: () => admin.revokeEntitlement(revoking!.id, reason.trim()),
    onSuccess: () => { toast.success("Entitlement revoked."); setRevoking(null); setReason(""); refresh(); },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader title="Entitlements" description="Product access granted outside a subscription. Every grant and revoke is saved in the audit log." />
      <Card title="Grant an entitlement" className="mb-6">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <TextInput label="User ID" value={grant.user_id} onChange={(v) => setGrant((g) => ({ ...g, user_id: v }))} placeholder="Copy it from the user page" />
          <TextInput label="Product code (SKU)" value={grant.sku} onChange={(v) => setGrant((g) => ({ ...g, sku: v }))} />
          <TextInput label="Ends on (optional)" type="date" value={grant.ends_at} onChange={(v) => setGrant((g) => ({ ...g, ends_at: v }))} />
          <TextInput label="Note" value={grant.note} onChange={(v) => setGrant((g) => ({ ...g, note: v }))} />
        </div>
        <Button className="mt-4" loading={give.isPending} disabled={!grant.user_id.trim() || !grant.sku.trim()} onClick={() => give.mutate()}>Grant</Button>
      </Card>
      <Card>
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[14rem] flex-1">
            <TextInput label="Search" value={term} onChange={(v) => { setTerm(v); setPage(1); }} placeholder="User email or product code" />
          </div>
          <div className="flex flex-wrap gap-2">
            <FilterChip active={status === ""} onClick={() => { setStatus(""); setPage(1); }}>All</FilterChip>
            {STATUSES.map((s) => (
              <FilterChip key={s} active={status === s} onClick={() => { setStatus(status === s ? "" : s); setPage(1); }}>
                {s.charAt(0).toUpperCase() + s.slice(1)}
              </FilterChip>
            ))}
          </div>
        </div>
      </Card>
      <div className="mt-6">
        {isLoading ? <Spinner /> : error || !data ? <Alert kind="error">{errorMessage(error)}</Alert> : data.total === 0 ? (
          <Card><EmptyState icon={<KeyRound className="h-10 w-10" />} title="No entitlements">Granted access appears here.</EmptyState></Card>
        ) : (
          <Card>
            <Table head={["User", "Product", "Status", "Source", "Starts", "Ends", ""]} dim={isFetching}>
              {data.items.map((e) => (
                <tr key={e.id} className="hover:bg-slate-50/80">
                  <Td className="whitespace-nowrap"><UserLink id={e.user_id} email={e.user_email} /></Td>
                  <Td className="font-medium text-slate-900">{e.sku}</Td>
                  <Td><Badge tone={TONES[e.status]}>{e.status}</Badge></Td>
                  <Td className="text-slate-600">{e.source_type || "—"}</Td>
                  <Td className="whitespace-nowrap text-slate-600">{e.starts_at ? formatDate(e.starts_at) : "—"}</Td>
                  <Td className="whitespace-nowrap text-slate-600">{e.ends_at ? formatDate(e.ends_at) : "No end"}</Td>
                  <Td>{e.status === "active" || e.status === "pending" ? <Button size="sm" variant="danger" onClick={() => setRevoking(e)}>Revoke</Button> : null}</Td>
                </tr>
              ))}
            </Table>
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </Card>
        )}
      </div>
      <ConfirmDialog
        open={revoking !== null} title="Revoke this entitlement?" confirmLabel="Revoke" danger loading={revoke.isPending}
        onClose={() => { setRevoking(null); setReason(""); }} onConfirm={() => revoke.mutate()}
        message={(
          <div className="space-y-3">
            <p className="text-sm text-slate-600">{revoking?.user_email} loses access to {revoking?.sku} straight away.</p>
            <TextInput label="Reason (saved in the audit log)" value={reason} onChange={setReason} />
          </div>
        )}
      />
    </>
  );
}
