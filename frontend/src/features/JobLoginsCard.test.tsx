import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AgentLoginsPanel } from "../pages/internal/Logins";
import { JobLoginsCard } from "./JobLoginsCard";

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });
const site = (key: string, name: string, added: boolean, username = "", test_status = added ? "untested" : "") => ({
  site_key: key, site_name: name, custom: false, added, updated_at: added ? "2026-12-03T10:00:00+00:00" : null, username,
  ready_for_search: true, signup_url: `https://${key}.example.com/signup`, signup_exact: true,
  added_by: added ? "agent" : "", test_status, test_error: "", tested_at: test_status === "connected" ? "2026-12-04T10:00:00+00:00" : null,
  ready_to_apply: test_status === "connected",
  registration_required: true,
  registration_category: "required" as const,
});

function wrap(ui: React.ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);
}

afterEach(() => vi.unstubAllGlobals());

describe("candidate job site logins", () => {
  it("shows added in green and not added in red, and saves a password without ever showing it back", async () => {
    const calls: { key: string; body: any }[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
      calls.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      if (key === "PUT /api/job-logins") return ok({ items: [site("linkedin", "LinkedIn", true, "me@example.com"), site("naukri", "Naukri", false)] });
      return ok({ items: [site("linkedin", "LinkedIn", false), site("naukri", "Naukri", false)] });
    }));
    wrap(<JobLoginsCard />);
    const linkedin = (await screen.findByText("LinkedIn")).closest("li")!;
    expect(within(linkedin).getByText("Not added")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Add LinkedIn login" }));
    const password = screen.getByLabelText("Password");
    expect(password).toHaveAttribute("type", "password");
    await userEvent.type(screen.getByLabelText("User name or email"), "me@example.com");
    await userEvent.type(password, "S3cret!pass");
    await userEvent.click(screen.getByRole("button", { name: "Save login" }));

    await vi.waitFor(() => expect(calls.find((c) => c.key === "PUT /api/job-logins")?.body).toEqual({
      site_key: "linkedin", site_name: "", username: "me@example.com", password: "S3cret!pass",
    }));
    expect(await within(screen.getByText("LinkedIn").closest("li")!).findByText("Added")).toBeInTheDocument();
    expect(screen.queryByText(/S3cret!pass/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Password")).not.toBeInTheDocument();
  });
});

describe("agent view of job site logins", () => {
  it("shows only whether each site is added", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ok({
      items: [
        { ...site("linkedin", "LinkedIn", true), website_url: "https://www.linkedin.com", career_page_url: "" },
        { ...site("naukri", "Naukri", false), website_url: "https://www.naukri.com", career_page_url: "" },
      ],
    })));
    wrap(<AgentLoginsPanel candidateId="c1" candidateName="Asha" onChat={() => undefined} />);
    const linkedin = (await screen.findByText("LinkedIn")).closest("tr")!;
    const naukri = screen.getByText("Naukri").closest("tr")!;
    expect(within(linkedin).getAllByText(/Added/).length).toBeGreaterThan(0);
    expect(within(naukri).getAllByText("Not added").length).toBeGreaterThan(0);
    expect(within(linkedin).getByRole("link", { name: /Website/i })).toHaveAttribute("href", "https://www.linkedin.com");
    expect(screen.queryByText(/password/i, { selector: "input" })).not.toBeInTheDocument();
  });

  it("candidate vault does not show website or career links even if API sent them", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ok({
      items: [{
        ...site("linkedin", "LinkedIn", false),
        website_url: "https://www.linkedin.com",
        career_page_url: "https://careers.linkedin.com",
      }],
    })));
    wrap(<JobLoginsCard />);
    await screen.findByText("LinkedIn");
    expect(screen.queryByRole("link", { name: "Website" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Career page" })).not.toBeInTheDocument();
  });

  it("marks no-registration sources ready to apply without a vault login", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ok({
      items: [{
        ...site("careerjet-india", "Careerjet", false),
        signup_exact: false,
        registration_required: false,
        registration_category: "not_required" as const,
        ready_to_apply: true,
        website_url: "https://www.careerjet.co.in",
        career_page_url: "",
      }],
    })));
    wrap(<AgentLoginsPanel candidateId="c1" candidateName="Asha" onChat={() => undefined} />);
    await userEvent.click(await screen.findByRole("button", { name: /No account needed \(1\)/i }));
    const row = (await screen.findByText("Careerjet")).closest("tr")!;
    expect(within(row).getByText("No account needed")).toBeInTheDocument();
    expect(within(row).getByText("No account · Ready to apply")).toBeInTheDocument();
    expect(within(row).queryByRole("link", { name: /Create account/i })).not.toBeInTheDocument();
    expect(within(row).queryByRole("button", { name: /Auto create/i })).not.toBeInTheDocument();
    expect(screen.getByText(/1 ready to apply/i)).toBeInTheDocument();
  });

  it("lists the sign-up link, then adds and tests the agent-created login until it shows Connected", async () => {
    const calls: string[] = [];
    let state = [site("linkedin", "LinkedIn", false), site("naukri", "Naukri", false)];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
      calls.push(key);
      if (key === "PUT /api/staff/candidates/c1/logins") state = [site("linkedin", "LinkedIn", true), site("naukri", "Naukri", false)];
      if (key === "POST /api/staff/candidates/c1/logins/linkedin/test") state = [site("linkedin", "LinkedIn", true, "", "connected"), site("naukri", "Naukri", false)];
      return ok({ items: state });
    }));
    wrap(<AgentLoginsPanel candidateId="c1" candidateName="Asha" onChat={() => undefined} />);
    const linkedin = (await screen.findByText("LinkedIn")).closest("tr")!;
    expect(within(linkedin).getByText("Ready for search")).toBeInTheDocument();
    expect(within(linkedin).getByRole("link", { name: "Create account on LinkedIn" })).toHaveAttribute("href", "https://linkedin.example.com/signup");

    await userEvent.click(within(linkedin).getByRole("button", { name: "Add LinkedIn login" }));
    await userEvent.type(screen.getByLabelText("User name or email"), "asha@example.com");
    await userEvent.type(screen.getByLabelText("Password"), "Agent!pw123");
    await userEvent.click(screen.getByRole("button", { name: "Save login" }));
    expect(await within(screen.getByText("LinkedIn").closest("tr")!).findByText("Added · not tested")).toBeInTheDocument();
    expect(screen.queryByText(/Agent!pw123/)).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Test LinkedIn login" }));
    expect(await within(screen.getByText("LinkedIn").closest("tr")!).findByText("Connected · Ready to apply")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Test LinkedIn login" })).not.toBeInTheDocument();
    expect(screen.getByText("1 ready to apply")).toBeInTheDocument();
    expect(calls).toContain("POST /api/staff/candidates/c1/logins/linkedin/test");
  });
});