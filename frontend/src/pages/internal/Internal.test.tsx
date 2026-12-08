import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../../components/Toast";
import type { User } from "../../types";
import { InternalCandidatePage } from "./CandidateDetail";
import { InternalMessagesPage } from "./Chat";
import { InternalExecutionsPage } from "./Executions";
import { InternalCandidatesPage, InternalDashboardPage } from "./Pages";
import { InternalPreparationsPage } from "./Reviews";

const agent: User = {
  id: "a1", email: "agent@example.com", first_name: "Asha", last_name: "Rao", is_verified: true, is_admin: false,
  created_at: "2026-10-01T00:00:00+00:00", last_login_at: null, workspace: "internal_agent", staff_role: "internal_agent",
};
const staffMe = { workspace: "internal_agent", role: "internal_agent", permissions: ["candidates.assigned.read", "orders.read"] };

const priya = {
  id: "c1", email: "priya@example.com", first_name: "Priya", last_name: "Nair", assignment_scope: "placement",
  is_active: true, last_login_at: "2026-12-02T10:00:00+00:00", joined_at: "2026-10-01T00:00:00+00:00",
  assigned_at: "2026-11-01T00:00:00+00:00", assignment_ends_at: null, headline: "Backend engineer", current_title: "Engineer",
  current_company: "Acme", experience_years: 4, skills: ["Python", "SQL"], preferred_roles: ["Backend"], preferred_locations: ["Pune"],
};
const ravi = { ...priya, id: "c2", email: "ravi@example.com", first_name: "Ravi", last_name: "Kumar", assignment_scope: "support", headline: "Designer", skills: ["Figma"] };

const review = {
  id: "p1", status: "agent_review_pending", version: 3, job_id: "j1", validation_status: "ready",
  candidate_approval_status: "approved", agent_approval_status: "none", submitted: false,
  job_title: "Backend Engineer", job_company: "Globex", candidate_email: "priya@example.com", candidate_name: "Priya Nair",
  candidate_user_id: "c1", updated_at: "2026-12-03T08:00:00+00:00",
  assessment: {
    decision_support: "Strong fit for the role.",
    items: [{ dimension: "skills", requirement: "Python", candidate_information: "Python, SQL", result: "Meets", missing_information: "", explanation: "Listed on resume.", manual_verification: false }],
  },
  answers: [{ key: "q1", question: "Notice period?", answer: "30 days", required: true, answer_type: "text", verification_status: "confirmed" }],
  original_resume: { id: "r1", name: "Main", filename: "main.pdf", preview: "Original text" },
  customized_resume: { comparison: "Added Python keywords." },
  approvals: [], versions: [], unsupported: [],
};
const decided = { ...review, id: "p2", status: "agent_approved", job_title: "Data Analyst", job_company: "Initech" };

const waiting = {
  id: "e1", status: "human_intervention_required", mode: "mock", employer_name: "Globex", job_title: "Backend Engineer",
  submitted: false, outcome_uncertain: false, confirmation_ref: "", version: 3, candidate_user_id: "c1",
  candidate_email: "priya@example.com", candidate_name: "Priya Nair", created_at: "2026-12-03T07:00:00+00:00", updated_at: "2026-12-03T08:00:00+00:00",
  events: [{ from_status: "executing", to_status: "human_intervention_required", reason: "captcha", actor_type: "system" }],
};
const done = { ...waiting, id: "e2", status: "submitted", submitted: true, job_title: "Data Analyst", employer_name: "Initech", events: [] };


const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });
type Handler = unknown | ((init?: RequestInit, url?: string) => unknown);

function mockApi(routes: Record<string, Handler>) {
  const calls: { key: string; url: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
    calls.push({ key, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (!(key in routes)) throw new Error(`unexpected request: ${key}`);
    const value = routes[key];
    return ok(typeof value === "function" ? (value as (i?: RequestInit, u?: string) => unknown)(init, url) : value);
  }));
  return calls;
}

