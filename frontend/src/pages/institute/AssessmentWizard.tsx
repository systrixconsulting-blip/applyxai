import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { Select, TextArea, TextInput, Toggle } from "../../components/form";
import { useToast } from "../../components/Toast";
import { AdminTabNav, Alert, Button, ButtonLink, Card, PageHeader, Spinner } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";

type TabId =
  | "basic"
  | "assignment"
  | "schedule"
  | "configuration"
  | "questions"
  | "coding"
  | "grading"
  | "skills"
  | "security"
  | "ai"
  | "results"
  | "placement"
  | "notifications"
  | "admin";

const TABS: { id: TabId; label: string }[] = [
  { id: "basic", label: "Basic" },
  { id: "assignment", label: "Assignment" },
  { id: "schedule", label: "Schedule" },
  { id: "configuration", label: "Config" },
  { id: "questions", label: "Questions" },
  { id: "coding", label: "Coding" },
  { id: "grading", label: "Grading" },
  { id: "skills", label: "Skills" },
  { id: "security", label: "Security" },
  { id: "ai", label: "AI" },
  { id: "results", label: "Results" },
  { id: "placement", label: "Placement" },
  { id: "notifications", label: "Notify" },
  { id: "admin", label: "Admin" },
];

function nid() {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `id-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

function genCode(title: string) {
  const base = (title || "TEST").replace(/[^a-zA-Z0-9]+/g, "").toUpperCase().slice(0, 8) || "TEST";
  return `ASM-${base}-${Math.random().toString(36).slice(2, 6).toUpperCase()}`;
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
      <TextInput label={label} value={draft} onChange={setDraft} hint={hint || "Type and click Add"} />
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

const ASSESSMENT_TYPES = ["MCQ", "Descriptive", "Coding", "Mixed", "Practical", "Viva", "Assignment", "Project"];
const CATEGORIES = ["Technical", "Aptitude", "Soft Skills", "Domain", "Placement", "Certification Prep", "Other"];
const DIFFICULTY = ["Beginner", "Intermediate", "Advanced", "Expert"];
const LANGUAGES = ["English", "Hindi", "Tamil", "Telugu", "Kannada", "Malayalam", "Marathi", "Bengali"];
const STATUSES = ["draft", "scheduled", "published", "archived"];
const ASSIGN_METHODS = ["Manual selection", "Entire batch", "Entire course", "Eligibility criteria"];
const TIMEZONES = ["Asia/Kolkata", "Asia/Dubai", "UTC", "America/New_York"];
const MODES = ["Online", "Offline", "Hybrid", "Take-home"];
const DELIVERY = ["Browser", "Mobile app", "Classroom", "External platform"];
const FORMATS = ["Timed test", "Open window", "Practice", "Certification exam"];
const Q_TYPES = ["mcq", "multi_select", "true_false", "short_answer", "essay", "coding", "file_upload"];
const PROG_LANGS = ["Python", "Java", "JavaScript", "C++", "C", "SQL", "Go", "TypeScript"];
const GRADE_SYSTEMS = ["Percentage", "Letter grade", "Pass/Fail", "GPA"];
const EVAL_METHODS = ["Automatic", "Manual", "Hybrid", "AI-assisted"];
const RESULT_METHODS = ["Immediate", "Scheduled", "Manual publish", "After evaluation"];
const NOTIFY_CHANNELS = ["In-app", "Email", "WhatsApp", "SMS"];
const SKILLS = ["Programming", "Data Structures", "SQL", "Cloud", "Communication", "Problem Solving", "Aptitude"];
const JOB_ROLES = ["Software Developer", "Data Analyst", "QA Engineer", "Cloud Engineer", "Business Analyst", "Support Engineer"];

type Choice = { id: string; text: string };
type QuestionRow = {
  id: string;
  title: string;
  description: string;
  question_type: string;
  category: string;
  section: string;
  skill: string;
  topic: string;
  module: string;
  difficulty: string;
  choices: Choice[];
  correct_choice_ids: string[];
  explanation: string;
  expected_answer: string;
  maximum_marks: string;
  negative_marks: string;
  partial_marks: boolean;
  rubric: string;
  image_url: string;
  attachments: string;
  estimated_time: string;
  mandatory: boolean;
  question_order: string;
  status: string;
  coding: {
    languages: string[];
    problem_statement: string;
    input_format: string;
    output_format: string;
    constraints: string;
    sample_input: string;
    sample_output: string;
    starter_code: string;
    reference_solution: string;
    public_tests: string;
    hidden_tests: string;
    test_weightage: string;
    time_limit_ms: string;
    memory_mb: string;
    max_submissions: string;
    environment: string;
    code_quality: boolean;
  };
};

function emptyQuestion(order: number): QuestionRow {
  return {
    id: nid(),
    title: "",
    description: "",
    question_type: "mcq",
    category: "",
    section: "",
    skill: "",
    topic: "",
    module: "",
    difficulty: "Intermediate",
    choices: [
      { id: "opt-1", text: "" },
      { id: "opt-2", text: "" },
      { id: "opt-3", text: "" },
      { id: "opt-4", text: "" },
    ],
    correct_choice_ids: [],
    explanation: "",
    expected_answer: "",
    maximum_marks: "1",
    negative_marks: "0",
    partial_marks: false,
    rubric: "",
    image_url: "",
    attachments: "",
    estimated_time: "",
    mandatory: true,
    question_order: String(order),
    status: "active",
    coding: {
      languages: ["Python"],
      problem_statement: "",
      input_format: "",
      output_format: "",
      constraints: "",
      sample_input: "",
      sample_output: "",
      starter_code: "",
      reference_solution: "",
      public_tests: "",
      hidden_tests: "",
      test_weightage: "",
      time_limit_ms: "2000",
      memory_mb: "256",
      max_submissions: "10",
      environment: "Standard sandbox",
      code_quality: false,
    },
  };
}

function localToIso(local: string) {
  if (!local) return undefined;
  const d = new Date(local);
  if (Number.isNaN(d.getTime())) return undefined;
  return d.toISOString();
}

export function AssessmentWizard({ editId }: { editId?: string } = {}) {
  const toast = useToast();
  const nav = useNavigate();
  const [tab, setTab] = useState<TabId>("basic");
  const hydratedRef = useRef(false);

  const assessmentQ = useQuery({
    queryKey: ["institute", "campus", "assessment", editId],
    queryFn: async () => {
      try {
        return await institute.campus.getAssessment(String(editId));
      } catch {
        const { items } = await institute.campus.assessments();
        const found = items.find((a) => String(a.id) === editId);
        if (!found) throw new Error("Assessment not found.");
        return found;
      }
    },
    enabled: Boolean(editId),
  });

  const coursesQ = useQuery({ queryKey: ["campus", "courses"], queryFn: () => institute.campus.courses() });
  const trainersQ = useQuery({ queryKey: ["campus", "trainers"], queryFn: () => institute.campus.trainers() });
  const locationsQ = useQuery({ queryKey: ["campus", "locations"], queryFn: () => institute.campus.locations() });
  const assessmentsQ = useQuery({ queryKey: ["campus", "assessments"], queryFn: () => institute.campus.assessments() });

  const [title, setTitle] = useState("");
  const [code, setCode] = useState(() => genCode("TEST"));
  const [assessmentType, setAssessmentType] = useState("MCQ");
  const [category, setCategory] = useState("Technical");
  const [description, setDescription] = useState("");
  const [objective, setObjective] = useState("");
  const [instructions, setInstructions] = useState("");
  const [difficulty, setDifficulty] = useState("Intermediate");
  const [language, setLanguage] = useState("English");
  const [tags, setTags] = useState<string[]>([]);
  const [status, setStatus] = useState("draft");

  const [locationId, setLocationId] = useState("");
  const [courseId, setCourseId] = useState("");
  const [moduleName, setModuleName] = useState("");
  const [batchId, setBatchId] = useState("");
  const [trainerId, setTrainerId] = useState("");
  const [evaluators, setEvaluators] = useState<string[]>([]);
  const [assignMethod, setAssignMethod] = useState("Manual selection");
  const [assignedStudents, setAssignedStudents] = useState<string[]>([]);
  const [eligibility, setEligibility] = useState("");
  const [prerequisiteId, setPrerequisiteId] = useState("");
  const [mandatory, setMandatory] = useState(false);

  const [startDate, setStartDate] = useState("");
  const [startTime, setStartTime] = useState("");
  const [endDate, setEndDate] = useState("");
  const [endTime, setEndTime] = useState("");
  const [duration, setDuration] = useState("60");
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [registrationRequired, setRegistrationRequired] = useState(false);
  const [registrationDeadline, setRegistrationDeadline] = useState("");
  const [lateAllowed, setLateAllowed] = useState(false);
  const [lateGrace, setLateGrace] = useState("");
  const [maxAttempts, setMaxAttempts] = useState("1");
  const [retakeAllowed, setRetakeAllowed] = useState(false);
  const [retakeWait, setRetakeWait] = useState("");
  const [autoSubmit, setAutoSubmit] = useState(true);
  const [reminder, setReminder] = useState(true);

  const [config, setConfig] = useState({
    mode: "Online",
    delivery: "Browser",
    format: "Timed test",
    location_text: "",
    external_url: "",
    meeting_url: "",
    open_book: false,
    calculator: false,
    reference_materials: false,
    navigation: "Free",
    allow_previous: true,
    allow_review: true,
    randomize_questions: true,
    randomize_options: false,
    autosave: true,
    resume: true,
    accessibility: "",
  });

  const [questions, setQuestions] = useState<QuestionRow[]>([emptyQuestion(1)]);
  const [codingDefaults, setCodingDefaults] = useState({
    languages: ["Python", "Java"],
    environment: "Standard sandbox",
    time_limit_ms: "2000",
    memory_mb: "256",
    max_submissions: "10",
    code_quality: false,
  });

  const [grading, setGrading] = useState({
    total_questions: "1",
    total_marks: "0",
    passing_marks: "",
    passing_percent: "50",
    negative_enabled: false,
    default_negative: "0",
    section_pass: false,
    partial_enabled: false,
    grade_system: "Percentage",
    grade_boundaries: "A:90,B:75,C:60,D:50,F:0",
    evaluation_method: "Automatic",
    best_attempt: true,
    rounding: "Nearest integer",
  });

  const [skills, setSkills] = useState({
    primary: "",
    secondary: [] as string[],
    technical: [] as string[],
    soft: [] as string[],
    weightage: "",
    proficiency: "Intermediate",
    min_score: "",
    job_roles: [] as string[],
    industries: [] as string[],
    outcomes: "",
    placement_contribution: "",
    skill_gap: true,
    recommended_modules: "",
    followup_assessment: "",
  });

  const [security, setSecurity] = useState({
    auth_required: true,
    access_code: "",
    concurrent_restriction: true,
    pool_randomization: false,
    tab_switch: true,
    tab_warnings: "3",
    fullscreen: false,
    copy_paste: true,
    plagiarism: false,
    webcam: false,
    screen_monitor: false,
    suspicious_log: true,
    manual_review: false,
    consent: true,
    retention_days: "365",
  });

  const [ai, setAi] = useState({
    question_gen: false,
    difficulty_select: false,
    curriculum_based: false,
    job_role_based: false,
    answer_eval: false,
    coding_feedback: false,
    skill_gap: false,
    performance_summary: true,
    personalized_feedback: false,
    learning_recs: false,
    career_readiness: false,
    followup_gen: false,
    trainer_approval: true,
    budget: "",
  });

  const [results, setResults] = useState({
    publication_method: "Manual publish",
    publication_date: "",
    show_score: true,
    show_percent: true,
    show_grade: false,
    show_pass_fail: true,
    show_correct: false,
    show_explanations: false,
    show_skill_scores: true,
    show_trainer_feedback: true,
    show_ai_feedback: false,
    show_improvements: true,
    show_ranking: false,
    allow_download: true,
    generate_report: true,
    generate_certificate: false,
    allow_reeval: false,
    notify_on_publish: true,
  });

  const [placement, setPlacement] = useState({
    include: false,
    weightage: "",
    min_score: "",
    job_roles: [] as string[],
    competencies: "",
    recommended_training: "",
    trainer_recommendation: false,
    analyst_review: false,
  });

  const [notifications, setNotifications] = useState({
    students: true,
    trainers: true,
    invitation: true,
    reminder: true,
    submission: true,
    evaluation: true,
    result: true,
    channels: ["In-app", "Email"] as string[],
  });

  const [admin, setAdmin] = useState({
    version: "1.0",
    visibility: "institute",
    internal_notes: "",
  });

  useEffect(() => {
    const a = assessmentQ.data;
    if (!editId || !a || hydratedRef.current) return;
    hydratedRef.current = true;
    const details = (a.details || {}) as Record<string, unknown>;
    if (a.title) setTitle(String(a.title));
    if (a.assessment_code) setCode(String(a.assessment_code));
    if (a.assessment_type) setAssessmentType(String(a.assessment_type));
    if (a.category) setCategory(String(a.category));
    if (a.difficulty) setDifficulty(String(a.difficulty));
    if (a.language) setLanguage(String(a.language));
    if (a.instructions) setInstructions(String(a.instructions));
    if (a.status) setStatus(String(a.status));
    if (a.course_id) setCourseId(String(a.course_id));
    if (a.batch_id) setBatchId(String(a.batch_id));
    if (a.trainer_id) setTrainerId(String(a.trainer_id));
    if (a.location_id) setLocationId(String(a.location_id));
    if (a.time_limit_minutes != null) setDuration(String(a.time_limit_minutes));
    if (a.max_attempts != null) setMaxAttempts(String(a.max_attempts));
    if (a.pass_percent != null) setGrading((g) => ({ ...g, passing_percent: String(a.pass_percent) }));
    if (a.total_marks != null) setGrading((g) => ({ ...g, total_marks: String(a.total_marks) }));
    if (typeof a.shuffle_questions === "boolean") {
      setConfig((c) => ({ ...c, randomize_questions: Boolean(a.shuffle_questions) }));
    }
    const parseDt = (iso: unknown, setDate: (v: string) => void, setTime: (v: string) => void) => {
      if (!iso) return;
      const dt = new Date(String(iso));
      if (Number.isNaN(dt.getTime())) return;
      setDate(dt.toISOString().slice(0, 10));
      setTime(dt.toISOString().slice(11, 16));
    };
    parseDt(a.starts_at, setStartDate, setStartTime);
    parseDt(a.ends_at, setEndDate, setEndTime);
    const basic = details.basic as Record<string, unknown> | undefined;
    if (basic) {
      if (basic.description) setDescription(String(basic.description));
      if (basic.objective) setObjective(String(basic.objective));
      if (Array.isArray(basic.tags)) setTags(basic.tags as string[]);
    }
    if (details.assignment && typeof details.assignment === "object") {
      const asg = details.assignment as Record<string, unknown>;
      if (asg.module_name) setModuleName(String(asg.module_name));
      if (Array.isArray(asg.evaluators)) setEvaluators(asg.evaluators as string[]);
      if (asg.assign_method) setAssignMethod(String(asg.assign_method));
      if (Array.isArray(asg.assigned_students)) setAssignedStudents(asg.assigned_students as string[]);
      if (asg.eligibility) setEligibility(String(asg.eligibility));
      if (asg.prerequisite_id) setPrerequisiteId(String(asg.prerequisite_id));
      if (typeof asg.mandatory === "boolean") setMandatory(asg.mandatory);
    }
    if (details.schedule && typeof details.schedule === "object") {
      const sch = details.schedule as Record<string, unknown>;
      if (sch.timezone) setTimezone(String(sch.timezone));
      if (typeof sch.registration_required === "boolean") setRegistrationRequired(sch.registration_required);
      if (sch.registration_deadline) setRegistrationDeadline(String(sch.registration_deadline));
      if (typeof sch.late_allowed === "boolean") setLateAllowed(sch.late_allowed);
      if (sch.late_grace) setLateGrace(String(sch.late_grace));
      if (typeof sch.retake_allowed === "boolean") setRetakeAllowed(sch.retake_allowed);
      if (sch.retake_wait) setRetakeWait(String(sch.retake_wait));
      if (typeof sch.auto_submit === "boolean") setAutoSubmit(sch.auto_submit);
      if (typeof sch.reminder === "boolean") setReminder(sch.reminder);
    }
    if (details.configuration && typeof details.configuration === "object") {
      setConfig((c) => ({ ...c, ...(details.configuration as typeof config) }));
    }
    if (details.grading && typeof details.grading === "object") {
      setGrading((g) => ({ ...g, ...(details.grading as typeof grading) }));
    }
    if (details.skills && typeof details.skills === "object") {
      setSkills((s) => ({ ...s, ...(details.skills as typeof skills) }));
    }
    if (details.security && typeof details.security === "object") {
      setSecurity((s) => ({ ...s, ...(details.security as typeof security) }));
    }
    if (details.ai && typeof details.ai === "object") {
      setAi((x) => ({ ...x, ...(details.ai as typeof ai) }));
    }
    if (details.results && typeof details.results === "object") {
      setResults((r) => ({ ...r, ...(details.results as typeof results) }));
    }
    if (details.placement && typeof details.placement === "object") {
      setPlacement((p) => ({ ...p, ...(details.placement as typeof placement) }));
    }
    if (details.notifications && typeof details.notifications === "object") {
      setNotifications((n) => ({ ...n, ...(details.notifications as typeof notifications) }));
    }
    if (details.admin && typeof details.admin === "object") {
      setAdmin((ad) => ({ ...ad, ...(details.admin as typeof admin) }));
    }
    if (Array.isArray(details.questions) && details.questions.length) {
      setQuestions(details.questions as QuestionRow[]);
    }
  }, [editId, assessmentQ.data]);

  const batchesQ = useQuery({
    queryKey: ["campus", "batches", courseId],
    queryFn: () => institute.campus.batches(courseId),
    enabled: Boolean(courseId),
  });
  const studentsQ = useQuery({
    queryKey: ["campus", "course-students", courseId, batchId],
    queryFn: () => institute.campus.courseStudents({ course_id: courseId || undefined, batch_id: batchId || undefined }),
    enabled: Boolean(courseId),
  });

  const courses = coursesQ.data?.items || [];
  const trainers = trainersQ.data?.items || [];
  const locations = locationsQ.data?.items || [];
  const batches = batchesQ.data?.items || [];
  const students = (studentsQ.data?.items || []) as { user_id: string; name: string; email: string; suggested?: boolean; on_batch?: boolean }[];
  const otherAssessments = assessmentsQ.data?.items || [];

  const courseModules = useMemo(() => {
    const course = courses.find((c) => String(c.id) === courseId);
    const details = (course?.details || {}) as Record<string, unknown>;
    const mods = details.modules;
    if (!Array.isArray(mods)) return [] as string[];
    return mods.map((m) => (typeof m === "object" && m && "name" in m ? String((m as { name: string }).name) : String(m))).filter(Boolean);
  }, [courses, courseId]);

  useEffect(() => {
    setBatchId("");
    setModuleName("");
    setAssignedStudents([]);
  }, [courseId]);

  useEffect(() => {
    if (!students.length) return;
    if (assignMethod === "Entire batch" || assignMethod === "Entire course") {
      const pick = students.filter((s) => (assignMethod === "Entire batch" ? s.on_batch || s.suggested : true));
      setAssignedStudents((pick.length ? pick : students).map((s) => s.user_id));
    }
  }, [assignMethod, studentsQ.dataUpdatedAt]);

  useEffect(() => {
    const totalQ = questions.length;
    const totalM = questions.reduce((sum, q) => sum + (Number(q.maximum_marks) || 0), 0);
    setGrading((g) => ({
      ...g,
      total_questions: String(totalQ),
      total_marks: String(totalM),
      passing_marks: g.passing_marks || String(Math.round(totalM * (Number(g.passing_percent) || 50) / 100)),
    }));
  }, [questions]);

  const updateQuestion = (id: string, patch: Partial<QuestionRow>) => {
    setQuestions((rows) => rows.map((q) => (q.id === id ? { ...q, ...patch } : q)));
  };

  const save = useMutation({
    mutationFn: () => {
      if (!title.trim()) throw new Error("Assessment name is required.");
      if (!courseId) throw new Error("Select a course.");
      if (status === "published" && !assignedStudents.length) {
        throw new Error("Assign at least one student before publishing.");
      }
      const starts = startDate ? localToIso(`${startDate}T${startTime || "00:00"}`) : undefined;
      const ends = endDate ? localToIso(`${endDate}T${endTime || "23:59"}`) : undefined;
      const details = {
        basic: { description, objective, tags },
        assignment: {
          module: moduleName,
          evaluator_ids: evaluators,
          assignment_method: assignMethod,
          assigned_student_ids: assignedStudents,
          eligibility_criteria: eligibility,
          prerequisite_assessment_id: prerequisiteId || null,
          mandatory,
        },
        schedule: {
          start_date: startDate,
          start_time: startTime,
          end_date: endDate,
          end_time: endTime,
          duration_minutes: Number(duration) || 0,
          timezone,
          registration_required: registrationRequired,
          registration_deadline: registrationDeadline,
          late_submission_allowed: lateAllowed,
          late_grace_period: lateGrace,
          max_attempts: Number(maxAttempts) || 1,
          retake_allowed: retakeAllowed,
          retake_waiting_period: retakeWait,
          automatic_submission: autoSubmit,
          assessment_reminder: reminder,
        },
        configuration: config,
        coding_defaults: codingDefaults,
        grading: {
          ...grading,
          total_questions: Number(grading.total_questions) || questions.length,
          total_marks: Number(grading.total_marks) || 0,
          passing_marks: Number(grading.passing_marks) || 0,
          passing_percent: Number(grading.passing_percent) || 50,
          default_negative: Number(grading.default_negative) || 0,
        },
        skills,
        security: { ...security, tab_warnings: Number(security.tab_warnings) || 0, retention_days: Number(security.retention_days) || 365 },
        ai: { ...ai, budget: ai.budget },
        results,
        placement,
        notifications,
        admin,
      };

      const questionPayload = questions
        .filter((q) => q.title.trim() || q.description.trim())
        .map((q, idx) => ({
          title: q.title.trim() || `Question ${idx + 1}`,
          prompt: q.description.trim() || q.title.trim(),
          question_type: q.question_type,
          choices: q.choices.filter((c) => c.text.trim()),
          correct_choice_ids: q.correct_choice_ids,
          points: Number(q.maximum_marks) || 1,
          sort_order: Number(q.question_order) || idx + 1,
          details: {
            category: q.category,
            section: q.section,
            skill: q.skill,
            topic: q.topic,
            module: q.module,
            difficulty: q.difficulty,
            explanation: q.explanation,
            expected_answer: q.expected_answer,
            negative_marks: Number(q.negative_marks) || 0,
            partial_marks: q.partial_marks,
            rubric: q.rubric,
            image_url: q.image_url,
            attachments: q.attachments,
            estimated_time: q.estimated_time,
            mandatory: q.mandatory,
            status: q.status,
            coding: q.question_type === "coding" ? q.coding : undefined,
          },
        }));

      return institute.campus.saveAssessment(
        {
          title: title.trim(),
          assessment_code: code.trim(),
          assessment_type: assessmentType,
          category,
          difficulty,
          language,
          instructions: instructions.trim(),
          pass_percent: Number(grading.passing_percent) || 50,
          time_limit_minutes: Number(duration) || 0,
          max_attempts: Number(maxAttempts) || 1,
          total_marks: Number(grading.total_marks) || 0,
          shuffle_questions: config.randomize_questions,
          is_published: status === "published",
          status,
          course_id: courseId,
          batch_id: batchId || undefined,
          trainer_id: trainerId || undefined,
          location_id: locationId || undefined,
          starts_at: starts,
          ends_at: ends,
          details,
          questions: questionPayload,
        },
        editId,
      );
    },
    onSuccess: () => {
      toast.success(editId ? "Assessment updated." : "Assessment saved.");
      nav("/institute/assessments");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  if (editId && assessmentQ.isLoading) return <Spinner />;
  if (editId && assessmentQ.error) return <Alert kind="error">{errorMessage(assessmentQ.error)}</Alert>;

  return (
    <>
      <PageHeader
        title={editId ? "Edit assessment" : "Create assessment"}
        description="Full assessment setup for courses, scheduling, questions, grading, and placement readiness."
        actions={<ButtonLink to="/institute/assessments" variant="secondary">Cancel</ButtonLink>}
      />
      <Card>
        <AdminTabNav tabs={TABS} value={tab} onChange={setTab} ariaLabel="Assessment sections" className="mb-6" />

        {tab === "basic" && (
          <FieldGrid>
            <TextInput label="Assessment Name *" value={title} onChange={(v) => { setTitle(v); if (code.startsWith("ASM-TEST")) setCode(genCode(v)); }} />
            <TextInput label="Assessment Code" value={code} onChange={setCode} hint="Auto-generated; editable" />
            <Select label="Assessment Type" value={assessmentType} onChange={setAssessmentType} options={ASSESSMENT_TYPES.map((v) => ({ value: v, label: v }))} />
            <Select label="Assessment Category" value={category} onChange={setCategory} options={CATEGORIES.map((v) => ({ value: v, label: v }))} />
            <Select label="Difficulty Level" value={difficulty} onChange={setDifficulty} options={DIFFICULTY.map((v) => ({ value: v, label: v }))} />
            <Select label="Assessment Language" value={language} onChange={setLanguage} options={LANGUAGES.map((v) => ({ value: v, label: v }))} />
            <Select label="Assessment Status" value={status} onChange={setStatus} options={STATUSES.map((v) => ({ value: v, label: v }))} />
            <div className="md:col-span-2"><TagInput label="Assessment Tags" value={tags} onChange={setTags} /></div>
            <div className="md:col-span-2"><TextArea label="Assessment Description" value={description} onChange={setDescription} /></div>
            <div className="md:col-span-2"><TextArea label="Assessment Objective" value={objective} onChange={setObjective} /></div>
            <div className="md:col-span-2"><TextArea label="Assessment Instructions" value={instructions} onChange={setInstructions} /></div>
          </FieldGrid>
        )}

        {tab === "assignment" && (
          <FieldGrid>
            <Select
              label="Branch"
              value={locationId}
              onChange={setLocationId}
              options={[{ value: "", label: "Optional branch" }, ...locations.map((l) => ({ value: String(l.id), label: String(l.name || l.id) }))]}
            />
            <Select
              label="Course *"
              value={courseId}
              onChange={setCourseId}
              options={[{ value: "", label: "Select course" }, ...courses.map((c) => ({ value: String(c.id), label: String(c.title || c.id) }))]}
            />
            <Select
              label="Course Module"
              value={moduleName}
              onChange={setModuleName}
              options={[{ value: "", label: courseModules.length ? "Optional module" : "No modules on course" }, ...courseModules.map((m) => ({ value: m, label: m }))]}
            />
            <Select
              label="Batch"
              value={batchId}
              onChange={setBatchId}
              options={[{ value: "", label: courseId ? "Optional batch" : "Select course first" }, ...batches.map((b) => ({ value: String(b.id), label: String(b.name || b.id) }))]}
            />
            <Select
              label="Assigned Trainer"
              value={trainerId}
              onChange={setTrainerId}
              options={[{ value: "", label: "Optional trainer" }, ...trainers.map((t) => ({ value: String(t.id), label: String(t.name || t.id) }))]}
            />
            <Select label="Assignment Method" value={assignMethod} onChange={setAssignMethod} options={ASSIGN_METHODS.map((v) => ({ value: v, label: v }))} />
            <Select
              label="Prerequisite Assessment"
              value={prerequisiteId}
              onChange={setPrerequisiteId}
              options={[{ value: "", label: "None" }, ...otherAssessments.map((a) => ({ value: String(a.id), label: String(a.title || a.id) }))]}
            />
            <Toggle label="Mandatory Assessment" checked={mandatory} onChange={setMandatory} />
            <div className="md:col-span-2">
              <p className="mb-2 text-sm font-medium text-slate-700">Additional Evaluators</p>
              <div className="flex flex-wrap gap-2">
                {trainers.map((t) => {
                  const id = String(t.id);
                  const on = evaluators.includes(id);
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setEvaluators((prev) => (on ? prev.filter((x) => x !== id) : [...prev, id]))}
                      className={`rounded-full px-3 py-1 text-xs font-medium ring-1 ${
                        on ? "bg-brand-50 text-brand-800 ring-brand-200" : "bg-white text-slate-600 ring-slate-200"
                      }`}
                    >
                      {String(t.name || id)}
                    </button>
                  );
                })}
                {!trainers.length && <span className="text-sm text-slate-500">No trainers yet.</span>}
              </div>
            </div>
            <div className="md:col-span-2"><TextArea label="Student Eligibility Criteria" value={eligibility} onChange={setEligibility} /></div>
            <div className="md:col-span-2">
              <p className="mb-2 text-sm font-medium text-slate-700">Assigned Students *</p>
              {!courseId ? (
                <p className="text-sm text-slate-500">Select a course to load students.</p>
              ) : studentsQ.isLoading ? (
                <p className="text-sm text-slate-500">Loading students…</p>
              ) : !students.length ? (
                <Alert kind="warning">No campus students found for this course yet.</Alert>
              ) : (
                <ul className="max-h-56 space-y-1 overflow-y-auto rounded-lg border border-slate-200 p-2">
                  {students.map((s) => {
                    const on = assignedStudents.includes(s.user_id);
                    return (
                      <li key={s.user_id}>
                        <button
                          type="button"
                          className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm ${on ? "bg-sky-50 ring-1 ring-sky-200" : "hover:bg-slate-50"}`}
                          onClick={() => setAssignedStudents((prev) => (on ? prev.filter((id) => id !== s.user_id) : [...prev, s.user_id]))}
                        >
                          <span>{s.name}{s.email ? ` · ${s.email}` : ""}</span>
                          <span className="text-xs">{on ? "Added" : "Add"}</span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
              <p className="mt-1 text-xs text-slate-500">{assignedStudents.length} students selected</p>
            </div>
          </FieldGrid>
        )}

        {tab === "schedule" && (
          <FieldGrid>
            <TextInput label="Start Date" type="date" value={startDate} onChange={setStartDate} />
            <TextInput label="Start Time" type="time" value={startTime} onChange={setStartTime} />
            <TextInput label="End Date" type="date" value={endDate} onChange={setEndDate} />
            <TextInput label="End Time" type="time" value={endTime} onChange={setEndTime} />
            <TextInput label="Assessment Duration (minutes)" value={duration} onChange={setDuration} />
            <Select label="Time Zone" value={timezone} onChange={setTimezone} options={TIMEZONES.map((v) => ({ value: v, label: v }))} />
            <Toggle label="Registration Required" checked={registrationRequired} onChange={setRegistrationRequired} />
            <TextInput label="Registration Deadline" type="datetime-local" value={registrationDeadline} onChange={setRegistrationDeadline} />
            <Toggle label="Late Submission Allowed" checked={lateAllowed} onChange={setLateAllowed} />
            <TextInput label="Late Submission Grace Period" value={lateGrace} onChange={setLateGrace} hint="e.g. 15 minutes" />
            <TextInput label="Maximum Attempts" value={maxAttempts} onChange={setMaxAttempts} />
            <Toggle label="Retake Allowed" checked={retakeAllowed} onChange={setRetakeAllowed} />
            <TextInput label="Retake Waiting Period" value={retakeWait} onChange={setRetakeWait} hint="e.g. 24 hours" />
            <Toggle label="Automatic Submission" checked={autoSubmit} onChange={setAutoSubmit} />
            <Toggle label="Assessment Reminder" checked={reminder} onChange={setReminder} />
          </FieldGrid>
        )}

        {tab === "configuration" && (
          <FieldGrid>
            <Select label="Assessment Mode" value={config.mode} onChange={(v) => setConfig((c) => ({ ...c, mode: v }))} options={MODES.map((v) => ({ value: v, label: v }))} />
            <Select label="Delivery Method" value={config.delivery} onChange={(v) => setConfig((c) => ({ ...c, delivery: v }))} options={DELIVERY.map((v) => ({ value: v, label: v }))} />
            <Select label="Assessment Format" value={config.format} onChange={(v) => setConfig((c) => ({ ...c, format: v }))} options={FORMATS.map((v) => ({ value: v, label: v }))} />
            <TextInput label="Assessment Location" value={config.location_text} onChange={(v) => setConfig((c) => ({ ...c, location_text: v }))} />
            <TextInput label="External Assessment URL" value={config.external_url} onChange={(v) => setConfig((c) => ({ ...c, external_url: v }))} />
            <TextInput label="Meeting URL" value={config.meeting_url} onChange={(v) => setConfig((c) => ({ ...c, meeting_url: v }))} />
            <Select label="Question Navigation" value={config.navigation} onChange={(v) => setConfig((c) => ({ ...c, navigation: v }))} options={[{ value: "Free", label: "Free" }, { value: "Sequential", label: "Sequential" }]} />
            <div className="md:col-span-2"><TextArea label="Accessibility Accommodations" value={config.accessibility} onChange={(v) => setConfig((c) => ({ ...c, accessibility: v }))} /></div>
            <Toggle label="Open Book Assessment" checked={config.open_book} onChange={(v) => setConfig((c) => ({ ...c, open_book: v }))} />
            <Toggle label="Calculator Allowed" checked={config.calculator} onChange={(v) => setConfig((c) => ({ ...c, calculator: v }))} />
            <Toggle label="Reference Materials Allowed" checked={config.reference_materials} onChange={(v) => setConfig((c) => ({ ...c, reference_materials: v }))} />
            <Toggle label="Allow Previous Question" checked={config.allow_previous} onChange={(v) => setConfig((c) => ({ ...c, allow_previous: v }))} />
            <Toggle label="Allow Answer Review" checked={config.allow_review} onChange={(v) => setConfig((c) => ({ ...c, allow_review: v }))} />
            <Toggle label="Randomize Questions" checked={config.randomize_questions} onChange={(v) => setConfig((c) => ({ ...c, randomize_questions: v }))} />
            <Toggle label="Randomize Answer Options" checked={config.randomize_options} onChange={(v) => setConfig((c) => ({ ...c, randomize_options: v }))} />
            <Toggle label="Auto-save Progress" checked={config.autosave} onChange={(v) => setConfig((c) => ({ ...c, autosave: v }))} />
            <Toggle label="Resume Interrupted Assessment" checked={config.resume} onChange={(v) => setConfig((c) => ({ ...c, resume: v }))} />
          </FieldGrid>
        )}

        {tab === "questions" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm text-slate-600">{questions.length} question(s)</p>
              <Button type="button" variant="secondary" onClick={() => setQuestions((q) => [...q, emptyQuestion(q.length + 1)])}>Add question</Button>
            </div>
            {questions.map((q, idx) => (
              <div key={q.id} className="rounded-lg border border-slate-200 p-4">
                <div className="mb-3 flex items-center justify-between">
                  <p className="text-sm font-semibold text-slate-800">Question {idx + 1}</p>
                  <Button type="button" size="sm" variant="ghost" disabled={questions.length <= 1} onClick={() => setQuestions((rows) => rows.filter((r) => r.id !== q.id))}>Remove</Button>
                </div>
                <FieldGrid>
                  <TextInput label="Question Title" value={q.title} onChange={(v) => updateQuestion(q.id, { title: v })} />
                  <Select label="Question Type" value={q.question_type} onChange={(v) => updateQuestion(q.id, { question_type: v })} options={Q_TYPES.map((v) => ({ value: v, label: v }))} />
                  <TextInput label="Question Category" value={q.category} onChange={(v) => updateQuestion(q.id, { category: v })} />
                  <TextInput label="Question Section" value={q.section} onChange={(v) => updateQuestion(q.id, { section: v })} />
                  <TextInput label="Associated Skill" value={q.skill} onChange={(v) => updateQuestion(q.id, { skill: v })} />
                  <TextInput label="Associated Topic" value={q.topic} onChange={(v) => updateQuestion(q.id, { topic: v })} />
                  <TextInput label="Associated Module" value={q.module} onChange={(v) => updateQuestion(q.id, { module: v })} />
                  <Select label="Difficulty Level" value={q.difficulty} onChange={(v) => updateQuestion(q.id, { difficulty: v })} options={DIFFICULTY.map((v) => ({ value: v, label: v }))} />
                  <TextInput label="Maximum Marks" value={q.maximum_marks} onChange={(v) => updateQuestion(q.id, { maximum_marks: v })} />
                  <TextInput label="Negative Marks" value={q.negative_marks} onChange={(v) => updateQuestion(q.id, { negative_marks: v })} />
                  <TextInput label="Estimated Answer Time (min)" value={q.estimated_time} onChange={(v) => updateQuestion(q.id, { estimated_time: v })} />
                  <TextInput label="Question Order" value={q.question_order} onChange={(v) => updateQuestion(q.id, { question_order: v })} />
                  <TextInput label="Question Image URL" value={q.image_url} onChange={(v) => updateQuestion(q.id, { image_url: v })} />
                  <TextInput label="Supporting Attachments (URLs)" value={q.attachments} onChange={(v) => updateQuestion(q.id, { attachments: v })} />
                  <Toggle label="Partial Marks Allowed" checked={q.partial_marks} onChange={(v) => updateQuestion(q.id, { partial_marks: v })} />
                  <Toggle label="Mandatory Question" checked={q.mandatory} onChange={(v) => updateQuestion(q.id, { mandatory: v })} />
                  <div className="md:col-span-2"><TextArea label="Question Description" value={q.description} onChange={(v) => updateQuestion(q.id, { description: v })} /></div>
                  {(q.question_type === "mcq" || q.question_type === "multi_select" || q.question_type === "true_false") && (
                    <div className="md:col-span-2 space-y-2">
                      <p className="text-sm font-medium text-slate-700">Answer Options / Correct Answer</p>
                      {q.choices.map((c, ci) => (
                        <div key={c.id} className="flex flex-wrap items-center gap-2">
                          <input
                            type={q.question_type === "multi_select" ? "checkbox" : "radio"}
                            name={`correct-${q.id}`}
                            checked={q.correct_choice_ids.includes(c.id)}
                            onChange={() => {
                              if (q.question_type === "multi_select") {
                                const on = q.correct_choice_ids.includes(c.id);
                                updateQuestion(q.id, {
                                  correct_choice_ids: on ? q.correct_choice_ids.filter((x) => x !== c.id) : [...q.correct_choice_ids, c.id],
                                });
                              } else {
                                updateQuestion(q.id, { correct_choice_ids: [c.id] });
                              }
                            }}
                          />
                          <input
                            className="min-w-0 flex-1 rounded-md border border-slate-200 px-3 py-1.5 text-sm"
                            value={c.text}
                            placeholder={`Option ${ci + 1}`}
                            onChange={(e) => {
                              const next = q.choices.map((x) => (x.id === c.id ? { ...x, text: e.target.value } : x));
                              updateQuestion(q.id, { choices: next });
                            }}
                          />
                        </div>
                      ))}
                    </div>
                  )}
                  <div className="md:col-span-2"><TextArea label="Answer Explanation" value={q.explanation} onChange={(v) => updateQuestion(q.id, { explanation: v })} /></div>
                  <div className="md:col-span-2"><TextArea label="Expected Answer" value={q.expected_answer} onChange={(v) => updateQuestion(q.id, { expected_answer: v })} /></div>
                  <div className="md:col-span-2"><TextArea label="Evaluation Rubric" value={q.rubric} onChange={(v) => updateQuestion(q.id, { rubric: v })} /></div>
                </FieldGrid>
              </div>
            ))}
          </div>
        )}

        {tab === "coding" && (
          <div className="space-y-4">
            <Alert kind="info">Defaults apply to coding questions. Per-question coding fields are also stored on each coding question.</Alert>
            <FieldGrid>
              <div className="md:col-span-2"><MultiCheck label="Programming Languages" options={PROG_LANGS} value={codingDefaults.languages} onChange={(v) => setCodingDefaults((c) => ({ ...c, languages: v }))} /></div>
              <TextInput label="Execution Time Limit (ms)" value={codingDefaults.time_limit_ms} onChange={(v) => setCodingDefaults((c) => ({ ...c, time_limit_ms: v }))} />
              <TextInput label="Memory Limit (MB)" value={codingDefaults.memory_mb} onChange={(v) => setCodingDefaults((c) => ({ ...c, memory_mb: v }))} />
              <TextInput label="Maximum Code Submissions" value={codingDefaults.max_submissions} onChange={(v) => setCodingDefaults((c) => ({ ...c, max_submissions: v }))} />
              <TextInput label="Code Execution Environment" value={codingDefaults.environment} onChange={(v) => setCodingDefaults((c) => ({ ...c, environment: v }))} />
              <Toggle label="Code Quality Evaluation" checked={codingDefaults.code_quality} onChange={(v) => setCodingDefaults((c) => ({ ...c, code_quality: v }))} />
            </FieldGrid>
            {questions.filter((q) => q.question_type === "coding").map((q, idx) => (
              <div key={q.id} className="rounded-lg border border-slate-200 p-4">
                <p className="mb-3 text-sm font-semibold text-slate-800">Coding · {q.title || `Question ${idx + 1}`}</p>
                <FieldGrid>
                  <div className="md:col-span-2"><MultiCheck label="Languages" options={PROG_LANGS} value={q.coding.languages} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, languages: v } })} /></div>
                  <div className="md:col-span-2"><TextArea label="Problem Statement" value={q.coding.problem_statement} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, problem_statement: v } })} /></div>
                  <TextArea label="Input Format" value={q.coding.input_format} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, input_format: v } })} />
                  <TextArea label="Output Format" value={q.coding.output_format} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, output_format: v } })} />
                  <div className="md:col-span-2"><TextArea label="Constraints" value={q.coding.constraints} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, constraints: v } })} /></div>
                  <TextArea label="Sample Input" value={q.coding.sample_input} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, sample_input: v } })} />
                  <TextArea label="Sample Output" value={q.coding.sample_output} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, sample_output: v } })} />
                  <div className="md:col-span-2"><TextArea label="Starter Code" value={q.coding.starter_code} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, starter_code: v } })} /></div>
                  <div className="md:col-span-2"><TextArea label="Reference Solution" value={q.coding.reference_solution} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, reference_solution: v } })} /></div>
                  <TextArea label="Public Test Cases" value={q.coding.public_tests} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, public_tests: v } })} />
                  <TextArea label="Hidden Test Cases" value={q.coding.hidden_tests} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, hidden_tests: v } })} />
                  <TextInput label="Test Case Weightage" value={q.coding.test_weightage} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, test_weightage: v } })} />
                  <TextInput label="Execution Time Limit (ms)" value={q.coding.time_limit_ms} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, time_limit_ms: v } })} />
                  <TextInput label="Memory Limit (MB)" value={q.coding.memory_mb} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, memory_mb: v } })} />
                  <TextInput label="Maximum Code Submissions" value={q.coding.max_submissions} onChange={(v) => updateQuestion(q.id, { coding: { ...q.coding, max_submissions: v } })} />
                </FieldGrid>
              </div>
            ))}
            {!questions.some((q) => q.question_type === "coding") && (
              <p className="text-sm text-slate-500">Add a question with type “coding” in the Questions tab to configure problem statements and test cases.</p>
            )}
          </div>
        )}

        {tab === "grading" && (
          <FieldGrid>
            <TextInput label="Total Questions" value={grading.total_questions} onChange={(v) => setGrading((g) => ({ ...g, total_questions: v }))} />
            <TextInput label="Total Marks" value={grading.total_marks} onChange={(v) => setGrading((g) => ({ ...g, total_marks: v }))} />
            <TextInput label="Passing Marks" value={grading.passing_marks} onChange={(v) => setGrading((g) => ({ ...g, passing_marks: v }))} />
            <TextInput label="Passing Percentage" value={grading.passing_percent} onChange={(v) => setGrading((g) => ({ ...g, passing_percent: v }))} />
            <Toggle label="Negative Marking Enabled" checked={grading.negative_enabled} onChange={(v) => setGrading((g) => ({ ...g, negative_enabled: v }))} />
            <TextInput label="Default Negative Marks" value={grading.default_negative} onChange={(v) => setGrading((g) => ({ ...g, default_negative: v }))} />
            <Toggle label="Section-wise Passing Required" checked={grading.section_pass} onChange={(v) => setGrading((g) => ({ ...g, section_pass: v }))} />
            <Toggle label="Partial Marking Enabled" checked={grading.partial_enabled} onChange={(v) => setGrading((g) => ({ ...g, partial_enabled: v }))} />
            <Select label="Grading System" value={grading.grade_system} onChange={(v) => setGrading((g) => ({ ...g, grade_system: v }))} options={GRADE_SYSTEMS.map((v) => ({ value: v, label: v }))} />
            <TextInput label="Grade Boundaries" value={grading.grade_boundaries} onChange={(v) => setGrading((g) => ({ ...g, grade_boundaries: v }))} />
            <Select label="Evaluation Method" value={grading.evaluation_method} onChange={(v) => setGrading((g) => ({ ...g, evaluation_method: v }))} options={EVAL_METHODS.map((v) => ({ value: v, label: v }))} />
            <TextInput label="Result Rounding Rule" value={grading.rounding} onChange={(v) => setGrading((g) => ({ ...g, rounding: v }))} />
            <Toggle label="Best Attempt Considered" checked={grading.best_attempt} onChange={(v) => setGrading((g) => ({ ...g, best_attempt: v }))} />
          </FieldGrid>
        )}

        {tab === "skills" && (
          <FieldGrid>
            <Select label="Primary Skill" value={skills.primary} onChange={(v) => setSkills((s) => ({ ...s, primary: v }))} options={[{ value: "", label: "Select" }, ...SKILLS.map((v) => ({ value: v, label: v }))]} />
            <Select label="Expected Proficiency Level" value={skills.proficiency} onChange={(v) => setSkills((s) => ({ ...s, proficiency: v }))} options={DIFFICULTY.map((v) => ({ value: v, label: v }))} />
            <div className="md:col-span-2"><MultiCheck label="Secondary Skills" options={SKILLS} value={skills.secondary} onChange={(v) => setSkills((s) => ({ ...s, secondary: v }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Technical Competencies" options={SKILLS} value={skills.technical} onChange={(v) => setSkills((s) => ({ ...s, technical: v }))} /></div>
            <div className="md:col-span-2"><MultiCheck label="Soft Skill Competencies" options={["Communication", "Teamwork", "Leadership", "Time management"]} value={skills.soft} onChange={(v) => setSkills((s) => ({ ...s, soft: v }))} /></div>
            <TextInput label="Skill Weightage" value={skills.weightage} onChange={(v) => setSkills((s) => ({ ...s, weightage: v }))} />
            <TextInput label="Minimum Competency Score" value={skills.min_score} onChange={(v) => setSkills((s) => ({ ...s, min_score: v }))} />
            <div className="md:col-span-2"><MultiCheck label="Target Job Roles" options={JOB_ROLES} value={skills.job_roles} onChange={(v) => setSkills((s) => ({ ...s, job_roles: v }))} /></div>
            <div className="md:col-span-2"><TagInput label="Target Industries" value={skills.industries} onChange={(v) => setSkills((s) => ({ ...s, industries: v }))} /></div>
            <div className="md:col-span-2"><TextArea label="Learning Outcomes" value={skills.outcomes} onChange={(v) => setSkills((s) => ({ ...s, outcomes: v }))} /></div>
            <TextInput label="Placement Readiness Contribution" value={skills.placement_contribution} onChange={(v) => setSkills((s) => ({ ...s, placement_contribution: v }))} />
            <Toggle label="Skill Gap Identification" checked={skills.skill_gap} onChange={(v) => setSkills((s) => ({ ...s, skill_gap: v }))} />
            <TextInput label="Recommended Learning Modules" value={skills.recommended_modules} onChange={(v) => setSkills((s) => ({ ...s, recommended_modules: v }))} />
            <TextInput label="Recommended Follow-up Assessment" value={skills.followup_assessment} onChange={(v) => setSkills((s) => ({ ...s, followup_assessment: v }))} />
          </FieldGrid>
        )}

        {tab === "security" && (
          <FieldGrid>
            <Toggle label="Student Authentication Required" checked={security.auth_required} onChange={(v) => setSecurity((s) => ({ ...s, auth_required: v }))} />
            <TextInput label="Assessment Access Code" value={security.access_code} onChange={(v) => setSecurity((s) => ({ ...s, access_code: v }))} />
            <Toggle label="Concurrent Session Restriction" checked={security.concurrent_restriction} onChange={(v) => setSecurity((s) => ({ ...s, concurrent_restriction: v }))} />
            <Toggle label="Question Pool Randomization" checked={security.pool_randomization} onChange={(v) => setSecurity((s) => ({ ...s, pool_randomization: v }))} />
            <Toggle label="Browser Tab Switch Detection" checked={security.tab_switch} onChange={(v) => setSecurity((s) => ({ ...s, tab_switch: v }))} />
            <TextInput label="Maximum Tab Switch Warnings" value={security.tab_warnings} onChange={(v) => setSecurity((s) => ({ ...s, tab_warnings: v }))} />
            <Toggle label="Full-Screen Mode" checked={security.fullscreen} onChange={(v) => setSecurity((s) => ({ ...s, fullscreen: v }))} />
            <Toggle label="Copy/Paste Restriction" checked={security.copy_paste} onChange={(v) => setSecurity((s) => ({ ...s, copy_paste: v }))} />
            <Toggle label="Plagiarism Detection" checked={security.plagiarism} onChange={(v) => setSecurity((s) => ({ ...s, plagiarism: v }))} />
            <Toggle label="Webcam Proctoring" checked={security.webcam} onChange={(v) => setSecurity((s) => ({ ...s, webcam: v }))} />
            <Toggle label="Screen Monitoring" checked={security.screen_monitor} onChange={(v) => setSecurity((s) => ({ ...s, screen_monitor: v }))} />
            <Toggle label="Suspicious Activity Logging" checked={security.suspicious_log} onChange={(v) => setSecurity((s) => ({ ...s, suspicious_log: v }))} />
            <Toggle label="Manual Integrity Review" checked={security.manual_review} onChange={(v) => setSecurity((s) => ({ ...s, manual_review: v }))} />
            <Toggle label="Student Consent Required" checked={security.consent} onChange={(v) => setSecurity((s) => ({ ...s, consent: v }))} />
            <TextInput label="Data Retention Period (days)" value={security.retention_days} onChange={(v) => setSecurity((s) => ({ ...s, retention_days: v }))} />
          </FieldGrid>
        )}

        {tab === "ai" && (
          <FieldGrid>
            <Toggle label="AI Question Generation" checked={ai.question_gen} onChange={(v) => setAi((a) => ({ ...a, question_gen: v }))} />
            <Toggle label="AI Difficulty Selection" checked={ai.difficulty_select} onChange={(v) => setAi((a) => ({ ...a, difficulty_select: v }))} />
            <Toggle label="AI Curriculum-Based Questions" checked={ai.curriculum_based} onChange={(v) => setAi((a) => ({ ...a, curriculum_based: v }))} />
            <Toggle label="AI Job Role-Based Questions" checked={ai.job_role_based} onChange={(v) => setAi((a) => ({ ...a, job_role_based: v }))} />
            <Toggle label="AI Answer Evaluation" checked={ai.answer_eval} onChange={(v) => setAi((a) => ({ ...a, answer_eval: v }))} />
            <Toggle label="AI Coding Feedback" checked={ai.coding_feedback} onChange={(v) => setAi((a) => ({ ...a, coding_feedback: v }))} />
            <Toggle label="AI Skill Gap Analysis" checked={ai.skill_gap} onChange={(v) => setAi((a) => ({ ...a, skill_gap: v }))} />
            <Toggle label="AI Performance Summary" checked={ai.performance_summary} onChange={(v) => setAi((a) => ({ ...a, performance_summary: v }))} />
            <Toggle label="AI Personalized Feedback" checked={ai.personalized_feedback} onChange={(v) => setAi((a) => ({ ...a, personalized_feedback: v }))} />
            <Toggle label="AI Learning Recommendations" checked={ai.learning_recs} onChange={(v) => setAi((a) => ({ ...a, learning_recs: v }))} />
            <Toggle label="AI Career Readiness Analysis" checked={ai.career_readiness} onChange={(v) => setAi((a) => ({ ...a, career_readiness: v }))} />
            <Toggle label="AI Follow-up Assessment Generation" checked={ai.followup_gen} onChange={(v) => setAi((a) => ({ ...a, followup_gen: v }))} />
            <Toggle label="Trainer Approval Required" checked={ai.trainer_approval} onChange={(v) => setAi((a) => ({ ...a, trainer_approval: v }))} />
            <TextInput label="AI Usage Budget" value={ai.budget} onChange={(v) => setAi((a) => ({ ...a, budget: v }))} hint="Institute OpenAI BYOK applies when enabled" />
          </FieldGrid>
        )}

        {tab === "results" && (
          <FieldGrid>
            <Select label="Result Publication Method" value={results.publication_method} onChange={(v) => setResults((r) => ({ ...r, publication_method: v }))} options={RESULT_METHODS.map((v) => ({ value: v, label: v }))} />
            <TextInput label="Result Publication Date" type="datetime-local" value={results.publication_date} onChange={(v) => setResults((r) => ({ ...r, publication_date: v }))} />
            <Toggle label="Show Total Score" checked={results.show_score} onChange={(v) => setResults((r) => ({ ...r, show_score: v }))} />
            <Toggle label="Show Percentage" checked={results.show_percent} onChange={(v) => setResults((r) => ({ ...r, show_percent: v }))} />
            <Toggle label="Show Grade" checked={results.show_grade} onChange={(v) => setResults((r) => ({ ...r, show_grade: v }))} />
            <Toggle label="Show Pass/Fail Status" checked={results.show_pass_fail} onChange={(v) => setResults((r) => ({ ...r, show_pass_fail: v }))} />
            <Toggle label="Show Correct Answers" checked={results.show_correct} onChange={(v) => setResults((r) => ({ ...r, show_correct: v }))} />
            <Toggle label="Show Answer Explanations" checked={results.show_explanations} onChange={(v) => setResults((r) => ({ ...r, show_explanations: v }))} />
            <Toggle label="Show Skill-wise Scores" checked={results.show_skill_scores} onChange={(v) => setResults((r) => ({ ...r, show_skill_scores: v }))} />
            <Toggle label="Show Trainer Feedback" checked={results.show_trainer_feedback} onChange={(v) => setResults((r) => ({ ...r, show_trainer_feedback: v }))} />
            <Toggle label="Show AI Feedback" checked={results.show_ai_feedback} onChange={(v) => setResults((r) => ({ ...r, show_ai_feedback: v }))} />
            <Toggle label="Show Improvement Recommendations" checked={results.show_improvements} onChange={(v) => setResults((r) => ({ ...r, show_improvements: v }))} />
            <Toggle label="Show Batch Ranking" checked={results.show_ranking} onChange={(v) => setResults((r) => ({ ...r, show_ranking: v }))} />
            <Toggle label="Allow Result Download" checked={results.allow_download} onChange={(v) => setResults((r) => ({ ...r, allow_download: v }))} />
            <Toggle label="Generate Assessment Report" checked={results.generate_report} onChange={(v) => setResults((r) => ({ ...r, generate_report: v }))} />
            <Toggle label="Generate Certificate" checked={results.generate_certificate} onChange={(v) => setResults((r) => ({ ...r, generate_certificate: v }))} />
            <Toggle label="Allow Re-evaluation" checked={results.allow_reeval} onChange={(v) => setResults((r) => ({ ...r, allow_reeval: v }))} />
            <Toggle label="Notify Student on Result Publication" checked={results.notify_on_publish} onChange={(v) => setResults((r) => ({ ...r, notify_on_publish: v }))} />
          </FieldGrid>
        )}

        {tab === "placement" && (
          <FieldGrid>
            <Toggle label="Include in Placement Readiness" checked={placement.include} onChange={(v) => setPlacement((p) => ({ ...p, include: v }))} />
            <TextInput label="Placement Readiness Weightage" value={placement.weightage} onChange={(v) => setPlacement((p) => ({ ...p, weightage: v }))} />
            <TextInput label="Minimum Placement Eligibility Score" value={placement.min_score} onChange={(v) => setPlacement((p) => ({ ...p, min_score: v }))} />
            <div className="md:col-span-2"><MultiCheck label="Relevant Job Roles" options={JOB_ROLES} value={placement.job_roles} onChange={(v) => setPlacement((p) => ({ ...p, job_roles: v }))} /></div>
            <div className="md:col-span-2"><TextArea label="Mandatory Job Competencies" value={placement.competencies} onChange={(v) => setPlacement((p) => ({ ...p, competencies: v }))} /></div>
            <div className="md:col-span-2"><TextArea label="Recommended Training" value={placement.recommended_training} onChange={(v) => setPlacement((p) => ({ ...p, recommended_training: v }))} /></div>
            <Toggle label="Trainer Placement Recommendation" checked={placement.trainer_recommendation} onChange={(v) => setPlacement((p) => ({ ...p, trainer_recommendation: v }))} />
            <Toggle label="Career Analyst Review Required" checked={placement.analyst_review} onChange={(v) => setPlacement((p) => ({ ...p, analyst_review: v }))} />
          </FieldGrid>
        )}

        {tab === "notifications" && (
          <FieldGrid>
            <Toggle label="Notify Assigned Students" checked={notifications.students} onChange={(v) => setNotifications((n) => ({ ...n, students: v }))} />
            <Toggle label="Notify Assigned Trainers" checked={notifications.trainers} onChange={(v) => setNotifications((n) => ({ ...n, trainers: v }))} />
            <Toggle label="Assessment Invitation" checked={notifications.invitation} onChange={(v) => setNotifications((n) => ({ ...n, invitation: v }))} />
            <Toggle label="Assessment Reminder" checked={notifications.reminder} onChange={(v) => setNotifications((n) => ({ ...n, reminder: v }))} />
            <Toggle label="Submission Confirmation" checked={notifications.submission} onChange={(v) => setNotifications((n) => ({ ...n, submission: v }))} />
            <Toggle label="Evaluation Notification" checked={notifications.evaluation} onChange={(v) => setNotifications((n) => ({ ...n, evaluation: v }))} />
            <Toggle label="Result Notification" checked={notifications.result} onChange={(v) => setNotifications((n) => ({ ...n, result: v }))} />
            <div className="md:col-span-2"><MultiCheck label="Notification Channel" options={NOTIFY_CHANNELS} value={notifications.channels} onChange={(v) => setNotifications((n) => ({ ...n, channels: v }))} /></div>
          </FieldGrid>
        )}

        {tab === "admin" && (
          <FieldGrid>
            <TextInput label="Assessment Code / ID" value={code} onChange={setCode} hint="Persisted as assessment code" />
            <TextInput label="Assessment Version" value={admin.version} onChange={(v) => setAdmin((a) => ({ ...a, version: v }))} />
            <Select
              label="Assessment Visibility"
              value={admin.visibility}
              onChange={(v) => setAdmin((a) => ({ ...a, visibility: v }))}
              options={[
                { value: "institute", label: "Institute" },
                { value: "branch", label: "Branch" },
                { value: "course", label: "Course" },
                { value: "private", label: "Private" },
              ]}
            />
            <Select label="Status" value={status} onChange={setStatus} options={STATUSES.map((v) => ({ value: v, label: v }))} />
            <div className="md:col-span-2"><TextArea label="Internal Notes" value={admin.internal_notes} onChange={(v) => setAdmin((a) => ({ ...a, internal_notes: v }))} /></div>
            <Alert kind="info">
              Institute ID, Created/Updated/Approved/Published metadata and audit history are set automatically by the system after save.
            </Alert>
          </FieldGrid>
        )}

        <div className="mt-6 flex flex-wrap justify-between gap-2 border-t border-slate-100 pt-4">
          <ButtonLink to="/institute/assessments" variant="secondary">Cancel</ButtonLink>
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
              {save.isPending ? "Saving…" : status === "published" ? "Save & publish" : "Save assessment"}
            </Button>
          </div>
        </div>
      </Card>
    </>
  );
}
