import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { TextInput } from "../../components/form";
import { useToast } from "../../components/Toast";
import { Alert, Button, Card, PageHeader } from "../../components/ui";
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
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Internal staff"
        description="Grant Internal Agent membership and candidate assignments. User IDs come from Admin → Users."
      />
      <div className="mb-4">
        <Alert kind="info">
          Revocation and listing remain API-only until a later increment; use audit logs for changes.
        </Alert>
      </div>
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
    </>
  );
}
