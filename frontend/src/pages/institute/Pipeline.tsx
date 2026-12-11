import { useQuery } from "@tanstack/react-query";
import { Briefcase, CalendarCheck, FileText, Send, Trophy, Users } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Modal } from "../../components/Modal";
import { Alert, Badge, Button, ButtonLink, Card, EmptyState, PageHeader, Spinner, StatCard } from "../../components/ui";
import { formatDate } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import { prettyStatus } from "./campusUi";

type PlacementRow = { role: string; company: string; student: string; year: string };

const APPLICATION_STATUS_TONE: Record<string, "green" | "red" | "amber" | "blue" | "slate" | "brand"> = {
  applied: "green",
  external: "blue",
  failed: "red",
  skipped: "slate",
  discovered: "slate",
  queued: "amber",
  running: "brand",
  cancelled: "slate",
};

function useCampusPipeline() {
  const dashboard = useQuery({ queryKey: ["institute", "dashboard"], queryFn: institute.dashboard });
  const reports = useQuery({ queryKey: ["institute", "reports"], queryFn: institute.reports });
  return { dashboard, reports };
}

export function InstituteApplicationsPage() {
  const { dashboard, reports } = useCampusPipeline();
  const placement = reports.data?.placement;
  const recent = placement?.recent_applications ?? [];
  const byStatus = Object.entries(placement?.applications_by_status ?? {}).sort((a, b) => b[1] - a[1]);
  const applied = placement?.applied ?? dashboard.data?.activity?.applied ?? 0;
  const loading = dashboard.isLoading || reports.isLoading;
  const err = (dashboard.error && !dashboard.data ? dashboard.error : null)
    ?? (reports.error && !reports.data ? reports.error : null);

  return (
    <>
      <PageHeader
        title="Applications"
        description="Applications submitted for campus students across job runs."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/interviews" variant="secondary">Interviews</ButtonLink>
            <ButtonLink to="/institute/offers" variant="secondary">Offers</ButtonLink>
          </div>
        }
      />

      {loading ? <Spinner /> : err ? (
        <Alert kind="error">{errorMessage(err)}</Alert>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard icon={<Send className="h-4 w-4" aria-hidden />} label="Applied" value={applied.toLocaleString()} sub="Submitted applications" />
            <StatCard icon={<Users className="h-4 w-4" aria-hidden />} label="Students applied" value={(placement?.students_applied ?? 0).toLocaleString()} sub="With at least one application" />
            <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="Jobs found" value={(dashboard.data?.activity?.searched ?? 0).toLocaleString()} sub="Campus search matches" />
          </div>

          {byStatus.length > 0 ? (
            <Card title="By status">
              <div className="flex flex-wrap gap-2">
                {byStatus.map(([status, count]) => (
                  <Badge key={status} tone={APPLICATION_STATUS_TONE[status] ?? "slate"}>
                    {prettyStatus(status)} · {count.toLocaleString()}
                  </Badge>
                ))}
              </div>
            </Card>
          ) : null}

          <Card title="Recent applications" actions={<Link to="/institute/reports" className="text-sm font-medium text-brand-600">Full report</Link>}>
            {recent.length === 0 ? (
              <EmptyState icon={<FileText className="h-8 w-8" aria-hidden />} title="No applications yet">
                Applications appear here after campus students start Easy Apply runs.
              </EmptyState>
            ) : (
              <ul className="divide-y divide-slate-100">
                {recent.map((row) => (
                  <li key={row.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-900">{row.job_title || "Untitled role"}</p>
                      <p className="mt-0.5 truncate text-xs text-slate-500">
                        {row.company || "Company not set"} · {row.student_name || row.student_email}
                      </p>
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-1">
                      <Badge tone={APPLICATION_STATUS_TONE[row.status] ?? "slate"}>{prettyStatus(row.status)}</Badge>
                      <span className="text-xs text-slate-400">{formatDate(row.applied_at ?? row.updated_at)}</span>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}
    </>
  );
}

export function InstituteInterviewsPage() {
  const { dashboard, reports } = useCampusPipeline();
  const interviews = dashboard.data?.placement_stats?.interviews ?? 0;
  const applications = dashboard.data?.placement_stats?.applications
    ?? reports.data?.placement?.applied
    ?? 0;
  const perStudent = reports.data?.placement?.per_student ?? [];
  const loading = dashboard.isLoading || reports.isLoading;
  const err = (dashboard.error && !dashboard.data ? dashboard.error : null)
    ?? (reports.error && !reports.data ? reports.error : null);

  return (
    <>
      <PageHeader
        title="Interviews"
        description="Interviews tracked for students on this campus roster."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/applications" variant="secondary">Applications</ButtonLink>
            <ButtonLink to="/institute/offers" variant="secondary">Offers</ButtonLink>
          </div>
        }
      />

      {loading ? <Spinner /> : err ? (
        <Alert kind="error">{errorMessage(err)}</Alert>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard icon={<CalendarCheck className="h-4 w-4" aria-hidden />} label="Interviews" value={interviews.toLocaleString()} sub="Tracked for campus students" />
            <StatCard icon={<Send className="h-4 w-4" aria-hidden />} label="Applications" value={applications.toLocaleString()} sub="In the placement funnel" />
            <StatCard icon={<Users className="h-4 w-4" aria-hidden />} label="Active students" value={(dashboard.data?.students ?? 0).toLocaleString()} sub="On campus roster" />
          </div>

          <Card title="Students" actions={<Link to="/institute/students" className="text-sm font-medium text-brand-600">Open roster</Link>}>
            {perStudent.length === 0 ? (
              <EmptyState icon={<CalendarCheck className="h-8 w-8" aria-hidden />} title="No interview activity yet">
                Interview records appear as staff track them on student profiles.
              </EmptyState>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[36rem] text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <th className="py-2 pr-3">Student</th>
                      <th className="py-2 pr-3">Applied</th>
                      <th className="py-2 pr-3">Searched</th>
                      <th className="py-2">Open profile</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {perStudent.map((row) => (
                      <tr key={row.assignment_id}>
                        <td className="py-3 pr-3">
                          <p className="font-medium text-slate-900">{row.name || row.email}</p>
                          {row.name ? <p className="text-xs text-slate-500">{row.email}</p> : null}
                        </td>
                        <td className="py-3 pr-3 tabular-nums text-slate-700">{row.applied.toLocaleString()}</td>
                        <td className="py-3 pr-3 tabular-nums text-slate-700">{row.searched.toLocaleString()}</td>
                        <td className="py-3">
                          <Link to={`/institute/students/${row.assignment_id}`} className="text-sm font-medium text-brand-600 hover:text-brand-800">
                            View
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}
    </>
  );
}

function recordedPlacementRows(settings: Record<string, unknown> | null | undefined): PlacementRow[] {
  if (!settings) return [];
  const pick = (key: string) => String(settings[key] ?? "").trim();
  return [1, 2, 3].map((n) => ({
    role: pick(`site_placement_${n}_role`),
    company: pick(`site_placement_${n}_company`),
    student: pick(`site_placement_${n}_student`),
    year: pick(`site_placement_${n}_year`),
  })).filter((row) => row.role || row.company || row.student || row.year);
}

function OfferLetterModal({
  row,
  instituteName,
  onClose,
}: {
  row: PlacementRow | null;
  instituteName: string;
  onClose: () => void;
}) {
  if (!row) return null;
  const student = row.student || "Student";
  const role = row.role || "the offered role";
  const company = row.company || "the employer";
  const year = row.year || "this year";
  return (
    <Modal
      open
      onClose={onClose}
      title="Offer letter"
      size="lg"
      footer={<Button variant="secondary" onClick={onClose}>Close</Button>}
    >
      <article className="space-y-4 rounded-lg bg-slate-50 p-5 text-sm leading-relaxed text-slate-800 ring-1 ring-slate-200">
        <header className="space-y-1 border-b border-slate-200 pb-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Recorded campus placement</p>
          <h3 className="text-base font-semibold text-slate-900">{role}{company ? ` · ${company}` : ""}</h3>
          <p className="text-xs text-slate-500">{[student, year].filter(Boolean).join(" · ")}</p>
        </header>
        <p>Dear {student},</p>
        <p>
          Congratulations. Based on your campus placement outcome recorded by{" "}
          {instituteName || "your institute"}, you have been placed as{" "}
          <strong className="font-semibold text-slate-900">{role}</strong>
          {company ? (
            <>
              {" "}at <strong className="font-semibold text-slate-900">{company}</strong>
            </>
          ) : null}
          {year ? <> for the {year} placement cycle</> : null}.
        </p>
        <p>
          Please keep this letter for your records and follow any joining instructions shared by the employer
          or your placement cell.
        </p>
        <p className="pt-2">
          Warm regards,
          <br />
          {instituteName || "Campus Placement Cell"}
        </p>
      </article>
    </Modal>
  );
}

export function InstituteOffersPage() {
  const { dashboard } = useCampusPipeline();
  const profile = useQuery({ queryKey: ["institute", "profile"], queryFn: institute.profile });
  const [letter, setLetter] = useState<PlacementRow | null>(null);
  const offers = dashboard.data?.placement_stats?.job_offers ?? 0;
  const interviews = dashboard.data?.placement_stats?.interviews ?? 0;
  const recorded = recordedPlacementRows(profile.data?.settings as Record<string, unknown> | undefined);
  const loading = dashboard.isLoading || profile.isLoading;
  const err = (dashboard.error && !dashboard.data ? dashboard.error : null)
    ?? (profile.error && !profile.data ? profile.error : null);
  const instituteName = String(profile.data?.name || "").trim();

  return (
    <>
      <PageHeader
        title="Offers"
        description="Job offers tracked for campus students, plus placements you recorded."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/applications" variant="secondary">Applications</ButtonLink>
            <ButtonLink to="/institute/placements" variant="secondary">Placements</ButtonLink>
          </div>
        }
      />

      {loading ? <Spinner /> : err ? (
        <Alert kind="error">{errorMessage(err)}</Alert>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard icon={<Trophy className="h-4 w-4" aria-hidden />} label="Offers" value={offers.toLocaleString()} sub="Tracked for campus students" />
            <StatCard icon={<CalendarCheck className="h-4 w-4" aria-hidden />} label="Interviews" value={interviews.toLocaleString()} sub="Upstream in the funnel" />
            <StatCard icon={<Briefcase className="h-4 w-4" aria-hidden />} label="Recorded placements" value={recorded.length.toLocaleString()} sub="On the public campus site" />
          </div>

          <Card
            title="Recorded placements"
            actions={<Link to="/institute/settings" className="text-sm font-medium text-brand-600">Add placement</Link>}
          >
            {recorded.length === 0 ? (
              <EmptyState icon={<Trophy className="h-8 w-8" aria-hidden />} title="No offers or placements yet">
                Tracked offers appear as staff record them. You can also add placement outcomes under Institute Settings.
              </EmptyState>
            ) : (
              <ul className="divide-y divide-slate-100">
                {recorded.map((row, index) => (
                  <li key={`${row.company}-${row.student}-${index}`} className="flex flex-wrap items-center justify-between gap-3 py-3">
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-slate-900">{row.role || "Role"}{row.company ? ` · ${row.company}` : ""}</p>
                      <p className="text-xs text-slate-500">{[row.student, row.year].filter(Boolean).join(" · ") || "Campus placement"}</p>
                    </div>
                    <div className="flex shrink-0 flex-wrap items-center gap-2">
                      <Badge tone="brand">{row.year || "Year not set"}</Badge>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => setLetter(row)}
                        aria-label={`View offer letter for ${row.student || row.role || "placement"}`}
                      >
                        <FileText className="h-3.5 w-3.5" aria-hidden /> View offer letter
                      </Button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}

      <OfferLetterModal row={letter} instituteName={instituteName} onClose={() => setLetter(null)} />
    </>
  );
}
