import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Eye, Pencil, Search, Trash2, Users } from "lucide-react";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useSession } from "../../auth/session";
import { Select, TextArea, TextInput, Toggle } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { AdminTabNav, Alert, Badge, Button, ButtonLink, Card, EmptyState, PageHeader, ProgressBar, Spinner, cx } from "../../components/ui";
import { formatDate, formatDateTime, formatMoney, formatRelative, STATUS_LABELS, STATUS_TONES } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { useMediaQuery } from "../../lib/useMediaQuery";
import { errorMessage, fieldErrors } from "../../services/api";
import { admin, plans as plansApi } from "../../services/endpoints";
import { APPLICATION_STATUSES, type AdminUser, type AdminUserDetail } from "../../types";
import { FilterChip, FilterChipBrand, PAGE_SIZE, providerLabel, RUN_TONES, SubBadge, Table, Td, UserLink } from "./shared";
import {
  ApplicationsChart, CandidateHeader, CandidateInterviews, CandidateJourney, CandidateProfile, CandidateStats, RecentApplications,
} from "./UserCandidate";

const USER_STATUS_FILTERS = [
  { value: "active", label: "Active" },
  { value: "disabled", label: "Disabled" },
  { value: "admin", label: "Admins" },
  { value: "unverified", label: "Unverified" },
] as const;

/** "team" = admins and internal agents. "candidates" = everyone else. */
export type UserListKind = "team" | "candidates";

const STAFF_ROLE_LABELS: Record<string, string> = {
  internal_agent: "Internal agent",
  internal_agent_lead: "Agent lead",
  internal_ops: "Internal ops",
};

/** Which list an account belongs to. Both open the same detail page. */
export function userListPath(u: Pick<AdminUser, "is_admin" | "staff_role">): string {
  return u.is_admin || u.staff_role ? "/admin/users" : "/admin/candidates";
}

type UserListStatus = (typeof USER_STATUS_FILTERS)[number]["value"] | "";

function userStatusLabel(value: UserListStatus): string {
  if (!value) return "All";
  return USER_STATUS_FILTERS.find((f) => f.value === value)?.label ?? value;
}

function AdminUserStatusFilters({ value, onChange, kind }: { value: UserListStatus; onChange: (v: UserListStatus) => void; kind: UserListKind }) {
  return (
    <div>
      <span className="mb-2 block text-sm font-medium text-slate-700">Status</span>
      <div className="flex flex-wrap gap-2">
        <FilterChip active={value === ""} onClick={() => onChange("")}>All</FilterChip>
        {USER_STATUS_FILTERS.filter((f) => kind === "team" || f.value !== "admin").map((f) => (
          <FilterChipBrand key={f.value} active={value === f.value} onClick={() => onChange(value === f.value ? "" : f.value)}>
            {f.label}
          </FilterChipBrand>
        ))}
      </div>
    </div>
  );
}

function fullName(u: AdminUser): string {
  return [u.first_name, u.last_name].filter(Boolean).join(" ");
}

function initials(u: AdminUser): string {
  const letters = [u.first_name, u.last_name].filter(Boolean).map((p) => p.trim()[0]).join("");
  return (letters || u.email.slice(0, 2)).slice(0, 2);
}

const ROW_ICON_BUTTON =
  "inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 " +
  "focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500";

/** Avatar, name, and email link. Shared by the table row and the mobile card. */
function UserIdentity({ u }: { u: AdminUser }) {
  return (
    <div className="flex min-w-0 items-center gap-3">
      <span
        aria-hidden
        className={cx(
          "flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-xs font-semibold uppercase ring-1 ring-inset",
          u.is_active ? "bg-brand-50 text-brand-700 ring-brand-600/20" : "bg-slate-100 text-slate-400 ring-slate-300/60",
        )}
      >
        {initials(u)}
      </span>
      <div className="min-w-0">
        {fullName(u) && <p className="truncate font-medium text-slate-900">{fullName(u)}</p>}
        <div className={cx("truncate", fullName(u) ? "text-sm" : "")}>
          <UserLink id={u.id} email={u.email} />
        </div>
      </div>
    </div>
  );
}

function RoleBadges({ u }: { u: AdminUser }) {
  return (
    <div className="flex flex-wrap gap-1">
      {u.is_admin && <Badge tone="brand">Admin</Badge>}
      {u.staff_role && <Badge tone="slate">{STAFF_ROLE_LABELS[u.staff_role] ?? u.staff_role}</Badge>}
    </div>
  );
}

