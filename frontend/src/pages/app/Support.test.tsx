import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SupportPage } from "./Support";

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });

function mockSupport(agents: { name: string }[]) {
  const calls: { key: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
    calls.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    if (key === "GET /api/support/thread") {
      return ok({
        thread: { id: "t1", user_id: "u1", email: "me@example.com", name: "Me", last_message_at: null },
        agents,
        messages: [
          { id: "m1", sender: "agent", kind: "text", body: "Hi, I am looking at your resume.", meta: { staff_name: "Asha Rao" }, created_at: "2026-12-03T09:00:00+00:00" },
          { id: "m2", sender: "admin", kind: "text", body: "Welcome aboard.", meta: {}, created_at: "2026-12-03T09:01:00+00:00" },
        ],
      });
    }
    if (key === "POST /api/support/messages") return ok({ message: {} });
    return ok({});
  }));
  return calls;
}

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}><MemoryRouter><SupportPage /></MemoryRouter></QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("candidate chat", () => {
  it("shows the assigned agent and labels their messages", async () => {
    mockSupport([{ name: "Asha Rao" }]);
    renderPage();
    expect(await screen.findByText("Hi, I am looking at your resume.")).toBeInTheDocument();
    expect(screen.getByText("Your agent · Asha Rao")).toBeInTheDocument();
    expect(screen.getByText(/is your assigned agent/)).toBeInTheDocument();
    expect(screen.getByText("Support")).toBeInTheDocument();
  });

  it("does not mention an agent when none is assigned, and still sends messages", async () => {
    const calls = mockSupport([]);
    renderPage();
    await screen.findByText("Welcome aboard.");
    expect(screen.queryByText(/assigned agent/)).not.toBeInTheDocument();
    await userEvent.type(screen.getByPlaceholderText("Write a message"), "Hello there");
    await userEvent.click(screen.getByRole("button", { name: "Send" }));
    await vi.waitFor(() => expect(calls.find((c) => c.key === "POST /api/support/messages")?.body).toEqual({ body: "Hello there" }));
  });

  it("answers an agent's question request inside the chat", async () => {
    const calls: { key: string; body: unknown }[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      const key = `${init?.method ?? "GET"} ${url.split("?")[0]}`;
      calls.push({ key, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      if (key === "GET /api/support/thread") {
        return ok({
          thread: { id: "t1", user_id: "u1", email: "me@example.com", name: "Me", last_message_at: null },
          agents: [{ name: "Asha Rao" }],
          messages: [{
            id: "m9", sender: "agent", kind: "text", body: "Please confirm these answers.", created_at: "2026-12-03T09:00:00+00:00",
            meta: { staff_name: "Asha Rao", answer_request: { preparation_id: "p1", job: "Python Developer", status: "open", questions: [
              { key: "notice_period", question: "What is your notice period?", answer_type: "text" },
              { key: "work_authorization", question: "Are you authorized to work in the job location?", answer_type: "yes_no" },
            ] } },
          }],
        });
      }
      return ok({ messages: [] });
    }));
    renderPage();
    const send = await screen.findByRole("button", { name: "Send my answers" });
    expect(send).toBeDisabled();
    await userEvent.type(screen.getByLabelText("What is your notice period?"), "30 days");
    await userEvent.selectOptions(screen.getByLabelText("Are you authorized to work in the job location?"), "yes");
    await userEvent.click(send);
    await vi.waitFor(() => expect(calls.find((c) => c.key === "POST /api/support/answer-requests/m9")?.body).toEqual({
      answers: [{ key: "notice_period", answer: "30 days" }, { key: "work_authorization", answer: "yes" }],
    }));
  });
});
