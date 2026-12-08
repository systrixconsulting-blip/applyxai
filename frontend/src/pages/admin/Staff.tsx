import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { TextInput } from "../../components/form";
import { ConfirmDialog } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { Badge, Button, Card, PageHeader, Spinner } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { adminStaff } from "../../services/endpoints";

const ROLES = [
  { value: "internal_agent", label: "Internal agent" },
  { value: "internal_agent_lead", label: "Internal agent lead" },
  { value: "internal_ops", label: "Internal ops" },
] as const;

const SCOPES = [
  { value: "support", label: "Support" },
  { value: "placement", label: "Placement" },
  { value: "billing_inquiry", label: "Billing inquiry" },
] as const;

export function AdminStaffPage() {
  const toast = useToast();
  const client = useQueryClient();
  const memberships = useQuery({ queryKey: ["admin", "staff", "memberships"], queryFn: () => adminStaff.memberships() });
  const assignments = useQuery({ queryKey: ["admin", "staff", "assignments"], queryFn: () => adminStaff.assignments() });
  const invalidate = () => {
    void client.invalidateQueries({ queryKey: ["admin", "staff"] });
  };
  const revokeMembership = useMutation({
    mutationFn: (id: string) => adminStaff.revokeMembership(id),
    onSuccess: () => { toast.success("Membership revoked."); invalidate(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const revokeAssignment = useMutation({
    mutationFn: (id: string) => adminStaff.revokeAssignment(id),
    onSuccess: () => { toast.success("Assignment revoked."); invalidate(); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const [confirm, setConfirm] = useState<{ what: "membership" | "assignment"; id: string } | null>(null);
  const [memberUserId, setMemberUserId] = useState("");
  const [memberRole, setMemberRole] = useState<(typeof ROLES)[number]["value"]>("internal_agent");
  const [department, setDepartment] = useState("");
  const [staffUserId, setStaffUserId] = useState("");
  const [candidateUserId, setCandidateUserId] = useState("");
  const [scope, setScope] = useState<(typeof SCOPES)[number]["value"]>("support");

  const grantMembership = useMutation({
    mutationFn: () => adminStaff.createMembership({ user_id: memberUserId.trim(), role: memberRole, department: department.trim() }),
    onSuccess: () => {
      toast.success("Staff membership granted");
      setMemberUserId("");
      setDepartment("");
      invalidate();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const grantAssignment = useMutation({
    mutationFn: () =>
      adminStaff.createAssignment({
        staff_user_id: staffUserId.trim(),
        candidate_user_id: candidateUserId.trim(),
        scope,
      }),
    onSuccess: () => {
      toast.success("Candidate assignment created");
      setStaffUserId("");
      setCandidateUserId("");
      invalidate();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Internal staff"
        description="Grant Internal Agent membership and candidate assignments. User IDs come from Admin → Users."
      />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-3 p-4">
          <h2 className="text-sm font-semibold text-slate-900">Grant staff membership</h2>
          <TextInput label="User ID (UUID)" value={memberUserId} onChange={setMemberUserId} />
          <label className="block text-sm">
            <span className="mb-1 block font-medium text-slate-700">Role</span>
            <select
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={memberRole}
              onChange={(e) => setMemberRole(e.target.value as typeof memberRole)}
            >
              {ROLES.map((r) => (
                <option key={r.value} value={r.value}>{r.label}</option>
              ))}
            </select>
          </label>
          <TextInput label="Department (optional)" value={department} onChange={setDepartment} />
          <Button
            type="button"
            disabled={!memberUserId.trim() || grantMembership.isPending}
            onClick={() => grantMembership.mutate()}
          >
            Grant membership
          </Button>
        </Card>
        <Card className="space-y-3 p-4">
          <h2 className="text-sm font-semibold text-slate-900">Assign candidate to staff</h2>
          <TextInput label="Staff user ID" value={staffUserId} onChange={setStaffUserId} />
          <TextInput label="Candidate user ID" value={candidateUserId} onChange={setCandidateUserId} />
          <label className="block text-sm">
            <span className="mb-1 block font-medium text-slate-700">Scope</span>
            <select
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={scope}
              onChange={(e) => setScope(e.target.value as typeof scope)}
            >
              {SCOPES.map((s) => (
                <option key={s.value} value={s.value}>{s.label}</option>
              ))}
            </select>
          </label>
          <Button
            type="button"
            disabled={!staffUserId.trim() || !candidateUserId.trim() || grantAssignment.isPending}
            onClick={() => grantAssignment.mutate()}
          >
            Create assignment
          </Button>
        </Card>
      </div>
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Memberships">
          {memberships.isLoading ? <Spinner /> : (memberships.data ?? []).length === 0 ? (
            <p className="text-sm text-slate-500">No staff memberships yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {(memberships.data ?? []).map((m: any) => (
                <li key={m.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900">{m.email || m.user_id}</p>
                    <p className="text-xs text-slate-500">{m.role} · {m.department || "no department"}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={m.status === "active" ? "green" : "slate"}>{m.status}</Badge>
                    {m.status === "active" && (
                      <Button size="sm" variant="danger" loading={revokeMembership.isPending} onClick={() => setConfirm({ what: "membership", id: m.id })}>
                        Revoke
                      </Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <Card title="Candidate assignments">
          {assignments.isLoading ? <Spinner /> : (assignments.data ?? []).length === 0 ? (
            <p className="text-sm text-slate-500">No assignments yet.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {(assignments.data ?? []).map((a: any) => (
                <li key={a.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-slate-900">{a.candidate_email || a.candidate_user_id}</p>
                    <p className="text-xs text-slate-500">{a.staff_email || a.staff_user_id} · {a.scope}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={a.status === "active" ? "green" : "slate"}>{a.status}</Badge>
                    {a.status === "active" && (
                      <Button size="sm" variant="danger" loading={revokeAssignment.isPending} onClick={() => setConfirm({ what: "assignment", id: a.id })}>
                        Revoke
                      </Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
      <ConfirmDialog
        open={confirm !== null}
        title={confirm?.what === "membership" ? "Revoke this membership?" : "Revoke this assignment?"}
        confirmLabel="Revoke"
        danger
        loading={revokeMembership.isPending || revokeAssignment.isPending}
        onClose={() => setConfirm(null)}
        onConfirm={() => {
          if (!confirm) return;
          const done = { onSettled: () => setConfirm(null) };
          if (confirm.what === "membership") revokeMembership.mutate(confirm.id, done);
          else revokeAssignment.mutate(confirm.id, done);
        }}
        message={<p className="text-sm text-slate-600">{confirm?.what === "membership"
          ? "This person loses access to the staff tools straight away."
          : "The agent stops seeing this candidate's work straight away."}</p>}
      />
    </>
  );
}
