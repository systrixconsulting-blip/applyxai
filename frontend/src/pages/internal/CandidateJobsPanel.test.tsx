import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../../components/Toast";
import { CandidateJobsPanel } from "./CandidatePipeline";

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });

const row = (id: string, title: string, over: Record<string, unknown> = {}) => ({
  id, title, company: "Acme", location: "Bangalore", source: "naukri", job_url: "https://example.test/" + id,
  discovered_at: "2026-12-04T10:00:00+00:00", score: 82, application_status: null, verification: null, removed: false, ...over,
});

function page(scope: string, items: unknown[]) {
  return {
    items, total: items.length, page: 1, page_size: 25, counts: { genuine: items.length, doubt: 0, blocked: 0 }, ai_pending: 0,
    scope, scope_counts: { relevant: 1, all: 3, removed: 1 }, sources: [{ key: "naukri", count: 2 }], relevant_min_score: 60, unrelated: 2,
  };
}

const calls: string[] = [];
function mock() {
  calls.length = 0;
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    calls.push(`${init?.method ?? "GET"} ${url}`);
    if (url.includes("/jobs/remove-unrelated")) return ok({ removed: 2 });
    if (url.includes("/remove")) return ok({ id: "j1", removed: true });
    if (url.includes("scope=removed")) return ok(page("removed", [row("j9", "Barista", { removed: true, score: 30 })]));
    return ok(page("relevant", [row("j1", "ServiceNow Developer")]));
  }));
}

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <MemoryRouter>
      <QueryClientProvider client={client}><ToastProvider><CandidateJobsPanel candidateId="c1" /></ToastProvider></QueryClientProvider>
    </MemoryRouter>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("Candidate jobs", () => {
  it("shows the relevant jobs first and lets an agent remove one", async () => {
    mock();
    renderPanel();
    expect(await screen.findByText("ServiceNow Developer")).toBeInTheDocument();
    expect(calls[0]).toContain("scope=relevant");
    expect(screen.getByRole("tab", { name: /All jobs/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove ServiceNow Developer" }));
    await waitFor(() => expect(calls.some((c) => c.startsWith("POST") && c.includes("/jobs/j1/remove"))).toBe(true));
  });

  it("offers to clear every unrelated job at once and lists removed jobs with a Restore button", async () => {
    mock();
    renderPanel();
    await userEvent.click(await screen.findByRole("button", { name: /Remove 2 unrelated/ }));
    await userEvent.click(await screen.findByRole("button", { name: "Remove them" }));
    await waitFor(() => expect(calls.some((c) => c.includes("/jobs/remove-unrelated"))).toBe(true));
    await userEvent.click(screen.getByRole("tab", { name: /Removed/ }));
    expect(await screen.findByRole("button", { name: "Restore Barista" })).toBeInTheDocument();
  });
});
