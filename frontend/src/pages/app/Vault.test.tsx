import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../../components/Toast";
import { VaultPage } from "./Vault";

function wrap() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <ToastProvider>
          <VaultPage />
        </ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("VaultPage", () => {
  it("renders Gmail and job-logins vault sections", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      const path = String(url).split("?")[0];
      if (path.endsWith("/gmail") || path.includes("/gmail/")) {
        return new Response(JSON.stringify({ success: true, data: { configured: false, address: "", status: "" } }), { status: 200 });
      }
      if (path.includes("/job-logins")) {
        return new Response(JSON.stringify({ success: true, data: { items: [] } }), { status: 200 });
      }
      if (path.includes("/portal") || path.includes("/mailbox") || path.includes("/resumes")) {
        return new Response(JSON.stringify({ success: true, data: { items: [], resumes: [] } }), { status: 200 });
      }
      return new Response(JSON.stringify({ success: true, data: {} }), { status: 200 });
    }));
    wrap();
    expect(await screen.findByRole("heading", { name: "Vault" })).toBeInTheDocument();
    expect(screen.getByText(/Dedicated Gmail/i)).toBeInTheDocument();
    expect(screen.getAllByText(/job site logins/i).length).toBeGreaterThan(0);
  });
});
