import { useQuery } from "@tanstack/react-query";
import { CalendarCheck, Gift } from "lucide-react";
import { Link } from "react-router-dom";
import { Alert, Badge, ButtonLink, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { formatDate, formatDateTime } from "../../lib/format";
import { errorMessage } from "../../services/api";
import { applications } from "../../services/endpoints";
import type { CandidateInterview, CandidateOffer, InterviewStatus, OfferStatus } from "../../types";

type Tone = "green" | "red" | "amber" | "blue" | "slate" | "brand";

const INTERVIEW_STATUS: Record<InterviewStatus, { label: string; tone: Tone }> = {
  scheduled: { label: "Scheduled", tone: "blue" },
  completed: { label: "Completed", tone: "green" },
  cancelled: { label: "Cancelled", tone: "slate" },
  no_show: { label: "No show", tone: "red" },
};

const INTERVIEW_MODE: Record<string, string> = {
  video: "Video call",
  phone: "Phone",
  onsite: "On-site",
  assessment: "Online assessment",
};

const OFFER_STATUS: Record<OfferStatus, { label: string; tone: Tone }> = {
  offered: { label: "Offered", tone: "blue" },
  negotiating: { label: "Negotiating", tone: "amber" },
  accepted: { label: "Accepted", tone: "green" },
  declined: { label: "Declined", tone: "red" },
  withdrawn: { label: "Withdrawn", tone: "slate" },
};

function PipelineLinks({ current }: { current: "interviews" | "offers" }) {
  return (
    <div className="flex flex-wrap gap-2">
      <ButtonLink to="/app/applications" variant="secondary">My Applications</ButtonLink>
      {current !== "interviews" ? (
        <ButtonLink to="/app/interview-schedules" variant="secondary">Interview schedules</ButtonLink>
      ) : null}
      {current !== "offers" ? (
        <ButtonLink to="/app/offers" variant="secondary">Offers</ButtonLink>
      ) : null}
    </div>
  );
}

export function InterviewSchedulesPage() {
  const list = useQuery({ queryKey: ["applications", "interviews"], queryFn: applications.interviews });
  const rows = list.data ?? [];

  return (
    <>
      <PageHeader
        title="Interview schedules"
        description="Rounds your career team recorded for you — dates, mode, and status in one place."
        actions={<PipelineLinks current="interviews" />}
      />
      {list.isLoading ? (
        <Spinner />
      ) : list.error ? (
        <Alert kind="error">{errorMessage(list.error)}</Alert>
      ) : rows.length === 0 ? (
        <EmptyState icon={<CalendarCheck className="h-8 w-8" aria-hidden />} title="Waiting for a schedule">
          <p>
            No interview is scheduled yet. When your career team books a round, it will appear here automatically.
            Keep your applications moving in{" "}
            <Link to="/app/applications" className="font-medium text-brand-700 underline">My Applications</Link>.
          </p>
        </EmptyState>
      ) : (
        <Card title={`Upcoming and past (${rows.length})`}>
          <ul className="divide-y divide-slate-100">
            {rows.map((row) => (
              <InterviewRow key={row.id} row={row} />
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}

function InterviewRow({ row }: { row: CandidateInterview }) {
  const status = INTERVIEW_STATUS[row.status] ?? { label: row.status, tone: "slate" as Tone };
  return (
    <li className="flex flex-wrap items-start justify-between gap-3 py-4 first:pt-0 last:pb-0">
      <div className="min-w-0">
        <p className="truncate text-sm font-semibold text-slate-900">{row.job_title || "Interview"}</p>
        <p className="mt-0.5 truncate text-xs text-slate-500">
          {[row.company, row.round_name, INTERVIEW_MODE[row.mode] ?? row.mode].filter(Boolean).join(" · ")}
        </p>
        {row.interviewer || row.location_or_link ? (
          <p className="mt-1 text-xs text-slate-500">
            {[row.interviewer ? `With ${row.interviewer}` : null, row.location_or_link].filter(Boolean).join(" · ")}
          </p>
        ) : null}
        {row.notes ? <p className="mt-2 text-sm text-slate-600">{row.notes}</p> : null}
      </div>
      <div className="flex shrink-0 flex-col items-end gap-1">
        <Badge tone={status.tone}>{status.label}</Badge>
        <span className="text-xs text-slate-400">{formatDateTime(row.scheduled_at)}</span>
      </div>
    </li>
  );
}

export function OffersPage() {
  const list = useQuery({ queryKey: ["applications", "offers"], queryFn: applications.offers });
  const rows = list.data ?? [];

  return (
    <>
      <PageHeader
        title="Offers"
        description="Employer offers tracked for your applications — compensation and decision status."
        actions={<PipelineLinks current="offers" />}
      />
      {list.isLoading ? (
        <Spinner />
      ) : list.error ? (
        <Alert kind="error">{errorMessage(list.error)}</Alert>
      ) : rows.length === 0 ? (
        <EmptyState icon={<Gift className="h-8 w-8" aria-hidden />} title="Waiting for an offer">
          <p>
            No offer has been recorded yet. When an employer makes one and your career team logs it, it will show up here.
            Track progress in{" "}
            <Link to="/app/applications" className="font-medium text-brand-700 underline">My Applications</Link>.
          </p>
        </EmptyState>
      ) : (
        <Card title={`Tracked offers (${rows.length})`}>
          <ul className="divide-y divide-slate-100">
            {rows.map((row) => (
              <OfferRow key={row.id} row={row} />
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}

function OfferRow({ row }: { row: CandidateOffer }) {
  const status = OFFER_STATUS[row.status] ?? { label: row.status, tone: "slate" as Tone };
  return (
    <li className="flex flex-wrap items-start justify-between gap-3 py-4 first:pt-0 last:pb-0">
      <div className="min-w-0">
        <p className="truncate text-sm font-semibold text-slate-900">{row.job_title || "Offer"}</p>
        <p className="mt-0.5 truncate text-xs text-slate-500">{row.company || "Company not set"}</p>
        {row.compensation ? <p className="mt-1 text-sm font-medium text-slate-800">{row.compensation}</p> : null}
        {row.notes ? <p className="mt-2 text-sm text-slate-600">{row.notes}</p> : null}
      </div>
      <div className="flex shrink-0 flex-col items-end gap-1 text-right">
        <Badge tone={status.tone}>{status.label}</Badge>
        <span className="text-xs text-slate-400">
          Offered {formatDate(row.offered_on)}
          {row.joining_on ? ` · Join ${formatDate(row.joining_on)}` : ""}
        </span>
      </div>
    </li>
  );
}
