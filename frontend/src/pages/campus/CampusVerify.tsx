import { useQuery } from "@tanstack/react-query";
import { Award, BadgeCheck, Search, ShieldAlert, ShieldCheck } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import { Alert, Spinner } from "../../components/ui";
import { useCampusSite } from "../../lib/useCampusSite";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import { CampusPublicShell } from "./campusLayouts";

export function CampusVerifyPage() {
  const campus = useCampusSite();
  const { code: routeCode } = useParams();
  const [code, setCode] = useState(routeCode || "");
  const [lookup, setLookup] = useState(routeCode || "");

  useEffect(() => {
    if (routeCode) {
      setCode(routeCode);
      setLookup(routeCode);
    }
  }, [routeCode]);

  const q = useQuery({
    queryKey: ["campus-verify", lookup],
    queryFn: () => institute.siteCampusOs.verify(lookup),
    enabled: Boolean(lookup.trim()),
  });

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready") return <Navigate to="/" replace />;

  const campusName = campus.campus.display_name || "Campus";
  const valid = Boolean(q.data?.valid);
  const status = String(q.data?.status || "");
  const pdfUrl = lookup.trim()
    ? institute.siteCampusOs.certificatePdfUrl(lookup.trim())
    : "";

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    setLookup(code.trim());
  }

  return (
    <CampusPublicShell campus={campus.campus}>
      <main className="flex-1">
        <section className="relative overflow-hidden border-b border-slate-200/80 bg-gradient-to-b from-brand-50 via-white to-white">
          <div
            className="pointer-events-none absolute -right-16 top-0 h-56 w-56 rounded-full bg-brand-200/40 blur-3xl"
            aria-hidden
          />
          <div
            className="pointer-events-none absolute -left-10 bottom-0 h-40 w-40 rounded-full bg-brand-100/80 blur-3xl"
            aria-hidden
          />
          <div className="relative mx-auto max-w-3xl px-4 py-12 text-center sm:px-6 sm:py-16">
            <span className="mx-auto inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-white text-brand-700 shadow-sm ring-1 ring-brand-100">
              <ShieldCheck className="h-6 w-6" aria-hidden />
            </span>
            <p className="mt-4 text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">
              Certificate authenticity
            </p>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
              Verify certificate
            </h1>
            <p className="mx-auto mt-3 max-w-xl text-sm leading-7 text-slate-600 sm:text-base">
              Enter the public code printed on a {campusName} certificate to confirm it was issued by this campus.
            </p>
          </div>
        </section>

        <section className="mx-auto max-w-3xl px-4 py-10 sm:px-6 sm:py-12">
          <form
            onSubmit={onSubmit}
            className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-7"
          >
            <label htmlFor="certificate-code" className="block text-sm font-semibold text-slate-900">
              Certificate code
            </label>
            <p className="mt-1 text-xs text-slate-500">
              Codes look like <span className="font-medium text-slate-700">ABC-XXXX-XXXX</span>. Letters are case-insensitive.
            </p>
            <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-stretch">
              <div className="relative min-w-0 flex-1">
                <Search
                  className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
                  aria-hidden
                />
                <input
                  id="certificate-code"
                  value={code}
                  onChange={(e) => setCode(e.target.value)}
                  placeholder="Enter certificate code"
                  autoComplete="off"
                  spellCheck={false}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50/80 py-3 pl-10 pr-3 text-sm font-medium tracking-wide text-slate-900 outline-none ring-brand-500/30 transition placeholder:font-normal placeholder:tracking-normal placeholder:text-slate-400 focus:border-brand-300 focus:bg-white focus:ring-4"
                />
              </div>
              <button
                type="submit"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-brand-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-brand-700 disabled:opacity-60"
                disabled={!code.trim() || q.isFetching}
              >
                {q.isFetching ? "Checking…" : "Verify"}
              </button>
            </div>

            {q.isFetching ? (
              <div className="mt-6 flex justify-center">
                <Spinner label="Verifying" />
              </div>
            ) : null}

            {q.error ? (
              <div className="mt-5">
                <Alert kind="error">{errorMessage(q.error)}</Alert>
              </div>
            ) : null}

            {q.data && !q.isFetching ? (
              <div
                className={`mt-6 overflow-hidden rounded-2xl ring-1 ${
                  valid
                    ? "bg-gradient-to-br from-emerald-50 to-white ring-emerald-200/80"
                    : "bg-gradient-to-br from-rose-50 to-white ring-rose-200/80"
                }`}
              >
                <div className="flex items-start gap-3 border-b border-black/5 px-5 py-4 sm:px-6">
                  <span
                    className={`mt-0.5 inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                      valid
                        ? "bg-emerald-100 text-emerald-700"
                        : "bg-rose-100 text-rose-700"
                    }`}
                  >
                    {valid ? <BadgeCheck className="h-5 w-5" aria-hidden /> : <ShieldAlert className="h-5 w-5" aria-hidden />}
                  </span>
                  <div className="min-w-0">
                    <p className={`text-base font-semibold ${valid ? "text-emerald-900" : "text-rose-900"}`}>
                      {valid
                        ? "Valid certificate"
                        : status === "not_found"
                          ? "Certificate not found"
                          : status === "revoked"
                            ? "Certificate revoked"
                            : `Status: ${status || "Unknown"}`}
                    </p>
                    <p className="mt-0.5 text-sm text-slate-600">
                      {valid
                        ? `This certificate was issued by ${String(q.data.institute_name || campusName)}.`
                        : status === "revoked"
                          ? "This code exists but the certificate is no longer valid."
                          : "Check the code on the certificate and try again."}
                    </p>
                  </div>
                </div>

                {(q.data.student_name || q.data.course_title || q.data.issued_at || q.data.public_code) ? (
                  <dl className="grid gap-4 px-5 py-5 sm:grid-cols-2 sm:px-6">
                    {q.data.student_name ? (
                      <div>
                        <dt className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">Student</dt>
                        <dd className="mt-1 text-sm font-semibold text-slate-900">{String(q.data.student_name)}</dd>
                      </div>
                    ) : null}
                    {q.data.course_title ? (
                      <div>
                        <dt className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">Course</dt>
                        <dd className="mt-1 text-sm font-semibold text-slate-900">{String(q.data.course_title)}</dd>
                      </div>
                    ) : null}
                    {q.data.institute_name ? (
                      <div>
                        <dt className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">Institute</dt>
                        <dd className="mt-1 text-sm font-semibold text-slate-900">{String(q.data.institute_name)}</dd>
                      </div>
                    ) : null}
                    {q.data.issued_at ? (
                      <div>
                        <dt className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">Issued</dt>
                        <dd className="mt-1 text-sm font-semibold text-slate-900">
                          {String(q.data.issued_at).slice(0, 10)}
                        </dd>
                      </div>
                    ) : null}
                    {q.data.public_code ? (
                      <div className="sm:col-span-2">
                        <dt className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">Code</dt>
                        <dd className="mt-1 font-mono text-sm font-semibold tracking-wide text-slate-900">
                          {String(q.data.public_code)}
                        </dd>
                      </div>
                    ) : null}
                    {q.data.revoke_reason ? (
                      <div className="sm:col-span-2">
                        <dt className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">Reason</dt>
                        <dd className="mt-1 text-sm text-slate-700">{String(q.data.revoke_reason)}</dd>
                      </div>
                    ) : null}
                  </dl>
                ) : null}

                {valid && pdfUrl ? (
                  <div className="border-t border-black/5 px-5 py-4 sm:px-6">
                    <a
                      href={pdfUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-2 text-sm font-semibold text-brand-700 hover:underline"
                    >
                      <Award className="h-4 w-4" aria-hidden />
                      Download certificate PDF
                    </a>
                  </div>
                ) : null}
              </div>
            ) : null}
          </form>

          <div className="mt-8 grid gap-4 sm:grid-cols-2">
            <div className="rounded-2xl bg-white p-5 ring-1 ring-slate-200/80">
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-brand-700">For employers</p>
              <p className="mt-2 text-sm leading-6 text-slate-600">
                Use this page to confirm a candidate’s certificate before interviews or onboarding.
              </p>
            </div>
            <div className="rounded-2xl bg-white p-5 ring-1 ring-slate-200/80">
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-brand-700">For students</p>
              <p className="mt-2 text-sm leading-6 text-slate-600">
                Find your code on the certificate email or ask the campus desk if you need a reissue.
              </p>
              <Link to="/certifications" className="mt-3 inline-flex text-sm font-semibold text-brand-700 hover:underline">
                About certifications →
              </Link>
            </div>
          </div>
        </section>
      </main>
    </CampusPublicShell>
  );
}
