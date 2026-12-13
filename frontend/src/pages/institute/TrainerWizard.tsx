import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { Select, TextArea, TextInput, Toggle } from "../../components/form";
import { useToast } from "../../components/Toast";
import { AdminTabNav, Alert, Button, ButtonLink, Card, PageHeader, Spinner } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";

type TabId =
  | "personal"
  | "address"
  | "professional"
  | "education"
  | "skills"
  | "certifications"
  | "capabilities"
  | "availability"
  | "assignments"
  | "employment"
  | "compensation"
  | "documents"
  | "portal";

const TABS: { id: TabId; label: string }[] = [
  { id: "personal", label: "Personal" },
  { id: "address", label: "Address" },
  { id: "professional", label: "Professional" },
  { id: "education", label: "Education" },
  { id: "skills", label: "Skills" },
  { id: "certifications", label: "Certifications" },
  { id: "capabilities", label: "Capabilities" },
  { id: "availability", label: "Availability" },
  { id: "assignments", label: "Assignments" },
  { id: "employment", label: "Employment" },
  { id: "compensation", label: "Compensation" },
  { id: "documents", label: "Documents" },
  { id: "portal", label: "Portal" },
];

function nid() {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `id-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

function genTrainerCode(first: string, last = "") {
  const base = `${first}${last}`.replace(/[^a-zA-Z0-9]+/g, "").toUpperCase().slice(0, 8) || "TRAINER";
  return `TRN-${base}-${Math.random().toString(36).slice(2, 6).toUpperCase()}`;
}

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

function TagInput({ label, value, onChange, hint }: { label: string; value: string[]; onChange: (v: string[]) => void; hint?: string }) {
  const [draft, setDraft] = useState("");
  return (
    <div>
      <TextInput label={label} value={draft} onChange={setDraft} hint={hint || "Add then press Add"} />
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

const TRAINER_TYPES = [
  "Full-time Trainer", "Part-time Trainer", "Freelance Trainer", "Visiting Faculty", "Guest Lecturer",
  "Corporate Trainer", "Industry Expert", "Career Coach", "Technical Mentor", "Interview Coach",
];
const STATUSES = ["active", "inactive", "on_leave", "archived"];
const GENDERS = ["", "Male", "Female", "Other", "Prefer not to say"];
const COUNTRIES = ["India", "United States", "United Arab Emirates", "Singapore", "Other"];
const INDIAN_STATES = ["", "Andhra Pradesh", "Delhi", "Gujarat", "Karnataka", "Kerala", "Maharashtra", "Tamil Nadu", "Telangana", "Uttar Pradesh", "West Bengal", "Other"];
const LANGUAGES = ["English", "Hindi", "Tamil", "Telugu", "Kannada", "Malayalam", "Marathi", "Bengali", "Gujarati"];
const SPECIALIZATIONS = ["Full Stack", "Data Science", "Cloud", "Cybersecurity", "Testing", "Banking", "Soft Skills", "Hardware", "Career Coaching"];
const INDUSTRIES = ["IT", "BFSI", "Education", "Healthcare", "Manufacturing", "Retail", "Startups"];
const QUALIFICATIONS = ["10th", "12th", "Diploma", "Bachelor's", "Master's", "PhD", "Other"];
const TECH = ["HTML", "CSS", "JavaScript", "Python", "Java", "SQL", "Excel", "React", "Node.js"];
const FRAMEWORKS = ["React", "Angular", "Django", "Spring Boot", "Flutter", ".NET"];
const DATABASES = ["MySQL", "PostgreSQL", "MongoDB", "Oracle", "SQL Server"];
const CLOUD = ["AWS", "Azure", "GCP", "DigitalOcean"];
const TOOLS = ["Git", "VS Code", "Jira", "Power BI", "Figma", "Postman"];
const SOFT = ["Communication", "Mentoring", "Presentation", "Problem solving", "Leadership"];
const PROFICIENCY = ["Beginner", "Intermediate", "Advanced", "Expert"];
const CERT_CATS = ["Cloud", "Programming", "Security", "Project Management", "Domain", "Other"];
const TRAIN_CATS = ["IT & Software", "Banking & Finance", "Competitive Exams", "Soft Skills", "Hardware & Networking"];
const MODES = ["Online", "Offline", "Hybrid"];
const LEVELS = ["Beginner", "Intermediate", "Advanced"];
const AUDIENCES = ["Students", "Freshers", "Working professionals", "Career switchers"];
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const TIMEZONES = ["Asia/Kolkata", "Asia/Dubai", "UTC", "America/New_York"];
const ROLES = ["Primary", "Assistant", "Substitute", "Mentor"];
const ASSIGN_STATUS = ["scheduled", "active", "completed", "cancelled"];
const EMP_TYPES = ["Permanent", "Contract", "Freelance", "Visiting"];
const COMP_TYPES = ["Monthly", "Hourly", "Per Session", "Per Batch", "Per Course"];
const PAY_FREQ = ["Monthly", "Weekly", "Per session", "Per batch", "On invoice"];
const PAY_METHODS = ["Bank transfer", "UPI", "Cheque", "Cash", "Other"];
const BG_STATUS = ["Pending", "Verified", "Rejected", "Not Required"];

type EduRow = {
  id: string; qualification: string; degree: string; specialization: string; university: string;
  college: string; start_year: string; passing_year: string; score: string; certificate_url: string; verification: string;
};
type CertRow = {
  id: string; name: string; category: string; org: string; credential_id: string; credential_url: string;
  issue_date: string; expiry_date: string; no_expiry: boolean; document_url: string; verification: string;
};
type AssignRow = {
  id: string; course_id: string; batch_id: string; modules: string; role: string;
  start_date: string; end_date: string; assigned_hours: string; status: string; notes: string;
};
type PrevCompany = { id: string; name: string; role: string; years: string };
type Allowance = { id: string; label: string; amount: string };
type Reference = { id: string; name: string; phone: string; relation: string };

export function TrainerWizard({ editId }: { editId?: string } = {}) {
  const toast = useToast();
  const nav = useNavigate();
  const [tab, setTab] = useState<TabId>("personal");
  const photoRef = useRef<HTMLInputElement>(null);
  const hydratedRef = useRef(false);
  const coursesQ = useQuery({ queryKey: ["institute", "campus", "courses"], queryFn: () => institute.campus.courses() });
  const locationsQ = useQuery({ queryKey: ["institute", "campus", "locations"], queryFn: () => institute.campus.locations() });
  const trainerQ = useQuery({
    queryKey: ["institute", "campus", "trainer", editId],
    queryFn: async () => {
      try {
        return await institute.campus.getTrainer(String(editId));
      } catch {
        const { items } = await institute.campus.trainers();
        const found = items.find((t) => String(t.id) === editId);
        if (!found) throw new Error("Trainer not found.");
        return found;
      }
    },
    enabled: Boolean(editId),
  });

  const [trainerCode, setTrainerCode] = useState(() => genTrainerCode("TRAINER"));
  const [firstName, setFirstName] = useState("");
  const [middleName, setMiddleName] = useState("");
  const [lastName, setLastName] = useState("");
  const [photoUrl, setPhotoUrl] = useState("");
  const [gender, setGender] = useState("");
  const [dob, setDob] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [altPhone, setAltPhone] = useState("");
  const [whatsapp, setWhatsapp] = useState("");
  const [nationality, setNationality] = useState("Indian");
  const [languagesKnown, setLanguagesKnown] = useState<string[]>(["English"]);
  const [status, setStatus] = useState("active");

  const [address, setAddress] = useState({
    country: "India", state: "", city: "", postal_code: "", current_address: "", permanent_address: "",
    preferred_locations: [] as string[], willing_to_travel: false, branch_ids: [] as string[],
  });

  const [professional, setProfessional] = useState({
    designation: "",
    trainer_type: "Full-time Trainer",
    summary: "",
    current_company: "",
    current_role: "",
    industry_years: "",
    industry_months: "0",
    teaching_years: "",
    teaching_months: "0",
    primary_specialization: "Full Stack",
    secondary_specializations: [] as string[],
    industry_expertise: [] as string[],
    previous_companies: [] as PrevCompany[],
    previous_institutes: [] as PrevCompany[],
    linkedin: "",
    portfolio: "",
    resume_url: "",
    intro_video_url: "",
  });

  const [education, setEducation] = useState<EduRow[]>([]);
  const [skills, setSkills] = useState({
    primary: [] as string[], secondary: [] as string[], programming: [] as string[],
    frameworks: [] as string[], databases: [] as string[], cloud: [] as string[],
    tools: [] as string[], domain: [] as string[], soft: [] as string[],
    proficiency: "Intermediate", experience_note: "", last_used: "",
  });
  const [certifications, setCertifications] = useState<CertRow[]>([]);
  const [capabilities, setCapabilities] = useState({
    training_categories: [] as string[],
    eligible_course_ids: [] as string[],
    eligible_modules: "",
    training_mode: "Hybrid",
    teaching_languages: ["English"] as string[],
    preferred_level: "Beginner",
    target_audience: [] as string[],
    max_batch_size: "40",
    corporate: false, one_to_one: false, practical: true, live_projects: true,
    assignment_eval: true, exam_prep: false, interview_prep: true, resume_guidance: true,
    career_counselling: false, mentoring: true, methodology: "", sample_materials_url: "",
  });
  const [availability, setAvailability] = useState({
    days: ["Mon", "Wed", "Fri"] as string[],
    from_time: "09:00",
    to_time: "18:00",
    timezone: "Asia/Kolkata",
    weekday: true,
    weekend: false,
    max_hours_day: "6",
    max_hours_week: "30",
    max_concurrent_batches: "3",
    available_from: "",
    available_until: "",
    unavailable_dates: "",
    preferred_class_duration: "90",
    current: "Available",
  });
  const [assignments, setAssignments] = useState<AssignRow[]>([]);
  const [employment, setEmployment] = useState({
    contractor_code: "", employment_type: "Contract", joining_date: "", contract_start: "", contract_end: "",
    department: "Training", reporting_manager: "", coordinator: "", probation: "", notice: "",
    agreement_url: "", nda_url: "", contract_status: "Active", exit_date: "", exit_reason: "",
  });
  const [compensation, setCompensation] = useState({
    compensation_type: "Monthly", base: "", hourly: "", session: "", batch: "", course: "",
    currency: "INR", frequency: "Monthly", due_rule: "", travel: "", other: [] as Allowance[],
    gst_applicable: false, gstin: "", tds_applicable: true, pan: "",
    payment_method: "Bank transfer", account_holder: "", bank_name: "", bank_account_number: "",
    ifsc: "", upi: "",
  });
  const [documents, setDocuments] = useState({
    identity_url: "", address_proof_url: "", resume_url: "", edu_certs: "", prof_certs: "",
    experience_letters: "", agreement_url: "", references: [] as Reference[],
    bg_status: "Pending", verification_remarks: "",
  });
  const [portal, setPortal] = useState({
    enable_access: false, login_email: "", send_invite: false, account_status: "Invited",
    assigned_branches: [] as string[], assigned_courses: [] as string[],
  });

  useEffect(() => {
    const t = trainerQ.data;
    if (!editId || !t || hydratedRef.current) return;
    hydratedRef.current = true;
    const details = (t.details || {}) as Record<string, unknown>;
    if (t.trainer_code) setTrainerCode(String(t.trainer_code));
    if (t.first_name) setFirstName(String(t.first_name));
    if (t.middle_name) setMiddleName(String(t.middle_name));
    if (t.last_name) setLastName(String(t.last_name));
    if (t.photo_url) setPhotoUrl(String(t.photo_url));
    if (t.email) setEmail(String(t.email));
    if (t.phone) setPhone(String(t.phone));
    if (t.status) setStatus(String(t.status));
    const personal = details.personal as Record<string, unknown> | undefined;
    if (personal) {
      if (personal.gender) setGender(String(personal.gender));
      if (personal.dob) setDob(String(personal.dob));
      if (personal.alt_phone) setAltPhone(String(personal.alt_phone));
      if (personal.whatsapp) setWhatsapp(String(personal.whatsapp));
      if (personal.nationality) setNationality(String(personal.nationality));
      if (Array.isArray(personal.languages_known)) setLanguagesKnown(personal.languages_known as string[]);
    }
    if (details.address && typeof details.address === "object") setAddress((a) => ({ ...a, ...(details.address as typeof address) }));
    if (details.professional && typeof details.professional === "object") {
      const pro = details.professional as Record<string, unknown>;
      setProfessional((p) => ({ ...p, ...pro }));
      if (pro.designation && !pro.designation) setProfessional((p) => ({ ...p, designation: String(t.title || "") }));
    } else if (t.title) {
      setProfessional((p) => ({ ...p, designation: String(t.title), summary: String(t.bio || p.summary) }));
    }
    if (t.bio) setProfessional((p) => ({ ...p, summary: String(t.bio) }));
    if (Array.isArray(details.education)) setEducation(details.education as EduRow[]);
    if (details.skills && typeof details.skills === "object") setSkills((s) => ({ ...s, ...(details.skills as typeof skills) }));
    if (Array.isArray(details.certifications)) setCertifications(details.certifications as CertRow[]);
    if (details.capabilities && typeof details.capabilities === "object") setCapabilities((c) => ({ ...c, ...(details.capabilities as typeof capabilities) }));
    if (details.availability && typeof details.availability === "object") setAvailability((a) => ({ ...a, ...(details.availability as typeof availability) }));
    if (Array.isArray(details.assignments)) setAssignments(details.assignments as AssignRow[]);
    if (details.employment && typeof details.employment === "object") setEmployment((e) => ({ ...e, ...(details.employment as typeof employment) }));
    if (details.compensation && typeof details.compensation === "object") setCompensation((c) => ({ ...c, ...(details.compensation as typeof compensation) }));
    if (details.documents && typeof details.documents === "object") setDocuments((d) => ({ ...d, ...(details.documents as typeof documents) }));
    if (details.portal && typeof details.portal === "object") setPortal((p) => ({ ...p, ...(details.portal as typeof portal) }));
  }, [editId, trainerQ.data]);

  const upload = useMutation({
    mutationFn: (file: File) => institute.campus.uploadCourseMedia(file, "image"),
    onSuccess: (res) => {
      setPhotoUrl(res.url);
      toast.success("Photo uploaded.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const courseOptions = (coursesQ.data?.items || []).map((c) => ({ value: String(c.id), label: String(c.title || c.id) }));
  const locationLabels = (locationsQ.data?.items || []).map((l) => String(l.name || l.id));
  const locationOptions = (locationsQ.data?.items || []).map((l) => ({ value: String(l.id), label: String(l.name || l.id) }));

  const save = useMutation({
    mutationFn: () => {
      if (!firstName.trim()) throw new Error("First name is required.");
      if (!email.trim()) throw new Error("Email address is required.");
      if (!phone.trim()) throw new Error("Mobile number is required.");
      if (!address.country.trim()) throw new Error("Country is required.");
      if (!address.city.trim()) throw new Error("City is required.");
      if (!professional.designation.trim()) throw new Error("Professional designation is required.");
      if (!professional.trainer_type) throw new Error("Trainer type is required.");
      if (!professional.summary.trim()) throw new Error("Professional summary is required.");
      if (!professional.industry_years && professional.industry_years !== "0") throw new Error("Total industry experience is required.");
      if (!professional.teaching_years && professional.teaching_years !== "0") throw new Error("Total teaching experience is required.");
      if (!professional.primary_specialization) throw new Error("Primary specialization is required.");
      if (!capabilities.training_categories.length) throw new Error("Training categories are required.");
      if (!capabilities.eligible_course_ids.length) throw new Error("Select at least one eligible course.");
      if (!capabilities.teaching_languages.length) throw new Error("Teaching languages are required.");
      if (!availability.days.length) throw new Error("Available days are required.");
      if (!availability.from_time || !availability.to_time) throw new Error("Availability time range is required.");

      const details = {
        personal: { gender, dob, alt_phone: altPhone, whatsapp, nationality, languages_known: languagesKnown },
        address,
        professional: { ...professional, photo_url: photoUrl },
        education,
        skills,
        certifications,
        capabilities,
        availability,
        assignments,
        employment,
        compensation: {
          ...compensation,
          // raw account number sent once; backend encrypts and never returns it
          bank_account_number: compensation.bank_account_number || undefined,
        },
        documents,
        portal,
        note_compensation: "Trainer compensation is separate from institute course fees and ApplyXAI platform billing.",
      };

      return institute.campus.saveTrainer(
        {
          trainer_code: trainerCode,
          first_name: firstName.trim(),
          middle_name: middleName.trim(),
          last_name: lastName.trim(),
          title: professional.designation,
          bio: professional.summary,
          photo_url: photoUrl,
          email: email.trim(),
          phone: phone.trim(),
          status,
          location_id: address.branch_ids[0] || undefined,
          is_public: true,
          details,
        },
        editId,
      );
    },
    onSuccess: () => {
      toast.success(editId ? "Trainer updated." : "Trainer saved.");
      nav("/institute/trainers");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (editId && trainerQ.isLoading) return <Spinner />;
  if (editId && trainerQ.error) return <Alert kind="error">{errorMessage(trainerQ.error)}</Alert>;

  return (
    <>
      <PageHeader
        title={editId ? "Edit trainer" : "Add trainer"}
        description="Full trainer profile for scheduling, course assignment, and campus delivery."
        actions={<ButtonLink to="/institute/trainers" variant="secondary">Cancel</ButtonLink>}
      />
      <Card>
        <AdminTabNav tabs={TABS} value={tab} onChange={setTab} ariaLabel="Trainer sections" className="mb-6" />

        {tab === "personal" && (
          <FieldGrid>
            <TextInput label="Trainer ID" value={trainerCode} onChange={setTrainerCode} hint="Auto-generated; editable" />
            <Select label="Trainer Status *" value={status} onChange={setStatus} options={STATUSES.map((s) => ({ value: s, label: s.replace("_", " ") }))} />
            <TextInput label="First Name *" value={firstName} onChange={(v) => { setFirstName(v); if (trainerCode.startsWith("TRN-TRAINER")) setTrainerCode(genTrainerCode(v, lastName)); }} />
            <TextInput label="Middle Name" value={middleName} onChange={setMiddleName} />
            <TextInput label="Last Name" value={lastName} onChange={(v) => { setLastName(v); if (firstName) setTrainerCode(genTrainerCode(firstName, v)); }} />
            <Select label="Gender" value={gender} onChange={setGender} options={GENDERS.map((g) => ({ value: g, label: g || "—" }))} />
            <TextInput label="Date of Birth" type="date" value={dob} onChange={setDob} />
            <TextInput label="Email Address *" type="email" value={email} onChange={setEmail} />
            <TextInput label="Mobile Number *" value={phone} onChange={setPhone} />
            <TextInput label="Alternate Mobile" value={altPhone} onChange={setAltPhone} />
            <TextInput label="WhatsApp Number" value={whatsapp} onChange={setWhatsapp} />
            <TextInput label="Nationality" value={nationality} onChange={setNationality} />
            <div className="md:col-span-2"><MultiCheck label="Languages Known" options={LANGUAGES} value={languagesKnown} onChange={setLanguagesKnown} /></div>
            <div className="md:col-span-2 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
              <p className="mb-2 text-sm font-medium text-slate-800">Profile photograph</p>
              <input ref={photoRef} type="file" accept="image/*" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) upload.mutate(f); e.target.value = ""; }} />
              <div className="flex flex-wrap gap-2">
                <Button type="button" size="sm" variant="secondary" loading={upload.isPending} onClick={() => photoRef.current?.click()}>Upload photo</Button>
                {photoUrl ? <Button type="button" size="sm" variant="secondary" onClick={() => setPhotoUrl("")}>Clear</Button> : null}
              </div>
              <TextInput label="Or photo URL" value={photoUrl} onChange={setPhotoUrl} />
              {photoUrl ? <img src={photoUrl} alt="" className="mt-3 h-24 w-24 rounded-full object-cover ring-1 ring-slate-200" /> : null}
            </div>
          </FieldGrid>
        )}

        {tab === "address" && (
          <FieldGrid>
            <Select label="Country *" value={address.country} onChange={(v) => setAddress((a) => ({ ...a, country: v }))} options={COUNTRIES.map((c) => ({ value: c, label: c }))} />
            <Select label="State" value={address.state} onChange={(v) => setAddress((a) => ({ ...a, state: v }))} options={INDIAN_STATES.map((s) => ({ value: s, label: s || "—" }))} />
            <TextInput label="City *" value={address.city} onChange={(v) => setAddress((a) => ({ ...a, city: v }))} />
            <TextInput label="Postal Code" value={address.postal_code} onChange={(v) => setAddress((a) => ({ ...a, postal_code: v }))} />
            <div className="md:col-span-2"><TextArea label="Current Address" value={address.current_address} onChange={(v) => setAddress((a) => ({ ...a, current_address: v }))} /></div>
            <div className="md:col-span-2"><TextArea label="Permanent Address" value={address.permanent_address} onChange={(v) => setAddress((a) => ({ ...a, permanent_address: v }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Preferred Training Locations" options={locationLabels.length ? locationLabels : ["Main campus"]} value={address.preferred_locations} onChange={(preferred_locations) => setAddress((a) => ({ ...a, preferred_locations }))} /></div>
            <Toggle label="Willing to Travel" checked={address.willing_to_travel} onChange={(v) => setAddress((a) => ({ ...a, willing_to_travel: v }))} />
            <div className="md:col-span-2">
              <MultiCheck
                label="Assigned Institute Branch"
                options={locationOptions.map((l) => l.label)}
                value={locationOptions.filter((l) => address.branch_ids.includes(l.value)).map((l) => l.label)}
                onChange={(labels) => setAddress((a) => ({ ...a, branch_ids: locationOptions.filter((l) => labels.includes(l.label)).map((l) => l.value) }))}
              />
            </div>
          </FieldGrid>
        )}

        {tab === "professional" && (
          <FieldGrid>
            <TextInput label="Professional Designation *" value={professional.designation} onChange={(v) => setProfessional((p) => ({ ...p, designation: v }))} />
            <Select label="Trainer Type *" value={professional.trainer_type} onChange={(v) => setProfessional((p) => ({ ...p, trainer_type: v }))} options={TRAINER_TYPES.map((t) => ({ value: t, label: t }))} />
            <div className="md:col-span-2"><TextArea label="Professional Summary *" value={professional.summary} onChange={(v) => setProfessional((p) => ({ ...p, summary: v }))} /></div>
            <TextInput label="Current Company" value={professional.current_company} onChange={(v) => setProfessional((p) => ({ ...p, current_company: v }))} />
            <TextInput label="Current Job Role" value={professional.current_role} onChange={(v) => setProfessional((p) => ({ ...p, current_role: v }))} />
            <TextInput label="Industry Experience (years) *" value={professional.industry_years} onChange={(v) => setProfessional((p) => ({ ...p, industry_years: v }))} />
            <TextInput label="Industry Experience (months)" value={professional.industry_months} onChange={(v) => setProfessional((p) => ({ ...p, industry_months: v }))} />
            <TextInput label="Teaching Experience (years) *" value={professional.teaching_years} onChange={(v) => setProfessional((p) => ({ ...p, teaching_years: v }))} />
            <TextInput label="Teaching Experience (months)" value={professional.teaching_months} onChange={(v) => setProfessional((p) => ({ ...p, teaching_months: v }))} />
            <Select label="Primary Specialization *" value={professional.primary_specialization} onChange={(v) => setProfessional((p) => ({ ...p, primary_specialization: v }))} options={SPECIALIZATIONS.map((s) => ({ value: s, label: s }))} />
            <div className="md:col-span-2"><MultiCheck label="Secondary Specializations" options={SPECIALIZATIONS} value={professional.secondary_specializations} onChange={(secondary_specializations) => setProfessional((p) => ({ ...p, secondary_specializations }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Industry Expertise" options={INDUSTRIES} value={professional.industry_expertise} onChange={(industry_expertise) => setProfessional((p) => ({ ...p, industry_expertise }))} /></div>
            <TextInput label="LinkedIn Profile" value={professional.linkedin} onChange={(v) => setProfessional((p) => ({ ...p, linkedin: v }))} />
            <TextInput label="Portfolio Website" value={professional.portfolio} onChange={(v) => setProfessional((p) => ({ ...p, portfolio: v }))} />
            <TextInput label="Resume / CV URL" value={professional.resume_url} onChange={(v) => setProfessional((p) => ({ ...p, resume_url: v }))} />
            <TextInput label="Introduction Video URL" value={professional.intro_video_url} onChange={(v) => setProfessional((p) => ({ ...p, intro_video_url: v }))} />
            <div className="md:col-span-2 space-y-2">
              <p className="text-sm font-medium">Previous Companies</p>
              {professional.previous_companies.map((c) => (
                <div key={c.id} className="grid gap-2 md:grid-cols-4">
                  <TextInput label="Company" value={c.name} onChange={(v) => setProfessional((p) => ({ ...p, previous_companies: p.previous_companies.map((x) => x.id === c.id ? { ...x, name: v } : x) }))} />
                  <TextInput label="Role" value={c.role} onChange={(v) => setProfessional((p) => ({ ...p, previous_companies: p.previous_companies.map((x) => x.id === c.id ? { ...x, role: v } : x) }))} />
                  <TextInput label="Years" value={c.years} onChange={(v) => setProfessional((p) => ({ ...p, previous_companies: p.previous_companies.map((x) => x.id === c.id ? { ...x, years: v } : x) }))} />
                  <div className="flex items-end"><Button type="button" size="sm" variant="secondary" onClick={() => setProfessional((p) => ({ ...p, previous_companies: p.previous_companies.filter((x) => x.id !== c.id) }))}>Remove</Button></div>
                </div>
              ))}
              <Button type="button" size="sm" variant="secondary" onClick={() => setProfessional((p) => ({ ...p, previous_companies: [...p.previous_companies, { id: nid(), name: "", role: "", years: "" }] }))}>Add company</Button>
            </div>
            <div className="md:col-span-2 space-y-2">
              <p className="text-sm font-medium">Previous Training Institutes</p>
              {professional.previous_institutes.map((c) => (
                <div key={c.id} className="grid gap-2 md:grid-cols-4">
                  <TextInput label="Institute" value={c.name} onChange={(v) => setProfessional((p) => ({ ...p, previous_institutes: p.previous_institutes.map((x) => x.id === c.id ? { ...x, name: v } : x) }))} />
                  <TextInput label="Role" value={c.role} onChange={(v) => setProfessional((p) => ({ ...p, previous_institutes: p.previous_institutes.map((x) => x.id === c.id ? { ...x, role: v } : x) }))} />
                  <TextInput label="Years" value={c.years} onChange={(v) => setProfessional((p) => ({ ...p, previous_institutes: p.previous_institutes.map((x) => x.id === c.id ? { ...x, years: v } : x) }))} />
                  <div className="flex items-end"><Button type="button" size="sm" variant="secondary" onClick={() => setProfessional((p) => ({ ...p, previous_institutes: p.previous_institutes.filter((x) => x.id !== c.id) }))}>Remove</Button></div>
                </div>
              ))}
              <Button type="button" size="sm" variant="secondary" onClick={() => setProfessional((p) => ({ ...p, previous_institutes: [...p.previous_institutes, { id: nid(), name: "", role: "", years: "" }] }))}>Add institute</Button>
            </div>
          </FieldGrid>
        )}

        {tab === "education" && (
          <div className="space-y-4">
            {education.map((e, idx) => (
              <div key={e.id} className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                <div className="mb-3 flex justify-between"><p className="text-sm font-semibold">Qualification {idx + 1}</p>
                  <Button type="button" size="sm" variant="secondary" onClick={() => setEducation((all) => all.filter((x) => x.id !== e.id))}>Remove</Button></div>
                <FieldGrid>
                  <Select label="Qualification" value={e.qualification} onChange={(v) => setEducation((all) => all.map((x) => x.id === e.id ? { ...x, qualification: v } : x))} options={QUALIFICATIONS.map((q) => ({ value: q, label: q }))} />
                  <TextInput label="Degree / Diploma Name" value={e.degree} onChange={(v) => setEducation((all) => all.map((x) => x.id === e.id ? { ...x, degree: v } : x))} />
                  <TextInput label="Specialization" value={e.specialization} onChange={(v) => setEducation((all) => all.map((x) => x.id === e.id ? { ...x, specialization: v } : x))} />
                  <TextInput label="University" value={e.university} onChange={(v) => setEducation((all) => all.map((x) => x.id === e.id ? { ...x, university: v } : x))} />
                  <TextInput label="College / Institution" value={e.college} onChange={(v) => setEducation((all) => all.map((x) => x.id === e.id ? { ...x, college: v } : x))} />
                  <TextInput label="Start Year" value={e.start_year} onChange={(v) => setEducation((all) => all.map((x) => x.id === e.id ? { ...x, start_year: v } : x))} />
                  <TextInput label="Passing Year" value={e.passing_year} onChange={(v) => setEducation((all) => all.map((x) => x.id === e.id ? { ...x, passing_year: v } : x))} />
                  <TextInput label="Percentage / CGPA" value={e.score} onChange={(v) => setEducation((all) => all.map((x) => x.id === e.id ? { ...x, score: v } : x))} />
                  <TextInput label="Certificate URL" value={e.certificate_url} onChange={(v) => setEducation((all) => all.map((x) => x.id === e.id ? { ...x, certificate_url: v } : x))} />
                  <Select label="Verification Status" value={e.verification} onChange={(v) => setEducation((all) => all.map((x) => x.id === e.id ? { ...x, verification: v } : x))} options={["Pending", "Verified", "Rejected"].map((s) => ({ value: s, label: s }))} />
                </FieldGrid>
              </div>
            ))}
            <Button type="button" variant="secondary" onClick={() => setEducation((e) => [...e, { id: nid(), qualification: "Bachelor's", degree: "", specialization: "", university: "", college: "", start_year: "", passing_year: "", score: "", certificate_url: "", verification: "Pending" }])}>Add qualification</Button>
          </div>
        )}

        {tab === "skills" && (
          <FieldGrid>
            <div className="md:col-span-2"><MultiCheck label="Primary Technical Skills" options={TECH} value={skills.primary} onChange={(primary) => setSkills((s) => ({ ...s, primary }))} /></div>
            <div className="md:col-span-2"><TagInput label="Secondary Technical Skills" value={skills.secondary} onChange={(secondary) => setSkills((s) => ({ ...s, secondary }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Programming Languages" options={TECH} value={skills.programming} onChange={(programming) => setSkills((s) => ({ ...s, programming }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Frameworks and Libraries" options={FRAMEWORKS} value={skills.frameworks} onChange={(frameworks) => setSkills((s) => ({ ...s, frameworks }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Databases" options={DATABASES} value={skills.databases} onChange={(databases) => setSkills((s) => ({ ...s, databases }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Cloud Platforms" options={CLOUD} value={skills.cloud} onChange={(cloud) => setSkills((s) => ({ ...s, cloud }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Software and Tools" options={TOOLS} value={skills.tools} onChange={(tools) => setSkills((s) => ({ ...s, tools }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Domain Knowledge" options={INDUSTRIES} value={skills.domain} onChange={(domain) => setSkills((s) => ({ ...s, domain }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Soft Skills" options={SOFT} value={skills.soft} onChange={(soft) => setSkills((s) => ({ ...s, soft }))} /></div>
            <Select label="Skill Proficiency" value={skills.proficiency} onChange={(v) => setSkills((s) => ({ ...s, proficiency: v }))} options={PROFICIENCY.map((p) => ({ value: p, label: p }))} />
            <TextInput label="Experience per Skill (note)" value={skills.experience_note} onChange={(v) => setSkills((s) => ({ ...s, experience_note: v }))} />
            <TextInput label="Last Used Date" type="date" value={skills.last_used} onChange={(v) => setSkills((s) => ({ ...s, last_used: v }))} />
            <Alert kind="info">Skill verification status is automatic / admin-verified after review.</Alert>
          </FieldGrid>
        )}

        {tab === "certifications" && (
          <div className="space-y-4">
            {certifications.map((c, idx) => (
              <div key={c.id} className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                <div className="mb-3 flex justify-between"><p className="text-sm font-semibold">Certification {idx + 1}</p>
                  <Button type="button" size="sm" variant="secondary" onClick={() => setCertifications((all) => all.filter((x) => x.id !== c.id))}>Remove</Button></div>
                <FieldGrid>
                  <TextInput label="Certification Name" value={c.name} onChange={(v) => setCertifications((all) => all.map((x) => x.id === c.id ? { ...x, name: v } : x))} />
                  <Select label="Category" value={c.category} onChange={(v) => setCertifications((all) => all.map((x) => x.id === c.id ? { ...x, category: v } : x))} options={CERT_CATS.map((s) => ({ value: s, label: s }))} />
                  <TextInput label="Issuing Organization" value={c.org} onChange={(v) => setCertifications((all) => all.map((x) => x.id === c.id ? { ...x, org: v } : x))} />
                  <TextInput label="Credential ID" value={c.credential_id} onChange={(v) => setCertifications((all) => all.map((x) => x.id === c.id ? { ...x, credential_id: v } : x))} />
                  <TextInput label="Credential URL" value={c.credential_url} onChange={(v) => setCertifications((all) => all.map((x) => x.id === c.id ? { ...x, credential_url: v } : x))} />
                  <TextInput label="Issue Date" type="date" value={c.issue_date} onChange={(v) => setCertifications((all) => all.map((x) => x.id === c.id ? { ...x, issue_date: v } : x))} />
                  <TextInput label="Expiry Date" type="date" value={c.expiry_date} onChange={(v) => setCertifications((all) => all.map((x) => x.id === c.id ? { ...x, expiry_date: v } : x))} />
                  <Toggle label="No Expiry" checked={c.no_expiry} onChange={(v) => setCertifications((all) => all.map((x) => x.id === c.id ? { ...x, no_expiry: v } : x))} />
                  <TextInput label="Certificate Document URL" value={c.document_url} onChange={(v) => setCertifications((all) => all.map((x) => x.id === c.id ? { ...x, document_url: v } : x))} />
                  <Select label="Verification Status" value={c.verification} onChange={(v) => setCertifications((all) => all.map((x) => x.id === c.id ? { ...x, verification: v } : x))} options={["Pending", "Verified", "Rejected"].map((s) => ({ value: s, label: s }))} />
                </FieldGrid>
              </div>
            ))}
            <Button type="button" variant="secondary" onClick={() => setCertifications((c) => [...c, { id: nid(), name: "", category: "Cloud", org: "", credential_id: "", credential_url: "", issue_date: "", expiry_date: "", no_expiry: false, document_url: "", verification: "Pending" }])}>Add certification</Button>
          </div>
        )}

        {tab === "capabilities" && (
          <FieldGrid>
            <div className="md:col-span-2"><MultiCheck label="Training Categories *" options={TRAIN_CATS} value={capabilities.training_categories} onChange={(training_categories) => setCapabilities((c) => ({ ...c, training_categories }))} /></div>
            <div className="md:col-span-2">
              <MultiCheck
                label="Eligible Courses *"
                options={courseOptions.map((c) => c.label)}
                value={courseOptions.filter((c) => capabilities.eligible_course_ids.includes(c.value)).map((c) => c.label)}
                onChange={(labels) => setCapabilities((c) => ({ ...c, eligible_course_ids: courseOptions.filter((o) => labels.includes(o.label)).map((o) => o.value) }))}
              />
            </div>
            <TextInput label="Eligible Course Modules" value={capabilities.eligible_modules} onChange={(v) => setCapabilities((c) => ({ ...c, eligible_modules: v }))} hint="Comma-separated module names" />
            <Select label="Training Mode *" value={capabilities.training_mode} onChange={(v) => setCapabilities((c) => ({ ...c, training_mode: v }))} options={MODES.map((m) => ({ value: m, label: m }))} />
            <div className="md:col-span-2"><MultiCheck label="Teaching Languages *" options={LANGUAGES} value={capabilities.teaching_languages} onChange={(teaching_languages) => setCapabilities((c) => ({ ...c, teaching_languages }))} /></div>
            <Select label="Preferred Student Level" value={capabilities.preferred_level} onChange={(v) => setCapabilities((c) => ({ ...c, preferred_level: v }))} options={LEVELS.map((l) => ({ value: l, label: l }))} />
            <div className="md:col-span-2"><MultiCheck label="Target Audience" options={AUDIENCES} value={capabilities.target_audience} onChange={(target_audience) => setCapabilities((c) => ({ ...c, target_audience }))} /></div>
            <TextInput label="Maximum Batch Size" value={capabilities.max_batch_size} onChange={(v) => setCapabilities((c) => ({ ...c, max_batch_size: v }))} />
            <Toggle label="Corporate Training Available" checked={capabilities.corporate} onChange={(v) => setCapabilities((c) => ({ ...c, corporate: v }))} />
            <Toggle label="One-to-One Training" checked={capabilities.one_to_one} onChange={(v) => setCapabilities((c) => ({ ...c, one_to_one: v }))} />
            <Toggle label="Practical Training" checked={capabilities.practical} onChange={(v) => setCapabilities((c) => ({ ...c, practical: v }))} />
            <Toggle label="Live Project Guidance" checked={capabilities.live_projects} onChange={(v) => setCapabilities((c) => ({ ...c, live_projects: v }))} />
            <Toggle label="Assignment Evaluation" checked={capabilities.assignment_eval} onChange={(v) => setCapabilities((c) => ({ ...c, assignment_eval: v }))} />
            <Toggle label="Examination Preparation" checked={capabilities.exam_prep} onChange={(v) => setCapabilities((c) => ({ ...c, exam_prep: v }))} />
            <Toggle label="Interview Preparation" checked={capabilities.interview_prep} onChange={(v) => setCapabilities((c) => ({ ...c, interview_prep: v }))} />
            <Toggle label="Resume Guidance" checked={capabilities.resume_guidance} onChange={(v) => setCapabilities((c) => ({ ...c, resume_guidance: v }))} />
            <Toggle label="Career Counselling" checked={capabilities.career_counselling} onChange={(v) => setCapabilities((c) => ({ ...c, career_counselling: v }))} />
            <Toggle label="Student Mentoring" checked={capabilities.mentoring} onChange={(v) => setCapabilities((c) => ({ ...c, mentoring: v }))} />
            <div className="md:col-span-2"><TextArea label="Teaching Methodology" value={capabilities.methodology} onChange={(v) => setCapabilities((c) => ({ ...c, methodology: v }))} /></div>
            <TextInput label="Sample Training Materials URL" value={capabilities.sample_materials_url} onChange={(v) => setCapabilities((c) => ({ ...c, sample_materials_url: v }))} />
          </FieldGrid>
        )}

        {tab === "availability" && (
          <FieldGrid>
            <Alert kind="info">Scheduling should prevent overlapping trainer assignments when batches are assigned.</Alert>
            <div className="md:col-span-2"><MultiCheck label="Available Days *" options={DAYS} value={availability.days} onChange={(days) => setAvailability((a) => ({ ...a, days }))} /></div>
            <TextInput label="Available From Time *" type="time" value={availability.from_time} onChange={(v) => setAvailability((a) => ({ ...a, from_time: v }))} />
            <TextInput label="Available To Time *" type="time" value={availability.to_time} onChange={(v) => setAvailability((a) => ({ ...a, to_time: v }))} />
            <Select label="Time Zone *" value={availability.timezone} onChange={(v) => setAvailability((a) => ({ ...a, timezone: v }))} options={TIMEZONES.map((t) => ({ value: t, label: t }))} />
            <Toggle label="Weekday Availability" checked={availability.weekday} onChange={(v) => setAvailability((a) => ({ ...a, weekday: v }))} />
            <Toggle label="Weekend Availability" checked={availability.weekend} onChange={(v) => setAvailability((a) => ({ ...a, weekend: v }))} />
            <TextInput label="Max Hours per Day" value={availability.max_hours_day} onChange={(v) => setAvailability((a) => ({ ...a, max_hours_day: v }))} />
            <TextInput label="Max Hours per Week" value={availability.max_hours_week} onChange={(v) => setAvailability((a) => ({ ...a, max_hours_week: v }))} />
            <TextInput label="Max Concurrent Batches" value={availability.max_concurrent_batches} onChange={(v) => setAvailability((a) => ({ ...a, max_concurrent_batches: v }))} />
            <TextInput label="Available From Date" type="date" value={availability.available_from} onChange={(v) => setAvailability((a) => ({ ...a, available_from: v }))} />
            <TextInput label="Available Until Date" type="date" value={availability.available_until} onChange={(v) => setAvailability((a) => ({ ...a, available_until: v }))} />
            <TextInput label="Unavailable Dates" value={availability.unavailable_dates} onChange={(v) => setAvailability((a) => ({ ...a, unavailable_dates: v }))} hint="Comma-separated YYYY-MM-DD" />
            <TextInput label="Preferred Class Duration (minutes)" value={availability.preferred_class_duration} onChange={(v) => setAvailability((a) => ({ ...a, preferred_class_duration: v }))} />
            <Select label="Current Availability" value={availability.current} onChange={(v) => setAvailability((a) => ({ ...a, current: v }))} options={["Available", "Busy", "On Leave"].map((s) => ({ value: s, label: s }))} />
          </FieldGrid>
        )}

        {tab === "assignments" && (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">A trainer can handle multiple courses and batches, subject to availability. Hours and students calculate after delivery.</p>
            {assignments.map((a, idx) => (
              <div key={a.id} className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                <div className="mb-3 flex justify-between"><p className="text-sm font-semibold">Assignment {idx + 1}</p>
                  <Button type="button" size="sm" variant="secondary" onClick={() => setAssignments((all) => all.filter((x) => x.id !== a.id))}>Remove</Button></div>
                <FieldGrid>
                  <Select label="Assigned Course" value={a.course_id} onChange={(v) => setAssignments((all) => all.map((x) => x.id === a.id ? { ...x, course_id: v } : x))} options={[{ value: "", label: "—" }, ...courseOptions]} />
                  <TextInput label="Assigned Batch ID" value={a.batch_id} onChange={(v) => setAssignments((all) => all.map((x) => x.id === a.id ? { ...x, batch_id: v } : x))} />
                  <TextInput label="Assigned Modules" value={a.modules} onChange={(v) => setAssignments((all) => all.map((x) => x.id === a.id ? { ...x, modules: v } : x))} />
                  <Select label="Trainer Role" value={a.role} onChange={(v) => setAssignments((all) => all.map((x) => x.id === a.id ? { ...x, role: v } : x))} options={ROLES.map((r) => ({ value: r, label: r }))} />
                  <TextInput label="Start Date" type="date" value={a.start_date} onChange={(v) => setAssignments((all) => all.map((x) => x.id === a.id ? { ...x, start_date: v } : x))} />
                  <TextInput label="End Date" type="date" value={a.end_date} onChange={(v) => setAssignments((all) => all.map((x) => x.id === a.id ? { ...x, end_date: v } : x))} />
                  <TextInput label="Assigned Training Hours" value={a.assigned_hours} onChange={(v) => setAssignments((all) => all.map((x) => x.id === a.id ? { ...x, assigned_hours: v } : x))} />
                  <Select label="Assignment Status" value={a.status} onChange={(v) => setAssignments((all) => all.map((x) => x.id === a.id ? { ...x, status: v } : x))} options={ASSIGN_STATUS.map((s) => ({ value: s, label: s }))} />
                  <div className="md:col-span-2"><TextArea label="Assignment Notes" value={a.notes} onChange={(v) => setAssignments((all) => all.map((x) => x.id === a.id ? { ...x, notes: v } : x))} /></div>
                  <p className="text-xs text-slate-500 md:col-span-2">Completed / remaining hours and assigned students: automatic after sessions.</p>
                </FieldGrid>
              </div>
            ))}
            <Button type="button" variant="secondary" onClick={() => setAssignments((a) => [...a, { id: nid(), course_id: "", batch_id: "", modules: "", role: "Primary", start_date: "", end_date: "", assigned_hours: "", status: "scheduled", notes: "" }])}>Add assignment</Button>
          </div>
        )}

        {tab === "employment" && (
          <FieldGrid>
            <TextInput label="Employee / Contractor Code" value={employment.contractor_code} onChange={(v) => setEmployment((e) => ({ ...e, contractor_code: v }))} />
            <Select label="Employment Type" value={employment.employment_type} onChange={(v) => setEmployment((e) => ({ ...e, employment_type: v }))} options={EMP_TYPES.map((t) => ({ value: t, label: t }))} />
            <TextInput label="Joining Date" type="date" value={employment.joining_date} onChange={(v) => setEmployment((e) => ({ ...e, joining_date: v }))} />
            <TextInput label="Contract Start" type="date" value={employment.contract_start} onChange={(v) => setEmployment((e) => ({ ...e, contract_start: v }))} />
            <TextInput label="Contract End" type="date" value={employment.contract_end} onChange={(v) => setEmployment((e) => ({ ...e, contract_end: v }))} />
            <TextInput label="Department" value={employment.department} onChange={(v) => setEmployment((e) => ({ ...e, department: v }))} />
            <TextInput label="Reporting Manager" value={employment.reporting_manager} onChange={(v) => setEmployment((e) => ({ ...e, reporting_manager: v }))} />
            <TextInput label="Assigned Coordinator" value={employment.coordinator} onChange={(v) => setEmployment((e) => ({ ...e, coordinator: v }))} />
            <TextInput label="Probation Period" value={employment.probation} onChange={(v) => setEmployment((e) => ({ ...e, probation: v }))} />
            <TextInput label="Notice Period" value={employment.notice} onChange={(v) => setEmployment((e) => ({ ...e, notice: v }))} />
            <TextInput label="Employment Agreement URL" value={employment.agreement_url} onChange={(v) => setEmployment((e) => ({ ...e, agreement_url: v }))} />
            <TextInput label="NDA URL" value={employment.nda_url} onChange={(v) => setEmployment((e) => ({ ...e, nda_url: v }))} />
            <Select label="Contract Status" value={employment.contract_status} onChange={(v) => setEmployment((e) => ({ ...e, contract_status: v }))} options={["Active", "Expired", "Terminated"].map((s) => ({ value: s, label: s }))} />
            <TextInput label="Exit Date" type="date" value={employment.exit_date} onChange={(v) => setEmployment((e) => ({ ...e, exit_date: v }))} />
            <div className="md:col-span-2"><TextArea label="Exit Reason" value={employment.exit_reason} onChange={(v) => setEmployment((e) => ({ ...e, exit_reason: v }))} /></div>
          </FieldGrid>
        )}

        {tab === "compensation" && (
          <FieldGrid>
            <div className="md:col-span-2"><Alert kind="warning">Trainer compensation is separate from institute course fees and ApplyXAI platform billing. Bank details are encrypted and shown only as configured.</Alert></div>
            <Select label="Compensation Type" value={compensation.compensation_type} onChange={(v) => setCompensation((c) => ({ ...c, compensation_type: v }))} options={COMP_TYPES.map((t) => ({ value: t, label: t }))} />
            <Select label="Currency" value={compensation.currency} onChange={(v) => setCompensation((c) => ({ ...c, currency: v }))} options={[{ value: "INR", label: "INR" }, { value: "USD", label: "USD" }]} />
            <TextInput label="Base Compensation" value={compensation.base} onChange={(v) => setCompensation((c) => ({ ...c, base: v }))} />
            <TextInput label="Hourly Rate" value={compensation.hourly} onChange={(v) => setCompensation((c) => ({ ...c, hourly: v }))} />
            <TextInput label="Session Rate" value={compensation.session} onChange={(v) => setCompensation((c) => ({ ...c, session: v }))} />
            <TextInput label="Batch Rate" value={compensation.batch} onChange={(v) => setCompensation((c) => ({ ...c, batch: v }))} />
            <TextInput label="Course Rate" value={compensation.course} onChange={(v) => setCompensation((c) => ({ ...c, course: v }))} />
            <Select label="Payment Frequency" value={compensation.frequency} onChange={(v) => setCompensation((c) => ({ ...c, frequency: v }))} options={PAY_FREQ.map((t) => ({ value: t, label: t }))} />
            <TextInput label="Payment Due Rule" value={compensation.due_rule} onChange={(v) => setCompensation((c) => ({ ...c, due_rule: v }))} />
            <TextInput label="Travel Allowance" value={compensation.travel} onChange={(v) => setCompensation((c) => ({ ...c, travel: v }))} />
            <Toggle label="GST Applicable" checked={compensation.gst_applicable} onChange={(v) => setCompensation((c) => ({ ...c, gst_applicable: v }))} />
            {compensation.gst_applicable ? <TextInput label="GSTIN" value={compensation.gstin} onChange={(v) => setCompensation((c) => ({ ...c, gstin: v }))} /> : null}
            <Toggle label="TDS Applicable" checked={compensation.tds_applicable} onChange={(v) => setCompensation((c) => ({ ...c, tds_applicable: v }))} />
            <TextInput label="PAN" value={compensation.pan} onChange={(v) => setCompensation((c) => ({ ...c, pan: v }))} />
            <Select label="Payment Method" value={compensation.payment_method} onChange={(v) => setCompensation((c) => ({ ...c, payment_method: v }))} options={PAY_METHODS.map((t) => ({ value: t, label: t }))} />
            <TextInput label="Bank Account Holder" value={compensation.account_holder} onChange={(v) => setCompensation((c) => ({ ...c, account_holder: v }))} />
            <TextInput label="Bank Name" value={compensation.bank_name} onChange={(v) => setCompensation((c) => ({ ...c, bank_name: v }))} />
            <TextInput label="Bank Account Number" type="password" value={compensation.bank_account_number} onChange={(v) => setCompensation((c) => ({ ...c, bank_account_number: v }))} hint="Encrypted at rest; leave blank to keep existing" />
            <TextInput label="IFSC Code" value={compensation.ifsc} onChange={(v) => setCompensation((c) => ({ ...c, ifsc: v }))} />
            <TextInput label="UPI ID" value={compensation.upi} onChange={(v) => setCompensation((c) => ({ ...c, upi: v }))} />
            <div className="md:col-span-2 space-y-2">
              <p className="text-sm font-medium">Other allowances</p>
              {compensation.other.map((a) => (
                <div key={a.id} className="grid gap-2 md:grid-cols-[1fr_8rem_auto]">
                  <TextInput label="Label" value={a.label} onChange={(v) => setCompensation((c) => ({ ...c, other: c.other.map((x) => x.id === a.id ? { ...x, label: v } : x) }))} />
                  <TextInput label="Amount" value={a.amount} onChange={(v) => setCompensation((c) => ({ ...c, other: c.other.map((x) => x.id === a.id ? { ...x, amount: v } : x) }))} />
                  <div className="flex items-end"><Button type="button" size="sm" variant="secondary" onClick={() => setCompensation((c) => ({ ...c, other: c.other.filter((x) => x.id !== a.id) }))}>Remove</Button></div>
                </div>
              ))}
              <Button type="button" size="sm" variant="secondary" onClick={() => setCompensation((c) => ({ ...c, other: [...c.other, { id: nid(), label: "", amount: "" }] }))}>Add allowance</Button>
            </div>
            <p className="text-xs text-slate-500 md:col-span-2">Total earned / paid / outstanding and payment history are calculated from finance records.</p>
          </FieldGrid>
        )}

        {tab === "documents" && (
          <FieldGrid>
            <Alert kind="info">Identity documents are optional unless employment/compliance requires them.</Alert>
            <TextInput label="Identity Document URL" value={documents.identity_url} onChange={(v) => setDocuments((d) => ({ ...d, identity_url: v }))} />
            <TextInput label="Address Proof URL" value={documents.address_proof_url} onChange={(v) => setDocuments((d) => ({ ...d, address_proof_url: v }))} />
            <TextInput label="Resume URL" value={documents.resume_url} onChange={(v) => setDocuments((d) => ({ ...d, resume_url: v }))} />
            <TextInput label="Educational Certificates (URLs)" value={documents.edu_certs} onChange={(v) => setDocuments((d) => ({ ...d, edu_certs: v }))} hint="Comma-separated" />
            <TextInput label="Professional Certificates (URLs)" value={documents.prof_certs} onChange={(v) => setDocuments((d) => ({ ...d, prof_certs: v }))} />
            <TextInput label="Experience Letters (URLs)" value={documents.experience_letters} onChange={(v) => setDocuments((d) => ({ ...d, experience_letters: v }))} />
            <TextInput label="Employment Agreement URL" value={documents.agreement_url} onChange={(v) => setDocuments((d) => ({ ...d, agreement_url: v }))} />
            <Select label="Background Verification Status" value={documents.bg_status} onChange={(v) => setDocuments((d) => ({ ...d, bg_status: v }))} options={BG_STATUS.map((s) => ({ value: s, label: s }))} />
            <div className="md:col-span-2"><TextArea label="Verification Remarks" value={documents.verification_remarks} onChange={(v) => setDocuments((d) => ({ ...d, verification_remarks: v }))} /></div>
            <div className="md:col-span-2 space-y-2">
              <p className="text-sm font-medium">References</p>
              {documents.references.map((r) => (
                <div key={r.id} className="grid gap-2 md:grid-cols-4">
                  <TextInput label="Name" value={r.name} onChange={(v) => setDocuments((d) => ({ ...d, references: d.references.map((x) => x.id === r.id ? { ...x, name: v } : x) }))} />
                  <TextInput label="Phone" value={r.phone} onChange={(v) => setDocuments((d) => ({ ...d, references: d.references.map((x) => x.id === r.id ? { ...x, phone: v } : x) }))} />
                  <TextInput label="Relation" value={r.relation} onChange={(v) => setDocuments((d) => ({ ...d, references: d.references.map((x) => x.id === r.id ? { ...x, relation: v } : x) }))} />
                  <div className="flex items-end"><Button type="button" size="sm" variant="secondary" onClick={() => setDocuments((d) => ({ ...d, references: d.references.filter((x) => x.id !== r.id) }))}>Remove</Button></div>
                </div>
              ))}
              <Button type="button" size="sm" variant="secondary" onClick={() => setDocuments((d) => ({ ...d, references: [...d.references, { id: nid(), name: "", phone: "", relation: "" }] }))}>Add reference</Button>
            </div>
          </FieldGrid>
        )}

        {tab === "portal" && (
          <FieldGrid>
            <Toggle label="Enable Trainer Portal Access" checked={portal.enable_access} onChange={(v) => setPortal((p) => ({ ...p, enable_access: v }))} />
            <TextInput label="Login Email" type="email" value={portal.login_email || email} onChange={(v) => setPortal((p) => ({ ...p, login_email: v }))} />
            <Toggle label="Send Account Invitation" checked={portal.send_invite} onChange={(v) => setPortal((p) => ({ ...p, send_invite: v }))} />
            <Select label="Account Status" value={portal.account_status} onChange={(v) => setPortal((p) => ({ ...p, account_status: v }))} options={["Invited", "Active", "Suspended"].map((s) => ({ value: s, label: s }))} />
            <p className="text-sm text-slate-600 md:col-span-2">Assigned role is Trainer. 2FA status and last login are automatic after the account is created.</p>
            <div className="md:col-span-2">
              <MultiCheck
                label="Assigned Branches"
                options={locationOptions.map((l) => l.label)}
                value={locationOptions.filter((l) => portal.assigned_branches.includes(l.value)).map((l) => l.label)}
                onChange={(labels) => setPortal((p) => ({ ...p, assigned_branches: locationOptions.filter((o) => labels.includes(o.label)).map((o) => o.value) }))}
              />
            </div>
            <div className="md:col-span-2">
              <MultiCheck
                label="Assigned Courses"
                options={courseOptions.map((c) => c.label)}
                value={courseOptions.filter((c) => portal.assigned_courses.includes(c.value)).map((c) => c.label)}
                onChange={(labels) => setPortal((p) => ({ ...p, assigned_courses: courseOptions.filter((o) => labels.includes(o.label)).map((o) => o.value) }))}
              />
            </div>
          </FieldGrid>
        )}

        <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
          <div className="flex gap-2">
            <Button type="button" variant="secondary" disabled={TABS.findIndex((t) => t.id === tab) === 0} onClick={() => { const i = TABS.findIndex((t) => t.id === tab); if (i > 0) setTab(TABS[i - 1].id); }}>Previous</Button>
            <Button type="button" variant="secondary" disabled={TABS.findIndex((t) => t.id === tab) === TABS.length - 1} onClick={() => { const i = TABS.findIndex((t) => t.id === tab); if (i < TABS.length - 1) setTab(TABS[i + 1].id); }}>Next</Button>
          </div>
          <div className="flex gap-2">
            <ButtonLink to="/institute/trainers" variant="secondary">Cancel</ButtonLink>
            <Button onClick={() => save.mutate()} loading={save.isPending} disabled={save.isPending}>Save trainer</Button>
          </div>
        </div>
      </Card>
    </>
  );
}
