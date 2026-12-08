import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Badge, UserAvatar, cx } from "../../components/ui";
import { executions, staff, type ExecutionRequest, type PreparationDetail } from "../../services/endpoints";
import type { StaffCandidateRow } from "../../types";

export type Tone = "green" | "blue" | "amber" | "red" | "slate" | "brand";

// ----------------------------------------------------------------------------- data
export const staffKeys = {
  me: ["staff", "me"] as const,
  candidates: ["staff", "candidates"] as const,
  preparations: ["staff", "preparations"] as const,
  executions: ["staff-executions"] as const,
};

export function useStaffMe() {
  return useQuery({ queryKey: staffKeys.me, queryFn: staff.me });
}
export function useAssignedCandidates() {
  return useQuery({ queryKey: staffKeys.candidates, queryFn: staff.candidates });
}
export function usePreparationQueue() {
  return useQuery({ queryKey: staffKeys.preparations, queryFn: () => staff.preparations() });
}
export function useExecutionQueue(poll = false) {
  return useQuery({
    queryKey: staffKeys.executions, queryFn: executions.staffList, select: (d) => d.items,
    refetchInterval: poll ? 15_000 : false,
  });
}

export function can(permissions: string[] | undefined, code: string): boolean {
  return Boolean(permissions?.includes(code));
}

// ----------------------------------------------------------------------------- people
export function personName(p: { first_name?: string; last_name?: string; candidate_name?: string; email?: string; candidate_email?: string }): string {
  const named = p.candidate_name || [p.first_name, p.last_name].filter(Boolean).join(" ");
  return named || p.email || p.candidate_email || "Candidate";
}

export function PersonCell({ name, email, sub, inactive }: { name: string; email?: string; sub?: ReactNode; inactive?: boolean }) {
  return (
    <div className="flex min-w-0 items-center gap-3">
      <span className={cx(inactive && "opacity-50 grayscale")}><UserAvatar name={name} email={email} /></span>
      <div className="min-w-0">
        <p className="truncate font-medium text-slate-900">{name}</p>
        {email && email !== name && <p className="truncate text-sm text-slate-500">{email}</p>}
        {sub}
      </div>
    </div>
  );
}

export const SCOPE_LABELS: Record<string, string> = {
  support: "Support",
  placement: "Placement",
  billing_inquiry: "Billing enquiries",
};

export function scopeLabel(scope: string): string {
  return SCOPE_LABELS[scope] ?? (scope ? scope.replaceAll("_", " ") : "Assigned");
}

export function candidateSubline(c: StaffCandidateRow): string {
  return [c.current_title || c.headline, c.current_company].filter(Boolean).join(" · ");
}

// ----------------------------------------------------------------------------- review packages
const PREPARATION_STATUS: Record<string, { label: string; tone: Tone }> = {
  agent_review_pending: { label: "Awaiting your review", tone: "amber" },
  agent_approved: { label: "Approved", tone: "green" },
  agent_changes_requested: { label: "Corrections requested", tone: "blue" },
  candidate_changes_requested: { label: "Candidate editing", tone: "blue" },
  candidate_approved: { label: "Candidate approved", tone: "blue" },
  ready_for_candidate_review: { label: "With candidate", tone: "slate" },
  preparation_in_progress: { label: "Being prepared", tone: "slate" },
  validation_required: { label: "Needs candidate input", tone: "slate" },
  eligibility_check: { label: "Eligibility check", tone: "slate" },
  on_hold: { label: "On hold", tone: "amber" },
  rejected: { label: "Rejected", tone: "red" },
  cancelled: { label: "Cancelled", tone: "slate" },
};

export function preparationStatus(status: string): { label: string; tone: Tone } {
  return PREPARATION_STATUS[status] ?? { label: status.replaceAll("_", " "), tone: "slate" };
}

export function PreparationBadge({ status }: { status: string }) {
  const { label, tone } = preparationStatus(status);
  return <Badge tone={tone}>{label}</Badge>;
}

export const NEEDS_REVIEW = "agent_review_pending";

export function needsMyReview(p: PreparationDetail): boolean {
  return p.status === NEEDS_REVIEW;
}

// ----------------------------------------------------------------------------- executions
const EXECUTION_STATUS: Record<string, { label: string; tone: Tone }> = {
  awaiting_authorization: { label: "Awaiting authorization", tone: "blue" },
  authorized: { label: "Authorized", tone: "blue" },
  queued: { label: "Queued", tone: "blue" },
  claimed: { label: "Starting", tone: "blue" },
  browser_starting: { label: "Starting", tone: "blue" },
  context_created: { label: "Starting", tone: "blue" },
  preflight: { label: "Checking", tone: "blue" },
  navigating: { label: "Running", tone: "blue" },
  executing: { label: "Running", tone: "blue" },
  running: { label: "Running", tone: "blue" },
  resuming: { label: "Resuming", tone: "blue" },
  human_intervention_required: { label: "Needs a person", tone: "amber" },
  submission_pending_confirmation: { label: "Awaiting confirmation", tone: "amber" },
  outcome_uncertain: { label: "Outcome uncertain", tone: "amber" },
  submitted: { label: "Submitted", tone: "green" },
  submission_failed: { label: "Failed", tone: "red" },
  worker_lost: { label: "Worker lost", tone: "red" },
  blocked: { label: "Blocked", tone: "red" },
  expired: { label: "Expired", tone: "slate" },
  cancelled: { label: "Cancelled", tone: "slate" },
};

export function executionStatus(status: string): { label: string; tone: Tone } {
  return EXECUTION_STATUS[status] ?? { label: status.replaceAll("_", " "), tone: "slate" };
}

export function ExecutionBadge({ status }: { status: string }) {
  const { label, tone } = executionStatus(status);
  return <Badge tone={tone}>{label}</Badge>;
}

const CANCELLABLE = new Set([
  "awaiting_authorization", "authorized", "queued", "claimed", "browser_starting", "context_created", "preflight",
  "navigating", "executing", "running", "resuming", "human_intervention_required",
]);
const ACTIVE = new Set([
  ...CANCELLABLE, "submission_pending_confirmation",
]);

export const isCancellable = (e: ExecutionRequest) => CANCELLABLE.has(e.status) && !e.cancel_requested;
export const isActiveExecution = (e: ExecutionRequest) => ACTIVE.has(e.status);
export const needsPerson = (e: ExecutionRequest) => e.status === "human_intervention_required";

// ----------------------------------------------------------------------------- small UI
export function SectionTitle({ children, count }: { children: ReactNode; count?: number }) {
  return (
    <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-slate-500">
      {children}
      {count !== undefined && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">{count}</span>}
    </h2>
  );
}

export function Fact({ label, icon, children }: { label: string; icon?: ReactNode; children: ReactNode }) {
  return (
    <div>
      <dt className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-slate-500">
        {icon && <span className="text-slate-400">{icon}</span>}
        {label}
      </dt>
      <dd className="mt-1 text-sm text-slate-800">{children}</dd>
    </div>
  );
}

export function matchesQuery(parts: (string | undefined)[], q: string): boolean {
  const term = q.trim().toLowerCase();
  return !term || parts.some((p) => (p ?? "").toLowerCase().includes(term));
}
