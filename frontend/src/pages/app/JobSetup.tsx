import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Check, Lock, MessageCircle, ShieldCheck, Sparkles } from "lucide-react";
import { Alert, Badge, Button, Card, PageHeader, Spinner, cx } from "../../components/ui";
import { ChipSelect, TagInput, TextArea, TextInput } from "../../components/form";
import { JobLoginsCard } from "../../features/JobLoginsCard";
import { formatDateTime } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { jobBrief } from "../../services/endpoints";
import type { JobBrief, JobBriefInput, JobJourney, JobSearchRun, JobSourceChoice, JourneyStep } from "../../types";

const WORK_SETTINGS = ["On-site", "Remote", "Hybrid"];
const JOB_TYPES = ["Full-time", "Part-time", "Contract", "Temporary", "Volunteer", "Internship", "Other"];
const LEVELS = ["Internship", "Entry level", "Associate", "Mid-Senior level", "Director", "Executive"];

const STATUS_TEXT: Record<JobBrief["status"], { label: string; tone: "slate" | "blue" | "amber" | "green" }> = {
  draft: { label: "Draft", tone: "slate" },
  submitted: { label: "With your agent", tone: "blue" },
  clarification: { label: "Your agent has a question", tone: "amber" },
  verified: { label: "Verified", tone: "green" },
};

const OUTCOME_TEXT: Record<string, string> = {
  matched: "Matched",
  applied: "Applied",
  prepared: "Prepared",
  needs_input: "Needs your answer",
  needs_approval: "Waiting for your agent's check",
  blocked: "Blocked (not a safe job)",
  skipped: "Skipped",
  failed: "Failed",
  already_in_progress: "Already in progress",
};

const EMPTY: JobBriefInput = {
  role_titles: [], must_have_skills: [], nice_to_have_skills: [], locations: [], work_settings: [], job_types: [],
  experience_levels: [], industries: [], companies_include: [], companies_exclude: [], sources: ["catalogue"],
  experience_min: null, experience_max: null, salary_min: null, salary_max: null, salary_currency: "INR",
  notice_period_days: null, description: "",
};

function toInput(brief: JobBrief | null): JobBriefInput {
  if (!brief) return EMPTY;
  const { role_titles, must_have_skills, nice_to_have_skills, locations, work_settings, job_types, experience_levels,
    industries, companies_include, companies_exclude, sources, experience_min, experience_max, salary_min, salary_max,
    salary_currency, notice_period_days, description } = brief;
  return { role_titles, must_have_skills, nice_to_have_skills, locations, work_settings, job_types, experience_levels,
    industries, companies_include, companies_exclude, sources, experience_min, experience_max, salary_min, salary_max,
    salary_currency, notice_period_days, description };
}

function isUntouched(brief: JobBrief | null): boolean {
  if (!brief) return true;
  const { sources: _sources, salary_currency: _currency, ...rest } = toInput(brief);
  return Object.values(rest).every((v) => (Array.isArray(v) ? v.length === 0 : v === null || v === ""));
}

function Stepper({ steps, current }: { steps: JourneyStep[]; current: JourneyStep["key"] }) {
  return (
    <ol className="grid gap-3 sm:grid-cols-5" aria-label="Job search setup steps">
      {steps.map((step, index) => (
        <li
          key={step.key}
          aria-current={step.key === current ? "step" : undefined}
          className={cx(
            "flex items-center gap-3 rounded-xl p-3 ring-1 ring-inset",
            step.done ? "bg-emerald-50 ring-emerald-200" : step.key === current ? "bg-brand-50 ring-brand-200" : "bg-white ring-slate-200",
          )}
        >
          <span
            className={cx(
              "flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-sm font-semibold",
              step.done ? "bg-emerald-600 text-white" : step.locked ? "bg-slate-100 text-slate-400" : "bg-brand-600 text-white",
            )}
          >
            {step.done ? <Check className="h-4 w-4" aria-hidden /> : step.locked ? <Lock className="h-3.5 w-3.5" aria-hidden /> : index + 1}
          </span>
          <span className={cx("text-sm font-medium", step.locked && !step.done ? "text-slate-400" : "text-slate-900")}>{step.title}</span>
        </li>
      ))}
    </ol>
  );
}

function Locked({ children }: { children: string }) {
  return (
    <p className="flex items-center gap-2 text-sm text-slate-500">
      <Lock className="h-4 w-4" aria-hidden /> {children}
    </p>
  );
}

function numberOrNull(value: string): number | null {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const n = Number(trimmed);
  return Number.isFinite(n) ? n : null;
}

