import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RequireAdmin, RequireInternalAgent } from "./session";
import { ToastProvider } from "../components/Toast";
import type { User } from "../types";
import { CandidateCataloguePage } from "../pages/app/Catalogue";
import { AdminCataloguePage } from "../pages/admin/Catalogue";

const base: User = {
  id: "u1",
  email: "u@example.com",
  first_name: "U",
  last_name: "Ser",
  is_verified: true,
  is_admin: false,
  created_at: "2026-10-01T00:00:00+00:00",
  last_login_at: null,
  workspace: "app",
};

const agent: User = { ...base, id: "a1", email: "agent@example.com", workspace: "internal_agent", staff_role: "internal_agent" };
const admin: User = { ...base, id: "boss", email: "boss@example.com", is_admin: true };

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });

function mockApi(routes: Record<string, unknown>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
    if (!(key in routes)) throw new Error(`unexpected request: ${key}`);
    return ok(routes[key]);
  }));
}

function renderRoutes(path: string, routes: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <ToastProvider>
          <Routes>{routes}</Routes>
        </ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("RequireInternalAgent", () => {
  it("allows internal_agent workspace", async () => {
    mockApi({ "GET /api/auth/me": { user: agent } });
    renderRoutes("/internal", <>
      <Route path="/internal" element={<RequireInternalAgent><p>internal home</p></RequireInternalAgent>} />
    </>);
    expect(await screen.findByText("internal home")).toBeInTheDocument();
  });

  it("redirects app workspace to /app", async () => {
    mockApi({ "GET /api/auth/me": { user: base } });
    renderRoutes("/internal", <>
      <Route path="/internal" element={<RequireInternalAgent><p>internal home</p></RequireInternalAgent>} />
      <Route path="/app" element={<p>candidate app</p>} />
    </>);
    expect(await screen.findByText("candidate app")).toBeInTheDocument();
  });
});

describe("catalogue pages", () => {
  it("candidate catalogue shows empty state when API returns no items", async () => {
    mockApi({
      "GET /api/auth/me": { user: base },
      "GET /api/catalogue/products": { items: [] },
    });
    renderRoutes("/app/catalogue", <Route path="/app/catalogue" element={<CandidateCataloguePage />} />);
    expect(await screen.findByText("No services available")).toBeInTheDocument();
  });

  it("admin catalogue loads with draft helper copy", async () => {
    mockApi({
      "GET /api/auth/me": { user: admin },
      "GET /api/admin/catalogue/products": { items: [] },
      "GET /api/admin/catalogue/price-books": { items: [] },
    });
    renderRoutes("/admin/catalogue", <Route path="/admin/catalogue" element={<RequireAdmin><AdminCataloguePage /></RequireAdmin>} />);
    expect(await screen.findByText("Product catalogue")).toBeInTheDocument();
    expect(screen.getByText(/Draft SKUs and prices only/)).toBeInTheDocument();
  });
});
