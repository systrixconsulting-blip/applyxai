import { Link, Navigate } from "react-router-dom";
import { Award, ShieldCheck } from "lucide-react";
import { Spinner } from "../../components/ui";
import { useCampusSite } from "../../lib/useCampusSite";
import type { CampusPublic } from "../../types";
import { CampusPublicShell } from "./campusLayouts";

function CertificationsContent({ campus }: { campus: CampusPublic }) {
  return (
    <CampusPublicShell campus={campus}>
      <main className="flex-1">
        <section className="border-b border-slate-200/80 bg-gradient-to-b from-brand-50 to-white">
          <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">Training</p>
            <h1 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
              Certifications
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-600 sm:text-base">
              {campus.display_name} issues completion certificates for eligible programmes.
              Employers and students can verify authenticity online.
            </p>
          </div>
        </section>

        <section className="mx-auto grid max-w-6xl gap-6 px-4 py-10 sm:px-6 sm:py-14 md:grid-cols-2">
          <div className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-7">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-700 ring-1 ring-brand-100">
              <Award className="h-5 w-5" aria-hidden />
            </span>
            <h2 className="mt-4 text-lg font-semibold text-slate-900">Course completion certificates</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Students who finish the required modules and assessments receive a certificate from the campus.
              Ask your trainer or placement desk for eligibility on your batch.
            </p>
            <Link to="/courses" className="mt-5 inline-flex text-sm font-medium text-brand-700 hover:text-brand-800">
              Browse courses
            </Link>
          </div>
          <div className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-7">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-700 ring-1 ring-brand-100">
              <ShieldCheck className="h-5 w-5" aria-hidden />
            </span>
            <h2 className="mt-4 text-lg font-semibold text-slate-900">Verify a certificate</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Enter the public certificate code to confirm it was issued by {campus.display_name}.
            </p>
            <Link
              to="/verify"
              className="mt-5 inline-flex items-center rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-brand-700"
            >
              Verify certificate
            </Link>
          </div>
        </section>
      </main>
    </CampusPublicShell>
  );
}

export function CampusCertificationsPage() {
  const campus = useCampusSite();
  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready") return <Navigate to="/" replace />;
  return <CertificationsContent campus={campus.campus} />;
}
