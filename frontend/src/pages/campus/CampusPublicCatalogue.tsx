import { useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Briefcase,
  Building2,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock3,
  GraduationCap,
  Layers3,
  Search,
  UserRound,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState, type ReactNode } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import { Alert, EmptyState, Spinner, cx } from "../../components/ui";
import { sanitizeLegalHtml } from "../../lib/htmlContent";
import { useCampusSite } from "../../lib/useCampusSite";
import {
  blogExcerpt,
  blogPath,
  blogTitle,
  coursePath,
  courseSummary,
  courseTitle,
  formatBlogDate,
} from "../../lib/campusSiteHelpers";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";
import { CampusPublicShell } from "./campusLayouts";
import { useCampusSeo } from "./useCampusSeo";

function courseFeeLabel(course: Record<string, unknown>): string {
  const cents = Number(course.fee_cents || 0);
  if (!Number.isFinite(cents) || cents <= 0) return "";
  const amount = cents / 100;
  const currency = String(course.currency || "INR").toUpperCase();
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: currency.length === 3 ? currency : "INR",
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `${currency} ${amount.toLocaleString("en-IN")}`;
  }
}

function plainCourseBody(htmlOrText: string): string {
  const raw = htmlOrText.trim();
  if (!raw) return "";
  if (!/<[a-z][\s\S]*>/i.test(raw)) return raw;
  return raw.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
}

function useCatalogueItems(
  key: string,
  fetcher: () => Promise<{ items: Record<string, unknown>[] }>,
) {
  return useQuery({
    queryKey: ["site", "campus-os", key],
    queryFn: fetcher,
  });
}

