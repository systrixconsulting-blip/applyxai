import { Heart } from "lucide-react";
import type { CSSProperties, ReactNode } from "react";
import { Link } from "react-router-dom";
import { homeFor, useSession } from "../../auth/session";
import { campusPageCopy } from "../../lib/campusPage";
import { siteLayout, type SiteLayoutId } from "../../lib/siteLayouts";
import type { CampusPublic } from "../../types";

const TYPE_LABELS: Record<string, string> = {
  TRAINING_CENTRE: "Training centre",
  COLLEGE: "College",
  SCHOOL: "School",
  IT_TRAINING: "IT training",
  COACHING: "Coaching",
  UNIVERSITY: "University",
  CORPORATE_LEARNING: "Corporate learning",
  OTHER: "Campus",
};

type Copy = ReturnType<typeof campusPageCopy>;

export type CampusHomeModel = {
  campus: CampusPublic;
  copy: Copy;
  kind: string;
  ctaHref: string;
  bannerStyle?: CSSProperties;
};

function typeLabel(value: string): string {
  return TYPE_LABELS[value] ?? "Campus";
}

function monogram(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  const letters = (parts[0]?.[0] ?? "C") + (parts[1]?.[0] ?? "");
  return letters.toUpperCase();
}

export function CampusMark({ campus, light = false }: { campus: CampusPublic; light?: boolean }) {
  const name = campus.display_name;
  if (campus.logo_url) {
    return <img src={campus.logo_url} alt="" className="h-10 w-10 rounded-xl object-cover ring-1 ring-white/30" />;
  }
  return (
    <span
      className={
        light
          ? "flex h-10 w-10 items-center justify-center rounded-xl bg-white/15 text-sm font-semibold"
          : "flex h-10 w-10 items-center justify-center rounded-xl bg-brand-600 text-sm font-semibold text-white"
      }
      aria-hidden
    >
      {monogram(name)}
    </span>
  );
}

export function CampusBar({ campus, nav = false }: { campus: CampusPublic; nav?: boolean }) {
  const { data: user } = useSession();
  const home = user ? homeFor(user) : null;
  const action = home ?? "/login";
  const actionLabel = home ? "Open workspace" : "Sign in";
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <Link to="/" className="flex min-w-0 items-center gap-3 font-semibold text-slate-900">
          <CampusMark campus={campus} />
          <span className="truncate">{campus.display_name}</span>
        </Link>
        {nav && (
          <nav className="hidden items-center gap-6 text-sm text-slate-600 md:flex" aria-label="Campus">
            <a href="#programs" className="hover:text-slate-900">Programs</a>
            <a href="#advantage" className="hover:text-slate-900">Advantage</a>
            <a href="#placements" className="hover:text-slate-900">Placements</a>
            <a href="#reviews" className="hover:text-slate-900">Reviews</a>
            <a href="#join" className="hover:text-slate-900">How to join</a>
            <a href="#contact" className="hover:text-slate-900">Contact</a>
          </nav>
        )}
        <Link to={action} className="inline-flex items-center rounded-lg bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700">
          {actionLabel}
        </Link>
      </div>
      {nav && (
        <nav className="flex gap-4 border-t border-slate-200/80 px-4 py-2 text-sm text-slate-600 md:hidden" aria-label="Campus">
          <a href="#programs" className="hover:text-slate-900">Programs</a>
          <a href="#advantage" className="hover:text-slate-900">Advantage</a>
          <a href="#placements" className="hover:text-slate-900">Placements</a>
          <a href="#reviews" className="hover:text-slate-900">Reviews</a>
          <a href="#join" className="hover:text-slate-900">How to join</a>
          <a href="#contact" className="hover:text-slate-900">Contact</a>
        </nav>
      )}
    </header>
  );
}

function safeCta(raw: string | undefined): string {
  const value = (raw || "").trim();
  if (value.startsWith("/") && !value.startsWith("//")) return value;
  try {
    const url = new URL(value);
    if (url.protocol === "https:") return url.href;
  } catch {
    return "";
  }
  return "";
}

