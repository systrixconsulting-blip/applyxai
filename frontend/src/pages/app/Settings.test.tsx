import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ME_KEY } from "../../auth/session";
import { ToastProvider } from "../../components/Toast";
import { SettingsPage } from "./Pages";

function wrap() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  client.setQueryData(ME_KEY, {
    id: "u1",
    email: "student@example.com",
    first_name: "Asha",
    last_name: "Rao",
    workspace: "app",
    onboarded: true,
    created_at: "2026-01-01T00:00:00+00:00",
    last_login_at: "2026-12-08T00:00:00+00:00",
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <ToastProvider>
          <SettingsPage />
        </ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("SettingsPage", () => {
  it("shows account card and logout-everywhere confirm dialog", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      const path = String(url).split("?")[0];
      if (path.includes("/auth/me")) {
        return new Response(JSON.stringify({
          success: true,
          data: {
            id: "u1",
            email: "student@example.com",
            first_name: "Asha",
            last_name: "Rao",
            workspace: "app",
            onboarded: true,
            created_at: "2026-01-01T00:00:00+00:00",
            last_login_at: "2026-12-08T00:00:00+00:00",
          },
        }), { status: 200 });
      }
      return new Response(JSON.stringify({ success: true, data: { types: {}, email_enabled: true } }), { status: 200 });
    }));
    wrap();
    expect(await screen.findByRole("heading", { name: "Settings" })).toBeInTheDocument();
    expect(screen.getByText("student@example.com")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Email me a reset link/i })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Log out of all devices/i }));
    expect(await screen.findByRole("heading", { name: /Log out everywhere/i })).toBeInTheDocument();
  });
});
