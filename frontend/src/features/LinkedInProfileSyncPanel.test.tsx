import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../components/Toast";
import type { Profile } from "../types";
import { LinkedInProfileSyncPanel } from "./LinkedInProfileSyncPanel";

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });

function renderPanel(agents: { name: string }[]) {
  const paths: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    paths.push(url.split("?")[0]);
    if (url.startsWith("/api/job-brief/agent")) return ok({ agents, agent_assigned: agents.length > 0 });
    if (url.includes("profile-sync/readiness")) return ok({ ready: true, problems: [] });
    if (url.split("?")[0] === "/api/automation") {
      return ok({ agent_online: false, active: null, devices: [], recent: [], readiness: { ready: true, problems: [] } });
    }
    return ok({ plan: [], items: [] });
  }));
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <ToastProvider><LinkedInProfileSyncPanel profile={{ completion: { percent: 80 } } as unknown as Profile} /></ToastProvider>
    </QueryClientProvider>,
  );
  return paths;
}

afterEach(() => vi.unstubAllGlobals());

describe("LinkedIn profile sync panel", () => {
  it("tells candidates with an agent that the agent fills profiles on the server", async () => {
    const paths = renderPanel([{ name: "Asha Rao" }]);
    expect(await screen.findByText(/Asha Rao fills your LinkedIn and job-board profiles/)).toBeInTheDocument();
    expect(screen.queryByText(/connect this computer/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Sync to LinkedIn/ })).not.toBeInTheDocument();
    expect(paths.some((p) => p.includes("automation"))).toBe(false);
  });

  it("offers server LinkedIn sync for candidates without an agent", async () => {
    renderPanel([]);
    expect(await screen.findByRole("button", { name: /Sync to LinkedIn/ })).toBeInTheDocument();
    expect(await screen.findByText(/central browser/)).toBeInTheDocument();
    expect(screen.queryByText(/connect this computer to sync/)).not.toBeInTheDocument();
  });
});
