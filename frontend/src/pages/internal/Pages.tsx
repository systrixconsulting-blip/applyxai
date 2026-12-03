import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, EmptyState, PageHeader, Spinner, buttonClass } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { staff } from "../../services/endpoints";

export function InternalDashboardPage() {
  const { data: me, isLoading, error } = useQuery({ queryKey: ["staff", "me"], queryFn: staff.me });
  if (isLoading) return <Spinner />;
  if (error) return <Alert kind="error">{errorMessage(error)}</Alert>;
  return (
    <>
      <PageHeader title="Internal Agent workspace" description="Scoped operational tasks for assigned candidates and CRM work." />
      <p className="text-sm text-slate-600">
        Role: <strong>{me?.role}</strong> · Permissions: {me?.permissions?.length ?? 0}
      </p>
    </>
  );
}

export function InternalCandidatesPage() {
  const { data, isLoading, error } = useQuery({ queryKey: ["staff", "candidates"], queryFn: staff.candidates });
  if (isLoading) return <Spinner />;
  if (error) return <Alert kind="error">{errorMessage(error)}</Alert>;
  const items = data ?? [];
  if (items.length === 0) {
    return (
      <>
        <PageHeader title="Assigned candidates" />
        <EmptyState title="No assignments"><p className="text-sm text-slate-500">Candidates appear here when an admin assigns them to you.</p></EmptyState>
      </>
    );
  }
  return (
    <>
      <PageHeader title="Assigned candidates" />
      <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
        {items.map((c) => (
          <li key={c.id} className="px-4 py-3 text-sm">
            <p className="font-medium text-slate-900">{[c.first_name, c.last_name].filter(Boolean).join(" ") || c.email}</p>
            <p className="text-slate-500">{c.email} · scope: {c.assignment_scope}</p>
          </li>
        ))}
      </ul>
    </>
  );
}