export function CatalogueShell({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: ReactNode;
}) {
  const campus = useCampusSite();
  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready") return <Navigate to="/" replace />;
  const c = campus.campus;
  return (
    <CampusPublicShell campus={c}>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-6 sm:py-14">
        <h1 className="text-3xl font-semibold tracking-tight text-slate-900">{title}</h1>
        {description ? <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-600">{description}</p> : null}
        <div className="mt-8">{children}</div>
      </main>
    </CampusPublicShell>
  );
}

export function CampusCoursesPage() {
  const campus = useCampusSite();
  const q = useCatalogueItems("courses", () => institute.siteCampusOs.courses());
  const [category, setCategory] = useState("all");
  const items = q.data?.items ?? [];
  const readyCampus = campus.status === "ready" ? campus.campus : null;
  const siteName = readyCampus ? readyCampus.display_name || readyCampus.name : "Campus";
  const pageTitle = readyCampus
    ? (readyCampus.courses_title || "").trim() || "Courses"
    : "Courses";
  const pageIntro = readyCampus
    ? (readyCampus.courses_intro || "").trim() ||
      `Browse programmes at ${siteName} — projects, mentor feedback, and placement support.`
    : "Published programmes open for registration.";

  const categories = useMemo(() => {
    const set = new Set<string>();
    for (const course of items) {
      const value = String(course.category || "").trim();
      if (value) set.add(value);
    }
    return ["all", ...Array.from(set).sort((a, b) => a.localeCompare(b))];
  }, [items]);

  const filtered = useMemo(() => {
    if (category === "all") return items;
    return items.filter((course) => String(course.category || "").trim() === category);
  }, [items, category]);

  useCampusSeo({
    campus: readyCampus || ({
      display_name: siteName,
      name: siteName,
      hostname: "",
      seo_title: "",
      tagline: pageIntro,
      banner_url: "",
      logo_url: "",
    } as never),
    title: `${pageTitle} · ${siteName}`,
    description: pageIntro,
  });

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready" || !readyCampus) return <Navigate to="/" replace />;

  return (
    <CampusPublicShell campus={readyCampus}>
      <main className="flex-1">
        <section className="border-b border-slate-200/80 bg-gradient-to-br from-brand-50 via-white to-slate-50">
          <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Learning catalogue</p>
            <div className="mt-3 flex flex-wrap items-end justify-between gap-4">
              <div className="max-w-2xl">
                <h1 className="text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">{pageTitle}</h1>
                <p className="mt-3 text-sm leading-7 text-slate-600 sm:text-base">{pageIntro}</p>
              </div>
              <div className="rounded-2xl bg-white px-4 py-3 text-sm text-slate-600 shadow-sm ring-1 ring-slate-200/80">
                <p className="flex items-center gap-2 font-semibold text-slate-900">
                  <BookOpen className="h-4 w-4 text-brand-700" aria-hidden />
                  {items.length} programme{items.length === 1 ? "" : "s"}
                </p>
                <p className="mt-0.5 text-xs text-slate-500">Open for registration</p>
              </div>
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-10">
          {q.isLoading ? (
            <Spinner />
          ) : q.error ? (
            <Alert kind="error">{errorMessage(q.error)}</Alert>
          ) : !items.length ? (
            <EmptyState title="No published courses" />
          ) : (
            <div className="space-y-6">
              {categories.length > 1 ? (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="mr-1 inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">
                    <Layers3 className="h-3.5 w-3.5" aria-hidden />
                    Filter
                  </span>
                  {categories.map((value) => {
                    const active = category === value;
                    const label = value === "all" ? "All courses" : value;
                    return (
                      <button
                        key={value}
                        type="button"
                        onClick={() => setCategory(value)}
                        className={
                          active
                            ? "rounded-full bg-brand-600 px-3.5 py-1.5 text-sm font-semibold text-white"
                            : "rounded-full bg-white px-3.5 py-1.5 text-sm font-medium text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50"
                        }
                      >
                        {label}
                      </button>
                    );
                  })}
                </div>
              ) : null}

              {!filtered.length ? (
                <EmptyState title="No courses in this category" />
              ) : (
                <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                  {filtered.map((course) => {
                    const cover = String(course.cover_url || "").trim() || "/institute-hero.jpg";
                    const duration = String(course.duration_label || "").trim();
                    const level = String(course.level || "").trim();
                    const courseCategory = String(course.category || "").trim();
                    const fee = courseFeeLabel(course);
                    const summary = courseSummary(course);
                    const mode = String(
                      (course.details as { delivery?: { mode?: unknown } } | undefined)?.delivery?.mode ||
                        course.course_type ||
                        "",
                    ).trim();
                    return (
                      <li key={String(course.id)}>
                        <article className="group flex h-full flex-col overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200/80 transition hover:-translate-y-0.5 hover:shadow-md hover:ring-brand-200">
                          <Link to={coursePath(course)} className="relative block aspect-[16/10] overflow-hidden bg-slate-100">
                            <img
                              src={cover}
                              alt=""
                              className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.03]"
                              loading="lazy"
                            />
                            <div className="absolute inset-0 bg-gradient-to-t from-slate-950/45 via-transparent to-transparent" aria-hidden />
                            <div className="absolute bottom-3 left-3 flex flex-wrap gap-1.5">
                              {duration ? (
                                <span className="inline-flex items-center gap-1 rounded-md bg-white/95 px-2 py-0.5 text-[11px] font-semibold text-slate-800">
                                  <Clock3 className="h-3 w-3" aria-hidden />
                                  {duration}
                                </span>
                              ) : null}
                              {level ? (
                                <span className="rounded-md bg-brand-600/95 px-2 py-0.5 text-[11px] font-semibold text-white">
                                  {level}
                                </span>
                              ) : null}
                            </div>
                          </Link>

                          <div className="flex flex-1 flex-col p-5">
                            {courseCategory ? (
                              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-brand-700">
                                {courseCategory}
                              </p>
                            ) : null}
                            <h2 className="mt-1.5 text-lg font-semibold tracking-tight text-slate-900">
                              <Link to={coursePath(course)} className="hover:text-brand-800">
                                {courseTitle(course)}
                              </Link>
                            </h2>
                            {summary ? (
                              <p className="mt-2 line-clamp-2 flex-1 text-sm leading-6 text-slate-600">{summary}</p>
                            ) : (
                              <div className="flex-1" />
                            )}

                            <div className="mt-4 flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500">
                              {mode ? (
                                <span className="inline-flex items-center gap-1 capitalize">
                                  <GraduationCap className="h-3.5 w-3.5" aria-hidden />
                                  {mode}
                                </span>
                              ) : null}
                              {fee ? <span className="font-semibold text-slate-800">{fee}</span> : null}
                            </div>

                            <Link
                              to={coursePath(course)}
                              className="mt-4 inline-flex items-center justify-center gap-1.5 rounded-xl bg-brand-600 px-3.5 py-2.5 text-sm font-semibold text-white transition group-hover:bg-brand-700"
                            >
                              View course
                              <ArrowRight className="h-4 w-4 transition group-hover:translate-x-0.5" aria-hidden />
                            </Link>
                          </div>
                        </article>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          )}
        </section>
      </main>
    </CampusPublicShell>
  );
}

function asStringList(raw: unknown, limit = 0): string[] {
  if (!Array.isArray(raw)) return [];
  const items = raw.map((item) => String(item || "").trim()).filter(Boolean);
  return limit > 0 ? items.slice(0, limit) : items;
}

function courseDetailsOf(course: Record<string, unknown> | undefined): Record<string, unknown> {
  const details = course?.details;
  return details && typeof details === "object" ? (details as Record<string, unknown>) : {};
}

function ChipList({ items }: { items: string[] }) {
  if (!items.length) return null;
  return (
    <ul className="mt-3 flex flex-wrap gap-2">
      {items.map((item) => (
        <li
          key={item}
          className="rounded-full bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 ring-1 ring-slate-200"
        >
          {item}
        </li>
      ))}
    </ul>
  );
}

export function CampusCourseDetailPage() {
  const { slugOrId = "" } = useParams();
  const campus = useCampusSite();
  const q = useQuery({
    queryKey: ["site", "campus-os", "course", slugOrId],
    queryFn: () => institute.siteCampusOs.course(slugOrId),
    enabled: Boolean(slugOrId),
  });
  const trainersQ = useCatalogueItems("trainers", () => institute.siteCampusOs.trainers());

  const course = q.data;
  const details = courseDetailsOf(course);
  const delivery = (details.delivery && typeof details.delivery === "object"
    ? details.delivery
    : {}) as Record<string, unknown>;
  const eligibility = (details.eligibility && typeof details.eligibility === "object"
    ? details.eligibility
    : {}) as Record<string, unknown>;
  const curriculum = (details.curriculum && typeof details.curriculum === "object"
    ? details.curriculum
    : {}) as Record<string, unknown>;
  const career = (details.career && typeof details.career === "object"
    ? details.career
    : {}) as Record<string, unknown>;
  const certification = (details.certification && typeof details.certification === "object"
    ? details.certification
    : {}) as Record<string, unknown>;

  const title = course ? courseTitle(course) : "Course";
  const summary = course ? String(course.summary || "").trim() : "";
  const descriptionHtml = course ? sanitizeLegalHtml(String(course.description || "")) : "";
  const cover = course ? String(course.cover_url || "").trim() : "";
  const duration = course ? String(course.duration_label || "").trim() : "";
  const level = course ? String(course.level || "").trim() : "";
  const category = course ? String(course.category || "").trim() : "";
  const fee = course ? courseFeeLabel(course) : "";
  const courseCode = course ? String(course.course_code || "").trim() : "";
  const brochure = course ? String(course.brochure_pdf_url || "").trim() : "";
  const video = course ? String(course.video_url || "").trim() : "";
  const mode = String(delivery.training_mode || delivery.mode || course?.course_type || "").trim();
  const languages = asStringList(delivery.languages);
  const totalHours = String(delivery.total_hours || "").trim();
  const outcomes = asStringList(curriculum.learning_outcomes);
  const techSkills = asStringList(curriculum.technical_skills);
  const softSkills = asStringList(curriculum.soft_skills);
  const tools = asStringList(curriculum.tools);
  const languagesProg = asStringList(curriculum.programming_languages);
  const frameworks = asStringList(curriculum.frameworks);
  const assessmentMethods = asStringList(curriculum.assessment_methods);
  const modules = Array.isArray(curriculum.modules)
    ? curriculum.modules
        .map((row) => {
          if (!row || typeof row !== "object") return null;
          const item = row as Record<string, unknown>;
          return {
            name: String(item.name || "").trim(),
            description: String(item.description || "").trim(),
            duration: String(item.duration || "").trim(),
            topics: asStringList(item.topics),
          };
        })
        .filter((row): row is { name: string; description: string; duration: string; topics: string[] } =>
          Boolean(row && (row.name || row.description || row.topics.length)),
        )
    : [];
  const roles = asStringList(career.target_job_roles).length
    ? asStringList(career.target_job_roles)
    : asStringList(career.roles);
  const industries = asStringList(career.target_industries);
  const audience = asStringList(eligibility.target_audience);
  const qualifications = asStringList(eligibility.min_qualification);
  const prerequisites = asStringList(eligibility.prerequisite_skills);
  const highlights = asStringList(details.highlights);
  const includes = asStringList(details.includes);
  const trainerId = course ? String(course.trainer_id || "").trim() : "";
  const trainer = (trainersQ.data?.items || []).find((row) => String(row.id) === trainerId) || null;
  const siteName =
    campus.status === "ready" ? campus.campus.display_name || campus.campus.name : "Campus";

  useCampusSeo({
    campus:
      campus.status === "ready"
        ? campus.campus
        : ({
            display_name: siteName,
            name: siteName,
            hostname: "",
            seo_title: "",
            tagline: summary,
            banner_url: "",
            logo_url: "",
          } as never),
    title,
    description: summary || plainCourseBody(descriptionHtml).slice(0, 160),
    image: cover,
  });

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready") return <Navigate to="/" replace />;

  return (
    <CampusPublicShell campus={campus.campus}>
      <main className="flex-1">
        <section className="border-b border-slate-200/80 bg-gradient-to-br from-brand-50 via-white to-slate-50">
          <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-10">
            <Link to="/courses" className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline">
              <ArrowLeft className="h-4 w-4" aria-hidden />
              All courses
            </Link>
          </div>
        </section>

        {q.isLoading ? (
          <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
            <Spinner label="Loading course" />
          </div>
        ) : q.error ? (
          <div className="mx-auto max-w-6xl space-y-4 px-4 py-10 sm:px-6">
            <Alert kind="error">{errorMessage(q.error)}</Alert>
            <EmptyState title="Course not found" />
          </div>
        ) : !course ? (
          <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6">
            <EmptyState title="Course not found" />
          </div>
        ) : (
          <div className="mx-auto grid max-w-6xl gap-8 px-4 py-8 sm:px-6 sm:py-12 lg:grid-cols-[minmax(0,1fr)_320px] lg:items-start">
            <div className="min-w-0 space-y-8">
              <article className="overflow-hidden rounded-3xl bg-white shadow-sm ring-1 ring-slate-200/80">
                <div className="relative aspect-[16/9] overflow-hidden bg-slate-100">
                  <img src={cover || "/institute-hero.jpg"} alt="" className="h-full w-full object-cover" />
                  <div className="absolute inset-0 bg-gradient-to-t from-slate-950/50 to-transparent" aria-hidden />
                  <div className="absolute bottom-4 left-4 flex flex-wrap gap-2">
                    {duration ? (
                      <span className="rounded-full bg-white/95 px-3 py-1 text-xs font-semibold text-slate-800">{duration}</span>
                    ) : null}
                    {level ? (
                      <span className="rounded-full bg-brand-600/95 px-3 py-1 text-xs font-semibold text-white">{level}</span>
                    ) : null}
                    {mode ? (
                      <span className="rounded-full bg-slate-900/80 px-3 py-1 text-xs font-semibold capitalize text-white">
                        {mode}
                      </span>
                    ) : null}
                  </div>
                </div>
                <div className="p-6 sm:p-8">
                  {category ? (
                    <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-700">{category}</p>
                  ) : null}
                  <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">{title}</h1>
                  {summary ? <p className="mt-3 text-base leading-7 text-slate-600">{summary}</p> : null}
                  {highlights.length ? (
                    <ul className="mt-5 grid gap-2 sm:grid-cols-2">
                      {highlights.map((item) => (
                        <li key={item} className="flex gap-2 text-sm text-slate-700">
                          <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-600" aria-hidden />
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              </article>

              {descriptionHtml ? (
                <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
                  <h2 className="text-xl font-semibold tracking-tight text-slate-900">About this programme</h2>
                  <div
                    className="prose prose-slate mt-4 max-w-none text-sm leading-7 prose-headings:tracking-tight prose-a:text-brand-700"
                    dangerouslySetInnerHTML={{ __html: descriptionHtml }}
                  />
                </section>
              ) : null}

              {outcomes.length ? (
                <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
                  <h2 className="text-xl font-semibold tracking-tight text-slate-900">What you will learn</h2>
                  <ul className="mt-4 space-y-3">
                    {outcomes.map((item) => (
                      <li key={item} className="flex gap-3 text-sm leading-6 text-slate-700">
                        <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-brand-50 text-[11px] font-semibold text-brand-700 ring-1 ring-brand-100">
                          ✓
                        </span>
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}

              {modules.length ? (
                <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
                  <h2 className="text-xl font-semibold tracking-tight text-slate-900">Curriculum</h2>
                  <p className="mt-2 text-sm text-slate-600">Module-by-module path from foundations to placement readiness.</p>
                  <ol className="mt-6 space-y-4">
                    {modules.map((mod, index) => (
                      <li key={`${mod.name}-${index}`} className="rounded-2xl bg-slate-50 p-4 ring-1 ring-slate-200/70 sm:p-5">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <p className="text-xs font-semibold uppercase tracking-[0.14em] text-brand-700">
                              Module {String(index + 1).padStart(2, "0")}
                            </p>
                            <h3 className="mt-1 text-lg font-semibold text-slate-900">{mod.name || `Module ${index + 1}`}</h3>
                          </div>
                          {mod.duration ? <span className="text-xs font-medium text-slate-500">{mod.duration}</span> : null}
                        </div>
                        {mod.description ? <p className="mt-2 text-sm leading-6 text-slate-600">{mod.description}</p> : null}
                        {mod.topics.length ? (
                          <ul className="mt-3 grid gap-1.5 sm:grid-cols-2">
                            {mod.topics.map((topic) => (
                              <li key={topic} className="text-sm text-slate-700">
                                • {topic}
                              </li>
                            ))}
                          </ul>
                        ) : null}
                      </li>
                    ))}
                  </ol>
                </section>
              ) : null}

              {(techSkills.length || softSkills.length || tools.length || languagesProg.length || frameworks.length) ? (
                <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
                  <h2 className="text-xl font-semibold tracking-tight text-slate-900">Skills & tools</h2>
                  <div className="mt-5 space-y-5">
                    {techSkills.length ? (
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Technical skills</p>
                        <ChipList items={techSkills} />
                      </div>
                    ) : null}
                    {softSkills.length ? (
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Soft skills</p>
                        <ChipList items={softSkills} />
                      </div>
                    ) : null}
                    {tools.length ? (
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Tools</p>
                        <ChipList items={tools} />
                      </div>
                    ) : null}
                    {languagesProg.length ? (
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Languages</p>
                        <ChipList items={languagesProg} />
                      </div>
                    ) : null}
                    {frameworks.length ? (
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Frameworks</p>
                        <ChipList items={frameworks} />
                      </div>
                    ) : null}
                  </div>
                </section>
              ) : null}

              {(audience.length || qualifications.length || prerequisites.length || eligibility.admission_requirements) ? (
                <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
                  <h2 className="text-xl font-semibold tracking-tight text-slate-900">Eligibility</h2>
                  <div className="mt-5 grid gap-5 sm:grid-cols-2">
                    {audience.length ? (
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Best for</p>
                        <ChipList items={audience} />
                      </div>
                    ) : null}
                    {qualifications.length ? (
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Qualification</p>
                        <ChipList items={qualifications} />
                      </div>
                    ) : null}
                    {prerequisites.length ? (
                      <div className="sm:col-span-2">
                        <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Prerequisites</p>
                        <ChipList items={prerequisites} />
                      </div>
                    ) : null}
                  </div>
                  {String(eligibility.admission_requirements || "").trim() ? (
                    <p className="mt-5 text-sm leading-6 text-slate-600">
                      {String(eligibility.admission_requirements)}
                    </p>
                  ) : null}
                </section>
              ) : null}

              {(roles.length || industries.length || career.placement_assistance) ? (
                <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
                  <h2 className="text-xl font-semibold tracking-tight text-slate-900">Career outcomes</h2>
                  {roles.length ? (
                    <div className="mt-4">
                      <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Target roles</p>
                      <ChipList items={roles} />
                    </div>
                  ) : null}
                  {industries.length ? (
                    <div className="mt-5">
                      <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Industries</p>
                      <ChipList items={industries} />
                    </div>
                  ) : null}
                  <ul className="mt-5 grid gap-2 sm:grid-cols-2">
                    {career.resume_preparation ? <li className="text-sm text-slate-700">• Resume preparation</li> : null}
                    {career.interview_preparation ? <li className="text-sm text-slate-700">• Interview preparation</li> : null}
                    {career.mock_interviews ? <li className="text-sm text-slate-700">• Mock interviews</li> : null}
                    {career.career_counselling ? <li className="text-sm text-slate-700">• Career counselling</li> : null}
                    {career.placement_assistance ? <li className="text-sm text-slate-700">• Placement assistance</li> : null}
                  </ul>
                  {String(career.placement_eligibility || "").trim() ? (
                    <p className="mt-4 text-sm leading-6 text-slate-600">{String(career.placement_eligibility)}</p>
                  ) : null}
                </section>
              ) : null}

              {(includes.length || certification.certificate_provided || assessmentMethods.length) ? (
                <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
                  <h2 className="text-xl font-semibold tracking-tight text-slate-900">What’s included</h2>
                  {includes.length ? (
                    <ul className="mt-4 grid gap-2 sm:grid-cols-2">
                      {includes.map((item) => (
                        <li key={item} className="flex gap-2 text-sm text-slate-700">
                          <span className="text-brand-700" aria-hidden>✓</span>
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  ) : null}
                  {certification.certificate_provided ? (
                    <div className="mt-5 rounded-2xl bg-brand-50/70 p-4 ring-1 ring-brand-100">
                      <p className="text-sm font-semibold text-slate-900">
                        {String(certification.certificate_name || "Course completion certificate")}
                      </p>
                      <p className="mt-1 text-sm text-slate-600">
                        {[
                          String(certification.certification_type || "").trim(),
                          String(certification.issuing_authority || "").trim(),
                          String(certification.min_attendance_percent || "").trim()
                            ? `${certification.min_attendance_percent}% attendance`
                            : "",
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </p>
                    </div>
                  ) : null}
                  {assessmentMethods.length ? (
                    <div className="mt-5">
                      <p className="text-xs font-semibold uppercase tracking-[0.14em] text-slate-500">Assessment</p>
                      <ChipList items={assessmentMethods} />
                    </div>
                  ) : null}
                </section>
              ) : null}

              {trainer ? (
                <section className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80 sm:p-8">
                  <h2 className="text-xl font-semibold tracking-tight text-slate-900">Mentor</h2>
                  <div className="mt-4 flex items-start gap-4">
                    <div className="h-16 w-16 overflow-hidden rounded-2xl bg-slate-100 ring-1 ring-slate-200">
                      {String(trainer.photo_url || "").trim() ? (
                        <img src={String(trainer.photo_url)} alt="" className="h-full w-full object-cover" />
                      ) : (
                        <div className="flex h-full w-full items-center justify-center text-sm font-semibold text-brand-800">
                          {trainerInitials(String(trainer.name || "Mentor"))}
                        </div>
                      )}
                    </div>
                    <div>
                      <p className="font-semibold text-slate-900">{String(trainer.name || "Mentor")}</p>
                      {trainer.title ? <p className="mt-0.5 text-sm text-brand-700">{String(trainer.title)}</p> : null}
                      {trainer.bio ? <p className="mt-2 text-sm leading-6 text-slate-600">{String(trainer.bio)}</p> : null}
                      <div className="mt-3 flex flex-wrap gap-3">
                        {String(trainer.id || "").trim() ? (
                          <Link
                            to={trainerPath(trainer)}
                            className="inline-flex text-sm font-semibold text-brand-700 hover:underline"
                          >
                            View profile →
                          </Link>
                        ) : null}
                        <Link to="/trainers" className="inline-flex text-sm font-semibold text-slate-600 hover:text-brand-700 hover:underline">
                          All trainers
                        </Link>
                      </div>
                    </div>
                  </div>
                </section>
              ) : null}
            </div>

            <aside className="space-y-4 lg:sticky lg:top-24">
              <div className="rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200/80">
                <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-brand-700">Enrol</p>
                {fee ? <p className="mt-3 text-3xl font-semibold tracking-tight text-slate-900">{fee}</p> : null}
                <ul className="mt-4 space-y-3 text-sm text-slate-600">
                  {duration ? (
                    <li className="flex items-center gap-2">
                      <Clock3 className="h-4 w-4 text-slate-400" aria-hidden />
                      <span>{duration}{totalHours ? ` · ${totalHours} hrs` : ""}</span>
                    </li>
                  ) : null}
                  {level ? (
                    <li className="flex items-center gap-2">
                      <GraduationCap className="h-4 w-4 text-slate-400" aria-hidden />
                      <span>{level}</span>
                    </li>
                  ) : null}
                  {mode ? (
                    <li className="flex items-center gap-2 capitalize">
                      <BookOpen className="h-4 w-4 text-slate-400" aria-hidden />
                      <span>{mode}</span>
                    </li>
                  ) : null}
                  {category ? (
                    <li className="flex items-center gap-2">
                      <Building2 className="h-4 w-4 text-slate-400" aria-hidden />
                      <span>{category}</span>
                    </li>
                  ) : null}
                  {courseCode ? (
                    <li className="flex items-center gap-2">
                      <Layers3 className="h-4 w-4 text-slate-400" aria-hidden />
                      <span>{courseCode}</span>
                    </li>
                  ) : null}
                  {languages.length ? (
                    <li className="text-sm text-slate-600">Languages: {languages.join(", ")}</li>
                  ) : null}
                </ul>
                <div className="mt-6 flex flex-col gap-2.5">
                  <Link
                    to={`/courses/register?course=${encodeURIComponent(String(course.id || ""))}`}
                    className="inline-flex items-center justify-center rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-brand-700"
                  >
                    Register interest
                  </Link>
                  <Link
                    to="/contact"
                    className="inline-flex items-center justify-center rounded-xl px-4 py-2.5 text-sm font-semibold text-brand-700 ring-1 ring-brand-200 hover:bg-brand-50"
                  >
                    Ask admissions
                  </Link>
                  {brochure ? (
                    <a
                      href={brochure}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center justify-center rounded-xl px-4 py-2.5 text-sm font-semibold text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                    >
                      Download brochure
                    </a>
                  ) : null}
                  {video ? (
                    <a
                      href={video}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center justify-center rounded-xl px-4 py-2.5 text-sm font-semibold text-slate-700 ring-1 ring-slate-200 hover:bg-slate-50"
                    >
                      Watch intro video
                    </a>
                  ) : null}
                </div>
              </div>
              <div className="rounded-3xl bg-slate-950 p-5 text-slate-200">
                <p className="text-sm font-semibold text-white">Need help choosing a track?</p>
                <p className="mt-2 text-sm leading-6 text-slate-300">
                  Talk to the {siteName} team about batches, fees, and placement support for this programme.
                </p>
                <Link
                  to="/contact"
                  className="mt-4 inline-flex text-sm font-semibold text-white underline-offset-2 hover:underline"
                >
                  Contact campus →
                </Link>
              </div>
            </aside>
          </div>
        )}
      </main>
    </CampusPublicShell>
  );
}

function trainerSkills(row: Record<string, unknown>): string[] {
  const details = (row.details as { skills?: unknown } | undefined) || {};
  const skills = details.skills;
  if (Array.isArray(skills)) return asStringList(skills, 6);
  if (skills && typeof skills === "object") {
    const bag = skills as Record<string, unknown>;
    const primary = asStringList(bag.primary, 6);
    if (primary.length) return primary.slice(0, 3);
    return [
      ...asStringList(bag.programming, 3),
      ...asStringList(bag.frameworks, 2),
      ...asStringList(bag.secondary, 2),
    ].slice(0, 3);
  }
  return [];
}

function trainerExperienceYears(row: Record<string, unknown>): number | null {
  const details = (row.details as { experience_years?: unknown; professional?: Record<string, unknown> } | undefined) || {};
  const years = Number(details.experience_years ?? details.professional?.industry_years);
  return Number.isFinite(years) && years > 0 ? years : null;
}

function trainerSpecialty(row: Record<string, unknown>): string {
  const details = (row.details as { professional?: Record<string, unknown> } | undefined) || {};
  const fromDetails = String(details.professional?.primary_specialization || "").trim();
  if (fromDetails) return fromDetails;
  const title = String(row.title || "").trim();
  if (!title) return "";
  return title.replace(/\s+(Mentor|Coach|Lead)$/i, "").replace(/^Lead\s+/i, "").trim();
}

const TRAINER_CARD_TONES = [
  "from-rose-100 via-rose-50 to-orange-50",
  "from-violet-100 via-fuchsia-50 to-slate-50",
  "from-emerald-100 via-teal-50 to-cyan-50",
  "from-sky-100 via-blue-50 to-indigo-50",
  "from-amber-100 via-orange-50 to-rose-50",
] as const;

function trainerInitials(name: string): string {
  const parts = name.split(/\s+/).filter(Boolean);
  if (!parts.length) return "T";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0] || ""}${parts[parts.length - 1][0] || ""}`.toUpperCase();
}

function trainerPath(row: Record<string, unknown>): string {
  return `/trainers/${encodeURIComponent(String(row.id || "").trim())}`;
}

function ProfileSection({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-6">
      <h2 className="text-lg font-semibold tracking-tight text-slate-900">{title}</h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

export function CampusTrainersPage() {
  const campus = useCampusSite();
  const q = useCatalogueItems("trainers", () => institute.siteCampusOs.trainers());
  const items = q.data?.items ?? [];
  const [query, setQuery] = useState("");
  const [specialty, setSpecialty] = useState("all");
  const readyCampus = campus.status === "ready" ? campus.campus : null;
  const siteName = readyCampus ? readyCampus.display_name || readyCampus.name : "Campus";
  const intro = "Meet the mentors behind your projects, interviews and placement prep.";

  const specialties = useMemo(() => {
    const set = new Set<string>();
    for (const row of items) {
      const value = trainerSpecialty(row);
      if (value) set.add(value);
    }
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [items]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return items.filter((row) => {
      const rowSpecialty = trainerSpecialty(row);
      if (specialty !== "all" && rowSpecialty.toLowerCase() !== specialty.toLowerCase()) return false;
      if (!needle) return true;
      const hay = [
        String(row.name || ""),
        String(row.title || ""),
        String(row.bio || ""),
        rowSpecialty,
        ...trainerSkills(row),
      ]
        .join(" ")
        .toLowerCase();
      return hay.includes(needle);
    });
  }, [items, query, specialty]);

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
    title: `Trainers · ${siteName}`,
    description: intro,
  });

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready" || !readyCampus) return <Navigate to="/" replace />;

  return (
    <CampusPublicShell campus={readyCampus}>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-6 sm:py-14">
        <header className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Faculty</p>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">Our trainers</h1>
            <p className="mt-3 text-sm leading-7 text-slate-600 sm:text-base">{intro}</p>
          </div>
          <div className="flex w-full flex-col gap-3 sm:flex-row sm:items-center lg:w-auto lg:min-w-[22rem]">
            <label className="relative block min-w-0 flex-1">
              <span className="sr-only">Search trainers</span>
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search trainers"
                className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pl-10 pr-3 text-sm text-slate-900 shadow-sm outline-none ring-brand-500/30 placeholder:text-slate-400 focus:border-brand-300 focus:ring-2"
              />
            </label>
            <label className="block shrink-0">
              <span className="sr-only">Filter by specialty</span>
              <select
                value={specialty}
                onChange={(event) => setSpecialty(event.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 shadow-sm outline-none ring-brand-500/30 focus:border-brand-300 focus:ring-2 sm:min-w-[10.5rem]"
              >
                <option value="all">All specialties</option>
                {specialties.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </header>

        <div className="mt-10">
          {q.isLoading ? (
            <Spinner />
          ) : q.error ? (
            <Alert kind="error">{errorMessage(q.error)}</Alert>
          ) : !items.length ? (
            <EmptyState title="No trainers listed" />
          ) : !filtered.length ? (
            <EmptyState title="No trainers match your filters" />
          ) : (
            <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {filtered.map((row, index) => {
                const name = String(row.name || "Trainer").trim() || "Trainer";
                const title = String(row.title || "").trim();
                const bio = String(row.bio || "").trim();
                const photo = String(row.photo_url || "").trim();
                const skills = trainerSkills(row);
                const years = trainerExperienceYears(row);
                const href = trainerPath(row);
                const tone = TRAINER_CARD_TONES[index % TRAINER_CARD_TONES.length];
                return (
                  <li key={String(row.id)}>
                    <article className="flex h-full flex-col overflow-hidden rounded-[1.35rem] bg-white shadow-[0_10px_30px_rgba(15,23,42,0.06)] ring-1 ring-slate-200/70 transition hover:-translate-y-0.5 hover:shadow-[0_16px_36px_rgba(15,23,42,0.1)]">
                      <Link to={href} className={cx("relative block aspect-[4/3] overflow-hidden bg-gradient-to-br", tone)}>
                        <div
                          className="pointer-events-none absolute inset-0 opacity-40"
                          style={{
                            backgroundImage:
                              "linear-gradient(135deg, rgba(255,255,255,0.55) 1px, transparent 1px), linear-gradient(45deg, rgba(255,255,255,0.35) 1px, transparent 1px)",
                            backgroundSize: "28px 28px, 36px 36px",
                          }}
                          aria-hidden
                        />
                        {photo ? (
                          <img
                            src={photo}
                            alt={name}
                            className="relative z-[1] h-full w-full object-cover object-top"
                            loading="lazy"
                          />
                        ) : (
                          <div className="relative z-[1] flex h-full w-full items-center justify-center text-3xl font-semibold text-brand-800/80">
                            {trainerInitials(name)}
                          </div>
                        )}
                        {years != null ? (
                          <span className="absolute bottom-3 left-3 z-[2] inline-flex items-center gap-1.5 rounded-full bg-white/95 px-2.5 py-1 text-[11px] font-semibold text-slate-700 shadow-sm ring-1 ring-slate-200/80 backdrop-blur">
                            <Briefcase className="h-3 w-3 text-brand-700" aria-hidden />
                            {years}+ years
                          </span>
                        ) : null}
                      </Link>

                      <div className="flex flex-1 flex-col px-5 pb-5 pt-4">
                        <h2 className="text-lg font-semibold tracking-tight text-slate-900">
                          <Link to={href} className="hover:text-brand-700">
                            {name}
                          </Link>
                        </h2>
                        {title ? <p className="mt-1 text-sm font-semibold text-brand-700">{title}</p> : null}
                        {bio ? <p className="mt-2 line-clamp-2 text-sm leading-6 text-slate-600">{bio}</p> : null}

                        {skills.length ? (
                          <ul className="mt-4 flex flex-wrap gap-1.5">
                            {skills.map((skill) => (
                              <li
                                key={skill}
                                className="rounded-full bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 ring-1 ring-slate-200/80"
                              >
                                {skill}
                              </li>
                            ))}
                          </ul>
                        ) : null}

                        <Link
                          to={href}
                          className="mt-5 inline-flex w-full items-center justify-center gap-1.5 rounded-xl border border-brand-200 bg-white px-4 py-2.5 text-sm font-semibold text-brand-700 transition hover:border-brand-300 hover:bg-brand-50"
                        >
                          View profile
                          <ArrowRight className="h-3.5 w-3.5" aria-hidden />
                        </Link>
                      </div>
                    </article>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </main>
    </CampusPublicShell>
  );
}

export function CampusTrainerDetailPage() {
  const { id = "" } = useParams();
  const campus = useCampusSite();
  const q = useQuery({
    queryKey: ["site", "campus-os", "trainer", id],
    queryFn: () => institute.siteCampusOs.trainer(id),
    enabled: Boolean(id.trim()),
  });

  const readyCampus = campus.status === "ready" ? campus.campus : null;
  const siteName = readyCampus ? readyCampus.display_name || readyCampus.name : "Campus";
  const trainer = q.data || null;
  const name = String(trainer?.name || "Trainer").trim() || "Trainer";
  const title = String(trainer?.title || "").trim();
  const bio = String(trainer?.bio || "").trim();
  const photo = String(trainer?.photo_url || "").trim();
  const details = (trainer?.details as Record<string, unknown> | undefined) || {};
  const professional = (details.professional as Record<string, unknown> | undefined) || {};
  const skillsBag = details.skills;
  const education = Array.isArray(details.education) ? details.education : [];
  const certifications = Array.isArray(details.certifications) ? details.certifications : [];
  const capabilities = (details.capabilities as Record<string, unknown> | undefined) || {};
  const availability = (details.availability as Record<string, unknown> | undefined) || {};
  const years = trainerExperienceYears(trainer || {});
  const summary = String(professional.summary || bio || "").trim();
  const skillGroups =
    skillsBag && typeof skillsBag === "object" && !Array.isArray(skillsBag)
      ? (skillsBag as Record<string, unknown>)
      : null;
  const skillChips = trainerSkills(trainer || {});
  const teachingYears = Number(professional.teaching_years);
  const seoDescription = summary || `${name} — mentor at ${siteName}.`;

  useCampusSeo({
    campus: readyCampus || ({
      display_name: siteName,
      name: siteName,
      hostname: "",
      seo_title: "",
      tagline: seoDescription,
      banner_url: "",
      logo_url: "",
    } as never),
    title: `${name} · Trainers · ${siteName}`,
    description: seoDescription,
  });

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready" || !readyCampus) return <Navigate to="/" replace />;
  if (!id.trim()) return <Navigate to="/trainers" replace />;

  return (
    <CampusPublicShell campus={readyCampus}>
      <main className="flex-1">
        <section className="border-b border-slate-200/80 bg-gradient-to-br from-brand-50 via-white to-slate-50">
          <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
            <Link
              to="/trainers"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-brand-700"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden />
              All trainers
            </Link>

            {q.isLoading ? (
              <div className="mt-10 flex justify-center py-16">
                <Spinner label="Loading profile" />
              </div>
            ) : q.error ? (
              <div className="mt-8">
                <Alert kind="error">{errorMessage(q.error)}</Alert>
                <Link to="/trainers" className="mt-4 inline-flex text-sm font-semibold text-brand-700 hover:underline">
                  Back to trainers
                </Link>
              </div>
            ) : !trainer ? (
              <div className="mt-8">
                <EmptyState title="Trainer not found" />
              </div>
            ) : (
              <div className="mt-8 grid gap-8 lg:grid-cols-[15rem_minmax(0,1fr)] lg:items-start">
                <div className="mx-auto w-40 sm:w-48 lg:mx-0 lg:w-full">
                  <div className="aspect-square overflow-hidden rounded-3xl bg-slate-100 ring-1 ring-slate-200/80 shadow-sm">
                    {photo ? (
                      <img src={photo} alt="" className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center bg-brand-100 text-3xl font-semibold text-brand-800">
                        {trainerInitials(name)}
                      </div>
                    )}
                  </div>
                </div>
                <div className="min-w-0">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Trainer profile</p>
                  <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">{name}</h1>
                  {title ? <p className="mt-2 text-base font-medium text-brand-700 sm:text-lg">{title}</p> : null}
                  <div className="mt-4 flex flex-wrap gap-2">
                    {years != null ? (
                      <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-slate-700 ring-1 ring-slate-200">
                        {years}+ years industry
                      </span>
                    ) : null}
                    {Number.isFinite(teachingYears) && teachingYears > 0 ? (
                      <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-slate-700 ring-1 ring-slate-200">
                        {teachingYears}+ years teaching
                      </span>
                    ) : null}
                    {String(professional.primary_specialization || "").trim() ? (
                      <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-slate-700 ring-1 ring-slate-200">
                        {String(professional.primary_specialization)}
                      </span>
                    ) : null}
                    {String(capabilities.training_mode || "").trim() ? (
                      <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-slate-700 ring-1 ring-slate-200">
                        {String(capabilities.training_mode)}
                      </span>
                    ) : null}
                  </div>
                  {summary ? <p className="mt-5 max-w-3xl text-sm leading-7 text-slate-600 sm:text-base">{summary}</p> : null}
                  {skillChips.length ? <div className="mt-5"><ChipList items={skillChips} /></div> : null}
                </div>
              </div>
            )}
          </div>
        </section>

        {trainer && !q.isLoading && !q.error ? (
          <section className="mx-auto grid max-w-6xl gap-5 px-4 py-10 sm:px-6 sm:py-12 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,0.9fr)]">
            <div className="space-y-5">
              <ProfileSection title="About">
                <p className="text-sm leading-7 text-slate-600">
                  {summary || bio || `${name} mentors students at ${siteName}.`}
                </p>
                {asStringList(professional.industry_expertise).length ? (
                  <div className="mt-4">
                    <p className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Expertise</p>
                    <div className="mt-2">
                      <ChipList items={asStringList(professional.industry_expertise)} />
                    </div>
                  </div>
                ) : null}
              </ProfileSection>

              {(skillGroups || skillChips.length) ? (
                <ProfileSection title="Skills">
                  {skillGroups ? (
                    <div className="space-y-4">
                      {[
                        ["Primary", skillGroups.primary],
                        ["Secondary", skillGroups.secondary],
                        ["Programming", skillGroups.programming],
                        ["Frameworks", skillGroups.frameworks],
                        ["Tools", skillGroups.tools],
                        ["Soft skills", skillGroups.soft],
                      ].map(([label, value]) => {
                        const items = asStringList(value);
                        if (!items.length) return null;
                        return (
                          <div key={String(label)}>
                            <p className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">{String(label)}</p>
                            <div className="mt-2"><ChipList items={items} /></div>
                          </div>
                        );
                      })}
                      {String(skillGroups.experience_note || "").trim() ? (
                        <p className="text-sm leading-6 text-slate-600">{String(skillGroups.experience_note)}</p>
                      ) : null}
                    </div>
                  ) : (
                    <ChipList items={skillChips} />
                  )}
                </ProfileSection>
              ) : null}

              {education.length ? (
                <ProfileSection title="Education">
                  <ul className="space-y-4">
                    {education.map((row, index) => {
                      const item = (row || {}) as Record<string, unknown>;
                      const degree = String(item.degree || item.title || "").trim();
                      const field = String(item.field || "").trim();
                      const school = String(item.institute || item.school || "").trim();
                      const year = String(item.year || "").trim();
                      if (!degree && !school) return null;
                      return (
                        <li key={`${degree}-${index}`} className="rounded-xl bg-slate-50 px-4 py-3 ring-1 ring-slate-200/70">
                          <p className="font-semibold text-slate-900">{degree || "Programme"}</p>
                          {field ? <p className="mt-0.5 text-sm text-brand-700">{field}</p> : null}
                          <p className="mt-1 text-sm text-slate-600">
                            {[school, year].filter(Boolean).join(" · ")}
                          </p>
                        </li>
                      );
                    })}
                  </ul>
                </ProfileSection>
              ) : null}

              {certifications.length ? (
                <ProfileSection title="Certifications">
                  <ul className="space-y-3">
                    {certifications.map((row, index) => {
                      const item = (row || {}) as Record<string, unknown>;
                      const certName = String(item.name || item.title || "").trim();
                      const issuer = String(item.issuer || "").trim();
                      const year = String(item.year || "").trim();
                      if (!certName) return null;
                      return (
                        <li key={`${certName}-${index}`} className="flex items-start justify-between gap-3 rounded-xl bg-slate-50 px-4 py-3 ring-1 ring-slate-200/70">
                          <div className="min-w-0">
                            <p className="font-semibold text-slate-900">{certName}</p>
                            {issuer ? <p className="mt-0.5 text-sm text-slate-600">{issuer}</p> : null}
                          </div>
                          {year ? <span className="shrink-0 text-xs font-medium text-slate-400">{year}</span> : null}
                        </li>
                      );
                    })}
                  </ul>
                </ProfileSection>
              ) : null}
            </div>

            <aside className="space-y-5">
              <ProfileSection title="Teaching">
                <dl className="space-y-3 text-sm">
                  {String(capabilities.training_mode || "").trim() ? (
                    <div>
                      <dt className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Mode</dt>
                      <dd className="mt-1 text-slate-700">{String(capabilities.training_mode)}</dd>
                    </div>
                  ) : null}
                  {String(capabilities.preferred_level || "").trim() ? (
                    <div>
                      <dt className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Level</dt>
                      <dd className="mt-1 text-slate-700">{String(capabilities.preferred_level)}</dd>
                    </div>
                  ) : null}
                  {asStringList(capabilities.teaching_languages).length ? (
                    <div>
                      <dt className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Languages</dt>
                      <dd className="mt-2"><ChipList items={asStringList(capabilities.teaching_languages)} /></dd>
                    </div>
                  ) : null}
                  {asStringList(capabilities.target_audience).length ? (
                    <div>
                      <dt className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Audience</dt>
                      <dd className="mt-2"><ChipList items={asStringList(capabilities.target_audience)} /></dd>
                    </div>
                  ) : null}
                  {String(capabilities.methodology || "").trim() ? (
                    <div>
                      <dt className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Methodology</dt>
                      <dd className="mt-1 leading-6 text-slate-600">{String(capabilities.methodology)}</dd>
                    </div>
                  ) : null}
                </dl>
                <ul className="mt-4 flex flex-wrap gap-1.5">
                  {[
                    capabilities.practical && "Practical labs",
                    capabilities.live_projects && "Live projects",
                    capabilities.interview_prep && "Interview prep",
                    capabilities.resume_guidance && "Resume guidance",
                    capabilities.mentoring && "1:1 mentoring",
                  ]
                    .filter(Boolean)
                    .map((label) => (
                      <li
                        key={String(label)}
                        className="rounded-full bg-brand-50 px-2.5 py-1 text-[11px] font-medium text-brand-800 ring-1 ring-brand-100"
                      >
                        {String(label)}
                      </li>
                    ))}
                </ul>
              </ProfileSection>

              {(asStringList(availability.days).length || String(availability.current || "").trim()) ? (
                <ProfileSection title="Availability">
                  <dl className="space-y-3 text-sm">
                    {String(availability.current || "").trim() ? (
                      <div>
                        <dt className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Status</dt>
                        <dd className="mt-1 font-medium text-slate-800">{String(availability.current)}</dd>
                      </div>
                    ) : null}
                    {asStringList(availability.days).length ? (
                      <div>
                        <dt className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Days</dt>
                        <dd className="mt-2"><ChipList items={asStringList(availability.days)} /></dd>
                      </div>
                    ) : null}
                    {(String(availability.from_time || "").trim() || String(availability.to_time || "").trim()) ? (
                      <div>
                        <dt className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Hours</dt>
                        <dd className="mt-1 text-slate-700">
                          {[availability.from_time, availability.to_time].filter(Boolean).join(" – ")}
                          {availability.timezone ? ` · ${String(availability.timezone)}` : ""}
                        </dd>
                      </div>
                    ) : null}
                  </dl>
                </ProfileSection>
              ) : null}

              {(Array.isArray(professional.previous_companies) && professional.previous_companies.length)
              || (Array.isArray(professional.previous_institutes) && professional.previous_institutes.length) ? (
                <ProfileSection title="Background">
                  <div className="space-y-4 text-sm">
                    {Array.isArray(professional.previous_companies)
                      ? professional.previous_companies.map((row, index) => {
                          const item = (row || {}) as Record<string, unknown>;
                          const company = String(item.name || "").trim();
                          if (!company) return null;
                          return (
                            <div key={`co-${index}`}>
                              <p className="font-semibold text-slate-900">{company}</p>
                              <p className="mt-0.5 text-slate-600">
                                {[item.role, item.years ? `${item.years} yrs` : ""].filter(Boolean).join(" · ")}
                              </p>
                            </div>
                          );
                        })
                      : null}
                    {Array.isArray(professional.previous_institutes)
                      ? professional.previous_institutes.map((row, index) => {
                          const item = (row || {}) as Record<string, unknown>;
                          const school = String(item.name || "").trim();
                          if (!school) return null;
                          return (
                            <div key={`in-${index}`}>
                              <p className="font-semibold text-slate-900">{school}</p>
                              <p className="mt-0.5 text-slate-600">
                                {[item.role, item.years ? `${item.years} yrs` : ""].filter(Boolean).join(" · ")}
                              </p>
                            </div>
                          );
                        })
                      : null}
                  </div>
                </ProfileSection>
              ) : null}

              <div className="rounded-2xl bg-brand-700 p-5 text-white shadow-sm sm:p-6">
                <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-white/70">Explore programmes</p>
                <p className="mt-2 text-lg font-semibold">Learn with mentors at {siteName}</p>
                <p className="mt-2 text-sm leading-6 text-white/85">
                  Browse courses or talk to the campus team about the right track.
                </p>
                <div className="mt-5 flex flex-wrap gap-2.5">
                  <Link
                    to="/courses"
                    className="inline-flex items-center justify-center rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-brand-700 hover:bg-brand-50"
                  >
                    View courses
                  </Link>
                  <Link
                    to="/contact"
                    className="inline-flex items-center justify-center rounded-xl px-4 py-2.5 text-sm font-semibold text-white ring-1 ring-white/40 hover:bg-white/10"
                  >
                    Contact campus
                  </Link>
                </div>
              </div>
            </aside>
          </section>
        ) : null}
      </main>
    </CampusPublicShell>
  );
}

export function CampusBlogPage() {
  const campus = useCampusSite();
  const q = useCatalogueItems("blog", () => institute.siteCampusOs.blog());
  const items = q.data?.items ?? [];
  const readyCampus = campus.status === "ready" ? campus.campus : null;
  const siteName = readyCampus ? readyCampus.display_name || readyCampus.name : "Campus";
  const listDescription = `Career tips, placement guides, and updates from ${siteName}.`;
  const origin =
    typeof window !== "undefined"
      ? window.location.origin
      : readyCampus
        ? `https://${readyCampus.hostname}`
        : "";

  useCampusSeo({
    campus: readyCampus || ({
      display_name: siteName,
      name: siteName,
      hostname: "",
      seo_title: "",
      tagline: listDescription,
      banner_url: "",
      logo_url: "",
    } as never),
    title: `Blog · ${siteName}`,
    description: listDescription,
    type: "website",
    jsonLd: readyCampus
      ? {
          "@context": "https://schema.org",
          "@type": "Blog",
          name: `${siteName} Blog`,
          description: listDescription,
          url: `${origin}/blog`,
          blogPost: items.slice(0, 12).map((post) => ({
            "@type": "BlogPosting",
            headline: blogTitle(post),
            description: blogExcerpt(post),
            datePublished: String(post.published_at || post.created_at || ""),
            url: `${origin}${blogPath(post)}`,
            image: String(post.cover_url || "") || undefined,
            author: String(post.author_name || "").trim()
              ? { "@type": "Person", name: String(post.author_name) }
              : { "@type": "Organization", name: siteName },
          })),
        }
      : null,
  });

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready" || !readyCampus) return <Navigate to="/" replace />;

  const featured = items.find((p) => Boolean(p.featured)) || items[0];
  const rest = featured ? items.filter((p) => String(p.id) !== String(featured.id)) : items;

  return (
    <CampusPublicShell campus={readyCampus}>
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-6 sm:py-14">
        <header className="max-w-2xl">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Blog</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
            Insights for careers & placements
          </h1>
          <p className="mt-3 text-sm leading-7 text-slate-600 sm:text-base">{listDescription}</p>
        </header>

        <div className="mt-10">
          {q.isLoading ? (
            <Spinner />
          ) : q.error ? (
            <Alert kind="error">{errorMessage(q.error)}</Alert>
          ) : !items.length ? (
            <EmptyState title="No posts yet" />
          ) : (
            <div className="space-y-10">
              {featured ? (
                <article className="overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200/80">
                  <Link to={blogPath(featured)} className="grid gap-0 lg:grid-cols-[1.15fr_1fr]">
                    <div className="relative min-h-[220px] bg-slate-100 lg:min-h-[320px]">
                      {String(featured.cover_url || "").trim() ? (
                        <img
                          src={String(featured.cover_url)}
                          alt=""
                          className="absolute inset-0 h-full w-full object-cover"
                          loading="eager"
                        />
                      ) : (
                        <div className="absolute inset-0 bg-gradient-to-br from-brand-100 via-slate-50 to-slate-200" />
                      )}
                    </div>
                    <div className="flex flex-col justify-center p-6 sm:p-8">
                      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                        {String(featured.category || "").trim() ? (
                          <span className="font-semibold uppercase tracking-[0.14em] text-brand-700">
                            {String(featured.category)}
                          </span>
                        ) : null}
                        {formatBlogDate(featured.published_at || featured.created_at) ? (
                          <time dateTime={String(featured.published_at || featured.created_at || "")}>
                            {formatBlogDate(featured.published_at || featured.created_at)}
                          </time>
                        ) : null}
                      </div>
                      <h2 className="mt-3 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
                        {blogTitle(featured)}
                      </h2>
                      {blogExcerpt(featured) ? (
                        <p className="mt-3 text-sm leading-7 text-slate-600 sm:text-base">{blogExcerpt(featured)}</p>
                      ) : null}
                      <span className="mt-5 text-sm font-semibold text-brand-700">Read article →</span>
                    </div>
                  </Link>
                </article>
              ) : null}

              {rest.length ? (
                <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                  {rest.map((post) => {
                    const cover = String(post.cover_url || "").trim();
                    const dateLabel = formatBlogDate(post.published_at || post.created_at);
                    const category = String(post.category || "").trim();
                    const author = String(post.author_name || "").trim();
                    return (
                      <li key={String(post.id)}>
                        <Link
                          to={blogPath(post)}
                          className="group flex h-full flex-col overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200/80 transition hover:ring-brand-200"
                        >
                          <div className="relative aspect-[16/10] bg-slate-100">
                            {cover ? (
                              <img
                                src={cover}
                                alt=""
                                className="absolute inset-0 h-full w-full object-cover transition duration-300 group-hover:scale-[1.02]"
                                loading="lazy"
                              />
                            ) : (
                              <div className="absolute inset-0 bg-gradient-to-br from-slate-100 to-slate-200" />
                            )}
                          </div>
                          <div className="flex flex-1 flex-col p-5">
                            <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-slate-500">
                              {category ? (
                                <span className="font-semibold uppercase tracking-[0.12em] text-brand-700">
                                  {category}
                                </span>
                              ) : null}
                              {dateLabel ? <time dateTime={String(post.published_at || post.created_at || "")}>{dateLabel}</time> : null}
                            </div>
                            <h2 className="mt-2 text-lg font-semibold tracking-tight text-slate-900 group-hover:text-brand-800">
                              {blogTitle(post)}
                            </h2>
                            {blogExcerpt(post) ? (
                              <p className="mt-2 line-clamp-3 flex-1 text-sm leading-6 text-slate-600">
                                {blogExcerpt(post)}
                              </p>
                            ) : null}
                            <div className="mt-4 flex items-center justify-between gap-2 text-xs text-slate-500">
                              {author ? <span className="truncate">{author}</span> : <span />}
                              <span className="font-semibold text-brand-700">Read →</span>
                            </div>
                          </div>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              ) : null}
            </div>
          )}
        </div>
      </main>
    </CampusPublicShell>
  );
}

export function CampusBlogPostPage() {
  const { slugOrId = "" } = useParams();
  const campus = useCampusSite();
  const q = useQuery({
    queryKey: ["site", "campus-os", "blog", slugOrId],
    queryFn: () => institute.siteCampusOs.blogPost(slugOrId),
    enabled: Boolean(slugOrId),
  });

  const readyCampus = campus.status === "ready" ? campus.campus : null;
  const post = q.data;
  const title = post ? blogTitle(post) : "Blog post";
  const seoTitle = post ? String(post.seo_title || "").trim() || title : title;
  const seoDescription = post
    ? String(post.seo_description || "").trim() || blogExcerpt(post)
    : "";
  const cover = post ? String(post.cover_url || "").trim() : "";
  const author = post ? String(post.author_name || "").trim() : "";
  const category = post ? String(post.category || "").trim() : "";
  const published = post ? String(post.published_at || post.created_at || "").trim() : "";
  const dateLabel = formatBlogDate(published);
  const tags = Array.isArray(post?.tags)
    ? post.tags.map((t) => String(t || "").trim()).filter(Boolean)
    : [];
  const bodyHtml = post ? sanitizeLegalHtml(String(post.body_html || "")) : "";
  const siteName = readyCampus ? readyCampus.display_name || readyCampus.name : "Campus";
  const origin =
    typeof window !== "undefined"
      ? window.location.origin
      : readyCampus
        ? `https://${readyCampus.hostname}`
        : "";

  useCampusSeo({
    campus: readyCampus || ({
      display_name: siteName,
      name: siteName,
      hostname: "",
      seo_title: "",
      tagline: "",
      banner_url: "",
      logo_url: "",
    } as never),
    title: seoTitle,
    description: seoDescription || `Article from ${siteName}`,
    image: cover,
    type: "article",
    jsonLd:
      readyCampus && post
        ? {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            headline: title,
            description: seoDescription,
            image: cover || undefined,
            datePublished: published || undefined,
            author: author
              ? { "@type": "Person", name: author }
              : { "@type": "Organization", name: siteName },
            publisher: {
              "@type": "Organization",
              name: siteName,
              logo: readyCampus.logo_url
                ? { "@type": "ImageObject", url: readyCampus.logo_url }
                : undefined,
            },
            mainEntityOfPage: origin ? `${origin}${blogPath(post)}` : undefined,
            articleSection: category || undefined,
            keywords: tags.length ? tags.join(", ") : undefined,
          }
        : null,
  });

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (campus.status !== "ready" || !readyCampus) return <Navigate to="/" replace />;

  return (
    <CampusPublicShell campus={readyCampus}>
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-10 sm:px-6 sm:py-14">
        <Link
          to="/blog"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden />
          All posts
        </Link>

        {q.isLoading ? (
          <div className="mt-10">
            <Spinner />
          </div>
        ) : q.error ? (
          <div className="mt-10 space-y-4">
            <Alert kind="error">{errorMessage(q.error)}</Alert>
            <Link to="/blog" className="text-sm font-semibold text-brand-700 hover:underline">
              Back to blog
            </Link>
          </div>
        ) : !post ? (
          <div className="mt-10">
            <EmptyState title="Post not found" />
          </div>
        ) : (
          <article className="mt-8">
            <header>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                {category ? (
                  <span className="font-semibold uppercase tracking-[0.14em] text-brand-700">{category}</span>
                ) : null}
                {dateLabel ? (
                  <span className="inline-flex items-center gap-1.5">
                    <CalendarDays className="h-3.5 w-3.5" aria-hidden />
                    <time dateTime={published}>{dateLabel}</time>
                  </span>
                ) : null}
                {author ? (
                  <span className="inline-flex items-center gap-1.5">
                    <UserRound className="h-3.5 w-3.5" aria-hidden />
                    {author}
                  </span>
                ) : null}
              </div>
              <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">{title}</h1>
              {seoDescription ? (
                <p className="mt-4 text-base leading-7 text-slate-600">{seoDescription}</p>
              ) : null}
            </header>

            {cover ? (
              <div className="mt-8 overflow-hidden rounded-2xl bg-slate-100 ring-1 ring-slate-200/80">
                <img src={cover} alt="" className="aspect-[16/9] w-full object-cover" />
              </div>
            ) : null}

            <div
              className="prose prose-slate mt-8 max-w-none text-sm leading-7 prose-headings:tracking-tight prose-a:text-brand-700"
              dangerouslySetInnerHTML={{ __html: bodyHtml || "<p>This post has no content yet.</p>" }}
            />

            {tags.length ? (
              <ul className="mt-10 flex flex-wrap gap-2 border-t border-slate-200/80 pt-6">
                {tags.map((tag) => (
                  <li
                    key={tag}
                    className="rounded-full bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 ring-1 ring-slate-200"
                  >
                    {tag}
                  </li>
                ))}
              </ul>
            ) : null}

            <div className="mt-10 rounded-2xl bg-brand-50/70 p-5 ring-1 ring-brand-100 sm:p-6">
              <p className="text-sm font-semibold text-slate-900">Explore programmes at {siteName}</p>
              <p className="mt-1 text-sm text-slate-600">Browse courses or talk to the campus team about your next step.</p>
              <div className="mt-4 flex flex-wrap gap-2.5">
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
          </article>
        )}
      </main>
    </CampusPublicShell>
  );
}

export function CampusGalleryPage() {
  const campus = useCampusSite();
  const q = useCatalogueItems("gallery", () => institute.siteCampusOs.gallery());
  const [activeIndex, setActiveIndex] = useState<number | null>(null);

  const photos = useMemo(() => {
    return (q.data?.items ?? [])
      .map((item, index) => {
        const url = String(item.url || "").trim();
        if (!url) return null;
        const caption = String(item.title || item.alt || "").trim();
        return {
          id: String(item.id || index),
          url,
          caption: caption || `Photo ${index + 1}`,
          alt: String(item.alt || item.title || caption || "Campus gallery photo"),
        };
      })
      .filter((row): row is { id: string; url: string; caption: string; alt: string } => Boolean(row));
  }, [q.data?.items]);

  useEffect(() => {
    if (activeIndex === null) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setActiveIndex(null);
      if (event.key === "ArrowRight" && photos.length) {
        setActiveIndex((current) => (current === null ? 0 : (current + 1) % photos.length));
      }
      if (event.key === "ArrowLeft" && photos.length) {
        setActiveIndex((current) => (current === null ? 0 : (current - 1 + photos.length) % photos.length));
      }
    };
    window.addEventListener("keydown", onKey);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.style.overflow = previousOverflow;
    };
  }, [activeIndex, photos.length]);

  const readyCampus = campus.status === "ready" ? campus.campus : null;
  const siteName = readyCampus ? readyCampus.display_name || readyCampus.name : "Campus";
  const title = readyCampus
    ? (readyCampus.gallery_title || "").trim() || "Campus gallery"
    : "Campus gallery";
  const intro = readyCampus
    ? (readyCampus.gallery_intro || "").trim() ||
      `Classroom sessions, workshops, and moments from life at ${siteName}.`
    : "Classroom sessions, workshops, and campus moments.";
  const active = activeIndex !== null ? photos[activeIndex] : null;

  useCampusSeo({
    campus: readyCampus || ({ display_name: "Campus", name: "Campus", hostname: "" } as never),
    title,
    description: intro,
  });

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading" />
      </div>
    );
  }
  if (!readyCampus) return <Navigate to="/" replace />;

  const c = readyCampus;

  return (
    <CampusPublicShell campus={c}>
      <main className="flex-1">
        <section className="border-b border-slate-200/80 bg-gradient-to-br from-brand-50 via-white to-slate-50">
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Gallery</p>
            <h1 className="mt-3 max-w-3xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
              {title}
            </h1>
            <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-600 sm:text-base">{intro}</p>
            {photos.length ? (
              <p className="mt-5 text-sm font-medium text-slate-500">
                {photos.length} {photos.length === 1 ? "photo" : "photos"}
              </p>
            ) : null}
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-12">
          {q.isLoading ? (
            <div className="flex justify-center py-16">
              <Spinner label="Loading gallery" />
            </div>
          ) : q.error ? (
            <Alert kind="error">{errorMessage(q.error)}</Alert>
          ) : !photos.length ? (
            <EmptyState title="No gallery images" />
          ) : (
            <ul className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 sm:gap-3 lg:grid-cols-4 lg:gap-4">
              {photos.map((photo, index) => {
                const featured = index === 0;
                return (
                  <li
                    key={photo.id}
                    className={featured ? "col-span-2 row-span-2 sm:col-span-2 sm:row-span-2" : undefined}
                  >
                    <button
                      type="button"
                      onClick={() => setActiveIndex(index)}
                      className="group relative block h-full w-full overflow-hidden rounded-2xl bg-slate-100 text-left ring-1 ring-slate-200/70 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
                      aria-label={`View ${photo.caption}`}
                    >
                      <img
                        src={photo.url}
                        alt={photo.alt}
                        className={`w-full object-cover transition duration-500 group-hover:scale-[1.04] ${
                          featured ? "aspect-[4/3] h-full min-h-[16rem] sm:min-h-[22rem]" : "aspect-[4/3]"
                        }`}
                        loading={index < 6 ? "eager" : "lazy"}
                      />
                      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-slate-950/75 via-slate-950/10 to-transparent opacity-90 transition group-hover:opacity-100" />
                      <div className="absolute inset-x-0 bottom-0 flex items-end justify-between gap-2 p-3 sm:p-4">
                        <p className="min-w-0 truncate text-sm font-semibold text-white sm:text-base">
                          {photo.caption}
                        </p>
                        <span className="shrink-0 rounded-md bg-white/15 px-2 py-0.5 text-[10px] font-semibold tabular-nums text-white backdrop-blur-sm sm:text-[11px]">
                          {String(index + 1).padStart(2, "0")}
                        </span>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <section className="border-t border-slate-200/80 bg-slate-50">
          <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-10 sm:flex-row sm:items-center sm:justify-between sm:px-6 sm:py-12">
            <div>
              <p className="text-lg font-semibold text-slate-900">See more of {siteName}</p>
              <p className="mt-1 text-sm text-slate-600">Browse programmes or talk to the campus team.</p>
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
      </main>

      {active && activeIndex !== null ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/85 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label={active.caption}
          onClick={() => setActiveIndex(null)}
        >
          <button
            type="button"
            className="absolute right-4 top-4 inline-flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white ring-1 ring-white/20 hover:bg-white/20"
            aria-label="Close gallery viewer"
            onClick={() => setActiveIndex(null)}
          >
            <X className="h-5 w-5" aria-hidden />
          </button>
          {photos.length > 1 ? (
            <>
              <button
                type="button"
                className="absolute left-3 top-1/2 inline-flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full bg-white/10 text-white ring-1 ring-white/20 hover:bg-white/20 sm:left-6"
                aria-label="Previous photo"
                onClick={(event) => {
                  event.stopPropagation();
                  setActiveIndex((current) =>
                    current === null ? 0 : (current - 1 + photos.length) % photos.length,
                  );
                }}
              >
                <ChevronLeft className="h-6 w-6" aria-hidden />
              </button>
              <button
                type="button"
                className="absolute right-3 top-1/2 inline-flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full bg-white/10 text-white ring-1 ring-white/20 hover:bg-white/20 sm:right-6"
                aria-label="Next photo"
                onClick={(event) => {
                  event.stopPropagation();
                  setActiveIndex((current) => (current === null ? 0 : (current + 1) % photos.length));
                }}
              >
                <ChevronRight className="h-6 w-6" aria-hidden />
              </button>
            </>
          ) : null}
          <figure
            className="relative max-h-[88vh] w-full max-w-5xl"
            onClick={(event) => event.stopPropagation()}
          >
            <img
              src={active.url}
              alt={active.alt}
              className="mx-auto max-h-[78vh] w-auto max-w-full rounded-2xl object-contain shadow-2xl ring-1 ring-white/10"
            />
            <figcaption className="mt-4 flex items-center justify-between gap-3 text-sm text-white/90">
              <span className="min-w-0 truncate font-medium">{active.caption}</span>
              <span className="shrink-0 tabular-nums text-white/60">
                {activeIndex + 1} / {photos.length}
              </span>
            </figcaption>
          </figure>
        </div>
      ) : null}
    </CampusPublicShell>
  );
}