function LastSignIn({ at }: { at: string | null }) {
  if (!at) return <span className="text-slate-400">Never</span>;
  return (
    <>
      <p>{formatRelative(at)}</p>
      <p className="text-xs text-slate-500">{formatDateTime(at)}</p>
    </>
  );
}

function VerifiedState({ u, onVerify }: { u: AdminUser; onVerify: (u: AdminUser) => void }) {
  if (u.is_verified) return <span className="text-xs text-slate-500">Email verified</span>;
  return (
    <span className="flex items-center gap-1.5 text-xs text-amber-700">
      Unverified
      <button type="button" className="font-medium text-brand-700 hover:underline" onClick={() => onVerify(u)}>
        Mark verified
      </button>
    </span>
  );
}

function RowActions({ u, selfId, onEdit, onDelete }: {
  u: AdminUser; selfId?: string; onEdit: (u: AdminUser) => void; onDelete: (u: AdminUser) => void;
}) {
  const self = u.id === selfId;
  return (
    <div className="flex shrink-0 items-center justify-end gap-1">
      <Link to={`/admin/users/${u.id}`} aria-label="View" title="View" className={ROW_ICON_BUTTON}>
        <Eye className="h-4 w-4" aria-hidden />
      </Link>
      <button type="button" aria-label="Edit" title="Edit" className={ROW_ICON_BUTTON} onClick={() => onEdit(u)}>
        <Pencil className="h-4 w-4" aria-hidden />
      </button>
      <button
        type="button"
        aria-label="Delete"
        title={self ? "You can't delete your own account" : "Delete"}
        className={cx(ROW_ICON_BUTTON, "hover:bg-red-50 hover:text-red-700 disabled:pointer-events-none disabled:opacity-40")}
        disabled={self}
        onClick={() => onDelete(u)}
      >
        <Trash2 className="h-4 w-4" aria-hidden />
      </button>
    </div>
  );
}

function usePlanOptions(first: { value: string; label: string }) {
  const { data } = useQuery({ queryKey: ["plans"], queryFn: plansApi.list, staleTime: 5 * 60 * 1000 });
  return [first, ...(data ?? []).map((p) => ({ value: p.code, label: p.name }))];
}

type UserPending = { title: string; message: string; confirm: string; danger: boolean; run: () => void };

/** Admins and internal agents only. Candidates have their own page. */
export function AdminUsersPage() {
  return <UserListPage kind="team" />;
}

/** Candidate accounts: everyone who is neither an admin nor internal staff. */
export function AdminCandidatesPage() {
  return <UserListPage kind="candidates" />;
}

