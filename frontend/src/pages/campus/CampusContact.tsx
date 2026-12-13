import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { CheckCircle2, Clock3, Mail, MapPin, Phone } from "lucide-react";
import { TextArea, TextInput } from "../../components/form";
import { Alert, Button, Spinner } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { useCampusSite } from "../../lib/useCampusSite";
import { errorMessage } from "../../services/api";
import { site } from "../../services/endpoints";
import type { CampusPublic } from "../../types";
import { formatCampusLocationLine } from "./CampusHomeSections";
import { CampusBrandLink, CampusPublicShell } from "./campusLayouts";

type CampusLocation = NonNullable<CampusPublic["locations"]>[number];

function telHref(phone: string) {
  return `tel:${phone.replace(/[^\d+]/g, "")}`;
}

function sortedLocations(campus: CampusPublic): CampusLocation[] {
  const rows = (campus.locations || []).filter((row) => {
    const line = formatCampusLocationLine(row);
    return Boolean((row.name || "").trim() || line || (row.phone || "").trim());
  });
  return [...rows].sort((a, b) => Number(Boolean(b.is_primary)) - Number(Boolean(a.is_primary)));
}

function ContactForm({ campus }: { campus: CampusPublic }) {
  const toast = useToast();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [sent, setSent] = useState(false);
  const locations = useMemo(() => sortedLocations(campus), [campus]);
  const primary = locations.find((loc) => loc.is_primary) || locations[0];
  const primaryLine = primary ? formatCampusLocationLine(primary) : "";
  const contactEmail = (campus.contact_email || campus.support_email || "").trim();
  const contactPhone = (campus.contact_phone || campus.phone || primary?.phone || "").trim();
  const contactHours = (campus.contact_hours || "").trim();
  const contactAddress = primaryLine || (campus.contact_address || "").trim();
  const mapUrl = (campus.contact_map_url || "").trim();
  const multi = locations.length > 1;

  const submit = useMutation({
    mutationFn: () =>
      site.campusContact({
        name: name.trim(),
        email: email.trim(),
        phone: phone.trim(),
        subject: subject.trim(),
        message: message.trim(),
      }),
    onSuccess: () => {
      setSent(true);
      setName("");
      setEmail("");
      setPhone("");
      setSubject("");
      setMessage("");
      toast.success("Message sent. The campus team will get back to you.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!submit.isPending) submit.mutate();
  }

  const title = (campus.contact_title || "").trim() || `Contact ${campus.display_name}`;
  const note = (campus.contact_note || "").trim()
    || `Send a message to ${campus.display_name}. The placement team reviews every request.`;

  return (
    <CampusPublicShell campus={campus}>
      <main className="flex-1">
        <section className="border-b border-slate-200/80 bg-gradient-to-b from-brand-50/80 via-white to-white">
          <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">Contact</p>
            <h1 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
              {title}
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-600 sm:text-base">{note}</p>
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:py-14">
          <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.35fr)_minmax(17rem,0.75fr)] lg:gap-8">
            <div className="min-w-0 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-7">
              {sent ? (
                <div className="flex flex-col items-start gap-3 py-6">
                  <span className="inline-flex h-11 w-11 items-center justify-center rounded-full bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200">
                    <CheckCircle2 className="h-5 w-5" aria-hidden />
                  </span>
                  <h2 className="text-xl font-semibold text-slate-900">Thanks — message received</h2>
                  <p className="max-w-md text-sm leading-6 text-slate-600">
                    {campus.display_name} has your details. You can send another message if needed.
                  </p>
                  <Button type="button" variant="secondary" onClick={() => setSent(false)}>
                    Send another message
                  </Button>
                </div>
              ) : (
                <form onSubmit={onSubmit} className="space-y-4">
                  <div>
                    <h2 className="text-lg font-semibold text-slate-900">Send a message</h2>
                    <p className="mt-1 text-sm text-slate-500">
                      Admissions, batches, fees, or placement support — we reply on working days.
                    </p>
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <TextInput label="Your name" value={name} onChange={setName} required maxLength={120} autoComplete="name" />
                    <TextInput label="Email" type="email" value={email} onChange={setEmail} required maxLength={320} autoComplete="email" />
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <TextInput label="Phone (optional)" value={phone} onChange={setPhone} maxLength={40} autoComplete="tel" />
                    <TextInput label="Subject" value={subject} onChange={setSubject} maxLength={160} placeholder="Admissions, placements, …" />
                  </div>
                  <TextArea
                    label="Message"
                    value={message}
                    onChange={setMessage}
                    required
                    rows={6}
                    maxLength={4000}
                    hint="At least 10 characters."
                  />
                  {submit.error ? <Alert kind="error">{errorMessage(submit.error)}</Alert> : null}
                  <div className="flex flex-wrap items-center gap-3 pt-1">
                    <Button type="submit" loading={submit.isPending}>Send message</Button>
                    <Link to="/" className="text-sm font-medium text-slate-600 hover:text-slate-900">
                      Back to home
                    </Link>
                  </div>
                </form>
              )}
            </div>

            <aside className="space-y-4 lg:sticky lg:top-24">
              <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 sm:p-6">
                <CampusBrandLink campus={campus} />
                <p className="mt-4 text-sm leading-6 text-slate-600">
                  Reach the campus team directly. Messages stay with {campus.display_name} only.
                </p>
                <ul className="mt-5 space-y-3.5 text-sm text-slate-700">
                  {contactEmail ? (
                    <li className="flex items-start gap-2.5">
                      <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                        <Mail className="h-3.5 w-3.5" aria-hidden />
                      </span>
                      <div className="min-w-0">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Email</p>
                        <a
                          className="break-all font-medium text-slate-800 underline-offset-2 hover:text-brand-700 hover:underline"
                          href={`mailto:${contactEmail}`}
                        >
                          {contactEmail}
                        </a>
                      </div>
                    </li>
                  ) : null}
                  {contactPhone ? (
                    <li className="flex items-start gap-2.5">
                      <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                        <Phone className="h-3.5 w-3.5" aria-hidden />
                      </span>
                      <div className="min-w-0">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Phone</p>
                        <a
                          className="font-medium text-slate-800 underline-offset-2 hover:text-brand-700 hover:underline"
                          href={telHref(contactPhone)}
                        >
                          {contactPhone}
                        </a>
                      </div>
                    </li>
                  ) : null}
                  {contactAddress ? (
                    <li className="flex items-start gap-2.5">
                      <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                        <MapPin className="h-3.5 w-3.5" aria-hidden />
                      </span>
                      <div className="min-w-0">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                          {primary?.name?.trim() || "Main office"}
                        </p>
                        {mapUrl ? (
                          <a
                            className="font-medium leading-6 text-slate-800 underline-offset-2 hover:text-brand-700 hover:underline"
                            href={mapUrl}
                            target="_blank"
                            rel="noreferrer"
                          >
                            {contactAddress}
                          </a>
                        ) : (
                          <p className="font-medium leading-6 text-slate-800">{contactAddress}</p>
                        )}
                      </div>
                    </li>
                  ) : null}
                  {contactHours ? (
                    <li className="flex items-start gap-2.5">
                      <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                        <Clock3 className="h-3.5 w-3.5" aria-hidden />
                      </span>
                      <div className="min-w-0">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Hours</p>
                        <p className="font-medium text-slate-800">{contactHours}</p>
                      </div>
                    </li>
                  ) : null}
                </ul>
                {locations.length > 1 ? (
                  <a
                    href="#locations"
                    className="mt-5 inline-flex text-sm font-semibold text-brand-700 hover:text-brand-800"
                  >
                    View all {locations.length} locations →
                  </a>
                ) : null}
              </div>
            </aside>
          </div>

          {locations.length ? (
            <section id="locations" className="mt-10 scroll-mt-24 sm:mt-12">
              <div className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-700">
                    {multi ? "Locations" : "Location"}
                  </p>
                  <h2 className="mt-1.5 text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">
                    {multi ? `Visit ${campus.display_name} campuses` : `Visit ${campus.display_name}`}
                  </h2>
                  <p className="mt-1.5 max-w-2xl text-sm leading-6 text-slate-600">
                    {multi
                      ? "Pick the branch closest to you — address and phone for each campus office."
                      : "Campus office details for walk-ins, admissions, and placement support."}
                  </p>
                </div>
                {multi ? (
                  <p className="text-xs font-medium text-slate-500">{locations.length} campuses</p>
                ) : null}
              </div>

              <ul className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {locations.map((loc) => {
                  const line = formatCampusLocationLine(loc);
                  const name = (loc.name || "").trim() || (loc.city || "").trim() || "Campus office";
                  const city = (loc.city || "").trim();
                  return (
                    <li
                      key={loc.id || `${name}-${line}`}
                      className="flex h-full flex-col rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80 transition hover:ring-brand-200"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                          <MapPin className="h-4 w-4" aria-hidden />
                        </span>
                        <div className="flex flex-wrap items-center justify-end gap-1.5">
                          {city ? (
                            <span className="rounded-full bg-slate-50 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-slate-600 ring-1 ring-slate-200/80">
                              {city}
                            </span>
                          ) : null}
                          {loc.is_primary && multi ? (
                            <span className="rounded-full bg-brand-50 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-brand-700 ring-1 ring-brand-100">
                              Primary
                            </span>
                          ) : null}
                        </div>
                      </div>
                      <h3 className="mt-4 text-base font-semibold text-slate-900">{name}</h3>
                      {line ? <p className="mt-2 flex-1 text-sm leading-6 text-slate-600">{line}</p> : <div className="flex-1" />}
                      {loc.phone ? (
                        <a
                          href={telHref(loc.phone)}
                          className="mt-4 inline-flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-2.5 text-sm font-semibold text-slate-800 ring-1 ring-slate-200/80 transition hover:bg-brand-50 hover:text-brand-800 hover:ring-brand-200"
                        >
                          <Phone className="h-3.5 w-3.5 text-brand-600" aria-hidden />
                          {loc.phone}
                        </a>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            </section>
          ) : null}
        </section>
      </main>
    </CampusPublicShell>
  );
}

export function CampusContactPage() {
  const campus = useCampusSite();
  useEffect(() => {
    if (campus.status !== "ready") return;
    const base = (campus.campus.seo_title || "").trim() || campus.campus.display_name;
    document.title = `Contact · ${base}`;
  }, [campus]);

  if (campus.status === "loading") {
    return (
      <div className="flex min-h-[50vh] items-center justify-center">
        <Spinner label="Loading campus" />
      </div>
    );
  }
  if (campus.status === "ready") {
    return <ContactForm campus={campus.campus} />;
  }
  // Platform marketing site has no per-institute contact inbox.
  return <Navigate to="/" replace />;
}
