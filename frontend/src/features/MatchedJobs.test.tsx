import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MatchedJobs } from "./MatchedJobs";

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });

const verification = {
  verdict: "genuine", status: "genuine", label: "Genuine", tone: "green", score: 88, flags: [], signals: [], summary: "Looks real.",
  decision: "", decision_note: "", decided_at: null, checked_at: null, can_apply: true, needs_approval: false, blocked: false,
};

const calls: string[] = [];

afterEach(() => vi.unstubAllGlobals());

describe("Jobs for you", () => {
  it("lists the jobs that fit the candidate, filters them, and opens one", async () => {
    calls.length = 0;
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo) => {
      const url = String(input);
      calls.push(url);
      if (url.includes("/jobs/for-you/j1")) {
        return ok({
          id: "j1", title: "ServiceNow Developer", company: "Acme", location: "Bangalore", source: "naukri", job_url: "https://example.test/1",
          application_url: "", employer_website: "", discovered_at: "2026-12-04T10:00:00+00:00", posted_at: null, expires_at: null,
          employment_type: "", work_setting: "", experience_level: "", experience_min: null, experience_max: null, salary_min: null,
          salary_max: null, salary_currency: "", salary_period: "", education: "", industry: "", description: "Build ITSM flows.",
          responsibilities: "", required_skills: ["ServiceNow"], preferred_skills: [], contacts: [], jd_status: "captured",
          verification, company_review: null, auto_apply_min_score: 70, application_status: null, preparation: null,
          match: { score: 82, matched_skills: ["ITSM"], missing_skills: [], experience: "", location: "", education: "", explanation: "Strong fit." },
        });
      }
      return ok({
        items: [{
          id: "j1", title: "ServiceNow Developer", company: "Acme", location: "Bangalore", source: "naukri", job_url: "https://example.test/1",
          discovered_at: "2026-12-04T10:00:00+00:00", score: 82, application_status: null, verification,
        }],
        total: 1, page: 1, page_size: 20, counts: { genuine: 1, doubt: 0, blocked: 0 }, sources: [{ key: "naukri", count: 1 }],
        ai_pending: 0, relevant_min_score: 60,
      });
    }));
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <MatchedJobs />
      </QueryClientProvider>,
    );
    expect(await screen.findByText("ServiceNow Developer")).toBeInTheDocument();
    expect(screen.getByText(/match 60% or more/)).toBeInTheDocument();
    expect(calls[0]).toContain("/jobs/for-you");
    await userEvent.selectOptions(screen.getByLabelText("Job source"), "naukri");
    await vi.waitFor(() => expect(calls.some((c) => c.includes("source=naukri"))).toBe(true));
    await userEvent.click(screen.getByRole("button", { name: "View ServiceNow Developer" }));
    expect(await screen.findByText("Build ITSM flows.")).toBeInTheDocument();
    expect(screen.getByText("Your match: 82%")).toBeInTheDocument();
  });
});
