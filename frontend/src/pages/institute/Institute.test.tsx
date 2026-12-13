import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../../components/Toast";
import type { Institute, InstituteAssignment } from "../../types";
import { InstitutePlacementsPage, InstituteProfilePage, InstituteReportsPage, InstituteSettingsPage, InstituteStudentsPage } from "./Pages";

const seats = { total: 10, available: 8, assigned: 2, by_status: {} };
const campus: Institute = {
  id: "i1", name: "Riverside Training", email: "priya.riverside@example.com", contact_name: "Priya Dean",
  phone: "111", institute_type: "COLLEGE", gstin: "", pan_number: "", status: "active",
  partner_id: null, source: "admin",
  settings: { timezone: "Asia/Kolkata", notify_invites: true, notify_acceptances: true, notify_low_seats: true,
    low_seat_threshold: 3, invite_expiry_days: 7, invite_note: "", custom_domain: "", frontend_theme: "ocean" },
  seats, created_at: "2026-10-09T00:00:00+00:00",
};
const dash = {
  institute: campus,
  subscription: null,
  students: 1,
  pending_invites: 0,
  seats,
  activity: { searched: 0, applied: 0, skipped: 0, failed: 0, success_rate: null, daily: [] },
  recent_assignments: [],
};

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });

function mockApi(routes: Record<string, unknown | ((init?: RequestInit) => unknown)>) {
  const calls: { key: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
    calls.push({ key, body: typeof init?.body === "string" ? JSON.parse(init.body) : undefined });
    if (!(key in routes)) throw new Error(`unexpected request: ${key}`);
    const value = routes[key];
    return ok(typeof value === "function" ? (value as (i?: RequestInit) => unknown)(init) : value);
  }));
  return calls;
}

