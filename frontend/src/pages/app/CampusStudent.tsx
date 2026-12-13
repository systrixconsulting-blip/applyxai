import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { TextInput } from "../../components/form";
import { useToast } from "../../components/Toast";
import { Alert, Button, Card, EmptyState, PageHeader, Spinner } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";

/** Managed-student views unlocked by Campus OS Learning modules. */
export function CampusStudentCoursesPage() {
  const q = useQuery({
    queryKey: ["me", "campus", "courses"],
    queryFn: () => institute.siteCampusOs.courses(),
  });
  return (
    <>
      <PageHeader title="My courses" description="Courses published by your training institute." />
      <Card>
        {q.isLoading ? <Spinner /> : q.error ? <Alert kind="error">{errorMessage(q.error)}</Alert> : !q.data?.items.length ? (
          <EmptyState title="No courses yet" />
        ) : (
          <ul className="divide-y text-sm">
            {q.data.items.map((c) => (
              <li key={String(c.id)} className="py-3">
                <p className="font-medium text-slate-900">{String(c.title)}</p>
                <p className="text-slate-500">{String(c.summary || "")}</p>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}

export function CampusStudentCertificatesPage() {
  const q = useQuery({
    queryKey: ["me", "campus", "certificates"],
    queryFn: () => institute.meCampus.certificates(),
  });
  return (
    <>
      <PageHeader title="Certificates" description="Issued by your institute. Download PDF or verify with the public code." />
      <Card>
        {q.isLoading ? <Spinner /> : q.error ? <Alert kind="error">{errorMessage(q.error)}</Alert> : !q.data?.items.length ? (
          <EmptyState title="No certificates yet">Ask your institute to issue one when you complete a course.</EmptyState>
        ) : (
          <ul className="divide-y text-sm">
            {q.data.items.map((c) => (
              <li key={String(c.id)} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div>
                  <p className="font-medium text-slate-900">{String(c.course_title)}</p>
                  <p className="text-slate-500">
                    {String(c.student_name)} · <code>{String(c.public_code)}</code>
                  </p>
                </div>
                <a
                  className="text-sm font-medium text-sky-700 hover:underline"
                  href={institute.siteCampusOs.certificatePdfUrl(String(c.public_code))}
                  target="_blank"
                  rel="noreferrer"
                >
                  Download PDF
                </a>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}

export function CampusStudentFeesPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["me", "campus", "fees"], queryFn: () => institute.meCampus.fees() });
  const pay = useMutation({
    mutationFn: (id: string) => institute.meCampus.feePayLink(id),
    onSuccess: (data) => {
      void qc.invalidateQueries({ queryKey: ["me", "campus", "fees"] });
      if (data.payment_url) {
        window.open(data.payment_url, "_blank", "noopener,noreferrer");
      } else {
        toast.success("Payment link created.");
      }
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <>
      <PageHeader title="Campus fees" description="Pay course fees via your institute gateway." />
      <Card>
        {q.isLoading ? <Spinner /> : q.error ? <Alert kind="error">{errorMessage(q.error)}</Alert> : !q.data?.items.length ? (
          <EmptyState title="No fees due" />
        ) : (
          <ul className="divide-y text-sm">
            {q.data.items.map((f) => (
              <li key={String(f.id)} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <span>
                  {String(f.label)} · {String(f.status)} · {(Number(f.amount_cents || 0) / 100).toFixed(2)} {String(f.currency || "INR")}
                </span>
                {f.status === "due" ? (
                  <Button size="sm" onClick={() => pay.mutate(String(f.id))} disabled={pay.isPending}>
                    Pay now
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}

export function CampusStudentLivePage() {
  const q = useQuery({
    queryKey: ["me", "campus", "live"],
    queryFn: () => institute.meCampus.liveClasses(),
  });
  return (
    <>
      <PageHeader title="Live classes" description="Join links from your institute." />
      <Card>
        {q.isLoading ? <Spinner /> : q.error ? <Alert kind="error">{errorMessage(q.error)}</Alert> : !q.data?.items.length ? (
          <EmptyState title="No live classes scheduled" />
        ) : (
          <ul className="divide-y text-sm">
            {q.data.items.map((c) => (
              <li key={String(c.id)} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <span>{String(c.title)} · {String(c.starts_at || "TBD")}</span>
                {c.join_url ? (
                  <a className="font-medium text-sky-700 hover:underline" href={String(c.join_url)} target="_blank" rel="noreferrer">
                    Join
                  </a>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}

export function CampusStudentTestsPage() {
  const toast = useToast();
  const qc = useQueryClient();
  const q = useQuery({
    queryKey: ["me", "campus", "assessments"],
    queryFn: () => institute.meCampus.assessments(),
  });
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const submit = useMutation({
    mutationFn: ({ id, answers }: { id: string; answers: Record<string, unknown> }) =>
      institute.meCampus.submitAttempt(id, answers),
    onSuccess: (res) => {
      void qc.invalidateQueries({ queryKey: ["me", "campus", "assessments"] });
      toast.success(`Score: ${String((res as { score_percent?: number }).score_percent ?? "—")}%`);
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <>
      <PageHeader title="Tests" description="Complete published assessments from your institute." />
      <Card>
        {q.isLoading ? <Spinner /> : q.error ? <Alert kind="error">{errorMessage(q.error)}</Alert> : !q.data?.items.length ? (
          <EmptyState title="No tests available" />
        ) : (
          <ul className="space-y-6">
            {q.data.items.map((a) => (
              <li key={String(a.id)} className="rounded-lg border border-slate-100 p-4">
                <p className="font-medium text-slate-900">{String(a.title)}</p>
                <p className="mb-3 text-sm text-slate-500">{String(a.instructions || "")}</p>
                <TextInput
                  label="Answers JSON (question_id → choice)"
                  value={drafts[String(a.id)] || "{}"}
                  onChange={(v) => setDrafts((d) => ({ ...d, [String(a.id)]: v }))}
                />
                <Button
                  className="mt-3"
                  size="sm"
                  onClick={() => {
                    try {
                      const answers = JSON.parse(drafts[String(a.id)] || "{}") as Record<string, unknown>;
                      submit.mutate({ id: String(a.id), answers });
                    } catch {
                      toast.error("Answers must be valid JSON");
                    }
                  }}
                  disabled={submit.isPending}
                >
                  Submit
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </>
  );
}
