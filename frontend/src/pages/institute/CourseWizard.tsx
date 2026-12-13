import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { RichHtmlEditor } from "../../components/RichHtmlEditor";
import { Select, TextArea, TextInput, Toggle } from "../../components/form";
import { useToast } from "../../components/Toast";
import { AdminTabNav, Alert, Button, ButtonLink, Card, PageHeader, Spinner } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";

type TabId =
  | "basic"
  | "delivery"
  | "eligibility"
  | "curriculum"
  | "fees"
  | "batches"
  | "trainers"
  | "certification"
  | "career"
  | "applyxai"
  | "stats"
  | "admin";

const TABS: { id: TabId; label: string }[] = [
  { id: "basic", label: "Basic" },
  { id: "delivery", label: "Duration" },
  { id: "eligibility", label: "Eligibility" },
  { id: "curriculum", label: "Curriculum" },
  { id: "fees", label: "Fees" },
  { id: "batches", label: "Batches" },
  { id: "trainers", label: "Trainers" },
  { id: "certification", label: "Certification" },
  { id: "career", label: "Career" },
  { id: "applyxai", label: "ApplyXAI" },
  { id: "stats", label: "Stats" },
  { id: "admin", label: "Admin" },
];

type Attachment = { id: string; kind: "image" | "video" | "pdf"; url: string; name: string };
type ModuleRow = {
  id: string;
  name: string;
  description: string;
  duration: string;
  topics: string[];
};
type BatchRow = {
  id: string;
  name: string;
  code: string;
  start_date: string;
  end_date: string;
  admission_start: string;
  admission_end: string;
  max_students: string;
  class_days: string[];
  start_time: string;
  end_time: string;
  trainer_id: string;
  coordinator: string;
  location_id: string;
  status: string;
};
type OtherCharge = { id: string; label: string; amount_rupees: string };