function renderPage(ui: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter><ToastProvider>{ui}</ToastProvider></MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("institute portal wiring", () => {
  it("has no subscription page and bills per candidate advance on the Students page", async () => {
    const pages = await import("./Pages");
    expect("InstituteSubscriptionPage" in pages).toBe(false);
    expect("InstituteSeatsPage" in pages).toBe(false);
    mockApi({
      "GET /api/institute/dashboard": dash,
      "GET /api/institute/students": { items: [], total: 0, page: 1, page_size: 20 },
    });
    renderPage(<InstituteStudentsPage />);
    expect(await screen.findByRole("heading", { name: "Students" })).toBeInTheDocument();
    expect(screen.queryByText(/monthly total/i)).toBeNull();
    expect(screen.queryByText(/pays \/ month/i)).toBeNull();
    expect(screen.queryByText(/Campus roster · pay per candidate/i)).toBeNull();
    await userEvent.click((await screen.findAllByRole("button", { name: "Add student" }))[0]);
    const dialog = await screen.findByRole("dialog");
    await userEvent.selectOptions(within(dialog).getByLabelText("Student type"), "non_it_fresher");
    expect(within(dialog).getByText("₹50,000")).toBeInTheDocument();
    expect(within(dialog).getByText("GST 18%")).toBeInTheDocument();
    expect(within(dialog).getByText("Advance due now, 10%")).toBeInTheDocument();
    expect(within(dialog).getByText("₹5,900")).toBeInTheDocument();
  });

  it("saves the campus settings from the form", async () => {
    const calls = mockApi({
      "GET /api/institute/profile": campus,
      "PUT /api/institute/settings": campus,
    });
    const user = userEvent.setup({ delay: null });
    renderPage(<InstituteSettingsPage />);
    expect(screen.queryByRole("button", { name: "Invitations" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Home page" })).toBeNull();
    expect(screen.queryByLabelText("Default invite note")).toBeNull();
    expect(screen.queryByLabelText("Invite expiry (days)")).toBeNull();
    expect(screen.queryByLabelText("Low-seat warning at")).toBeNull();
    expect(screen.queryByLabelText("Email when seats run low")).toBeNull();
    expect(await screen.findByLabelText("Timezone")).toBeInTheDocument();
    await user.type(await screen.findByLabelText("Custom domain"), "harbor.edu.in");
    await user.type(await screen.findByLabelText("Custom subdomain"), "students.harbor.edu.in");
    await user.click(await screen.findByRole("radio", { name: "Forest" }));
    await user.click(await screen.findByRole("button", { name: "Brand & home" }));
    await user.click(await screen.findByRole("switch", { name: "Enable white label" }));
    const addresses = await screen.findByRole("list", { name: "Campus addresses" });
    expect(within(addresses).getByText("Not assigned yet")).toBeInTheDocument();
    expect(within(addresses).getByText("students.harbor.edu.in")).toBeInTheDocument();
    expect(within(addresses).getByText("harbor.edu.in")).toBeInTheDocument();
    expect(within(addresses).getAllByText("Not saved yet")).toHaveLength(2);
    await user.type(await screen.findByLabelText("Brand name"), "Harbor Campus");
    await user.type(await screen.findByLabelText("Or use a logo URL"), "https://cdn.harbor.edu.in/logo.png");
    await user.click(await screen.findByRole("button", { name: "Save settings" }));
    await waitFor(
      () => expect(calls.some((c) => c.key === "PUT /api/institute/settings")).toBe(true),
      { timeout: 10000 },
    );
    expect(calls.find((c) => c.key === "PUT /api/institute/settings")?.body).toMatchObject({
      notify_invites: true, timezone: "Asia/Kolkata",
      custom_domain: "harbor.edu.in", custom_subdomain: "students.harbor.edu.in", frontend_theme: "forest",
      white_label_enabled: true, brand_name: "Harbor Campus",
      logo_url: "https://cdn.harbor.edu.in/logo.png", hide_platform_name: false, support_email: "",
    });
  }, 15000);

  it("saves a campus mailbox for candidate email", async () => {
    const calls = mockApi({
      "GET /api/institute/profile": {
        ...campus,
        settings: { ...campus.settings, smtp_enabled: false, smtp_password_configured: true },
      },
      "PUT /api/institute/settings": campus,
    });
    renderPage(<InstituteSettingsPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Email" }));
    expect(screen.getByText("Password saved")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("switch", { name: "Send candidate email from this campus" }));
    await userEvent.type(screen.getByLabelText("Mail server"), "smtp.harbor.edu.in");
    await userEvent.type(screen.getByLabelText("From address"), "students@harbor.edu.in");
    await userEvent.type(screen.getByLabelText("Password"), "mailbox-secret");
    await userEvent.click(screen.getByRole("button", { name: "Save settings" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "PUT /api/institute/settings")).toBe(true));
    expect(calls.find((c) => c.key === "PUT /api/institute/settings")?.body).toMatchObject({
      smtp_enabled: true,
      smtp_host: "smtp.harbor.edu.in",
      smtp_from_address: "students@harbor.edu.in",
      smtp_password: "mailbox-secret",
    });
  });

  it("shows the campus subdomain, and Not added for names the campus has not set up", async () => {
    mockApi({
      "GET /api/institute/profile": {
        ...campus,
        domains: {
          subdomain: {
            hostname: "riverside-training.applyxai.test", url: "http://riverside-training.applyxai.test",
            status: "active", status_label: "Active",
            verification_status: "not_required", routing_status: "ready", ssl_status: "not_required",
            is_active: true, is_primary: true,
          },
          custom_subdomain: null,
          custom_domain: {
            hostname: "riverside.edu.in", url: "https://riverside.edu.in",
            status: "pending_verification", status_label: "Awaiting DNS verification",
            verification_status: "pending", routing_status: "not_configured", ssl_status: "pending",
            is_active: false, is_primary: false,
          },
        },
      },
    });
    renderPage(<InstituteSettingsPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Brand & home" }));
    const addresses = screen.getByRole("list", { name: "Campus addresses" });
    const subdomain = within(addresses).getByRole("link", { name: "riverside-training.applyxai.test" });
    expect(subdomain).toHaveAttribute("href", "http://riverside-training.applyxai.test");
    expect(within(addresses).getByText("Active")).toBeInTheDocument();
    expect(within(addresses).getByText("Not added")).toBeInTheDocument();           // custom subdomain
    expect(within(addresses).getByText("riverside.edu.in")).toBeInTheDocument();    // custom domain, not a link yet
    expect(within(addresses).queryByRole("link", { name: "riverside.edu.in" })).toBeNull();
    expect(within(addresses).getByText("Awaiting DNS verification")).toBeInTheDocument();
  });

  it("uploads a logo, shows it, and removes it without losing other unsaved edits", async () => {
    const uploaded = "/api/institute/logo/i1?v=abc123";
    const withLogo = { ...campus, settings: { ...campus.settings, logo_url: uploaded } };
    const calls = mockApi({
      "GET /api/institute/profile": campus,
      "POST /api/institute/logo": withLogo,
      "DELETE /api/institute/logo": campus,
    });
    renderPage(<InstituteSettingsPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Brand & home" }));
    await userEvent.type(screen.getByLabelText("Brand name"), "Harbor Campus");
    expect(screen.queryByRole("img", { name: "Campus logo" })).toBeNull();

    await userEvent.upload(
      screen.getByLabelText("Choose logo file"),
      new File([new Uint8Array([137, 80, 78, 71])], "logo.png", { type: "image/png" }),
    );
    expect(await screen.findByRole("img", { name: "Campus logo" })).toHaveAttribute("src", uploaded);
    expect(calls.some((c) => c.key === "POST /api/institute/logo")).toBe(true);
    expect(screen.getByLabelText("Brand name")).toHaveValue("Harbor Campus");
    expect(screen.getByLabelText("Or use a logo URL")).toHaveValue("");

    await userEvent.click(screen.getByRole("button", { name: /Remove/ }));
    await waitFor(() => expect(screen.queryByRole("img", { name: "Campus logo" })).toBeNull());
    expect(screen.getByLabelText("Brand name")).toHaveValue("Harbor Campus");
  });

  it("edits the campus home page and saves the content with the settings", async () => {
    const calls = mockApi({
      "GET /api/institute/profile": campus,
      "PUT /api/institute/settings": campus,
      "POST /api/institute/banner": { ...campus, settings: { ...campus.settings, site_banner_url: "/api/institute/banner/i1?v=ab12" } },
    });
    const user = userEvent.setup({ delay: null });
    renderPage(<InstituteSettingsPage />);
    await user.click(await screen.findByRole("button", { name: "Brand & home" }));
    await user.type(await screen.findByLabelText("Headline"), "Learn with Riverside");
    await user.type(await screen.findByLabelText("Tagline"), "Skills for your first job.");
    await user.type(await screen.findByLabelText("Button text"), "Join now");
    await user.selectOptions(await screen.findByLabelText("Button goes to"), "/register");
    expect(screen.queryByLabelText("Website address")).toBeNull();

    await user.upload(
      await screen.findByLabelText("Choose banner file"),
      new File([new Uint8Array([137, 80, 78, 71])], "banner.png", { type: "image/png" }),
    );
    await screen.findByRole("button", { name: /Remove banner/ });
    expect(await screen.findByLabelText("Headline")).toHaveValue("Learn with Riverside");
    await user.click(await screen.findByRole("tab", { name: "Look" }));
    await user.click(await screen.findByRole("radio", { name: "Rose" }));
    await user.click(await screen.findByRole("radio", { name: /^Spotlight/ }));

    await user.click(await screen.findByRole("button", { name: "Save settings" }));
    await waitFor(
      () => expect(calls.some((c) => c.key === "PUT /api/institute/settings")).toBe(true),
      { timeout: 10000 },
    );
    expect(calls.find((c) => c.key === "PUT /api/institute/settings")?.body).toMatchObject({
      site_headline: "Learn with Riverside", site_tagline: "Skills for your first job.",
      site_cta_label: "Join now", site_cta_url: "/register", site_banner_url: "/api/institute/banner/i1?v=ab12",
      frontend_theme: "rose", site_layout: "spotlight",
    });
  }, 15000);

  it("asks for a website address when the button goes to another website", async () => {
    mockApi({ "GET /api/institute/profile": campus });
    renderPage(<InstituteSettingsPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Brand & home" }));
    await userEvent.selectOptions(screen.getByLabelText("Button goes to"), "custom");
    expect(screen.getByLabelText("Website address")).toHaveValue("https://");
  });

  it("jumps to the Site tab from an address that is not added", async () => {
    mockApi({ "GET /api/institute/profile": campus });
    renderPage(<InstituteSettingsPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Brand & home" }));
    const addresses = screen.getByRole("list", { name: "Campus addresses" });
    expect(within(addresses).getAllByText("Not added")).toHaveLength(2);
    await userEvent.click(within(addresses).getAllByRole("button", { name: "Add in Site tab" })[0]);
    expect(await screen.findByLabelText("Custom subdomain")).toBeInTheDocument();
  });

  it("saves the bound profile fields", async () => {
    const calls = mockApi({
      "GET /api/institute/profile": campus,
      "PUT /api/institute/profile": (init?: RequestInit) => ({ ...campus, ...JSON.parse(String(init?.body)) }),
    });
    renderPage(<InstituteProfilePage />);
    const name = await screen.findByLabelText("Name");
    await userEvent.clear(name);
    await userEvent.type(name, "Harbor Training");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "PUT /api/institute/profile")).toBe(true));
    expect(calls.find((c) => c.key === "PUT /api/institute/profile")?.body).toMatchObject({
      name: "Harbor Training", contact_name: "Priya Dean", phone: "111",
    });
  });

  it("suspends an active student after confirm", async () => {
    const student: InstituteAssignment = {
      id: "a1", candidate_email: "student@example.com", student_user_id: "u9", seat_id: "seat1",
      status: "active", note: "", accepted_at: "2026-10-09T00:00:00+00:00", released_at: null,
      created_at: "2026-10-08T00:00:00+00:00",
    };
    const calls = mockApi({
      "GET /api/institute/dashboard": dash,
      "GET /api/institute/students": { items: [student], total: 1, page: 1, page_size: 20 },
      "POST /api/institute/students/a1/suspend": { ...student, status: "suspended" },
    });
    renderPage(<InstituteStudentsPage />);
    expect(await screen.findByRole("link", { name: "View" })).toHaveAttribute("href", "/institute/students/a1");
    await userEvent.click(await screen.findByRole("button", { name: "Suspend" }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Suspend" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/institute/students/a1/suspend")).toBe(true));
  });

  it("releases a candidate without cancelling institute seats", async () => {
    const student: InstituteAssignment = {
      id: "a1", candidate_email: "student@example.com", student_user_id: "u9", seat_id: "seat1",
      status: "active", note: "", accepted_at: "2026-10-09T00:00:00+00:00", released_at: null,
      created_at: "2026-10-08T00:00:00+00:00",
    };
    const calls = mockApi({
      "GET /api/institute/dashboard": dash,
      "GET /api/institute/students": { items: [student], total: 1, page: 1, page_size: 20 },
      "POST /api/institute/students/a1/release": { ...student, status: "released", seat_id: null },
    });
    renderPage(<InstituteStudentsPage />);
    await userEvent.click(await screen.findByRole("button", { name: "Release" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByRole("heading", { name: "Release this candidate?" })).toBeInTheDocument();
    expect(dialog).toHaveTextContent(/will no longer be bound to this campus/i);
    expect(dialog).toHaveTextContent(/must buy a candidate plan to apply/i);
    expect(dialog).toHaveTextContent(/campus roster and billing remain with the institute/i);
    await userEvent.click(within(dialog).getByRole("button", { name: "Release" }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/institute/students/a1/release")).toBe(true));
    expect(await screen.findByText(/Candidate released\. They must buy a personal plan to apply/)).toBeInTheDocument();
  });

  it("adds a student with details and a password the institute sets", async () => {
    const paidOrder = {
      id: "ord9", status: "paid", candidate_email: "asha@example.com", candidate_name: "Asha Kulkarni",
      fee_rupees: 100000, gst_rupees: 18000, total_rupees: 118000, advance_cents: 1180000, currency: "INR",
      payment_url: null, assignment_id: "a9", created_at: "2026-10-16T00:00:00+00:00",
    };
    const calls = mockApi({
      "GET /api/institute/dashboard": { ...dash, students: 0 },
      "GET /api/institute/students": { items: [], total: 0, page: 1, page_size: 20 },
      "POST /api/institute/students/checkout": {
        order: paidOrder, payment_url: null, amount_cents: 1180000, already_paid: true,
      },
    });
    renderPage(<InstituteStudentsPage />);
    await userEvent.click((await screen.findAllByRole("button", { name: "Add student" }))[0]);
    const dialog = await screen.findByRole("dialog");
    await userEvent.selectOptions(within(dialog).getByLabelText("Enrollment track"), "placement");
    await userEvent.selectOptions(within(dialog).getByLabelText("Student type"), "it_fresher");
    await userEvent.type(within(dialog).getByLabelText("Name"), "Asha Kulkarni");
    await userEvent.type(within(dialog).getByLabelText("Number"), "9876543210");
    await userEvent.type(within(dialog).getByLabelText("Email ID (username)"), "asha@example.com");

    // A short password blocks the form and says why.
    await userEvent.type(within(dialog).getByLabelText("Password"), "short");
    expect(within(dialog).getByText("Use at least 10 characters.")).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: /Pay .* advance/i })).toBeDisabled();
    await userEvent.clear(within(dialog).getByLabelText("Password"));
    await userEvent.type(within(dialog).getByLabelText("Password"), "Harbor#Asha2026");
    expect(within(dialog).getByLabelText("Password")).toHaveAttribute("type", "password");
    await userEvent.click(within(dialog).getByRole("button", { name: "Show" }));
    expect(within(dialog).getByLabelText("Password")).toHaveAttribute("type", "text");

    await userEvent.type(within(dialog).getByLabelText("Course"), "BCA");
    await userEvent.type(within(dialog).getByLabelText("Roll number"), "BCA-0142");
    await userEvent.selectOptions(within(dialog).getByLabelText("Gender"), "female");
    await userEvent.type(within(dialog).getByLabelText("City"), "Pune");
    await userEvent.type(within(dialog).getByLabelText("Passing year"), "20x24");
    await userEvent.type(within(dialog).getByLabelText("Guardian name"), "Ravi Kulkarni");
    await userEvent.click(within(dialog).getByRole("button", { name: /Pay .* advance/i }));

    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/institute/students/checkout")).toBe(true));
    expect(calls.find((c) => c.key === "POST /api/institute/students/checkout")?.body).toMatchObject({
      name: "Asha Kulkarni", phone: "9876543210", email: "asha@example.com", password: "Harbor#Asha2026",
      details: {
        course: "BCA", roll_number: "BCA-0142", gender: "female", city: "Pune",
        passing_year: "2024", guardian_name: "Ravi Kulkarni", fee_category: "it_fresher",
        enrollment_track: "placement",
      },
    });
    expect(await screen.findByText(/Advance paid\. Student added/)).toBeInTheDocument();
  }, 15_000);

  it("generates a password on request and leaves it blank otherwise", async () => {
    const paidOrder = {
      id: "ord8", status: "paid", candidate_email: "sam@example.com", candidate_name: "Sam",
      fee_rupees: 100000, gst_rupees: 18000, total_rupees: 118000, advance_cents: 1180000, currency: "INR",
      payment_url: null, assignment_id: "a8", created_at: "2026-10-16T00:00:00+00:00",
    };
    const calls = mockApi({
      "GET /api/institute/dashboard": { ...dash, students: 0 },
      "GET /api/institute/students": { items: [], total: 0, page: 1, page_size: 20 },
      "POST /api/institute/students/checkout": {
        order: paidOrder, payment_url: null, amount_cents: 1180000, already_paid: true,
      },
    });
    renderPage(<InstituteStudentsPage />);
    await userEvent.click((await screen.findAllByRole("button", { name: "Add student" }))[0]);
    const dialog = await screen.findByRole("dialog");
    await userEvent.selectOptions(within(dialog).getByLabelText("Enrollment track"), "placement");
    await userEvent.click(within(dialog).getByRole("button", { name: "Generate" }));
    expect((within(dialog).getByLabelText("Password") as HTMLInputElement).value).toHaveLength(12);
    await userEvent.clear(within(dialog).getByLabelText("Password"));
    await userEvent.selectOptions(within(dialog).getByLabelText("Student type"), "non_it_experienced");
    await userEvent.type(within(dialog).getByLabelText("Name"), "Sam");
    await userEvent.type(within(dialog).getByLabelText("Number"), "9876543210");
    await userEvent.type(within(dialog).getByLabelText("Email ID (username)"), "sam@example.com");
    await userEvent.click(within(dialog).getByRole("button", { name: /Pay .* advance/i }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/institute/students/checkout")).toBe(true));
    expect(calls.find((c) => c.key === "POST /api/institute/students/checkout")?.body).not.toHaveProperty("password");
  });

  it("adds a training-only student via invite without checkout", async () => {
    const calls = mockApi({
      "GET /api/institute/dashboard": { ...dash, students: 0 },
      "GET /api/institute/students": { items: [], total: 0, page: 1, page_size: 20 },
      "POST /api/institute/students/invite": {
        assignment: {
          id: "a-train", candidate_email: "train@example.com", candidate_name: "Trainee",
          student_user_id: "u1", seat_id: "s1", status: "active", note: "", details: { enrollment_track: "training" },
          enrollment_track: "training", accepted_at: "2026-10-16T00:00:00+00:00", released_at: null,
          created_at: "2026-10-16T00:00:00+00:00",
        },
        account_created: true,
      },
    });
    renderPage(<InstituteStudentsPage />);
    await userEvent.click((await screen.findAllByRole("button", { name: "Add student" }))[0]);
    const dialog = await screen.findByRole("dialog");
    await userEvent.selectOptions(within(dialog).getByLabelText("Enrollment track"), "training");
    await userEvent.type(within(dialog).getByLabelText("Name"), "Trainee");
    await userEvent.type(within(dialog).getByLabelText("Number"), "9876543210");
    await userEvent.type(within(dialog).getByLabelText("Email ID (username)"), "train@example.com");
    expect(within(dialog).queryByLabelText("Student type")).not.toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: /^Add student$/ }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/institute/students/invite")).toBe(true));
    expect(calls.find((c) => c.key === "POST /api/institute/students/invite")?.body).toMatchObject({
      name: "Trainee", email: "train@example.com",
      details: { enrollment_track: "training" },
    });
    expect(await screen.findByText(/Student added \(training only\)/)).toBeInTheDocument();
  });

  it("sends only name, number and email when nothing else is filled in", async () => {
    const paidOrder = {
      id: "ord2", status: "paid", candidate_email: "new@example.com", candidate_name: "New Student",
      fee_rupees: 200000, gst_rupees: 36000, total_rupees: 236000, advance_cents: 2360000, currency: "INR",
      payment_url: null, assignment_id: "a2", created_at: "2026-10-16T00:00:00+00:00",
    };
    const calls = mockApi({
      "GET /api/institute/dashboard": { ...dash, students: 0 },
      "GET /api/institute/students": { items: [], total: 0, page: 1, page_size: 20 },
      "POST /api/institute/students/checkout": {
        order: paidOrder, payment_url: null, amount_cents: 2360000, already_paid: true,
      },
    });
    renderPage(<InstituteStudentsPage />);
    await userEvent.click((await screen.findAllByRole("button", { name: "Add student" }))[0]);
    const dialog = await screen.findByRole("dialog");
    await userEvent.selectOptions(within(dialog).getByLabelText("Enrollment track"), "placement");
    await userEvent.selectOptions(within(dialog).getByLabelText("Student type"), "it_above_5");
    await userEvent.type(within(dialog).getByLabelText("Name"), "New Student");
    await userEvent.type(within(dialog).getByLabelText("Number"), "9876543210");
    await userEvent.type(within(dialog).getByLabelText("Email ID (username)"), "new@example.com");
    await userEvent.click(within(dialog).getByRole("button", { name: /Pay .* advance/i }));
    await vi.waitFor(() => expect(calls.some((c) => c.key === "POST /api/institute/students/checkout")).toBe(true));
    expect(calls.find((c) => c.key === "POST /api/institute/students/checkout")?.body).toEqual({
      name: "New Student", phone: "9876543210", email: "new@example.com", note: "",
      details: { fee_category: "it_above_5", enrollment_track: "placement" },
    });
    expect(await screen.findByText(/Advance paid\. Student added/)).toBeInTheDocument();
  });

  it("no longer has an invitations page", async () => {
    // The sidebar link and the route are gone; /institute/invitations redirects to Students (App.tsx).
    const pages = await import("./Pages");
    expect("InstituteInvitationsPage" in pages).toBe(false);
  });

  it("shows recorded placements and live application activity on the placement report", async () => {
    const profile = {
      ...campus,
      settings: {
        ...campus.settings,
        site_placement_1_role: "Frontend Engineer",
        site_placement_1_company: "Acme",
        site_placement_1_student: "Asha Kulkarni",
        site_placement_1_year: "2025",
        site_placement_2_role: "",
        site_placement_2_company: "",
        site_placement_2_student: "",
        site_placement_2_year: "",
        site_placement_3_role: "",
        site_placement_3_company: "",
        site_placement_3_student: "",
        site_placement_3_year: "",
      },
    };
    mockApi({
      "GET /api/institute/profile": profile,
      "GET /api/institute/reports": {
        seats, assignments_by_status: { active: 1 },
        placement: {
          students: 1, students_with_applications: 1, students_applied: 1,
          applications_by_status: { applied: 2, failed: 1, discovered: 1 },
          searched: 4, applied: 2, failed: 1, skipped: 0,
          success_rate: 0.6667, average_applications_per_student: 2,
          daily: [],
          top_companies: [{ company: "Acme", applied: 2, students: 1 }],
          per_student: [{
            assignment_id: "a1", student_user_id: "u9", name: "Asha Kulkarni",
            email: "asha@example.com", searched: 4, applied: 2, failed: 1,
            skipped: 0, external: 0, success_rate: 0.6667,
          }],
          recent_applications: [{
            id: "app1", student_name: "Asha Kulkarni", student_email: "asha@example.com",
            job_title: "Frontend Engineer", company: "Acme", status: "applied",
            applied_at: "2026-12-01T00:00:00+00:00", updated_at: "2026-12-01T00:00:00+00:00",
          }],
        },
      },
    });
    renderPage(<InstituteReportsPage />);
    expect(await screen.findByRole("heading", { name: "Placement Report" })).toBeInTheDocument();
    // Recorded placements (from Settings) are summarised first; the full list lives on its own page.
    expect(await screen.findByText("Recorded placements")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /View all placements/ })).toHaveAttribute("href", "/institute/placements");
    expect(screen.getAllByText("Frontend Engineer").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Asha Kulkarni").length).toBeGreaterThan(0);
    // Live application activity below.
    expect(screen.getByText("Application activity")).toBeInTheDocument();
    expect(screen.getByText("Applications submitted")).toBeInTheDocument();
    expect(screen.getAllByText("2").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Acme").length).toBeGreaterThan(0);
    expect(screen.getByText("asha@example.com")).toBeInTheDocument();
  });

  it("lists every recorded placement on the placements page and filters by year and search", async () => {
    mockApi({
      "GET /api/institute/profile": {
        ...campus,
        settings: {
          ...campus.settings,
          site_placement_1_role: "Frontend Engineer", site_placement_1_company: "Acme",
          site_placement_1_student: "Asha Kulkarni", site_placement_1_year: "2025",
          site_placement_2_role: "Data Analyst", site_placement_2_company: "Globex",
          site_placement_2_student: "Ravi Menon", site_placement_2_year: "2024",
          site_placement_3_role: "", site_placement_3_company: "", site_placement_3_student: "", site_placement_3_year: "",
        },
      },
    });
    renderPage(<InstitutePlacementsPage />);
    expect(await screen.findByRole("heading", { name: "Placements" })).toBeInTheDocument();
    expect(await screen.findByText("Asha Kulkarni")).toBeInTheDocument();
    expect(screen.getByText("Ravi Menon")).toBeInTheDocument();
    expect(screen.queryByText("Student not set")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("tab", { name: "2024" }));
    expect(screen.queryByText("Asha Kulkarni")).not.toBeInTheDocument();
    expect(screen.getByText("Ravi Menon")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("tab", { name: "All years" }));
    await userEvent.type(screen.getByLabelText("Search placements"), "acme");
    expect(screen.getByText("Asha Kulkarni")).toBeInTheDocument();
    expect(screen.queryByText("Ravi Menon")).not.toBeInTheDocument();

    await userEvent.clear(screen.getByLabelText("Search placements"));
    await userEvent.type(screen.getByLabelText("Search placements"), "zzz");
    expect(screen.getByText("No matching placements")).toBeInTheDocument();
  });

  it("shows an empty state on the placements page when nothing is recorded", async () => {
    mockApi({ "GET /api/institute/profile": campus });
    renderPage(<InstitutePlacementsPage />);
    expect(await screen.findByText("No placements yet")).toBeInTheDocument();
  });

  it("shows empty states on the placement report when nothing is recorded yet", async () => {
    mockApi({
      "GET /api/institute/profile": campus,
      "GET /api/institute/reports": {
        seats, assignments_by_status: {},
        placement: {
          students: 0, students_with_applications: 0, students_applied: 0,
          applications_by_status: {}, searched: 0, applied: 0, failed: 0, skipped: 0,
          success_rate: null, average_applications_per_student: 0, daily: [],
          top_companies: [], per_student: [], recent_applications: [],
        },
      },
    });
    renderPage(<InstituteReportsPage />);
    expect(await screen.findByText("No placements yet")).toBeInTheDocument();
    expect(screen.getByText("No applications yet")).toBeInTheDocument();
    expect(screen.queryByText("No active students")).toBeInTheDocument();
  });

  it("does not show seat inventory warnings because billing is per candidate", async () => {
    mockApi({
      "GET /api/institute/profile": {
        ...campus,
        seats: { ...seats, available: 0, assigned: 10 },
      },
    });
    renderPage(<InstituteSettingsPage />);
    expect(await screen.findByLabelText("Timezone")).toBeInTheDocument();
    expect(screen.queryByLabelText("Low-seat warning at")).toBeNull();
    expect(screen.queryByLabelText("Email when seats run low")).toBeNull();
    expect(screen.queryByText(/open seats/i)).toBeNull();
    expect(screen.queryByText(/at or below the warning/)).toBeNull();
    expect(screen.getByText(/Pay per candidate with no seat inventory/i)).toBeInTheDocument();
  });
});
