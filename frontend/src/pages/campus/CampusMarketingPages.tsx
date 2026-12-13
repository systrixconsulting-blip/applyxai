import type { ReactNode } from "react";
import { Link, Navigate } from "react-router-dom";
import { Building2, MapPin, Quote, Sparkles } from "lucide-react";
import { FeatureGlyph } from "../../features/marketing/LandingIcons";
import { EmptyState, Spinner } from "../../components/ui";
import { useCampusSite } from "../../lib/useCampusSite";
import type { CampusPublic } from "../../types";
import { CampusPublicShell } from "./campusLayouts";
import { useCampusSeo } from "./useCampusSeo";

function PageShell({
  campus,
  title,
  description,
  eyebrow,
  children,
}: {
  campus: CampusPublic;
  title: string;
  description: string;
  eyebrow: string;
  children: ReactNode;
}) {
  useCampusSeo({ campus, title, description });
  return (
    <CampusPublicShell campus={campus}>
      <main className="flex-1">
        <section className="border-b border-slate-200/80 bg-gradient-to-br from-brand-50 via-white to-slate-50">
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">{eyebrow}</p>
            <h1 className="mt-3 max-w-3xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
              {title}
            </h1>
            {description ? (
              <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-600 sm:text-base">{description}</p>
            ) : null}
          </div>
        </section>
        {children}
      </main>
    </CampusPublicShell>
  );
}

function BottomCta({ campus }: { campus: CampusPublic }) {
  const siteName = campus.display_name || campus.name;
  return (
    <section className="border-t border-slate-200/80 bg-slate-50">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-10 sm:flex-row sm:items-center sm:justify-between sm:px-6 sm:py-12">
        <div>
          <p className="text-lg font-semibold text-slate-900">Explore programmes at {siteName}</p>
          <p className="mt-1 text-sm text-slate-600">Browse courses or talk to the campus team about your next step.</p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <Link
            to="/courses"
            className="inline-flex items-center justify-center rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"
          >
            View courses
          </Link>
          <Link
            to="/contact"
            className="inline-flex items-center justify-center rounded-xl px-4 py-2.5 text-sm font-semibold text-brand-700 ring-1 ring-brand-200 hover:bg-white"
          >
            Contact us
          </Link>
        </div>
      </div>
    </section>
  );
}

function ContentBand({
  title,
  body,
  children,
}: {
  title: string;
  body?: string;
  children?: ReactNode;
}) {
  return (
    <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-12">
      <div className="max-w-2xl">
        <h2 className="text-2xl font-semibold tracking-tight text-slate-900">{title}</h2>
        {body ? <p className="mt-3 text-sm leading-7 text-slate-600 sm:text-base">{body}</p> : null}
      </div>
      {children}
    </section>
  );
}

function useReadyCampus() {
  const campus = useCampusSite();
  if (campus.status === "loading") {
    return {
      status: "loading" as const,
      node: (
        <div className="flex min-h-[50vh] items-center justify-center">
          <Spinner label="Loading" />
        </div>
      ),
    };
  }
  if (campus.status !== "ready") {
    return { status: "redirect" as const, node: <Navigate to="/" replace /> };
  }
  return { status: "ready" as const, campus: campus.campus };
}

export function CampusFeaturesPage() {
  const state = useReadyCampus();
  if (state.status !== "ready") return state.node;
  const campus = state.campus;
  const eyebrow = (campus.features_eyebrow || "").trim() || "Features";
  const title = (campus.features_title || "").trim() || `Features at ${campus.display_name}`;
  const body =
    (campus.features_body || "").trim() ||
    `Tools and workflows students use at ${campus.display_name} to prepare applications and interviews.`;
  const items = campus.features || [];

  return (
    <PageShell campus={campus} eyebrow={eyebrow} title={title} description={body}>
      <ContentBand
        title="Built for campus placement readiness"
        body="Every feature supports discovery, preparation, and follow-through — so students practice what recruiters actually evaluate."
      >
        {items.length ? (
          <ul className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((item, index) => (
              <li
                key={`${item.title}-${index}`}
                className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-6"
              >
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                  <FeatureGlyph kind={item.icon || "bot"} className="h-5 w-5" />
                </div>
                {item.title ? <h3 className="mt-4 text-lg font-semibold text-slate-900">{item.title}</h3> : null}
                {item.body ? <p className="mt-2 text-sm leading-6 text-slate-600">{item.body}</p> : null}
              </li>
            ))}
          </ul>
        ) : (
          <div className="mt-8">
            <EmptyState title="No features published" />
          </div>
        )}
      </ContentBand>
      <BottomCta campus={campus} />
    </PageShell>
  );
}

