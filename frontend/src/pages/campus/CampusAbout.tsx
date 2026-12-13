import { Link, Navigate } from "react-router-dom";
import { Spinner } from "../../components/ui";
import { useCampusSite } from "../../lib/useCampusSite";
import type { CampusPublic } from "../../types";
import { CampusPublicShell } from "./campusLayouts";
import { useCampusSeo } from "./useCampusSeo";

function splitParagraphs(text: string): string[] {
  return text
    .split(/\n\s*\n/)
    .map((part) => part.trim())
    .filter(Boolean);
}

function AboutContent({ campus }: { campus: CampusPublic }) {
  const siteName = campus.display_name || campus.name;
  const title = (campus.about_title || "").trim() || `About ${siteName}`;
  const eyebrow = (campus.about_eyebrow || "").trim() || "About us";
  const body = (campus.about_body || "").trim();
  const mission = (campus.about_mission || "").trim();
  const vision = (campus.about_vision || "").trim();
  const image = (campus.about_image || "").trim() || "/institute-hero.jpg";
  const highlightsTitle = (campus.about_highlights_title || "").trim() || "What sets us apart";
  const highlights = campus.about_highlights || [];
  const stats = (campus.about_stats || []).filter((row) => (row.value || "").trim() || (row.label || "").trim());
  const storyTitle = (campus.about_story_title || "").trim();
  const storyBody = (campus.about_story_body || "").trim();
  const storyImage = (campus.about_story_image || "").trim();
  const ctaLabel = (campus.about_cta_label || "").trim();
  const ctaUrlRaw = (campus.about_cta_url || "").trim() || "/contact";
  const ctaExternal = /^https?:\/\//i.test(ctaUrlRaw);
  const ctaUrl = ctaExternal || ctaUrlRaw.startsWith("/") ? ctaUrlRaw : "/contact";
  const ctaBody = (campus.about_cta_body || "").trim();
  const bodyParagraphs = splitParagraphs(body);
  const storyParagraphs = splitParagraphs(storyBody);
  const ctaButtonClass =
    "inline-flex items-center justify-center rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-brand-800 hover:bg-brand-50";

  useCampusSeo({
    campus,
    title,
    description:
      body.slice(0, 160) ||
      `Learn about ${siteName} — training approach, mission, and how we prepare students for careers.`,
    image,
  });

  return (
    <CampusPublicShell campus={campus}>
      <main className="flex-1">
        <section className="relative overflow-hidden border-b border-slate-200/80 bg-gradient-to-br from-brand-50 via-white to-slate-50">
          <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-brand-100/50 blur-3xl" />
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-12 sm:px-6 sm:py-16 lg:grid-cols-[1.05fr_0.95fr] lg:items-center">
            <div className="min-w-0">
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">{eyebrow}</p>
              <h1 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl lg:text-[2.75rem] lg:leading-tight">
                {title}
              </h1>
              {bodyParagraphs.length ? (
                <div className="mt-5 max-w-2xl space-y-3 text-sm leading-7 text-slate-600 sm:text-base">
                  {bodyParagraphs.map((para) => (
                    <p key={para.slice(0, 40)} className="whitespace-pre-line">
                      {para}
                    </p>
                  ))}
                </div>
              ) : (
                <p className="mt-5 max-w-2xl text-sm leading-7 text-slate-600 sm:text-base">
                  {siteName} helps students build career-ready skills with practical training, interview
                  preparation, and placement support.
                </p>
              )}
              <div className="mt-7 flex flex-wrap gap-2.5">
                <Link
                  to="/courses"
                  className="inline-flex items-center justify-center rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"
                >
                  Explore courses
                </Link>
                <Link
                  to="/contact"
                  className="inline-flex items-center justify-center rounded-xl px-4 py-2.5 text-sm font-semibold text-brand-700 ring-1 ring-brand-200 hover:bg-white"
                >
                  Contact campus
                </Link>
              </div>
            </div>
            <div className="relative overflow-hidden rounded-[1.75rem] bg-slate-100 shadow-sm ring-1 ring-slate-200/80">
              <img src={image} alt="" className="aspect-[4/3] w-full object-cover sm:aspect-[5/4]" loading="eager" />
            </div>
          </div>
        </section>

        {stats.length ? (
          <section className="border-b border-slate-200/80 bg-white">
            <div className="mx-auto grid max-w-6xl gap-6 px-4 py-8 sm:grid-cols-2 sm:px-6 lg:grid-cols-4 lg:py-10">
              {stats.map((stat) => (
                <div key={`${stat.value}-${stat.label}`} className="text-center sm:text-left">
                  <p className="text-3xl font-semibold tracking-tight text-slate-900">{stat.value}</p>
                  <p className="mt-1 text-sm text-slate-500">{stat.label}</p>
                </div>
              ))}
            </div>
          </section>
        ) : null}

        {(storyTitle || storyBody || storyImage) ? (
          <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
            <div className="grid gap-8 lg:grid-cols-2 lg:items-center lg:gap-12">
              {storyImage ? (
                <div className="overflow-hidden rounded-3xl bg-slate-100 ring-1 ring-slate-200/80">
                  <img src={storyImage} alt="" className="aspect-[5/4] w-full object-cover" loading="lazy" />
                </div>
              ) : null}
              <div className={storyImage ? "" : "lg:col-span-2 lg:max-w-3xl"}>
                <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-700">Our story</p>
                <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
                  {storyTitle || `How ${siteName} works with students`}
                </h2>
                {storyParagraphs.length ? (
                  <div className="mt-4 space-y-3 text-sm leading-7 text-slate-600 sm:text-base">
                    {storyParagraphs.map((para) => (
                      <p key={para.slice(0, 40)} className="whitespace-pre-line">
                        {para}
                      </p>
                    ))}
                  </div>
                ) : null}
              </div>
            </div>
          </section>
        ) : null}

        {(mission || vision) ? (
          <section className="border-y border-slate-200/80 bg-slate-50">
            <div className="mx-auto grid max-w-6xl gap-5 px-4 py-12 sm:px-6 sm:py-16 md:grid-cols-2">
              {mission ? (
                <div className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
                  <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-50 text-sm font-semibold text-brand-700 ring-1 ring-brand-100">
                    M
                  </div>
                  <h2 className="mt-4 text-xl font-semibold tracking-tight text-slate-900">Mission</h2>
                  <p className="mt-3 text-sm leading-7 text-slate-600 whitespace-pre-line">{mission}</p>
                </div>
              ) : null}
              {vision ? (
                <div className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
                  <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-brand-50 text-sm font-semibold text-brand-700 ring-1 ring-brand-100">
                    V
                  </div>
                  <h2 className="mt-4 text-xl font-semibold tracking-tight text-slate-900">Vision</h2>
                  <p className="mt-3 text-sm leading-7 text-slate-600 whitespace-pre-line">{vision}</p>
                </div>
              ) : null}
            </div>
          </section>
        ) : null}

        {highlights.length > 0 ? (
          <section className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
            <div className="max-w-2xl">
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-700">Why us</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
                {highlightsTitle}
              </h2>
            </div>
            <ul className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {highlights.map((row, index) => (
                <li
                  key={`${row.title}-${row.body}-${index}`}
                  className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-6"
                >
                  <span className="text-xs font-semibold uppercase tracking-[0.14em] text-brand-700">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  {row.title ? <h3 className="mt-3 font-semibold text-slate-900">{row.title}</h3> : null}
                  {row.body ? <p className="mt-2 text-sm leading-6 text-slate-600">{row.body}</p> : null}
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        {(ctaLabel || ctaBody) ? (
          <section className="border-t border-slate-200/80 bg-gradient-to-br from-brand-600 to-brand-800">
            <div className="mx-auto flex max-w-6xl flex-col gap-5 px-4 py-12 sm:flex-row sm:items-center sm:justify-between sm:px-6 sm:py-14">
              <div className="max-w-xl">
                <h2 className="text-2xl font-semibold tracking-tight text-white">
                  {ctaLabel || "Ready to get started?"}
                </h2>
                {ctaBody ? <p className="mt-2 text-sm leading-7 text-brand-50/90">{ctaBody}</p> : null}
              </div>
              <div className="flex flex-wrap gap-2.5">
                {ctaExternal ? (
                  <a href={ctaUrl} className={ctaButtonClass}>
                    {ctaLabel || "Contact us"}
                  </a>
                ) : (
                  <Link to={ctaUrl} className={ctaButtonClass}>
                    {ctaLabel || "Contact us"}
                  </Link>
                )}
                <Link
                  to="/courses"
                  className="inline-flex items-center justify-center rounded-xl px-4 py-2.5 text-sm font-semibold text-white ring-1 ring-white/40 hover:bg-white/10"
                >
                  View courses
                </Link>
              </div>
            </div>
          </section>
        ) : null}
      </main>
    </CampusPublicShell>
  );
}

export function CampusAboutPage() {
  const campus = useCampusSite();
  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready") return <Navigate to="/" replace />;
  return <AboutContent campus={campus.campus} />;
}