function UserListPage({ kind }: { kind: UserListKind }) {
  const team = kind === "team";
  const client = useQueryClient();
  const toast = useToast();
  const { data: me } = useSession();
  const [params] = useSearchParams();
  const [q, setQ] = useState("");
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<AdminUser | null>(null);
  const [confirm, setConfirm] = useState<UserPending | null>(null);
  const [verifyUser, setVerifyUser] = useState<AdminUser | null>(null);
  const [status, setStatus] = useState<UserListStatus>(() => {
    const initial = params.get("status") ?? "";
    return USER_STATUS_FILTERS.some((f) => f.value === initial && (team || f.value !== "admin")) ? (initial as UserListStatus) : "";
  });
  const [plan, setPlan] = useState("");
  const [page, setPage] = useState(1);
  const search = useDebounced(q.trim());
  const planOptions = usePlanOptions({ value: "", label: "All plans" });
  const query = { q: search || undefined, status: status || undefined, plan: team ? undefined : plan || undefined, kind, page, page_size: PAGE_SIZE };
  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: ["admin", "users", query], queryFn: () => admin.users(query), placeholderData: keepPreviousData,
  });
  const markVerified = useMutation({
    mutationFn: (userId: string) => admin.verifyEmail(userId),
    onSuccess: (_detail, userId) => {
      void client.invalidateQueries({ queryKey: ["admin", "users"] });
      void client.invalidateQueries({ queryKey: ["admin", "user", userId] });
      setVerifyUser(null);
      toast.success("Email marked as verified.");
    },
    onError: (e) => {
      setVerifyUser(null);
      toast.error(errorMessage(e));
    },
  });
  const deleteUser = useMutation({
    mutationFn: (userId: string) => admin.deleteUser(userId),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ["admin", "users"] });
      setConfirm(null);
      toast.success("User deleted.");
    },
    onError: (e) => { setConfirm(null); toast.error(errorMessage(e)); },
  });
  const compact = useMediaQuery("(max-width: 767px)");
  const askDelete = (u: AdminUser) => setConfirm({
    title: "Delete this user permanently?",
    danger: true,
    confirm: "Delete user",
    message: `${u.email} and their applications, runs, and billing history are removed. This cannot be undone.`,
    run: () => deleteUser.mutate(u.id),
  });
  const resetPage = () => setPage(1);
  const hasFilters = Boolean(search || status || (!team && plan));
  const planLabel = planOptions.find((o) => o.value === plan)?.label;

  return (
    <>
      <PageHeader
        title={team ? "Users" : "Candidates"}
        description={team
          ? "Admins and internal agents. Candidates are on the Candidates page."
          : "Candidate accounts, plans, and activity. Admins and internal agents are on the Users page."}
        actions={
          <>
            {team && <ButtonLink to="/admin/staff" variant="secondary">Internal staff</ButtonLink>}
            <Button onClick={() => setAdding(true)}>{team ? "Add user" : "Add candidate"}</Button>
          </>
        }
      />
      <Card>
        <div className="relative mb-6 max-w-xl">
          <TextInput label="Search" value={q} onChange={(v) => { setQ(v); resetPage(); }}
                     placeholder="Email or name" maxLength={200} className="pl-9" />
          <Search className="pointer-events-none absolute bottom-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden />
        </div>
        <div className="grid gap-6 lg:grid-cols-[1fr_minmax(0,14rem)] lg:items-end">
          <AdminUserStatusFilters kind={kind} value={status} onChange={(v) => { setStatus(v); resetPage(); }} />
          {!team && <Select label="Plan" value={plan} onChange={(v) => { setPlan(v); resetPage(); }} options={planOptions} />}
        </div>
        {hasFilters && (
          <p className="mt-3 text-xs text-slate-500">
            Filtering{search ? ` for “${search}”` : ""}{status ? ` · ${userStatusLabel(status)}` : ""}{!team && plan ? ` · ${planLabel ?? plan}` : ""}.{" "}
            <button type="button" className="font-medium text-brand-700 hover:underline"
                    onClick={() => { setQ(""); setStatus(""); setPlan(""); resetPage(); }}>Clear filters</button>
          </p>
        )}
      </Card>

      <div className="mt-6">
        {isLoading ? <Spinner /> : error || !data ? <Alert kind="error">{errorMessage(error)}</Alert> : data.total === 0 ? (
          <Card>
            <EmptyState icon={<Users className="h-10 w-10" />} title={team ? "No admins or agents found" : "No candidates found"}>
              {hasFilters
                ? "Try different search terms or clear filters."
                : team ? "Admins and internal agents appear here." : "Candidates appear here when someone creates an account."}
            </EmptyState>
          </Card>
        ) : (
          <Card className={cx(isFetching && "opacity-70 transition-opacity")}>
            <p className="mb-4 text-sm text-slate-600">
              Showing <span className="font-medium text-slate-900">{data.items.length}</span> of{" "}
              <span className="font-medium text-slate-900">{data.total.toLocaleString()}</span> {team ? "admins and agents" : "candidates"}
            </p>
            {compact ? (
              <ul className={cx("space-y-3", isFetching && "opacity-70 transition-opacity")}>
                {data.items.map((u) => (
                  <li key={u.id} className="rounded-xl bg-white p-4 ring-1 ring-slate-200">
                    <div className="flex items-start justify-between gap-3">
                      <UserIdentity u={u} />
                      <RowActions u={u} selfId={me?.id} onEdit={setEditing} onDelete={askDelete} />
                    </div>
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <Badge tone={u.is_active ? "green" : "red"}>{u.is_active ? "Active" : "Disabled"}</Badge>
                      {team ? <RoleBadges u={u} /> : <Badge tone="slate">{u.plan_name}</Badge>}
                    </div>
                    <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
                      <div>
                        <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Joined</dt>
                        <dd className="mt-0.5 text-slate-700">{formatDate(u.created_at)}</dd>
                      </div>
                      <div>
                        <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Last sign-in</dt>
                        <dd className="mt-0.5 text-slate-700"><LastSignIn at={u.last_login_at} /></dd>
                      </div>
                      {!team && (
                        <div>
                          <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Applications</dt>
                          <dd className="mt-0.5 tabular-nums text-slate-700">{u.applications_this_month.toLocaleString()} this month</dd>
                        </div>
                      )}
                      <div>
                        <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">Email</dt>
                        <dd className="mt-0.5"><VerifiedState u={u} onVerify={setVerifyUser} /></dd>
                      </div>
                    </dl>
                  </li>
                ))}
              </ul>
            ) : (
            <Table head={team
              ? ["User", "Role", "Joined", "Last sign-in", "Status", { label: "Actions", align: "right" }]
              : ["User", "Plan", { label: "Applications", align: "right" }, "Joined", "Last sign-in", "Status", { label: "Actions", align: "right" }]} dim={isFetching}>
              {data.items.map((u) => (
                <tr key={u.id} className="transition-colors hover:bg-slate-50/80 [&>td]:align-middle">
                  <Td><UserIdentity u={u} /></Td>
                  {team ? (
                    <Td><RoleBadges u={u} /></Td>
                  ) : (
                    <>
                      <Td>
                        <p className="font-medium text-slate-900">{u.plan_name}</p>
                        <p className="text-xs text-slate-500">{u.plan}</p>
                      </Td>
                      <Td className="text-right tabular-nums text-slate-700">{u.applications_this_month.toLocaleString()}</Td>
                    </>
                  )}
                  <Td className="whitespace-nowrap text-slate-600">{formatDate(u.created_at)}</Td>
                  <Td className="whitespace-nowrap text-slate-600"><LastSignIn at={u.last_login_at} /></Td>
                  <Td>
                    <div className="flex flex-col items-start gap-1">
                      <Badge tone={u.is_active ? "green" : "red"}>{u.is_active ? "Active" : "Disabled"}</Badge>
                      <VerifiedState u={u} onVerify={setVerifyUser} />
                    </div>
                  </Td>
                  <Td className="whitespace-nowrap">
                    <RowActions u={u} selfId={me?.id} onEdit={setEditing} onDelete={askDelete} />
                  </Td>
                </tr>
              ))}
            </Table>
            )}
            <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
          </Card>
        )}
      </div>

      {adding && <AddUserDialog defaultAdmin={team} onClose={() => setAdding(false)} />}
      {editing && <EditUserDialog user={editing} selfId={me?.id} onClose={() => setEditing(null)} />}
      {verifyUser && (
        <ConfirmDialog
          open
          title="Mark this email as verified?"
          message={`Only do this if you're sure ${verifyUser.email} belongs to this person. They can sign in straight away.`}
          confirmLabel="Mark verified"
          danger={false}
          loading={markVerified.isPending}
          onConfirm={() => markVerified.mutate(verifyUser.id)}
          onClose={() => setVerifyUser(null)}
        />
      )}
      {confirm && (
        <ConfirmDialog open title={confirm.title} message={confirm.message} confirmLabel={confirm.confirm}
                       danger={confirm.danger} loading={deleteUser.isPending} onConfirm={confirm.run}
                       onClose={() => setConfirm(null)} />
      )}
    </>
  );
}

