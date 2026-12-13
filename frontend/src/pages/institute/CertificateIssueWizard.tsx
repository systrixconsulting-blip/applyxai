import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Select, TextArea, TextInput, Toggle } from "../../components/form";
import { useToast } from "../../components/Toast";
import { Alert, Button, ButtonLink, Card, PageHeader } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";

type StudentOpt = { user_id: string; name: string; email: string };

export function CertificateIssueWizard() {
  const toast = useToast();
  const nav = useNavigate();

  const templatesQ = useQuery({
    queryKey: ["campus", "certificate-templates"],
    queryFn: () => institute.campus.certificateTemplates(),
  });
  const coursesQ = useQuery({
    queryKey: ["campus", "courses"],
    queryFn: () => institute.campus.courses(),
  });
  const trainersQ = useQuery({
    queryKey: ["campus", "trainers"],
    queryFn: () => institute.campus.trainers(),
  });
  const studentsQ = useQuery({
    queryKey: ["campus", "course-students"],
    queryFn: () => institute.campus.courseStudents({}),
  });

  const templates = templatesQ.data?.items || [];
  const courses = coursesQ.data?.items || [];
  const trainers = trainersQ.data?.items || [];
  const students = (studentsQ.data?.items || []) as StudentOpt[];

  const defaultTemplateId = useMemo(() => {
    const d = templates.find((t) => t.is_default) || templates[0];
    return d ? String(d.id) : "";
  }, [templates]);

  const [templateId, setTemplateId] = useState("");
  const [userId, setUserId] = useState("");
  const [studentName, setStudentName] = useState("");
  const [courseId, setCourseId] = useState("");
  const [courseTitle, setCourseTitle] = useState("");
  const [batchName, setBatchName] = useState("");
  const [trainerName, setTrainerName] = useState("");
  const [certificateNumber, setCertificateNumber] = useState("");
  const [grade, setGrade] = useState("");
  const [scorePercent, setScorePercent] = useState("");
  const [completionDate, setCompletionDate] = useState("");
  const [issuedAt, setIssuedAt] = useState("");
  const [validity, setValidity] = useState("Lifetime");
  const [durationText, setDurationText] = useState("");
  const [skillsText, setSkillsText] = useState("");
  const [remarks, setRemarks] = useState("");
  const [notifyStudent, setNotifyStudent] = useState(true);

  const batchesQ = useQuery({
    queryKey: ["campus", "batches", courseId],
    queryFn: () => institute.campus.batches(courseId),
    enabled: Boolean(courseId),
  });
  const batches = batchesQ.data?.items || [];

  useEffect(() => {
    if (!templateId && defaultTemplateId) setTemplateId(defaultTemplateId);
  }, [defaultTemplateId, templateId]);

  useEffect(() => {
    const s = students.find((x) => x.user_id === userId);
    if (s && (!studentName || studentName === s.name || !studentName.trim())) {
      setStudentName(s.name || s.email || "");
    }
  }, [userId, students]);

  useEffect(() => {
    const c = courses.find((x) => String(x.id) === courseId);
    if (c) setCourseTitle(String(c.title || ""));
  }, [courseId, courses]);

  const selectedTemplate = templates.find((t) => String(t.id) === templateId);

  const save = useMutation({
    mutationFn: () => {
      if (!userId) throw new Error("Select a student.");
      if (!courseTitle.trim() && !courseId) throw new Error("Select a course or enter a course title.");
      if (!studentName.trim()) throw new Error("Student name is required.");
      return institute.campus.issueCertificate({
        template_id: templateId || undefined,
        user_id: userId,
        student_name: studentName.trim(),
        course_id: courseId || undefined,
        course_title: courseTitle.trim(),
        batch_name: batchName,
        trainer_name: trainerName,
        certificate_number: certificateNumber.trim() || undefined,
        grade,
        score_percent: Number(scorePercent) || 0,
        completion_date: completionDate,
        issued_at: issuedAt ? new Date(issuedAt).toISOString() : undefined,
        validity,
        duration_text: durationText,
        skills_text: skillsText,
        remarks,
        notify_student: notifyStudent,
        details: {
          template_name: selectedTemplate ? String(selectedTemplate.name || "") : "",
        },
      });
    },
    onSuccess: () => {
      toast.success("Certificate issued.");
      nav("/institute/certificates");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  return (
    <>
      <PageHeader
        title="Issue certificate"
        description="Choose a template, student, and course details. PDF is generated with QR verification."
        actions={
          <div className="flex flex-wrap gap-2">
            <ButtonLink to="/institute/settings?section=certificates" variant="secondary">
              Template settings
            </ButtonLink>
            <ButtonLink to="/institute/certificates" variant="secondary">Cancel</ButtonLink>
          </div>
        }
      />

      <div className="space-y-4">
        <Card>
          <h2 className="mb-4 text-sm font-semibold text-slate-800">Template & recipient</h2>
          <div className="grid gap-4 md:grid-cols-2">
            <Select
              label="Certificate template *"
              value={templateId}
              onChange={setTemplateId}
              options={[
                { value: "", label: templatesQ.isLoading ? "Loading…" : "Select template" },
                ...templates.map((t) => ({
                  value: String(t.id),
                  label: `${String(t.name)}${t.is_default ? " (default)" : ""}`,
                })),
              ]}
            />
            <div className="flex items-end">
              <p className="text-xs text-slate-500">
                Manage layouts in{" "}
                <Link className="font-medium text-sky-700 hover:underline" to="/institute/settings?section=certificates">
                  Settings → Certificates
                </Link>
                .
              </p>
            </div>
            <Select
              label="Student *"
              value={userId}
              onChange={setUserId}
              options={[
                { value: "", label: studentsQ.isLoading ? "Loading students…" : "Select student" },
                ...students.map((s) => ({
                  value: s.user_id,
                  label: `${s.name || "Student"}${s.email ? ` · ${s.email}` : ""}`,
                })),
              ]}
            />
            <TextInput label="Student name on certificate *" value={studentName} onChange={setStudentName} />
            <Select
              label="Course"
              value={courseId}
              onChange={(v) => {
                setCourseId(v);
                setBatchName("");
              }}
              options={[
                { value: "", label: "Optional course catalogue link" },
                ...courses.map((c) => ({ value: String(c.id), label: String(c.title || c.id) })),
              ]}
            />
            <TextInput label="Course title on certificate *" value={courseTitle} onChange={setCourseTitle} />
            <Select
              label="Batch"
              value={batchName}
              onChange={setBatchName}
              options={[
                { value: "", label: courseId ? "Optional batch" : "Select course for batches" },
                ...batches.map((b) => ({ value: String(b.name || b.id), label: String(b.name || b.id) })),
              ]}
            />
            <Select
              label="Trainer / mentor"
              value={trainerName}
              onChange={setTrainerName}
              options={[
                { value: "", label: "Optional" },
                ...trainers.map((t) => ({ value: String(t.name || t.id), label: String(t.name || t.id) })),
              ]}
            />
          </div>
          {!students.length && !studentsQ.isLoading ? (
            <div className="mt-3">
              <Alert kind="warning">
                No campus students found.{" "}
                <Link className="font-medium underline" to="/institute/students">Add students</Link> first.
              </Alert>
            </div>
          ) : null}
        </Card>

        <Card>
          <h2 className="mb-4 text-sm font-semibold text-slate-800">Certificate details</h2>
          <div className="grid gap-4 md:grid-cols-2">
            <TextInput label="Certificate number" value={certificateNumber} onChange={setCertificateNumber} hint="Leave blank to auto-generate" />
            <TextInput label="Grade / result" value={grade} onChange={setGrade} hint="e.g. A+, Distinction, Pass" />
            <TextInput label="Score %" value={scorePercent} onChange={setScorePercent} />
            <TextInput label="Completion date" type="date" value={completionDate} onChange={setCompletionDate} />
            <TextInput label="Issue date / time" type="datetime-local" value={issuedAt} onChange={setIssuedAt} />
            <TextInput label="Validity" value={validity} onChange={setValidity} hint="e.g. Lifetime, 2 years" />
            <TextInput label="Course duration" value={durationText} onChange={setDurationText} hint="e.g. 6 months" />
            <TextInput label="Skills / competencies" value={skillsText} onChange={setSkillsText} />
            <div className="md:col-span-2">
              <TextArea label="Remarks / achievements" value={remarks} onChange={setRemarks} />
            </div>
            <Toggle label="Notify student" checked={notifyStudent} onChange={setNotifyStudent} />
          </div>
        </Card>

        {selectedTemplate ? (
          <Card>
            <h2 className="mb-2 text-sm font-semibold text-slate-800">Template preview</h2>
            <p className="text-sm text-slate-700">{String(selectedTemplate.title_line || "Certificate of Completion")}</p>
            <p className="mt-1 text-xs text-slate-500">
              Signatory: {String(selectedTemplate.signatory_name || "—")}
              {selectedTemplate.signatory_title ? ` · ${String(selectedTemplate.signatory_title)}` : ""}
            </p>
            {selectedTemplate.body_html ? (
              <p className="mt-2 text-sm text-slate-600">{String(selectedTemplate.body_html).slice(0, 220)}</p>
            ) : null}
          </Card>
        ) : null}

        <div className="flex flex-wrap justify-end gap-2">
          <ButtonLink to="/institute/certificates" variant="secondary">Cancel</ButtonLink>
          <Button
            type="button"
            disabled={save.isPending || !userId || !studentName.trim() || !courseTitle.trim()}
            onClick={() => save.mutate()}
          >
            {save.isPending ? "Issuing…" : "Issue certificate"}
          </Button>
        </div>
      </div>
    </>
  );
}
