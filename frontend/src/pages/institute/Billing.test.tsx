import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../../components/Toast";
import { PartnerCommissionsPage } from "../partner/Pages";
import { InstituteBillingPage } from "./Billing";

const page = (items: unknown[]) => ({ items, total: items.length, page: 1, page_size: 20 });
const ok = (data: unknown) => new Response(JSON.stringify({ success: true, data }), { status: 200 });

function renderPage(ui: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <ToastProvider>{ui}</ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("institute billing", () => {
  it("lists payments and links each invoice to its PDF", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      if (url.includes("/institute/payments")) {
        return ok(page([{ id: "p1", amount_cents: 99900, currency: "INR", status: "captured", method: "card", description: "Campus plan", paid_at: "2026-12-01T00:00:00Z" }]));
      }
      if (url.includes("/institute/invoices")) {
        return ok(page([{ id: "i1", payment_id: "p1", user_id: "u1", invoice_number: "INV-0001", status: "issued", issued_at: null,
          taxable_cents: 84661, cgst_cents: 7620, sgst_cents: 7620, igst_cents: 0, total_cents: 99900, currency: "INR", created_at: null }]));
      }
      throw new Error(`unexpected request: ${url}`);
    }));
    renderPage(<InstituteBillingPage />);
    expect(await screen.findByText("INV-0001")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "PDF" }).getAttribute("href")).toContain("/institute/invoices/i1/pdf");
    expect(await screen.findByText(/Campus plan/)).toBeInTheDocument();
  });

  it("explains an empty billing history instead of spinning", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ok(page([]))));
    renderPage(<InstituteBillingPage />);
    expect(await screen.findByText(/No payments yet/)).toBeInTheDocument();
    expect(screen.getByText(/student-type advance/i)).toBeInTheDocument();
    expect(screen.getByText(/GST invoices appear here/)).toBeInTheDocument();
  });
});

describe("partner pages on failure", () => {
  it("shows the error instead of an endless spinner", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response(
      JSON.stringify({ success: false, error: { code: "SERVER", message: "Commissions are unavailable." } }), { status: 500 },
    )));
    renderPage(<PartnerCommissionsPage />);
    expect(await screen.findByText(/Commissions are unavailable/)).toBeInTheDocument();
  });
});
