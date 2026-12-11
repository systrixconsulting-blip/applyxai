import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { HomeDashboard } from "./HomeDashboard";

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });

function stubDashboard(stats: Record<string, unknown>, forYouItems: unknown[] = []) {
  vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo) => {
    const url = String(input);
    if (url.includes("/dashboard/stats")) return ok(stats);
    if (url.includes("/pipeline/interviews")) return ok({ items: [] });
    if (url.includes("/pipeline/offers")) return ok({ items: [] });
    if (url.includes("/jobs/for-you") || url.includes("for-you")) {
      return ok({ items: forYouItems, total: forYouItems.length, page: 1, page_size: 4 });
    }
    throw new Error(`unexpected fetch ${url}`);
  }));
}

afterEach(() => vi.unstubAllGlobals());

const baseUsage = {
  plan: "free",
  plan_name: "Free",
  period: "2026-10",
  resets_at: "2026-11-01T00:00:00+00:00",
  applications: { used: 0, limit: 10, remaining: 10 },
  resumes: { used: 0, limit: 1, remaining: 1 },
  mock_interviews: { used: 0, limit: 2, remaining: 2, unlimited: false },
  jobs_discovered: 0,
  runtime_seconds: 0,
  limit_reached: false,
};

describe("HomeDashboard", () => {
  it("renders dashboard greeting and tracker when stats load", async () => {
    stubDashboard({
      applications_by_status: {
        applied: 1, failed: 0, skipped: 0, queued: 0, running: 0, discovered: 0, external: 0, cancelled: 0,
      },
      total_applied: 1,
      applied_today: 0,
      success_rate: 1,
      daily: [],
      top_companies: [],
      recent_applications: [],
      automation: { active: null, last: null },
      usage: baseUsage,
      mock_interviews: {
        total: 0,
        by_status: { active: 0, completed: 0, abandoned: 0 },
        average_score: null,
        best_score: null,
        completed_with_score: 0,
        recent: [],
      },
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <HomeDashboard />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText(/Ready to take the next step/i)).toBeTruthy();
    expect(screen.getByText("Matched Jobs")).toBeTruthy();
    expect(screen.getByText("Applications")).toBeTruthy();
    expect(screen.getByText("Application tracker")).toBeTruthy();
    expect(screen.getByText("Recommended jobs for you")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Explore matches/i })).toHaveAttribute("href", "/app/jobs");
  });

  it("shows interview and profile score when mock interview stats exist", async () => {
    stubDashboard({
      applications_by_status: {
        applied: 0, failed: 0, skipped: 0, queued: 0, running: 0, discovered: 0, external: 0, cancelled: 0,
      },
      total_applied: 0,
      applied_today: 0,
      success_rate: null,
      daily: [],
      top_companies: [],
      recent_applications: [],
      automation: { active: null, last: null },
      usage: {
        ...baseUsage,
        plan: "pro",
        plan_name: "Pro",
        applications: { used: 1, limit: 100, remaining: 99 },
        resumes: { used: 1, limit: 5, remaining: 4 },
        mock_interviews: { used: 2, limit: 10, remaining: 8, unlimited: false },
      },
      mock_interviews: {
        total: 2,
        by_status: { active: 0, completed: 2, abandoned: 0 },
        average_score: 72,
        best_score: 80,
        completed_with_score: 2,
        recent: [{
          id: "11111111-1111-1111-1111-111111111111",
          status: "completed",
          job_title: "Engineer",
          company: "Acme",
          overall_score: 80,
          turn_count: 5,
          created_at: "2026-10-01T12:00:00Z",
        }],
      },
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <HomeDashboard />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText("72%")).toBeTruthy();
    expect(screen.getByText("Profile Score")).toBeTruthy();
    expect(screen.getByText("Applied")).toBeTruthy();
    expect(screen.getAllByText("Interviews").length).toBeGreaterThan(0);
  });
});
