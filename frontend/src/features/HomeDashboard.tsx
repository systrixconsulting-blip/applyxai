import { useQuery } from "@tanstack/react-query";
import { ArrowRight, BarChart3, Briefcase, CalendarDays, Layers } from "lucide-react";
import { Link } from "react-router-dom";
import { useSession } from "../auth/session";
import { Alert, Spinner } from "../components/ui";
import { errorMessage } from "../services/api";
import { dashboard, jobs } from "../services/endpoints";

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
  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: dashboard.stats,
    refetchInterval: 5000,
  });
  const forYou = useQuery({
    queryKey: ["jobs", "for-you", "dashboard"],
    queryFn: () => jobs.forYou({ page: 1, page_size: 3, sort: "score" }),
    retry: false,
  });

  if (isLoading) return <Spinner />;
  if (error || !data) return <Alert kind="error">{errorMessage(error)}</Alert>;

  const firstName = user?.first_name?.trim() || "there";
  const hour = new Date().getHours();
  const matchedJobs = data.usage.jobs_discovered ?? 0;
  const applications = data.total_applied ?? data.usage.applications.used ?? 0;
  const interviews = data.mock_interviews?.total ?? 0;
  const profileScore =
    data.mock_interviews?.average_score != null
      ? Math.round(data.mock_interviews.average_score)
      : data.success_rate != null
        ? Math.round(data.success_rate * 100)
        : null;

  const applied = data.applications_by_status.applied ?? data.total_applied ?? 0;
  const shortlisted = data.applications_by_status.queued ?? 0;
  const interviewCount = data.applications_by_status.running ?? interviews;

  const recommended = forYou.data?.items ?? [];

  return (
    <div className="ax-dash">
      {data.usage.limit_reached ? (
        <div className="mb-4">
          <Alert kind="info">
            You&apos;ve used all applications this month.{" "}
            <Link to="/app/billing" className="font-medium underline">Upgrade for more</Link>.
          </Alert>
        </div>
      ) : null}

      <div className="ax-dash-greeting">
        <h1>
          {greetingForHour(hour)}, <span className="text-slate-900">{firstName}</span>
        </h1>
        <p>Ready to take the next step in your career?</p>
      </div>

      <div className="ax-dash-stats">
        <div className="ax-dash-stat">
          <span className="ax-dash-stat__icon is-blue" aria-hidden><Briefcase className="h-5 w-5" /></span>
          <div>
            <strong>{matchedJobs.toLocaleString()}</strong>
            <span>Matched Jobs</span>
          </div>
        </div>
        <div className="ax-dash-stat">
          <span className="ax-dash-stat__icon is-violet" aria-hidden><Layers className="h-5 w-5" /></span>
          <div>
            <strong>{applications.toLocaleString()}</strong>
            <span>Applications</span>
          </div>
        </div>
        <div className="ax-dash-stat">
          <span className="ax-dash-stat__icon is-cyan" aria-hidden><CalendarDays className="h-5 w-5" /></span>
          <div>
            <strong>{interviews.toLocaleString()}</strong>
            <span>Interviews</span>
          </div>
        </div>
        <div className="ax-dash-stat">
          <span className="ax-dash-stat__icon is-green" aria-hidden><BarChart3 className="h-5 w-5" /></span>
          <div>
            <strong>{profileScore == null ? "—" : `${profileScore}%`}</strong>
            <span>Profile Score</span>
          </div>
        </div>
      </div>

      <section className="ax-dash-hero">
        <h2>
          Your next <em>opportunity</em> awaits
        </h2>
        <Link to="/app/jobs" className="ax-dash-hero__cta">
          Explore matches <ArrowRight className="h-4 w-4" aria-hidden />
        </Link>
      </section>

      <div className="ax-dash-grid">
        <section className="ax-dash-panel">
          <div className="ax-dash-panel__head">
            <h3>Recommended jobs for you</h3>
            <Link to="/app/jobs">View all</Link>
          </div>
          {recommended.length === 0 ? (
            <p className="text-sm text-slate-500">
              Matched roles will appear here after job search.{" "}
              <Link to="/app/job-setup" className="font-medium text-brand-600 underline">Set preferences</Link>
            </p>
          ) : (
            recommended.map((job) => (
              <div key={job.id} className="ax-dash-job">
                <span className="ax-dash-job__logo" aria-hidden>{companyInitial(job.company)}</span>
                <div className="ax-dash-job__body">
                  <strong>{job.title}</strong>
                  <span>
                    {job.company}
                    {job.location ? ` · ${job.location}` : ""}
                  </span>
                </div>
                {job.score != null ? (
                  <span className="ax-dash-job__match">{Math.round(job.score)}% Match</span>
                ) : null}
                <Link to={`/app/jobs`} className="ax-dash-job__view" state={{ jobId: job.id }}>
                  View job
                </Link>
              </div>
            ))
          )}
        </section>

        <section className="ax-dash-panel">
          <div className="ax-dash-panel__head">
            <h3>Application tracker</h3>
            <Link to="/app/applications">Open</Link>
          </div>
          <div className="ax-dash-tracker">
            <div className="ax-dash-tracker__item">
              <strong>{applied}</strong>
              <span>Applied</span>
            </div>
            <div className="ax-dash-tracker__item">
              <strong>{shortlisted}</strong>
              <span>Shortlisted</span>
            </div>
            <div className="ax-dash-tracker__item">
              <strong>{interviewCount}</strong>
              <span>Interview</span>
            </div>
          </div>
          <div className="ax-dash-drive">
            <strong>Keep your pipeline moving</strong>
            <span>
              {data.applied_today > 0
                ? `${data.applied_today} application${data.applied_today === 1 ? "" : "s"} today · ${data.usage.plan_name} plan`
                : `Start Auto Apply to grow your tracker · ${data.usage.plan_name} plan`}
            </span>
          </div>
        </section>
      </div>
    </div>
  );
}