function AddUserDialog({ defaultAdmin = false, onClose }: { defaultAdmin?: boolean; onClose: () => void }) {
  const client = useQueryClient();
  const toast = useToast();
  const [form, setForm] = useState({
    email: "", password: "", first_name: "", last_name: "", is_admin: defaultAdmin, is_verified: true,
  });
  const set = (key: keyof typeof form) => (value: string | boolean) => setForm((f) => ({ ...f, [key]: value }));
  const save = useMutation({
    mutationFn: () => admin.createUser({
      email: form.email.trim(),
      password: form.password,
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      is_admin: form.is_admin,
      is_verified: form.is_verified,
    }),
    onSuccess: () => {
      toast.success("User created.");
      void client.invalidateQueries({ queryKey: ["admin", "users"] });
      onClose();
    },
  });
  const errors = fieldErrors(save.error);
  const invalid = !form.email.trim() || form.password.length < 10;

  return (
    <Modal open onClose={onClose} title={defaultAdmin ? "Add user" : "Add candidate"} footer={
      <>
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button disabled={invalid} loading={save.isPending} onClick={() => save.mutate()}>Create user</Button>
      </>
    }>
      <div className="space-y-4">
        {save.error && !Object.keys(errors).length && <Alert kind="error">{errorMessage(save.error)}</Alert>}
        <TextInput label="Email" type="email" required value={form.email} onChange={set("email")} error={errors.email} />
        <TextInput label="Password" type="password" required value={form.password} onChange={set("password")}
                   error={errors.password} hint="At least 10 characters. Share this with the user." />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextInput label="First name" value={form.first_name} onChange={set("first_name")} maxLength={100} error={errors.first_name} />
          <TextInput label="Last name" value={form.last_name} onChange={set("last_name")} maxLength={100} error={errors.last_name} />
        </div>
        <Toggle label="Admin access" checked={form.is_admin} onChange={set("is_admin")}
                hint="Can open this admin area and manage all accounts." />
        <Toggle label="Email verified" checked={form.is_verified} onChange={set("is_verified")}
                hint="When on, they can sign in immediately (if the account is active)." />
      </div>
    </Modal>
  );
}

