import {
  Building2,
  MapPin,
  Phone,
  Quote,
  Sparkles,
  Wallet,
  Users,
  type LucideIcon,
} from "lucide-react";
import { Link } from "react-router-dom";
import type { campusPageCopy } from "../../lib/campusPage";
import { sectionHomeCount } from "../../lib/campusPage";
import {
  advantageBlockVariant,
  coursePath,
  courseSummary,
  courseTitle,
  isSectionEnabled,
  sectionLayoutId,
  storyBlockVariant,
  type CampusCatalog,
} from "../../lib/campusSiteHelpers";
import type { SiteLayoutId } from "../../lib/siteLayouts";
import type { CampusPublic } from "../../types";

type CampusLocation = NonNullable<CampusPublic["locations"]>[number];

export function formatCampusLocationLine(loc: CampusLocation): string {
  return [loc.address_line, loc.city, loc.state, loc.postal_code].map((part) => (part || "").trim()).filter(Boolean).join(", ");
}

export function CampusLocationsSection({ campus }: { campus: CampusPublic }) {
  const locations = (campus.locations || []).filter((row) => {
    const line = formatCampusLocationLine(row);
    return Boolean((row.name || "").trim() || line || (row.phone || "").trim());
  });
  if (!locations.length) return null;
  const multi = locations.length > 1;
  const hours = (campus.contact_hours || "").trim();

  return (
    <section id="locations" className="scroll-mt-24 border-t border-slate-200/70 bg-gradient-to-b from-white to-slate-50/90">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-12">
        <div className="max-w-2xl">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">
            {multi ? "Locations" : "Location"}
          </p>
          <h2 className="mt-1.5 text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">
            {multi ? `Visit ${campus.display_name} campuses` : `Visit ${campus.display_name}`}
          </h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">
            {multi
              ? "Pick the branch closest to you — hours and contact details for each campus office."
              : "Campus office details for walk-ins, admissions, and placement support."}
          </p>
        </div>

        <ul
          className={
            multi
              ? "mt-7 grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
              : "mt-7 grid gap-4 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]"
          }
        >
          {locations.map((loc) => {
            const line = formatCampusLocationLine(loc);
            const name = (loc.name || "").trim() || (loc.city || "").trim() || "Campus office";
            return (
              <li
                key={loc.id || `${name}-${line}`}
                className="flex h-full flex-col rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-6"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                    <MapPin className="h-4 w-4" aria-hidden />
                  </div>
                  {loc.is_primary && multi ? (
                    <span className="rounded-full bg-brand-50 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-brand-700 ring-1 ring-brand-100">
                      Primary
                    </span>
                  ) : null}
                </div>
                <h3 className="mt-4 text-lg font-semibold text-slate-900">{name}</h3>
                {line ? <p className="mt-2 text-sm leading-6 text-slate-600">{line}</p> : null}
                {loc.phone ? (
                  <p className="mt-3 flex items-center gap-2 text-sm font-medium text-slate-800">
                    <Phone className="h-3.5 w-3.5 text-slate-400" aria-hidden />
                    <a href={`tel:${loc.phone.replace(/\s+/g, "")}`} className="hover:text-brand-700">
                      {loc.phone}
                    </a>
                  </p>
                ) : null}
                {!multi && hours ? <p className="mt-2 text-sm text-slate-500">{hours}</p> : null}
              </li>
            );
          })}
          {!multi ? (
            <li className="flex h-full flex-col justify-between rounded-2xl bg-brand-700 p-5 text-white shadow-sm sm:p-6">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-white/70">Need directions?</p>
                <p className="mt-2 text-lg font-semibold tracking-tight">Talk to the campus team</p>
                <p className="mt-2 text-sm leading-6 text-white/85">
                  Ask about batches, fees, or a campus visit — we reply on working days.
                </p>
              </div>
              <Link
                to="/contact"
                className="mt-6 inline-flex w-fit items-center justify-center rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-brand-700 hover:bg-brand-50"
              >
                Contact us
              </Link>
            </li>
          ) : null}
        </ul>
      </div>
    </section>
  );
}

type Copy = ReturnType<typeof campusPageCopy>;

const ADVANTAGE_ICONS: LucideIcon[] = [Wallet, Sparkles, Users];
const PLACEMENT_IMAGES = [
  "/desktop-agent-discovery.jpg",
  "/resume-studio.jpg",
  "/interview-prep.jpg",
];