export function CampusHowPage() {
  const state = useReadyCampus();
  if (state.status !== "ready") return state.node;
  const campus = state.campus;
  const eyebrow = (campus.how_eyebrow || "").trim() || "Process";
  const title = (campus.how_title || "").trim() || `How ${campus.display_name} works`;
  const body =
    (campus.how_body || "").trim() ||
    `A clear path from enrolment to interview readiness at ${campus.display_name}.`;
  const steps = campus.how_steps || [];

  return (
    <PageShell campus={campus} eyebrow={eyebrow} title={title} description={body}>
      <ContentBand
        title="From enrolment to offer readiness"
        body="Follow a structured sequence: profile, learning, applications, and tracked progress with mentor feedback."
      >
        {steps.length ? (
          <ol className="mt-8 grid gap-5 sm:grid-cols-2">
            {steps.map((step, index) => (
              <li
                key={`${step.title}-${index}`}
                className="relative overflow-hidden rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-6"
              >
                <span className="text-xs font-semibold uppercase tracking-[0.14em] text-brand-700">
                  Step {String(index + 1).padStart(2, "0")}
                </span>
                <div className="mt-4 flex items-start gap-4">
                  {step.image ? (
                    <div className="h-14 w-14 shrink-0 overflow-hidden rounded-xl bg-slate-100 ring-1 ring-slate-200">
                      <img src={step.image} alt="" className="h-full w-full object-cover" loading="lazy" />
                    </div>
                  ) : (
                    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                      <FeatureGlyph kind={step.icon || "bot"} className="h-5 w-5" />
                    </div>
                  )}
                  <div className="min-w-0">
                    {step.title ? <h3 className="text-lg font-semibold text-slate-900">{step.title}</h3> : null}
                    {step.body ? <p className="mt-2 text-sm leading-6 text-slate-600">{step.body}</p> : null}
                  </div>
                </div>
              </li>
            ))}
          </ol>
        ) : (
          <div className="mt-8">
            <EmptyState title="No process steps published" />
          </div>
        )}
      </ContentBand>
      <BottomCta campus={campus} />
    </PageShell>
  );
}

