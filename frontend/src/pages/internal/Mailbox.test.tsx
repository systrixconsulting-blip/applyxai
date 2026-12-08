import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../../components/Toast";
import { MailboxPanel } from "./Mailbox";

const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });
const base = "/api/internal/portals";

const page = {
  account: "jobs@gmail.com", folder: "inbox", q: "", page: 1, page_size: 25, total: 1, folder_total: 1,
  items: [{ uid: "7", unread: true, subject: "Interview invite", to: "jobs@gmail.com", date: "2026-12-04T10:00:00+00:00", from: { name: "Acme HR", email: "hr@acme.com" } }],
};
const message = {
  uid: "7", account: "jobs@gmail.com", folder: "inbox", unread: true, subject: "Interview invite", from: { name: "Acme HR", email: "hr@acme.com" },
  to: "jobs@gmail.com", cc: "", date: "2026-12-04T10:00:00+00:00", body: "Please join us on Monday.", truncated: false,
  attachments: [{ name: "agenda.pdf", type: "application/pdf", size: 2048 }],
};
const sentRow = {
  id: "s1", to_email: "hr@globex.com", subject: "Application for QA", status: "sent", error_message: "",
  body: "Dear team, I am applying.", attachment_name: "resume.pdf", created_at: "2026-12-03T09:00:00+00:00",
};

const options = {
  resumes: [{ id: "r1", name: "Backend CV", is_default: false }, { id: "r2", name: "Main CV", is_default: true }],
  jobs: [{ id: "j1", title: "QA Engineer", company: "Globex", score: 82 }],
  gmail: { configured: true, address: "jobs@gmail.com" },
};
const sent: Record<string, unknown>[] = [];

function mock(gmail: unknown) {
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.split("?")[0].replace(/^.*\/api/, "");
    if (path === `${base.replace("/api", "")}/gmail/c1`) return ok(gmail);
    if (path.endsWith("/mail-history")) return ok({ items: [sentRow] });
    if (path.endsWith("/mail-apply/options")) return ok(options);
    if (path.endsWith("/mail-apply") && init?.method === "POST") { sent.push(JSON.parse(String(init.body))); return ok({ status: "sent", error_message: "" }); }
    if (path.endsWith("/mailbox/c1/messages")) return ok(page);
    if (path.endsWith("/mailbox/c1/messages/7")) return ok(message);
    throw new Error(`unexpected request: ${url}`);
  }));
}

function renderPanel() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}><ToastProvider><MailboxPanel candidateId="c1" candidateName="Priya Nair" /></ToastProvider></QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("Mailbox", () => {
  it("reads a message from the connected Gmail, with sender, text and attachments", async () => {
    mock({ configured: true, address: "jobs@gmail.com" });
    renderPanel();
    await userEvent.click(await screen.findByRole("button", { name: /Interview invite/ }));
    expect(await screen.findByText("Please join us on Monday.")).toBeInTheDocument();
    expect(screen.getByText(/agenda\.pdf/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Reply/ })).toBeInTheDocument();
  });

  it("shows what was sent from ApplyXAI in Applications sent", async () => {
    mock({ configured: true, address: "jobs@gmail.com" });
    renderPanel();
    await userEvent.click(await screen.findByRole("button", { name: /Applications sent/ }));
    await userEvent.click(await screen.findByRole("button", { name: /Application for QA/ }));
    expect(await screen.findByText("Dear team, I am applying.")).toBeInTheDocument();
    expect(screen.getByText(/resume\.pdf/)).toBeInTheDocument();
  });

  it("asks to connect a Gmail when none is stored and keeps the live folders off", async () => {
    mock({ configured: false, address: "" });
    renderPanel();
    expect(await screen.findByRole("button", { name: /Connect Gmail/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Inbox/ })).toBeDisabled();
    expect(await screen.findByText("Connect a Gmail first")).toBeInTheDocument();
  });

  it("composes an application with the default resume and the chosen job", async () => {
    mock({ configured: true, address: "jobs@gmail.com" });
    sent.length = 0;
    renderPanel();
    await userEvent.click(await screen.findByRole("button", { name: /Compose/ }));
    const resume = (await screen.findByLabelText("Attach resume")) as HTMLSelectElement;
    await vi.waitFor(() => expect(resume.value).toBe("r2"));
    await userEvent.selectOptions(screen.getByLabelText("Job (optional)"), "j1");
    expect((screen.getByLabelText("Subject") as HTMLInputElement).value).toBe("Application for QA Engineer at Globex");
    await userEvent.type(screen.getByLabelText("To"), "hr@globex.com");
    await userEvent.type(within(document.querySelector("dialog")!).getByLabelText("Message"), "Hello");
    await userEvent.click(within(document.querySelector("dialog")!).getByRole("button", { name: /Send/, hidden: true }));
    await vi.waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]).toMatchObject({ candidate_id: "c1", to_email: "hr@globex.com", job_id: "j1", resume_id: "r2" });
  });
});
