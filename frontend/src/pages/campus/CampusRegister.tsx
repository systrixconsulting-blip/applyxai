import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { Navigate, useSearchParams } from "react-router-dom";
import { TextInput, TextArea } from "../../components/form";
import { useToast } from "../../components/Toast";
import { Alert, Button, EmptyState, Spinner } from "../../components/ui";
import { useCampusSite } from "../../lib/useCampusSite";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import { CampusPublicShell } from "./campusLayouts";

export function CampusCourseRegisterPage() {
  const campus = useCampusSite();
  const toast = useToast();
  const [params] = useSearchParams();
  const courses = useQuery({
    queryKey: ["site", "campus-os", "courses"],
    queryFn: () => institute.siteCampusOs.courses(),
  });
  const [courseId, setCourseId] = useState("");
  const [form, setForm] = useState({ name: "", email: "", phone: "", note: "" });
  useEffect(() => {
    const fromQuery = (params.get("course") || "").trim();
    if (fromQuery) setCourseId(fromQuery);
  }, [params]);

  const register = useMutation({
    mutationFn: () => institute.siteCampusOs.register({ course_id: courseId, ...form }),
    onSuccess: (data) => {
      toast.success(String((data as { message?: string }).message || "Registered."));
      const pay = (data as { payment?: { payment_url?: string } }).payment;
      if (pay?.payment_url) window.open(pay.payment_url, "_blank", "noopener,noreferrer");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready") return <Navigate to="/" replace />;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    register.mutate();
  }

  return (
    <CampusPublicShell campus={campus.campus}>
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-10 sm:px-6 sm:py-14">
        <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Admissions</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900">Course registration</h1>
        <p className="mt-2 text-sm leading-7 text-slate-600">
          Apply for a published campus course. The team will follow up on working days.
        </p>

        <form onSubmit={onSubmit} className="mt-8 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-7">
          {courses.isLoading ? (
            <Spinner />
          ) : courses.error ? (
            <Alert kind="error">{errorMessage(courses.error)}</Alert>
          ) : !courses.data?.items.length ? (
            <EmptyState title="No courses open" />
          ) : (
            <ul className="mb-5 divide-y divide-slate-100 text-sm">
              {courses.data.items.map((c) => (
                <li key={String(c.id)} className="flex items-center justify-between gap-2 py-2.5">
                  <span className="min-w-0">
                    <span className="font-medium text-slate-900">{String(c.title)}</span>
                    {Number(c.fee_cents || 0) > 0 ? (
                      <span className="text-slate-500"> · {(Number(c.fee_cents) / 100).toFixed(0)}</span>
                    ) : null}
                  </span>
                  <Button
                    type="button"
                    size="sm"
                    variant={courseId === String(c.id) ? undefined : "secondary"}
                    onClick={() => setCourseId(String(c.id))}
                  >
                    {courseId === String(c.id) ? "Selected" : "Select"}
                  </Button>
                </li>
              ))}
            </ul>
          )}
          <div className="grid gap-3 md:grid-cols-2">
            <TextInput label="Name" value={form.name} onChange={(v) => setForm((f) => ({ ...f, name: v }))} />
            <TextInput label="Email" value={form.email} onChange={(v) => setForm((f) => ({ ...f, email: v }))} />
            <TextInput label="Phone" value={form.phone} onChange={(v) => setForm((f) => ({ ...f, phone: v }))} />
            <TextArea label="Note" value={form.note} onChange={(v) => setForm((f) => ({ ...f, note: v }))} />
          </div>
          <Button
            type="submit"
            className="mt-5"
            disabled={register.isPending || !courseId || !form.email}
          >
            Submit registration
          </Button>
        </form>
      </main>
    </CampusPublicShell>
  );
}