function Cta({ href, className, children }: { href: string; className: string; children: ReactNode }) {
  if (href.startsWith("/")) return <Link to={href} className={className}>{children}</Link>;
  return <a href={href} className={className}>{children}</a>;
}

function Notices({ campus }: { campus: CampusPublic }) {
  if (!campus.setup_pending && !campus.suspended) return null;
  return (
    <div className="mx-auto max-w-6xl px-4 pt-8 sm:px-6">
      {campus.setup_pending && (
        <p className="rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-900 ring-1 ring-amber-200">
          {campus.display_name} is still being set up. You can look around now. Seats open after the campus is approved.
        </p>
      )}
      {campus.suspended && (
        <p className="mt-3 rounded-xl bg-red-50 px-4 py-3 text-sm text-red-800 ring-1 ring-red-200">
          {campus.display_name} is paused. Sign-in stays available, and new seats are on hold.
        </p>
      )}
    </div>
  );
}

function PoweredBy() {
  return (
    <a href="https://applyxai.com" className="inline-flex items-center gap-1.5 text-white hover:text-white">
      <Heart className="h-3.5 w-3.5 fill-rose-500 text-rose-500" aria-hidden />
      Powered by applyxai.com
    </a>
  );
}

function Footer({ campus, copy, light = false }: { campus: CampusPublic; copy: Copy; light?: boolean }) {
  return (
    <footer className={light ? "mt-auto border-t border-slate-200 bg-white text-slate-600" : "mt-auto bg-slate-950 text-slate-300"}>
      <div className="mx-auto flex max-w-6xl flex-wrap items-start justify-between gap-6 px-4 py-10 sm:px-6">
        <div>
          <p className={light ? "text-base font-semibold text-slate-900" : "text-base font-semibold text-white"}>{campus.display_name}</p>
          <p className="mt-1 text-sm">{campus.hostname}</p>
        </div>
        <div className="flex gap-4 text-sm">
          <Link to="/privacy" className={light ? "hover:text-slate-900" : "hover:text-white"}>Privacy</Link>
          <Link to="/terms" className={light ? "hover:text-slate-900" : "hover:text-white"}>Terms</Link>
        </div>
      </div>
      <div className={light ? "border-t border-slate-200" : "border-t border-white/10"}>
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-4 text-sm sm:px-6">
          <p>{copy.copyright}</p>
          {light ? (
            <a href="https://applyxai.com" className="inline-flex items-center gap-1.5 text-slate-900">
              <Heart className="h-3.5 w-3.5 fill-rose-500 text-rose-500" aria-hidden />
              Powered by applyxai.com
            </a>
          ) : <PoweredBy />}
        </div>
      </div>
    </footer>
  );
}