function EditUserDialog({ user, selfId, onClose }: { user: AdminUser; selfId?: string; onClose: () => void }) {
  const client = useQueryClient();
  const toast = useToast();
  const self = user.id === selfId;
  const [form, setForm] = useState({
    email: user.email,
    first_name: user.first_name,
    last_name: user.last_name,
    is_active: user.is_active,
    is_admin: user.is_admin,
    is_verified: user.is_verified,
    password: "",
  });
  const set = (key: keyof typeof form) => (value: string | boolean) => setForm((f) => ({ ...f, [key]: value }));
  const save = useMutation({
    mutationFn: async () => {
      await admin.updateUser(user.id, {
        email: form.email.trim(),
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        is_active: form.is_active,
        is_admin: form.is_admin,
        is_verified: form.is_verified,
      });
      if (form.password.length >= 10) {
        await admin.userPassword(user.id, form.password);
      }
    },
    onSuccess: () => {
      toast.success(form.password.length >= 10 ? "User updated and password reset." : "User updated.");
      void client.invalidateQueries({ queryKey: ["admin", "users"] });
      void client.invalidateQueries({ queryKey: ["admin", "user", user.id] });
      onClose();
    },
  });
  const errors = fieldErrors(save.error);
  const invalid = !form.email.trim() || (form.password.length > 0 && form.password.length < 10);

  return (
    <Modal open onClose={onClose} title="Edit user" wide footer={
      <>
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button disabled={invalid} loading={save.isPending} onClick={() => save.mutate()}>Save changes</Button>
      </>
    }>
      <div className="space-y-6">
        {save.error && !Object.keys(errors).length && <Alert kind="error">{errorMessage(save.error)}</Alert>}
        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-slate-900">Profile</h3>
          <TextInput label="Email" type="email" required value={form.email} onChange={set("email")} error={errors.email} />
          <div className="grid gap-4 sm:grid-cols-2">
            <TextInput label="First name" value={form.first_name} onChange={set("first_name")} maxLength={100} error={errors.first_name} />
            <TextInput label="Last name" value={form.last_name} onChange={set("last_name")} maxLength={100} error={errors.last_name} />
          </div>
        </section>
        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-slate-900">Access</h3>
          <Toggle label="Can sign in" checked={form.is_active} onChange={self ? () => toast.error("Ask another admin to change your own account.") : set("is_active")}
                  hint={self ? "You can't disable your own account here." : undefined} />
          <Toggle label="Admin" checked={form.is_admin} onChange={self ? () => toast.error("Ask another admin to change your own account.") : set("is_admin")} />
          <Toggle label="Email verified" checked={form.is_verified} onChange={set("is_verified")} />
        </section>
        <section className="space-y-4">
          <h3 className="text-sm font-semibold text-slate-900">Password</h3>
          <TextInput label="New password" type="password" value={form.password} onChange={set("password")}
                     error={form.password.length > 0 && form.password.length < 10 ? "Use at least 10 characters." : errors.password}
                     hint="Leave blank to keep the current password. Setting a new one signs the user out everywhere." />
        </section>
      </div>
    </Modal>
  );
}

// ------------------------------------------------------------------------------------------ detail
type Pending = { title: string; message: string; confirm: string; danger: boolean; run: () => void };
const USER_TABS = ["dashboard", "profile", "applications", "interviews", "billing"] as const;
type UserTab = (typeof USER_TABS)[number];

