import { useQuery } from "@tanstack/react-query";
import { Link, Navigate, useLocation, useParams } from "react-router-dom";
import { Alert, Spinner } from "../../components/ui";
import { useCampusSite } from "../../lib/useCampusSite";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import { useCampusSeo } from "./useCampusSeo";
import { CampusPublicShell } from "./campusLayouts";

const TITLES: Record<string, string> = {
  privacy: "Privacy Policy",
  terms: "Terms of Use",
  refund: "Refund Policy",
};

const INTROS: Record<string, string> = {
  privacy: "How we collect, use, and protect personal information on this campus site.",
  terms: "Rules for using this website, student registration, and campus online services.",
  refund: "When and how course fee refunds are handled for programmes on this campus.",
};

function normalizeLegalKey(raw: string): string {
  const value = (raw || "").trim().toLowerCase();
  if (value === "refunds" || value === "refund-policy") return "refund";
  if (value === "privacy-policy") return "privacy";
  if (value === "terms-of-use" || value === "tos") return "terms";
  return value || "privacy";
}

export function CampusLegalPage() {
  const campus = useCampusSite();
  const { pageKey } = useParams();
  const loc = useLocation();
  const fromPath = loc.pathname.includes("refund")
    ? "refund"
    : loc.pathname.includes("terms")
      ? "terms"
      : loc.pathname.includes("privacy")
        ? "privacy"
        : "privacy";
  const key = normalizeLegalKey(pageKey || fromPath);
  const q = useQuery({
    queryKey: ["site", "campus-os", "legal", key],
    queryFn: () => institute.siteCampusOs.legal(key),
  });

  const readyCampus = campus.status === "ready" ? campus.campus : null;
  const siteName = readyCampus ? readyCampus.display_name || readyCampus.name : "Campus";
  const data = (q.data && typeof q.data === "object" ? q.data : null) as Record<string, unknown> | null;
  const hasBody = Boolean(String(data?.body_html || "").trim());
  const title = String(data?.title || TITLES[key] || "Legal");
  const intro = INTROS[key] || `Official legal information for ${siteName}.`;
  const effectiveOn = String(data?.effective_on || data?.last_reviewed_on || "").trim();
  const version = String(data?.version || "").trim();
  const contactEmail = String(data?.contact_email || readyCampus?.contact_email || readyCampus?.support_email || "").trim();

  useCampusSeo({
    campus: readyCampus || ({
      display_name: siteName,
      name: siteName,
      hostname: "",
      seo_title: "",
      tagline: intro,
      banner_url: "",
      logo_url: "",
    } as never),
    title: `${title} · ${siteName}`,
    description: String(data?.seo_description || intro),
  });

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready" || !readyCampus) return <Navigate to="/" replace />;

  const siblings = [
    { key: "privacy", label: "Privacy", to: "/legal/privacy" },
    { key: "terms", label: "Terms", to: "/legal/terms" },
    { key: "refund", label: "Refunds", to: "/legal/refund" },
  ];

  return (
    <CampusPublicShell campus={readyCampus}>
      <main className="flex-1">
        <section className="border-b border-slate-200/80 bg-gradient-to-br from-brand-50 via-white to-slate-50">
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Legal</p>
            <h1 className="mt-3 max-w-3xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
              {title}
            </h1>
            <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-600 sm:text-base">{intro}</p>
            <div className="mt-5 flex flex-wrap gap-3 text-xs text-slate-500">
              {effectiveOn ? <span className="rounded-full bg-white px-3 py-1 ring-1 ring-slate-200">Effective {effectiveOn}</span> : null}
              {version ? <span className="rounded-full bg-white px-3 py-1 ring-1 ring-slate-200">Version {version}</span> : null}
              <span className="rounded-full bg-white px-3 py-1 ring-1 ring-slate-200">{siteName}</span>
            </div>
            <nav className="mt-6 flex flex-wrap gap-2" aria-label="Legal pages">
              {siblings.map((item) => (
                <Link
                  key={item.key}
                  to={item.to}
                  className={
                    item.key === key
                      ? "rounded-full bg-brand-600 px-3.5 py-1.5 text-sm font-semibold text-white"
                      : "rounded-full bg-white px-3.5 py-1.5 text-sm font-semibold text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                  }
                  aria-current={item.key === key ? "page" : undefined}
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>
        </section>

        <section className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:px-6 sm:py-12 lg:grid-cols-[minmax(0,1fr)_16rem]">
          <article className="min-w-0 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
            {q.isLoading ? (
              <Spinner label="Loading policy" />
            ) : q.error ? (
              <Alert kind="error">{errorMessage(q.error)}</Alert>
            ) : !hasBody ? (
              <p className="text-sm text-slate-600">This page is not published yet.</p>
            ) : (
              <div
                className="prose prose-slate max-w-none prose-headings:scroll-mt-28 prose-headings:font-semibold prose-h2:mt-8 prose-h2:text-xl prose-p:leading-7 prose-li:leading-6 prose-a:text-brand-700"
                dangerouslySetInnerHTML={{ __html: String(data?.body_html || "") }}
              />
            )}
          </article>

          <aside className="space-y-4 lg:sticky lg:top-28 lg:self-start">
            <div className="rounded-2xl bg-slate-50 p-5 ring-1 ring-slate-200/80">
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-400">Questions?</p>
              <p className="mt-2 text-sm leading-6 text-slate-600">
                Reach the campus team about admissions, fees, or policy clarifications.
              </p>
              {contactEmail ? (
                <a
                  href={`mailto:${contactEmail}`}
                  className="mt-3 inline-flex break-all text-sm font-semibold text-brand-700 hover:underline"
                >
                  {contactEmail}
                </a>
              ) : null}
              <Link
                to="/contact"
                className="mt-4 inline-flex text-sm font-semibold text-slate-700 hover:text-brand-700 hover:underline"
              >
                Contact form →
              </Link>
            </div>
          </aside>
        </section>
      </main>
    </CampusPublicShell>
  );
}