function AdvantageBlock({ copy, variant }: { copy: Copy; variant: "band" | "page" | "light" | "editorial" | "tiles" }) {
  if (variant === "editorial") {
    return (
      <section id="advantage" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
        <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.advantagesTitle}</h2>
        <div className="mt-6 divide-y divide-slate-200">
          {copy.advantages.map((item) => (
            <article key={item.title} className="grid gap-2 py-6 sm:grid-cols-[11rem_1fr]">
              <h3 className="font-semibold text-slate-900">{item.title}</h3>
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
            <article key={item.title} className="rounded-3xl bg-slate-950 p-6 text-white">
              <p className="text-xs font-semibold text-white/50">0{index + 1}</p>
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
      <section id="advantage" className="scroll-mt-24 border-t border-slate-200 bg-slate-950 px-6 py-14 text-white sm:px-10">
        <h2 className="text-2xl font-semibold tracking-tight">{copy.advantagesTitle}</h2>
        <div className="mt-8 grid gap-8 md:grid-cols-3">
          {copy.advantages.map((item, index) => (
            <article key={item.title}>
              <p className="text-sm font-semibold text-white/50">0{index + 1}</p>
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
              <article key={item.title}>
                <p className="text-sm font-semibold text-brand-700">0{index + 1}</p>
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
    <section id="advantage" className="scroll-mt-24 bg-slate-950 text-white">
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <h2 className="text-2xl font-semibold tracking-tight">{copy.advantagesTitle}</h2>
        <div className="mt-8 grid gap-8 md:grid-cols-3">
          {copy.advantages.map((item, index) => (
            <article key={item.title}>
              <p className="text-sm font-semibold text-white/50">0{index + 1}</p>
              <h3 className="mt-2 text-base font-semibold">{item.title}</h3>
              <p className="mt-2 text-sm leading-6 text-white/75">{item.body}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}

function PlacementCards({ copy, cardClass }: { copy: Copy; cardClass: string }) {
  return (
    <div className="mt-6 grid gap-4 md:grid-cols-3">
      {copy.placements.map((item, index) => (
        <article key={`${item.role}-${index}`} className={cardClass}>
          <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">{item.year}</p>
          <h3 className="mt-3 text-lg font-semibold tracking-tight text-slate-900">{item.role}</h3>
          <p className="mt-1 text-sm font-medium text-slate-700">{item.company}</p>
          <p className="mt-5 text-sm text-slate-500">{item.student}</p>
        </article>
      ))}
    </div>
  );
}

function ReviewCards({ copy, cardClass }: { copy: Copy; cardClass: string }) {
  return (
    <div className="mt-6 grid gap-4 md:grid-cols-3">
      {copy.reviews.map((item, index) => (
        <article key={`${item.name}-${index}`} className={cardClass}>
          <p className="text-sm leading-6 text-slate-700">“{item.quote}”</p>
          <p className="mt-5 text-sm font-semibold text-slate-900">{item.name}</p>
          <p className="text-xs text-slate-500">{item.detail}</p>
        </article>
      ))}
    </div>
  );
}

function StorySections({ copy, variant }: { copy: Copy; variant: "classic" | "page" | "editorial" | "tiles" }) {
  const card = "flex h-full flex-col rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80";
  if (variant === "editorial") {
    return (
      <>
        <section id="placements" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
          <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.placementsTitle}</h2>
          <div className="mt-6 divide-y divide-slate-200">
            {copy.placements.map((item, index) => (
              <article key={`${item.role}-${index}`} className="grid gap-2 py-6 sm:grid-cols-[8rem_1fr]">
                <p className="text-sm font-semibold text-brand-700">{item.year}</p>
                <div>
                  <h3 className="font-semibold text-slate-900">{item.role}</h3>
                  <p className="mt-1 text-sm text-slate-700">{item.company}</p>
                  <p className="mt-1 text-sm text-slate-500">{item.student}</p>
                </div>
              </article>
            ))}
          </div>
        </section>
        <section id="reviews" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
          <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.reviewsTitle}</h2>
          <div className="mt-6 space-y-6">
            {copy.reviews.map((item, index) => (
              <blockquote key={`${item.name}-${index}`} className="border-l-4 border-brand-600 pl-5">
                <p className="text-base leading-7 text-slate-700">“{item.quote}”</p>
                <footer className="mt-2 text-sm text-slate-500">{item.name} · {item.detail}</footer>
              </blockquote>
            ))}
          </div>
        </section>
      </>
    );
  }
  if (variant === "tiles") {
    return (
      <>
        <section id="placements" className="scroll-mt-24 md:col-span-3">
          <h2 className="mb-4 text-lg font-semibold text-slate-900">{copy.placementsTitle}</h2>
          <PlacementCards copy={copy} cardClass="flex h-full flex-col rounded-3xl bg-white p-6 ring-1 ring-slate-200/80" />
        </section>
        <section id="reviews" className="scroll-mt-24 md:col-span-3">
          <h2 className="mb-4 text-lg font-semibold text-slate-900">{copy.reviewsTitle}</h2>
          <ReviewCards copy={copy} cardClass="flex h-full flex-col rounded-3xl bg-white p-6 ring-1 ring-slate-200/80" />
        </section>
      </>
    );
  }
  if (variant === "page") {
    return (
      <>
        <section id="placements" className="scroll-mt-24 border-t border-slate-200 bg-white px-6 py-14 sm:px-10">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">{copy.placementsTitle}</h2>
          <PlacementCards copy={copy} cardClass={card} />
        </section>
        <section id="reviews" className="scroll-mt-24 bg-app-page px-6 py-14 sm:px-10">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">{copy.reviewsTitle}</h2>
          <ReviewCards copy={copy} cardClass={card} />
        </section>
      </>
    );
  }
  return (
    <>
      <section id="placements" className="scroll-mt-24 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">{copy.placementsTitle}</h2>
          <PlacementCards copy={copy} cardClass={card} />
        </div>
      </section>
      <section id="reviews" className="scroll-mt-24 bg-slate-50">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">{copy.reviewsTitle}</h2>
          <ReviewCards copy={copy} cardClass={card} />
        </div>
      </section>
    </>
  );
}

function ContactLines({ campus }: { campus: CampusPublic }) {
  if (!campus.support_email && !campus.phone) return null;
  return (
    <div className="mt-4 space-y-2 text-sm font-medium">
      {campus.support_email && <p><a className="underline" href={`mailto:${campus.support_email}`}>{campus.support_email}</a></p>}
      {campus.phone && <p>{campus.phone}</p>}
    </div>
  );
}

function ClassicLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, bannerStyle } = model;
  return (
    <div data-layout="classic" className="flex min-h-screen flex-col">
      <CampusBar campus={campus} nav />
      <main className="flex-1">
        <section className="relative overflow-hidden bg-brand-700 text-white" style={bannerStyle}>
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-[1.2fr_0.8fr] lg:items-center lg:py-24">
            <div>
              <p className="text-sm font-medium uppercase tracking-[0.18em] text-white/70">{kind}</p>
              <h1 className="mt-3 max-w-xl text-4xl font-semibold tracking-tight sm:text-5xl">{copy.headline}</h1>
              <p className="mt-4 max-w-lg text-lg leading-8 text-white/85">{copy.tagline}</p>
              <div className="mt-8 flex flex-wrap gap-3">
                <Cta href={ctaHref} className="inline-flex items-center rounded-lg bg-white px-4 py-2.5 text-sm font-medium text-brand-700 hover:bg-brand-50">{copy.ctaLabel}</Cta>
                <Link to="/register" className="inline-flex items-center rounded-lg px-4 py-2.5 text-sm font-medium text-white ring-1 ring-white/40 hover:bg-white/10">Create a student account</Link>
              </div>
            </div>
            <aside className="rounded-3xl bg-white/10 p-6 ring-1 ring-white/20 backdrop-blur-sm">
              <p className="text-sm font-medium text-white/70">For invited students</p>
              <p className="mt-2 text-2xl font-semibold tracking-tight">{campus.display_name}</p>
              <p className="mt-3 break-all text-sm text-white/80">{campus.hostname}</p>
              <ul className="mt-5 space-y-2 text-sm leading-6 text-white/85">
                <li>Only people invited by this campus can sign in.</li>
                <li>Your seat, practice, and applications stay with this campus.</li>
              </ul>
            </aside>
          </div>
        </section>
        <Notices campus={campus} />
        <section id="programs" className="scroll-mt-24 mx-auto max-w-6xl px-4 py-16 sm:px-6">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">{copy.highlightsTitle}</h2>
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            {copy.highlights.map((item, index) => (
              <article key={item.title} className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80">
                <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">0{index + 1}</p>
                <h3 className="mt-2 text-base font-semibold text-slate-900">{item.title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-600">{item.body}</p>
              </article>
            ))}
          </div>
        </section>
        <AdvantageBlock copy={copy} variant="band" />
        <StorySections copy={copy} variant="classic" />
        <section id="join" className="scroll-mt-24 border-y border-slate-200/80 bg-white">
          <div className="mx-auto grid max-w-6xl gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2">
            <div>
              <h2 className="text-2xl font-semibold tracking-tight">{copy.stepsTitle}</h2>
              <ol className="mt-6 space-y-4">
                {copy.steps.map((step, index) => (
                  <li key={step} className="flex gap-4">
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-600 text-sm font-semibold text-white">{index + 1}</span>
                    <p className="pt-1 text-sm leading-6 text-slate-600">{step}</p>
                  </li>
                ))}
              </ol>
            </div>
            <div id="contact" className="scroll-mt-24 rounded-3xl bg-brand-50 p-6 ring-1 ring-brand-100">
              <h2 className="text-lg font-semibold text-brand-900">{copy.contactTitle}</h2>
              <p className="mt-3 text-sm leading-6 text-brand-900/80">{copy.contactNote}</p>
              <div className="text-brand-900"><ContactLines campus={campus} /></div>
            </div>
          </div>
        </section>
      </main>
      <Footer campus={campus} copy={copy} />
    </div>
  );
}

function SplitLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref } = model;
  return (
    <div data-layout="split" className="flex min-h-screen flex-col lg:flex-row">
      <aside className="bg-brand-700 text-white lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-80 lg:shrink-0 lg:flex-col lg:justify-between">
        <div className="px-6 py-8">
          <CampusMark campus={campus} light />
          <p className="mt-8 text-xs font-medium uppercase tracking-[0.2em] text-white/70">{kind}</p>
          <p className="mt-2 text-3xl font-semibold tracking-tight">{campus.display_name}</p>
          <nav className="mt-8 flex flex-col gap-3 text-sm text-white/85" aria-label="Campus">
            <a href="#programs" className="hover:text-white">Programs</a>
            <a href="#advantage" className="hover:text-white">Advantage</a>
            <a href="#placements" className="hover:text-white">Placements</a>
            <a href="#reviews" className="hover:text-white">Reviews</a>
            <a href="#join" className="hover:text-white">How to join</a>
            <a href="#contact" className="hover:text-white">Contact</a>
          </nav>
        </div>
        <div className="px-6 py-6 text-sm text-white/80">
          <p className="break-all">{campus.hostname}</p>
          <ContactLines campus={campus} />
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col bg-white">
        <header className="flex items-center justify-between border-b border-slate-200 px-6 py-4 lg:justify-end">
          <span className="font-semibold text-slate-900 lg:hidden">{campus.display_name}</span>
          <Cta href={ctaHref} className="inline-flex items-center rounded-lg bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700">{copy.ctaLabel}</Cta>
        </header>
        <main className="flex-1">
          <Notices campus={campus} />
          <section className="px-6 py-14 sm:px-10 lg:py-20">
            <h1 className="max-w-2xl text-4xl font-semibold tracking-tight text-slate-900 sm:text-5xl">{copy.headline}</h1>
            <p className="mt-4 max-w-xl text-lg leading-8 text-slate-600">{copy.tagline}</p>
            <div className="mt-8">
              <Cta href={ctaHref} className="inline-flex items-center rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-700">{copy.ctaLabel}</Cta>
            </div>
          </section>
          <section id="programs" className="scroll-mt-24 border-t border-slate-200 px-6 py-14 sm:px-10">
            <h2 className="text-2xl font-semibold tracking-tight">{copy.highlightsTitle}</h2>
            <ol className="mt-8 divide-y divide-slate-200">
              {copy.highlights.map((item, index) => (
                <li key={item.title} className="grid gap-2 py-5 sm:grid-cols-[4rem_1fr]">
                  <span className="text-sm font-semibold text-brand-700">0{index + 1}</span>
                  <div>
                    <h3 className="font-semibold text-slate-900">{item.title}</h3>
                    <p className="mt-1 text-sm leading-6 text-slate-600">{item.body}</p>
                  </div>
                </li>
              ))}
            </ol>
          </section>
          <AdvantageBlock copy={copy} variant="page" />
          <StorySections copy={copy} variant="page" />
          <section id="join" className="scroll-mt-24 bg-app-page px-6 py-14 sm:px-10">
            <h2 className="text-2xl font-semibold tracking-tight">{copy.stepsTitle}</h2>
            <ol className="mt-8 grid gap-6 md:grid-cols-3">
              {copy.steps.map((step, index) => (
                <li key={step}>
                  <p className="text-3xl font-semibold text-brand-600">{index + 1}</p>
                  <p className="mt-2 text-sm leading-6 text-slate-600">{step}</p>
                </li>
              ))}
            </ol>
          </section>
          <section id="contact" className="scroll-mt-24 px-6 py-14 sm:px-10">
            <h2 className="text-2xl font-semibold tracking-tight">{copy.contactTitle}</h2>
            <p className="mt-3 max-w-xl text-sm leading-6 text-slate-600">{copy.contactNote}</p>
          </section>
        </main>
        <Footer campus={campus} copy={copy} light />
      </div>
    </div>
  );
}

function EditorialLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, bannerStyle } = model;
  return (
    <div data-layout="editorial" className="flex min-h-screen flex-col bg-white">
      <header className="mx-auto flex w-full max-w-3xl items-center justify-between px-6 py-8">
        <Link to="/" className="text-sm font-semibold tracking-wide text-slate-900">{campus.display_name}</Link>
        <Cta href={ctaHref} className="text-sm font-medium text-brand-700 hover:underline">{copy.ctaLabel}</Cta>
      </header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-6 pb-20">
        <p className="text-xs font-medium uppercase tracking-[0.22em] text-brand-700">{kind}</p>
        <h1 className="mt-5 text-4xl font-semibold tracking-tight text-slate-900 sm:text-6xl">{copy.headline}</h1>
        <p className="mt-6 text-xl leading-8 text-slate-600">{copy.tagline}</p>
        <div className="mt-8">
          <Cta href={ctaHref} className="inline-flex items-center border-b-2 border-brand-600 pb-1 text-sm font-semibold text-slate-900">{copy.ctaLabel}</Cta>
        </div>
        {bannerStyle && <div className="mt-10 h-56 rounded-2xl bg-brand-700 bg-cover bg-center" style={bannerStyle} />}
        <Notices campus={campus} />
        <section id="programs" className="scroll-mt-24 mt-14 border-t border-slate-200 pt-10">
          <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.highlightsTitle}</h2>
          <div className="mt-6 divide-y divide-slate-200">
            {copy.highlights.map((item) => (
              <article key={item.title} className="grid gap-2 py-6 sm:grid-cols-[11rem_1fr]">
                <h3 className="font-semibold text-slate-900">{item.title}</h3>
                <p className="text-sm leading-7 text-slate-600">{item.body}</p>
              </article>
            ))}
          </div>
        </section>
        <AdvantageBlock copy={copy} variant="editorial" />
        <StorySections copy={copy} variant="editorial" />
        <section id="join" className="scroll-mt-24 mt-4 border-t border-slate-200 pt-10">
          <h2 className="text-sm font-semibold uppercase tracking-[0.18em] text-slate-500">{copy.stepsTitle}</h2>
          <ol className="mt-6 space-y-6">
            {copy.steps.map((step, index) => (
              <li key={step} className="flex gap-5">
                <span className="text-2xl font-semibold text-brand-600">{index + 1}</span>
                <p className="pt-1 text-base leading-7 text-slate-700">{step}</p>
              </li>
            ))}
          </ol>
        </section>
        <section id="contact" className="scroll-mt-24 mt-10 border-l-4 border-brand-600 pl-5">
          <h2 className="text-lg font-semibold">{copy.contactTitle}</h2>
          <p className="mt-2 text-sm leading-7 text-slate-600">{copy.contactNote}</p>
          <ContactLines campus={campus} />
        </section>
      </main>
      <Footer campus={campus} copy={copy} light />
    </div>
  );
}

function SpotlightLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, bannerStyle } = model;
  return (
    <div data-layout="spotlight" className="flex min-h-screen flex-col">
      <section className="relative flex min-h-[78vh] items-center justify-center bg-brand-700 px-4 text-center text-white" style={bannerStyle}>
        <div className="absolute inset-x-0 top-0">
          <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-5 sm:px-6">
            <Link to="/" className="text-sm font-semibold text-white">{campus.display_name}</Link>
            <nav className="hidden gap-6 text-sm text-white/80 sm:flex" aria-label="Campus">
              <a href="#programs" className="hover:text-white">Programs</a>
              <a href="#advantage" className="hover:text-white">Advantage</a>
              <a href="#placements" className="hover:text-white">Placements</a>
              <a href="#reviews" className="hover:text-white">Reviews</a>
              <a href="#join" className="hover:text-white">How to join</a>
              <a href="#contact" className="hover:text-white">Contact</a>
            </nav>
            <Cta href={ctaHref} className="rounded-full bg-white px-4 py-2 text-sm font-medium text-brand-700">{copy.ctaLabel}</Cta>
          </div>
        </div>
        <div className="max-w-3xl">
          <p className="text-sm font-medium uppercase tracking-[0.2em] text-white/70">{kind}</p>
          <h1 className="mt-4 text-4xl font-semibold tracking-tight sm:text-6xl">{copy.headline}</h1>
          <p className="mx-auto mt-5 max-w-xl text-lg leading-8 text-white/85">{copy.tagline}</p>
        </div>
      </section>
      <Notices campus={campus} />
      <section id="programs" className="scroll-mt-24 relative z-10 -mt-16 mx-auto grid w-full max-w-6xl gap-4 px-4 md:grid-cols-3">
        {copy.highlights.map((item) => (
          <article key={item.title} className="rounded-2xl bg-white p-6 shadow-lg ring-1 ring-slate-200/80">
            <h2 className="text-base font-semibold text-slate-900">{item.title}</h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">{item.body}</p>
          </article>
        ))}
      </section>
      <AdvantageBlock copy={copy} variant="light" />
      <StorySections copy={copy} variant="classic" />
      <section id="join" className="scroll-mt-24 bg-slate-950 text-white">
        <div className="mx-auto grid max-w-6xl gap-8 px-4 py-16 sm:px-6 md:grid-cols-3">
          <h2 className="text-2xl font-semibold tracking-tight md:col-span-3">{copy.stepsTitle}</h2>
          {copy.steps.map((step, index) => (
            <p key={step} className="text-sm leading-7 text-white/80"><span className="mb-2 block text-lg font-semibold text-white">0{index + 1}</span>{step}</p>
          ))}
        </div>
      </section>
      <section id="contact" className="scroll-mt-24 mx-auto max-w-2xl px-4 py-16 text-center">
        <h2 className="text-2xl font-semibold tracking-tight">{copy.contactTitle}</h2>
        <p className="mt-3 text-sm leading-7 text-slate-600">{copy.contactNote}</p>
        <div className="text-slate-800"><ContactLines campus={campus} /></div>
      </section>
      <Footer campus={campus} copy={copy} />
    </div>
  );
}

