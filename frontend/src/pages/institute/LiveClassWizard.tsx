import { useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Select, TextArea, TextInput, Toggle } from "../../components/form";
import { useToast } from "../../components/Toast";
import { Alert, Button, ButtonLink, Card, PageHeader, Spinner } from "../../components/ui";
import { errorMessage } from "../../services/api";
import { institute } from "../../services/endpoints";

function toLocalInputValue(d: Date) {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function defaultStart() {
  const d = new Date();
  d.setMinutes(0, 0, 0);
  d.setHours(d.getHours() + 1);
  return toLocalInputValue(d);
}

function defaultEnd(startLocal: string) {
  const d = startLocal ? new Date(startLocal) : new Date();
  if (Number.isNaN(d.getTime())) return defaultStart();
  d.setHours(d.getHours() + 1);
  return toLocalInputValue(d);
}

function localToIso(local: string) {
  const d = new Date(local);
  if (Number.isNaN(d.getTime())) return "";
  return d.toISOString();
}

function isoToLocalInput(iso: unknown) {
  if (!iso) return "";
  const d = new Date(String(iso));
  if (Number.isNaN(d.getTime())) return "";
  return toLocalInputValue(d);
}

type StudentRow = {
  user_id: string;
  name: string;
  email: string;
  suggested?: boolean;
  on_batch?: boolean;
  on_course?: boolean;
};

export function LiveClassWizard({ editId }: { editId?: string } = {}) {
  const toast = useToast();
  const nav = useNavigate();
  const hydratedRef = useRef(false);
  const skipCourseResetRef = useRef(Boolean(editId));

  const [courseId, setCourseId] = useState("");
  const [batchId, setBatchId] = useState("");
  const [trainerId, setTrainerId] = useState("");
  const [title, setTitle] = useState("");
  const [startsAt, setStartsAt] = useState(defaultStart);
  const [endsAt, setEndsAt] = useState(() => defaultEnd(defaultStart()));
  const [meetingMode, setMeetingMode] = useState("online");
  const [joinUrl, setJoinUrl] = useState("");
  const [createZoom, setCreateZoom] = useState(true);
  const [agenda, setAgenda] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [enrollStudents, setEnrollStudents] = useState(true);
  const [showAllStudents, setShowAllStudents] = useState(false);

  const liveQ = useQuery({
    queryKey: ["campus", "live-class", editId],
    queryFn: async () => {
      try {
        return await institute.campus.getLiveClass(String(editId));
      } catch {
        const { items } = await institute.campus.liveClasses();
        const found = items.find((r) => String(r.id) === editId);
        if (!found) throw new Error("Live class not found.");
        return found;
      }
    },
    enabled: Boolean(editId),
  });

  const coursesQ = useQuery({
    queryKey: ["campus", "courses"],
    queryFn: () => institute.campus.courses(),
  });
  const trainersQ = useQuery({
    queryKey: ["campus", "trainers"],
    queryFn: () => institute.campus.trainers(),
  });
  const batchesQ = useQuery({
    queryKey: ["campus", "batches", courseId],
    queryFn: () => institute.campus.batches(courseId),
    enabled: Boolean(courseId),
  });
  const studentsQ = useQuery({
    queryKey: ["campus", "course-students", courseId, batchId],
    queryFn: () => institute.campus.courseStudents({
      course_id: courseId || undefined,
      batch_id: batchId || undefined,
    }),
    enabled: Boolean(courseId),
  });
  const zoomQ = useQuery({
    queryKey: ["campus", "zoom"],
    queryFn: () => institute.campus.zoom(),
  });

  const courses = coursesQ.data?.items || [];
  const trainers = trainersQ.data?.items || [];
  const batches = batchesQ.data?.items || [];
  const students = (studentsQ.data?.items || []) as StudentRow[];
  const zoomEnabled = Boolean(zoomQ.data?.enabled);

  const visibleStudents = useMemo(() => {
    if (showAllStudents) return students;
    const suggested = students.filter((s) => s.suggested || s.on_batch || s.on_course);
    return suggested.length ? suggested : students;
  }, [students, showAllStudents]);

  useEffect(() => {
    if (!editId || !liveQ.data || hydratedRef.current) return;
    const row = liveQ.data;
    hydratedRef.current = true;
    skipCourseResetRef.current = true;
    if (row.course_id) setCourseId(String(row.course_id));
    if (row.batch_id) setBatchId(String(row.batch_id));
    if (row.trainer_id) setTrainerId(String(row.trainer_id));
    setTitle(String(row.title || ""));
    const startLocal = isoToLocalInput(row.starts_at);
    const endLocal = isoToLocalInput(row.ends_at);
    if (startLocal) setStartsAt(startLocal);
    if (endLocal) setEndsAt(endLocal);
    setMeetingMode(String(row.meeting_mode || "online"));
    setJoinUrl(String(row.join_url || ""));
    setAgenda(String(row.agenda || ""));
    const invitees = Array.isArray(row.invitee_user_ids) ? row.invitee_user_ids.map(String) : [];
    if (invitees.length) {
      setSelected(invitees);
      setShowAllStudents(true);
    }
    setCreateZoom(false);
  }, [editId, liveQ.data]);

  useEffect(() => {
    if (skipCourseResetRef.current) {
      skipCourseResetRef.current = false;
      return;
    }
    setBatchId("");
    setSelected([]);
  }, [courseId]);

  useEffect(() => {
    if (editId || !courseId || !students.length) return;
    const defaults = students
      .filter((s) => s.on_batch || s.suggested)
      .map((s) => s.user_id);
    if (defaults.length) {
      setSelected(defaults);
    }
  }, [editId, courseId, batchId, studentsQ.dataUpdatedAt]);

  useEffect(() => {
    if (editId) return;
    const course = courses.find((c) => String(c.id) === courseId);
    if (!course) return;
    if (!title.trim() || title.startsWith("Live · ")) {
      setTitle(`Live · ${String(course.title || "Course")}`);
    }
  }, [editId, courseId]);

  const toggleStudent = (userId: string) => {
    setSelected((prev) => (prev.includes(userId) ? prev.filter((id) => id !== userId) : [...prev, userId]));
  };

  const selectSuggested = () => {
    setSelected(students.filter((s) => s.suggested || s.on_batch || s.on_course).map((s) => s.user_id));
  };

  const selectVisible = () => {
    setSelected(visibleStudents.map((s) => s.user_id));
  };

  const save = useMutation({
    mutationFn: () => {
      if (!courseId) throw new Error("Select a course.");
      if (!title.trim()) throw new Error("Title is required.");
      if (!startsAt) throw new Error("Start date and time is required.");
      if (!selected.length) throw new Error("Add at least one student.");
      const startIso = localToIso(startsAt);
      const endIso = endsAt ? localToIso(endsAt) : "";
      if (!startIso) throw new Error("Invalid start time.");
      if (endIso && new Date(endIso) <= new Date(startIso)) {
        throw new Error("End time must be after start time.");
      }
      const body = {
        title: title.trim(),
        course_id: courseId,
        batch_id: batchId || undefined,
        trainer_id: trainerId || undefined,
        starts_at: startIso,
        ends_at: endIso || undefined,
        meeting_mode: meetingMode,
        join_url: joinUrl.trim() || undefined,
        create_zoom: !editId && createZoom && !joinUrl.trim() && meetingMode !== "offline",
        agenda: agenda.trim(),
        invitee_user_ids: selected,
        enroll_students: Boolean(batchId) && enrollStudents,
      };
      return institute.campus.saveLiveClass(body, editId);
    },
    onSuccess: () => {
      toast.success(editId ? "Live class updated." : "Live class scheduled.");
      nav("/institute/live-classes");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });

  const canSave = Boolean(courseId && title.trim() && startsAt && selected.length);

  if (editId && liveQ.isLoading) return <Spinner />;
  if (editId && liveQ.error) return <Alert kind="error">{errorMessage(liveQ.error)}</Alert>;

  return (
    <>
      <PageHeader
        title={editId ? "Edit live class" : "Schedule live class"}
        description="Pick a course, set the schedule, and invite students from that course."
        actions={<ButtonLink to="/institute/live-classes" variant="secondary">Cancel</ButtonLink>}
      />

      <div className="space-y-4">
        <Card>
          <h2 className="mb-4 text-sm font-semibold text-slate-800">Course & session</h2>
          <div className="grid gap-4 md:grid-cols-2">
            <Select
              label="Course *"
              value={courseId}
              onChange={setCourseId}
              options={[
                { value: "", label: coursesQ.isLoading ? "Loading courses…" : "Select course" },
                ...courses.map((c) => ({ value: String(c.id), label: String(c.title || c.id) })),
              ]}
            />
            <Select
              label="Batch"
              value={batchId}
              onChange={setBatchId}
              options={[
                { value: "", label: !courseId ? "Select a course first" : batchesQ.isLoading ? "Loading…" : "Optional batch" },
                ...batches.map((b) => ({ value: String(b.id), label: String(b.name || b.id) })),
              ]}
            />
            <Select
              label="Trainer"
              value={trainerId}
              onChange={setTrainerId}
              options={[
                { value: "", label: "Optional trainer" },
                ...trainers.map((t) => ({
                  value: String(t.id),
                  label: `${String(t.name || "Trainer")}${t.title ? ` — ${String(t.title)}` : ""}`,
                })),
              ]}
            />
            <TextInput label="Session title *" value={title} onChange={setTitle} />
            <TextInput
              label="Starts at *"
              type="datetime-local"
              value={startsAt}
              onChange={(v) => {
                setStartsAt(v);
                if (!endsAt || new Date(endsAt) <= new Date(v)) setEndsAt(defaultEnd(v));
              }}
            />
            <TextInput label="Ends at" type="datetime-local" value={endsAt} onChange={setEndsAt} />
            <Select
              label="Meeting mode"
              value={meetingMode}
              onChange={setMeetingMode}
              options={[
                { value: "online", label: "Online" },
                { value: "offline", label: "Offline" },
                { value: "hybrid", label: "Hybrid" },
              ]}
            />
            <TextInput
              label="Join URL (optional)"
              value={joinUrl}
              onChange={setJoinUrl}
              hint={meetingMode === "offline" ? "Not required for offline sessions" : "Leave empty to create Zoom if configured"}
            />
            <div className="md:col-span-2">
              <TextArea label="Agenda / notes" value={agenda} onChange={setAgenda} />
            </div>
            {meetingMode !== "offline" && (
              <div className="md:col-span-2 space-y-2">
                <Toggle
                  label="Create Zoom meeting when join URL is empty"
                  checked={createZoom}
                  onChange={setCreateZoom}
                />
                {!zoomEnabled && createZoom && !joinUrl.trim() && (
                  <Alert kind="warning">
                    Zoom is not configured.{" "}
                    <Link className="font-medium underline" to="/institute/settings?section=zoom">
                      Add Zoom credentials in Settings
                    </Link>{" "}
                    or paste a join URL.
                  </Alert>
                )}
              </div>
            )}
            {batchId && (
              <div className="md:col-span-2">
                <Toggle
                  label="Enroll invited students into the selected batch"
                  checked={enrollStudents}
                  onChange={setEnrollStudents}
                />
              </div>
            )}
          </div>
        </Card>

        <Card>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-800">Students *</h2>
              <p className="text-xs text-slate-500">
                {courseId
                  ? "Suggested students are linked to this course or batch. You can also add other campus students."
                  : "Select a course to load students."}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="secondary" disabled={!courseId || !students.length} onClick={selectSuggested}>
                Select course students
              </Button>
              <Button type="button" variant="secondary" disabled={!visibleStudents.length} onClick={selectVisible}>
                Select all shown
              </Button>
              <Button type="button" variant="secondary" disabled={!selected.length} onClick={() => setSelected([])}>
                Clear
              </Button>
            </div>
          </div>

          {!courseId ? (
            <p className="text-sm text-slate-500">Choose a course first.</p>
          ) : studentsQ.isLoading ? (
            <Spinner />
          ) : !students.length ? (
            <Alert kind="warning">
              No campus students yet.{" "}
              <Link className="font-medium underline" to="/institute/students">
                Add students
              </Link>{" "}
              then invite them here.
            </Alert>
          ) : (
            <>
              <div className="mb-3 flex flex-wrap items-center gap-3 text-sm text-slate-600">
                <span>{selected.length} selected</span>
                <Toggle label="Show all campus students" checked={showAllStudents} onChange={setShowAllStudents} />
              </div>
              <ul className="max-h-80 space-y-1 overflow-y-auto rounded-lg border border-slate-200 p-2">
                {visibleStudents.map((s) => {
                  const on = selected.includes(s.user_id);
                  return (
                    <li key={s.user_id}>
                      <button
                        type="button"
                        onClick={() => toggleStudent(s.user_id)}
                        className={`flex w-full items-center justify-between gap-3 rounded-md px-3 py-2 text-left text-sm ${
                          on ? "bg-sky-50 text-sky-900 ring-1 ring-sky-200" : "hover:bg-slate-50"
                        }`}
                      >
                        <span>
                          <span className="font-medium">{s.name}</span>
                          {s.email ? <span className="ml-2 text-xs text-slate-500">{s.email}</span> : null}
                          {(s.suggested || s.on_batch) && (
                            <span className="ml-2 rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide text-emerald-700">
                              {s.on_batch ? "In batch" : "On course"}
                            </span>
                          )}
                        </span>
                        <span className="text-xs font-medium">{on ? "Added" : "Add"}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </>
          )}
        </Card>

        <div className="flex flex-wrap justify-end gap-2">
          <ButtonLink to="/institute/live-classes" variant="secondary">Cancel</ButtonLink>
          <Button type="button" disabled={!canSave || save.isPending} onClick={() => save.mutate()}>
            {save.isPending ? (editId ? "Saving…" : "Scheduling…") : editId ? "Save changes" : "Schedule live class"}
          </Button>
        </div>
      </div>
    </>
  );
}
