import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RequireAdmin } from "../../auth/session";
import { ToastProvider } from "../../components/Toast";
import type { AdminInstituteDetail, InstituteDomain } from "../../types";
import { AdminInstitutePage } from "./Orgs";

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });
const fail = (status: number, code: string, message: string) =>
  new Response(JSON.stringify({ success: false, error: { code, message } }), { status });

type Handler = unknown | ((init?: RequestInit) => unknown | Promise<unknown>);

function mockApi(routes: Record<string, Handler>) {
  const calls: { key: string; url: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
    calls.push({ key, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (!(key in routes)) throw new Error(`unexpected request: ${key}`);
    const value = routes[key];
    const data = typeof value === "function" ? await value(init) : value;
    return data instanceof Response ? data : ok(data);
  }));
  return calls;
}

function renderAt(path: string, routes: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <ToastProvider><Routes>{routes}</Routes></ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function domain(over: Partial<InstituteDomain> = {}): InstituteDomain {
  return {
    id: "d1", institute_id: "i1", hostname: "harbor.edu", domain_type: "custom_apex",
    verification_status: "pending", routing_status: "not_configured", ssl_status: "pending",
    is_primary: false, is_active: false, verified_at: null, activated_at: null, suspended_at: null,
    removed_at: null, reuse_after: null, released_at: null, created_at: "2026-12-02T09:00:00+00:00",
    updated_at: "2026-12-02T09:00:00+00:00", ...over,
  };
}

function page(items: InstituteDomain[]) {
  return { items, total: items.length, page: 1, page_size: 20 };
}

function instituteDetail(): AdminInstituteDetail {
  const seats = { total: 1, available: 1, assigned: 0, by_status: { purchased: 1, assigned: 0, suspended: 0, released: 0, expired: 0 } };
  const institute = {
    id: "i1", name: "Harbor", email: "harbor@example.com", contact_name: "", phone: "",
    institute_type: "COLLEGE", gstin: "", pan_number: "", status: "active", partner_id: null, source: "admin",
    settings: {}, seats, created_at: "2026-12-01T00:00:00+00:00",
  };
  return {
    institute,
    dashboard: {
      institute, subscription: null, students: 0, pending_invites: 0, seats,
      activity: { searched: 0, applied: 0, skipped: 0, failed: 0, success_rate: null, daily: [] },
      recent_assignments: [],
    },
    login: null, partner: null, subscription: null, subscriptions: [], payments: [],
    students: [], invitations: [], seats: { counts: seats, items: [] },
    reports: {
      seats,
      assignments_by_status: {},
      placement: {
        students: 0, students_with_applications: 0, students_applied: 0,
        applications_by_status: {}, searched: 0, applied: 0, failed: 0, skipped: 0,
        success_rate: null, average_applications_per_student: 0, daily: [],
        top_companies: [], per_student: [], recent_applications: [],
      },
    }, members: [], commissions: [],
  };
}

function renderInstitute(routes: Record<string, Handler>) {
  mockApi({ "GET /api/admin/institutes/i1": instituteDetail(), ...routes });
  renderAt("/admin/institutes/i1", <Route path="/admin/institutes/:id" element={<AdminInstitutePage />} />);
}

afterEach(() => vi.unstubAllGlobals());

describe("institute domains", () => {
  it("loads registered domains and an empty list", async () => {
    renderInstitute({ "GET /api/admin/institutes/i1/domains": page([]) });
    expect(await screen.findByText("No domains registered")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Register domain" })).toBeInTheDocument();
  });

  it("shows domains returned by the API without marking a new row active", async () => {
    renderInstitute({
      "GET /api/admin/institutes/i1/domains": page([
        domain(),
        domain({
          id: "d2", hostname: "harbor.applyxai.com", domain_type: "platform_subdomain",
          verification_status: "not_required", routing_status: "ready", ssl_status: "not_required",
          is_primary: true, is_active: true, activated_at: "2026-12-02T10:00:00+00:00",
        }),
      ]),
    });
    expect(await screen.findByRole("heading", { name: "harbor.edu" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "harbor.applyxai.com" })).toBeInTheDocument();
    expect(screen.getAllByText("Not serving").length).toBeGreaterThan(0);
    expect(screen.getByText("Primary")).toBeInTheDocument();
    expect(screen.queryByText("Alias")).not.toBeInTheDocument();
    expect(screen.getByText("Not required")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Generate TXT challenge" })).toHaveLength(1);
  });

  it("registers a domain and shows a validation failure", async () => {
    const calls = mockApi({
      "GET /api/admin/institutes/i1": instituteDetail(),
      "GET /api/admin/institutes/i1/domains": page([]),
      "POST /api/admin/institutes/i1/domains": (init?: RequestInit) => {
        const body = JSON.parse(String(init?.body)) as { hostname: string };
        if (body.hostname.includes(" ")) return fail(422, "INVALID_HOSTNAME", "This hostname is not valid.");
        return domain({ hostname: body.hostname, domain_type: "custom_apex" });
      },
    });
    renderAt("/admin/institutes/i1", <Route path="/admin/institutes/:id" element={<AdminInstitutePage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Register domain" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Register" }));
    expect(await screen.findByText("Enter a hostname.")).toBeInTheDocument();
    await userEvent.type(within(dialog).getByLabelText("Hostname"), "bad name.edu");
    await userEvent.selectOptions(within(dialog).getByLabelText("Domain type"), "custom_apex");
    await userEvent.click(within(dialog).getByRole("button", { name: "Register" }));
    expect(await screen.findByText("This hostname is not valid.")).toBeInTheDocument();
    await userEvent.clear(within(dialog).getByLabelText("Hostname"));
    await userEvent.type(within(dialog).getByLabelText("Hostname"), "college.edu.in");
    await userEvent.click(within(dialog).getByRole("button", { name: "Register" }));
    await vi.waitFor(() => expect(calls.some((call) => call.key === "POST /api/admin/institutes/i1/domains")).toBe(true));
    expect(calls.find((call) => call.body && (call.body as { hostname?: string }).hostname === "college.edu.in")?.body)
      .toMatchObject({ hostname: "college.edu.in", domain_type: "custom_apex" });
  });

  it("shows a TXT challenge once and copies it without storing it", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    renderInstitute({
      "GET /api/admin/institutes/i1/domains": page([domain()]),
      "POST /api/admin/institutes/i1/domains/d1/challenge": {
        domain_id: "d1", challenge_id: "c1", record_type: "TXT",
        host: "_applyxai-verification.harbor.edu",
        value: "applyxai-verification=secret-token",
        expires_at: "2026-12-09T09:00:00+00:00",
      },
    });
    await userEvent.click(await screen.findByRole("button", { name: "Generate TXT challenge" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("_applyxai-verification.harbor.edu")).toBeInTheDocument();
    expect(within(dialog).getByText("applyxai-verification=secret-token")).toBeInTheDocument();
    expect(within(dialog).getByText(/Propagation can take time/)).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Copy record name" }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Copy record value" }));
    expect(writeText).toHaveBeenCalledWith("_applyxai-verification.harbor.edu");
    expect(writeText).toHaveBeenCalledWith("applyxai-verification=secret-token");
    expect(setItem).not.toHaveBeenCalled();
    await userEvent.click(within(dialog).getByRole("button", { name: "Done" }));
    expect(screen.queryByText("applyxai-verification=secret-token")).not.toBeInTheDocument();
  });

  it("reports verification success and failure from the API", async () => {
    let attempts = 0;
    renderInstitute({
      "GET /api/admin/institutes/i1/domains": () => page([domain({
        verification_status: attempts > 1 ? "verified" : "verification_pending",
        verified_at: attempts > 1 ? "2026-12-02T11:00:00+00:00" : null,
      })]),
      "POST /api/admin/institutes/i1/domains/d1/verify": () => {
        attempts += 1;
        if (attempts === 1) return fail(409, "VERIFICATION_FAILED", "The TXT record does not match this challenge.");
        return domain({ verification_status: "verified", is_active: false, verified_at: "2026-12-02T11:00:00+00:00" });
      },
    });
    await userEvent.click(await screen.findByRole("button", { name: "Check DNS verification" }));
    expect((await screen.findAllByText("The TXT record does not match this challenge.")).length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole("button", { name: "Check DNS verification" }));
    expect(await screen.findByText("harbor.edu verification is Verified.")).toBeInTheDocument();
    expect(screen.getByText("Not serving")).toBeInTheDocument();
  });

  it("shows an activation error and does not treat registration as serving", async () => {
    renderInstitute({
      "GET /api/admin/institutes/i1/domains": page([domain({ verification_status: "pending" })]),
      "POST /api/admin/institutes/i1/domains/d1/activate": fail(409, "NOT_VERIFIED", "A custom domain must pass TXT verification before it can serve."),
    });
    expect(await screen.findByText("Not serving")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Activate harbor.edu" }));
    expect((await screen.findAllByText("A custom domain must pass TXT verification before it can serve.")).length).toBeGreaterThan(0);
    expect(screen.getByText("Not serving")).toBeInTheDocument();
  });

  it("changes the primary name and keeps the alias", async () => {
    let primaryId = "d1";
    renderInstitute({
      "GET /api/admin/institutes/i1/domains": () => page([
        domain({
          id: "d1", hostname: "harbor.applyxai.com", domain_type: "platform_subdomain",
          verification_status: "not_required", routing_status: "ready", ssl_status: "active",
          is_active: true, is_primary: primaryId === "d1",
        }),
        domain({
          id: "d2", hostname: "harbor.edu", verification_status: "verified", routing_status: "ready",
          ssl_status: "active", is_active: true, is_primary: primaryId === "d2",
        }),
      ]),
      "POST /api/admin/institutes/i1/domains/d2/primary": () => {
        primaryId = "d2";
        return domain({ id: "d2", hostname: "harbor.edu", is_active: true, is_primary: true });
      },
    });
    await userEvent.click(await screen.findByRole("button", { name: "Set harbor.edu as primary" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/Other serving names stay active/)).toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Set primary" }));
    expect(await screen.findByText("Alias")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "harbor.applyxai.com" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "harbor.edu" })).toBeInTheDocument();
    expect(screen.getAllByText("Active").length).toBeGreaterThan(0);
  });

  it("suspends and reinstates a domain", async () => {
    let state = domain({
      verification_status: "verified", routing_status: "ready", ssl_status: "active", is_active: true, is_primary: true,
    });
    renderInstitute({
      "GET /api/admin/institutes/i1/domains": () => page([state]),
      "POST /api/admin/institutes/i1/domains/d1/suspend": () => {
        state = { ...state, is_active: false, is_primary: false, suspended_at: "2026-12-02T12:00:00+00:00", routing_status: "suspended" };
        return state;
      },
      "POST /api/admin/institutes/i1/domains/d1/reinstate": () => {
        state = { ...state, is_active: true, is_primary: false, suspended_at: null, routing_status: "ready" };
        return state;
      },
    });
    await userEvent.click(await screen.findByRole("button", { name: "Suspend harbor.edu" }));
    await userEvent.click(await screen.findByRole("button", { name: "Suspend domain" }));
    expect((await screen.findAllByText("Suspended")).length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole("button", { name: "Reinstate harbor.edu" }));
    await userEvent.click(await screen.findByRole("button", { name: "Reinstate" }));
    expect(await screen.findByText("Active")).toBeInTheDocument();
  });

  it("confirms removal without implying the campus is deleted", async () => {
    const calls = mockApi({
      "GET /api/admin/institutes/i1": instituteDetail(),
      "GET /api/admin/institutes/i1/domains": page([domain()]),
      "POST /api/admin/institutes/i1/domains/d1/remove": (init?: RequestInit) => domain({
        ...JSON.parse(String(init?.body)),
        removed_at: "2026-12-02T12:00:00+00:00",
        reuse_after: "2027-01-01T12:00:00+00:00",
        is_active: false,
      }),
    });
    renderAt("/admin/institutes/i1", <Route path="/admin/institutes/:id" element={<AdminInstitutePage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Remove harbor.edu" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/students, and their records stay in place/)).toBeInTheDocument();
    await userEvent.type(within(dialog).getByLabelText("Reason"), "Campus asked to drop this name");
    await userEvent.click(within(dialog).getByRole("button", { name: "Remove domain" }));
    await vi.waitFor(() => expect(calls.some((call) => call.key.endsWith("/remove"))).toBe(true));
    expect(calls.find((call) => call.key.endsWith("/remove"))?.body).toMatchObject({ reason: "Campus asked to drop this name" });
  });

  it("offers release only after the returned cooldown has passed", async () => {
    const later = new Date(Date.now() + 86_400_000).toISOString();
    const earlier = new Date(Date.now() - 86_400_000).toISOString();
    const calls = mockApi({
      "GET /api/admin/institutes/i1": instituteDetail(),
      "GET /api/admin/institutes/i1/domains": page([
        domain({ id: "held", hostname: "held.edu", removed_at: earlier, reuse_after: later, is_active: false }),
        domain({ id: "free", hostname: "free.edu", removed_at: earlier, reuse_after: earlier, is_active: false }),
      ]),
      "POST /api/admin/institutes/i1/domains/free/release": domain({
        id: "free", hostname: "free.edu", removed_at: earlier, reuse_after: earlier, released_at: new Date().toISOString(),
      }),
    });
    renderAt("/admin/institutes/i1", <Route path="/admin/institutes/:id" element={<AdminInstitutePage />} />);
    expect(await screen.findByRole("heading", { name: "held.edu" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Release held.edu" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Release free.edu" }));
    await userEvent.click(await screen.findByRole("button", { name: "Release hostname" }));
    await vi.waitFor(() => expect(calls.some((call) => call.key.endsWith("/release"))).toBe(true));
    expect(calls.find((call) => call.key.endsWith("/release"))?.body).toEqual({ reason: "", waive: false });
  });

  it("shows permission, missing, and conflict errors", async () => {
    renderInstitute({
      "GET /api/admin/institutes/i1/domains": fail(403, "FORBIDDEN", "You don't have permission to do that."),
    });
    expect(await screen.findByText("You don't have permission to do that.")).toBeInTheDocument();
  });

  it("shows a missing institute and a hostname conflict", async () => {
    const calls = mockApi({
      "GET /api/admin/institutes/missing": fail(404, "NOT_FOUND", "Institute not found."),
    });
    renderAt("/admin/institutes/missing", <Route path="/admin/institutes/:id" element={<AdminInstitutePage />} />);
    expect(await screen.findByText("Institute not found.")).toBeInTheDocument();
    expect(calls[0]?.key).toBe("GET /api/admin/institutes/missing");
    cleanup();

    mockApi({
      "GET /api/admin/institutes/i1": instituteDetail(),
      "GET /api/admin/institutes/i1/domains": page([]),
      "POST /api/admin/institutes/i1/domains": fail(409, "HOSTNAME_RESERVED", "This hostname is already reserved."),
    });
    renderAt("/admin/institutes/i1", <Route path="/admin/institutes/:id" element={<AdminInstitutePage />} />);
    await userEvent.click(await screen.findByRole("button", { name: "Register domain" }));
    const dialog = await screen.findByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText("Hostname"), "harbor.edu");
    await userEvent.selectOptions(within(dialog).getByLabelText("Domain type"), "custom_apex");
    await userEvent.click(within(dialog).getByRole("button", { name: "Register" }));
    expect(await screen.findByText("This hostname is already reserved.")).toBeInTheDocument();
  });

  it("keeps domain management behind the admin route", async () => {
    mockApi({ "GET /api/auth/me": { user: { id: "u", email: "student@example.com", is_admin: false, is_verified: true } } });
    renderAt("/admin/institutes/i1", <>
      <Route path="/admin/institutes/:id" element={<RequireAdmin><AdminInstitutePage /></RequireAdmin>} />
      <Route path="/app" element={<p>candidate home</p>} />
    </>);
    expect(await screen.findByText("candidate home")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Register domain" })).not.toBeInTheDocument();
  });

  it("shows a loading state and stacks the domain header", async () => {
    let release: (value: unknown) => void = () => undefined;
    const pending = new Promise((resolve) => { release = resolve; });
    renderInstitute({ "GET /api/admin/institutes/i1/domains": () => pending });
    expect(await screen.findByText("Loading domains")).toBeInTheDocument();
    const region = screen.getByRole("region", { name: "Domains" });
    expect(region.querySelector("header")?.className).toContain("flex-col");
    expect(region.querySelector("header")?.className).toContain("sm:flex-row");
    release(page([]));
    expect(await screen.findByText("No domains registered")).toBeInTheDocument();
  });
});