function StudioLayout({ model }: { model: CampusHomeModel }) {
  const { campus, copy, kind, ctaHref, bannerStyle } = model;
  return (
    <div data-layout="studio" className="flex min-h-screen flex-col bg-app-page">
      <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col px-4 py-6 sm:px-6">
        <header className="mb-4 flex items-center justify-between rounded-2xl bg-white px-4 py-3 shadow-sm ring-1 ring-slate-200/80">
          <Link to="/" className="flex min-w-0 items-center gap-3 font-semibold text-slate-900">
            <CampusMark campus={campus} />
            <span className="truncate">{campus.display_name}</span>
          </Link>
          <Cta href={ctaHref} className="inline-flex items-center rounded-full bg-brand-600 px-4 py-2 text-sm font-medium text-white">{copy.ctaLabel}</Cta>
        </header>
        <main className="grid flex-1 gap-4 md:grid-cols-3">
          <section className="flex min-h-72 flex-col justify-end rounded-3xl bg-brand-700 p-8 text-white md:col-span-2" style={bannerStyle}>
            <p className="text-xs font-medium uppercase tracking-[0.18em] text-white/70">{kind}</p>
            <h1 className="mt-3 max-w-xl text-4xl font-semibold tracking-tight">{copy.headline}</h1>
            <p className="mt-3 max-w-lg text-sm leading-6 text-white/85">{copy.tagline}</p>
          </section>
          <section id="contact" className="scroll-mt-24 rounded-3xl bg-white p-6 ring-1 ring-slate-200/80">
            <h2 className="text-lg font-semibold">{copy.contactTitle}</h2>
            <p className="mt-3 text-sm leading-6 text-slate-600">{copy.contactNote}</p>
            <ContactLines campus={campus} />
          </section>
          <Notices campus={campus} />
          <section id="programs" className="scroll-mt-24 md:col-span-3">
            <h2 className="sr-only">{copy.highlightsTitle}</h2>
            <div className="grid gap-4 md:grid-cols-3">
              {copy.highlights.map((item, index) => (
                <article key={item.title} className="rounded-3xl bg-white p-6 ring-1 ring-slate-200/80">
                  <p className="text-xs font-semibold text-brand-700">0{index + 1}</p>
                  <h3 className="mt-2 font-semibold text-slate-900">{item.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-slate-600">{item.body}</p>
                </article>
              ))}
            </div>
          </section>
          <AdvantageBlock copy={copy} variant="tiles" />
          <StorySections copy={copy} variant="tiles" />
          <section id="join" className="scroll-mt-24 rounded-3xl bg-white p-6 ring-1 ring-slate-200/80 md:col-span-3">
            <h2 className="text-lg font-semibold">{copy.stepsTitle}</h2>
            <ol className="mt-4 grid gap-4 md:grid-cols-3">
              {copy.steps.map((step, index) => (
                <li key={step} className="rounded-2xl bg-app-page p-4 text-sm leading-6 text-slate-600">
                  <span className="mb-2 block text-xs font-semibold text-brand-700">Step {index + 1}</span>
                  {step}
                </li>
              ))}
            </ol>
          </section>
        </main>
        <div className="mt-4 overflow-hidden rounded-3xl">
          <Footer campus={campus} copy={copy} />
        </div>
      </div>
    </div>
  );
}

const LAYOUTS: Record<SiteLayoutId, (props: { model: CampusHomeModel }) => ReactNode> = {
  classic: ClassicLayout,
  split: SplitLayout,
  editorial: EditorialLayout,
  spotlight: SpotlightLayout,
  studio: StudioLayout,
};

export function CampusHomeLayout({ campus }: { campus: CampusPublic }) {
  const { data: user } = useSession();
  const home = user ? homeFor(user) : null;
  const copy = campusPageCopy({
    name: campus.display_name,
    headline: campus.headline,
    tagline: campus.tagline,
    ctaLabel: campus.cta_label || (home ? "Open workspace" : ""),
    highlightsTitle: campus.highlights_title,
    highlights: campus.highlights,
    advantagesTitle: campus.advantages_title,
    advantages: campus.advantages,
    placementsTitle: campus.placements_title,
    placements: campus.placements,
    reviewsTitle: campus.reviews_title,
    reviews: campus.reviews,
    stepsTitle: campus.steps_title,
    steps: campus.steps,
    contactTitle: campus.contact_title,
    contactNote: campus.contact_note,
    copyright: campus.copyright,
  });
  const banner = campus.banner_url?.trim() || "";
  const model: CampusHomeModel = {
    campus,
    copy,
    kind: typeLabel(campus.institute_type),
    ctaHref: safeCta(campus.cta_url) || home || "/login",
    bannerStyle: banner ? {
      backgroundImage: `linear-gradient(rgba(15,23,42,0.55), rgba(15,23,42,0.72)), url(${banner})`,
      backgroundSize: "cover",
      backgroundPosition: "center",
    } : undefined,
  };
  const Layout = LAYOUTS[siteLayout(campus.layout).id];
  return <Layout model={model} />;
}
