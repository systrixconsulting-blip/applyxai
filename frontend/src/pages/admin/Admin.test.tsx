import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RequireAdmin } from "../../auth/session";
import { ToastProvider } from "../../components/Toast";
import type { AdminCandidate, AdminInstituteDetail, AdminPartnerDetail, AdminPlan, AdminPlatformSettings, AdminRun, AdminUser, AdminUserDetail, User } from "../../types";
import { AdminCompanyPage } from "./Company";
import { AdminJobsPage } from "./Jobs";
import { AdminEntitlementsPage } from "./Entitlements";
import { AdminCompaniesPage, AdminPaymentsPage, AdminRunsPage } from "./Lists";
import PortalsPage from "./Portals";
import { AdminJobSourcesPage } from "./JobSources";
import { AdminInstitutePage, AdminInstitutesPage, AdminPartnerPage, AdminPartnersPage } from "./Orgs";
import { AdminPlansPage } from "./Plans";
import { AdminSystemPage } from "./System";
import { AdminUserLiveInterviewPage } from "./UserCandidate";
import { AdminCandidatesPage, AdminUserPage, AdminUsersPage } from "./Users";

const me: User = {
  id: "admin-1", email: "boss@example.com", first_name: "", last_name: "", is_verified: true, is_admin: true,
  created_at: "2026-10-01T00:00:00+00:00", last_login_at: null,
};
const alice: AdminUser = {
  id: "u1", email: "alice@example.com", first_name: "Alice", last_name: "Doe", is_active: true, is_verified: true,
  is_admin: false, created_at: "2026-10-02T00:00:00+00:00", last_login_at: null, plan: "free", plan_name: "Free",
  applications_this_month: 4,
};
const usage = {
  plan: "free", plan_name: "Free", period: "2026-10", resets_at: "2026-11-01T00:00:00+00:00",
  applications: { used: 4, limit: 10, remaining: 6 }, resumes: { used: 1, limit: 1, remaining: 0 },
  jobs_discovered: 0, runtime_seconds: 0, limit_reached: false,
};
const noStatuses = { discovered: 0, queued: 0, running: 0, applied: 4, failed: 0, skipped: 0, external: 0, cancelled: 0 };
const detail = (over: Partial<AdminUserDetail> = {}): AdminUserDetail => ({
  user: alice, usage, subscription: null, subscriptions: [], payments: [], runs: [], devices: [],
  applications_by_status: noStatuses, resumes: 1, ...over,
});
const plans = [
  {
    code: "it_fresher", name: "IT Fresher", price_cents: 1_000_000, currency: "INR", interval: "month",
    limits: {
      applications_per_month: 999_999, resumes: 999_999, mock_interviews_per_month: 999_999,
      gst_percent: 18, advance_percent: 10,
    },
  },
  {
    code: "non_it_fresher", name: "Non-IT Fresher", price_cents: 5_000_000, currency: "INR", interval: "month",
    limits: {
      applications_per_month: 999_999, resumes: 999_999, mock_interviews_per_month: 999_999,
      gst_percent: 18, advance_percent: 10,
    },
  },
];

const adminSettings: AdminPlatformSettings = {
  cms: {
    branding: { app_name: "ApplyXAI", contact_email: "hello@example.com", footer_line: "", social_links: { twitter: "", linkedin: "", github: "" } },
    banner: { enabled: false, message: "", tone: "info" },
    landing: {
      hero_badge: "", hero_title: "", hero_subtitle: "", hero_cta_primary: "", hero_cta_secondary: "", hero_footnote: "",
      features_heading: "", features: [], steps_heading: "", steps: [], pricing_heading: "", pricing_subtitle: "",
      faq_heading: "", faq: [], faq_contact_line: "",
    },
    legal: { privacy_md: "", terms_md: "", refund_md: "" },
    seo: {
      site_url: "https://applyxai.com",
      default_title: "ApplyXAI",
      title_suffix: "",
      default_description: "ApplyXAI — AI-Powered Career Platform.",
      default_keywords: "AI career platform, jobs",
      og_image_url: "https://applyxai.com/mascot.png",
      twitter_card: "summary_large_image",
      robots_index: true,
      robots_disallow: ["/app/", "/admin/"],
      google_site_verification: "",
      bing_site_verification: "",
      pages: {
        home: { title: "", description: "", noindex: false },
        login: { title: "Sign in", description: "", noindex: true },
        register: { title: "Register", description: "", noindex: false },
        privacy: { title: "Privacy", description: "", noindex: false },
        terms: { title: "Terms", description: "", noindex: false },
        refund: { title: "Refund", description: "", noindex: false },
      },
    },
  },
  smtp: {
    enabled: true, host: "smtp.example.com", port: 587, security: "starttls", username: "mailer", from_address: "ApplyXAI <no-reply@example.com>",
    password_configured: true, mode: "smtp", source: "environment",
  },
  auth_email: { require_verification: true, verification_hours: 24, password_reset_minutes: 60, frontend_url: "http://localhost:5173" },
  notifications: { run_finished: { email: false, label: "Run finished", description: "When a run completes" } },
  email_templates: {
    auth: {
      verify_email: { subject: "Verify", body: "Link {link}", html: "" },
      password_reset: { subject: "Reset", body: "Link {link}", html: "" },
      account_exists: { subject: "Exists", body: "Link {link}", html: "" },
      institute_invite: { subject: "Invite", body: "Link {link}", html: "" },
    },
    events: {
      run_finished: {
        in_app_title: "{title}", in_app_body: "{message}", email_subject: "{title}",
        email_body: "{message}", email_html: "",
      },
    },
  },
  ai: {
    enabled: false, provider: "openai", base_url: "https://api.openai.com/v1", api_key_configured: false,
    models: { fast: "gpt-4o-mini", strong: "gpt-4o", embedding: "text-embedding-3-small" },
    features: { applications: true, resume: true, mock_interview: true }, ready: false,
  },
  payments: {
    provider: "null", key_id: "", key_secret_configured: false, webhook_secret_configured: false,
    ready: false, source: "environment", razorpay_mode: "unknown", live_checkout: false, test_checkout: false,
  },
  gst: {
    enabled: false,
    legal_name: "",
    trade_name: "",
    address_line1: "",
    address_line2: "",
    city: "",
    state: "",
    state_code: "",
    pin: "",
    country: "India",
    gstin: "",
    pan: "",
    sac_code: "998313",
    rate_percent: 18,
    pricing_tax_exclusive: true,
    invoice_prefix: "AXAI",
    invoice_next_number: 1,
    invoice_footer_note: "",
    configured: false,
  },
  infrastructure: {
    app_env: "development", app_version: "test", database: "sqlite", redis_url_set: false, cors_origins: ["http://localhost:5173"],
    payment_provider: "null", payment_keys_configured: false,
  },
  outreach: { firecrawl_api_key_configured: true, source: "database" },
  captcha: { enabled: false, provider: "twocaptcha", api_key_configured: false, source: "none" },
  unverified_users: 2,
};

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });

type Handler = unknown | ((init?: RequestInit, url?: string) => unknown);

