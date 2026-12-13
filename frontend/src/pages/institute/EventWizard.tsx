import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { RichHtmlEditor } from "../../components/RichHtmlEditor";
import { Select, TextArea, TextInput, Toggle } from "../../components/form";
import { useToast } from "../../components/Toast";
import { AdminTabNav, Alert, Button, ButtonLink, Card, PageHeader, Spinner } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";

type TabId = "basic" | "schedule" | "location" | "audience" | "registration" | "media" | "notify" | "admin";

const TABS: { id: TabId; label: string }[] = [
  { id: "basic", label: "Basic" },
  { id: "schedule", label: "Schedule" },
  { id: "location", label: "Location" },
  { id: "audience", label: "Audience" },
  { id: "registration", label: "Registration" },
  { id: "media", label: "Media" },
  { id: "notify", label: "Notify" },
  { id: "admin", label: "Admin" },
];

function FieldGrid({ children }: { children: ReactNode }) {
  return <div className="grid gap-4 md:grid-cols-2">{children}</div>;
}

function MultiCheck({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: string[];
  value: string[];
  onChange: (next: string[]) => void;
}) {
  return (
    <div>
      <p className="mb-2 text-sm font-medium text-slate-700">{label}</p>
      <div className="flex flex-wrap gap-2">
        {options.map((opt) => {
          const on = value.includes(opt);
          return (
            <button
              key={opt}
              type="button"
              onClick={() => onChange(on ? value.filter((v) => v !== opt) : [...value, opt])}
              className={`rounded-full px-3 py-1 text-xs font-medium ring-1 ${
                on ? "bg-brand-50 text-brand-800 ring-brand-200" : "bg-white text-slate-600 ring-slate-200"
              }`}
            >
              {opt}
            </button>
          );
        })}
      </div>
    </div>
  );
}

function TagInput({ label, value, onChange }: { label: string; value: string[]; onChange: (v: string[]) => void }) {
  const [draft, setDraft] = useState("");
  return (
    <div>
      <TextInput label={label} value={draft} onChange={setDraft} hint="Type and click Add" />
      <div className="mt-2 flex flex-wrap gap-2">
        <Button
          type="button"
          size="sm"
          variant="secondary"
          onClick={() => {
            const t = draft.trim();
            if (!t || value.includes(t)) return;
            onChange([...value, t]);
            setDraft("");
          }}
        >
          Add
        </Button>
        {value.map((t) => (
          <button key={t} type="button" className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-700" onClick={() => onChange(value.filter((x) => x !== t))}>
            {t} ×
          </button>
        ))}
      </div>
    </div>
  );
}

function genCode(title: string) {
  const base = (title || "EVENT").replace(/[^a-zA-Z0-9]+/g, "").toUpperCase().slice(0, 8) || "EVENT";
  return `EVT-${base}-${Math.random().toString(36).slice(2, 6).toUpperCase()}`;
}

function slugify(text: string) {
  return text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 140) || "event";
}

function localToIso(local: string) {
  if (!local) return undefined;
  const d = new Date(local);
  if (Number.isNaN(d.getTime())) return undefined;
  return d.toISOString();
}

const EVENT_TYPES = [
  "Job drive", "Campus placement", "Open day", "Seminar", "Workshop", "Webinar",
  "Hackathon", "Career fair", "Orientation", "Guest lecture", "Demo day", "Other",
];
const CATEGORIES = ["Placement", "Admissions", "Academic", "Corporate", "Community", "Alumni", "Other"];
const STATUSES = ["draft", "scheduled", "published", "cancelled", "completed", "archived"];
const MODES = ["Offline", "Online", "Hybrid"];
const AUDIENCES = ["Students", "Parents", "Freshers", "Alumni", "Corporate", "Public", "Faculty"];
const TIMEZONES = ["Asia/Kolkata", "Asia/Dubai", "UTC", "America/New_York"];
const CHANNELS = ["In-app", "Email", "WhatsApp", "SMS", "Website"];

