import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { JobBrief, JobJourney } from "../../types";
import { JobSetupPage } from "./JobSetup";

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });

const STATEMENT = "I allow my assigned Internal Agent to search for jobs that match this job brief.";

function brief(over: Partial<JobBrief> = {}): JobBrief {
  return {
    id: "b1", status: "draft", version: 1, questions_confirmed: true, role_titles: ["Python Developer"],
    must_have_skills: ["Python"], nice_to_have_skills: [], locations: ["Bengaluru"], work_settings: [], job_types: [],
    experience_levels: [], industries: [], companies_include: [], companies_exclude: [], sources: ["catalogue"],
    experience_min: null, experience_max: null, salary_min: null, salary_max: null, salary_currency: "INR",
    notice_period_days: 30, description: "", auto_apply_enabled: false, auto_apply_active: false, min_score: 75,
    daily_cap: 100, consented_at: null, consent_revoked_at: null, agent_paused: false, submitted_at: null,
    verified_at: null, verified: false, review_note: "", last_search_at: null, missing: [], history: [], ...over,
  };
}

function journey(over: Partial<JobJourney> = {}): JobJourney {
  return {
    steps: [
      { key: "profile", title: "Complete your master profile", done: true, locked: false },
      { key: "questions", title: "Answer your custom questions", done: true, locked: false },
      { key: "brief", title: "Post your job requirement", done: false, locked: false },
      { key: "verification", title: "Agent cross-check", done: false, locked: true },
      { key: "search", title: "Agent job search and applying", done: false, locked: true },
    ],
    current: "brief",
    profile: { percent: 95, required: 90, done: true, missing: [] },
    questions: { total: 3, answered: 3, unanswered: [], unanswered_count: 0, pending_count: 0, complete: true },
    brief: brief(),
    agents: [{ name: "Asha Rao" }],
    agent_assigned: true,
    consent_statement: STATEMENT,
    runs: [],
    ...over,
  };
}

