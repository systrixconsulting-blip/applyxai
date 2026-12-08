import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MockInterviewDashboard } from "./MockInterviewDashboard";

const ok = (data: unknown) =>
  new Response(JSON.stringify({ success: true, data }), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });

const job = (over: Record<string, unknown>) => ({
  application_id: "app-1",
  job_title: "Software Engineer",
  company: "Acme",
  location: "Remote",
  status: "applied",
  applied_at: "2026-01-01T00:00:00Z",
  used: 0,
  limit: 5,
  remaining: 5,
  active_session_id: null,
  ...over,
});

function mockApi(jobs: unknown[], created = vi.fn()) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/mock-interviews/availability")) return ok({ available: true, message: "", voice: true });
      if (url.includes("/mock-interviews/jobs")) return ok(jobs);
      if (url.includes("/mock-interviews/sessions") && init?.method === "POST") {
        created(JSON.parse(String(init.body)));
        return ok({ id: "sess-new" });
      }
      if (url.includes("/mock-interviews/sessions")) return ok({ items: [], total: 0, page: 1, page_size: 8 });
      return new Response(JSON.stringify({ success: false, error: { code: "X", message: "unexpected" } }), {
        status: 404,
      });
    }),
  );
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/app/mock-interview"]}>
        <Routes>
          <Route path="/app/mock-interview" element={<MockInterviewDashboard />} />
          <Route path="/app/mock-interview/:id" element={<div>Live session page</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("MockInterviewDashboard per-job allowance", () => {
  it("shows 5 mock interviews per applied job with a start button, and starts the chosen job", async () => {
    const created = vi.fn();
    mockApi(
      [
        job({}),
        job({ application_id: "app-2", job_title: "Data Engineer", company: "Beta", used: 2, remaining: 3 }),
      ],
      created,
    );
    renderPage();

    const rows = await screen.findAllByTestId("mock-job-row");
    expect(rows).toHaveLength(2);
    expect(screen.getByText(/Every applied job includes 5 mock interviews/)).toBeTruthy();
    expect(within(rows[0]).getByText(/0 of 5 mock interviews used/)).toBeTruthy();
    expect(within(rows[1]).getByText(/2 of 5 mock interviews used · 3 left/)).toBeTruthy();

    fireEvent.click(within(rows[1]).getByRole("button", { name: /Start mock interview/ }));
    await waitFor(() => expect(screen.getByText("Live session page")).toBeTruthy());
    expect(created).toHaveBeenCalledWith({ application_id: "app-2", interview_types: ["mixed"] });
  });

  it("disables start when a job has used all its mock interviews and offers Continue for an active one", async () => {
    mockApi([
      job({ used: 5, remaining: 0 }),
      job({ application_id: "app-2", job_title: "Data Engineer", used: 1, remaining: 4, active_session_id: "sess-9" }),
    ]);
    renderPage();

    const rows = await screen.findAllByTestId("mock-job-row");
    const exhausted = within(rows[0]).getByRole("button", { name: /Limit reached/ });
    expect((exhausted as HTMLButtonElement).disabled).toBe(true);
    const cont = within(rows[1]).getByRole("link", { name: /Continue interview/ });
    expect(cont.getAttribute("href")).toBe("/app/mock-interview/sess-9");
  });
});