export function EventWizard({ editId }: { editId?: string } = {}) {
  const toast = useToast();
  const nav = useNavigate();
  const coverRef = useRef<HTMLInputElement>(null);
  const hydratedRef = useRef(false);
  const [tab, setTab] = useState<TabId>("basic");

  const eventQ = useQuery({
    queryKey: ["institute", "campus", "event", editId],
    queryFn: async () => {
      try {
        return await institute.campus.getEvent(String(editId));
      } catch {
        const { items } = await institute.campus.events();
        const found = items.find((e) => String(e.id) === editId);
        if (!found) throw new Error("Event not found.");
        return found;
      }
    },
    enabled: Boolean(editId),
  });

  const locationsQ = useQuery({ queryKey: ["campus", "locations"], queryFn: () => institute.campus.locations() });
  const coursesQ = useQuery({ queryKey: ["campus", "courses"], queryFn: () => institute.campus.courses() });
  const trainersQ = useQuery({ queryKey: ["campus", "trainers"], queryFn: () => institute.campus.trainers() });

  const [title, setTitle] = useState("");
  const [code, setCode] = useState(() => genCode("EVENT"));
  const [slug, setSlug] = useState("");
  const [eventType, setEventType] = useState("Job drive");
  const [category, setCategory] = useState("Placement");
  const [summary, setSummary] = useState("");
  const [bodyHtml, setBodyHtml] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const [status, setStatus] = useState("draft");
  const [highlight, setHighlight] = useState(false);

  const [startsAt, setStartsAt] = useState("");
  const [endsAt, setEndsAt] = useState("");
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [allDay, setAllDay] = useState(false);
  const [registrationDeadline, setRegistrationDeadline] = useState("");
  const [checkInOpens, setCheckInOpens] = useState("");

  const [mode, setMode] = useState("Offline");
  const [locationId, setLocationId] = useState("");
  const [venue, setVenue] = useState("");
  const [address, setAddress] = useState("");
  const [city, setCity] = useState("");
  const [meetingUrl, setMeetingUrl] = useState("");
  const [mapUrl, setMapUrl] = useState("");

  const [audiences, setAudiences] = useState<string[]>(["Students"]);
  const [courseIds, setCourseIds] = useState<string[]>([]);
  const [batchIds, setBatchIds] = useState<string[]>([]);
  const [capacity, setCapacity] = useState("");
  const [waitlist, setWaitlist] = useState(false);
  const [organizerId, setOrganizerId] = useState("");
  const [coHosts, setCoHosts] = useState<string[]>([]);
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [contactPhone, setContactPhone] = useState("");

  const [registrationRequired, setRegistrationRequired] = useState(true);
  const [registrationOpen, setRegistrationOpen] = useState(true);
  const [approvalRequired, setApprovalRequired] = useState(false);
  const [feeCents, setFeeCents] = useState("0");
  const [currency, setCurrency] = useState("INR");
  const [externalRegUrl, setExternalRegUrl] = useState("");
  const [customFields, setCustomFields] = useState("");
  const [terms, setTerms] = useState("");

  const [coverUrl, setCoverUrl] = useState("");
  const [gallery, setGallery] = useState<string[]>([]);
  const [videoUrl, setVideoUrl] = useState("");
  const [seoTitle, setSeoTitle] = useState("");
  const [seoDescription, setSeoDescription] = useState("");

  const [notifyStudents, setNotifyStudents] = useState(true);
  const [notifyStaff, setNotifyStaff] = useState(true);
  const [reminder, setReminder] = useState(true);
  const [channels, setChannels] = useState<string[]>(["In-app", "Email", "Website"]);
  const [showOnWebsite, setShowOnWebsite] = useState(true);
  const [showOnSocial, setShowOnSocial] = useState(false);

  const [visibility, setVisibility] = useState("public");
  const [internalNotes, setInternalNotes] = useState("");
  const [agenda, setAgenda] = useState("");

  useEffect(() => {
    const e = eventQ.data;
    if (!editId || !e || hydratedRef.current) return;
    hydratedRef.current = true;
    const details = (e.details || {}) as Record<string, unknown>;
    if (e.title) setTitle(String(e.title));
    if (e.event_code) setCode(String(e.event_code));
    if (e.slug) setSlug(String(e.slug));
    if (e.event_type) setEventType(String(e.event_type));
    if (e.category) setCategory(String(e.category));
    if (e.summary) setSummary(String(e.summary));
    if (e.body_html) setBodyHtml(String(e.body_html));
    if (e.status) setStatus(String(e.status));
    if (e.cover_url) setCoverUrl(String(e.cover_url));
    if (e.meeting_url) setMeetingUrl(String(e.meeting_url));
    if (e.venue) setVenue(String(e.venue));
    if (e.location_id) setLocationId(String(e.location_id));
    if (e.capacity != null) setCapacity(String(e.capacity));
    if (e.starts_at) setStartsAt(String(e.starts_at).slice(0, 16));
    if (e.ends_at) setEndsAt(String(e.ends_at).slice(0, 16));
  const venueDetails = details.venue as Record<string, unknown> | undefined;
    if (venueDetails) {
      if (venueDetails.mode) setMode(String(venueDetails.mode));
      if (venueDetails.address) setAddress(String(venueDetails.address));
      if (venueDetails.city) setCity(String(venueDetails.city));
      if (venueDetails.map_url) setMapUrl(String(venueDetails.map_url));
    }
  const audience = details.audience as Record<string, unknown> | undefined;
    if (audience) {
      if (Array.isArray(audience.audiences)) setAudiences(audience.audiences as string[]);
      if (Array.isArray(audience.course_ids)) setCourseIds(audience.course_ids as string[]);
      if (Array.isArray(audience.batch_ids)) setBatchIds(audience.batch_ids as string[]);
    }
  const reg = details.registration as Record<string, unknown> | undefined;
    if (reg) {
      if (typeof reg.required === "boolean") setRegistrationRequired(reg.required);
      if (typeof reg.open === "boolean") setRegistrationOpen(reg.open);
      if (reg.fee_cents != null) setFeeCents(String(reg.fee_cents));
      if (reg.currency) setCurrency(String(reg.currency));
    }
  const media = details.media as Record<string, unknown> | undefined;
    if (media) {
      if (Array.isArray(media.gallery)) setGallery(media.gallery as string[]);
      if (media.video_url) setVideoUrl(String(media.video_url));
      if (media.seo_title) setSeoTitle(String(media.seo_title));
      if (media.seo_description) setSeoDescription(String(media.seo_description));
    }
  const comms = details.communications as Record<string, unknown> | undefined;
    if (comms) {
      if (typeof comms.notify_students === "boolean") setNotifyStudents(comms.notify_students);
      if (Array.isArray(comms.channels)) setChannels(comms.channels as string[]);
      if (typeof comms.show_on_website === "boolean") setShowOnWebsite(comms.show_on_website);
    }
  const admin = details.admin as Record<string, unknown> | undefined;
    if (admin) {
      if (admin.visibility) setVisibility(String(admin.visibility));
      if (admin.internal_notes) setInternalNotes(String(admin.internal_notes));
      if (admin.agenda) setAgenda(String(admin.agenda));
    }
  }, [editId, eventQ.data]);

  const locations = locationsQ.data?.items || [];
  const courses = coursesQ.data?.items || [];
  const trainers = trainersQ.data?.items || [];

  const batchesQ = useQuery({
    queryKey: ["campus", "batches", courseIds.join(",")],
    queryFn: async () => {
      if (!courseIds.length) return { items: [] as Record<string, unknown>[] };
      const all: Record<string, unknown>[] = [];
      for (const id of courseIds) {
        const res = await institute.campus.batches(id);
        all.push(...(res.items || []));
      }
      return { items: all };
    },
    enabled: courseIds.length > 0,
  });
  const batches = batchesQ.data?.items || [];

  const upload = useMutation({
    mutationFn: (file: File) => institute.campus.uploadCourseMedia(file, "image"),
    onSuccess: (res) => {
      setCoverUrl(res.url);
      toast.success("Cover uploaded.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const save = useMutation({
    mutationFn: () => {
      if (!title.trim()) throw new Error("Event title is required.");
      if (!startsAt) throw new Error("Start date and time is required.");
      const startIso = localToIso(startsAt);
      const endIso = endsAt ? localToIso(endsAt) : undefined;
      if (!startIso) throw new Error("Invalid start time.");
      if (endIso && new Date(endIso) < new Date(startIso)) throw new Error("End time must be after start time.");

      const details = {
        tags,
        highlight,
        schedule: {
          timezone,
          all_day: allDay,
          registration_deadline: registrationDeadline || null,
          check_in_opens: checkInOpens || null,
        },
        location: {
          mode,
          address,
          city,
          map_url: mapUrl,
        },
        audience: {
          audiences,
          course_ids: courseIds,
          batch_ids: batchIds,
          waitlist,
          organizer_trainer_id: organizerId || null,
          co_host_trainer_ids: coHosts,
          contact_name: contactName,
          contact_email: contactEmail,
          contact_phone: contactPhone,
        },
        registration: {
          required: registrationRequired,
          open: registrationOpen,
          approval_required: approvalRequired,
          fee_cents: Number(feeCents) || 0,
          currency,
          external_url: externalRegUrl,
          custom_fields: customFields,
          terms,
        },
        media: {
          gallery,
          video_url: videoUrl,
          seo_title: seoTitle || title,
          seo_description: seoDescription || summary,
        },
        notifications: {
          students: notifyStudents,
          staff: notifyStaff,
          reminder,
          channels,
          show_on_website: showOnWebsite,
          show_on_social: showOnSocial,
        },
        admin: {
          visibility,
          internal_notes: internalNotes,
          agenda,
        },
      };

      return institute.campus.saveEvent(
        {
          title: title.trim(),
          event_code: code.trim(),
          slug: slug.trim() || slugify(title),
          event_type: eventType,
          category,
          summary: summary.trim(),
          body_html: bodyHtml,
          cover_url: coverUrl,
          meeting_url: meetingUrl,
          venue,
          location_id: locationId || undefined,
          capacity: Number(capacity) || 0,
          starts_at: startIso,
          ends_at: endIso,
          status,
          is_published: status === "published",
          details,
        },
        editId,
      );
    },
    onSuccess: () => {
      toast.success(editId ? "Event updated." : "Event saved.");
      nav("/institute/events");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (editId && eventQ.isLoading) return <Spinner />;
  if (editId && eventQ.error) return <Alert kind="error">{errorMessage(eventQ.error)}</Alert>;

  return (
    <>
      <PageHeader
        title={editId ? "Edit event" : "Add event"}
        description="Campus events, job drives, workshops, and webinars for your public site and students."
        actions={<ButtonLink to="/institute/events" variant="secondary">Cancel</ButtonLink>}
      />
      <Card>
        <AdminTabNav tabs={TABS} value={tab} onChange={setTab} ariaLabel="Event sections" className="mb-6" />

        {tab === "basic" && (
          <FieldGrid>
            <TextInput
              label="Title *"
              value={title}
              onChange={(v) => {
                setTitle(v);
                if (code.startsWith("EVT-EVENT")) setCode(genCode(v));
                if (!slug || slug === slugify(title)) setSlug(slugify(v));
              }}
            />
            <TextInput label="Event Code" value={code} onChange={setCode} hint="Auto-generated; editable" />
            <TextInput label="URL Slug" value={slug} onChange={setSlug} hint="Used on your campus site" />
            <Select label="Event Type" value={eventType} onChange={setEventType} options={EVENT_TYPES.map((v) => ({ value: v, label: v }))} />
            <Select label="Category" value={category} onChange={setCategory} options={CATEGORIES.map((v) => ({ value: v, label: v }))} />
            <Select label="Status" value={status} onChange={setStatus} options={STATUSES.map((v) => ({ value: v, label: v }))} />
            <Toggle label="Featured / Highlight" checked={highlight} onChange={setHighlight} />
            <div className="md:col-span-2"><TagInput label="Tags" value={tags} onChange={setTags} /></div>
            <div className="md:col-span-2"><TextArea label="Summary *" value={summary} onChange={setSummary} /></div>
            <div className="md:col-span-2">
              <RichHtmlEditor label="Full Description" value={bodyHtml} onChange={setBodyHtml} />
            </div>
          </FieldGrid>
        )}

        {tab === "schedule" && (
          <FieldGrid>
            <TextInput label="Starts at *" type="datetime-local" value={startsAt} onChange={setStartsAt} />
            <TextInput label="Ends at" type="datetime-local" value={endsAt} onChange={setEndsAt} />
            <Select label="Time Zone" value={timezone} onChange={setTimezone} options={TIMEZONES.map((v) => ({ value: v, label: v }))} />
            <Toggle label="All-day event" checked={allDay} onChange={setAllDay} />
            <TextInput label="Registration Deadline" type="datetime-local" value={registrationDeadline} onChange={setRegistrationDeadline} />
            <TextInput label="Check-in Opens" type="datetime-local" value={checkInOpens} onChange={setCheckInOpens} />
            <div className="md:col-span-2"><TextArea label="Agenda" value={agenda} onChange={setAgenda} /></div>
          </FieldGrid>
        )}

        {tab === "location" && (
          <FieldGrid>
            <Select label="Mode" value={mode} onChange={setMode} options={MODES.map((v) => ({ value: v, label: v }))} />
            <Select
              label="Institute Branch"
              value={locationId}
              onChange={setLocationId}
              options={[{ value: "", label: "Optional branch" }, ...locations.map((l) => ({ value: String(l.id), label: String(l.name || l.id) }))]}
            />
            <TextInput label="Venue / Hall" value={venue} onChange={setVenue} />
            <TextInput label="City" value={city} onChange={setCity} />
            <div className="md:col-span-2"><TextArea label="Address" value={address} onChange={setAddress} /></div>
            <TextInput label="Meeting / Join URL" value={meetingUrl} onChange={setMeetingUrl} hint={mode === "Offline" ? "Optional for offline" : "Required for online/hybrid"} />
            <TextInput label="Map URL" value={mapUrl} onChange={setMapUrl} />
          </FieldGrid>
        )}

        {tab === "audience" && (
          <FieldGrid>
            <div className="md:col-span-2"><MultiCheck label="Target Audience" options={AUDIENCES} value={audiences} onChange={setAudiences} /></div>
            <div className="md:col-span-2">
              <p className="mb-2 text-sm font-medium text-slate-700">Linked Courses</p>
              <div className="flex flex-wrap gap-2">
                {courses.map((c) => {
                  const id = String(c.id);
                  const on = courseIds.includes(id);
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setCourseIds((prev) => (on ? prev.filter((x) => x !== id) : [...prev, id]))}
                      className={`rounded-full px-3 py-1 text-xs font-medium ring-1 ${on ? "bg-brand-50 text-brand-800 ring-brand-200" : "bg-white text-slate-600 ring-slate-200"}`}
                    >
                      {String(c.title || id)}
                    </button>
                  );
                })}
                {!courses.length && <span className="text-sm text-slate-500">No courses yet.</span>}
              </div>
            </div>
            {!!batches.length && (
              <div className="md:col-span-2">
                <p className="mb-2 text-sm font-medium text-slate-700">Linked Batches</p>
                <div className="flex flex-wrap gap-2">
                  {batches.map((b) => {
                    const id = String(b.id);
                    const on = batchIds.includes(id);
                    return (
                      <button
                        key={id}
                        type="button"
                        onClick={() => setBatchIds((prev) => (on ? prev.filter((x) => x !== id) : [...prev, id]))}
                        className={`rounded-full px-3 py-1 text-xs font-medium ring-1 ${on ? "bg-brand-50 text-brand-800 ring-brand-200" : "bg-white text-slate-600 ring-slate-200"}`}
                      >
                        {String(b.name || id)}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
            <TextInput label="Capacity (0 = unlimited)" value={capacity} onChange={setCapacity} />
            <Toggle label="Enable Waitlist" checked={waitlist} onChange={setWaitlist} />
            <Select
              label="Organizer / Host"
              value={organizerId}
              onChange={setOrganizerId}
              options={[{ value: "", label: "Optional trainer" }, ...trainers.map((t) => ({ value: String(t.id), label: String(t.name || t.id) }))]}
            />
            <div className="md:col-span-2">
              <p className="mb-2 text-sm font-medium text-slate-700">Co-hosts</p>
              <div className="flex flex-wrap gap-2">
                {trainers.map((t) => {
                  const id = String(t.id);
                  const on = coHosts.includes(id);
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setCoHosts((prev) => (on ? prev.filter((x) => x !== id) : [...prev, id]))}
                      className={`rounded-full px-3 py-1 text-xs font-medium ring-1 ${on ? "bg-brand-50 text-brand-800 ring-brand-200" : "bg-white text-slate-600 ring-slate-200"}`}
                    >
                      {String(t.name || id)}
                    </button>
                  );
                })}
              </div>
            </div>
            <TextInput label="Contact Name" value={contactName} onChange={setContactName} />
            <TextInput label="Contact Email" type="email" value={contactEmail} onChange={setContactEmail} />
            <TextInput label="Contact Phone" value={contactPhone} onChange={setContactPhone} />
          </FieldGrid>
        )}

        {tab === "registration" && (
          <FieldGrid>
            <Toggle label="Registration Required" checked={registrationRequired} onChange={setRegistrationRequired} />
            <Toggle label="Registration Open" checked={registrationOpen} onChange={setRegistrationOpen} />
            <Toggle label="Approval Required" checked={approvalRequired} onChange={setApprovalRequired} />
            <TextInput label="Registration Fee (paise/cents)" value={feeCents} onChange={setFeeCents} hint="0 = free" />
            <Select label="Currency" value={currency} onChange={setCurrency} options={[{ value: "INR", label: "INR" }, { value: "USD", label: "USD" }, { value: "AED", label: "AED" }]} />
            <TextInput label="External Registration URL" value={externalRegUrl} onChange={setExternalRegUrl} />
            <div className="md:col-span-2"><TextArea label="Custom Registration Fields" value={customFields} onChange={setCustomFields} hint="e.g. Resume required, Graduation year" /></div>
            <div className="md:col-span-2"><TextArea label="Terms & Conditions" value={terms} onChange={setTerms} /></div>
          </FieldGrid>
        )}

        {tab === "media" && (
          <FieldGrid>
            <div className="md:col-span-2">
              <TextInput label="Cover Image URL" value={coverUrl} onChange={setCoverUrl} />
              <div className="mt-2 flex gap-2">
                <Button type="button" variant="secondary" size="sm" onClick={() => coverRef.current?.click()} disabled={upload.isPending}>
                  {upload.isPending ? "Uploading…" : "Upload cover"}
                </Button>
                <input ref={coverRef} type="file" accept="image/*" className="hidden" onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) upload.mutate(f);
                  e.target.value = "";
                }} />
              </div>
              {coverUrl ? <img src={coverUrl} alt="" className="mt-3 max-h-40 rounded-lg object-cover" /> : null}
            </div>
            <TextInput label="Promo Video URL" value={videoUrl} onChange={setVideoUrl} />
            <TagInput label="Gallery Image URLs" value={gallery} onChange={setGallery} />
            <TextInput label="SEO Title" value={seoTitle} onChange={setSeoTitle} />
            <div className="md:col-span-2"><TextArea label="SEO Description" value={seoDescription} onChange={setSeoDescription} /></div>
          </FieldGrid>
        )}

        {tab === "notify" && (
          <FieldGrid>
            <Toggle label="Notify Students" checked={notifyStudents} onChange={setNotifyStudents} />
            <Toggle label="Notify Staff" checked={notifyStaff} onChange={setNotifyStaff} />
            <Toggle label="Send Reminder Before Start" checked={reminder} onChange={setReminder} />
            <Toggle label="Show on Campus Website" checked={showOnWebsite} onChange={setShowOnWebsite} />
            <Toggle label="Share to Social Studio" checked={showOnSocial} onChange={setShowOnSocial} />
            <div className="md:col-span-2"><MultiCheck label="Notification Channels" options={CHANNELS} value={channels} onChange={setChannels} /></div>
          </FieldGrid>
        )}

        {tab === "admin" && (
          <FieldGrid>
            <TextInput label="Event Code / ID" value={code} onChange={setCode} />
            <Select
              label="Visibility"
              value={visibility}
              onChange={setVisibility}
              options={[
                { value: "public", label: "Public" },
                { value: "students", label: "Students only" },
                { value: "invite", label: "Invite only" },
                { value: "private", label: "Private" },
              ]}
            />
            <Select label="Status" value={status} onChange={setStatus} options={STATUSES.map((v) => ({ value: v, label: v }))} />
            <div className="md:col-span-2"><TextArea label="Internal Notes" value={internalNotes} onChange={setInternalNotes} /></div>
            <Alert kind="info">Institute ID, created/updated metadata, and audit history are set automatically after save.</Alert>
          </FieldGrid>
        )}

        <div className="mt-6 flex flex-wrap justify-between gap-2 border-t border-slate-100 pt-4">
          <ButtonLink to="/institute/events" variant="secondary">Cancel</ButtonLink>
          <div className="flex flex-wrap gap-2">
            {tab !== "basic" && (
              <Button type="button" variant="secondary" onClick={() => {
                const i = TABS.findIndex((t) => t.id === tab);
                if (i > 0) setTab(TABS[i - 1].id);
              }}>
                Back
              </Button>
            )}
            {tab !== "admin" && (
              <Button type="button" variant="secondary" onClick={() => {
                const i = TABS.findIndex((t) => t.id === tab);
                if (i < TABS.length - 1) setTab(TABS[i + 1].id);
              }}>
                Next
              </Button>
            )}
            <Button type="button" disabled={save.isPending || !title.trim()} onClick={() => save.mutate()}>
              {save.isPending ? "Saving…" : status === "published" ? "Save & publish" : "Save event"}
            </Button>
          </div>
        </div>
      </Card>
    </>
  );
}