function NumberField({ label, value, onChange }: { label: string; value: number | null; onChange: (v: number | null) => void }) {
  return (
    <TextInput label={label} type="number" min={0} value={value ?? ""} onChange={(v) => onChange(numberOrNull(v))} />
  );
}

function SourcePicker({ value, onChange, sources }: { value: string[]; onChange: (v: string[]) => void; sources: JobSourceChoice[] }) {
  const toggle = (key: string) => onChange(value.includes(key) ? value.filter((k) => k !== key) : [...value, key]);
  return (
    <fieldset>
      <legend className="mb-1 text-sm font-medium text-slate-700">Where should your agent search?</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {sources.map((source) => (
          <label
            key={source.key}
            className={cx(
              "flex cursor-pointer items-start gap-3 rounded-lg p-3 ring-1 ring-inset",
              source.available ? "bg-white ring-slate-300" : "bg-slate-50 ring-slate-200 opacity-70",
            )}
          >
            <input
              type="checkbox"
              className="mt-1"
              checked={value.includes(source.key)}
              disabled={!source.available}
              onChange={() => toggle(source.key)}
              aria-label={source.name}
            />
            <span>
              <span className="block text-sm font-medium text-slate-900">{source.name}</span>
              <span className="block text-xs text-slate-500">{source.detail}</span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function BriefForm({ journey, sources, note }: {
  journey: JobJourney; sources: JobSourceChoice[]; note: string;
}) {
  const qc = useQueryClient();
  const brief = journey.brief;
  const [form, setForm] = useState<JobBriefInput>(() => toInput(brief));
  const set = <K extends keyof JobBriefInput>(key: K, value: JobBriefInput[K]) => setForm((f) => ({ ...f, [key]: value }));
  const onDone = (data: JobJourney) => qc.setQueryData(["job-journey"], data);
  const save = useMutation({ mutationFn: () => jobBrief.save(form), onSuccess: onDone });
  const send = useMutation({
    mutationFn: async () => {
      await jobBrief.save(form);
      return jobBrief.submit();
    },
    onSuccess: onDone,
  });
  const [filled, setFilled] = useState<{ note: string; count: number } | null>(null);
  const suggest = useMutation({
    mutationFn: jobBrief.suggest,
    onSuccess: ({ suggestion, note }) => {
      // Only empty fields are filled, so anything the candidate already typed stays as it is.
      let count = 0;
      const next: JobBriefInput = { ...form };
      const target = next as unknown as Record<string, unknown>;
      for (const [field, value] of Object.entries(suggestion)) {
        const existing = target[field];
        const empty = Array.isArray(existing) ? existing.length === 0 : existing === null || existing === undefined || existing === "";
        if (empty && value !== null && value !== undefined && !(Array.isArray(value) && value.length === 0)) {
          target[field] = value;
          count += 1;
        }
      }
      setForm(next);
      setFilled({ note, count });
    },
  });
  // A brief nobody has filled in yet starts from the resume and master profile, once, as soon as the step is open.
  const autoTried = useRef(false);
  useEffect(() => {
    if (autoTried.current || !isUntouched(brief)) return;
    autoTried.current = true;
    suggest.mutate();
  }, [brief]);
  const busy = save.isPending || send.isPending || suggest.isPending;
  const error = save.error ?? send.error ?? suggest.error;
  const status = brief?.status ?? "draft";
  const withAgent = status === "submitted" || status === "verified";

  return (
    <form
      className="space-y-5"
      onSubmit={(e) => {
        e.preventDefault();
        send.mutate();
      }}
    >
      {error && <Alert kind="error">{errorMessage(error)}</Alert>}
      {brief && status !== "draft" && (
        <Alert kind="info">Editing a brief you already sent resets your agent&apos;s review and your automatic-applying consent.</Alert>
      )}
      <div className="flex flex-col gap-2 rounded-lg bg-brand-50 p-3 ring-1 ring-inset ring-brand-100 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-slate-700">
          An empty brief is filled in for you from your resume and master profile. Use this button to fill any empty field
          again. You review everything before you save. Salary, companies and sources are always yours to choose.
        </p>
        <Button type="button" variant="secondary" loading={suggest.isPending} disabled={busy} onClick={() => suggest.mutate()}>
          <Sparkles className="h-4 w-4" aria-hidden /> Refill from my resume
        </Button>
      </div>
      {filled && (
        <Alert kind="info">
          {filled.count > 0 ? `${filled.count} field(s) filled. ` : "Nothing new to fill: your fields already have values. "}
          {filled.note}
        </Alert>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        <TagInput label="Job titles you want" value={form.role_titles} onChange={(v) => set("role_titles", v)}
                  placeholder="Python Developer" hint="Press Enter after each title." />
        <TagInput label="Must-have skills" value={form.must_have_skills} onChange={(v) => set("must_have_skills", v)}
                  placeholder="Python" hint="Jobs that do not mention these score low." />
        <TagInput label="Nice-to-have skills" value={form.nice_to_have_skills} onChange={(v) => set("nice_to_have_skills", v)} />
        <TagInput label="Locations" value={form.locations} onChange={(v) => set("locations", v)} placeholder="Bengaluru" />
      </div>
      <ChipSelect label="Work setting" options={WORK_SETTINGS} value={form.work_settings} onChange={(v) => set("work_settings", v)} />
      <ChipSelect label="Job type" options={JOB_TYPES} value={form.job_types} onChange={(v) => set("job_types", v)} />
      <ChipSelect label="Experience level" options={LEVELS} value={form.experience_levels} onChange={(v) => set("experience_levels", v)} />
      <div className="grid gap-4 sm:grid-cols-3 lg:grid-cols-6">
        <NumberField label="Experience from (years)" value={form.experience_min} onChange={(v) => set("experience_min", v)} />
        <NumberField label="Experience to (years)" value={form.experience_max} onChange={(v) => set("experience_max", v)} />
        <NumberField label="Minimum salary" value={form.salary_min} onChange={(v) => set("salary_min", v)} />
        <NumberField label="Maximum salary" value={form.salary_max} onChange={(v) => set("salary_max", v)} />
        <TextInput label="Currency" value={form.salary_currency} maxLength={8} onChange={(v) => set("salary_currency", v)} />
        <NumberField label="Notice period (days)" value={form.notice_period_days} onChange={(v) => set("notice_period_days", v)} />
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        <TagInput label="Industries" value={form.industries} onChange={(v) => set("industries", v)} />
        <TagInput label="Only these companies" value={form.companies_include} onChange={(v) => set("companies_include", v)}
                  hint="Leave empty for any company." />
        <TagInput label="Never these companies" value={form.companies_exclude} onChange={(v) => set("companies_exclude", v)} />
      </div>
      <TextArea label="Describe the job you want, in your own words" value={form.description} maxLength={5000}
                onChange={(v) => set("description", v)} hint="Your agent reads this when they cross-check your brief." />
      <SourcePicker value={form.sources} onChange={(v) => set("sources", v)} sources={sources} />
      {brief && brief.missing.length > 0 && (
        <p className="text-sm text-slate-600">Still needed to send: {brief.missing.join("; ")}.</p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="button" variant="secondary" loading={save.isPending} disabled={busy} onClick={() => save.mutate()}>
          Save draft
        </Button>
        <Button type="submit" loading={send.isPending} disabled={busy}>
          {withAgent ? "Save changes and send again" : "Save and send to my agent"}
        </Button>
        {save.isSuccess && !busy && <span className="self-center text-sm text-emerald-700">Saved</span>}
      </div>
      {note && <p className="text-sm text-amber-800">{note}</p>}
      <p className="text-xs text-slate-500">
        Sending your brief is your approval for your agent to review application packages for jobs that match it, and to run
        an application once both of you have approved that package. Each run is recorded against this brief. Editing the brief
        ends this approval until you send it again.
      </p>
    </form>
  );
}

function Results({ run }: { run: JobSearchRun }) {
  return (
    <li className="rounded-lg bg-slate-50 p-3 ring-1 ring-inset ring-slate-200">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <span className="font-medium text-slate-900">{formatDateTime(run.created_at)}</span>
        <span className="text-slate-600">
          {run.scanned} scanned · {run.matched} matched · {run.applied} applied · {run.prepared} prepared
        </span>
      </div>
      {run.notes.map((note) => (
        <p key={note} className="mt-1 text-xs text-slate-600">{note}</p>
      ))}
      {run.results.length > 0 && (
        <ul className="mt-2 divide-y divide-slate-200 text-sm">
          {run.results.map((item) => (
            <li key={`${item.job_id}-${item.outcome}`} className="flex flex-wrap items-center justify-between gap-2 py-1.5">
              <span className="min-w-0 truncate">
                {item.title} <span className="text-slate-500">· {item.company}</span>
              </span>
              <span className="flex items-center gap-2">
                <span className="tabular-nums text-slate-600">{item.score}</span>
                <Badge tone={item.outcome === "applied" ? "green" : item.outcome === "needs_input" ? "amber" : item.outcome === "failed" ? "red" : "slate"}>
                  {OUTCOME_TEXT[item.outcome] ?? item.outcome}
                </Badge>
              </span>
              {item.outcome === "needs_input" && item.reason && <span className="basis-full text-xs text-amber-800">{item.reason}</span>}
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

function AutoApplyCard({ journey, locked }: { journey: JobJourney; locked: boolean }) {
  const qc = useQueryClient();
  const brief = journey.brief;
  const [minScore, setMinScore] = useState(String(brief?.min_score ?? 75));
  const toggle = useMutation({
    mutationFn: (enabled: boolean) =>
      jobBrief.setAutoApply({
        enabled,
        consent: enabled ? journey.consent_statement : undefined,
        min_score: Number(minScore) || 75,
      }),
    onSuccess: (data) => {
      qc.setQueryData(["job-journey"], data);
    },
  });
  const sent = brief && brief.status !== "draft";
  const on = Boolean(brief?.auto_apply_enabled);

  return (
    <Card title="Agent job search and applying">
      <div className="space-y-4">
        {toggle.error && <Alert kind="error">{errorMessage(toggle.error)}</Alert>}
        {locked || !sent ? (
          <Locked>Submit your job requirement above so your Internal Agent can verify it and start searching.</Locked>
        ) : (
          <>
            <div className="space-y-2 rounded-lg bg-emerald-50 p-4 ring-1 ring-inset ring-emerald-200">
              <p className="flex items-center gap-2 text-sm font-medium text-emerald-900">
                <ShieldCheck className="h-4 w-4" aria-hidden />
                {brief?.verified
                  ? "Verified by your Internal Agent — job search and tailored package preparation are active."
                  : "Submitted to your Internal Agent — no extra approval needed from you."}
              </p>
              <p className="text-xs text-emerald-900/90">
                Once your agent clicks Approve &amp; Run, matching jobs from all admin job sources are scored (minimum score{" "}
                {brief?.min_score ?? 75}) and tailored application packages are prepared automatically.
              </p>
              {brief?.agent_paused && <Alert kind="info">Your agent paused automatic preparing. They will tell you why in chat.</Alert>}
            </div>
            <div className="space-y-3 rounded-lg bg-slate-50 p-4 ring-1 ring-inset ring-slate-200">
              <p className="text-xs font-medium text-slate-700">Optional preference</p>
              <div className="grid gap-3 sm:grid-cols-2">
                <TextInput label="Minimum match score (50 to 100)" type="number" min={50} max={100} value={minScore} onChange={setMinScore} />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" size="sm" loading={toggle.isPending} onClick={() => toggle.mutate(true)}>
                  Save preferences
                </Button>
                {on && (
                  <Button variant="ghost" size="sm" loading={toggle.isPending} onClick={() => toggle.mutate(false)}>
                    Pause auto-prepare
                  </Button>
                )}
              </div>
            </div>
          </>
        )}
        {journey.runs.length > 0 && (
          <div>
            <h3 className="mb-2 text-sm font-semibold text-slate-900">What your agent has done</h3>
            <ul className="space-y-2">{journey.runs.map((run) => <Results key={run.id} run={run} />)}</ul>
          </div>
        )}
      </div>
    </Card>
  );
}

export function JobSetupPage() {
  const qc = useQueryClient();
  const journey = useQuery({ queryKey: ["job-journey"], queryFn: jobBrief.get });
  const sources = useQuery({ queryKey: ["job-sources"], queryFn: jobBrief.sources });
  const confirm = useMutation({
    mutationFn: (leaveUnanswered: boolean) => jobBrief.confirmQuestions(leaveUnanswered),
    onSuccess: (data) => qc.setQueryData(["job-journey"], data),
  });

  if (journey.isLoading) return <Spinner />;
  if (journey.isError || !journey.data) return <Alert kind="error">{errorMessage(journey.error)}</Alert>;
  const data = journey.data;
  const [profileStep, questionsStep, , , searchStep] = data.steps;
  const brief = data.brief;
  const status = brief ? STATUS_TEXT[brief.status] : STATUS_TEXT.draft;
  const key = `${brief?.version ?? 0}-${brief?.status ?? "none"}`;
  const blocker = data.steps.slice(0, data.steps.findIndex((step) => step.key === "brief")).find((step) => !step.done);
  const unfinishedNote = blocker
    ? `"${blocker.title}" above is not finished yet. You can still send this; your agent will see it and can ask you about it in chat.`
    : "";
  const outstanding = data.questions.unanswered_count + data.questions.pending_count;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Job search setup"
        description="Finish these steps in order. Your Internal Agent then cross-checks everything, runs the search, and applies for matching jobs."
      />
      <Stepper steps={data.steps} current={data.current} />

      <Card title="1. Master profile" actions={<Badge tone={profileStep.done ? "green" : "amber"}>{data.profile.percent}% complete</Badge>}>
        <div className="space-y-3">
          <div className="h-2 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-valuenow={data.profile.percent}
               aria-valuemin={0} aria-valuemax={100} aria-label="Master profile completion">
            <div className={cx("h-full", profileStep.done ? "bg-emerald-500" : "bg-brand-600")} style={{ width: `${data.profile.percent}%` }} />
          </div>
          {profileStep.done ? (
            <p className="text-sm text-emerald-800">Your master profile is complete enough to continue.</p>
          ) : (
            <>
              <p className="text-sm text-slate-600">Reach {data.profile.required}% to unlock the next step. Still missing:</p>
              <ul className="list-disc pl-5 text-sm text-slate-700">
                {data.profile.missing.map((item) => <li key={item.label}>{item.label}: {item.hint}</li>)}
              </ul>
            </>
          )}
          <Link to="/app/profile" className="inline-block text-sm font-medium text-brand-700 hover:underline">Open master profile</Link>
        </div>
      </Card>

      <Card title="2. Custom questions" actions={questionsStep.done ? <Badge tone="green">Confirmed</Badge> : undefined}>
        {questionsStep.locked ? (
          <Locked>Complete your master profile first.</Locked>
        ) : (
          <div className="space-y-3">
            {confirm.error && <Alert kind="error">{errorMessage(confirm.error)}</Alert>}
            <p className="text-sm text-slate-600">
              {data.questions.answered} of {data.questions.total} saved answers are filled in
              {data.questions.pending_count > 0 && `, and ${data.questions.pending_count} employer question(s) are waiting for you`}.
            </p>
            {data.questions.unanswered.length > 0 && (
              <ul className="list-disc pl-5 text-sm text-slate-700">
                {data.questions.unanswered.map((q) => <li key={q}>{q}</li>)}
              </ul>
            )}
            <div className="flex flex-wrap items-center gap-3">
              <Link to="/app/questions" className="text-sm font-medium text-brand-700 hover:underline">Open custom questions</Link>
              {!questionsStep.done && (
                <Button
                  variant={outstanding > 0 ? "secondary" : "primary"}
                  loading={confirm.isPending}
                  onClick={() => confirm.mutate(outstanding > 0)}
                >
                  {outstanding > 0 ? `Continue with ${outstanding} unanswered` : "My answers are complete"}
                </Button>
              )}
            </div>
            {!questionsStep.done && outstanding > 0 && (
              <p className="text-xs text-slate-500">
                Answer them first if you can. If they are old questions that do not apply to the jobs you want, continue: your agent
                sees what is unanswered and can ask you about it in chat.
              </p>
            )}
          </div>
        )}
      </Card>

      <Card title="3. Job requirement" actions={brief ? <Badge tone={status.tone}>{status.label}</Badge> : undefined}>
        <BriefForm key={key} journey={data} sources={sources.data ?? []} note={unfinishedNote} />
      </Card>

      <Card title="4. Agent cross-check" actions={brief ? <Badge tone={status.tone}>{status.label}</Badge> : undefined}>
        {!brief || brief.status === "draft" ? (
          <Locked>Send your job brief to start the cross-check.</Locked>
        ) : (
          <div className="space-y-3 text-sm text-slate-700">
            {!data.agent_assigned && <Alert kind="info">No Internal Agent is assigned to you yet. Review starts once one is.</Alert>}
            {brief.status === "submitted" && <p>Your agent is checking your profile, answers and brief.</p>}
            {brief.status === "clarification" && (
              <Alert kind="info">
                Your agent asked: <strong>{brief.review_note}</strong> Answer in chat, or edit your brief and send it again.
              </Alert>
            )}
            {brief.verified && (
              <p className="text-emerald-800">
                Verified {brief.verified_at ? formatDateTime(brief.verified_at) : ""}.{brief.review_note ? ` Note: ${brief.review_note}` : ""}
              </p>
            )}
            <Link to="/app/support" className="inline-flex items-center gap-1 font-medium text-brand-700 hover:underline">
              <MessageCircle className="h-4 w-4" aria-hidden /> Chat with {data.agents[0]?.name ?? "your agent"}
            </Link>
          </div>
        )}
      </Card>

      <JobLoginsCard />

      <AutoApplyCard journey={data} locked={searchStep.locked} />
    </div>
  );
}
