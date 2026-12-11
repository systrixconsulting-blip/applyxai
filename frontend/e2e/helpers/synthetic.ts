/**
 * Synthetic MP-S5 identities for local browser certification.
 * Passwords stay in process env only — never write credentials into evidence files.
 */
import { expect, type APIRequestContext, type Page } from "@playwright/test";

const PASSWORD = process.env.E2E_SYNTHETIC_PASSWORD || "SyntheticTest!LocalOnly";

export const SYNTHETIC = {
  candidate: process.env.E2E_CANDIDATE_EMAIL || "mp5.candidate@example.test",
  candidate2: process.env.E2E_CANDIDATE2_EMAIL || "mp5.candidate2@example.test",
  agent: process.env.E2E_AGENT_EMAIL || "mp5.agent@example.test",
  unauthAgent: process.env.E2E_UNAUTH_AGENT_EMAIL || "mp5.unauth.agent@example.test",
  admin: process.env.E2E_ADMIN_EMAIL || "mp5.admin@example.test",
  password: PASSWORD,
} as const;

function retryAfterMs(resp: { headers: () => Record<string, string> }, fallbackMs = 65_000): number {
  const raw = resp.headers()["retry-after"];
  const sec = raw ? Number.parseInt(raw, 10) : NaN;
  if (Number.isFinite(sec) && sec > 0) return Math.min(Math.max(sec, 1) * 1000, 90_000);
  return fallbackMs;
}

async function assertAuthedLanding(page: Page, timeout = 20_000) {
  await expect(page).toHaveURL(/\/(app|onboarding|internal|admin)/, { timeout });
}

/**
 * Login through the Vite origin so Set-Cookie applies to the SPA session.
 * Honors 429 Retry-After — never compounds IP login rate limits with UI retries.
 */
export async function loginAs(page: Page, email: string, password = SYNTHETIC.password) {
  for (let attempt = 0; attempt < 5; attempt++) {
    const resp = await page.request.post("/api/auth/login", {
      data: { email, password },
      failOnStatusCode: false,
    });
    const status = resp.status();
    if (status === 200 || status === 201) {
      await page.goto("/app");
      await assertAuthedLanding(page);
      return;
    }
    if (status === 429) {
      await page.waitForTimeout(retryAfterMs(resp));
      continue;
    }
    // Non-rate-limit failure: one UI attempt, then back off.
    await page.goto("/login");
    await page.getByLabel(/^email$/i).fill(email);
    await page.getByLabel(/^password$/i).fill(password);
    await page.getByRole("button", { name: /sign in/i }).click();
    try {
      await assertAuthedLanding(page, 12_000);
      return;
    } catch {
      // If UI also rate-limited, wait a full window before next API attempt.
      await page.waitForTimeout(20_000 * (attempt + 1));
    }
  }
  await assertAuthedLanding(page, 30_000);
}

export async function expectRedirectToLogin(page: Page, path: string) {
  await page.goto(path);
  await expect(page).toHaveURL(/\/login/);
}

export async function apiLogin(request: APIRequestContext, email: string, password = SYNTHETIC.password) {
  return request.post("/api/auth/login", { data: { email, password } });
}
