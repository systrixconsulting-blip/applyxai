import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Briefcase, CheckCircle2, MinusCircle, XCircle } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Select } from "../../components/form";
import { ConfirmDialog, Modal } from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { AdminTabNav, Alert, Badge, Button, Card, EmptyState, PageHeader, Spinner, StatCard } from "../../components/ui";
import { ApplicationsChart, CandidateHeader, CandidateJourney } from "../admin/UserCandidate";
import { formatDate, formatDateTime, formatMoney, formatRelative, STATUS_LABELS, STATUS_TONES } from "../../lib/format";
import { studentFeeQuote, studentFeeRows, studentPackagesToPriceMap } from "../../lib/studentFees";
import { errorMessage } from "../../services/api";
import { institute, instituteChat } from "../../services/endpoints";
import { APPLICATION_STATUSES, type AdminUser, type CandidateDetails, type InstituteAssignment, type InstituteStudentUser, type SupportMessage } from "../../types";
import { AssignmentBadge, RELEASE_CANDIDATE_TITLE, RELEASE_CANDIDATE_TOAST, releaseCandidateMessage } from "./campusUi";

const GENDER_LABELS: Record<string, string> = {
  male: "Male", female: "Female", other: "Other", prefer_not_to_say: "Prefers not to say",
};

const RECORD_GROUPS: { title: string; rows: [keyof CandidateDetails, string][] }[] = [
  { title: "Campus", rows: [["course", "Course"], ["batch", "Batch"], ["roll_number", "Roll number"]] },
  {
    title: "Personal",
    rows: [["gender", "Gender"], ["date_of_birth", "Date of birth"], ["street", "Address"], ["city", "City"],
      ["state", "State"], ["postal_code", "Postal code"]],
  },
  {
    title: "Education",
    rows: [["qualification", "Qualification"], ["field_of_study", "Field of study"], ["institution", "Institution"],
      ["passing_year", "Passing year"]],
  },
  { title: "Guardian", rows: [["guardian_name", "Name"], ["guardian_phone", "Phone"]] },
];

