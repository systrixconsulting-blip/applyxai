import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ME_KEY } from "../auth/session";
import { CandidateWorkspaceShell } from "./CandidateWorkspaceShell";

function wrap(user: Record<string, unknown>) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  client.setQueryData(ME_KEY, user);
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/app"]}>
        <CandidateWorkspaceShell />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("CandidateWorkspaceShell account nav", () => {
  it("exposes Vault, Billing, Settings, and Help in the account nav", () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      new Response(JSON.stringify({ success: true, data: {} }), { status: 200 }),
    ));
    wrap({
      id: "u1",
      email: "student@example.com",
      first_name: "Asha",
      last_name: "Rao",
      workspace: "app",
      onboarded: true,
      institute_managed: false,
    });
    expect(screen.getByRole("link", { name: "Vault" })).toHaveAttribute("href", "/app/vault");
    expect(screen.getByRole("link", { name: "Billing" })).toHaveAttribute("href", "/app/billing");
    expect(screen.getByRole("link", { name: "Settings" })).toHaveAttribute("href", "/app/settings");
    expect(screen.getByRole("link", { name: "Help" })).toHaveAttribute("href", "/app/support");
    expect(screen.queryByRole("link", { name: "Job logins" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Services" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Auto Apply" })).toBeNull();
  });

  it("hides Billing for institute-managed candidates", () => {
    vi.stubGlobal("fetch", vi.fn(async () =>
      new Response(JSON.stringify({ success: true, data: {} }), { status: 200 }),
    ));
    wrap({
      id: "u2",
      email: "campus@example.com",
      first_name: "Riya",
      last_name: "Shah",
      workspace: "app",
      onboarded: true,
      institute_managed: true,
      institute_name: "Campus Tech",
    });
    expect(screen.getByRole("link", { name: "Vault" })).toHaveAttribute("href", "/app/vault");
    expect(screen.queryByRole("link", { name: "Billing" })).toBeNull();
    expect(screen.getByRole("link", { name: "Settings" })).toHaveAttribute("href", "/app/settings");
    expect(screen.getByRole("link", { name: "Help" })).toHaveAttribute("href", "/app/support");
  });
});
