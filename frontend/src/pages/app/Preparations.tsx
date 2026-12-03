import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Alert, EmptyState, PageHeader, Spinner, buttonClass } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { jobs, preparations, type CatalogueJob, type PreparationDetail } from "../../services/endpoints";

const fieldClass = "mt-1 w-full rounded border border-slate-300 px-2 py-1";

export function PreparationsPage() {
  const queryClient = useQueryClient();
  const [query, setQuery] = useState("");
  const [city, setCity] = useState("");
  const [skill, setSkill] = useState("");
  const [search, setSearch] = useState({ q: "", city: "", skill: "" });
  const [selected, setSelected] = useState("");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [changeNote, setChangeNote] = useState("");
  const list = useQuery({ queryKey: ["preparations"], queryFn: preparations.list });
  const catalogue = useQuery({ queryKey: ["job-catalogue", search], queryFn: () => jobs.catalogue({ ...search, page_size: 20 }) });
  const detail = useQuery({ queryKey: ["preparations", selected], queryFn: () => preparations.get(selected), enabled: Boolean(selected) });
  const history = useQuery({ queryKey: ["preparations", selected, "events"], queryFn: () => preparations.events(selected), enabled: Boolean(selected) });
  const job = useQuery({
    queryKey: ["catalogue-job", detail.data?.job_id],
    queryFn: () => jobs.catalogueJob(detail.data!.job_id),
    enabled: Boolean(detail.data?.job_id),
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["preparations"] });
  const run = useMutation({
    mutationFn: (action: () => Promise<PreparationDetail>) => action(),
    onSuccess: (row) => {
      setSelected(row.id);
      refresh();
    },
  });
  const items = list.data?.items ?? [];
  const current = detail.data;

  function chooseJob(item: CatalogueJob) {
    const existing = items.find((row) => row.job_id === item.id && !["cancelled", "rejected"].includes(row.status));
    if (existing) {
      setSelected(existing.id);
      return;
    }
    run.mutate(() => preparations.create(item.id));
  }

  if (list.isLoading) return <Spinner />;
  if (list.error) return <Alert kind="error">{errorMessage(list.error)}</Alert>;
  return (
    <>
      <PageHeader
        title="Application preparation"
        description="Choose one catalogue job, review the evidence-based package, and approve it for your assigned Internal Agent."
      />
      <Alert kind="info">Approving a package does not authorize submission to an employer. This workflow never submits an application.</Alert>
      <form className="mt-4 grid gap-3 sm:grid-cols-4" onSubmit={(event) => { event.preventDefault(); setSearch({ q: query, city, skill }); }}>
        <label className="text-sm">Job search<input className={fieldClass} value={query} onChange={(event) => setQuery(event.target.value)} /></label>
        <label className="text-sm">City<input className={fieldClass} value={city} onChange={(event) => setCity(event.target.value)} /></label>
        <label className="text-sm">Skill<input className={fieldClass} value={skill} onChange={(event) => setSkill(event.target.value)} /></label>
        <button className={`${buttonClass("secondary")} self-end`} type="submit">Search catalogue</button>
      </form>
      {catalogue.error ? <Alert kind="error">{errorMessage(catalogue.error)}</Alert> : null}
      <ul className="mt-4 divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
        {(catalogue.data?.items ?? []).map((item) => (
          <li key={item.id} className="flex items-center justify-between gap-3 px-4 py-3 text-sm">
            <span><strong>{item.title}</strong> · {item.company} · {item.city || item.location || "Location not stored"}</span>
            <button className={buttonClass("primary")} type="button" onClick={() => chooseJob(item)}>Use this job</button>
          </li>
        ))}
      </ul>
      {catalogue.data && catalogue.data.items.length === 0 ? <p className="mt-3 text-sm text-slate-500">No catalogue jobs match this search.</p> : null}
      <h2 className="mt-8 text-base font-semibold text-slate-900">Your preparations</h2>
      {items.length === 0 ? (
        <EmptyState title="No preparations"><p className="text-sm text-slate-500">Select a catalogue job to start one.</p></EmptyState>
      ) : (
        <ul className="mt-3 divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
          {items.map((item) => (
            <li key={item.id}>
              <button className="w-full px-4 py-3 text-left text-sm" type="button" onClick={() => setSelected(item.id)}>
                <span className="font-medium text-slate-900">{item.job_title || "Job"} · version {item.version}</span>
                <span className="block text-slate-500">{item.status.replaceAll("_", " ")} · candidate {item.candidate_approval_status} · reviewer {item.agent_approval_status} · not submitted</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {current ? (
        <section className="mt-6 space-y-4">
          <h2 className="text-base font-semibold text-slate-900">{job.data?.title || current.job_title} at {job.data?.company || current.job_company}</h2>
          <p className="text-sm text-slate-600">Status {current.status.replaceAll("_", " ")} · version {current.version}. Submission authorized: {current.submission_authorized ? "yes" : "no"}.</p>
          {job.data ? <p className="whitespace-pre-wrap text-sm text-slate-700">{job.data.description || "No job description is stored."}</p> : null}
          <p className="text-sm text-slate-600">{current.assessment?.decision_support}</p>
          <ul className="space-y-2 text-sm">
            {(current.assessment?.items ?? []).map((item) => (
              <li key={item.dimension} className="rounded border border-slate-200 p-3">
                <p className="font-medium">{item.dimension}: {item.result}</p>
                <p>Requirement: {item.requirement || "None stored"}</p>
                <p>Candidate information: {item.candidate_information || "None stored"}</p>
                <p>Missing: {item.missing_information || "None"}</p>
                <p>{item.explanation}</p>
                {item.manual_verification ? <p>Manual verification is required.</p> : null}
              </li>
            ))}
          </ul>
          <p className="text-sm">Missing information: {(current.missing_information ?? []).join(", ") || "None recorded"}</p>
          <div className="grid gap-4 lg:grid-cols-2">
            <article className="rounded border border-slate-200 p-3 text-sm">
              <h3 className="font-medium">Original resume</h3>
              <p>{current.original_resume ? `${current.original_resume.name} (${current.original_resume.filename})` : "No source resume is linked."}</p>
              <pre className="mt-2 whitespace-pre-wrap">{current.original_resume?.preview}</pre>
            </article>
            <article className="rounded border border-slate-200 p-3 text-sm">
              <h3 className="font-medium">Customized version {current.version}</h3>
              <p>{current.customized_resume?.original_preserved ? "Original file preserved." : "Original file status is not recorded."} Provider: {current.package?.provider || "not prepared"}. Live AI: {current.package?.ai_live ? "yes" : "no"}.</p>
              <pre className="mt-2 whitespace-pre-wrap">{current.customized_document?.text || current.customized_resume?.customized_text || "Not prepared yet."}</pre>
              {current.customized_document?.download_path ? <a className="mt-2 inline-block text-brand-700" href={current.customized_document.download_path}>Download customized PDF</a> : null}
              <p className="mt-2 text-slate-500">{current.customized_resume?.comparison}</p>
            </article>
          </div>
          <div className="space-y-2">
            {(current.answers ?? []).map((item) => (
              <label key={item.key} className="block text-sm">
                {item.question} {item.required ? "(required)" : "(optional)"} · {item.verification_status}
                <input className={fieldClass} value={answers[item.key] ?? item.answer} onChange={(event) => setAnswers({ ...answers, [item.key]: event.target.value })} />
              </label>
            ))}
          </div>
          {run.error ? <Alert kind="error">{errorMessage(run.error)}</Alert> : null}
          <div className="flex flex-wrap gap-2">
            <button className={buttonClass("secondary")} type="button" onClick={() => run.mutate(() => preparations.prepare(current.id))}>Prepare</button>
            <button className={buttonClass("secondary")} type="button" onClick={() => run.mutate(() => preparations.answers(current.id, (current.answers ?? []).map((item) => ({ key: item.key, answer: answers[item.key] ?? item.answer }))))}>Save answers</button>
            <button className={buttonClass("primary")} type="button" onClick={() => run.mutate(() => preparations.approve(current.id, list.data?.consent ?? "", current.version))}>Approve this version</button>
            <button className={buttonClass("secondary")} type="button" onClick={() => run.mutate(() => preparations.withdraw(current.id))}>Withdraw approval</button>
            <button className={buttonClass("secondary")} type="button" onClick={() => run.mutate(() => preparations.send(current.id))}>Send to Internal Agent</button>
          </div>
          <label className="block text-sm">Request changes
            <textarea className={fieldClass} value={changeNote} onChange={(event) => setChangeNote(event.target.value)} />
          </label>
          <button className={buttonClass("secondary")} type="button" onClick={() => run.mutate(() => preparations.changes(current.id, changeNote))}>Send change request</button>
          <h3 className="font-medium">Approval history</h3>
          <ul className="text-sm">
            {(current.approvals ?? []).map((item) => (
              <li key={item.id}>{item.role} version {item.version} · {item.withdrawn_at ? "withdrawn" : item.invalidated ? "invalidated by a later edit" : item.current ? "current" : "previous"}</li>
            ))}
          </ul>
          <h3 className="font-medium">Event history</h3>
          <ul className="text-sm">
            {(history.data ?? []).map((event) => (
              <li key={event.id}>{event.action}: {event.from_status} → {event.to_status}{event.detail.correction ? ` · correction: ${event.detail.correction}` : ""}</li>
            ))}
          </ul>
        </section>
      ) : null}
    </>
  );
}

export function AdminPreparationMonitorPage() {
  const { data, isLoading, error } = useQuery({ queryKey: ["admin", "preparations"], queryFn: preparations.adminOverview });
  if (isLoading) return <Spinner />;
  if (error) return <Alert kind="error">{errorMessage(error)}</Alert>;
  const counts = data?.counts ?? {};
  const metrics = [
    ["Total", data?.total ?? 0],
    ["Submitted", data?.submitted ?? 0],
    ["Failures", data?.failures ?? 0],
    ["Validation required", data?.validation_required ?? 0],
    ["Candidate review pending", data?.candidate_review_pending ?? 0],
    ["Agent review pending", data?.agent_review_pending ?? 0],
    ["Manual or AI unavailable", data?.manual_preparations ?? 0],
    ["Invalidated approvals", data?.invalidated_approvals ?? 0],
    ["Live AI results", data?.ai_live_results ?? 0],
  ];
  return (
    <>
      <PageHeader title="Preparation monitoring" description="Operational counts and recent audit events. Answers, documents, and internal notes are not included." />
      <ul className="grid gap-3 sm:grid-cols-3">
        {metrics.map(([label, value]) => (
          <li key={String(label)} className="rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm">
            <span className="block text-slate-500">{label}</span>
            <span className="text-lg font-semibold">{value}</span>
          </li>
        ))}
      </ul>
      <ul className="mt-4 divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
        {Object.entries(counts).map(([status, count]) => <li key={status} className="px-4 py-3 text-sm">{status}: {count}</li>)}
      </ul>
      <h2 className="mt-6 text-base font-semibold">Recent audit events</h2>
      <ul className="mt-2 text-sm">
        {(data?.recent_events ?? []).map((event) => (
          <li key={event.id}>{event.action}: {event.from_status} → {event.to_status}</li>
        ))}
      </ul>
    </>
  );
}