function mockApi(routes: Record<string, Handler>) {
  const calls: { key: string; url: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
    calls.push({ key, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (!(key in routes)) throw new Error(`unexpected request: ${key}`);
    const value = routes[key];
    const data = typeof value === "function"
      ? await (value as (i?: RequestInit, u?: string) => unknown)(init, url)
      : value;
    return ok(data);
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

afterEach(() => vi.unstubAllGlobals());

// jsdom has no showModal, so a <dialog> never counts as open; find it in the document instead.
async function openDialog(): Promise<HTMLElement> {
  return vi.waitFor(() => {
    const el = document.querySelector("dialog");
    if (!el) throw new Error("no dialog yet");
    return el as HTMLElement;
  });
}

describe("admin area", () => {
  it("keeps non-admins out", async () => {
    mockApi({ "GET /api/auth/me": { user: { ...me, is_admin: false } } });
    renderAt("/admin", <>
      <Route path="/admin" element={<RequireAdmin><p>secret admin page</p></RequireAdmin>} />
      <Route path="/app" element={<p>user dashboard</p>} />
    </>);
    expect(await screen.findByText("user dashboard")).toBeInTheDocument();
    expect(screen.queryByText("secret admin page")).not.toBeInTheDocument();
  });

  it("lists users and filters them by status", async () => {
    const calls = mockApi({
      "GET /api/auth/me": { user: me },
      "GET /api/admin/users": { items: [alice], total: 1, page: 1, page_size: 25 },
      "GET /api/plans": { plans },
    });
    renderAt("/admin/users", <Route path="/admin/users" element={<AdminUsersPage />} />);
    expect(await screen.findByRole("link", { name: "alice@example.com" })).toHaveAttribute("href", "/admin/users/u1");
    expect(screen.getByRole("button", { name: "Add user" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Disabled" }));
    await vi.waitFor(() => expect(calls.some((c) => c.url.includes("status=disabled"))).toBe(true));
  });

  it("keeps admins and agents on Users, and candidates on their own page", async () => {
    const agent = { ...alice, id: "u2", email: "agent@example.com", staff_role: "internal_agent" };
    const calls = mockApi({
      "GET /api/auth/me": { user: me },
      "GET /api/admin/users": { items: [agent], total: 1, page: 1, page_size: 25 },
      "GET /api/plans": { plans },
    });
    renderAt("/admin/users", <Route path="/admin/users" element={<AdminUsersPage />} />);
    expect(await screen.findByRole("link", { name: "agent@example.com" })).toBeInTheDocument();
    expect(screen.getByText("Internal agent")).toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: "Plan" })).not.toBeInTheDocument();
    expect(calls.some((c) => c.url.includes("kind=team"))).toBe(true);
  });

  it("shows the user list as cards, not a table, on a narrow screen", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({
      matches: true, media: query, addEventListener: () => {}, removeEventListener: () => {},
    }));
    mockApi({
      "GET /api/auth/me": { user: me },
      "GET /api/admin/users": { items: [alice], total: 1, page: 1, page_size: 25 },
      "GET /api/plans": { plans },
    });
    renderAt("/admin/candidates", <Route path="/admin/candidates" element={<AdminCandidatesPage />} />);
    expect(await screen.findByRole("link", { name: "alice@example.com" })).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(screen.getByText("Last sign-in")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
  });

  it("lists candidates with plans and no admin filter", async () => {
    const calls = mockApi({
      "GET /api/auth/me": { user: me },
      "GET /api/admin/users": { items: [alice], total: 1, page: 1, page_size: 25 },
      "GET /api/plans": { plans },
    });
    renderAt("/admin/candidates", <Route path="/admin/candidates" element={<AdminCandidatesPage />} />);
    expect(await screen.findByRole("link", { name: "alice@example.com" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Plan" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Admins" })).not.toBeInTheDocument();
    expect(calls.some((c) => c.url.includes("kind=candidates"))).toBe(true);
  });

  it("disables an account only after confirming what it does", async () => {
    let current = detail();
    const calls = mockApi({
      "GET /api/auth/me": { user: me },
      "GET /api/plans": { plans },
      "GET /api/admin/users/u1": () => current,
      "PATCH /api/admin/users/u1": () => { current = detail({ user: { ...alice, is_active: false } }); return current; },
    });
    renderAt("/admin/users/u1", <Route path="/admin/users/:id" element={<AdminUserPage />} />);
    await userEvent.click(await screen.findByRole("switch", { name: "Can sign in" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("signed out everywhere");
    await userEvent.click(within(dialog).getByRole("button", { name: "Disable account" }));
    await vi.waitFor(() => expect(screen.getByRole("switch", { name: "Can sign in" })).toHaveAttribute("aria-checked", "false"));
    expect(calls.find((c) => c.key === "PATCH /api/admin/users/u1")?.body).toEqual({ is_active: false });
  });

  it("gives a complimentary plan", async () => {
    let current = detail();
    const calls = mockApi({
      "GET /api/auth/me": { user: me },
      "GET /api/plans": { plans },
      "GET /api/admin/users/u1": () => current,
      "POST /api/admin/users/u1/grant-plan": () => {
        current = detail({
          usage: { ...usage, plan: "it_fresher", plan_name: "IT Fresher" },
          subscription: { id: "s1", plan: { ...plans[1] }, status: "active", provider: "admin",
                          current_period_start: "2026-10-07T00:00:00+00:00", current_period_end: "2027-01-05T00:00:00+00:00",
                          cancel_at_period_end: true, created_at: "2026-10-07T00:00:00+00:00" },
        });
        return current;
      },
    });
    renderAt("/admin/users/u1", <Route path="/admin/users/:id" element={<AdminUserPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Give a plan" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.selectOptions(within(dialog).getByLabelText("Plan"), "it_fresher");
    await userEvent.selectOptions(within(dialog).getByLabelText("For"), "3");
    await userEvent.type(within(dialog).getByLabelText(/Note/), "Beta tester");
    await userEvent.click(within(dialog).getByRole("button", { name: "Give plan" }));
    expect(await screen.findByText("Complimentary")).toBeInTheDocument();
    expect(calls.find((c) => c.key.endsWith("/grant-plan"))?.body).toEqual({ plan: "it_fresher", months: 3, note: "Beta tester" });
  });

  it("edits a plan's price in the currency's main unit and sends cents", async () => {
    const adminPlans: AdminPlan[] = plans.map((p, i) => ({
      ...p, kind: "personal", is_active: true, sort_order: i, provider_plan_id: "",
      // Need existing subscribers so the price-change hint is shown.
      subscribers: p.code === "it_fresher" ? 2 : i,
    }));
    const calls = mockApi({
      "GET /api/admin/plans": { plans: adminPlans },
      "PUT /api/admin/plans/it_fresher": (init?: RequestInit) => ({ ...adminPlans[0], ...JSON.parse(String(init?.body)) }),
    });
    renderAt("/admin/plans", <Route path="/admin/plans" element={<AdminPlansPage />} />);
    expect(await screen.findByRole("heading", { name: "Candidate packages" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Institute packages" })).toBeInTheDocument();
    const candidateSection = screen.getByRole("heading", { name: "Candidate packages" }).closest("section")
      ?? screen.getByRole("heading", { name: "Candidate packages" }).parentElement!;
    const row = within(candidateSection).getByText("IT Fresher").closest("tr")!;
    await userEvent.click(within(row).getByRole("button", { name: "Edit" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("individual candidates");
    const price = within(dialog).getByLabelText(/Price per month/);
    await userEvent.clear(price);
    await userEvent.type(price, "12000");
    expect(dialog).toHaveTextContent("current subscriber");
    expect(dialog).toHaveTextContent("keep their price");
    await userEvent.click(within(dialog).getByRole("button", { name: "Save" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "PUT /api/admin/plans/it_fresher")).toBe(true));
    expect(calls.find((c) => c.key === "PUT /api/admin/plans/it_fresher")?.body).toEqual({
      name: "IT Fresher", price_cents: 1_200_000, applications_per_month: 999_999, mock_interviews_per_month: 999_999,
      resumes_per_month: 999_999, is_active: true, sort_order: 0,
    });
  });

  it("lists campus plans under institutes and can edit seats", async () => {
    const adminPlans: AdminPlan[] = [
      { code: "it_fresher", name: "IT Fresher", kind: "personal", price_cents: 1_000_000, currency: "INR", interval: "month",
        limits: { applications_per_month: 999_999, resumes: 999_999, mock_interviews_per_month: 999_999, gst_percent: 18, advance_percent: 10 },
        is_active: true, sort_order: 0, provider_plan_id: "", subscribers: 0 },
      { code: "campus_it_fresher", name: "IT Fresher", kind: "institute", price_cents: 1_000_000, currency: "INR", interval: "month",
        limits: { applications_per_month: 999_999, resumes: 999_999, mock_interviews_per_month: 999_999, seats: 1, gst_percent: 18, advance_percent: 10 },
        is_active: true, sort_order: 4, provider_plan_id: "", subscribers: 0 },
    ];
    const calls = mockApi({
      "GET /api/admin/plans": { plans: adminPlans },
      "PUT /api/admin/plans/campus_it_fresher": (init?: RequestInit) => ({ ...adminPlans[1], ...JSON.parse(String(init?.body)) }),
    });
    renderAt("/admin/plans", <Route path="/admin/plans" element={<AdminPlansPage />} />);
    const instituteHeading = await screen.findByRole("heading", { name: "Institute packages" });
    const instituteSection = instituteHeading.closest("section") ?? instituteHeading.parentElement!;
    const instituteRow = within(instituteSection).getByText("IT Fresher").closest("tr")!;
    expect(instituteRow).toHaveTextContent("18%");
    expect(instituteRow).toHaveTextContent("Unlimited");
    await userEvent.click(within(instituteRow).getByRole("button", { name: "Edit" }));
    const dialog = await screen.findByRole("dialog");
    expect(dialog).toHaveTextContent("Per-student fee");
    const seats = within(dialog).getByLabelText("Minimum students");
    await userEvent.clear(seats);
    await userEvent.type(seats, "25");
    await userEvent.click(within(dialog).getByRole("button", { name: "Save" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "PUT /api/admin/plans/campus_it_fresher")).toBe(true));
    expect(calls.find((c) => c.key === "PUT /api/admin/plans/campus_it_fresher")?.body).toMatchObject({ seats: 25 });
  });

  it("sends a test email and shows the mail server's refusal", async () => {
    const calls = mockApi({
      "GET /api/auth/me": { user: me },
      "GET /api/admin/settings": adminSettings,
      "POST /api/admin/email/test": { delivered: false, mode: "smtp", error: "SMTPAuthenticationError: bad login" },
    });
    renderAt("/admin/system", <Route path="/admin/system" element={<AdminSystemPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Email & SMTP" }));
    expect(await screen.findByDisplayValue("smtp.example.com")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "2" })).toHaveAttribute("href", "/admin/candidates?status=unverified");
    await userEvent.type(screen.getByLabelText("To"), "ops@example.com");
    await userEvent.click(screen.getByRole("button", { name: "Send test" }));
    expect(await screen.findByText(/SMTPAuthenticationError: bad login/)).toBeInTheDocument();
    expect(calls.find((c) => c.key === "POST /api/admin/email/test")?.body).toEqual({ to: "ops@example.com" });
  });

  it("shows the candidate dashboard, profile, and live interview report", async () => {
    const candidate: AdminCandidate = {
      profile: {
        phone: "+91 98765 43210", headline: "Backend engineer", summary: "Builds APIs.", current_title: "Engineer",
        current_company: "Acme", experience_years: 4, skills: ["Python", "FastAPI"], preferred_roles: ["Backend"],
        preferred_locations: ["Bangalore"], education: [{ school: "IIT Madras", degree: "B.Tech" }],
        work_history: [{ title: "Engineer", company: "Acme", start: "2022" }],
      },
      search: { keywords: ["Python developer"], location: "Bangalore", easy_apply_only: true, experience_level: [],
                job_type: [], on_site: ["Remote"], date_posted: "", salary_min: null, salary_max: null },
      resume_list: [{ id: "r1", name: "Main CV", file_type: "pdf", file_size: 2048, is_default: true, tailored: false,
                      created_at: "2026-10-02T00:00:00+00:00" }],
      stats: { applications_total: 4, applied_total: 4, success_rate: 100, mock_interviews_total: 0, mock_average_score: null,
               live_interviews_total: 1, live_average_score: 72 },
      applications_daily: [{ date: "2026-10-11", applied: 4, failed: 0 }],
      recent_applications: [{ id: "a1", status: "applied", title: "Backend Engineer", company: "Globex", location: "Remote",
                              job_url: "", failure_reason: "", applied_at: "2026-10-11T00:00:00+00:00", created_at: null }],
      mock_interviews: [],
      live_interviews: [{ id: "L1", status: "completed", job_title: "Backend Engineer", company: "Globex", token: "12345678",
                          token_status: "used", overall_score: 72, lines: 6, started_at: "2026-10-11T00:00:00+00:00",
                          ended_at: "2026-10-11T00:30:00+00:00" }],
      live_tokens: { unused: 1, reserved: 0, used: 1, paid: [{ currency: "INR", amount_cents: 99800 }] },
      journey: {
        steps: [
          { key: "registered", label: "Registered", done: true, at: "2026-10-02T00:00:00+00:00", optional: false },
          { key: "resume", label: "Uploaded a resume", done: true, at: "2026-10-02T01:00:00+00:00", optional: false },
          { key: "desktop_agent", label: "Connected the desktop agent", done: false, at: null, optional: false },
        ],
        stopped_at: "desktop_agent", stopped_label: "Connect the desktop agent", stopped_step: 3, completed: 2, total: 3,
        last_activity_at: "2026-10-11T00:00:00+00:00",
      },
    };
    mockApi({
      "GET /api/auth/me": { user: me },
      "GET /api/plans": { plans },
      "GET /api/admin/users/u1": detail({ candidate }),
      "GET /api/admin/users/u1/live-interviews/L1": {
        user: { id: "u1", email: "alice@example.com", name: "Alice Doe" },
        session: { id: "L1", status: "completed", job_title: "Backend Engineer", company: "Globex", application_id: null,
                   token: "12345678", started_at: "2026-10-11T00:00:00+00:00", ended_at: "2026-10-11T00:30:00+00:00",
                   transcript: [{ role: "interviewer", text: "Tell me about yourself", at: "1" }],
                   feedback: { overall_score: 72, summary: "Clear answers." } },
      },
    });
    renderAt("/admin/users/u1", <>
      <Route path="/admin/users/:id" element={<AdminUserPage />} />
      <Route path="/admin/users/:id/live-interviews/:sessionId" element={<AdminUserLiveInterviewPage />} />
    </>);
    expect(await screen.findByText("+91 98765 43210")).toBeInTheDocument();
    expect(screen.getByText("Applied (all time)")).toBeInTheDocument();
    const journey = screen.getByRole("region", { name: "Progress after registration" });
    expect(journey).toHaveTextContent("Stopped at step 3: Connect the desktop agent");
    expect(journey).toHaveTextContent("2 of 3 steps done");
    expect(within(journey).getByText("Stopped here")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Profile" }));
    expect(await screen.findByText("IIT Madras")).toBeInTheDocument();
    expect(screen.getByText("FastAPI")).toBeInTheDocument();
    expect(screen.getByText("Main CV")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Interviews (1)" }));
    expect(await screen.findByText(/Token 12345678/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("link", { name: "View report" }));
    expect(await screen.findByText("Tell me about yourself")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Regenerate/ })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to candidate" })).toHaveAttribute("href", "/admin/users/u1?tab=interviews");
  });

  it("resends verification for an unverified user", async () => {
    const unverified = detail({ user: { ...alice, is_verified: false } });
    const calls = mockApi({
      "GET /api/auth/me": { user: me },
      "GET /api/plans": { plans },
      "GET /api/admin/users/u1": unverified,
      "POST /api/admin/users/u1/resend-verification": unverified,
    });
    renderAt("/admin/users/u1", <Route path="/admin/users/:id" element={<AdminUserPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Resend verification email" }));
    expect(await screen.findByText(/Verification email sent/)).toBeInTheDocument();
    expect(calls.some((c) => c.key === "POST /api/admin/users/u1/resend-verification")).toBe(true);
  });

  it("stops a user's run after confirmation", async () => {
    const run: AdminRun = {
      id: "r1", status: "running", control: "run", dry_run: false, created_at: "2026-10-07T00:00:00+00:00",
      started_at: "2026-10-07T00:00:00+00:00", finished_at: null, current_job: "", total_jobs: 3, successful_count: 1,
      failed_count: 0, skipped_count: 0, error_message: "", stop_reason: "", claimed: true, user_id: "u1",
      user_email: "alice@example.com", device: "Laptop",
    } as AdminRun;
    let stopped = false;
    mockApi({
      "GET /api/admin/automation-jobs": () => ({ items: [stopped ? { ...run, control: "stop", stop_reason: "admin" } : run], total: 1, page: 1, page_size: 25 }),
      "POST /api/admin/automation-jobs/r1/stop": () => { stopped = true; return { ...run, control: "stop", stop_reason: "admin" }; },
    });
    renderAt("/admin/runs", <Route path="/admin/runs" element={<AdminRunsPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Stop" }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Stop run" }));
    expect(await screen.findByText("Stopped by ApplyXAI support")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Stop" })).not.toBeInTheDocument();
  });

  it("lists companies users searched and companies searches returned", async () => {
    mockApi({
      "GET /api/admin/companies": {
        items: [{
          company: "Acme", users: 2, user_emails: ["alice@example.com", "bob@example.com"],
          jobs: 4, applied: 1, search_filters: 1, last_seen: "2026-10-10T08:00:00+00:00",
          verified_source: false,
        }],
        total: 1, page: 1, page_size: 25,
        counts: { all: 3, pending: 2, approved: 1 },
      },
    });
    renderAt("/admin/companies", <Route path="/admin/companies" element={<AdminCompaniesPage />} />);
    expect(await screen.findByRole("heading", { name: "Companies" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Pending (2)" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Approved (1)" })).toBeInTheDocument();
    expect(await screen.findByText("Acme")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View" })).toHaveAttribute("href", "/admin/companies/Acme");
    expect(screen.getByText("alice@example.com, bob@example.com")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
  });

  it("lists company website and AI filter dropdown", async () => {
    mockApi({
      "GET /api/admin/companies": {
        items: [
          { company: "Infosys", users: 0, user_emails: [], jobs: 9, applied: 0, search_filters: 0, last_seen: null,
            website: "https://barrigroup.example", location: "Bangalore",
            ai: { verdict: "genuine", confidence: 96, company_type: "it_services", summary: "A listed IT services company." } },
          { company: "Mystery Co", users: 0, user_emails: [], jobs: 1, applied: 0, search_filters: 0, last_seen: null, ai: null },
        ],
        total: 2, page: 1, page_size: 25,
      },
    });
    renderAt("/admin/companies", <Route path="/admin/companies" element={<AdminCompaniesPage />} />);
    expect(await screen.findByText("Infosys")).toBeInTheDocument();
    expect(screen.getByText("barrigroup.example")).toBeInTheDocument();
    const aiFilter = screen.getByRole("combobox", { name: "AI check filter" });
    expect(aiFilter).toBeInTheDocument();
    expect(aiFilter).toHaveDisplayValue("Any AI result");
    expect(screen.queryByRole("button", { name: "AI: scam" })).not.toBeInTheDocument();
    expect(screen.queryByText("Genuine")).not.toBeInTheDocument();
    expect(screen.queryByText("Checking…")).not.toBeInTheDocument();
  });

  it("opens Maps scrape modal and starts only when valid", async () => {
    let startedBody: Record<string, unknown> | null = null;
    mockApi({
      "GET /api/admin/companies": { items: [], total: 0, page: 1, page_size: 25 },
      "GET /api/admin/settings": adminSettings,
      "POST /api/admin/companies/maps-scrape-jobs": async (init?: RequestInit) => {
        startedBody = JSON.parse(String(init?.body || "{}"));
        return {
          id: "job-1",
          industry: "IT services",
          city: "Bangalore",
          state: "Karnataka",
          country: "India",
          limit: 100,
          attestation: true,
          status: "queued",
          stats: { searched: 0, parsed: 0, created: 0, updated: 0, skipped: 0, enriched: 0, errors: [] },
          error_message: "",
          started_at: null,
          finished_at: null,
          created_at: "2026-12-10T10:00:00+00:00",
        };
      },
      "GET /api/admin/companies/maps-scrape-jobs/job-1": {
        id: "job-1",
        industry: "IT services",
        city: "Bangalore",
        state: "Karnataka",
        country: "India",
        limit: 100,
        attestation: true,
        status: "running",
        stats: { searched: 1, parsed: 2, created: 1, updated: 0, skipped: 0, enriched: 1, errors: [] },
        error_message: "",
        started_at: "2026-12-10T10:00:01+00:00",
        finished_at: null,
        created_at: "2026-12-10T10:00:00+00:00",
      },
    });
    renderAt("/admin/companies", <Route path="/admin/companies" element={<AdminCompaniesPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: /Scrape companies/ }));
    expect(await screen.findByRole("heading", { name: /Scrape companies from Google Maps/ })).toBeInTheDocument();
    const start = screen.getByRole("button", { name: /Start scrape/ });
    expect(start).toBeDisabled();
    const country = screen.getByLabelText(/^Country/);
    expect(country).toBeDisabled();
    expect(country).toHaveValue("India");
    await userEvent.selectOptions(screen.getByLabelText(/Industry type/), "IT Services & Consulting");
    await userEvent.type(screen.getByLabelText(/^City/), "Bangalore");
    await userEvent.selectOptions(screen.getByLabelText(/State/), "Karnataka");
    await userEvent.click(screen.getByRole("checkbox"));
    expect(start).toBeEnabled();
    await userEvent.click(start);
    expect(startedBody).toMatchObject({
      industry: "IT Services & Consulting",
      city: "Bangalore",
      state: "Karnataka",
      country: "India",
      limit: 100,
      public_listing_attestation: true,
    });
    expect(await screen.findByRole("button", { name: /^Running$/ })).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: /^Stop$/ })).toBeInTheDocument();
  });

  it("Stop scrape calls cancel API", async () => {
    let cancelled = false;
    mockApi({
      "GET /api/admin/companies": { items: [], total: 0, page: 1, page_size: 25 },
      "GET /api/admin/settings": adminSettings,
      "POST /api/admin/companies/maps-scrape-jobs": {
        id: "job-stop",
        industry: "Retail",
        city: "Pune",
        state: "",
        country: "India",
        limit: 100,
        attestation: true,
        status: "queued",
        stats: { searched: 0, parsed: 0, created: 0, updated: 0, skipped: 0, enriched: 0, errors: [] },
        error_message: "",
        started_at: null,
        finished_at: null,
        created_at: "2026-12-10T10:00:00+00:00",
      },
      "GET /api/admin/companies/maps-scrape-jobs/job-stop": {
        id: "job-stop",
        industry: "Retail",
        city: "Pune",
        state: "",
        country: "India",
        limit: 100,
        attestation: true,
        status: "running",
        stats: { searched: 1, parsed: 0, created: 0, updated: 0, skipped: 0, enriched: 0, errors: [] },
        error_message: "",
        started_at: "2026-12-10T10:00:01+00:00",
        finished_at: null,
        created_at: "2026-12-10T10:00:00+00:00",
      },
      "POST /api/admin/companies/maps-scrape-jobs/job-stop/cancel": () => {
        cancelled = true;
        return {
          id: "job-stop",
          industry: "Retail",
          city: "Pune",
          state: "",
          country: "India",
          limit: 100,
          attestation: true,
          status: "cancelled",
          stats: { searched: 1, parsed: 0, created: 0, updated: 0, skipped: 0, enriched: 0, errors: [] },
          error_message: "",
          started_at: "2026-12-10T10:00:01+00:00",
          finished_at: "2026-12-10T10:00:05+00:00",
          created_at: "2026-12-10T10:00:00+00:00",
        };
      },
    });
    renderAt("/admin/companies", <Route path="/admin/companies" element={<AdminCompaniesPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: /Scrape companies/ }));
    await userEvent.selectOptions(screen.getByLabelText(/Industry type/), "E-commerce & Retail");
    await userEvent.type(screen.getByLabelText(/^City/), "Pune");
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: /Start scrape/ }));
    expect(await screen.findByRole("button", { name: /^Running$/ })).toBeInTheDocument();
    await userEvent.click(await screen.findByRole("button", { name: /^Stop$/ }));
    expect(cancelled).toBe(true);
  });

  it("Sync from jobs stays separate from Maps scrape", async () => {
    let imported = false;
    mockApi({
      "GET /api/admin/companies": { items: [], total: 0, page: 1, page_size: 25 },
      "POST /api/admin/companies/import": () => {
        imported = true;
        return {
          found: 9000, created: 3, already_listed: 2, with_website: 1,
          message: "Synced 3 new companies (1 from jobs, 2 from job sources). 2 already listed.",
        };
      },
    });
    renderAt("/admin/companies", <Route path="/admin/companies" element={<AdminCompaniesPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: /Sync from jobs/ }));
    expect(await screen.findByText(/Synced 3 new companies/)).toBeInTheDocument();
    expect(imported).toBe(true);
    expect(screen.queryByRole("heading", { name: /Scrape companies from Google Maps/ })).not.toBeInTheDocument();
  });

  it("lists companies and offers bulk profiling next to scrape", async () => {
    let bulkQueued = false;
    mockApi({
      "GET /api/admin/companies": {
        items: [{
          company: "Acme", users: 2, user_emails: ["alice@example.com"],
          jobs: 4, applied: 1, search_filters: 1, last_seen: "2026-10-10T08:00:00+00:00",
          website: "https://acme.example",
        }],
        total: 1, page: 1, page_size: 25,
        counts: { all: 1, pending: 1, approved: 0 },
      },
      "POST /api/admin/companies/enrich-bulk": () => {
        bulkQueued = true;
        return {
          queued: 0, skipped_ready: 0, skipped_running: 0, candidates: 0, scanned: 0,
          companies: [], background: true, status: "queuing",
          message: "Bulk profiling started in the background. Progress updates on this page.",
        };
      },
      "GET /api/admin/companies/enrich-bulk/status": {
        active: true, status: "running", total: 10, queued: 10, running: 7, done: 3, failed: 0,
        skipped_ready: 0, skipped_running: 0, skipped_no_website: 0, percent: 30,
        message: "Profiling in background: 3 of 10 done · 7 running…",
        started_at: "2026-12-11T10:00:00+00:00", finished_at: null,
      },
    });
    renderAt("/admin/companies", <Route path="/admin/companies" element={<AdminCompaniesPage />} />);
    expect(await screen.findByRole("heading", { name: "Companies" })).toBeInTheDocument();
    expect((await screen.findAllByText("Acme")).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: /Run AI check/ })).not.toBeInTheDocument();
    // Progress poll may already show the running button before click.
    const startBtn = screen.queryByRole("button", { name: /^Bulk profiling$/ });
    if (startBtn) {
      await userEvent.click(startBtn);
      await userEvent.click(await screen.findByRole("button", { name: /Queue profiling/ }));
      expect(await screen.findByText(/Bulk profiling started in the background/)).toBeInTheDocument();
      expect(bulkQueued).toBe(true);
    }
    expect(await screen.findByRole("button", { name: /Profiling 3\/10/ })).toBeInTheDocument();
  });

  it("lists every job in the catalogue and opens one in full", async () => {
    const verification = {
      verdict: "genuine", status: "genuine", label: "Genuine", tone: "green", score: 88, flags: [], signals: [], summary: "Looks real.",
      decision: "", decision_note: "", decided_at: null, checked_at: null, can_apply: true, needs_approval: false, blocked: false,
    };
    mockApi({
      "GET /api/admin/jobs": {
        items: [{
          id: "j1", title: "Cloud Engineer", company: "Infosys", location: "Bangalore", source: "naukri", job_url: "https://example.test/1",
          discovered_at: "2026-12-04T10:00:00+00:00", listing_status: "active", candidates_matched: 3, applied: 1, verification,
        }],
        total: 1, page: 1, page_size: 25, counts: { genuine: 1, doubt: 0, blocked: 0 },
        sources: [{ key: "naukri", count: 1 }], ai_pending: 0,
      },
      "GET /api/admin/jobs/j1": {
        id: "j1", title: "Cloud Engineer", company: "Infosys", location: "Bangalore", source: "naukri", job_url: "https://example.test/1",
        application_url: "", employer_website: "", discovered_at: "2026-12-04T10:00:00+00:00", posted_at: null, expires_at: null,
        employment_type: "", work_setting: "", experience_level: "", experience_min: null, experience_max: null, salary_min: null,
        salary_max: null, salary_currency: "", salary_period: "", education: "", industry: "", description: "Build cloud things.",
        responsibilities: "", required_skills: ["AWS"], preferred_skills: [], contacts: [], jd_status: "captured", listing_status: "active",
        verification, company_review: null, candidates_matched: 3, applied: 1,
      },
    });
    renderAt("/admin/jobs", <Route path="/admin/jobs" element={<AdminJobsPage />} />);
    expect(await screen.findByRole("heading", { name: "Jobs" })).toBeInTheDocument();
    expect(await screen.findByText("Cloud Engineer")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "View Cloud Engineer" }));
    expect(await screen.findByText("Build cloud things.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Re-check with AI/ })).toBeInTheDocument();
  });

  it("opens a company dashboard with jobs and a contact directory", async () => {
    mockApi({
      "GET /api/admin/companies/detail": {
        company: "Acme", users: 1, jobs: 2, applied: 3, search_filters: 1, locations: ["India"],
        location: "Bengaluru", website: "https://acme.example", industry: "Financial services",
        about: "Acme builds payments software.", last_seen: "2026-10-10T08:00:00+00:00",
        ai: null, trust: null, portals: [], job_source: null,
        profiling: { status: "idle", last_enriched_at: null, error: "", sources_scraped: 0 },
        source_pages: [], external_job_links: [],
        job_list: [{ id: "j1", title: "Backend Engineer", location: "India", job_url: "https://www.linkedin.com/jobs/view/1", applied: 3, other: 1, users: 1, last_seen: "2026-10-10T08:00:00+00:00" }],
        contacts: [{ name: "Priya Shah", email: "hiring@acme.com", phone: "+91 98450 11223", role: "Recruiter", link: "", jobs: [{ title: "Backend Engineer", job_url: "" }] }],
      },
      "POST /api/admin/companies/job-source": {
        company: "Acme", users: 1, jobs: 2, applied: 3, search_filters: 1, locations: ["India"],
        location: "Bengaluru", website: "https://acme.example", industry: "Financial services",
        about: "Acme builds payments software.", last_seen: "2026-10-10T08:00:00+00:00",
        ai: null, trust: null, portals: [],
        job_source: {
          key: "co-acme", name: "Acme careers", enabled: true, access_method: "browser_search",
          authorization_status: "approved", crawl_tier: "normal", discovered_count: 0, duplicate_count: 0,
          failure_count: 0, last_error: "", website_url: "https://acme.example", career_page_url: "",
          admin_verified: true, verified_company: true, company_name: "Acme",
        },
        job_list: [], contacts: [],
      },
    });
    renderAt("/admin/companies/Acme", <Route path="/admin/companies/:company" element={<AdminCompanyPage />} />);
    expect(await screen.findByRole("heading", { name: "Acme" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Overview" })).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /^Edit$/ }).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "Merge" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Profile$/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Approve & enable crawl/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Run AI check/i })).not.toBeInTheDocument();
    expect(screen.getByText("Automation funnel")).toBeInTheDocument();
    expect(screen.getAllByText("Profile").length).toBeGreaterThan(0);
    expect(screen.getByText("Web intelligence")).toBeInTheDocument();
    expect(screen.getByText("Status")).toBeInTheDocument();
    expect(screen.getAllByText("Bengaluru").length).toBeGreaterThan(0);
    expect(screen.getAllByText("acme.example").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Acme builds payments software.").length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole("button", { name: /Jobs \(\d+\)/ }));
    expect(screen.getAllByText("Backend Engineer").length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole("button", { name: /Contacts \(\d+\)/ }));
    expect(screen.getByText("Priya Shah")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "hiring@acme.com" })).toHaveAttribute("href", "mailto:hiring@acme.com");
    expect(screen.getByText("+91 98450 11223")).toBeInTheDocument();
    expect(screen.getAllByText("Contact directory").length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole("button", { name: /Trust \(\d+\)/ }));
    expect(screen.getByText("No trust record")).toBeInTheDocument();
    expect(screen.getByText("No portals linked")).toBeInTheDocument();
  });

  it("opens a prerequisite modal when profiling without a website, then saves and starts", async () => {
    const detail = {
      company: "Bare Co", users: 0, jobs: 0, applied: 0, search_filters: 0, locations: [],
      location: "", website: "", industry: "", about: "", last_seen: null,
      ai: null, trust: null, portals: [], job_source: null,
      profiling: { status: "idle", last_enriched_at: null, error: "", sources_scraped: 0 },
      source_pages: [], external_job_links: [], job_list: [], contacts: [],
    };
    let websiteSaved = "";
    const calls = mockApi({
      "GET /api/admin/companies/detail": () => ({ ...detail, website: websiteSaved }),
      "PUT /api/admin/companies/detail": (init?: RequestInit) => {
        const body = JSON.parse(String(init?.body || "{}")) as { website?: string; company_name?: string };
        websiteSaved = String(body.website || "");
        return { company: body.company_name || "Bare Co", website: websiteSaved, location: "", industry: "", about: "" };
      },
      "POST /api/admin/companies/enrich": () => ({
        ...detail,
        website: websiteSaved,
        profiling: { status: "running", last_enriched_at: null, error: "", sources_scraped: 0 },
      }),
    });
    renderAt("/admin/companies/Bare%20Co", <Route path="/admin/companies/:company" element={<AdminCompanyPage />} />);
    expect(await screen.findByRole("heading", { name: "Bare Co" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /^Profile$/ }));
    const dialog = await openDialog();
    expect(within(dialog).getByText(/Before profiling/i)).toBeInTheDocument();
    expect(calls.some((c) => c.key === "POST /api/admin/companies/enrich")).toBe(false);
    const website = within(dialog).getByLabelText(/^Website$/i);
    await userEvent.clear(website);
    await userEvent.type(website, "https://bareco.example");
    await userEvent.click(within(dialog).getByRole("button", { name: /Save & start profiling/i, hidden: true }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "PUT /api/admin/companies/detail")).toBe(true));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/admin/companies/enrich")).toBe(true));
    expect(calls.find((c) => c.key === "PUT /api/admin/companies/detail")?.body).toMatchObject({
      website: "https://bareco.example",
    });
    expect(calls.find((c) => c.key === "POST /api/admin/companies/enrich")?.body).toMatchObject({
      website: "https://bareco.example",
    });
  });

  it("starts company profiling immediately when name and website are already set", async () => {
    const detail = {
      company: "Acme", users: 0, jobs: 0, applied: 0, search_filters: 0, locations: [],
      location: "Bengaluru", website: "https://acme.example", industry: "", about: "", last_seen: null,
      ai: null, trust: null, portals: [], job_source: null,
      profiling: { status: "idle", last_enriched_at: null, error: "", sources_scraped: 0 },
      source_pages: [], external_job_links: [], job_list: [], contacts: [],
    };
    const calls = mockApi({
      "GET /api/admin/companies/detail": detail,
      "POST /api/admin/companies/enrich": () => ({
        ...detail,
        profiling: { status: "running", last_enriched_at: null, error: "", sources_scraped: 0 },
      }),
    });
    renderAt("/admin/companies/Acme", <Route path="/admin/companies/:company" element={<AdminCompanyPage />} />);
    expect(await screen.findByRole("heading", { name: "Acme" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /^Profile$/ }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/admin/companies/enrich")).toBe(true));
    expect(document.querySelector("dialog")).toBeNull();
    expect(calls.some((c) => c.key === "PUT /api/admin/companies/detail")).toBe(false);
  });

  it("creates an institute from the list page", async () => {
    const created = {
      id: "i1", name: "Acme College", email: "dean@acme.edu", contact_name: "", phone: "",
      institute_type: "OTHER", gstin: "", pan_number: "", status: "active", partner_id: null, source: "admin",
      settings: {}, seats: { total: 0, available: 0, assigned: 0, by_status: {} }, created_at: "2026-10-09T00:00:00+00:00",
    };
    const calls = mockApi({
      "GET /api/admin/institutes": { items: [], total: 0, page: 1, page_size: 20 },
      "POST /api/admin/institutes": (init?: RequestInit) => ({ ...created, ...JSON.parse(String(init?.body)) }),
    });
    renderAt("/admin/institutes", <>
      <Route path="/admin/institutes" element={<AdminInstitutesPage />} />
      <Route path="/admin/institutes/:id" element={<p>institute detail</p>} />
    </>);
    await userEvent.click(await screen.findByRole("button", { name: "Add institute" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText("Institute name"), "Acme College");
    await userEvent.type(within(dialog).getByLabelText("Email"), "dean@acme.edu");
    await userEvent.type(within(dialog).getByLabelText("Password"), "correct horse battery");
    await userEvent.click(within(dialog).getByRole("button", { name: "Add institute" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/admin/institutes")).toBe(true));
    expect(calls.find((c) => c.key === "POST /api/admin/institutes")?.body).toMatchObject({
      name: "Acme College", email: "dean@acme.edu", approve: true,
    });
    expect(await screen.findByText("institute detail")).toBeInTheDocument();
  });

  it("lists institutes with view, edit, and disable actions", async () => {
    mockApi({
      "GET /api/admin/institutes": {
        items: [{
          id: "i1", name: "Riverside Training", email: "priya.riverside@example.com", contact_name: "Priya Dean",
          phone: "", institute_type: "TRAINING_CENTRE", gstin: "", pan_number: "", status: "active",
          partner_id: null, source: "admin", settings: {},
          seats: { total: 20, available: 20, assigned: 0, by_status: {} }, created_at: "2026-10-09T00:00:00+00:00",
        }],
        total: 1, page: 1, page_size: 20,
      },
    });
    renderAt("/admin/institutes", <Route path="/admin/institutes" element={<AdminInstitutesPage />} />);
    expect(await screen.findByText("Riverside Training")).toBeInTheDocument();
    expect(screen.getByText("None yet")).toBeInTheDocument();
    expect(screen.getByText(/Training centre/)).toBeInTheDocument();
    expect(screen.getByText(/Created by admin/)).toBeInTheDocument();
    expect(screen.getByText("Contact Priya Dean")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View" })).toHaveAttribute("href", "/admin/institutes/i1");
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Disable" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Enable" })).not.toBeInTheDocument();
  });

  it("edits an institute from the list", async () => {
    const institute = {
      id: "i1", name: "Riverside Training", email: "priya.riverside@example.com", contact_name: "Priya Dean",
      phone: "111", institute_type: "TRAINING_CENTRE", gstin: "", pan_number: "", status: "active",
      partner_id: null, source: "admin", settings: {},
      seats: { total: 20, available: 20, assigned: 0, by_status: {} }, created_at: "2026-10-09T00:00:00+00:00",
    };
    const calls = mockApi({
      "GET /api/admin/institutes": { items: [institute], total: 1, page: 1, page_size: 20 },
      "PUT /api/admin/institutes/i1": (init?: RequestInit) => ({ ...institute, ...JSON.parse(String(init?.body)) }),
    });
    renderAt("/admin/institutes", <Route path="/admin/institutes" element={<AdminInstitutesPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.clear(within(dialog).getByLabelText("Institute name"));
    await userEvent.type(within(dialog).getByLabelText("Institute name"), "Harbor Training");
    await userEvent.click(within(dialog).getByRole("button", { name: "Save changes" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "PUT /api/admin/institutes/i1")).toBe(true));
    expect(calls.find((c) => c.key === "PUT /api/admin/institutes/i1")?.body).toMatchObject({
      name: "Harbor Training", contact_name: "Priya Dean", phone: "111",
    });
  });

  it("disables an active campus from the list", async () => {
    const institute = {
      id: "i1", name: "Riverside Training", email: "priya.riverside@example.com", contact_name: "Priya Dean",
      phone: "", institute_type: "TRAINING_CENTRE", gstin: "", pan_number: "", status: "active",
      partner_id: null, source: "admin", settings: {},
      seats: { total: 20, available: 20, assigned: 0, by_status: {} }, created_at: "2026-10-09T00:00:00+00:00",
    };
    let status = "active";
    mockApi({
      "GET /api/admin/institutes": () => ({
        items: [{ ...institute, status }], total: 1, page: 1, page_size: 20,
      }),
      "POST /api/admin/institutes/i1/status": (init?: RequestInit) => {
        status = JSON.parse(String(init?.body)).status;
        return { ...institute, status };
      },
    });
    renderAt("/admin/institutes", <Route path="/admin/institutes" element={<AdminInstitutesPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Disable" }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Disable" }));
    expect(await screen.findByRole("button", { name: "Enable" })).toBeInTheDocument();
  });

  it("enables a suspended campus from the list", async () => {
    const institute = {
      id: "i1", name: "Riverside Training", email: "priya.riverside@example.com", contact_name: "Priya Dean",
      phone: "", institute_type: "TRAINING_CENTRE", gstin: "", pan_number: "", status: "suspended",
      partner_id: null, source: "admin", settings: {},
      seats: { total: 20, available: 20, assigned: 0, by_status: {} }, created_at: "2026-10-09T00:00:00+00:00",
    };
    let status = "suspended";
    mockApi({
      "GET /api/admin/institutes": () => ({
        items: [{ ...institute, status }], total: 1, page: 1, page_size: 20,
      }),
      "POST /api/admin/institutes/i1/status": (init?: RequestInit) => {
        status = JSON.parse(String(init?.body)).status;
        return { ...institute, status };
      },
    });
    renderAt("/admin/institutes", <Route path="/admin/institutes" element={<AdminInstitutesPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Enable" }));
    expect(await screen.findByRole("button", { name: "Disable" })).toBeInTheDocument();
  });

  it("shows a complete institute dashboard", async () => {
    const seats = { total: 10, available: 8, assigned: 2, by_status: { purchased: 8, assigned: 2, suspended: 0, released: 0, expired: 0 } };
    const institute = {
      id: "i1", name: "Riverside Training", email: "priya.riverside@example.com", contact_name: "Priya Rao",
      phone: "999", institute_type: "TRAINING_CENTRE", gstin: "", pan_number: "", status: "active",
      partner_id: null, source: "admin", settings: { timezone: "Asia/Kolkata", notify_invites: true,
        notify_acceptances: true, notify_low_seats: true, low_seat_threshold: 3, invite_expiry_days: 7, invite_note: "" },
      seats, created_at: "2026-10-09T00:00:00+00:00",
    };
    const sub = {
      id: "s1", plan: { code: "campus", name: "Campus", price_cents: 49900, currency: "INR", interval: "month" },
      status: "active" as const, provider: "razorpay", current_period_start: "2026-10-01T00:00:00+00:00",
      current_period_end: "2026-11-01T00:00:00+00:00", cancel_at_period_end: false, created_at: "2026-10-01T00:00:00+00:00",
    };
    const student = {
      id: "a1", candidate_email: "student@example.com", student_user_id: "u9", seat_id: "seat1",
      status: "active", note: "", accepted_at: "2026-10-09T00:00:00+00:00", released_at: null,
      created_at: "2026-10-08T00:00:00+00:00",
    };
    const detail: AdminInstituteDetail = {
      institute,
      dashboard: {
        institute, subscription: sub, students: 1, pending_invites: 0, seats,
        activity: { searched: 0, applied: 0, skipped: 0, failed: 0, success_rate: null, daily: [] },
        recent_assignments: [student],
      },
      login: {
        id: "u2", email: "priya.riverside@example.com", first_name: "Priya", last_name: "Rao",
        is_active: true, is_verified: true, last_login_at: null, created_at: "2026-10-09T00:00:00+00:00",
      },
      partner: null,
      subscription: sub,
      subscriptions: [sub],
      payments: [{ id: "pay1", amount_cents: 499000, currency: "INR", status: "captured", method: "card", description: "Campus", paid_at: "2026-10-01T00:00:00+00:00" }],
      students: [student],
      invitations: [],
      seats: { counts: seats, items: [{ id: "seat1", subscription_id: "s1", status: "assigned", created_at: "2026-10-01T00:00:00+00:00" }] },
      reports: {
        seats,
        assignments_by_status: { invited: 0, pending_candidate_acceptance: 0, active: 1, rejected: 0, suspended: 0, released: 0, expired: 0, cancelled: 0 },
        placement: {
          students: 1, students_with_applications: 0, students_applied: 0,
          applications_by_status: {}, searched: 0, applied: 0, failed: 0, skipped: 0,
          success_rate: null, average_applications_per_student: 0, daily: [],
          top_companies: [], per_student: [], recent_applications: [],
        },
      },
      members: [{ id: "m1", user_id: "u2", email: "priya.riverside@example.com", name: "Priya Rao", role: "admin", status: "active" }],
      commissions: [],
    };
    mockApi({
      "GET /api/admin/institutes/i1": detail,
      "GET /api/admin/institutes/i1/domains": { items: [], total: 0, page: 1, page_size: 20 },
    });
    renderAt("/admin/institutes/i1", <Route path="/admin/institutes/:id" element={<AdminInstitutePage />} />);
    expect(await screen.findByRole("heading", { name: "Riverside Training" })).toBeInTheDocument();
    expect(screen.getByText("Active students")).toBeInTheDocument();
    expect(screen.getByText("student@example.com")).toBeInTheDocument();
    expect(screen.getAllByText("Priya Rao").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Suspend" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Log in as" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reset password" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Grant campus seats" })).not.toBeInTheDocument();
  });

  it("creates a partner from the list page", async () => {
    const created = {
      id: "p1", user_id: "u2", organization: "Ally Partners", contact_name: "", phone: "",
      referral_code: "ABCD1234", status: "approved", kyc_status: "not_required",
      commission_mode: "percent_payment", commission_bps: 0, commission_flat_cents: 0,
      gstin: "", pan_number: "", payout_account: "", payout_ifsc: "",
    };
    const calls = mockApi({
      "GET /api/admin/partners": { items: [], total: 0, page: 1, page_size: 20 },
      "POST /api/admin/partners": (init?: RequestInit) => ({ ...created, ...JSON.parse(String(init?.body)) }),
    });
    renderAt("/admin/partners", <>
      <Route path="/admin/partners" element={<AdminPartnersPage />} />
      <Route path="/admin/partners/:id" element={<p>partner detail</p>} />
    </>);
    await userEvent.click(await screen.findByRole("button", { name: "Add partner" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText("Organisation"), "Ally Partners");
    await userEvent.type(within(dialog).getByLabelText("Email"), "ally@example.com");
    await userEvent.type(within(dialog).getByLabelText("Password"), "correct horse battery");
    await userEvent.click(within(dialog).getByRole("button", { name: "Add partner" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/admin/partners")).toBe(true));
    expect(calls.find((c) => c.key === "POST /api/admin/partners")?.body).toMatchObject({
      organization: "Ally Partners", email: "ally@example.com", approve: true,
    });
    expect(await screen.findByText("partner detail")).toBeInTheDocument();
  });

  it("lists partners with view, edit, and disable actions", async () => {
    mockApi({
      "GET /api/admin/partners": {
        items: [{
          id: "p1", user_id: "u3", organization: "West Coast Referral", contact_name: "Alex West",
          phone: "555", referral_code: "WCR1", status: "approved", kyc_status: "not_required",
          commission_mode: "percent_payment", commission_bps: 1000, commission_flat_cents: 0,
          gstin: "", pan_number: "", payout_account: "", payout_ifsc: "",
          kyc_documents: [], click_count: 0, wallet: { accrued_cents: 0, approved_cents: 0, available_cents: 0 },
          created_at: "2026-10-09T00:00:00+00:00",
        }],
        total: 1, page: 1, page_size: 20,
      },
    });
    renderAt("/admin/partners", <>
      <Route path="/admin/partners" element={<AdminPartnersPage />} />
      <Route path="/admin/partners/:id" element={<p>partner detail</p>} />
    </>);
    expect(await screen.findByText("West Coast Referral")).toBeInTheDocument();
    expect(screen.getByText("Alex West")).toBeInTheDocument();
    expect(screen.getByText("Code WCR1")).toBeInTheDocument();
    expect(screen.getByText("10% of placement fee")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View" })).toHaveAttribute("href", "/admin/partners/p1");
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Disable" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Enable" })).not.toBeInTheDocument();
  });

  it("edits a partner from the list", async () => {
    const partner = {
      id: "p1", user_id: "u3", organization: "West Coast Referral", contact_name: "Alex West",
      phone: "555", referral_code: "WCR1", status: "approved", kyc_status: "not_required",
      commission_mode: "percent_payment", commission_bps: 1000, commission_flat_cents: 0,
      gstin: "", pan_number: "", payout_account: "", payout_ifsc: "",
      kyc_documents: [], click_count: 0, wallet: { accrued_cents: 0, approved_cents: 0, available_cents: 0 },
      created_at: "2026-10-09T00:00:00+00:00",
    };
    const calls = mockApi({
      "GET /api/admin/partners": { items: [partner], total: 1, page: 1, page_size: 20 },
      "PUT /api/admin/partners/p1": (init?: RequestInit) => ({ ...partner, ...JSON.parse(String(init?.body)) }),
    });
    renderAt("/admin/partners", <Route path="/admin/partners" element={<AdminPartnersPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.clear(within(dialog).getByLabelText("Organisation"));
    await userEvent.type(within(dialog).getByLabelText("Organisation"), "Pacific Referral");
    await userEvent.click(within(dialog).getByRole("button", { name: "Save changes" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "PUT /api/admin/partners/p1")).toBe(true));
    expect(calls.find((c) => c.key === "PUT /api/admin/partners/p1")?.body).toMatchObject({
      organization: "Pacific Referral",
      contact_name: "Alex West",
      phone: "555",
      commission_mode: "percent_payment",
      commission_bps: 1000,
      commission_flat_cents: 0,
      status: "approved",
      kyc_status: "not_required",
    });
  });

  it("disables an approved partner from the list", async () => {
    const partner = {
      id: "p1", user_id: "u3", organization: "West Coast Referral", contact_name: "Alex West",
      phone: "", referral_code: "WCR1", status: "approved", kyc_status: "not_required",
      commission_mode: "percent_payment", commission_bps: 0, commission_flat_cents: 0,
      gstin: "", pan_number: "", payout_account: "", payout_ifsc: "",
      kyc_documents: [], click_count: 0, wallet: { accrued_cents: 0, approved_cents: 0, available_cents: 0 },
      created_at: "2026-10-09T00:00:00+00:00",
    };
    let status = "approved";
    mockApi({
      "GET /api/admin/partners": () => ({
        items: [{ ...partner, status }], total: 1, page: 1, page_size: 20,
      }),
      "POST /api/admin/partners/p1/status": (init?: RequestInit) => {
        status = JSON.parse(String(init?.body)).status;
        return { ...partner, status };
      },
    });
    renderAt("/admin/partners", <Route path="/admin/partners" element={<AdminPartnersPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Disable" }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Disable" }));
    expect(await screen.findByRole("button", { name: "Enable" })).toBeInTheDocument();
  });

  it("enables a suspended partner from the list", async () => {
    const partner = {
      id: "p1", user_id: "u3", organization: "West Coast Referral", contact_name: "Alex West",
      phone: "", referral_code: "WCR1", status: "suspended", kyc_status: "not_required",
      commission_mode: "percent_payment", commission_bps: 0, commission_flat_cents: 0,
      gstin: "", pan_number: "", payout_account: "", payout_ifsc: "",
      kyc_documents: [], click_count: 0, wallet: { accrued_cents: 0, approved_cents: 0, available_cents: 0 },
      created_at: "2026-10-09T00:00:00+00:00",
    };
    let status = "suspended";
    mockApi({
      "GET /api/admin/partners": () => ({
        items: [{ ...partner, status }], total: 1, page: 1, page_size: 20,
      }),
      "POST /api/admin/partners/p1/status": (init?: RequestInit) => {
        status = JSON.parse(String(init?.body)).status;
        return { ...partner, status };
      },
    });
    renderAt("/admin/partners", <Route path="/admin/partners" element={<AdminPartnersPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Enable" }));
    expect(await screen.findByRole("button", { name: "Disable" })).toBeInTheDocument();
  });

  it("shows a complete partner dashboard", async () => {
    const partner = {
      id: "p1", user_id: "u3", organization: "West Coast Referral", contact_name: "Alex West",
      phone: "888", referral_code: "WEST01", status: "approved", kyc_status: "not_required",
      commission_mode: "percent_payment", commission_bps: 2000, commission_flat_cents: 0,
      gstin: "", pan_number: "", payout_account: "", payout_ifsc: "",
      kyc_documents: [] as { filename: string; note: string; uploaded_at: string }[],
      click_count: 4, wallet: { accrued_cents: 0, approved_cents: 0, available_cents: 0 },
      created_at: "2026-10-09T00:00:00+00:00",
    };
    const campus = {
      id: "i2", name: "Harbor College", email: "dean@harbor.edu", contact_name: "", phone: "",
      institute_type: "COLLEGE", gstin: "", pan_number: "", status: "active", partner_id: "p1",
      source: "partner", settings: {}, seats: { total: 10, available: 10, assigned: 0, by_status: {} },
      created_at: "2026-10-09T00:00:00+00:00",
    };
    const detail: AdminPartnerDetail = {
      partner, institutes: 1, recent_institutes: [campus], recent_commissions: [], referral_path: "/r/WEST01",
      login: {
        id: "u3", email: "alex.west@example.com", first_name: "Alex", last_name: "West",
        is_active: true, is_verified: true, last_login_at: null, created_at: "2026-10-09T00:00:00+00:00",
      },
      institute_list: [campus],
      commissions: [],
      payouts: [],
      campaigns: [],
      reports: {
        institutes_by_status: { pending: 0, active: 1, suspended: 0, closed: 0 },
        commissions_by_status: { accrued: 0, approved: 0, void: 0 },
        payouts_by_status: { requested: 0, approved: 0, paid: 0, rejected: 0 },
      },
    };
    mockApi({ "GET /api/admin/partners/p1": detail });
    renderAt("/admin/partners/p1", <Route path="/admin/partners/:id" element={<AdminPartnerPage />} />);
    expect(await screen.findByRole("heading", { name: "West Coast Referral" })).toBeInTheDocument();
    expect(screen.getAllByText("Campuses").length).toBeGreaterThan(0);
    expect(screen.getByText("Harbor College")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mark active" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Log in as" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reset password" })).toBeInTheDocument();
  });

  it("asks before approving a portal and sends the basis the admin typed", async () => {
    const calls = mockApi({
      "GET /api/admin/portals": { items: [{ id: "po1", host: "careers.acme.com", ats_type: "custom", status: "pending", success_count: 0, fail_count: 0, company_key: "acme", company_name: "Acme", discovered_via: "paste", account_policy: "" }] },
      "GET /api/admin/portals/pending": { items: [] },
      "GET /api/admin/portals/trust": { items: [] },
      "GET /api/admin/portals/job-sources": { items: [] },
      "GET /api/admin/portals/job-sources/view": { items: [] },
      "GET /api/admin/portals/telegram": { configured: false, allowlist: [] },
      "GET /api/admin/portals/platform-accounts": { items: [] },
      "GET /api/admin/portals/global-tasks": { items: [] },
      "GET /api/admin/portals/tasks/global": { items: [] },
      "GET /api/admin/portals/mail-log": { items: [] },
      "GET /api/admin/portals/destinations": { items: [] },
      "POST /api/admin/portals/po1/approve": {},
    });
    const sent = () => calls.find((c) => c.key === "POST /api/admin/portals/po1/approve")?.body as Record<string, unknown> | undefined;
    renderAt("/admin/portals", <Route path="/admin/portals" element={<PortalsPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Approve" }));
    expect(sent()).toBeUndefined();
    const dialog = await openDialog();
    const basis = within(dialog).getByLabelText("Permission basis");
    await userEvent.clear(basis);
    await userEvent.type(basis, "Public careers page reviewed");
    await userEvent.click(within(dialog).getByRole("button", { name: "Approve", hidden: true }));
    await vi.waitFor(() => expect(sent()).toBeDefined());
    expect(sent()?.permission_basis).toBe("Public careers page reviewed");
  });

  it("views a pending portal company profile and can start a scrape", async () => {
    const portal = {
      id: "po-chat",
      host: "www.chaturlocal.com",
      ats_type: "custom",
      status: "pending",
      success_count: 0,
      fail_count: 0,
      company_key: "co-chaturlocal",
      company_name: "Co Chaturlocal",
      discovered_via: "ingest:co-chaturlocal",
      account_policy: "",
      career_url: "https://www.chaturlocal.com/careers",
    };
    const companyDetail = {
      company: "Co Chaturlocal",
      users: 0,
      jobs: 0,
      applied: 0,
      search_filters: 0,
      locations: [],
      location: "",
      last_seen: null,
      job_list: [],
      contacts: [],
      website: "",
      industry: "",
      about: "",
      profiling: { status: "idle", last_enriched_at: null, error: "", sources_scraped: 0 },
      source_pages: [],
      external_job_links: [],
      ai: null,
      trust: null,
      portals: [],
    };
    let enriched = false;
    const calls = mockApi({
      "GET /api/admin/portals": { items: [portal] },
      "GET /api/admin/portals/pending": { items: [portal] },
      "GET /api/admin/portals/trust": { items: [] },
      "GET /api/admin/portals/job-sources": { items: [] },
      "GET /api/admin/portals/job-sources/view": { items: [] },
      "GET /api/admin/portals/telegram": { configured: false, allowlist: [] },
      "GET /api/admin/portals/platform-accounts": { items: [] },
      "GET /api/admin/portals/global-tasks": { items: [] },
      "GET /api/admin/portals/tasks/global": { items: [] },
      "GET /api/admin/portals/mail-log": { items: [] },
      "GET /api/admin/portals/destinations": { items: [] },
      "GET /api/admin/companies/detail": companyDetail,
      "PUT /api/admin/companies/detail": { company: "Co Chaturlocal", website: "https://www.chaturlocal.com", location: "", industry: "", about: "" },
      "POST /api/admin/companies/enrich": () => {
        enriched = true;
        return { ...companyDetail, profiling: { status: "running", last_enriched_at: null, error: "", sources_scraped: 0 } };
      },
    });
    renderAt("/admin/portals", <Route path="/admin/portals" element={<PortalsPage />} />);
    const pendingCard = (await screen.findByText("www.chaturlocal.com · custom")).closest("li");
    expect(pendingCard).toBeTruthy();
    await userEvent.click(within(pendingCard as HTMLElement).getByRole("button", { name: "View" }));
    const dialog = await openDialog();
    expect(within(dialog).getByText(/company profile/i)).toBeInTheDocument();
    expect(within(dialog).getByText(/Missing:/i)).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: /Run scrape/i }));
    await vi.waitFor(() => expect(enriched).toBe(true));
    expect(calls.some((c) => c.key === "POST /api/admin/companies/enrich")).toBe(true);
    expect(within(dialog).getByRole("button", { name: /Add \/ edit manually/i })).toBeInTheDocument();
  });

  it("refunds a payment only after a reason is given", async () => {
    const calls = mockApi({
      "GET /api/admin/analytics": { revenue_30d_cents: {}, subscriptions: { past_due: 0, by_plan: [] } },
      "GET /api/admin/payments": {
        items: [{ id: "pay1", user_id: "u1", user_email: "alice@example.com", amount_cents: 49900, currency: "INR", status: "captured", method: "card", description: "Starter", paid_at: "2026-10-01T00:00:00+00:00", provider: "razorpay", refunded_cents: 0 }],
        total: 1, page: 1, page_size: 25,
      },
      "POST /api/admin/payments/pay1/refund": {},
    });
    renderAt("/admin/payments", <Route path="/admin/payments" element={<AdminPaymentsPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Refund" }));
    const dialog = await openDialog();
    const confirm = within(dialog).getByRole("button", { name: /^Refund/, hidden: true });
    expect(confirm).toBeDisabled();
    await userEvent.type(within(dialog).getByLabelText(/Reason/), "Duplicate charge");
    await userEvent.click(confirm);
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/admin/payments/pay1/refund")).toBe(true));
    expect(calls.find((c) => c.key === "POST /api/admin/payments/pay1/refund")?.body).toMatchObject({ reason: "Duplicate charge" });
  });

  it("lists entitlements and revokes one after confirming", async () => {
    let revoked = false;
    mockApi({
      "GET /api/admin/entitlements": {
        items: [{ id: "en1", user_id: "u1", user_email: "alice@example.com", sku: "interview-pack", status: "active", source_type: "admin", source_id: "x", starts_at: "2026-10-01T00:00:00+00:00", ends_at: null, limits: {} }],
        total: 1, page: 1, page_size: 25,
      },
      "POST /api/admin/entitlements/en1/revoke": () => { revoked = true; return {}; },
    });
    renderAt("/admin/entitlements", <Route path="/admin/entitlements" element={<AdminEntitlementsPage />} />);
    expect(await screen.findByText("interview-pack")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Revoke" }));
    expect(revoked).toBe(false);
    await userEvent.click(within(await openDialog()).getByRole("button", { name: "Revoke", hidden: true }));
    await vi.waitFor(() => expect(revoked).toBe(true));
  });

  it("suspends a job source only after the confirmation dialog", async () => {
    let suspended = false;
    mockApi({
      "GET /api/admin/job-sources": { items: [{
        key: "feed1", name: "Acme feed", access_method: "public_feed", authorized_url: "https://acme.example/jobs.rss", authorization_status: "approved",
        enabled: true, credential_configured: false, discovered_count: 3, duplicate_count: 0, failure_count: 0, last_success_at: null, last_error: "", suspension_reason: "",
        permission_status: "operator_recorded", permission_basis: "", terms_reference: "", robots_decision: "allow",
      }] },
      "GET /api/admin/job-sources/health": {
        discovery_enabled: false, sources_total: 1, sources_enabled: 1, sources_approved: 1,
        last_success_at: null, failure_count: 0, rate_limit_count: 0, running: 0,
      },
      "POST /api/admin/job-sources/feed1/suspend": () => { suspended = true; return {}; },
    });
    renderAt("/admin/job-sources", <Route path="/admin/job-sources" element={<AdminJobSourcesPage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Suspend" }));
    expect(suspended).toBe(false);
    await userEvent.click(within(await openDialog()).getByRole("button", { name: "Suspend", hidden: true }));
    await vi.waitFor(() => expect(suspended).toBe(true));
  });

  it("does not offer add-source forms on the job sources page", async () => {
    mockApi({
      "GET /api/admin/job-sources": { items: [] },
      "GET /api/admin/job-sources/health": {
        discovery_enabled: false, sources_total: 0, sources_enabled: 0, sources_approved: 0,
        last_success_at: null, failure_count: 0, rate_limit_count: 0, running: 0,
      },
    });
    renderAt("/admin/job-sources", <Route path="/admin/job-sources" element={<AdminJobSourcesPage />} />);
    expect(await screen.findByRole("heading", { name: "Job sources" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add source" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add Telegram channel" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/Channel @username/i)).not.toBeInTheDocument();
  });

  it("shows formal scrape error alerts instead of raw Playwright text", async () => {
    mockApi({
      "GET /api/admin/job-sources": { items: [{
        key: "board1", name: "1Munk", access_method: "browser_search", authorized_url: "https://www.1munk.com/",
        authorization_status: "approved", enabled: true, credential_configured: false,
        discovered_count: 0, duplicate_count: 0, failure_count: 2, last_success_at: null,
        last_error: "Browser.new_context: Target page, context or browser has been closed",
        suspension_reason: "",
      }] },
    });
    renderAt("/admin/job-sources", <Route path="/admin/job-sources" element={<AdminJobSourcesPage />} />);
    expect(await screen.findByText("Last scrape failed")).toBeInTheDocument();
    expect(screen.getByText(/browser session closed while opening this job board/i)).toBeInTheDocument();
    expect(screen.queryByText(/Browser\.new_context/i)).not.toBeInTheDocument();
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });
});