export function CampusAdvantagesPage() {
  const state = useReadyCampus();
  if (state.status !== "ready") return state.node;
  const campus = state.campus;
  const title = (campus.advantages_title || "").trim() || `Why students choose ${campus.display_name}`;
  const description =
    (campus.advantages_body || "").trim() ||
    `See what makes training and placement support at ${campus.display_name} different.`;
  const items = (campus.advantages || []).filter((row) => (row.title || "").trim() || (row.body || "").trim());

  return (
    <PageShell campus={campus} eyebrow="Advantages" title={title} description={description}>
      <ContentBand title="What sets the campus experience apart">
        {items.length ? (
          <ul className="mt-8 grid gap-5 lg:grid-cols-3">
            {items.map((item, index) => (
              <li
                key={`${item.title}-${index}`}
                className="flex h-full flex-col overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200/80"
              >
                <div className="relative aspect-[16/10] bg-slate-100">
                  {item.image ? (
                    <img src={item.image} alt="" className="absolute inset-0 h-full w-full object-cover" loading="lazy" />
                  ) : (
                    <div className="absolute inset-0 flex items-center justify-center bg-gradient-to-br from-brand-50 to-slate-100">
                      <Sparkles className="h-8 w-8 text-brand-600" aria-hidden />
                    </div>
                  )}
                </div>
                <div className="flex flex-1 flex-col p-5 sm:p-6">
                  <span className="text-xs font-semibold uppercase tracking-[0.14em] text-brand-700">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  {item.title ? <h3 className="mt-2 text-lg font-semibold text-slate-900">{item.title}</h3> : null}
                  {item.body ? <p className="mt-2 text-sm leading-6 text-slate-600">{item.body}</p> : null}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <div className="mt-8">
            <EmptyState title="No advantages published" />
          </div>
        )}
      </ContentBand>
      <BottomCta campus={campus} />
    </PageShell>
  );
}

export function CampusInterviewsPage() {
  const state = useReadyCampus();
  if (state.status !== "ready") return state.node;
  const campus = state.campus;
  const eyebrow = (campus.interview_eyebrow || "").trim() || "Interview Prep";
  const title = (campus.interview_title || "").trim() || `Interview prep at ${campus.display_name}`;
  const body =
    (campus.interview_body || "").trim() ||
    `Practice before campus drives, then get live support when real interviews begin.`;
  const image = (campus.interview_image || "").trim();
  const mockTitle = (campus.interview_mock_title || "").trim() || "Mock interviews";
  const mockBody = (campus.interview_mock_body || "").trim();
  const mockPoints = campus.interview_mock_points || [];
  const liveTitle = (campus.interview_live_title || "").trim() || "Live interview coaching";
  const liveBody = (campus.interview_live_body || "").trim();
  const livePoints = campus.interview_live_points || [];
  const highlights = campus.interview_highlights || [];

  return (
    <PageShell campus={campus} eyebrow={eyebrow} title={title} description={body}>
      {image ? (
        <section className="mx-auto max-w-6xl px-4 pt-10 sm:px-6 sm:pt-12">
          <div className="overflow-hidden rounded-3xl bg-slate-100 ring-1 ring-slate-200/80">
            <img src={image} alt="" className="aspect-[16/8] w-full object-cover" loading="eager" />
          </div>
        </section>
      ) : null}

      {highlights.length ? (
        <section className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
          <ul className="grid gap-3 sm:grid-cols-3">
            {highlights.map((row, index) => (
              <li key={`${row.label}-${index}`} className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80">
                {row.label ? (
                  <p className="text-xs font-semibold uppercase tracking-[0.14em] text-brand-700">{row.label}</p>
                ) : null}
                {row.text ? <p className="mt-2 text-sm leading-6 text-slate-600">{row.text}</p> : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="mx-auto grid max-w-6xl gap-5 px-4 py-6 sm:px-6 sm:py-10 lg:grid-cols-2">
        <article className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-7">
          <h2 className="text-xl font-semibold text-slate-900">{mockTitle}</h2>
          {mockBody ? <p className="mt-3 text-sm leading-7 text-slate-600">{mockBody}</p> : null}
          {mockPoints.length ? (
            <ul className="mt-5 space-y-2.5">
              {mockPoints.map((point) => (
                <li key={point} className="flex gap-2 text-sm text-slate-600">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-600" aria-hidden />
                  <span>{point}</span>
                </li>
              ))}
            </ul>
          ) : null}
        </article>
        <article className="rounded-2xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-7">
          <h2 className="text-xl font-semibold text-slate-900">{liveTitle}</h2>
          {liveBody ? <p className="mt-3 text-sm leading-7 text-slate-600">{liveBody}</p> : null}
          {livePoints.length ? (
            <ul className="mt-5 space-y-2.5">
              {livePoints.map((point) => (
                <li key={point} className="flex gap-2 text-sm text-slate-600">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-600" aria-hidden />
                  <span>{point}</span>
                </li>
              ))}
            </ul>
          ) : null}
        </article>
      </section>
      <BottomCta campus={campus} />
    </PageShell>
  );
}

export function CampusPlacementsPage() {
  const state = useReadyCampus();
  if (state.status !== "ready") return state.node;
  const campus = state.campus;
  const title = (campus.placements_title || "").trim() || `Placements at ${campus.display_name}`;
  const description =
    (campus.placements_intro || "").trim() ||
    `Recent student outcomes from ${campus.display_name} — roles, companies, and packages.`;
  const items = campus.placements || [];

  return (
    <PageShell campus={campus} eyebrow="Placements" title={title} description={description}>
      <ContentBand
        title="Recent campus outcomes"
        body="Students who completed training and landed roles through campus placement support."
      >
        {items.length ? (
          <ul className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((row, index) => {
              const name = (row.name || "").trim() || "Student";
              const photo = (row.photo || "").trim();
              const company = (row.company || "").trim();
              const location = (row.location || "").trim();
              const packageLabel = (row.package || "").trim();
              const designation = (row.designation || "").trim();
              return (
                <li
                  key={`${name}-${company}-${index}`}
                  className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200/80"
                >
                  <div className="relative aspect-[16/11] bg-slate-100">
                    {photo ? (
                      <img src={photo} alt="" className="absolute inset-0 h-full w-full object-cover" loading="lazy" />
                    ) : (
                      <div className="absolute inset-0 flex items-center justify-center bg-gradient-to-br from-brand-50 to-slate-100 text-2xl font-semibold text-brand-800">
                        {name.slice(0, 1)}
                      </div>
                    )}
                    {packageLabel ? (
                      <span className="absolute bottom-3 left-3 rounded-md bg-white/95 px-2.5 py-1 text-xs font-semibold text-slate-800">
                        {packageLabel}
                      </span>
                    ) : null}
                  </div>
                  <div className="p-5">
                    <h3 className="text-lg font-semibold text-slate-900">{name}</h3>
                    {designation ? <p className="mt-1 text-sm font-medium text-brand-700">{designation}</p> : null}
                    <ul className="mt-3 space-y-1.5 text-sm text-slate-600">
                      {company ? (
                        <li className="flex items-center gap-2">
                          <Building2 className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                          <span>{company}</span>
                        </li>
                      ) : null}
                      {location ? (
                        <li className="flex items-center gap-2">
                          <MapPin className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                          <span>{location}</span>
                        </li>
                      ) : null}
                    </ul>
                  </div>
                </li>
              );
            })}
          </ul>
        ) : (
          <div className="mt-8">
            <EmptyState title="No placements published" />
          </div>
        )}
      </ContentBand>
      <BottomCta campus={campus} />
    </PageShell>
  );
}

export function CampusTestimonialsPage() {
  const state = useReadyCampus();
  if (state.status !== "ready") return state.node;
  const campus = state.campus;
  const title = (campus.reviews_title || "").trim() || `Testimonials · ${campus.display_name}`;
  const description =
    (campus.reviews_intro || "").trim() ||
    `What students say about learning, projects, and placement support at ${campus.display_name}.`;
  const items = campus.reviews || [];

  return (
    <PageShell campus={campus} eyebrow="Testimonials" title={title} description={description}>
      <ContentBand
        title="Student voices"
        body="Feedback from recent batches on mentoring, projects, interviews, and placement support."
      >
        {items.length ? (
          <ul className="mt-8 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {items.map((row, index) => {
              const quote = (row.quote || "").trim();
              const name = (row.name || "").trim() || "Student";
              const detail = (row.detail || "").trim();
              const photo = (row.photo || "").trim();
              return (
                <li
                  key={`${name}-${index}`}
                  className="flex h-full flex-col rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-6"
                >
                  <Quote className="h-5 w-5 text-brand-600" aria-hidden />
                  {quote ? <p className="mt-4 flex-1 text-sm leading-7 text-slate-700">“{quote}”</p> : null}
                  <div className="mt-5 flex items-center gap-3 border-t border-slate-100 pt-4">
                    <div className="h-11 w-11 overflow-hidden rounded-full bg-slate-100 ring-1 ring-slate-200">
                      {photo ? (
                        <img src={photo} alt="" className="h-full w-full object-cover" loading="lazy" />
                      ) : (
                        <div className="flex h-full w-full items-center justify-center text-sm font-semibold text-brand-800">
                          {name.slice(0, 1)}
                        </div>
                      )}
                    </div>
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-slate-900">{name}</p>
                      {detail ? <p className="truncate text-xs text-slate-500">{detail}</p> : null}
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        ) : (
          <div className="mt-8">
            <EmptyState title="No testimonials published" />
          </div>
        )}
      </ContentBand>
      <BottomCta campus={campus} />
    </PageShell>
  );
}
