import { useEffect, useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { CheckCircle2, Mail, MapPin, Phone } from "lucide-react";
import { TextArea, TextInput } from "../../components/form";
import { Alert, Button, Spinner } from "../../components/ui";
import { useToast } from "../../components/Toast";
import { useCampusSite } from "../../lib/useCampusSite";
import { errorMessage } from "../../services/api";
import { site } from "../../services/endpoints";
import type { CampusPublic } from "../../types";
import { CampusBar, CampusBrandLink } from "./campusLayouts";

function ContactForm({ campus }: { campus: CampusPublic }) {
  const toast = useToast();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [sent, setSent] = useState(false);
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
    <div className="flex min-h-screen flex-col">
      <CampusBar campus={campus} nav />
      <main className="flex-1">
        <section className="border-b border-slate-200/80 bg-gradient-to-b from-brand-50 to-white">
          <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-brand-700">Contact</p>
            <h1 className="mt-3 max-w-2xl text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
              {title}
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-600 sm:text-base">{note}</p>
          </div>
        </section>

        <section className="mx-auto grid max-w-6xl gap-8 px-4 py-10 sm:px-6 lg:grid-cols-[minmax(0,1fr)_18rem] lg:gap-10 lg:py-14">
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

          <aside className="space-y-4">
            <div className="rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200/80">
              <CampusBrandLink campus={campus} />
              <p className="mt-4 text-sm leading-6 text-slate-600">
                Reach the campus team directly. Messages stay with {campus.display_name} only.
              </p>
              <ul className="mt-5 space-y-3 text-sm text-slate-700">
                {campus.support_email ? (
                  <li className="flex items-start gap-2.5">
                    <Mail className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-hidden />
                    <a className="break-all font-medium underline-offset-2 hover:underline" href={`mailto:${campus.support_email}`}>
                      {campus.support_email}
                    </a>
                  </li>
                ) : null}
                {campus.phone ? (
                  <li className="flex items-start gap-2.5">
                    <Phone className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-hidden />
                    <span className="font-medium">{campus.phone}</span>
                  </li>
                ) : null}
                {campus.hostname ? (
                  <li className="flex items-start gap-2.5">
                    <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-hidden />
                    <span className="break-all text-slate-600">{campus.hostname}</span>
                  </li>
                ) : null}
              </ul>
            </div>
          </aside>
        </section>
      </main>
    </div>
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