export function AdminUserPage() {
  const { id = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const requested = params.get("tab") as UserTab | null;
  const tab: UserTab = requested && USER_TABS.includes(requested) ? requested : "dashboard";
  const setTab = (next: UserTab) => setParams(next === "dashboard" ? {} : { tab: next }, { replace: true });
  const { data: me } = useSession();
  const client = useQueryClient();
  const toast = useToast();
  const [confirm, setConfirm] = useState<Pending | null>(null);
  const [granting, setGranting] = useState(false);
  const key = ["admin", "user", id];
  const { data, isLoading, error } = useQuery({ queryKey: key, queryFn: () => admin.user(id) });

  const onDone = (message: string) => (detail: AdminUserDetail) => {
    client.setQueryData(key, detail);
    void client.invalidateQueries({ queryKey: ["admin", "users"] });
    setConfirm(null);
    setGranting(false);
    toast.success(message);
  };
  const onError = (e: unknown) => { setConfirm(null); toast.error(errorMessage(e)); };
  const update = useMutation({
    mutationFn: (body: { is_active?: boolean; is_admin?: boolean }) => admin.updateUser(id, body),
    onSuccess: onDone("Saved."), onError,
  });
  const revoke = useMutation({ mutationFn: () => admin.revokePlan(id), onSuccess: onDone("Complimentary plan ended."), onError });
  const verify = useMutation({ mutationFn: () => admin.verifyEmail(id), onSuccess: onDone("Email marked as verified."), onError });
  const resend = useMutation({
    mutationFn: () => admin.resendVerification(id), onSuccess: onDone("Verification email sent. Earlier links no longer work."), onError,
  });

  if (isLoading) return <Spinner />;
  if (error || !data) return <Alert kind="error">{errorMessage(error)}</Alert>;
  const { user: u, usage, subscription: sub } = data;
  const self = me?.id === u.id;
  const complimentary = sub?.provider === "admin";

  const refuseSelf = () => toast.error("Ask another admin to change your own account.");
  const askActive = (value: boolean) => setConfirm(value
    ? { title: "Enable this account?", message: `${u.email} will be able to sign in again.`, confirm: "Enable", danger: false,
        run: () => update.mutate({ is_active: true }) }
    : { title: "Disable this account?", danger: true, confirm: "Disable account",
        message: `${u.email} is signed out everywhere, their desktop agents are disconnected, and any run in progress stops after its current job. They can't sign in until you enable the account again.`,
        run: () => update.mutate({ is_active: false }) });
  const askAdmin = (value: boolean) => setConfirm({
    title: value ? "Make this user an admin?" : "Remove admin access?", danger: value, confirm: value ? "Make admin" : "Remove access",
    message: value ? `${u.email} will see every user's account, runs, and billing, and can change plans and disable accounts.`
      : `${u.email} will no longer be able to open the admin area.`,
    run: () => update.mutate({ is_admin: value }),
  });

  const candidate = data.candidate;
  const tabs: { id: UserTab; label: string }[] = [
    { id: "dashboard", label: "Dashboard" },
    ...(candidate ? [
      { id: "profile" as const, label: "Profile" },
      { id: "applications" as const, label: "Applications" },
      { id: "interviews" as const, label: `Interviews (${candidate.stats.live_interviews_total + candidate.stats.mock_interviews_total})` },
    ] : []),
    { id: "billing", label: "Billing" },
  ];

  return (
    <>
      <Link to={userListPath(u)} className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700">
        <ArrowLeft className="h-4 w-4" aria-hidden /> {userListPath(u) === "/admin/users" ? "All users" : "All candidates"}
      </Link>
      <PageHeader title={u.email} description={[fullName(u), `Joined ${formatDate(u.created_at)}`,
        u.last_login_at ? `last signed in ${formatRelative(u.last_login_at)}` : "never signed in"].filter(Boolean).join(" \u00b7 ")} />
      <CandidateHeader user={u} candidate={candidate} />
      {candidate?.journey && <CandidateJourney journey={candidate.journey} />}
      <AdminTabNav tabs={tabs} value={tab} onChange={setTab} ariaLabel="Candidate sections" />

      {tab === "profile" && candidate && <CandidateProfile candidate={candidate} />}
      {tab === "applications" && candidate && (
        <div className="space-y-6">
          <div className="flex flex-wrap gap-1.5">
            {APPLICATION_STATUSES.filter((s) => data.applications_by_status[s] > 0).map((s) => (
              <Badge key={s} tone={STATUS_TONES[s]}>{STATUS_LABELS[s]}: {data.applications_by_status[s]}</Badge>
            ))}
          </div>
          <ApplicationsChart days={candidate.applications_daily} />
          <RecentApplications items={candidate.recent_applications} />
        </div>
      )}
      {tab === "interviews" && candidate && <CandidateInterviews userId={u.id} candidate={candidate} />}

      {tab === "dashboard" && <>
      {candidate && <CandidateStats candidate={candidate} />}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Account">
          <div className="space-y-4">
            <Toggle label="Can sign in" checked={u.is_active} onChange={self ? refuseSelf : askActive}
                    hint={self ? "You can't disable your own account." : u.is_verified ? "Email verified." : "Email not verified yet."} />
            <Toggle label="Admin" checked={u.is_admin} onChange={self ? refuseSelf : askAdmin}
                    hint={self ? "You can't remove your own admin access." : "Opens this admin area."} />
          </div>
          {!u.is_verified && (
            <div className="mt-4 border-t border-slate-100 pt-4">
              <p className="text-sm text-slate-600">This email address isn't verified, so they can't sign in yet.</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button size="sm" variant="secondary" loading={resend.isPending} disabled={!u.is_active}
                        onClick={() => resend.mutate()}>Resend verification email</Button>
                <Button size="sm" variant="ghost" onClick={() => setConfirm({
                  title: "Mark this email as verified?", danger: false, confirm: "Mark verified",
                  message: `Only do this if you're sure ${u.email} belongs to this person. They can sign in straight away.`,
                  run: () => verify.mutate(),
                })}>Mark verified</Button>
              </div>
            </div>
          )}
        </Card>

        <Card title="Plan">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xl font-semibold">{usage.plan_name}</p>
            {sub && (complimentary ? <Badge tone="brand">Complimentary</Badge> : <SubBadge sub={sub} />)}
          </div>
          <p className="mt-1 text-sm text-slate-600">
            {!sub ? "Free plan." : complimentary ? `Given until ${formatDate(sub.current_period_end)}.`
              : sub.cancel_at_period_end ? `Paid; ends ${formatDate(sub.current_period_end)}.`
              : `Paid through ${providerLabel(sub.provider)}; renews ${formatDate(sub.current_period_end)}.`}
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {(!sub || complimentary) && (
              <Button size="sm" variant="secondary" onClick={() => setGranting(true)}>
                {complimentary ? "Change complimentary plan" : "Give a plan"}
              </Button>
            )}
            {complimentary && (
              <Button size="sm" variant="ghost" onClick={() => setConfirm({
                title: "End the complimentary plan?", danger: true, confirm: "End plan",
                message: `${u.email} moves to the Free plan now.`, run: () => revoke.mutate(),
              })}>End it now</Button>
            )}
          </div>
          {sub && !complimentary && <p className="mt-3 text-xs text-slate-500">They pay for this plan, so it can only be changed or cancelled by them.</p>}
        </Card>

        <Card title={`Usage (${usage.period})`}>
          <div className="space-y-4">
            <ProgressBar label="Applications" usageKind="applications" value={usage.applications.used} max={usage.applications.limit} />
            <ProgressBar label="New resumes this month" usageKind="resumes" value={usage.resumes.used} max={usage.resumes.limit} />
            <div className="flex flex-wrap gap-1">
              {APPLICATION_STATUSES.filter((s) => data.applications_by_status[s] > 0).map((s) => (
                <Badge key={s} tone={STATUS_TONES[s]}>{STATUS_LABELS[s]}: {data.applications_by_status[s]}</Badge>
              ))}
            </div>
          </div>
        </Card>
      </div>

      {candidate && (
        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          <ApplicationsChart days={candidate.applications_daily} />
          <RecentApplications items={candidate.recent_applications} limit={6} />
        </div>
      )}
      </>}

      {(tab === "dashboard" || tab === "billing") && (
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        {tab === "dashboard" && <Card title="Recent runs">
          {data.runs.length === 0 ? <p className="text-sm text-slate-500">No runs yet.</p> : (
            <ul className="divide-y divide-slate-100 text-sm">
              {data.runs.map((r) => (
                <li key={r.id} className="flex items-center justify-between gap-3 py-2">
                  <span className="text-slate-600">{formatDateTime(r.created_at)}{r.dry_run && " (dry run)"}</span>
                  <span className="text-slate-500">{r.successful_count} applied &middot; {r.failed_count} failed</span>
                  <Badge tone={RUN_TONES[r.status]}>{r.status}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>}
        {tab === "dashboard" && <Card title="Computers">
          {data.devices.length === 0 ? <p className="text-sm text-slate-500">No desktop agent connected.</p> : (
            <ul className="divide-y divide-slate-100 text-sm">
              {data.devices.map((d) => (
                <li key={d.id} className="flex items-center justify-between gap-3 py-2">
                  <span className="font-medium text-slate-800">{d.name || "Unnamed computer"}</span>
                  <span className="text-slate-500">{d.platform} &middot; v{d.agent_version || "?"}</span>
                  <Badge tone={d.online ? "green" : "slate"}>{d.online ? "Online" : "Offline"}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>}
        {tab === "billing" && <Card title="Subscription history">
          {data.subscriptions.length === 0 ? <p className="text-sm text-slate-500">Never subscribed.</p> : (
            <ul className="divide-y divide-slate-100 text-sm">
              {data.subscriptions.map((s) => (
                <li key={s.id} className="flex items-center justify-between gap-3 py-2">
                  <span className="font-medium text-slate-800">{s.plan.name}</span>
                  <span className="text-slate-500">{providerLabel(s.provider)} &middot; {formatDate(s.created_at)} to {formatDate(s.current_period_end)}</span>
                  <SubBadge sub={s} />
                </li>
              ))}
            </ul>
          )}
        </Card>}
        {tab === "billing" && <Card title="Payments">
          {data.payments.length === 0 ? <p className="text-sm text-slate-500">No payments.</p> : (
            <ul className="divide-y divide-slate-100 text-sm">
              {data.payments.map((p) => (
                <li key={p.id} className="flex items-center justify-between gap-3 py-2">
                  <span className="text-slate-600">{formatDate(p.paid_at)}</span>
                  <span className="font-medium">{formatMoney(p.amount_cents, p.currency)}</span>
                  <Badge tone={p.status === "captured" ? "green" : p.status === "failed" ? "red" : "slate"}>{p.status}</Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>}
      </div>
      )}

      {confirm && (
        <ConfirmDialog open title={confirm.title} message={confirm.message} confirmLabel={confirm.confirm} danger={confirm.danger}
                       loading={update.isPending || revoke.isPending || verify.isPending} onConfirm={confirm.run} onClose={() => setConfirm(null)} />
      )}
      <GrantDialog open={granting} userId={u.id} email={u.email} onClose={() => setGranting(false)}
                   onGranted={onDone("Complimentary plan given.")} />
    </>
  );
}

function GrantDialog({ open, userId, email, onClose, onGranted }: {
  open: boolean; userId: string; email: string; onClose: () => void; onGranted: (detail: AdminUserDetail) => void;
}) {
  const toast = useToast();
  const options = usePlanOptions({ value: "", label: "Choose a plan" }).filter((o) => o.value !== "free");
  const [plan, setPlan] = useState("");
  const [months, setMonths] = useState("1");
  const [note, setNote] = useState("");
  const grant = useMutation({
    mutationFn: () => admin.grantPlan(userId, { plan, months: Number(months), note: note.trim() }),
    onSuccess: (detail) => { setPlan(""); setMonths("1"); setNote(""); onGranted(detail); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const monthOptions = Array.from({ length: 24 }, (_, i) => ({ value: String(i + 1), label: `${i + 1} month${i ? "s" : ""}` }));

  return (
    <Modal open={open} onClose={onClose} title="Give a complimentary plan" footer={
      <>
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button disabled={!plan} loading={grant.isPending} onClick={() => grant.mutate()}>Give plan</Button>
      </>
    }>
      <div className="space-y-4">
        <p>{email} gets the plan's limits right away, with no payment. It ends by itself; nothing renews. A plan you gave earlier is replaced.</p>
        <Select label="Plan" value={plan} onChange={setPlan} options={options} />
        <Select label="For" value={months} onChange={setMonths} options={monthOptions} />
        <TextArea label="Note (only admins see this)" value={note} onChange={setNote} maxLength={500} rows={2}
                  placeholder="Why, for the audit log" />
      </div>
    </Modal>
  );
}
