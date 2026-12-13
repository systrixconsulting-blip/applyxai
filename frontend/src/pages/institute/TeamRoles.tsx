import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Search, Shield, Trash2, Users } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Select, TextInput, Toggle } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, EmptyState, PageHeader, Spinner, cx } from "../../components/ui";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import { useCampusPagedList, type CampusListQuery } from "./CampusDataTable";
import { prettyStatus } from "./campusUi";

const ROLES_PAGE_SIZE = 20;
const TEAM_PAGE_SIZE = 20;

export function InstituteTeamRolesPage() {
  const toast = useToast();
  const client = useQueryClient();
  const permsQ = useQuery({ queryKey: ["institute", "permissions"], queryFn: () => institute.campus.permissionsCatalog() });

  const [roleModalOpen, setRoleModalOpen] = useState(false);
  const [roleName, setRoleName] = useState("Custom role");
  const [selectedPerms, setSelectedPerms] = useState<string[]>([]);
  const [editingRoleId, setEditingRoleId] = useState("");

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRoleId, setInviteRoleId] = useState("");

  const [rolesSearchRaw, setRolesSearchRaw] = useState("");
  const rolesSearch = useDebounced(rolesSearchRaw.trim(), 300);
  const [rolesPage, setRolesPage] = useState(1);
  const [selectedRoleIds, setSelectedRoleIds] = useState<Set<string>>(new Set());
  const [roleDeleteId, setRoleDeleteId] = useState<string | null>(null);
  const [confirmBulkRoles, setConfirmBulkRoles] = useState(false);

  const [teamSearchRaw, setTeamSearchRaw] = useState("");
  const teamSearch = useDebounced(teamSearchRaw.trim(), 300);
  const [teamPage, setTeamPage] = useState(1);

  useEffect(() => {
    setRolesPage(1);
    setSelectedRoleIds(new Set());
  }, [rolesSearch]);

  useEffect(() => {
    setTeamPage(1);
  }, [teamSearch]);

  const rolesQuery = useMemo(
    (): CampusListQuery => ({ q: rolesSearch || undefined, page: rolesPage, page_size: ROLES_PAGE_SIZE }),
    [rolesSearch, rolesPage],
  );
  const teamQuery = useMemo(
    (): CampusListQuery => ({ q: teamSearch || undefined, page: teamPage, page_size: TEAM_PAGE_SIZE }),
    [teamSearch, teamPage],
  );

  const rolesList = useCampusPagedList("roles", (q) => institute.campus.roles(q), rolesQuery);
  const teamList = useCampusPagedList("team", (q) => institute.campus.team(q), teamQuery);

  const roles = rolesList.data?.items || [];
  const rolesTotal = Number(rolesList.data?.total ?? roles.length);
  const team = teamList.data?.items || [];
  const teamTotal = Number(teamList.data?.total ?? team.length);
  const catalog = permsQ.data?.items || [];

  const customIdsOnPage = roles
    .filter((r) => !r.is_system)
    .map((r) => String(r.id || ""))
    .filter(Boolean);
  const allCustomSelected =
    customIdsOnPage.length > 0 && customIdsOnPage.every((id) => selectedRoleIds.has(id));
  const systemCount = roles.filter((r) => Boolean(r.is_system)).length;
  const customCount = roles.filter((r) => !r.is_system).length;

  const editing = useMemo(
    () =>
      roles.find((r) => String(r.id) === editingRoleId) as
        | { id: string; name: string; permissions?: string[]; is_system?: boolean }
        | undefined,
    [roles, editingRoleId],
  );

  function resetRoleForm() {
    setEditingRoleId("");
    setRoleName("Custom role");
    setSelectedPerms([]);
  }

  function openCreateRole() {
    resetRoleForm();
    setRoleModalOpen(true);
  }

  function openEditRole(row: Record<string, unknown>) {
    setEditingRoleId(String(row.id || ""));
    setRoleName(String(row.name || ""));
    setSelectedPerms(Array.isArray(row.permissions) ? row.permissions.map(String) : []);
    setRoleModalOpen(true);
  }

  const toggleRole = (id: string) => {
    setSelectedRoleIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleCustomPage = () => {
    setSelectedRoleIds((prev) => {
      const next = new Set(prev);
      if (allCustomSelected) for (const id of customIdsOnPage) next.delete(id);
      else for (const id of customIdsOnPage) next.add(id);
      return next;
    });
  };

  const saveRole = useMutation({
    mutationFn: () =>
      institute.campus.saveRole(
        { name: roleName, permissions: selectedPerms },
        editingRoleId || undefined,
      ),
    onSuccess: () => {
      toast.success(editingRoleId ? "Role updated." : "Role created.");
      resetRoleForm();
      setRoleModalOpen(false);
      void client.invalidateQueries({ queryKey: ["institute", "campus", "roles"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const deleteRole = useMutation({
    mutationFn: (id: string) => institute.campus.deleteRole(id),
    onSuccess: () => {
      toast.success("Role deleted.");
      setRoleDeleteId(null);
      void client.invalidateQueries({ queryKey: ["institute", "campus", "roles"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const bulkDeleteRoles = useMutation({
    mutationFn: (ids: string[]) => institute.campus.bulkDeleteRoles(ids),
    onSuccess: (res) => {
      toast.success(`Deleted ${Number((res as { deleted?: number }).deleted ?? selectedRoleIds.size)} role(s).`);
      setConfirmBulkRoles(false);
      setSelectedRoleIds(new Set());
      void client.invalidateQueries({ queryKey: ["institute", "campus", "roles"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const invite = useMutation({
    mutationFn: () =>
      institute.campus.inviteTeam({
        email: inviteEmail,
        custom_role_id: inviteRoleId || null,
        legacy_role: "staff",
      }),
    onSuccess: (res) => {
      toast.success(res.temp_password ? `Invited. Temp password: ${String(res.temp_password)}` : "Team member added.");
      setInviteEmail("");
      void client.invalidateQueries({ queryKey: ["institute", "campus", "team"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const assign = useMutation({
    mutationFn: ({ memberId, custom_role_id }: { memberId: string; custom_role_id: string | null }) =>
      institute.campus.assignTeamRole(memberId, custom_role_id),
    onSuccess: () => {
      toast.success("Role assigned.");
      void client.invalidateQueries({ queryKey: ["institute", "campus", "team"] });
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const exportAudit = async (format: "json" | "csv") => {
    try {
      const res = await fetch(`/api/institute/campus/audit/export?format=${format}`, { credentials: "include" });
      if (!res.ok) throw new Error("Export failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `campus-audit.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      toast.error(errorMessage(e));
    }
  };

  const loading =
    permsQ.isLoading ||
    (rolesList.isLoading && !rolesList.data) ||
    (teamList.isLoading && !teamList.data);

  if (loading) return <Spinner />;
  if (rolesList.error) return <Alert kind="error">{errorMessage(rolesList.error)}</Alert>;
  if (teamList.error) return <Alert kind="error">{errorMessage(teamList.error)}</Alert>;

  const roleOptions = [
    { value: "", label: "Legacy staff / enum only" },
    ...roles.map((r) => ({ value: String(r.id), label: String(r.name) })),
  ];

  return (
    <>
      <PageHeader
        title="Team & roles"
        description="Custom permission roles for campus staff. Export the audit log when your plan includes audit export."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button type="button" variant="secondary" size="sm" onClick={() => void exportAudit("json")}>
              Export JSON
            </Button>
            <Button type="button" variant="secondary" size="sm" onClick={() => void exportAudit("csv")}>
              Export CSV
            </Button>
            <Button type="button" onClick={openCreateRole}>
              <Plus className="h-4 w-4" aria-hidden /> Create custom role
            </Button>
          </div>
        }
      />

      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="ax-inst-panel px-5 py-4">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
              <Shield className="h-4 w-4" aria-hidden />
            </span>
            <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Roles</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{rolesTotal.toLocaleString()}</p>
            <p className="mt-1 text-sm text-slate-500">
              {customCount.toLocaleString()} custom · {systemCount.toLocaleString()} system on this page
            </p>
          </div>
          <div className="ax-inst-panel px-5 py-4">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
              <Users className="h-4 w-4" aria-hidden />
            </span>
            <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Team members</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{teamTotal.toLocaleString()}</p>
            <p className="mt-1 text-sm text-slate-500">Staff with campus access</p>
          </div>
          <div className="ax-inst-panel px-5 py-4">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
              <Pencil className="h-4 w-4" aria-hidden />
            </span>
            <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Permissions</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{catalog.length.toLocaleString()}</p>
            <p className="mt-1 text-sm text-slate-500">Available in role builder</p>
          </div>
        </div>

        <section className="ax-inst-panel overflow-hidden">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Roles</h2>
                <p className="mt-0.5 text-sm text-slate-500">
                  {rolesTotal.toLocaleString()} total · page {rolesPage}
                </p>
              </div>
              <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                <span className="sr-only">Search roles</span>
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                <input
                  value={rolesSearchRaw}
                  onChange={(e) => setRolesSearchRaw(e.target.value)}
                  placeholder="Search roles…"
                  className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                />
              </label>
            </div>
          </div>

          {selectedRoleIds.size > 0 ? (
            <div className="flex flex-wrap items-center gap-2 border-b border-brand-100 bg-brand-50/50 px-4 py-3 sm:px-5">
              <span className="text-sm font-medium text-slate-800">{selectedRoleIds.size} selected</span>
              <Button size="sm" variant="danger" onClick={() => setConfirmBulkRoles(true)}>
                <Trash2 className="mr-1.5 h-3.5 w-3.5" aria-hidden />
                Delete custom roles
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setSelectedRoleIds(new Set())}>Clear</Button>
            </div>
          ) : null}

          <div className="p-0">
            {!rolesTotal && !rolesList.isFetching ? (
              <div className="p-6">
                <EmptyState icon={<Shield className="h-8 w-8" aria-hidden />} title="No roles yet">
                  <p className="mb-4">Create a custom permission role for campus staff.</p>
                  <Button type="button" onClick={openCreateRole}>
                    <Plus className="h-4 w-4" aria-hidden /> Create custom role
                  </Button>
                </EmptyState>
              </div>
            ) : !roles.length ? (
              <div className="p-6">
                <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No roles match your search" />
              </div>
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[48rem] text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                        <th className="w-10 px-4 py-3">
                          <input
                            type="checkbox"
                            className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                            checked={allCustomSelected}
                            onChange={toggleCustomPage}
                            aria-label="Select custom roles on page"
                            disabled={!customIdsOnPage.length}
                          />
                        </th>
                        <th className="px-3 py-3">Role</th>
                        <th className="px-3 py-3">Type</th>
                        <th className="px-3 py-3">Permissions</th>
                        <th className="px-4 py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {roles.map((r) => {
                        const id = String(r.id || "");
                        const name = String(r.name || "Untitled role");
                        const custom = !r.is_system;
                        const perms = Array.isArray(r.permissions) ? r.permissions.map(String) : [];
                        const isSelected = selectedRoleIds.has(id);
                        return (
                          <tr key={id} className={cx("align-top hover:bg-slate-50/80", isSelected && "bg-brand-50/40")}>
                            <td className="px-4 py-3">
                              {custom ? (
                                <input
                                  type="checkbox"
                                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                                  checked={isSelected}
                                  onChange={() => toggleRole(id)}
                                  aria-label={`Select ${name}`}
                                />
                              ) : (
                                <span className="sr-only">System role</span>
                              )}
                            </td>
                            <td className="px-3 py-3">
                              <p className="font-medium text-slate-900">{name}</p>
                              {perms.length ? (
                                <p className="mt-1 line-clamp-1 text-xs text-slate-500">
                                  {perms.slice(0, 3).map(prettyStatus).join(" · ")}
                                  {perms.length > 3 ? ` · +${perms.length - 3}` : ""}
                                </p>
                              ) : null}
                            </td>
                            <td className="px-3 py-3">
                              <Badge tone={custom ? "brand" : "slate"}>{custom ? "Custom" : "System"}</Badge>
                            </td>
                            <td className="px-3 py-3 tabular-nums text-slate-700">{perms.length.toLocaleString()}</td>
                            <td className="px-4 py-3">
                              <div className="flex flex-wrap items-center justify-end gap-1.5">
                                <Button size="sm" variant="secondary" onClick={() => openEditRole(r)}>
                                  <Pencil className="h-3.5 w-3.5" aria-hidden />
                                  <span className="sr-only sm:not-sr-only sm:ml-1.5">Edit</span>
                                </Button>
                                {custom ? (
                                  <Button
                                    size="sm"
                                    variant="danger"
                                    loading={deleteRole.isPending && roleDeleteId === id}
                                    onClick={() => setRoleDeleteId(id)}
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                                    <span className="sr-only sm:not-sr-only sm:ml-1.5">Delete</span>
                                  </Button>
                                ) : null}
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
                  <Pagination page={rolesPage} pageSize={ROLES_PAGE_SIZE} total={rolesTotal} onPage={setRolesPage} />
                </div>
              </>
            )}
          </div>
        </section>

        <section className="ax-inst-panel overflow-hidden">
          <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">Team members</h2>
                <p className="mt-0.5 text-sm text-slate-500">
                  {teamTotal.toLocaleString()} total · page {teamPage}
                </p>
              </div>
              <div className="grid w-full gap-3 sm:grid-cols-[1fr_12rem_auto] lg:max-w-3xl">
                <TextInput label="Invite email" value={inviteEmail} onChange={setInviteEmail} />
                <Select label="Custom role" value={inviteRoleId} onChange={setInviteRoleId} options={roleOptions} />
                <div className="flex items-end">
                  <Button type="button" loading={invite.isPending} disabled={!inviteEmail.trim()} onClick={() => invite.mutate()}>
                    Invite
                  </Button>
                </div>
              </div>
            </div>
            <label className="relative mt-3 block w-full lg:max-w-md">
              <span className="sr-only">Search team</span>
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
              <input
                value={teamSearchRaw}
                onChange={(e) => setTeamSearchRaw(e.target.value)}
                placeholder="Search name or email…"
                className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
              />
            </label>
          </div>

          <div className="p-0">
            {!teamTotal && !teamList.isFetching ? (
              <div className="p-6">
                <EmptyState icon={<Users className="h-8 w-8" aria-hidden />} title="No team members listed">
                  Invite a staff email with a custom role above.
                </EmptyState>
              </div>
            ) : !team.length ? (
              <div className="p-6">
                <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No team members match your search" />
              </div>
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[52rem] text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                        <th className="px-4 py-3 sm:px-5">Member</th>
                        <th className="px-3 py-3">Legacy role</th>
                        <th className="px-3 py-3">Assigned custom role</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {team.map((m) => {
                        const id = String(m.id || "");
                        const name = String(m.name || m.email || "Member");
                        const email = String(m.email || "");
                        const legacy = String(m.role || "staff");
                        const customRoleId = m.custom_role_id ? String(m.custom_role_id) : "";
                        return (
                          <tr key={id} className="align-top hover:bg-slate-50/80">
                            <td className="px-4 py-3 sm:px-5">
                              <p className="font-medium text-slate-900">{name}</p>
                              {email ? <p className="mt-0.5 text-xs text-slate-500">{email}</p> : null}
                            </td>
                            <td className="px-3 py-3">
                              <Badge tone="slate">{prettyStatus(legacy)}</Badge>
                            </td>
                            <td className="px-3 py-3">
                              <div className="max-w-xs">
                                <Select
                                  label="Assign role"
                                  value={customRoleId}
                                  onChange={(v) =>
                                    assign.mutate({ memberId: id, custom_role_id: v || null })
                                  }
                                  options={roleOptions}
                                />
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <div className="border-t border-slate-100 px-4 py-3 sm:px-5">
                  <Pagination page={teamPage} pageSize={TEAM_PAGE_SIZE} total={teamTotal} onPage={setTeamPage} />
                </div>
              </>
            )}
          </div>
        </section>
      </div>

      <Modal
        open={roleModalOpen}
        onClose={() => {
          setRoleModalOpen(false);
          resetRoleForm();
        }}
        title={editing ? `Edit role · ${editing.name}` : "Create custom role"}
        size="lg"
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => {
                setRoleModalOpen(false);
                resetRoleForm();
              }}
            >
              Cancel
            </Button>
            <Button
              loading={saveRole.isPending}
              disabled={!roleName.trim()}
              onClick={() => saveRole.mutate()}
            >
              {editingRoleId ? "Save role" : "Create role"}
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <TextInput
            label="Role name"
            value={roleName}
            onChange={setRoleName}
            disabled={Boolean(editing?.is_system)}
          />
          <div>
            <p className="mb-2 text-sm font-medium text-slate-800">Permissions</p>
            <div className="max-h-72 space-y-2 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50/50 p-3">
              {catalog.length ? (
                catalog.map((p) => {
                  const on = selectedPerms.includes(p.key);
                  return (
                    <Toggle
                      key={p.key}
                      label={p.label}
                      checked={on}
                      onChange={(v) =>
                        setSelectedPerms((prev) => (v ? [...prev, p.key] : prev.filter((k) => k !== p.key)))
                      }
                    />
                  );
                })
              ) : (
                <p className="text-sm text-slate-500">No permissions catalog available.</p>
              )}
            </div>
          </div>
        </div>
      </Modal>

      <ConfirmDialog
        open={Boolean(roleDeleteId)}
        title="Delete role?"
        message="This permanently removes the custom role."
        confirmLabel="Delete"
        danger
        loading={deleteRole.isPending}
        onConfirm={() => roleDeleteId && deleteRole.mutate(roleDeleteId)}
        onClose={() => setRoleDeleteId(null)}
      />
      <ConfirmDialog
        open={confirmBulkRoles}
        title="Delete selected roles?"
        message="Custom roles are removed. System roles in the selection are skipped."
        confirmLabel="Delete selected"
        danger
        loading={bulkDeleteRoles.isPending}
        onConfirm={() => bulkDeleteRoles.mutate([...selectedRoleIds])}
        onClose={() => setConfirmBulkRoles(false)}
      />
    </>
  );
}