function nid() {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `id-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

function genCourseCode(title: string) {
  const base = (title || "COURSE").replace(/[^a-zA-Z0-9]+/g, "").toUpperCase().slice(0, 8) || "COURSE";
  return `CRS-${base}-${Math.random().toString(36).slice(2, 6).toUpperCase()}`;
}

function genBatchCode(name: string) {
  const base = (name || "BATCH").replace(/[^a-zA-Z0-9]+/g, "").toUpperCase().slice(0, 6) || "BATCH";
  return `BAT-${base}-${Math.random().toString(36).slice(2, 5).toUpperCase()}`;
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
      <TextInput
        label={label}
        value={draft}
        onChange={setDraft}
        hint={hint || "Press Add after each tag"}
      />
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
          <button
            key={t}
            type="button"
            className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-700"
            onClick={() => onChange(value.filter((x) => x !== t))}
          >
            {t} ×
          </button>
        ))}
      </div>
    </div>
  );
}

function FieldGrid({ children }: { children: ReactNode }) {
  return <div className="grid gap-4 md:grid-cols-2">{children}</div>;
}

const CATEGORIES: Record<string, string[]> = {
  "IT & Software": ["Full Stack", "Data Science", "Cloud", "Cybersecurity", "Testing"],
  "Banking & Finance": ["Accounting", "Banking Ops", "Insurance"],
  "Competitive Exams": ["SSC", "Banking Exams", "UPSC", "State PSC"],
  "Soft Skills": ["Communication", "Interview Prep", "Personality"],
  "Hardware & Networking": ["CCNA", "Hardware Support"],
  Other: ["General"],
};

const COURSE_TYPES = ["Certificate", "Diploma", "Crash Course", "Workshop", "Degree-affiliated", "Internship Program"];
const LEVELS = ["Beginner", "Intermediate", "Advanced", "Expert"];
const STATUSES = ["draft", "active", "inactive", "archived"];
const DURATION_UNITS = ["days", "weeks", "months", "years"];
const MODES = ["Online", "Offline", "Hybrid"];
const SCHEDULES = ["Weekday", "Weekend", "Flexible"];
const LANGUAGES = ["English", "Hindi", "Tamil", "Telugu", "Kannada", "Malayalam", "Marathi", "Bengali", "Gujarati"];
const QUALIFICATIONS = ["10th", "12th", "Diploma", "Graduate", "Postgraduate", "Any"];
const STREAMS = ["Science", "Commerce", "Arts", "Engineering", "Any"];
const AUDIENCES = ["Students", "Freshers", "Working professionals", "Career switchers", "Job seekers"];
const ASSESSMENTS = ["Quiz", "Assignment", "Viva", "Project", "Written exam", "Practical exam"];
const CLASS_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const CERT_TYPES = ["Course completion", "Participation", "Competency", "Industry partner", "Government-aligned"];
const JOB_ROLES = ["Software Developer", "Data Analyst", "Support Engineer", "Network Engineer", "Accountant", "Banking Associate", "Sales Executive", "Digital Marketer"];
const INDUSTRIES = ["IT", "BFSI", "Education", "Healthcare", "Manufacturing", "Retail", "Startups"];
const EMPLOYMENT = ["Full-time", "Part-time", "Contract", "Internship", "Freelance"];
const EXP_LEVELS = ["Fresher", "0-1 years", "1-3 years", "3-5 years", "5+ years"];
const TECH_SKILLS = ["HTML", "CSS", "JavaScript", "Python", "Java", "SQL", "Excel", "Communication"];
const TOOLS = ["VS Code", "Git", "Excel", "Power BI", "AWS", "Figma"];
const FRAMEWORKS = ["React", "Node.js", "Django", "Spring Boot", "Flutter"];
const LANGS_PROG = ["Python", "Java", "JavaScript", "C++", "SQL"];

export function CourseWizard({ editId }: { editId?: string } = {}) {
  const toast = useToast();
  const nav = useNavigate();
  const [tab, setTab] = useState<TabId>("basic");
  const hydratedRef = useRef(false);
  const trainersQ = useQuery({ queryKey: ["institute", "campus", "trainers"], queryFn: () => institute.campus.trainers() });
  const locationsQ = useQuery({ queryKey: ["institute", "campus", "locations"], queryFn: () => institute.campus.locations() });
  const courseQ = useQuery({
    queryKey: ["institute", "campus", "course", editId],
    queryFn: async () => {
      try {
        return await institute.campus.getCourse(String(editId));
      } catch {
        const { items } = await institute.campus.courses();
        const found = items.find((c) => String(c.id) === editId);
        if (!found) throw new Error("Course not found.");
        return found;
      }
    },
    enabled: Boolean(editId),
  });

  const [title, setTitle] = useState("");
  const [courseCode, setCourseCode] = useState(() => genCourseCode("COURSE"));
  const [category, setCategory] = useState("IT & Software");
  const [subcategory, setSubcategory] = useState("");
  const [courseType, setCourseType] = useState("Certificate");
  const [level, setLevel] = useState("Beginner");
  const [summary, setSummary] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState("draft");
  const [attachments, setAttachments] = useState<Attachment[]>([]);

  const [delivery, setDelivery] = useState({
    duration_value: "12",
    duration_unit: "weeks",
    total_hours: "",
    theory_hours: "",
    practical_hours: "",
    training_mode: "Offline",
    schedule_type: "Weekday",
    languages: ["English"] as string[],
    location_id: "",
    location_address: "",
    learning_platform_url: "",
    recorded_sessions: false,
    study_materials: true,
  });

  const [eligibility, setEligibility] = useState({
    min_qualification: ["Graduate"] as string[],
    streams: [] as string[],
    graduation_years: [] as string[],
    min_percentage: "",
    min_experience: "",
    max_experience: "",
    target_audience: ["Freshers"] as string[],
    prerequisite_skills: [] as string[],
    entrance_test: false,
    admission_requirements: "",
  });

  const [modules, setModules] = useState<ModuleRow[]>([
    { id: nid(), name: "Module 1", description: "", duration: "", topics: [] },
  ]);
  const [curriculum, setCurriculum] = useState({
    technical_skills: [] as string[],
    soft_skills: [] as string[],
    tools: [] as string[],
    programming_languages: [] as string[],
    frameworks: [] as string[],
    practical_assignments: true,
    live_projects: false,
    capstone_project: false,
    assessment_methods: [] as string[],
    learning_outcomes: [] as string[],
    syllabus_pdf_url: "",
  });

  const [fees, setFees] = useState({
    course_fee_rupees: "0",
    registration_fee_rupees: "0",
    examination_fee_rupees: "0",
    certification_fee_rupees: "0",
    other_charges: [] as OtherCharge[],
    currency: "INR",
    gst_applicable: true,
    gst_percent: "18",
    installment_available: false,
    installment_count: "1",
    refund_policy: "",
    payment_terms: "",
  });

  const [batches, setBatches] = useState<BatchRow[]>([]);

  const [trainers, setTrainers] = useState({
    primary_trainer_id: "",
    additional_trainer_ids: [] as string[],
  });

  const [certification, setCertification] = useState({
    certificate_provided: true,
    certificate_name: "",
    certification_type: "Course completion",
    issuing_authority: "",
    accreditation_body: "",
    industry_recognized: "Unverified",
    external_exam: false,
    exam_name: "",
    exam_url: "",
    validity: "",
    min_attendance_percent: "75",
    min_passing_score: "50",
    sample_certificate_url: "",
  });

  const [career, setCareer] = useState({
    placement_assistance: true,
    target_job_roles: [] as string[],
    target_industries: [] as string[],
    target_job_locations: [] as string[],
    employment_types: ["Full-time"] as string[],
    expected_min_salary: "",
    expected_max_salary: "",
    target_experience_level: "Fresher",
    internship_assistance: false,
    resume_preparation: true,
    interview_preparation: true,
    mock_interviews: false,
    career_counselling: false,
    relevant_companies: "",
    job_search_keywords: [] as string[],
    relevant_job_categories: [] as string[],
    placement_eligibility: "",
  });

  const [applyxai, setApplyxai] = useState({
    job_matching_enabled: true,
    ai_skill_mapping: "Automatic",
    primary_job_roles: [] as string[],
    alternative_job_roles: [] as string[],
    mandatory_skills: [] as string[],
    preferred_skills: [] as string[],
    discovery_keywords: [] as string[],
    excluded_keywords: [] as string[],
    career_roadmap: "",
    placement_readiness: "",
    note: "Course completion does not auto-verify skills or authorize job applications.",
  });

  const [admin, setAdmin] = useState({
    visibility: "public",
    internal_notes: "",
    display_order: "0",
  });

  const [urlKind, setUrlKind] = useState<"image" | "video" | "pdf">("image");
  const [urlValue, setUrlValue] = useState("");
  const [urlName, setUrlName] = useState("");
  const imageRef = useRef<HTMLInputElement>(null);
  const videoRef = useRef<HTMLInputElement>(null);
  const pdfRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const c = courseQ.data;
    if (!editId || !c || hydratedRef.current) return;
    hydratedRef.current = true;
    const details = (c.details || {}) as Record<string, unknown>;
    setTitle(String(c.title || ""));
    if (c.course_code) setCourseCode(String(c.course_code));
    if (c.category) setCategory(String(c.category));
    if (c.subcategory) setSubcategory(String(c.subcategory));
    if (c.course_type) setCourseType(String(c.course_type));
    if (c.level) setLevel(String(c.level));
    if (c.summary) setSummary(String(c.summary));
    if (c.description) setDescription(String(c.description));
    if (c.status) setStatus(String(c.status));
    if (Array.isArray(c.attachments)) {
      setAttachments(
        (c.attachments as Attachment[]).map((a) => ({
          id: String(a.id || nid()),
          kind: a.kind,
          url: String(a.url || ""),
          name: String(a.name || ""),
        })),
      );
    }
    if (details.delivery && typeof details.delivery === "object") {
      setDelivery((d) => ({ ...d, ...(details.delivery as typeof delivery) }));
    }
    if (details.eligibility && typeof details.eligibility === "object") {
      setEligibility((e) => ({ ...e, ...(details.eligibility as typeof eligibility) }));
    }
    if (details.curriculum && typeof details.curriculum === "object") {
      const cur = details.curriculum as Record<string, unknown>;
      const mods = cur.modules;
      if (Array.isArray(mods) && mods.length) {
        setModules(
          mods.map((m) => {
            const row = m as Record<string, unknown>;
            return {
              id: String(row.id || nid()),
              name: String(row.name || ""),
              description: String(row.description || ""),
              duration: String(row.duration || ""),
              topics: Array.isArray(row.topics) ? (row.topics as string[]) : [],
            };
          }),
        );
      }
      setCurriculum((prev) => ({ ...prev, ...cur, modules: undefined }));
    }
    if (details.fees && typeof details.fees === "object") {
      setFees((f) => ({ ...f, ...(details.fees as typeof fees) }));
    } else if (c.fee_cents != null) {
      setFees((f) => ({ ...f, course_fee_rupees: String(Number(c.fee_cents) / 100) }));
    }
    if (details.batches_meta && Array.isArray(details.batches_meta)) {
      setBatches(details.batches_meta as BatchRow[]);
    }
    if (details.trainers && typeof details.trainers === "object") {
      setTrainers((t) => ({ ...t, ...(details.trainers as typeof trainers) }));
    } else if (c.trainer_id) {
      setTrainers((t) => ({ ...t, primary_trainer_id: String(c.trainer_id) }));
    }
    if (details.certification && typeof details.certification === "object") {
      setCertification((x) => ({ ...x, ...(details.certification as typeof certification) }));
    }
    if (details.career && typeof details.career === "object") {
      setCareer((x) => ({ ...x, ...(details.career as typeof career) }));
    }
    if (details.applyxai && typeof details.applyxai === "object") {
      setApplyxai((x) => ({ ...x, ...(details.applyxai as typeof applyxai) }));
    }
    if (details.admin && typeof details.admin === "object") {
      setAdmin((x) => ({ ...x, ...(details.admin as typeof admin) }));
    } else if (c.visibility) {
      setAdmin((x) => ({ ...x, visibility: String(c.visibility) }));
    }
  }, [editId, courseQ.data]);

  const upload = useMutation({
    mutationFn: async ({ file, kind }: { file: File; kind: "image" | "video" | "pdf" }) => {
      const res = await institute.campus.uploadCourseMedia(file, kind);
      return { ...res, kind, name: file.name };
    },
    onSuccess: (res) => {
      setAttachments((prev) => [
        ...prev,
        { id: nid(), kind: res.kind as Attachment["kind"], url: res.url, name: res.name || "" },
      ]);
      toast.success("Attachment added.");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const feeTotal = useMemo(() => {
    const nums = [
      fees.course_fee_rupees,
      fees.registration_fee_rupees,
      fees.examination_fee_rupees,
      fees.certification_fee_rupees,
      ...fees.other_charges.map((c) => c.amount_rupees),
    ].map((v) => Number(v) || 0);
    const sub = nums.reduce((a, b) => a + b, 0);
    const gst = fees.gst_applicable ? sub * ((Number(fees.gst_percent) || 0) / 100) : 0;
    return Math.round((sub + gst) * 100) / 100;
  }, [fees]);

  const subcats = CATEGORIES[category] || [];

  const save = useMutation({
    mutationFn: () => {
      if (!title.trim()) throw new Error("Course name is required.");
      if (!summary.trim()) throw new Error("Short description is required.");
      if (!category) throw new Error("Course category is required.");
      if (!courseType) throw new Error("Course type is required.");
      if (!level) throw new Error("Course level is required.");
      if (!delivery.duration_value) throw new Error("Course duration is required.");
      if (!delivery.languages.length) throw new Error("Training language is required.");
      if (!eligibility.min_qualification.length) throw new Error("Minimum qualification is required.");
      if (!eligibility.target_audience.length) throw new Error("Target audience is required.");
      if (!modules.some((m) => m.name.trim() && m.topics.length)) throw new Error("Add at least one module with topics.");
      if (!(Number(fees.course_fee_rupees) >= 0)) throw new Error("Course fee is required.");
      if (!career.target_job_roles.length) throw new Error("Target job roles are required.");
      if (!career.target_industries.length) throw new Error("Target industries are required.");
      if (!career.job_search_keywords.length) throw new Error("Job search keywords are required.");
      if (!career.relevant_job_categories.length) throw new Error("Relevant job categories are required.");

      const details = {
        delivery,
        eligibility,
        curriculum: { ...curriculum, modules },
        fees: { ...fees, total_payable_rupees: feeTotal },
        trainers,
        certification,
        career,
        applyxai,
        admin,
        batches_meta: batches,
      };

      return institute.campus.saveCourse(
        {
          title: title.trim(),
          course_code: courseCode.trim() || genCourseCode(title),
          category,
          subcategory,
          course_type: courseType,
          level,
          summary: summary.trim(),
          description,
          status,
          visibility: admin.visibility,
          trainer_id: trainers.primary_trainer_id || undefined,
          location_id: delivery.location_id || undefined,
          duration_label: `${delivery.duration_value} ${delivery.duration_unit}`,
          fee_cents: Math.round((Number(fees.course_fee_rupees) || 0) * 100),
          currency: fees.currency || "INR",
          attachments,
          details,
          batches: batches
            .filter((b) => b.name.trim())
            .map((b) => ({
              name: b.name,
              status: b.status || "upcoming",
              start_date: b.start_date || undefined,
              end_date: b.end_date || undefined,
              location_id: b.location_id || undefined,
            })),
        },
        editId,
      );
    },
    onSuccess: () => {
      toast.success(editId ? "Course updated." : "Course created.");
      nav("/institute/courses");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const trainerOptions = (trainersQ.data?.items || []).map((t) => ({
    value: String(t.id),
    label: String(t.name || t.id),
  }));
  const locationOptions = (locationsQ.data?.items || []).map((l) => ({
    value: String(l.id),
    label: `${String(l.name)}${l.city ? ` · ${String(l.city)}` : ""}`,
  }));

  if (editId && courseQ.isLoading) return <Spinner />;
  if (editId && courseQ.error) return <Alert kind="error">{errorMessage(courseQ.error)}</Alert>;

  return (
    <>
      <PageHeader
        title={editId ? "Edit course" : "Add course"}
        description="Complete course catalogue for campus delivery, fees, batches, and ApplyXAI job matching."
        actions={<ButtonLink to="/institute/courses" variant="secondary">Cancel</ButtonLink>}
      />
      <Card>
        <AdminTabNav tabs={TABS} value={tab} onChange={setTab} ariaLabel="Course sections" className="mb-6" />

        {tab === "basic" && (
          <FieldGrid>
            <TextInput label="Course Name *" value={title} onChange={(v) => { setTitle(v); if (!courseCode || courseCode.startsWith("CRS-COURSE")) setCourseCode(genCourseCode(v)); }} />
            <TextInput label="Course Code *" value={courseCode} onChange={setCourseCode} hint="Auto-generated; you can edit" />
            <Select label="Course Category *" value={category} onChange={(v) => { setCategory(v); setSubcategory(""); }} options={Object.keys(CATEGORIES).map((c) => ({ value: c, label: c }))} />
            <Select label="Course Subcategory" value={subcategory} onChange={setSubcategory} options={[{ value: "", label: "—" }, ...subcats.map((s) => ({ value: s, label: s }))]} />
            <Select label="Course Type *" value={courseType} onChange={setCourseType} options={COURSE_TYPES.map((c) => ({ value: c, label: c }))} />
            <Select label="Course Level *" value={level} onChange={setLevel} options={LEVELS.map((c) => ({ value: c, label: c }))} />
            <div className="md:col-span-2">
              <TextArea label="Short Description *" value={summary} onChange={setSummary} />
            </div>
            <div className="md:col-span-2">
              <RichHtmlEditor label="Detailed Description" value={description} onChange={setDescription} />
            </div>
            <Select label="Course Status *" value={status} onChange={setStatus} options={STATUSES.map((s) => ({ value: s, label: s }))} />
            <div className="md:col-span-2 rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
              <p className="mb-2 text-sm font-medium text-slate-800">Thumbnail, brochure & media</p>
              <p className="mb-3 text-xs text-slate-500">Add multiple images (first = thumbnail/cover), videos, and PDF brochures.</p>
              <div className="mb-3 flex flex-wrap gap-2">
                <input ref={imageRef} type="file" accept="image/*" multiple className="hidden" onChange={(e) => { Array.from(e.target.files || []).forEach((f) => upload.mutate({ file: f, kind: "image" })); e.target.value = ""; }} />
                <input ref={videoRef} type="file" accept="video/mp4,video/webm" multiple className="hidden" onChange={(e) => { Array.from(e.target.files || []).forEach((f) => upload.mutate({ file: f, kind: "video" })); e.target.value = ""; }} />
                <input ref={pdfRef} type="file" accept="application/pdf" multiple className="hidden" onChange={(e) => { Array.from(e.target.files || []).forEach((f) => upload.mutate({ file: f, kind: "pdf" })); e.target.value = ""; }} />
                <Button type="button" size="sm" variant="secondary" loading={upload.isPending} onClick={() => imageRef.current?.click()}>Add images</Button>
                <Button type="button" size="sm" variant="secondary" loading={upload.isPending} onClick={() => videoRef.current?.click()}>Add videos</Button>
                <Button type="button" size="sm" variant="secondary" loading={upload.isPending} onClick={() => pdfRef.current?.click()}>Add PDFs</Button>
              </div>
              <div className="mb-3 grid gap-2 md:grid-cols-[8rem_1fr_1fr_auto]">
                <select className="rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm" value={urlKind} onChange={(e) => setUrlKind(e.target.value as Attachment["kind"])}>
                  <option value="image">Image URL</option>
                  <option value="video">Video URL</option>
                  <option value="pdf">PDF URL</option>
                </select>
                <TextInput label="URL" value={urlValue} onChange={setUrlValue} />
                <TextInput label="Label" value={urlName} onChange={setUrlName} />
                <div className="flex items-end">
                  <Button type="button" size="sm" variant="secondary" onClick={() => {
                    if (!urlValue.trim()) return;
                    setAttachments((p) => [...p, { id: nid(), kind: urlKind, url: urlValue.trim(), name: urlName.trim() || urlKind }]);
                    setUrlValue(""); setUrlName("");
                  }}>Add URL</Button>
                </div>
              </div>
              <ul className="space-y-2 text-sm">
                {attachments.map((a, i) => (
                  <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-white px-3 py-2 ring-1 ring-slate-200/80">
                    <span>{a.name || a.kind} · {a.kind}{a.kind === "image" && i === attachments.findIndex((x) => x.kind === "image") ? " · Cover" : ""}</span>
                    <Button type="button" size="sm" variant="secondary" onClick={() => setAttachments((p) => p.filter((x) => x.id !== a.id))}>Remove</Button>
                  </li>
                ))}
                {!attachments.length ? <li className="text-slate-500">No media yet.</li> : null}
              </ul>
            </div>
          </FieldGrid>
        )}

        {tab === "delivery" && (
          <FieldGrid>
            <TextInput label="Course Duration *" value={delivery.duration_value} onChange={(v) => setDelivery((d) => ({ ...d, duration_value: v }))} />
            <Select label="Duration Unit *" value={delivery.duration_unit} onChange={(v) => setDelivery((d) => ({ ...d, duration_unit: v }))} options={DURATION_UNITS.map((u) => ({ value: u, label: u }))} />
            <TextInput label="Total Training Hours" value={delivery.total_hours} onChange={(v) => setDelivery((d) => ({ ...d, total_hours: v }))} />
            <TextInput label="Theory Hours" value={delivery.theory_hours} onChange={(v) => setDelivery((d) => ({ ...d, theory_hours: v }))} />
            <TextInput label="Practical Hours" value={delivery.practical_hours} onChange={(v) => setDelivery((d) => ({ ...d, practical_hours: v }))} />
            <Select label="Training Mode *" value={delivery.training_mode} onChange={(v) => setDelivery((d) => ({ ...d, training_mode: v }))} options={MODES.map((m) => ({ value: m, label: m }))} />
            <Select label="Schedule Type" value={delivery.schedule_type} onChange={(v) => setDelivery((d) => ({ ...d, schedule_type: v }))} options={SCHEDULES.map((m) => ({ value: m, label: m }))} />
            <div className="md:col-span-2">
              <MultiCheck label="Training Language *" options={LANGUAGES} value={delivery.languages} onChange={(languages) => setDelivery((d) => ({ ...d, languages }))} />
            </div>
            <Select label="Training Location" value={delivery.location_id} onChange={(v) => setDelivery((d) => ({ ...d, location_id: v }))} options={[{ value: "", label: "—" }, ...locationOptions]} />
            <TextInput label="Location address (if needed)" value={delivery.location_address} onChange={(v) => setDelivery((d) => ({ ...d, location_address: v }))} />
            <TextInput label="Learning Platform URL" value={delivery.learning_platform_url} onChange={(v) => setDelivery((d) => ({ ...d, learning_platform_url: v }))} />
            <Toggle label="Recorded Sessions Available" checked={delivery.recorded_sessions} onChange={(v) => setDelivery((d) => ({ ...d, recorded_sessions: v }))} />
            <Toggle label="Study Materials Provided" checked={delivery.study_materials} onChange={(v) => setDelivery((d) => ({ ...d, study_materials: v }))} />
          </FieldGrid>
        )}

        {tab === "eligibility" && (
          <FieldGrid>
            <div className="md:col-span-2"><MultiCheck label="Minimum Qualification *" options={QUALIFICATIONS} value={eligibility.min_qualification} onChange={(min_qualification) => setEligibility((e) => ({ ...e, min_qualification }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Eligible Education Streams" options={STREAMS} value={eligibility.streams} onChange={(streams) => setEligibility((e) => ({ ...e, streams }))} /></div>
            <TagInput label="Eligible Graduation Years" value={eligibility.graduation_years} onChange={(graduation_years) => setEligibility((e) => ({ ...e, graduation_years }))} hint="e.g. 2024, 2025" />
            <TextInput label="Minimum Academic %" value={eligibility.min_percentage} onChange={(v) => setEligibility((e) => ({ ...e, min_percentage: v }))} />
            <TextInput label="Minimum Experience (years)" value={eligibility.min_experience} onChange={(v) => setEligibility((e) => ({ ...e, min_experience: v }))} />
            <TextInput label="Maximum Experience (years)" value={eligibility.max_experience} onChange={(v) => setEligibility((e) => ({ ...e, max_experience: v }))} />
            <div className="md:col-span-2"><MultiCheck label="Target Audience *" options={AUDIENCES} value={eligibility.target_audience} onChange={(target_audience) => setEligibility((e) => ({ ...e, target_audience }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Prerequisite Skills" options={TECH_SKILLS} value={eligibility.prerequisite_skills} onChange={(prerequisite_skills) => setEligibility((e) => ({ ...e, prerequisite_skills }))} /></div>
            <Toggle label="Entrance Test Required" checked={eligibility.entrance_test} onChange={(v) => setEligibility((e) => ({ ...e, entrance_test: v }))} />
            <div className="md:col-span-2"><TextArea label="Admission Requirements" value={eligibility.admission_requirements} onChange={(v) => setEligibility((e) => ({ ...e, admission_requirements: v }))} /></div>
          </FieldGrid>
        )}

        {tab === "curriculum" && (
          <div className="space-y-6">
            {modules.map((mod, idx) => (
              <div key={mod.id} className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                <div className="mb-3 flex items-center justify-between">
                  <p className="text-sm font-semibold text-slate-900">Module {idx + 1}</p>
                  <Button type="button" size="sm" variant="secondary" onClick={() => setModules((m) => m.filter((x) => x.id !== mod.id))} disabled={modules.length <= 1}>Remove</Button>
                </div>
                <FieldGrid>
                  <TextInput label="Module Name *" value={mod.name} onChange={(v) => setModules((all) => all.map((x) => x.id === mod.id ? { ...x, name: v } : x))} />
                  <TextInput label="Module Duration" value={mod.duration} onChange={(v) => setModules((all) => all.map((x) => x.id === mod.id ? { ...x, duration: v } : x))} />
                  <div className="md:col-span-2"><TextArea label="Module Description" value={mod.description} onChange={(v) => setModules((all) => all.map((x) => x.id === mod.id ? { ...x, description: v } : x))} /></div>
                  <div className="md:col-span-2"><TagInput label="Topics Covered *" value={mod.topics} onChange={(topics) => setModules((all) => all.map((x) => x.id === mod.id ? { ...x, topics } : x))} /></div>
                </FieldGrid>
              </div>
            ))}
            <Button type="button" variant="secondary" onClick={() => setModules((m) => [...m, { id: nid(), name: `Module ${m.length + 1}`, description: "", duration: "", topics: [] }])}>Add module</Button>
            <FieldGrid>
              <div className="md:col-span-2"><MultiCheck label="Technical Skills" options={TECH_SKILLS} value={curriculum.technical_skills} onChange={(technical_skills) => setCurriculum((c) => ({ ...c, technical_skills }))} /></div>
              <div className="md:col-span-2"><MultiCheck label="Soft Skills" options={["Communication", "Teamwork", "Problem solving", "Time management"]} value={curriculum.soft_skills} onChange={(soft_skills) => setCurriculum((c) => ({ ...c, soft_skills }))} /></div>
              <div className="md:col-span-2"><MultiCheck label="Tools and Technologies" options={TOOLS} value={curriculum.tools} onChange={(tools) => setCurriculum((c) => ({ ...c, tools }))} /></div>
              <div className="md:col-span-2"><MultiCheck label="Programming Languages" options={LANGS_PROG} value={curriculum.programming_languages} onChange={(programming_languages) => setCurriculum((c) => ({ ...c, programming_languages }))} /></div>
              <div className="md:col-span-2"><MultiCheck label="Frameworks" options={FRAMEWORKS} value={curriculum.frameworks} onChange={(frameworks) => setCurriculum((c) => ({ ...c, frameworks }))} /></div>
              <Toggle label="Practical Assignments" checked={curriculum.practical_assignments} onChange={(v) => setCurriculum((c) => ({ ...c, practical_assignments: v }))} />
              <Toggle label="Live Projects" checked={curriculum.live_projects} onChange={(v) => setCurriculum((c) => ({ ...c, live_projects: v }))} />
              <Toggle label="Capstone Project" checked={curriculum.capstone_project} onChange={(v) => setCurriculum((c) => ({ ...c, capstone_project: v }))} />
              <div className="md:col-span-2"><MultiCheck label="Assessment Method" options={ASSESSMENTS} value={curriculum.assessment_methods} onChange={(assessment_methods) => setCurriculum((c) => ({ ...c, assessment_methods }))} /></div>
              <div className="md:col-span-2"><TagInput label="Learning Outcomes *" value={curriculum.learning_outcomes} onChange={(learning_outcomes) => setCurriculum((c) => ({ ...c, learning_outcomes }))} /></div>
              <TextInput label="Detailed Syllabus PDF URL" value={curriculum.syllabus_pdf_url} onChange={(v) => setCurriculum((c) => ({ ...c, syllabus_pdf_url: v }))} hint="Or upload a PDF in Basic → media" />
            </FieldGrid>
          </div>
        )}

        {tab === "fees" && (
          <FieldGrid>
            <div className="md:col-span-2">
              <Alert kind="info">Institute course fees are separate from ApplyXAI pay-per-student platform charges.</Alert>
            </div>
            <TextInput label="Course Fee (₹) *" value={fees.course_fee_rupees} onChange={(v) => setFees((f) => ({ ...f, course_fee_rupees: v }))} />
            <TextInput label="Registration Fee (₹)" value={fees.registration_fee_rupees} onChange={(v) => setFees((f) => ({ ...f, registration_fee_rupees: v }))} />
            <TextInput label="Examination Fee (₹)" value={fees.examination_fee_rupees} onChange={(v) => setFees((f) => ({ ...f, examination_fee_rupees: v }))} />
            <TextInput label="Certification Fee (₹)" value={fees.certification_fee_rupees} onChange={(v) => setFees((f) => ({ ...f, certification_fee_rupees: v }))} />
            <Select label="Currency *" value={fees.currency} onChange={(v) => setFees((f) => ({ ...f, currency: v }))} options={[{ value: "INR", label: "INR" }, { value: "USD", label: "USD" }]} />
            <Toggle label="GST Applicable *" checked={fees.gst_applicable} onChange={(v) => setFees((f) => ({ ...f, gst_applicable: v }))} />
            {fees.gst_applicable ? (
              <Select label="GST %" value={fees.gst_percent} onChange={(v) => setFees((f) => ({ ...f, gst_percent: v }))} options={["0", "5", "12", "18", "28"].map((p) => ({ value: p, label: `${p}%` }))} />
            ) : null}
            <div className="rounded-lg bg-slate-50 p-3 text-sm ring-1 ring-slate-200 md:col-span-2">
              <span className="font-medium text-slate-900">Total payable: ₹{feeTotal.toLocaleString("en-IN")}</span>
              <span className="text-slate-500"> (auto-calculated)</span>
            </div>
            <div className="md:col-span-2 space-y-2">
              <p className="text-sm font-medium text-slate-800">Other charges</p>
              {fees.other_charges.map((c) => (
                <div key={c.id} className="grid gap-2 md:grid-cols-[1fr_8rem_auto]">
                  <TextInput label="Label" value={c.label} onChange={(v) => setFees((f) => ({ ...f, other_charges: f.other_charges.map((x) => x.id === c.id ? { ...x, label: v } : x) }))} />
                  <TextInput label="₹" value={c.amount_rupees} onChange={(v) => setFees((f) => ({ ...f, other_charges: f.other_charges.map((x) => x.id === c.id ? { ...x, amount_rupees: v } : x) }))} />
                  <div className="flex items-end"><Button type="button" size="sm" variant="secondary" onClick={() => setFees((f) => ({ ...f, other_charges: f.other_charges.filter((x) => x.id !== c.id) }))}>Remove</Button></div>
                </div>
              ))}
              <Button type="button" size="sm" variant="secondary" onClick={() => setFees((f) => ({ ...f, other_charges: [...f.other_charges, { id: nid(), label: "", amount_rupees: "0" }] }))}>Add charge</Button>
            </div>
            <Toggle label="Installment Available" checked={fees.installment_available} onChange={(v) => setFees((f) => ({ ...f, installment_available: v }))} />
            {fees.installment_available ? (
              <TextInput label="Number of Installments" value={fees.installment_count} onChange={(v) => setFees((f) => ({ ...f, installment_count: v }))} />
            ) : null}
            <div className="md:col-span-2"><TextArea label="Refund Policy" value={fees.refund_policy} onChange={(v) => setFees((f) => ({ ...f, refund_policy: v }))} /></div>
            <div className="md:col-span-2"><TextArea label="Payment Terms" value={fees.payment_terms} onChange={(v) => setFees((f) => ({ ...f, payment_terms: v }))} /></div>
          </FieldGrid>
        )}

        {tab === "batches" && (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">A course can have multiple batches. Enrolled / available seats calculate after enrollments.</p>
            {batches.map((b, idx) => (
              <div key={b.id} className="rounded-xl bg-slate-50 p-4 ring-1 ring-slate-200/80">
                <div className="mb-3 flex justify-between">
                  <p className="text-sm font-semibold">Batch {idx + 1}</p>
                  <Button type="button" size="sm" variant="secondary" onClick={() => setBatches((all) => all.filter((x) => x.id !== b.id))}>Remove</Button>
                </div>
                <FieldGrid>
                  <TextInput label="Batch Name *" value={b.name} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, name: v, code: x.code || genBatchCode(v) } : x))} />
                  <TextInput label="Batch Code *" value={b.code} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, code: v } : x))} />
                  <TextInput label="Batch Start Date *" type="date" value={b.start_date} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, start_date: v } : x))} />
                  <TextInput label="Batch End Date *" type="date" value={b.end_date} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, end_date: v } : x))} />
                  <TextInput label="Admission Start" type="date" value={b.admission_start} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, admission_start: v } : x))} />
                  <TextInput label="Admission Closing" type="date" value={b.admission_end} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, admission_end: v } : x))} />
                  <TextInput label="Maximum Students *" value={b.max_students} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, max_students: v } : x))} />
                  <Select label="Batch Status *" value={b.status} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, status: v } : x))} options={["upcoming", "ongoing", "completed", "cancelled"].map((s) => ({ value: s, label: s }))} />
                  <div className="md:col-span-2"><MultiCheck label="Class Days *" options={CLASS_DAYS} value={b.class_days} onChange={(class_days) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, class_days } : x))} /></div>
                  <TextInput label="Class Start Time *" type="time" value={b.start_time} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, start_time: v } : x))} />
                  <TextInput label="Class End Time *" type="time" value={b.end_time} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, end_time: v } : x))} />
                  <Select label="Assigned Trainer" value={b.trainer_id} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, trainer_id: v } : x))} options={[{ value: "", label: "—" }, ...trainerOptions]} />
                  <TextInput label="Assigned Coordinator" value={b.coordinator} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, coordinator: v } : x))} />
                  <Select label="Classroom / Branch" value={b.location_id} onChange={(v) => setBatches((all) => all.map((x) => x.id === b.id ? { ...x, location_id: v } : x))} options={[{ value: "", label: "—" }, ...locationOptions]} />
                  <p className="text-xs text-slate-500 md:col-span-2">Enrolled students / available seats: auto after enrollments (0 / {b.max_students || "—"} now).</p>
                </FieldGrid>
              </div>
            ))}
            <Button type="button" variant="secondary" onClick={() => setBatches((b) => [...b, {
              id: nid(), name: "", code: genBatchCode("BATCH"), start_date: "", end_date: "", admission_start: "", admission_end: "",
              max_students: "30", class_days: ["Mon", "Wed", "Fri"], start_time: "10:00", end_time: "13:00",
              trainer_id: "", coordinator: "", location_id: "", status: "upcoming",
            }])}>Add batch</Button>
          </div>
        )}

        {tab === "trainers" && (
          <FieldGrid>
            <Select label="Primary Trainer" value={trainers.primary_trainer_id} onChange={(v) => setTrainers((t) => ({ ...t, primary_trainer_id: v }))} options={[{ value: "", label: "—" }, ...trainerOptions]} />
            <div className="md:col-span-2">
              <MultiCheck
                label="Additional Trainers"
                options={trainerOptions.map((t) => t.label)}
                value={trainerOptions.filter((t) => trainers.additional_trainer_ids.includes(t.value)).map((t) => t.label)}
                onChange={(labels) => {
                  const ids = trainerOptions.filter((t) => labels.includes(t.label)).map((t) => t.value);
                  setTrainers((t) => ({ ...t, additional_trainer_ids: ids }));
                }}
              />
            </div>
            <Alert kind="info">Qualification, experience, specialization, and profile come from the linked trainer record under Trainers.</Alert>
          </FieldGrid>
        )}

        {tab === "certification" && (
          <FieldGrid>
            <Toggle label="Certificate Provided" checked={certification.certificate_provided} onChange={(v) => setCertification((c) => ({ ...c, certificate_provided: v }))} />
            <TextInput label="Certificate Name" value={certification.certificate_name} onChange={(v) => setCertification((c) => ({ ...c, certificate_name: v }))} />
            <Select label="Certification Type" value={certification.certification_type} onChange={(v) => setCertification((c) => ({ ...c, certification_type: v }))} options={CERT_TYPES.map((c) => ({ value: c, label: c }))} />
            <TextInput label="Issuing Authority" value={certification.issuing_authority} onChange={(v) => setCertification((c) => ({ ...c, issuing_authority: v }))} />
            <TextInput label="Accreditation Body" value={certification.accreditation_body} onChange={(v) => setCertification((c) => ({ ...c, accreditation_body: v }))} />
            <Select label="Industry Recognized" value={certification.industry_recognized} onChange={(v) => setCertification((c) => ({ ...c, industry_recognized: v }))} options={["Yes", "No", "Unverified"].map((c) => ({ value: c, label: c }))} />
            <Toggle label="External Certification Exam" checked={certification.external_exam} onChange={(v) => setCertification((c) => ({ ...c, external_exam: v }))} />
            <TextInput label="Certification Exam Name" value={certification.exam_name} onChange={(v) => setCertification((c) => ({ ...c, exam_name: v }))} />
            <TextInput label="Certification Exam URL" value={certification.exam_url} onChange={(v) => setCertification((c) => ({ ...c, exam_url: v }))} />
            <TextInput label="Certificate Validity" value={certification.validity} onChange={(v) => setCertification((c) => ({ ...c, validity: v }))} hint="e.g. Lifetime, 2 years" />
            <TextInput label="Min Attendance %" value={certification.min_attendance_percent} onChange={(v) => setCertification((c) => ({ ...c, min_attendance_percent: v }))} />
            <TextInput label="Min Passing Score %" value={certification.min_passing_score} onChange={(v) => setCertification((c) => ({ ...c, min_passing_score: v }))} />
            <TextInput label="Sample Certificate URL" value={certification.sample_certificate_url} onChange={(v) => setCertification((c) => ({ ...c, sample_certificate_url: v }))} />
          </FieldGrid>
        )}

        {tab === "career" && (
          <FieldGrid>
            <Toggle label="Placement Assistance *" checked={career.placement_assistance} onChange={(v) => setCareer((c) => ({ ...c, placement_assistance: v }))} />
            <Select label="Target Experience Level *" value={career.target_experience_level} onChange={(v) => setCareer((c) => ({ ...c, target_experience_level: v }))} options={EXP_LEVELS.map((e) => ({ value: e, label: e }))} />
            <div className="md:col-span-2"><MultiCheck label="Target Job Roles *" options={JOB_ROLES} value={career.target_job_roles} onChange={(target_job_roles) => setCareer((c) => ({ ...c, target_job_roles }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Target Industries *" options={INDUSTRIES} value={career.target_industries} onChange={(target_industries) => setCareer((c) => ({ ...c, target_industries }))} /></div>
            <TagInput label="Target Job Locations" value={career.target_job_locations} onChange={(target_job_locations) => setCareer((c) => ({ ...c, target_job_locations }))} />
            <div className="md:col-span-2"><MultiCheck label="Employment Type" options={EMPLOYMENT} value={career.employment_types} onChange={(employment_types) => setCareer((c) => ({ ...c, employment_types }))} /></div>
            <TextInput label="Expected Min Salary (₹)" value={career.expected_min_salary} onChange={(v) => setCareer((c) => ({ ...c, expected_min_salary: v }))} />
            <TextInput label="Expected Max Salary (₹)" value={career.expected_max_salary} onChange={(v) => setCareer((c) => ({ ...c, expected_max_salary: v }))} />
            <Toggle label="Internship Assistance" checked={career.internship_assistance} onChange={(v) => setCareer((c) => ({ ...c, internship_assistance: v }))} />
            <Toggle label="Resume Preparation" checked={career.resume_preparation} onChange={(v) => setCareer((c) => ({ ...c, resume_preparation: v }))} />
            <Toggle label="Interview Preparation" checked={career.interview_preparation} onChange={(v) => setCareer((c) => ({ ...c, interview_preparation: v }))} />
            <Toggle label="Mock Interviews" checked={career.mock_interviews} onChange={(v) => setCareer((c) => ({ ...c, mock_interviews: v }))} />
            <Toggle label="Career Counselling" checked={career.career_counselling} onChange={(v) => setCareer((c) => ({ ...c, career_counselling: v }))} />
            <TextInput label="Relevant Companies" value={career.relevant_companies} onChange={(v) => setCareer((c) => ({ ...c, relevant_companies: v }))} hint="Comma-separated for now" />
            <div className="md:col-span-2"><TagInput label="Job Search Keywords *" value={career.job_search_keywords} onChange={(job_search_keywords) => setCareer((c) => ({ ...c, job_search_keywords }))} /></div>
            <div className="md:col-span-2"><TagInput label="Relevant Job Categories *" value={career.relevant_job_categories} onChange={(relevant_job_categories) => setCareer((c) => ({ ...c, relevant_job_categories }))} /></div>
            <div className="md:col-span-2"><TextArea label="Placement Eligibility Criteria" value={career.placement_eligibility} onChange={(v) => setCareer((c) => ({ ...c, placement_eligibility: v }))} /></div>
          </FieldGrid>
        )}

        {tab === "applyxai" && (
          <FieldGrid>
            <Alert kind="warning">{applyxai.note}</Alert>
            <Toggle label="Job Matching Enabled" checked={applyxai.job_matching_enabled} onChange={(v) => setApplyxai((a) => ({ ...a, job_matching_enabled: v }))} />
            <Select label="AI Skill Mapping" value={applyxai.ai_skill_mapping} onChange={(v) => setApplyxai((a) => ({ ...a, ai_skill_mapping: v }))} options={[{ value: "Automatic", label: "Automatic" }, { value: "Manual", label: "Manual" }]} />
            <div className="md:col-span-2"><MultiCheck label="Primary Job Roles" options={JOB_ROLES} value={applyxai.primary_job_roles} onChange={(primary_job_roles) => setApplyxai((a) => ({ ...a, primary_job_roles }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Alternative Job Roles" options={JOB_ROLES} value={applyxai.alternative_job_roles} onChange={(alternative_job_roles) => setApplyxai((a) => ({ ...a, alternative_job_roles }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Mandatory Job Skills" options={TECH_SKILLS} value={applyxai.mandatory_skills} onChange={(mandatory_skills) => setApplyxai((a) => ({ ...a, mandatory_skills }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Preferred Job Skills" options={TECH_SKILLS} value={applyxai.preferred_skills} onChange={(preferred_skills) => setApplyxai((a) => ({ ...a, preferred_skills }))} /></div>
            <div className="md:col-span-2"><TagInput label="Job Discovery Keywords" value={applyxai.discovery_keywords} onChange={(discovery_keywords) => setApplyxai((a) => ({ ...a, discovery_keywords }))} /></div>
            <div className="md:col-span-2"><TagInput label="Excluded Job Keywords" value={applyxai.excluded_keywords} onChange={(excluded_keywords) => setApplyxai((a) => ({ ...a, excluded_keywords }))} /></div>
            <div className="md:col-span-2"><TextArea label="Career Roadmap" value={applyxai.career_roadmap} onChange={(v) => setApplyxai((a) => ({ ...a, career_roadmap: v }))} /></div>
            <div className="md:col-span-2"><TextArea label="Placement Readiness Criteria" value={applyxai.placement_readiness} onChange={(v) => setApplyxai((a) => ({ ...a, placement_readiness: v }))} /></div>
          </FieldGrid>
        )}

        {tab === "stats" && (
          <div className="space-y-3">
            <Alert kind="info">Performance stats are calculated from enrollments, certificates, and placements after the course is live. Nothing to enter here.</Alert>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {[
                "Total Batches", "Active Batches", "Total Enrolled", "Active Students", "Completed", "Dropouts",
                "Certified", "Placement-Eligible", "Jobs Matched", "Applications", "Interviews", "Offers",
                "Students Placed", "Placement %", "Avg Placement Salary", "Highest Salary", "Completion Rate",
              ].map((label) => (
                <div key={label} className="rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200/80">
                  <p className="text-xs text-slate-500">{label}</p>
                  <p className="mt-1 text-lg font-semibold text-slate-900">—</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === "admin" && (
          <FieldGrid>
            <Select label="Course Visibility" value={admin.visibility} onChange={(v) => setAdmin((a) => ({ ...a, visibility: v }))} options={[{ value: "public", label: "Public" }, { value: "private", label: "Private" }]} />
            <TextInput label="Display Order" value={admin.display_order} onChange={(v) => setAdmin((a) => ({ ...a, display_order: v }))} />
            <div className="md:col-span-2"><TextArea label="Internal Notes" value={admin.internal_notes} onChange={(v) => setAdmin((a) => ({ ...a, internal_notes: v }))} /></div>
            <Alert kind="info">Course ID, Institute ID, Created/Updated by & dates, published/archived dates, and audit history are set automatically on save.</Alert>
          </FieldGrid>
        )}

        <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
          <div className="flex gap-2">
            <Button
              type="button"
              variant="secondary"
              disabled={TABS.findIndex((t) => t.id === tab) === 0}
              onClick={() => {
                const i = TABS.findIndex((t) => t.id === tab);
                if (i > 0) setTab(TABS[i - 1].id);
              }}
            >
              Previous
            </Button>
            <Button
              type="button"
              variant="secondary"
              disabled={TABS.findIndex((t) => t.id === tab) === TABS.length - 1}
              onClick={() => {
                const i = TABS.findIndex((t) => t.id === tab);
                if (i < TABS.length - 1) setTab(TABS[i + 1].id);
              }}
            >
              Next
            </Button>
          </div>
          <div className="flex gap-2">
            <ButtonLink to="/institute/courses" variant="secondary">Cancel</ButtonLink>
            <Button onClick={() => save.mutate()} loading={save.isPending} disabled={save.isPending}>
              Save course
            </Button>
          </div>
        </div>
      </Card>
    </>
  );
}