function AdvantageMedia({
  image,
  index,
  tone = "dark",
}: {
  image?: string;
  index: number;
  tone?: "dark" | "light";
}) {
  const src = (image || "").trim();
  if (src) {
    return (
      <span className={cx(
        "inline-flex h-11 w-11 overflow-hidden rounded-xl ring-1",
        tone === "dark" ? "ring-white/20" : "ring-slate-200",
      )}>
        <img src={src} alt="" className="h-full w-full object-cover" loading="lazy" />
      </span>
    );
  }
  const Icon = ADVANTAGE_ICONS[index % ADVANTAGE_ICONS.length];
  return (
    <span className={cx(
      "inline-flex h-11 w-11 items-center justify-center rounded-xl ring-1",
      tone === "dark"
        ? "bg-brand-500/20 text-brand-200 ring-brand-400/30"
        : "bg-brand-50 text-brand-700 ring-brand-200",
    )}>
      <Icon className="h-5 w-5" aria-hidden />
    </span>
  );
}

function cx(...parts: Array<string | false | null | undefined>) {
  return parts.filter(Boolean).join(" ");
}

export function AdvantageBlock({ copy, variant }: { copy: Copy; variant: ReturnType<typeof advantageBlockVariant> }) {
  if (!copy.advantages.length) return null;
  if (variant === "editorial") {
    return (
      <section id="advantage" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
        <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.advantagesTitle}</h2>
        <div className="mt-6 divide-y divide-slate-200">
          {copy.advantages.map((item, index) => (
            <article key={item.title || index} className="grid gap-3 py-6 sm:grid-cols-[11rem_1fr]">
              <div className="flex items-start gap-3">
                <AdvantageMedia image={item.image} index={index} tone="light" />
                <h3 className="font-semibold text-slate-900">{item.title}</h3>
              </div>
              <p className="text-sm leading-7 text-slate-600">{item.body}</p>
            </article>
          ))}
        </div>
      </section>
    );
  }
  if (variant === "tiles") {
    return (
      <section id="advantage" className="scroll-mt-24 md:col-span-3">
        <h2 className="mb-4 text-lg font-semibold text-slate-900">{copy.advantagesTitle}</h2>
        <div className="grid gap-4 md:grid-cols-3">
          {copy.advantages.map((item, index) => (
            <article key={item.title || index} className="rounded-3xl bg-slate-950 p-6 text-white">
              <AdvantageMedia image={item.image} index={index} tone="dark" />
              <p className="mt-4 text-xs font-semibold text-white/50">0{index + 1}</p>
              <h3 className="mt-2 font-semibold">{item.title}</h3>
              <p className="mt-2 text-sm leading-6 text-white/75">{item.body}</p>
            </article>
          ))}
        </div>
      </section>
    );
  }
  if (variant === "page") {
    return (
      <section id="advantage" className="scroll-mt-24 border-t border-slate-200 bg-slate-950 px-4 py-10 text-white sm:px-6 sm:py-14 lg:px-10">
        <h2 className="text-xl font-semibold tracking-tight sm:text-2xl">{copy.advantagesTitle}</h2>
        <div className="mt-8 grid gap-8 md:grid-cols-3">
          {copy.advantages.map((item, index) => (
            <article key={item.title || index}>
              <AdvantageMedia image={item.image} index={index} tone="dark" />
              <p className="mt-4 text-sm font-semibold text-white/50">0{index + 1}</p>
              <h3 className="mt-2 font-semibold">{item.title}</h3>
              <p className="mt-2 text-sm leading-6 text-white/75">{item.body}</p>
            </article>
          ))}
        </div>
      </section>
    );
  }
  if (variant === "light") {
    return (
      <section id="advantage" className="scroll-mt-24 mt-16 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">{copy.advantagesTitle}</h2>
          <div className="mt-8 grid gap-8 md:grid-cols-3">
            {copy.advantages.map((item, index) => (
              <article key={item.title || index}>
                <AdvantageMedia image={item.image} index={index} tone="light" />
                <p className="mt-4 text-sm font-semibold text-brand-700">0{index + 1}</p>
                <h3 className="mt-2 text-base font-semibold text-slate-900">{item.title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">{item.body}</p>
              </article>
            ))}
          </div>
        </div>
      </section>
    );
  }
  return (
    <section id="advantage" className="scroll-mt-24 relative overflow-hidden bg-slate-950 text-white">
      <img
        src="/institute-hero.jpg"
        alt=""
        className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-20"
        loading="lazy"
      />
      <div className="absolute inset-0 bg-gradient-to-br from-slate-950 via-slate-950/95 to-brand-900/70" aria-hidden />
      <div className="relative mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
        <div className="max-w-2xl">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-300">Why this campus</p>
          <h2 className="mt-1.5 text-xl font-semibold tracking-tight sm:text-2xl">{copy.advantagesTitle}</h2>
        </div>
        <div className="mt-7 grid gap-3 md:grid-cols-3">
          {copy.advantages.map((item, index) => {
            return (
              <article
                key={item.title || index}
                className="rounded-xl bg-white/[0.07] p-5 ring-1 ring-white/10 transition hover:bg-white/[0.1]"
              >
                <div className="flex items-start justify-between gap-3">
                  <AdvantageMedia image={item.image} index={index} tone="dark" />
                  <p className="text-[11px] font-semibold tabular-nums text-brand-300/90">0{index + 1}</p>
                </div>
                <h3 className="mt-3 text-base font-semibold tracking-tight">{item.title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-300">{item.body}</p>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}

function PlacementCards({ copy, cardClass }: { copy: Copy; cardClass: string }) {
  return (
    <div className="mt-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {copy.placements.map((item, index) => (
        <article key={`${item.company}-${item.name}-${index}`} className={cx(cardClass, "campus-card group transition duration-200 hover:-translate-y-0.5 hover:shadow-md")}>
          <div className="relative -mx-5 -mt-5 mb-4 overflow-hidden rounded-t-xl">
            <img
              src={item.photo || PLACEMENT_IMAGES[index % PLACEMENT_IMAGES.length]}
              alt=""
              className="h-24 w-full object-cover transition duration-500 group-hover:scale-[1.03]"
              loading="lazy"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-slate-950/50 to-transparent" aria-hidden />
            {item.package ? (
              <span className="absolute bottom-2.5 left-3 inline-flex rounded-md bg-white/95 px-2 py-0.5 text-[11px] font-semibold text-brand-700 shadow-sm">
                {item.package}
              </span>
            ) : null}
          </div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-brand-700">Placement</p>
          <h3 className="mt-1 text-base font-semibold tracking-tight text-slate-900">{item.designation || item.name}</h3>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-slate-600">
            <Building2 className="h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden />
            {item.company}
          </p>
          {item.location ? (
            <p className="mt-0.5 text-xs text-slate-500">{item.location}</p>
          ) : null}
          <div className="mt-auto border-t border-slate-100 pt-3">
            <p className="text-sm font-medium text-slate-700">{item.name}</p>
          </div>
        </article>
      ))}
    </div>
  );
}

function ReviewCards({ copy, cardClass }: { copy: Copy; cardClass: string }) {
  return (
    <div className="mt-6 grid gap-3 md:grid-cols-3">
      {copy.reviews.map((item, index) => (
        <article key={`${item.name}-${index}`} className={cx(cardClass, "campus-card transition duration-200 hover:-translate-y-0.5 hover:shadow-md")}>
          <Quote className="h-5 w-5 text-brand-600/40" aria-hidden />
          <p className="mt-2 text-sm leading-6 text-slate-700">“{item.quote}”</p>
          <div className="mt-auto flex items-center gap-2.5 border-t border-slate-100 pt-3">
            {item.photo ? (
              <img src={item.photo} alt="" className="h-9 w-9 rounded-full object-cover ring-1 ring-slate-200" loading="lazy" />
            ) : (
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700 ring-1 ring-brand-100">
                {(item.name || "?").slice(0, 1).toUpperCase()}
              </span>
            )}
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-slate-900">{item.name}</p>
              <p className="truncate text-xs text-slate-500">{item.detail}</p>
            </div>
          </div>
        </article>
      ))}
    </div>
  );
}

export function PlacementsSection({ copy, variant }: { copy: Copy; variant: ReturnType<typeof storyBlockVariant> }) {
  if (!copy.placements.length) return null;
  const card = "flex h-full flex-col rounded-xl bg-white p-5 shadow-sm ring-1 ring-slate-200/70";
  if (variant === "editorial") {
    return (
      <section id="placements" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
        <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.placementsTitle}</h2>
        <div className="mt-6 divide-y divide-slate-200">
          {copy.placements.map((item, index) => (
            <article key={`${item.company}-${item.name}-${index}`} className="grid gap-3 py-6 sm:grid-cols-[5rem_1fr]">
              <div className="flex h-14 w-14 overflow-hidden rounded-full bg-slate-100 ring-1 ring-slate-200">
                {item.photo ? (
                  <img src={item.photo} alt="" className="h-full w-full object-cover" loading="lazy" />
                ) : (
                  <img src={PLACEMENT_IMAGES[index % PLACEMENT_IMAGES.length]} alt="" className="h-full w-full object-cover" loading="lazy" />
                )}
              </div>
              <div>
                <h3 className="font-semibold text-slate-900">{item.designation || item.name}</h3>
                <p className="mt-1 text-sm text-slate-700">{item.company}{item.location ? ` · ${item.location}` : ""}</p>
                <p className="mt-1 text-sm text-slate-500">{[item.name, item.package].filter(Boolean).join(" · ")}</p>
              </div>
            </article>
          ))}
        </div>
      </section>
    );
  }
  if (variant === "tiles") {
    return (
      <section id="placements" className="scroll-mt-24 md:col-span-3">
        <h2 className="mb-4 text-lg font-semibold text-slate-900">{copy.placementsTitle}</h2>
        <PlacementCards copy={copy} cardClass="flex h-full flex-col rounded-3xl bg-white p-6 ring-1 ring-slate-200/80" />
      </section>
    );
  }
  if (variant === "page") {
    return (
      <section id="placements" className="scroll-mt-24 border-t border-slate-200 bg-white px-4 py-10 sm:px-6 sm:py-14 lg:px-10">
        <h2 className="text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{copy.placementsTitle}</h2>
        <PlacementCards copy={copy} cardClass={card} />
      </section>
    );
  }
  const list = copy.placements.slice(0, 6);
  return (
    <section id="placements" className="scroll-mt-24 bg-gradient-to-b from-white to-slate-50/90">
      <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-12">
        <div className="max-w-2xl">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Placements</p>
          <h2 className="mt-1.5 text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{copy.placementsTitle}</h2>
        </div>
        <ul className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {list.map((item, index) => {
            const photo = (item.photo || "").trim();
            const initial = (item.name || item.designation || "?").slice(0, 1).toUpperCase();
            return (
              <li
                key={`${item.company}-${item.name}-${index}`}
                className="campus-card campus-placement-card group relative flex h-full flex-col overflow-hidden rounded-2xl bg-white text-center shadow-sm ring-1 ring-slate-200/80 transition duration-200 hover:-translate-y-0.5 hover:shadow-md"
              >
                <div className="relative flex flex-col items-center bg-gradient-to-b from-brand-50/70 via-white to-white px-3 pb-1 pt-5">
                  <span className="campus-placed-stamp" aria-hidden>
                    Placed
                  </span>
                  <div className="relative h-20 w-20 overflow-hidden rounded-full bg-slate-100 ring-2 ring-white shadow-md ring-offset-2 ring-offset-brand-50/40">
                    {photo ? (
                      <img
                        src={photo}
                        alt={item.name || "Candidate"}
                        className="h-full w-full object-cover object-top transition duration-500 group-hover:scale-[1.04]"
                        loading="lazy"
                      />
                    ) : (
                      <span className="flex h-full w-full items-center justify-center bg-brand-50 text-xl font-semibold text-brand-700">
                        {initial}
                      </span>
                    )}
                  </div>
                  {item.package ? (
                    <span className="mt-3 inline-flex rounded-full bg-brand-600 px-2.5 py-0.5 text-[10px] font-semibold text-white shadow-sm">
                      {item.package}
                    </span>
                  ) : null}
                </div>
                <div className="flex flex-1 flex-col items-center px-3 pb-4 pt-2">
                  <p className="w-full truncate text-sm font-semibold tracking-tight text-slate-900">{item.name}</p>
                  <h3 className="mt-0.5 line-clamp-2 text-xs font-medium text-slate-600">
                    {item.designation || "Placement"}
                  </h3>
                  <p className="mt-2 flex max-w-full items-center justify-center gap-1 text-[11px] text-slate-500">
                    <Building2 className="h-3 w-3 shrink-0 text-slate-400" aria-hidden />
                    <span className="truncate">{item.company}</span>
                  </p>
                  {item.location ? (
                    <p className="mt-0.5 truncate text-[11px] text-slate-400">{item.location}</p>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}

export function ReviewsSection({ copy, variant }: { copy: Copy; variant: ReturnType<typeof storyBlockVariant> }) {
  if (!copy.reviews.length) return null;
  const card = "flex h-full flex-col rounded-xl bg-white p-5 shadow-sm ring-1 ring-slate-200/70";
  if (variant === "editorial") {
    return (
      <section id="reviews" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
        <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.reviewsTitle}</h2>
        <div className="mt-6 space-y-6">
          {copy.reviews.map((item, index) => (
            <blockquote key={`${item.name}-${index}`} className="border-l-4 border-brand-600 pl-5">
              <p className="text-base leading-7 text-slate-700">“{item.quote}”</p>
              <footer className="mt-2 flex items-center gap-2 text-sm text-slate-500">
                {item.photo ? (
                  <img src={item.photo} alt="" className="h-8 w-8 rounded-full object-cover ring-1 ring-slate-200" loading="lazy" />
                ) : null}
                <span>{[item.name, item.detail].filter(Boolean).join(" · ")}</span>
              </footer>
            </blockquote>
          ))}
        </div>
      </section>
    );
  }
  if (variant === "tiles") {
    return (
      <section id="reviews" className="scroll-mt-24 md:col-span-3">
        <h2 className="mb-4 text-lg font-semibold text-slate-900">{copy.reviewsTitle}</h2>
        <ReviewCards copy={copy} cardClass="flex h-full flex-col rounded-3xl bg-white p-6 ring-1 ring-slate-200/80" />
      </section>
    );
  }
  if (variant === "page") {
    return (
      <section id="reviews" className="scroll-mt-24 bg-app-page px-4 py-10 sm:px-6 sm:py-14 lg:px-10">
        <h2 className="text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{copy.reviewsTitle}</h2>
        <ReviewCards copy={copy} cardClass={card} />
      </section>
    );
  }
  return (
    <section id="reviews" className="scroll-mt-24 relative overflow-hidden border-y border-slate-200/60 bg-slate-50/80">
      <div className="pointer-events-none absolute inset-y-0 right-0 hidden w-2/5 bg-gradient-to-l from-brand-50/80 to-transparent lg:block" aria-hidden />
      <div className="relative mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-12">
        <div className="max-w-2xl">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Voices</p>
          <h2 className="mt-1.5 text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{copy.reviewsTitle}</h2>
        </div>
        <ReviewCards copy={copy} cardClass={card} />
      </div>
    </section>
  );
}

function coursesShellClass(layout: SiteLayoutId): string {
  switch (layout) {
    case "studio":
      return "scroll-mt-24 md:col-span-3";
    case "editorial":
      return "scroll-mt-24 mt-14 border-t border-slate-200 pt-10";
    case "split":
      return "scroll-mt-24 border-t border-slate-200 px-4 py-10 sm:px-6 sm:py-14 lg:px-10";
    default:
      return "scroll-mt-24 border-t border-slate-200/60 bg-gradient-to-b from-slate-50/80 via-white to-white";
  }
}

export function CampusCoursesSection({
  campus,
  copy,
  catalog,
  layout,
}: {
  campus: CampusPublic;
  copy: Copy;
  catalog: CampusCatalog;
  layout: SiteLayoutId;
}) {
  if (!isSectionEnabled(campus, "courses") || !catalog.courses.length) return null;
  const title = copy.coursesTitle || "Our courses";
  const intro = copy.coursesIntro;
  const limit = sectionHomeCount(campus.section_home_counts, "courses");
  const inner = (
    <div className={layout === "classic" || layout === "spotlight" ? "mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-12" : ""}>
      {layout !== "editorial" && (
        <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-2">
          <div className="min-w-0 max-w-xl">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Courses</p>
            <h2 className="mt-1.5 text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{title}</h2>
            {intro ? <p className="mt-1.5 line-clamp-2 text-sm leading-6 text-slate-600">{intro}</p> : null}
          </div>
          <Link
            to="/courses"
            className="inline-flex shrink-0 items-center gap-1 rounded-full bg-white px-3 py-1.5 text-sm font-semibold text-brand-700 ring-1 ring-slate-200/80 transition hover:bg-brand-50 hover:ring-brand-200"
          >
            View all courses
            <span aria-hidden>→</span>
          </Link>
        </div>
      )}
      {layout === "editorial" && (
        <>
          <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{title}</h2>
          {intro ? <p className="mt-2 text-sm leading-7 text-slate-600">{intro}</p> : null}
        </>
      )}
      <CourseGrid courses={catalog.courses} layout={layout} limit={limit} />
      {layout === "editorial" ? (
        <p className="mt-6">
          <Link to="/courses" className="text-sm font-semibold text-brand-700 hover:underline">
            View all courses
          </Link>
        </p>
      ) : null}
    </div>
  );
  return (
    <section id="courses" className={coursesShellClass(layout)}>
      {inner}
    </section>
  );
}

function CourseGrid({
  courses,
  layout,
  limit,
}: {
  courses: Record<string, unknown>[];
  layout: SiteLayoutId;
  limit: number;
}) {
  // Classic home: 8 courses in a 4×2 grid. Other layouts keep their own caps.
  const max =
    layout === "spotlight" ? Math.min(3, limit)
    : layout === "classic" ? Math.min(8, limit)
    : limit;
  const slice = courses.slice(0, max);
  if (layout === "editorial") {
    return (
      <div className="mt-6 divide-y divide-slate-200">
        {slice.map((course) => (
          <article key={String(course.id)} className="grid gap-2 py-6 sm:grid-cols-[11rem_1fr]">
            <h3 className="font-semibold text-slate-900">{courseTitle(course)}</h3>
            <p className="text-sm leading-7 text-slate-600">{courseSummary(course)}</p>
          </article>
        ))}
      </div>
    );
  }
  if (layout === "split") {
    return (
      <ol className="mt-8 divide-y divide-slate-200">
        {slice.map((course, index) => (
          <li key={String(course.id)} className="grid gap-2 py-5 sm:grid-cols-[4rem_1fr]">
            <span className="text-sm font-semibold text-brand-700">0{index + 1}</span>
            <div>
              <h3 className="font-semibold text-slate-900">{courseTitle(course)}</h3>
              {courseSummary(course) ? (
                <p className="mt-1 text-sm leading-6 text-slate-600">{courseSummary(course)}</p>
              ) : null}
            </div>
          </li>
        ))}
      </ol>
    );
  }
  const elevated = layout === "studio" || layout === "spotlight";
  const classic = layout === "classic";
  return (
    <div
      className={cx(
        "mt-6",
        classic
          ? "grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4"
          : `grid gap-4 ${layout === "spotlight" ? "md:grid-cols-3" : "sm:grid-cols-2 lg:grid-cols-3"}`,
      )}
    >
      {slice.map((course) => {
        const cover = String(course.cover_url || course.image || "").trim();
        const duration = String(course.duration_label || "").trim();
        const level = String(course.level || "").trim();
        const category = String(course.category || "").trim();
        return (
          <article
            key={String(course.id)}
            className={cx(
              "group campus-card flex h-full flex-col overflow-hidden rounded-xl bg-white ring-1 ring-slate-200/70 transition duration-200",
              elevated ? "shadow-lg" : "shadow-sm hover:-translate-y-0.5 hover:shadow-md hover:ring-slate-300/80",
            )}
          >
            <div className="relative aspect-[16/10] overflow-hidden bg-slate-100">
              <img
                src={cover || "/institute-hero.jpg"}
                alt=""
                className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.03]"
                loading="lazy"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-slate-950/40 via-transparent to-transparent" aria-hidden />
              <div className="absolute bottom-2.5 left-2.5 flex flex-wrap gap-1">
                {duration ? (
                  <span className="rounded-md bg-white/95 px-2 py-0.5 text-[10px] font-semibold text-slate-800">
                    {duration}
                  </span>
                ) : null}
                {level ? (
                  <span className="rounded-md bg-brand-600/95 px-2 py-0.5 text-[10px] font-semibold text-white">
                    {level}
                  </span>
                ) : null}
              </div>
            </div>
            <div className="flex flex-1 flex-col p-4">
              {category ? (
                <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-brand-700">{category}</p>
              ) : null}
              <h3 className="mt-1 line-clamp-2 text-base font-semibold tracking-tight text-slate-900">{courseTitle(course)}</h3>
              {courseSummary(course) ? (
                <p className="mt-1.5 line-clamp-2 text-sm leading-6 text-slate-600">{courseSummary(course)}</p>
              ) : null}
              <Link
                to={coursePath(course)}
                className="mt-auto inline-flex items-center gap-1 pt-3 text-sm font-semibold text-brand-700 transition group-hover:gap-1.5"
              >
                View course
                <span aria-hidden>→</span>
              </Link>
            </div>
          </article>
        );
      })}
    </div>
  );
}

export function CampusGalleryStrip({
  campus,
  copy,
  catalog,
}: {
  campus: CampusPublic;
  copy: Copy;
  catalog: CampusCatalog;
}) {
  if (!isSectionEnabled(campus, "gallery") || !catalog.gallery.length) return null;
  const title = copy.galleryTitle || "Gallery";
  // Home preview: compact 2 rows × 5 images (10 max). Full set lives on /gallery.
  const limit = Math.min(10, sectionHomeCount(campus.section_home_counts, "gallery"));
  const preview = catalog.gallery.slice(0, limit);
  const remaining = Math.max(0, catalog.gallery.length - preview.length);
  return (
    <section id="gallery" className="scroll-mt-24 border-t border-slate-200/70 bg-gradient-to-b from-white to-slate-50/80">
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-10">
        <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-2">
          <div className="min-w-0 max-w-xl">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">Campus life</p>
            <h2 className="mt-1 text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">{title}</h2>
            {copy.galleryIntro ? (
              <p className="mt-1 line-clamp-1 text-sm text-slate-600">{copy.galleryIntro}</p>
            ) : null}
          </div>
          <Link
            to="/gallery"
            className="inline-flex shrink-0 items-center gap-1 rounded-full bg-white px-3 py-1.5 text-sm font-semibold text-brand-700 ring-1 ring-slate-200/80 transition hover:bg-brand-50 hover:ring-brand-200"
          >
            {remaining > 0 ? `View all ${catalog.gallery.length}` : "View gallery"}
            <span aria-hidden>→</span>
          </Link>
        </div>
        <ul className="mt-5 grid grid-cols-2 gap-1.5 sm:grid-cols-5 sm:gap-2">
          {preview.map((item) => {
            const url = String(item.url || "");
            if (!url) return null;
            const caption = String(item.title || item.alt || "").trim();
            return (
              <li key={String(item.id)} className="group relative overflow-hidden rounded-lg bg-slate-100 ring-1 ring-slate-200/60">
                <img
                  src={url}
                  alt={String(item.alt || item.title || "")}
                  className="aspect-[4/3] w-full object-cover transition duration-300 group-hover:scale-[1.04]"
                  loading="lazy"
                />
                {caption ? (
                  <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-slate-950/70 via-slate-950/20 to-transparent px-1.5 pb-1.5 pt-5">
                    <p className="truncate text-[10px] font-medium leading-tight text-white/95 sm:text-[11px]">{caption}</p>
                  </div>
                ) : null}
              </li>
            );
          })}
        </ul>
        {remaining > 0 ? (
          <p className="mt-3 text-center text-xs text-slate-500 sm:text-sm">
            +{remaining} more ·{" "}
            <Link to="/gallery" className="font-semibold text-brand-700 hover:underline">
              view full gallery
            </Link>
          </p>
        ) : null}
      </div>
    </section>
  );
}

export function CampusStorySections({
  campus,
  copy,
}: {
  campus: CampusPublic;
  copy: Copy;
}) {
  const placementsOn = isSectionEnabled(campus, "placements") && copy.placements.length > 0;
  const reviewsOn = isSectionEnabled(campus, "reviews") && copy.reviews.length > 0;
  if (!placementsOn && !reviewsOn) return null;
  const pVariant = storyBlockVariant(sectionLayoutId(campus, "placements"));
  const rVariant = storyBlockVariant(sectionLayoutId(campus, "reviews"));
  return (
    <>
      {placementsOn ? <PlacementsSection copy={copy} variant={pVariant} /> : null}
      {reviewsOn ? <ReviewsSection copy={copy} variant={rVariant} /> : null}
    </>
  );
}

export function CampusAdvantageSection({ campus, copy }: { campus: CampusPublic; copy: Copy }) {
  if (!isSectionEnabled(campus, "advantage") || !copy.advantages.length) return null;
  const variant = advantageBlockVariant(sectionLayoutId(campus, "advantage"));
  return <AdvantageBlock copy={copy} variant={variant} />;
}