export function InternalPreparationsPage() {
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState("");
  const [correction, setCorrection] = useState("");
  const [internalNote, setInternalNote] = useState("");
  const queue = useQuery({ queryKey: ["staff", "preparations"], queryFn: staff.preparations });
  const detail = useQuery({ queryKey: ["staff", "preparations", selected], queryFn: () => staff.preparation(selected), enabled: Boolean(selected) });
  const history = useQuery({ queryKey: ["staff", "preparations", selected, "events"], queryFn: () => staff.preparationEvents(selected), enabled: Boolean(selected) });
  const decide = useMutation({
    mutationFn: (decision: "approve" | "changes" | "hold" | "reject") => staff.decide(selected, {
      decision, note: correction, internal_note: internalNote, expected_version: detail.data?.version ?? 0,
    }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["staff", "preparations"] }),
  });
  if (queue.isLoading) return <Spinner />;
  if (queue.error) return <Alert kind="error">{errorMessage(queue.error)}</Alert>;
  const items = queue.data ?? [];
  const current = detail.data;
  const original = current?.original_resume?.preview || "No original resume preview is stored.";
  const customized = current?.customized_resume?.customized_text || "No customized resume is stored.";
  return (
    <>
      <PageHeader title="Assigned application reviews" description="Review packages for assigned candidates. Approval does not submit an application." />
      <Alert kind="info">Approving this package does not submit it to an employer.</Alert>
      {items.length === 0 ? (
        <EmptyState title="No packages"><p className="text-sm text-slate-500">Packages appear after an assigned candidate sends one for review.</p></EmptyState>
      ) : (
        <ul className="mt-4 divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
          {items.map((item) => (
            <li key={item.id}>
              <button className="w-full px-4 py-3 text-left text-sm" type="button" onClick={() => setSelected(item.id)}>
                <span className="font-medium">{item.job_title || "Job"} · {item.job_company}</span>
                <span className="block text-slate-500">{item.status.replaceAll("_", " ")} · version {item.version} · candidate {item.candidate_approval_status}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {current ? (
        <section className="mt-6 space-y-4 text-sm">
          <h2 className="text-base font-semibold">{current.candidate_email} · {current.job_title} at {current.job_company}</h2>
          <p>Version {current.version}. Candidate approval {current.candidate_approval_status}. Agent approval {current.agent_approval_status}. Submitted: {current.submitted ? "yes" : "no"}.</p>
          <p>{current.assessment?.decision_support}</p>
          <ul className="space-y-2">
            {(current.assessment?.items ?? []).map((item) => (
              <li key={item.dimension} className="rounded border border-slate-200 p-3">
                <p className="font-medium">{item.dimension}: {item.result}</p>
                <p>Requirement: {item.requirement || "None stored"} · Candidate: {item.candidate_information || "None stored"}</p>
                <p>Missing: {item.missing_information || "None"} {item.manual_verification ? "· Manual verification required" : ""}</p>
                <p>{item.explanation}</p>
              </li>
            ))}
          </ul>
          <p>Unconfirmed required answers: {(current.unsupported ?? []).map((item) => item.question).join(", ") || "None"}</p>
          <div className="grid gap-4 lg:grid-cols-2">
            <article className="rounded border border-slate-200 p-3">
              <h3 className="font-medium">Original resume</h3>
              <p>{current.original_resume ? `${current.original_resume.name} (${current.original_resume.filename})` : "No source resume"}</p>
              <pre className="mt-2 whitespace-pre-wrap">{current.original_document?.text || original}</pre>
              {current.original_document?.download_path ? <a className="mt-2 inline-block text-brand-700" href={current.original_document.download_path}>Download original PDF</a> : null}
            </article>
            <article className="rounded border border-slate-200 p-3">
              <h3 className="font-medium">Customized resume</h3>
              <p>Provider {current.package?.provider || "not prepared"} · Live AI {current.package?.ai_live ? "yes" : "no"}</p>
              <pre className="mt-2 whitespace-pre-wrap">{current.customized_document?.text || customized}</pre>
              {current.customized_document?.download_path ? <a className="mt-2 inline-block text-brand-700" href={current.customized_document.download_path}>Download customized PDF</a> : null}
            </article>
          </div>
          <p>{current.customized_resume?.comparison}</p>
          <h3 className="font-medium">Answers</h3>
          <ul>{(current.answers ?? []).map((item) => <li key={item.key}>{item.question} — {item.answer || "unanswered"} · {item.verification_status}</li>)}</ul>
          <h3 className="font-medium">Version and approval history</h3>
          <ul>
            {(current.versions ?? []).map((item) => <li key={item.version}>Version {item.version} · {item.provider} · {item.current ? "current" : "previous"} · live AI {item.ai_live ? "yes" : "no"}</li>)}
            {(current.approvals ?? []).map((item) => <li key={item.id}>{item.role} approved version {item.version} · {item.invalidated ? "invalidated by a later edit" : item.current ? "current" : "not current"}</li>)}
          </ul>
          <label className="block">Correction for the candidate<textarea className="mt-1 w-full rounded border border-slate-300 px-2 py-1" value={correction} onChange={(event) => setCorrection(event.target.value)} /></label>
          <label className="block">Internal note<textarea className="mt-1 w-full rounded border border-slate-300 px-2 py-1" value={internalNote} onChange={(event) => setInternalNote(event.target.value)} /></label>
          {decide.error ? <Alert kind="error">{errorMessage(decide.error)}</Alert> : null}
          <div className="flex flex-wrap gap-2">
            <button className={buttonClass("primary")} type="button" onClick={() => decide.mutate("approve")}>Approve this version</button>
            <button className={buttonClass("secondary")} type="button" onClick={() => decide.mutate("changes")}>Request corrections</button>
            <button className={buttonClass("secondary")} type="button" onClick={() => decide.mutate("hold")}>Hold</button>
            <button className={buttonClass("secondary")} type="button" onClick={() => decide.mutate("reject")}>Reject</button>
          </div>
          <h3 className="font-medium">Review history</h3>
          <ul>{(history.data ?? []).map((event) => <li key={event.id}>{event.action}: {event.from_status} → {event.to_status}</li>)}</ul>
        </section>
      ) : null}
    </>
  );
}