function mockApi(initial: JobJourney, after: Record<string, JobJourney> = {}) {
  const calls: { key: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
    calls.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (key === "GET /api/job-brief") return ok(initial);
    if (key === "GET /api/job-brief/sources") {
      return ok({ items: [
        { key: "catalogue", name: "ApplyXAI job catalogue", kind: "catalogue", available: true, detail: "All approved feeds." },
        { key: "linkedin", name: "LinkedIn", kind: "agent", available: true, detail: "Searched by your Internal Agent." },
      ] });
    }
    if (after[key]) return ok(after[key]);
    return ok(initial);
  }));
  return calls;
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}><MemoryRouter><JobSetupPage /></MemoryRouter></QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("job search setup", () => {
  it("locks later steps until the profile is complete and lists what is missing", async () => {
    mockApi(journey({
      steps: [
        { key: "profile", title: "Complete your master profile", done: false, locked: false },
        { key: "questions", title: "Answer your custom questions", done: false, locked: true },
        { key: "brief", title: "Post your job requirement", done: false, locked: true },
        { key: "verification", title: "Agent cross-check", done: false, locked: true },
        { key: "search", title: "Agent job search and applying", done: false, locked: true },
      ],
      current: "profile",
      profile: { percent: 40, required: 90, done: false, missing: [{ section: "skills", label: "Skills", hint: "Add your skills." }] },
      brief: null,
    }));
    renderPage();
    expect(await screen.findByText("40% complete")).toBeInTheDocument();
    expect(screen.getByText(/Skills: Add your skills\./)).toBeInTheDocument();
    expect(screen.getByText("Complete your master profile", { selector: "span" }).closest("li")).toHaveAttribute("aria-current", "step");
    expect(screen.getByText("Complete your master profile first.")).toBeInTheDocument();
    // The requirement form is still shown so it can be filled in; only sending to the agent waits.
    expect(screen.getByText("Job titles you want")).toBeInTheDocument();
    expect(screen.getByText(/"Complete your master profile" above is not finished yet\. You can still send this/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save and send to my agent" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Save draft" })).toBeEnabled();
  });

  it("lets the candidate continue past stale unanswered questions, knowingly", async () => {
    const stuck = journey({
      steps: [
        { key: "profile", title: "Complete your master profile", done: true, locked: false },
        { key: "questions", title: "Answer your custom questions", done: false, locked: false },
        { key: "brief", title: "Post your job requirement", done: false, locked: true },
        { key: "verification", title: "Agent cross-check", done: false, locked: true },
        { key: "search", title: "Agent job search and applying", done: false, locked: true },
      ],
      current: "questions",
      questions: { total: 58, answered: 42, unanswered: ["Which SaaS organisations have you worked with?"], unanswered_count: 16, pending_count: 0, complete: false },
      brief: null,
    });
    const calls = mockApi(stuck, { "POST /api/job-brief/questions/confirm": journey() });
    renderPage();
    expect(screen.queryByText("My answers are complete")).not.toBeInTheDocument();
    await userEvent.click(await screen.findByRole("button", { name: "Continue with 16 unanswered" }));
    await vi.waitFor(() => expect(calls.find((c) => c.key === "POST /api/job-brief/questions/confirm")?.body).toEqual({ leave_unanswered: true }));
    expect(await screen.findByRole("button", { name: "Save and send to my agent" })).toBeEnabled(); // step 3 opens up
  });

  it("saves and sends the brief to the agent", async () => {
    const calls = mockApi(journey(), { "POST /api/job-brief/submit": journey({ brief: brief({ status: "submitted" }) }) });
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Save and send to my agent" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/job-brief/submit")).toBe(true));
    const saved = calls.find((c) => c.key === "PUT /api/job-brief")?.body as { role_titles: string[]; sources: string[] };
    expect(saved.role_titles).toEqual(["Python Developer"]);
    expect(saved.sources).toEqual(["catalogue"]);
  });

  it("fills only the empty fields from the resume and tells the candidate to review", async () => {
    mockApi(
      journey({ brief: brief({ role_titles: ["Python Developer"], must_have_skills: [], locations: [] }) }),
      {
        "POST /api/job-brief/suggest": {
          suggestion: { role_titles: ["Platform Engineer"], must_have_skills: ["Python", "SQL"], locations: ["Pune"] },
          source: "ai",
          note: "Drafted by AI from your resume and master profile. Check every field before you save.",
        } as unknown as JobJourney,
      },
    );
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: /Refill from my resume/ }));
    expect(await screen.findByText(/2 field\(s\) filled/)).toBeInTheDocument();
    expect(screen.getByText(/Check every field before you save/)).toBeInTheDocument();
    expect(screen.getByText("Python Developer")).toBeInTheDocument(); // typed value kept
    expect(screen.queryByText("Platform Engineer")).not.toBeInTheDocument();
    expect(screen.getByText("SQL")).toBeInTheDocument();
    expect(screen.getByText("Pune")).toBeInTheDocument();
  });

  it("fills an untouched brief automatically from the resume and profile, once", async () => {
    const calls = mockApi(journey({ brief: null }), {
      "POST /api/job-brief/suggest": {
        suggestion: { role_titles: ["Backend Engineer"], must_have_skills: ["Python"], locations: ["Pune"] },
        source: "profile",
        note: "Filled from your master profile. AI is not enabled on this platform.",
      } as unknown as JobJourney,
    });
    renderPage();
    expect(await screen.findByText(/3 field\(s\) filled/)).toBeInTheDocument();
    expect(screen.getByText("Backend Engineer")).toBeInTheDocument();
    expect(screen.getByText("Pune")).toBeInTheDocument();
    expect(calls.filter((c) => c.key === "POST /api/job-brief/suggest")).toHaveLength(1);
    // Nothing is saved until the candidate saves.
    expect(calls.some((c) => c.key === "PUT /api/job-brief")).toBe(false);
  });

  it("does not overwrite a brief the candidate has already started", async () => {
    const calls = mockApi(journey());
    renderPage();
    await screen.findByRole("button", { name: "Save and send to my agent" });
    expect(calls.some((c) => c.key === "POST /api/job-brief/suggest")).toBe(false);
  });

  it("auto-fills the brief and lets it be sent even when earlier steps are unfinished", async () => {
    const calls = mockApi(journey({
      steps: journey().steps.map((s) => (s.key === "questions" ? { ...s, done: false } : s)),
      brief: null,
    }));
    renderPage();
    await screen.findByText(/"Answer your custom questions" above is not finished yet/);
    expect(screen.getByRole("button", { name: /Refill from my resume/ })).toBeInTheDocument();
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/job-brief/suggest")).toBe(true));
    expect(screen.getByRole("button", { name: "Save and send to my agent" })).toBeEnabled();
  });

  it("shows the agent's clarification question", async () => {
    mockApi(journey({
      brief: brief({ status: "clarification", review_note: "Which cities exactly?" }),
      steps: journey().steps.map((s) => (s.key === "brief" ? { ...s, done: true } : s)),
      current: "verification",
    }));
    renderPage();
    expect(await screen.findByText(/Which cities exactly\?/)).toBeInTheDocument();
    expect(screen.getAllByText("Your agent has a question").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByRole("link", { name: /Chat with Asha Rao/ })).toHaveAttribute("href", "/app/support");
  });

  it("lets the candidate save optional preferences without needing a consent gate", async () => {
    const sent = brief({ status: "submitted" });
    const steps = journey().steps.map((s) => (s.key === "brief" ? { ...s, done: true } : s.key === "search" ? { ...s, locked: false } : s));
    const enabled = journey({ steps, brief: { ...sent, auto_apply_enabled: true, min_score: 80, daily_cap: 3 } });
    const calls = mockApi(journey({ steps, brief: sent }), { "PUT /api/job-brief/auto-apply": enabled });
    renderPage();
    expect(await screen.findByText(/no extra approval needed from you/i)).toBeInTheDocument();
    const save = await screen.findByRole("button", { name: "Save preferences" });
    await userEvent.click(save);
    await vi.waitFor(() => expect(calls.find((c) => c.key === "PUT /api/job-brief/auto-apply")?.body).toMatchObject({
      enabled: true, consent: STATEMENT, min_score: 75, daily_cap: 100,
    }));
    expect(await screen.findByRole("button", { name: "Pause auto-prepare" })).toBeInTheDocument();
  });

  it("shows what the agent did, including jobs that need the candidate's answer", async () => {
    mockApi(journey({
      brief: brief({ status: "verified", verified: true, auto_apply_enabled: true, auto_apply_active: true }),
      runs: [{
        id: "r1", created_at: "2026-12-03T10:00:00+00:00", status: "completed", auto_apply: true, sources: ["catalogue"],
        brief_version: 1, scanned: 40, matched: 2, prepared: 2, applied: 1, skipped: 0, desktop_run_id: null, notes: [],
        results: [
          { job_id: "j1", title: "Python Developer", company: "Acme", score: 92, outcome: "applied", reason: "", preparation_id: "p1" },
          { job_id: "j2", title: "Backend Engineer", company: "Globex", score: 81, outcome: "needs_input", reason: "Needs your answer for: work authorization", preparation_id: "p2" },
        ],
      }],
    }));
    renderPage();
    expect(await screen.findByText(/40 scanned · 2 matched · 1 applied · 2 prepared/)).toBeInTheDocument();
    const row = screen.getByText("Backend Engineer").closest("li") as HTMLElement;
    expect(within(row).getByText("Needs your answer")).toBeInTheDocument();
    expect(within(row).getByText(/work authorization/)).toBeInTheDocument();
  });
});
