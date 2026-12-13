import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck, MailOpen, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useSession, useSetSession } from "../../auth/session";
import { notificationLink } from "../../lib/notificationLink";
import { formatNotificationType } from "../../lib/notificationLabel";
import { ConfirmDialog } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { useToast } from "../../components/Toast";
import { Alert, Badge, Button, ButtonLink, Card, cx, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { ApplicationPreferencesForm } from "../../features/ApplicationPreferencesForm";
import { AutomationSettingsForm } from "../../features/AutomationSettingsForm";
import { CustomApplicationQuestions } from "../../features/CustomApplicationQuestions";
import { MasterProfileDashboard } from "../../features/MasterProfileDashboard";
import { SearchPreferencesForm } from "../../features/SearchPreferencesForm";
import { TwoFactorSettings } from "../../features/TwoFactorSettings";
import { ResumesDashboard } from "../../features/ResumesDashboard";
import { formatDate, formatDateTime, formatRelative } from "../../lib/format";
import { useDebounced } from "../../lib/useDebounced";
import { errorMessage } from "../../services/api";
import { auth, meApi, notifications, referrals } from "../../services/endpoints";
import { FilterChips } from "../institute/campusUi";

export function ResumesPage() {
  return <ResumesDashboard />;
}

/** Legacy route — redirects in App.tsx; keep export for tests if imported. */
export function PreferencesRedirectPage() {
  return null;
}

export function CustomQuestionsPage() {
  return (
    <>
      <PageHeader
        title="Custom Application Questions"
        description="Employer-specific screening answers. Years of experience, salary, and notice stay on Master Profile."
      />
      <CustomApplicationQuestions />
    </>
  );
}

export function ProfilePage() {
  return (
    <>
      <PageHeader
        title="Master Profile"
        description="Manage your personal information, professional experience, career preferences, and reusable application answers in one place."
      />
      <MasterProfileDashboard />
    </>
  );
}

export function AutomationSettingsPage() {
  return (
    <>
      <PageHeader
        title="Automation Settings"
        description="Control how the job application automation interacts with websites, fills answers, and submits applications."
      />
      <AutomationSettingsForm />
      <div className="mt-8">
        <h2 className="text-lg font-semibold text-slate-900">Application AI</h2>
        <p className="mb-4 mt-1 text-sm text-slate-500">
          Turn this on after onboarding so auto-apply can fill questions that are not already in Master Profile or Custom Questions.
        </p>
        <ApplicationPreferencesForm variant="ai" submitLabel="Save application AI" />
      </div>
    </>
  );
}

export function JobSearchPreferencesPage() {
  return (
    <>
      <PageHeader title="Job search" description="Keywords, locations, and LinkedIn filters used when a run starts." />
      <Card>
        <SearchPreferencesForm />
      </Card>
    </>
  );
}

function CandidateReferralCard() {
  const toast = useToast();
  const { data, isLoading, error } = useQuery({ queryKey: ["candidate-referral"], queryFn: referrals.me });
  if (isLoading) return <Spinner />;
  if (error || !data) return null;
  const origin = typeof window !== "undefined" ? window.location.origin : "";
  const url = `${origin}${data.referral_path}`;
  return (
    <Card title="Invite a candidate">
      <p className="mb-3 text-sm text-slate-600">
        Share your personal link. When someone registers with it, they are attributed to you (this is separate from partner campus commissions).
      </p>
      <p className="break-all rounded-lg bg-slate-50 px-3 py-2 font-mono text-sm text-slate-800">{url}</p>
      <p className="mt-2 text-xs text-slate-500">{data.attributed} attributed · {data.converted} converted after first payment</p>
      <Button
        className="mt-3"
        variant="secondary"
        size="sm"
        onClick={() => {
          void navigator.clipboard.writeText(url).then(() => toast.success("Referral link copied"));
        }}
      >
        Copy link
      </Button>
    </Card>
  );
}

function NotificationEmailPrefs() {
  const qc = useQueryClient();
  const { data, isLoading, error } = useQuery({ queryKey: ["notifications", "preferences"], queryFn: notifications.preferences });
  const [local, setLocal] = useState<Record<string, boolean>>({});
  useEffect(() => {
    if (data) setLocal(Object.fromEntries(Object.entries(data.types).map(([k, v]) => [k, v.email])));
  }, [data]);
  const save = useMutation({
    mutationFn: () => notifications.updatePreferences({
      types: Object.fromEntries(Object.entries(local).map(([k, email]) => [k, { email }])),
    }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications", "preferences"] }),
  });
  if (isLoading) return <Spinner />;
  if (error || !data) return <Alert kind="error">{errorMessage(error)}</Alert>;
  return (
    <Card title="Email notifications">
      <p className="mb-4 text-sm text-slate-600">In-app notifications always appear in the bell. Choose which events may also email you (when the platform has email enabled).</p>
      <ul className="divide-y divide-slate-100">
        {Object.entries(data.types).map(([key, row]) => (
          <li key={key} className="flex items-start gap-3 py-3">
            <input type="checkbox" className="mt-1" checked={local[key] ?? row.email} aria-label={`Email for ${row.label}`}
                   onChange={(e) => setLocal((n) => ({ ...n, [key]: e.target.checked }))} />
            <span>
              <span className="block font-medium text-slate-900">{row.label}</span>
              <span className="block text-sm text-slate-500">{row.description}</span>
            </span>
          </li>
        ))}
      </ul>
      <div className="mt-4">
        <Button loading={save.isPending} onClick={() => save.mutate()}>Save preferences</Button>
        {save.isSuccess && <span className="ml-3 text-sm text-green-700">Saved.</span>}
        {save.error && <Alert kind="error">{errorMessage(save.error)}</Alert>}
      </div>
    </Card>
  );
}

export function SettingsPage() {
  const { data: user } = useSession();
  const setSession = useSetSession();
  const navigate = useNavigate();
  const toast = useToast();
  const [confirmAll, setConfirmAll] = useState(false);
  const reset = useMutation({
    mutationFn: () => auth.forgotPassword(user!.email),
    onSuccess: () => toast.success("Check your email for a link to set a new password."),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const logoutAll = useMutation({
    mutationFn: auth.logoutAll,
    onSuccess: () => { setSession(null); navigate("/login", { replace: true }); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const away = useMutation({
    mutationFn: (next: boolean) => meApi.setAvailability(next),
    onSuccess: async (data) => {
      toast.success(data.away ? "Away mode on — automatic runs are paused." : "You're available — runs can resume.");
      const me = await auth.me();
      setSession(me);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  if (!user) return <Spinner />;
  return (
    <>
      <PageHeader title="Settings" description="Your account and security." />
      <div className="space-y-6">
        <Card title="Account">
          <dl className="grid gap-4 text-sm sm:grid-cols-2">
            <div><dt className="text-slate-500">Email</dt><dd className="font-medium">{user.email}</dd></div>
            <div><dt className="text-slate-500">Member since</dt><dd>{formatDate(user.created_at)}</dd></div>
            <div><dt className="text-slate-500">Last login</dt><dd>{formatDateTime(user.last_login_at)}</dd></div>
          </dl>
          <p className="mt-4 text-sm text-slate-500">To change your name or phone number, edit your <Link to="/app/profile" className="font-medium text-brand-600 hover:underline">profile</Link>.</p>
        </Card>
        <Card title="Away mode">
          <p className="mb-4 text-sm text-slate-600">
            When you are away, all automatic job runs pause. Chat still works. Turn Available back on to resume automatically.
          </p>
          <Button
            variant={user.away_mode ? "secondary" : "primary"}
            loading={away.isPending}
            onClick={() => away.mutate(!user.away_mode)}
          >
            {user.away_mode ? "I'm available again" : "Set Away"}
          </Button>
        </Card>
        <CandidateReferralCard />
        <Card title="Password">
          <p className="mb-4 text-sm text-slate-600">We'll email you a secure link to choose a new password.</p>
          <Button variant="secondary" onClick={() => reset.mutate()} loading={reset.isPending}>Email me a reset link</Button>
        </Card>
        <Card title="Two-factor authentication">
          <TwoFactorSettings />
        </Card>
        <Card title="Sessions">
          <p className="mb-4 text-sm text-slate-600">Signed in somewhere you don't recognise? Sign out everywhere, including this browser.</p>
          <Button variant="danger" onClick={() => setConfirmAll(true)}>Log out of all devices</Button>
        </Card>
        <NotificationEmailPrefs />
      </div>
      <ConfirmDialog open={confirmAll} onClose={() => setConfirmAll(false)} title="Log out everywhere?" danger
                     confirmLabel="Log out everywhere" loading={logoutAll.isPending} onConfirm={() => logoutAll.mutate()}
                     message="Every session, including this one, will end. You'll need to log in again." />
    </>
  );
}

const NOTIF_FILTERS = [
  { value: "all", label: "All" },
  { value: "unread", label: "Unread" },
] as const;

export function NotificationsPage() {
  const [page, setPage] = useState(1);
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const [qRaw, setQRaw] = useState("");
  const search = useDebounced(qRaw.trim().toLowerCase(), 250);
  const client = useQueryClient();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const instituteNotifications = pathname.startsWith("/institute");
  const { data: prefs } = useQuery({
    queryKey: ["notifications", "preferences"],
    queryFn: notifications.preferences,
    staleTime: 5 * 60_000,
  });
  const { data, isLoading, error, isFetching } = useQuery({
    queryKey: ["notifications", "page", filter, page],
    queryFn: () => notifications.list({ page, page_size: 20, unread_only: filter === "unread" }),
  });
  const invalidate = () => client.invalidateQueries({ queryKey: ["notifications"] });
  const readAll = useMutation({ mutationFn: notifications.readAll, onSuccess: invalidate });
  const readOne = useMutation({ mutationFn: notifications.read, onSuccess: invalidate });

  useEffect(() => {
    setPage(1);
  }, [filter]);

  const typeLabel = (type: string) => prefs?.types[type]?.label ?? formatNotificationType(type);

  const items = data?.items ?? [];
  const filtered = useMemo(() => {
    if (!search) return items;
    return items.filter((n) => {
      const hay = `${n.title} ${n.body} ${n.type} ${typeLabel(n.type)}`.toLowerCase();
      return hay.includes(search);
    });
  }, [items, search, prefs]);

  const unreadCount = data?.unread_count ?? 0;
  const total = data?.total ?? 0;
  const pageUnread = items.filter((n) => !n.read_at).length;

  async function openNotification(n: (typeof items)[number]) {
    if (!n.read_at) {
      try {
        await readOne.mutateAsync(n.id);
      } catch {
        /* still open the link */
      }
    }
    if (n.link) navigate(notificationLink(n.link, { type: n.type }));
  }

  return (
    <>
      <PageHeader
        title="Notifications"
        description={
          instituteNotifications
            ? "Campus messages, invites, and activity for your institute."
            : "Run updates and account alerts in one place."
        }
        actions={
          unreadCount > 0 ? (
            <Button variant="secondary" onClick={() => readAll.mutate()} loading={readAll.isPending}>
              <CheckCheck className="h-4 w-4" aria-hidden />
              Mark all as read
            </Button>
          ) : null
        }
      />

      {isLoading && !data ? (
        <Spinner />
      ) : error || !data ? (
        <Alert kind="error">{errorMessage(error)}</Alert>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <Bell className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">All notifications</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{total.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Matching filters</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <MailOpen className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Unread</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{unreadCount.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Needs attention</p>
            </div>
            <div className="ax-inst-panel px-5 py-4">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-slate-50 text-brand-700 ring-1 ring-slate-200/80">
                <CheckCheck className="h-4 w-4" aria-hidden />
              </span>
              <p className="mt-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">Unread on page</p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-900 tabular-nums">{pageUnread.toLocaleString()}</p>
              <p className="mt-1 text-sm text-slate-500">Current page</p>
            </div>
          </div>

          <section className="ax-inst-panel overflow-hidden">
            <div className="border-b border-slate-100 bg-gradient-to-r from-slate-50/90 via-white to-white px-4 py-4 sm:px-5">
              <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">Notification list</h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {total.toLocaleString()} total · page {page}
                    {isFetching ? " · updating…" : ""}
                  </p>
                </div>
                <label className="relative block w-full lg:max-w-md lg:min-w-[20rem]">
                  <span className="sr-only">Search notifications</span>
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                  <input
                    value={qRaw}
                    onChange={(e) => setQRaw(e.target.value)}
                    placeholder="Search title, type, or message…"
                    className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
                  />
                </label>
              </div>
              <div className="mt-3">
                <FilterChips
                  options={[...NOTIF_FILTERS]}
                  value={filter}
                  onChange={(v) => setFilter(v === "unread" ? "unread" : "all")}
                />
              </div>
            </div>

            <div className="p-0">
              {!total ? (
                <div className="p-6">
                  <EmptyState
                    icon={<Bell className="h-8 w-8" aria-hidden />}
                    title={filter === "unread" ? "No unread notifications" : "No notifications"}
                  >
                    {filter === "unread"
                      ? "You're all caught up."
                      : instituteNotifications
                        ? "Student enrollments, fee reminders, and campus activity will show up here."
                        : "We'll let you know when a run finishes or something needs your attention."}
                  </EmptyState>
                </div>
              ) : !filtered.length ? (
                <div className="p-6">
                  <EmptyState icon={<Search className="h-8 w-8" aria-hidden />} title="No notifications match your search" />
                </div>
              ) : (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[56rem] text-left text-sm">
                      <thead>
                        <tr className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          <th className="px-4 py-3 sm:px-5">Status</th>
                          <th className="px-3 py-3">Type</th>
                          <th className="px-3 py-3">Message</th>
                          <th className="px-3 py-3">Received</th>
                          <th className="px-4 py-3 text-right sm:px-5">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {filtered.map((n) => {
                          const unread = !n.read_at;
                          return (
                            <tr
                              key={n.id}
                              className={cx("align-top hover:bg-slate-50/80", unread && "bg-brand-50/30")}
                            >
                              <td className="px-4 py-3 sm:px-5">
                                <Badge tone={unread ? "brand" : "slate"}>{unread ? "Unread" : "Read"}</Badge>
                              </td>
                              <td className="px-3 py-3">
                                <p className="font-medium text-slate-800">{typeLabel(n.type)}</p>
                              </td>
                              <td className="px-3 py-3">
                                <button
                                  type="button"
                                  className="max-w-xl text-left"
                                  onClick={() => void openNotification(n)}
                                >
                                  <span className="block font-medium text-slate-900 hover:text-brand-700">{n.title}</span>
                                  {n.body ? (
                                    <span className="mt-0.5 block text-sm text-slate-600 line-clamp-2">{n.body}</span>
                                  ) : null}
                                </button>
                              </td>
                              <td className="px-3 py-3 whitespace-nowrap">
                                <p className="text-slate-800">{formatRelative(n.created_at)}</p>
                                <p className="mt-0.5 text-xs text-slate-500">{formatDateTime(n.created_at)}</p>
                              </td>
                              <td className="px-4 py-3 sm:px-5">
                                <div className="flex flex-wrap items-center justify-end gap-1.5">
                                  <Button size="sm" variant="secondary" onClick={() => void openNotification(n)}>
                                    Open
                                  </Button>
                                  {unread ? (
                                    <Button
                                      size="sm"
                                      variant="ghost"
                                      disabled={readOne.isPending}
                                      onClick={() => readOne.mutate(n.id)}
                                    >
                                      Mark read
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
                    <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
                  </div>
                </>
              )}
            </div>
          </section>
        </div>
      )}
    </>
  );
}

export function NotFoundPage() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 px-4 text-center">
      <p className="text-5xl font-bold text-brand-600">404</p>
      <h1 className="text-xl font-semibold">Page not found</h1>
      <p className="text-sm text-slate-500">The page you're looking for doesn't exist or has moved.</p>
      <ButtonLink to="/">Go home</ButtonLink>
    </div>
  );
}
