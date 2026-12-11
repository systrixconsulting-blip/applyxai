import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight, Briefcase, CalendarCheck, FileText, Gift, Headphones, Mic, Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";
import { useSession } from "../auth/session";
import { Alert, Spinner } from "../components/ui";
import { formatDate, formatRelative, STATUS_LABELS, STATUS_TONES } from "../lib/format";
import { errorMessage } from "../services/api";
import { applications, dashboard, jobs } from "../services/endpoints";
import type { Application, ApplicationStatus } from "../types";

function greetingForHour(hour: number): string {
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

function companyInitial(name: string): string {
  return (name || "?").trim().charAt(0).toUpperCase() || "?";
}

export function HomeDashboard() {
  const { data: user } = useSession();
  const hideBilling = Boolean(user?.institute_managed);
  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: dashboard.stats,
    refetchInterval: 5000,
  });
  const forYou = useQuery({
    queryKey: ["jobs", "for-you", "dashboard"],
    queryFn: () => jobs.forYou({ page: 1, page_size: 4, sort: "score" }),
    retry: false,
  });
  const interviewSchedules = useQuery({
    queryKey: ["applications", "interviews", "dashboard"],
    queryFn: applications.interviews,
    retry: false,
  });
  const offers = useQuery({
    queryKey: ["applications", "offers", "dashboard"],
    queryFn: applications.offers,
    retry: false,
  });

  if (isLoading) return <Spinner />;
  if (error || !data) return <Alert kind="error">{errorMessage(error)}</Alert>;

  const firstName = user?.first_name?.trim() || "there";
  const hour = new Date().getHours();
  const matchedJobs = data.usage.jobs_discovered ?? 0;
  const applicationCount = data.total_applied ?? data.usage.applications.used ?? 0;
  const interviewCount = interviewSchedules.data?.length ?? data.mock_interviews?.total ?? 0;
  const offerCount = offers.data?.length ?? 0;
  const profileScore =
    data.mock_interviews?.average_score != null
      ? Math.round(data.mock_interviews.average_score)
      : data.success_rate != null
        ? Math.round(data.success_rate * 100)
        : null;

  const applied = data.applications_by_status.applied ?? data.total_applied ?? 0;
  const recommended = forYou.data?.items ?? [];
  const recent = (data.recent_applications ?? []).slice(0, 4);
  const activeRun = data.automation?.active;

  return (
    <div className="ax-dash">
      {data.usage.limit_reached && !hideBilling ? (
        <div className="ax-dash__alert">
          <Alert kind="info">
            You&apos;ve used all applications this month.{" "}
            <Link to="/app/billing" className="font-medium underline">Upgrade for more</Link>.
          </Alert>
        </div>
      ) : null}

      <section className="ax-dash__hero" aria-labelledby="ax-dash-greeting">
        <div className="ax-dash__hero-copy">
          <p className="ax-dash__eyebrow">Student workspace</p>
          <h1 id="ax-dash-greeting">
            {greetingForHour(hour)}, <span>{firstName}</span>
          </h1>
          <p className="ax-dash__lede">Ready to take the next step in your career?</p>
          <div className="ax-dash__cta-row">
            <Link to="/app/jobs" className="ax-dash__cta">
              Explore matches <ArrowRight className="h-4 w-4" aria-hidden />
            </Link>
            <Link to="/app/job-setup" className="ax-dash__cta-ghost">
              <Sparkles className="h-4 w-4" aria-hidden /> AI Job Match
            </Link>
          </div>
        </div>
        <div className="ax-dash__pulse" aria-label="Career snapshot">
          <Link to="/app/jobs" className="ax-dash__pulse-item">
            <strong>{matchedJobs.toLocaleString()}</strong>
            <span>Matched Jobs</span>
          </Link>
          <Link to="/app/applications" className="ax-dash__pulse-item">
            <strong>{applicationCount.toLocaleString()}</strong>
            <span>Applications</span>
          </Link>
          <Link to="/app/interview-schedules" className="ax-dash__pulse-item">
            <strong>{interviewCount.toLocaleString()}</strong>
            <span>Interviews</span>
          </Link>
          <div className="ax-dash__pulse-item is-static" aria-label="Profile score">
            <strong>{profileScore == null ? "—" : `${profileScore}%`}</strong>
            <span>Profile Score</span>
          </div>
        </div>
      </section>

      <div className="ax-dash__grid">
        <section className="ax-dash__panel ax-dash__panel--jobs" aria-labelledby="ax-dash-jobs">
          <div className="ax-dash__panel-head">
            <div>
              <h2 id="ax-dash-jobs">Recommended jobs for you</h2>
              <p>Roles ranked from your preferences and profile.</p>
            </div>
            <Link to="/app/jobs">View all</Link>
          </div>
          {recommended.length === 0 ? (
            <div className="ax-dash__empty">
              <Briefcase className="h-8 w-8" aria-hidden />
              <p>
                Matched roles appear after job search.{" "}
                <Link to="/app/job-setup">Set preferences</Link>
              </p>
            </div>
          ) : (
            <ul className="ax-dash__jobs">
              {recommended.map((job, index) => (
                <li key={job.id} style={{ animationDelay: `${index * 60}ms` }}>
                  <span className="ax-dash__job-mark" aria-hidden>{companyInitial(job.company)}</span>
                  <div className="ax-dash__job-body">
                    <strong>{job.title}</strong>
                    <span>
                      {job.company}
                      {job.location ? ` · ${job.location}` : ""}
                    </span>
                  </div>
                  {job.score != null ? (
                    <span className="ax-dash__job-match">{Math.round(job.score)}% Match</span>
                  ) : null}
                  <Link to="/app/jobs" state={{ jobId: job.id }} className="ax-dash__job-view">
                    View job
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>

        <aside className="ax-dash__side">
          <section className="ax-dash__panel" aria-labelledby="ax-dash-tracker">
            <div className="ax-dash__panel-head">
              <div>
                <h2 id="ax-dash-tracker">Application tracker</h2>
                <p>Where your pipeline stands today.</p>
              </div>
              <Link to="/app/applications">Open</Link>
            </div>
            <div className="ax-dash__tracker">
              <Link to="/app/applications" className="ax-dash__tracker-item">
                <strong>{applied.toLocaleString()}</strong>
                <span>Applied</span>
              </Link>
              <Link to="/app/interview-schedules" className="ax-dash__tracker-item">
                <strong>{interviewCount.toLocaleString()}</strong>
                <span>Interviews</span>
              </Link>
              <Link to="/app/offers" className="ax-dash__tracker-item">
                <strong>{offerCount.toLocaleString()}</strong>
                <span>Offers</span>
              </Link>
            </div>
            <div className="ax-dash__nudge">
              <strong>
                {activeRun
                  ? "A run is in progress"
                  : interviewCount === 0 && offerCount === 0
                    ? "Waiting for a schedule or offer"
                    : data.applied_today > 0
                      ? "Keep your pipeline moving"
                      : "Start building momentum"}
              </strong>
              <span>
                {activeRun
                  ? `${activeRun.status.replace(/_/g, " ")} · ${data.usage.plan_name} plan`
                  : interviewCount === 0 && offerCount === 0
                    ? `Your career team will add interview dates and offers here when they come in · ${data.usage.plan_name} plan`
                    : data.applied_today > 0
                      ? `${data.applied_today} application${data.applied_today === 1 ? "" : "s"} today · ${data.usage.plan_name} plan`
                      : `Explore matches or refine AI Job Match · ${data.usage.plan_name} plan`}
              </span>
            </div>
          </section>

          <section className="ax-dash__panel ax-dash__shortcuts" aria-label="Quick actions">
            <Link to="/app/mock-interview" className="ax-dash__shortcut">
              <Mic className="h-4 w-4" aria-hidden /> Interview Prep
            </Link>
            <Link to="/app/live-interviews" className="ax-dash__shortcut">
              <Headphones className="h-4 w-4" aria-hidden /> Live Interviews
            </Link>
            <Link to="/app/resumes" className="ax-dash__shortcut">
              <FileText className="h-4 w-4" aria-hidden /> Resume Studio
            </Link>
            <Link to="/app/interview-schedules" className="ax-dash__shortcut">
              <CalendarCheck className="h-4 w-4" aria-hidden /> Schedules
            </Link>
            <Link to="/app/offers" className="ax-dash__shortcut">
              <Gift className="h-4 w-4" aria-hidden /> Offers
            </Link>
          </section>
        </aside>
      </div>

      {recent.length > 0 ? (
        <section className="ax-dash__panel ax-dash__recent" aria-labelledby="ax-dash-recent">
          <div className="ax-dash__panel-head">
            <div>
              <h2 id="ax-dash-recent">Recent applications</h2>
              <p>Latest activity across your applications.</p>
            </div>
            <Link to="/app/applications">See all</Link>
          </div>
          <ul className="ax-dash__recent-list">
            {recent.map((app) => (
              <RecentApplicationRow key={app.id} app={app} />
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

function RecentApplicationRow({ app }: { app: Application }) {
  const status = app.status as ApplicationStatus;
  const tone = STATUS_TONES[status] ?? "slate";
  const company = app.job?.company || "Company";
  const title = app.job?.title || "Untitled role";
  return (
    <li>
      <span className="ax-dash__job-mark" aria-hidden>{companyInitial(company)}</span>
      <div className="ax-dash__job-body">
        <strong>{title}</strong>
        <span>
          {company}
          {app.applied_at ? ` · ${formatRelative(app.applied_at) || formatDate(app.applied_at)}` : ""}
        </span>
      </div>
      <span className={`ax-dash__status is-${tone}`}>{STATUS_LABELS[status] ?? status}</span>
    </li>
  );
}
