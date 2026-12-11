import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OnboardingPage } from "./Onboarding";

function wrap() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={["/onboarding"]}>
        <OnboardingPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("OnboardingPage", () => {
  it("shows resume-first step chrome for app workspace users", async () => {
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
            onboarded: false,
          },
        }), { status: 200 });
      }
      if (path.includes("/resumes")) {
        return new Response(JSON.stringify({ success: true, data: { resumes: [] } }), { status: 200 });
      }
      return new Response(JSON.stringify({ success: true, data: {} }), { status: 200 });
    }));
    wrap();
    expect(await screen.findByLabelText("Setup progress")).toBeInTheDocument();
    expect(screen.getByText(/Upload your resume first/i)).toBeInTheDocument();
  });
});