/** What this campus recorded when it added the student. Hidden when nothing was recorded. */
function CampusRecord({ details }: { details?: CandidateDetails }) {
  const groups = RECORD_GROUPS
    .map((group) => ({ ...group, rows: group.rows.filter(([key]) => Boolean(details?.[key])) }))
    .filter((group) => group.rows.length > 0);
  if (groups.length === 0) return null;
  return (
    <Card title="Campus record" className="mb-6">
      <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-4">
        {groups.map((group) => (
          <section key={group.title} aria-label={group.title}>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">{group.title}</h3>
            <dl className="mt-2 space-y-2 text-sm">
              {group.rows.map(([key, label]) => (
                <div key={key}>
                  <dt className="text-slate-500">{label}</dt>
                  <dd className="break-words font-medium text-slate-900">
                    {key === "gender" ? GENDER_LABELS[details?.[key] ?? ""] ?? details?.[key] : details?.[key]}
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
    </Card>
  );
}

function AccountRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-1 break-words text-sm text-slate-800">{children || <span className="text-slate-400">Not set</span>}</dd>
    </div>
  );
}

function enrollmentTrackOf(assignment: InstituteAssignment): "training" | "placement" {
  const raw = assignment.enrollment_track || assignment.details?.enrollment_track || "training";
  return raw === "placement" ? "placement" : "training";
}

/** Contact and account facts the campus is allowed to see. */
function StudentAccount({ assignment, user }: { assignment: InstituteAssignment; user: InstituteStudentUser | null }) {
  const name = [user?.first_name, user?.last_name].filter(Boolean).join(" ").trim() || assignment.candidate_name || "";
  const track = enrollmentTrackOf(assignment);
  const pushedAt = assignment.placement_pushed_at || assignment.details?.placement_pushed_at || "";
  return (
    <dl className="grid gap-4 sm:grid-cols-2">
      <AccountRow label="Name">{name}</AccountRow>
      <AccountRow label="Email">{assignment.candidate_email}</AccountRow>
      <AccountRow label="Mobile number">{assignment.candidate_phone}</AccountRow>
      <AccountRow label="Status"><AssignmentBadge status={assignment.status} /></AccountRow>
      <AccountRow label="Track">
        <Badge tone={track === "placement" ? "green" : "slate"}>
          {track === "placement" ? "Placement" : "Training"}
        </Badge>
      </AccountRow>
      <AccountRow label="Pushed to placement">
        {pushedAt ? formatDateTime(pushedAt) : track === "placement" ? "On add" : "—"}
      </AccountRow>
      <AccountRow label="Added on">{assignment.accepted_at || assignment.created_at ? formatDate(assignment.accepted_at || assignment.created_at) : ""}</AccountRow>
      <AccountRow label="Last signed in">
        {user?.last_login_at ? `${formatRelative(user.last_login_at)} (${formatDateTime(user.last_login_at)})` : "Never signed in"}
      </AccountRow>
      <AccountRow label="Email verified">{user ? (user.is_verified ? "Yes" : "Not yet") : ""}</AccountRow>
      <AccountRow label="Can sign in">{user ? (user.is_active ? "Yes" : "No, account disabled") : ""}</AccountRow>
    </dl>
  );
}

const STUDENT_TABS = ["overview", "applications", "chat", "details"] as const;
type StudentTab = (typeof STUDENT_TABS)[number];

function InstituteStudentChat({ candidateUserId }: { candidateUserId: string }) {
  const client = useQueryClient();
  const [draft, setDraft] = useState("");
  const [asSecret, setAsSecret] = useState(false);
  const scroller = useRef<HTMLDivElement>(null);
  const chat = useQuery({
    queryKey: ["institute", "chat", candidateUserId],
    queryFn: () => instituteChat.staffThread(candidateUserId),
    refetchInterval: 4000,
    enabled: Boolean(candidateUserId),
  });
  const send = useMutation({
    mutationFn: () => instituteChat.staffSend(candidateUserId, draft.trim(), { secret: asSecret }),
    onSuccess: async () => {
      setDraft("");
      setAsSecret(false);
      await client.invalidateQueries({ queryKey: ["institute", "chat", candidateUserId] });
      await client.invalidateQueries({ queryKey: ["institute", "chat", "inbox"] });
    },
  });
  const messages = chat.data?.messages ?? [];
  useEffect(() => {
    const node = scroller.current;
    if (node) node.scrollTop = node.scrollHeight;
  }, [messages.length]);
  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (draft.trim()) send.mutate();
  }
  return (
    <Card title="Chat with student">
      {send.error && <Alert kind="error">{errorMessage(send.error)}</Alert>}
      {chat.isPending ? <Spinner /> : chat.error ? <Alert kind="error">{errorMessage(chat.error)}</Alert> : (
        <div ref={scroller} className="mb-3 flex max-h-96 min-h-[12rem] flex-col gap-2 overflow-y-auto">
          {messages.length === 0 ? (
            <EmptyState title="No messages yet"><p>Say hello. The student sees this in Career Connect and on the web.</p></EmptyState>
          ) : messages.map((m: SupportMessage) => (
            <div key={m.id} className={`flex ${m.sender === "institute" ? "justify-end" : "justify-start"}`}>
              <div className={`max-w-[85%] rounded-2xl px-3 py-2 text-sm ${m.sender === "institute" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-800"}`}>
                <p className="text-[11px] font-semibold opacity-80">
                  {m.sender === "institute" ? "Institute" : m.sender === "user" ? "Student" : "Team"}
                </p>
                <p className="whitespace-pre-wrap">{m.body}</p>
              </div>
            </div>
          ))}
        </div>
      )}
      <form onSubmit={onSubmit} className="space-y-2">
        <label className="flex items-center gap-2 text-xs text-slate-600">
          <input type="checkbox" checked={asSecret} onChange={(e) => setAsSecret(e.target.checked)} />
          Send as OTP / password (hidden after 5 minutes)
        </label>
        <div className="flex gap-2">
          <input
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Write a message"
            className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <Button type="submit" loading={send.isPending} disabled={!draft.trim()}>Send</Button>
        </div>
      </form>
    </Card>
  );
}

export function InstituteStudentPage() {
  const { id = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const requested = params.get("tab") as StudentTab | null;
  const tab: StudentTab = requested && STUDENT_TABS.includes(requested) ? requested : "overview";
  const setTab = (next: StudentTab) => setParams(next === "overview" ? {} : { tab: next }, { replace: true });
  const navigate = useNavigate();
  const toast = useToast();
  const client = useQueryClient();
  const [confirm, setConfirm] = useState<{ title: string; message: string; confirm: string; danger: boolean; run: () => void } | null>(null);
  const [pushOpen, setPushOpen] = useState(false);
  const [pushFeeCategory, setPushFeeCategory] = useState("");
  const [pushPending, setPushPending] = useState(false);
  const [balancePending, setBalancePending] = useState(false);
  const { data, isLoading, error } = useQuery({
    queryKey: ["institute", "student", id],
    queryFn: () => institute.student(id),
    enabled: Boolean(id),
  });
  const plansQ = useQuery({
    queryKey: ["institute", "plans"],
    queryFn: () => institute.plans(),
  });
  const feePrices = studentPackagesToPriceMap(plansQ.data?.student_packages);
  const feeOptions = studentFeeRows(feePrices);
  const release = useMutation({
    mutationFn: () => institute.release(id),
    onSuccess: () => {
      setConfirm(null);
      void client.invalidateQueries({ queryKey: ["institute"] });
      toast.success(RELEASE_CANDIDATE_TOAST);
      navigate("/institute/students");
    },
    onError: (e) => { setConfirm(null); toast.error(errorMessage(e)); },
  });
  const suspend = useMutation({
    mutationFn: () => institute.suspend(id),
    onSuccess: () => {
      setConfirm(null);
      void client.invalidateQueries({ queryKey: ["institute"] });
      toast.success("Student suspended.");
    },
    onError: (e) => { setConfirm(null); toast.error(errorMessage(e)); },
  });
  const pushPlacement = useMutation({
    mutationFn: async () => {
      const started = await institute.placementCheckout(id, { fee_category: pushFeeCategory });
      if (started.already_paid || started.order.status === "paid") return started.order;
      if (started.payment_url) window.open(started.payment_url, "_blank", "noopener,noreferrer");
      setPushPending(true);
      const deadline = Date.now() + 5 * 60_000;
      while (Date.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        const order = await institute.studentOrder(started.order.id);
        if (order.status === "paid") return order;
        if (order.status === "cancelled" || order.status === "expired") {
          throw new Error("Payment was cancelled. Try again.");
        }
      }
      throw new Error("Payment is still pending. Finish checkout, then refresh.");
    },
    onSuccess: () => {
      setPushPending(false);
      setPushOpen(false);
      setPushFeeCategory("");
      void client.invalidateQueries({ queryKey: ["institute"] });
      toast.success("Placement unlocked. Student is now with ApplyXAI.");
    },
    onError: (e) => {
      setPushPending(false);
      toast.error(errorMessage(e));
    },
  });
  const collectBalance = useMutation({
    mutationFn: async () => {
      const started = await institute.balanceCheckout(id);
      if (started.already_paid || started.order.status === "paid") return started.order;
      if (started.payment_url) window.open(started.payment_url, "_blank", "noopener,noreferrer");
      setBalancePending(true);
      const deadline = Date.now() + 5 * 60_000;
      while (Date.now() < deadline) {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        const order = await institute.studentOrder(started.order.id);
        if (order.status === "paid") return order;
        if (order.status === "cancelled" || order.status === "expired") {
          throw new Error("Payment was cancelled. Try again.");
        }
      }
      throw new Error("Payment is still pending. Finish checkout, then refresh.");
    },
    onSuccess: () => {
      setBalancePending(false);
      void client.invalidateQueries({ queryKey: ["institute"] });
      toast.success("Final placement payment recorded.");
    },
    onError: (e) => {
      setBalancePending(false);
      toast.error(errorMessage(e));
    },
  });

  const query = params.toString();
  useEffect(() => {
    const assignmentId = data?.assignment?.id;
    if (!id || !assignmentId || id === assignmentId) return;
    navigate(`/institute/students/${assignmentId}${query ? `?${query}` : ""}`, { replace: true });
  }, [data?.assignment?.id, id, navigate, query]);

  if (isLoading) return <Spinner />;
  if (error || !data) return <Alert kind="error">{errorMessage(error)}</Alert>;

  const { assignment, user, activity, candidate } = data;
  const name = [user?.first_name, user?.last_name].filter(Boolean).join(" ").trim() || assignment.candidate_name || assignment.candidate_email;
  const headerUser: AdminUser | null = user ? {
    id: user.id,
    email: user.email,
    first_name: user.first_name,
    last_name: user.last_name,
    is_active: user.is_active,
    is_verified: user.is_verified,
    is_admin: false,
    created_at: user.created_at || assignment.created_at,
    last_login_at: user.last_login_at,
    plan: "campus",
    plan_name: "Campus",
    applications_this_month: activity.applied,
  } : null;
  const track = enrollmentTrackOf(assignment);
  const canSuspend = assignment.status === "active";
  const canRelease = ["active", "invited", "pending_candidate_acceptance", "suspended"].includes(assignment.status);
  const canPush = track === "training" && (assignment.status === "active" || assignment.status === "suspended");
  const canCollectBalance = track === "placement"
    && Boolean(assignment.placement_advance_paid)
    && !assignment.placement_fee_complete
    && (assignment.status === "active" || assignment.status === "suspended");
  const pushFee = studentFeeQuote(pushFeeCategory, feePrices);
  const busy = release.isPending || suspend.isPending || collectBalance.isPending || balancePending;
  const daily = data.applications_daily ?? [];
  const hasDaily = daily.some((d) => d.applied || d.failed);
  const statusBadges = APPLICATION_STATUSES.filter((s) => (data.applications_by_status[s] ?? 0) > 0);
  const tabs: { id: StudentTab; label: string }[] = [
    { id: "overview", label: "Overview" },
    { id: "applications", label: `Applications (${activity.searched.toLocaleString()})` },
    { id: "chat", label: "Chat" },
    { id: "details", label: "Details" },
  ];

  return (
    <>
      <Link to="/institute/students" className="mb-4 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-700">
        <ArrowLeft className="h-4 w-4" aria-hidden /> All students
      </Link>
      <PageHeader
        title={name}
        description={assignment.candidate_email}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <AssignmentBadge status={assignment.status} />
            <Badge tone={track === "placement" ? "green" : "slate"}>
              {track === "placement" ? "Placement" : "Training"}
            </Badge>
            {canPush && (
              <Button size="sm" variant="secondary" onClick={() => { setPushFeeCategory(""); setPushOpen(true); }}>
                <Briefcase className="h-3.5 w-3.5" aria-hidden /> Push to placement
              </Button>
            )}
            {canCollectBalance && (
              <Button
                size="sm"
                variant="secondary"
                loading={collectBalance.isPending || balancePending}
                onClick={() => collectBalance.mutate()}
              >
                Collect final payment
                {assignment.balance_due_cents
                  ? ` (${formatMoney(assignment.balance_due_cents, "INR")})`
                  : ""}
              </Button>
            )}
            {track === "placement" && assignment.placement_fee_complete ? (
              <Badge tone="green">Fee complete</Badge>
            ) : null}
            {canSuspend && (
              <Button size="sm" variant="ghost" onClick={() => setConfirm({
                title: "Suspend this student?", confirm: "Suspend", danger: true,
                message: `${assignment.candidate_email} loses this campus assignment until you invite them again or they are reassigned.`,
                run: () => suspend.mutate(),
              })}>Suspend</Button>
            )}
            {canRelease && (
              <Button size="sm" variant="secondary" onClick={() => setConfirm({
                title: RELEASE_CANDIDATE_TITLE, confirm: "Release", danger: true,
                message: releaseCandidateMessage(assignment.candidate_email),
                run: () => release.mutate(),
              })}>Release</Button>
            )}
          </div>
        }
      />

      {headerUser && <CandidateHeader user={headerUser} candidate={candidate ?? undefined} phone={assignment.candidate_phone} />}

      {candidate?.journey && <CandidateJourney journey={candidate.journey} />}

      <AdminTabNav tabs={tabs} value={tab} onChange={setTab} ariaLabel="Student sections" />

      {tab === "overview" && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="Jobs searched" value={activity.searched.toLocaleString()} sub="Jobs found for this student" />
            <StatCard icon={<CheckCircle2 className="h-4 w-4" aria-hidden />} label="Applied" value={activity.applied.toLocaleString()}
                      sub={activity.success_rate == null ? "Easy Apply submitted" : `${Math.round(activity.success_rate * 100)}% of applied + failed`} />
            <StatCard icon={<MinusCircle className="h-4 w-4" aria-hidden />} label="Skipped" value={activity.skipped.toLocaleString()} sub="Passed over during runs" />
            <StatCard icon={<XCircle className="h-4 w-4" aria-hidden />} label="Failed" value={activity.failed.toLocaleString()} sub="Apply attempts that did not go through" />
          </div>
          <div className="grid gap-6 lg:grid-cols-3">
            <Card title="Account">
              <StudentAccount assignment={assignment} user={user} />
            </Card>
            <div className="lg:col-span-2">
              {hasDaily ? <ApplicationsChart days={daily} /> : (
                <Card title="Applications, last 30 days">
                  <p className="text-sm text-slate-500">No applications in the last 30 days.</p>
                </Card>
              )}
            </div>
          </div>
        </div>
      )}

      {tab === "applications" && (
        <div className="space-y-6">
          <Card title="Applications by status">
            {statusBadges.length === 0 ? <p className="text-sm text-slate-500">No applications yet.</p> : (
              <div className="flex flex-wrap gap-1.5">
                {statusBadges.map((s) => (
                  <Badge key={s} tone={STATUS_TONES[s]}>{STATUS_LABELS[s]}: {data.applications_by_status[s]}</Badge>
                ))}
              </div>
            )}
            <p className="mt-4 text-xs text-slate-500">
              Campus staff see counts only. Job titles, companies, resumes, and answers stay private to the student.
            </p>
          </Card>
          {hasDaily ? <ApplicationsChart days={daily} /> : (
            <Card title="Applications, last 30 days">
              <p className="text-sm text-slate-500">No applications in the last 30 days.</p>
            </Card>
          )}
        </div>
      )}

      {tab === "chat" && (
        user?.id
          ? <InstituteStudentChat candidateUserId={user.id} />
          : <Alert kind="info">Chat is available after the student account is linked.</Alert>
      )}

      {tab === "details" && (
        <div className="space-y-6">
          <Card title="Contact and account">
            <StudentAccount assignment={assignment} user={user} />
          </Card>
          <CampusRecord details={assignment.details} />
          {assignment.note && (
            <Card title="Note">
              <p className="whitespace-pre-wrap text-sm text-slate-700">{assignment.note}</p>
            </Card>
          )}
        </div>
      )}

      <Modal
        open={pushOpen}
        onClose={() => { if (!pushPlacement.isPending && !pushPending) setPushOpen(false); }}
        title="Push to placement"
        footer={
          <>
            <Button variant="secondary" disabled={pushPlacement.isPending || pushPending} onClick={() => setPushOpen(false)}>Cancel</Button>
            <Button loading={pushPlacement.isPending || pushPending} disabled={!pushFee} onClick={() => pushPlacement.mutate()}>
              {pushFee ? `Pay ${formatMoney(pushFee.advanceCents, "INR")} advance` : "Pay advance"}
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-600">
            Unlock placement for this student. This cannot be reversed here — contact admin if you need help.
          </p>
          <Select
            label="Student type"
            value={pushFeeCategory}
            onChange={setPushFeeCategory}
            required
            options={[
              { value: "", label: "Choose a type" },
              ...feeOptions.map((row) => ({ value: row.id, label: `${row.label} · ${formatMoney(row.rupees * 100, "INR")}` })),
            ]}
          />
          {pushFee ? (
            <dl className="grid gap-2 rounded-xl bg-slate-50 p-4 text-sm ring-1 ring-slate-200 sm:grid-cols-2">
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Fee</dt><dd className="font-medium text-slate-900">{formatMoney(pushFee.feeCents, "INR")}</dd></div>
              <div className="flex justify-between gap-3"><dt className="text-slate-500">Advance due now</dt><dd className="font-semibold text-slate-900">{formatMoney(pushFee.advanceCents, "INR")}</dd></div>
            </dl>
          ) : null}
        </div>
      </Modal>

      {confirm && (
        <ConfirmDialog open title={confirm.title} message={confirm.message} confirmLabel={confirm.confirm}
                       danger={confirm.danger} loading={busy} onConfirm={confirm.run} onClose={() => setConfirm(null)} />
      )}
    </>
  );
}