function renderAt(path: string, routes: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}><ToastProvider><Routes>{routes}</Routes></ToastProvider></MemoryRouter>
    </QueryClientProvider>,
  );
}

const base = {
  "GET /api/auth/me": { user: agent },
  "GET /api/staff/me": staffMe,
  "GET /api/staff/candidates": { items: [priya, ravi] },
  "GET /api/staff/application-preparations": { items: [review, decided] },
  "GET /api/staff/application-executions": { items: [waiting, done] },
};

afterEach(() => vi.unstubAllGlobals());

describe("internal agent workspace", () => {
  it("shows what needs the agent on the dashboard", async () => {
    mockApi(base);
    renderAt("/internal", <Route path="/internal" element={<InternalDashboardPage />} />);
    expect(await screen.findByText("Welcome back, Asha")).toBeInTheDocument();
    expect(await screen.findByText("Awaiting your review")).toBeInTheDocument();
    expect(screen.getByText("Needs your review")).toBeInTheDocument();
    const links = screen.getAllByRole("link", { name: /Backend Engineer · Globex/ }).map((a) => a.getAttribute("href"));
    expect(links).toContain("/internal/preparations?id=p1");
    expect(links).toContain("/internal/executions?id=e1");
    expect(screen.getByText("Internal agent")).toBeInTheDocument();
    const people = screen.getAllByRole("link", { name: /Priya Nair/ }).map((a) => a.getAttribute("href"));
    expect(people).toContain("/internal/candidates/c1");
  });

  it("searches assigned candidates and shows their open work", async () => {
    mockApi(base);
    renderAt("/internal/candidates", <Route path="/internal/candidates" element={<InternalCandidatesPage />} />);
    expect(await screen.findByText("priya@example.com")).toBeInTheDocument();
    expect(screen.getByText("ravi@example.com")).toBeInTheDocument();
    expect(screen.getByText("1 to review")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Search"), "figma");
    expect(screen.queryByText("priya@example.com")).not.toBeInTheDocument();
    expect(screen.getByText("ravi@example.com")).toBeInTheDocument();
  });

  it("counts a newly authorized run as running, not as nothing open", async () => {
    const authorized = { ...done, id: "e3", status: "authorized", submitted: false, job_title: "Figma Designer", candidate_user_id: "c2" };
    mockApi({
      ...base,
      "GET /api/staff/application-executions": { items: [waiting, authorized] },
    });
    renderAt("/internal/candidates", <Route path="/internal/candidates" element={<InternalCandidatesPage />} />);
    expect((await screen.findAllByText("1 running")).length).toBeGreaterThanOrEqual(2);
    expect(screen.queryByText("Nothing open")).not.toBeInTheDocument();
  });

  it("approves a package against the version the agent read", async () => {
    const calls = mockApi({
      ...base,
      "GET /api/staff/application-preparations/p1": review,
      "GET /api/staff/application-preparations/p1/events": { items: [] },
      "POST /api/staff/application-preparations/p1/decision": { ...review, status: "agent_approved" },
    });
    renderAt("/internal/preparations?id=p1", <Route path="/internal/preparations" element={<InternalPreparationsPage />} />);
    expect(await screen.findByText("Strong fit for the role.")).toBeInTheDocument();
    expect(screen.getAllByText("Not submitted").length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole("button", { name: /Approve this version/ }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent(/does not send anything to an employer/);
    await userEvent.click(within(dialog).getByRole("button", { name: "Approve" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/staff/application-preparations/p1/decision")).toBe(true));
    expect(calls.find((c) => c.key === "POST /api/staff/application-preparations/p1/decision")?.body)
      .toMatchObject({ decision: "approve", expected_version: 3 });
  });

  it("shows the five application stages and takes the portal login the agent still owes", async () => {
    const stage = (key: string, label: string, number: number, state: string, detail: string) => ({ key, label, number, state, detail });
    const withStages = {
      ...review,
      candidate_user_id: "c1",
      customized_document: {
        id: "r-custom",
        name: "Resume updated for Acme",
        filename: "resume-updated.pdf",
        sha256: "abc",
        text: "Resume body",
        download_path: "/api/staff/application-preparations/p1/documents/r-custom",
      },
      pipeline: {
        stages: [
          stage("searched", "Searched", 1, "done", "Found on linkedin"),
          stage("verified", "Verified", 2, "done", "Genuine · trust 88/100"),
          stage("matched", "Matched", 3, "done", "82% match with the brief"),
          stage("resume", "Resume ready", 4, "done", "Resume tailored to this job"),
          stage("applied", "Apply", 5, "attention", "Add the candidate's careers.acme.example login."),
        ],
        apply_url: "https://careers.acme.example/apply",
        register_url: "https://careers.acme.example/signup",
        credentials: { kind: "portal_task", site: "careers.acme.example", task_id: "t1", blocking: true },
        submitted: false,
        manual_only: false,
      },
    };
    const calls = mockApi({
      ...base,
      "GET /api/staff/application-preparations/p1": withStages,
      "GET /api/staff/application-preparations/p1/events": { items: [] },
      "POST /api/internal/portals/tasks/t1/complete": { id: "t1", status: "created", username: "me@x.com", resumed: [{ job_id: "j", outcome: "applied", message: "" }] },
    });
    renderAt("/internal/preparations?id=p1", <Route path="/internal/preparations" element={<InternalPreparationsPage />} />);
    const stages = await screen.findByRole("list", { name: "Application stages" });
    expect(within(stages).getAllByRole("listitem")).toHaveLength(5);
    expect(within(stages).getByText("Resume ready")).toBeInTheDocument();
    expect(within(stages).getByText("Apply")).toBeInTheDocument();
    expect(within(stages).queryByText(/^Applied$/)).not.toBeInTheDocument();
    expect(screen.getByText("Not applied yet")).toBeInTheDocument();
    expect(within(stages).getByText("Needs you")).toBeInTheDocument();
    expect(within(stages).getByRole("link", { name: /Download resume/ })).toHaveAttribute(
      "href",
      "/api/staff/application-preparations/p1/documents/r-custom",
    );
    expect(within(stages).getByRole("link", { name: /Open site to register/ })).toHaveAttribute("href", "https://careers.acme.example/signup");
    await userEvent.type(screen.getByLabelText("Username or email"), "me@x.com");
    await userEvent.type(screen.getByLabelText("Password"), "secret-pass");
    await userEvent.click(screen.getByRole("button", { name: "Save login" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/internal/portals/tasks/t1/complete")).toBe(true));
    expect(calls.find((c) => c.key.endsWith("/complete"))?.body).toMatchObject({ username: "me@x.com", password: "secret-pass" });
  });

  it("will not request corrections without a note for the candidate", async () => {
    const calls = mockApi({
      ...base,
      "GET /api/staff/application-preparations/p1": review,
      "GET /api/staff/application-preparations/p1/events": { items: [] },
      "POST /api/staff/application-preparations/p1/decision": { ...review, status: "agent_changes_requested" },
    });
    renderAt("/internal/preparations?id=p1", <Route path="/internal/preparations" element={<InternalPreparationsPage />} />);
    const request = await screen.findByRole("button", { name: /Request corrections/ });
    expect(request).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Note for the candidate"), "Add the Kafka project.");
    expect(request).toBeEnabled();
    await userEvent.click(request);
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Request corrections" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key.endsWith("/decision"))).toBe(true));
    expect(calls.find((c) => c.key.endsWith("/decision"))?.body).toMatchObject({ decision: "changes", note: "Add the Kafka project." });
  });

  it("shows no decision form for a package that is already decided", async () => {
    mockApi({
      ...base,
      "GET /api/staff/application-preparations/p2": decided,
      "GET /api/staff/application-preparations/p2/events": { items: [] },
    });
    renderAt("/internal/preparations?id=p2", <Route path="/internal/preparations" element={<InternalPreparationsPage />} />);
    expect(await screen.findByText(/there is nothing to decide right now/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Approve this version/ })).not.toBeInTheDocument();
  });

  it("lets the agent finish a paused run, and cancel only after confirming", async () => {
    const calls = mockApi({
      ...base,
      "POST /api/staff/application-executions/e1/interventions": { ...waiting, status: "executing" },
      "POST /api/staff/application-executions/e1/cancel": { ...waiting, status: "cancelled" },
    });
    renderAt("/internal/executions", <Route path="/internal/executions" element={<InternalExecutionsPage />} />);
    expect(await screen.findByText("Needs a person", { selector: "span" })).toBeInTheDocument();
    // Finished runs are hidden under the default Active filter.
    expect(screen.queryByText("Initech")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /Mark done/ }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Mark done" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key.endsWith("/e1/interventions"))).toBe(true));
    expect(calls.find((c) => c.key.endsWith("/e1/interventions"))?.body).toEqual({ resolution: "human_confirmed" });

    await userEvent.click(screen.getByRole("button", { name: /^Cancel$/ }));
    expect(calls.some((c) => c.key.endsWith("/cancel"))).toBe(false);
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Cancel run" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key.endsWith("/e1/cancel"))).toBe(true));
  });

  it("lists every candidate with their own runs underneath in one list, with Approve & Run on each", async () => {
    const calls = mockApi({
      ...base,
      "GET /api/staff/application-executions": { items: [waiting, { ...waiting, id: "e3", candidate_user_id: "c2", candidate_email: "ravi@example.com", candidate_name: "Ravi Kumar", job_title: "Data Engineer" }] },
      "POST /api/staff/candidates/c2/brief/approve-and-run": { status: "completed", sources: [], jobs_found: 3, scanned: 3, matched: 1, prepared: 0 },
    });
    renderAt("/internal/executions", <Route path="/internal/executions" element={<InternalExecutionsPage />} />);
    expect(await screen.findByText("Data Engineer")).toBeInTheDocument();
    expect(screen.getByText("Backend Engineer")).toBeInTheDocument();
    expect(screen.getByText("Priya Nair")).toBeInTheDocument();
    expect(screen.getByText("Ravi Kumar")).toBeInTheDocument();
    const approve = screen.getAllByRole("button", { name: /Approve & Run/ });
    expect(approve).toHaveLength(2);
    await userEvent.type(screen.getByLabelText("Search"), "ravi");
    expect(screen.queryByText("Backend Engineer")).not.toBeInTheDocument();
    expect(screen.getByText("Data Engineer")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Approve & Run/ }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/staff/candidates/c2/brief/approve-and-run")).toBe(true));
  });
  it("shows a candidate's profile and their relevant jobs, and refreshes the scores", async () => {
    const jobsPage = {
      items: [{
        id: "j1", title: "Backend Engineer", company: "Globex", location: "Pune, India", source: "linkedin",
        job_url: "https://example.com/job", discovered_at: "2026-12-03T08:00:00+00:00", score: 82, application_status: null,
        verification: null, removed: false,
      }],
      total: 1, page: 1, page_size: 1, counts: { genuine: 1, doubt: 0, blocked: 0 }, ai_pending: 0,
      scope: "relevant", scope_counts: { relevant: 1, all: 5, removed: 0 }, sources: [{ key: "linkedin", count: 1 }],
      relevant_min_score: 60, unrelated: 4,
    };
    const calls = mockApi({
      ...base,
      "GET /api/staff/candidates/c1": priya,
      "GET /api/staff/candidates/c1/jobs": jobsPage,
      "POST /api/staff/candidates/c1/matches/refresh": { refreshed: 1, items: [] },
    });
    renderAt("/internal/candidates/c1", <Route path="/internal/candidates/:id" element={<InternalCandidatePage />} />);
    expect(await screen.findByText("Priya Nair")).toBeInTheDocument();
    expect(screen.getByText("Python")).toBeInTheDocument();
    // The overview counts relevant jobs and links into the single Jobs tab.
    expect(screen.getByText("Relevant jobs")).toBeInTheDocument();
    await userEvent.click(await screen.findByRole("button", { name: /open Jobs/ }));
    expect(await screen.findByText("Backend Engineer")).toBeInTheDocument();
    expect(screen.getByText("82")).toBeInTheDocument();
    await userEvent.click(screen.getAllByRole("button", { name: /Refresh scores/ })[0]!);
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/staff/candidates/c1/matches/refresh")).toBe(true));
  });

  it("sends the application-outcome filter to the Jobs list", async () => {
    const jobsPage = {
      items: [{
        id: "j1", title: "Backend Engineer", company: "Globex", location: "Pune, India", source: "linkedin",
        job_url: "https://example.com/job", discovered_at: "2026-12-03T08:00:00+00:00", score: 82,
        application_status: "applied", verification: null, removed: false,
      }],
      total: 1, page: 1, page_size: 25, counts: { genuine: 1, doubt: 0, blocked: 0 }, ai_pending: 0,
      scope: "relevant", scope_counts: { relevant: 1, all: 1, removed: 0 }, sources: [], relevant_min_score: 60, unrelated: 0,
    };
    const calls = mockApi({
      ...base,
      "GET /api/staff/candidates/c1": priya,
      "GET /api/staff/candidates/c1/jobs": jobsPage,
    });
    renderAt("/internal/candidates/c1?tab=jobs", <Route path="/internal/candidates/:id" element={<InternalCandidatePage />} />);
    expect(await screen.findByText("Backend Engineer")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Application status"), "applied");
    await vi.waitFor(() => expect(calls.some((c) => c.url.includes("application=applied"))).toBe(true));
  });

  it("opens the Jobs tab for the retired ?tab=matches link", async () => {
    const jobsPage = {
      items: [{
        id: "j1", title: "Backend Engineer", company: "Globex", location: "Pune", source: "linkedin",
        job_url: "https://example.com/job", discovered_at: "2026-12-03T08:00:00+00:00", score: 82,
        application_status: null, verification: null, removed: false,
      }],
      total: 1, page: 1, page_size: 25, counts: { genuine: 1, doubt: 0, blocked: 0 }, ai_pending: 0,
      scope: "relevant", scope_counts: { relevant: 1, all: 1, removed: 0 }, sources: [], relevant_min_score: 60, unrelated: 0,
    };
    mockApi({ ...base, "GET /api/staff/candidates/c1": priya, "GET /api/staff/candidates/c1/jobs": jobsPage });
    renderAt("/internal/candidates/c1?tab=matches", <Route path="/internal/candidates/:id" element={<InternalCandidatePage />} />);
    expect(await screen.findByText("Backend Engineer")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Jobs/ })).toHaveClass("border-brand-600");
  });

  it("chats with an assigned candidate from their page", async () => {
    const sent: unknown[] = [];
    const log = [
      { id: "m1", sender: "user", kind: "text", body: "Can you check my resume?", meta: {}, created_at: "2026-12-03T09:00:00+00:00" },
      { id: "m2", sender: "agent", kind: "text", body: "On it.", meta: { staff_user_id: "a1", staff_name: "Asha Rao" }, created_at: "2026-12-03T09:05:00+00:00" },
    ];
    const calls = mockApi({
      ...base,
      "GET /api/staff/candidates/c1": priya,
      "GET /api/staff/candidates/c1/matches": { items: [] },
      "GET /api/staff/candidates/c1/chat": () => ({ thread: { id: "t1" }, messages: [...log, ...sent], me: "a1" }),
      "POST /api/staff/candidates/c1/chat": (init?: RequestInit) => {
        const body = JSON.parse(String(init?.body)).body as string;
        sent.push({ id: "m3", sender: "agent", kind: "text", body, meta: { staff_user_id: "a1", staff_name: "Asha Rao" }, created_at: "2026-12-03T09:10:00+00:00" });
        return { message: sent[sent.length - 1] };
      },
      "GET /api/staff/chats": { items: [] },
    });
    renderAt("/internal/candidates/c1?tab=chat", <Route path="/internal/candidates/:id" element={<InternalCandidatePage />} />);
    expect(await screen.findByText("Can you check my resume?")).toBeInTheDocument();
    expect(screen.getByText("On it.")).toBeInTheDocument();
    expect(screen.getByRole("log", { name: "Conversation" })).toBeInTheDocument();

    const send = screen.getByRole("button", { name: /Send/ });
    expect(send).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Message"), "Done, please look again.");
    await userEvent.click(send);
    expect(await screen.findByText("Done, please look again.")).toBeInTheDocument();
    expect(calls.find((c) => c.key === "POST /api/staff/candidates/c1/chat")?.body).toEqual({ body: "Done, please look again." });
  });

  it("lists chats with the candidate waiting for a reply first", async () => {
    mockApi({
      ...base,
      "GET /api/staff/chats": {
        items: [
          { candidate_id: "c1", email: "priya@example.com", name: "Priya Nair", last_message: "Can you check my resume?", last_sender: "user", last_message_at: "2026-12-03T09:00:00+00:00", awaiting_reply: true },
          { candidate_id: "c2", email: "ravi@example.com", name: "Ravi Kumar", last_message: "", last_sender: "", last_message_at: null, awaiting_reply: false },
        ],
      },
    });
    renderAt("/internal/messages", <Route path="/internal/messages" element={<InternalMessagesPage />} />);
    expect(await screen.findByText("Can you check my resume?")).toBeInTheDocument();
    expect(screen.getByText("1 waiting for you")).toBeInTheDocument();
    expect(screen.getByText("No messages yet")).toBeInTheDocument();
    const hrefs = screen.getAllByRole("link").map((a) => a.getAttribute("href"));
    expect(hrefs).toContain("/internal/candidates/c1?tab=chat");
    await userEvent.type(screen.getByLabelText("Search messages"), "ravi");
    expect(screen.queryByText("Can you check my resume?")).not.toBeInTheDocument();
  });
});

describe("job brief cross-check", () => {
  const brief = {
    id: "b1", status: "submitted", version: 2, questions_confirmed: true, role_titles: ["Python Developer"],
    must_have_skills: ["Python", "FastAPI"], nice_to_have_skills: [], locations: ["Pune"], work_settings: ["Remote"],
    job_types: [], experience_levels: [], industries: [], companies_include: [], companies_exclude: [],
    sources: ["catalogue", "linkedin"], experience_min: 3, experience_max: 6, salary_min: null, salary_max: null,
    salary_currency: "INR", notice_period_days: 30, description: "Backend roles at product companies.",
    auto_apply_enabled: true, auto_apply_active: false, min_score: 80, daily_cap: 3, consented_at: "2026-12-03T08:00:00+00:00",
    consent_revoked_at: null, agent_paused: false, submitted_at: "2026-12-03T08:00:00+00:00", verified_at: null,
    verified: false, review_note: "", last_search_at: null, missing: [], history: [],
  };
  const journey = {
    steps: [], current: "verification",
    profile: { percent: 95, required: 90, done: true, missing: [] },
    questions: { total: 4, answered: 4, unanswered: [], unanswered_count: 0, pending_count: 0, complete: true },
    brief, agents: [], agent_assigned: true, consent_statement: "", runs: [], can_review: true, can_search: false,
  };
  const tabRoutes = {
    ...base,
    "GET /api/staff/candidates/c1": priya,
    "GET /api/staff/candidates/c1/matches": { items: [] },
  };

  it("shows the cross-check list and the brief, and verifies it against the current version", async () => {
    const verified = { ...journey, can_review: false, can_search: true, brief: { ...brief, status: "verified", verified: true, auto_apply_active: true } };
    const calls = mockApi({
      ...tabRoutes,
      "GET /api/staff/candidates/c1/brief": journey,
      "POST /api/staff/candidates/c1/brief/review": verified,
    });
    renderAt("/internal/candidates/c1?tab=brief", <Route path="/internal/candidates/:id" element={<InternalCandidatePage />} />);
    expect(await screen.findByText("Master profile 95% (needs 90%)")).toBeInTheDocument();
    expect(screen.getByText("Python, FastAPI")).toBeInTheDocument();
    expect(screen.getByText(/Standing consent given: minimum score 80\./)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Run job search/ })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: /Verify brief/ }));
    expect(await screen.findByRole("button", { name: /Run job search/ })).toBeInTheDocument();
    expect(calls.find((c) => c.key === "POST /api/staff/candidates/c1/brief/review")?.body).toEqual({ decision: "verify", expected_version: 2 });
    expect(screen.getByText(/Automatic applying is on/)).toBeInTheDocument();
  });

  it("needs a note before asking the candidate to clarify", async () => {
    const calls = mockApi({
      ...tabRoutes,
      "GET /api/staff/candidates/c1/brief": journey,
      "POST /api/staff/candidates/c1/brief/review": { ...journey, can_review: false, brief: { ...brief, status: "clarification" } },
      "GET /api/staff/candidates/c1/chat": { thread: { id: "t1" }, messages: [], me: "a1" },
    });
    renderAt("/internal/candidates/c1?tab=brief", <Route path="/internal/candidates/:id" element={<InternalCandidatePage />} />);
    const ask = await screen.findByRole("button", { name: /Ask for clarification/ });
    expect(ask).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Note"), "Which cities exactly?");
    expect(ask).toBeEnabled();
    await userEvent.click(ask);
    await vi.waitFor(() => expect(calls.find((c) => c.key === "POST /api/staff/candidates/c1/brief/review")?.body)
      .toEqual({ decision: "clarify", note: "Which cities exactly?", expected_version: 2 }));
    expect(await screen.findByText("Waiting for the candidate")).toBeInTheDocument();
  });

  it("runs the search and lists the outcome per job", async () => {
    const run = {
      id: "r1", created_at: "2026-12-03T10:00:00+00:00", status: "completed", auto_apply: false, sources: ["catalogue"],
      brief_version: 2, scanned: 10, matched: 1, prepared: 0, applied: 0, skipped: 0, desktop_run_id: null,
      notes: ["Standing consent is off, so matches were scored and saved but nothing was prepared."],
      results: [{ job_id: "j1", title: "Python Developer", company: "Acme", score: 90, outcome: "matched", reason: "title matches", preparation_id: null }],
    };
    let ran = false;
    const verified = { ...journey, can_review: false, can_search: true, brief: { ...brief, status: "verified", verified: true, auto_apply_enabled: false } };
    mockApi({
      ...tabRoutes,
      "GET /api/staff/candidates/c1/brief": () => (ran ? { ...verified, runs: [run] } : verified),
      "POST /api/staff/candidates/c1/brief/search": () => {
        ran = true;
        return run;
      },
    });
    renderAt("/internal/candidates/c1?tab=brief", <Route path="/internal/candidates/:id" element={<InternalCandidatePage />} />);
    await userEvent.click(await screen.findByRole("button", { name: /Run job search/ }));
    expect(await screen.findByText(/10 scanned · 1 matched · 0 applied · 0 prepared/)).toBeInTheDocument();
    expect(screen.getByText(/Standing consent is off/)).toBeInTheDocument();
    expect(screen.getByText("title matches")).toBeInTheDocument();
    expect(screen.getByText("90")).toBeInTheDocument();
  });
});
