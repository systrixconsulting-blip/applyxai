/**
 * Soft-launch E2E: signed-in candidate login → apply path.
 * Covers login, AI Job Match (auto-prepare prefs), Discover Jobs, My Applications.
 * Does not submit live external applications (server-side apply stays gated / career-team).
 */
import { expect, test, type Browser, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const email = process.env.E2E_EMAIL || "e2e.r2@applyxai.local";
const password = process.env.E2E_PASSWORD || "E2eR2-Smoke!2026ApplyX";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const authDir = path.join(__dirname, ".auth");
const authFile = path.join(authDir, "signed-in-apply.json");

async function login(page: Page) {
  await page.goto("/login");
  await expect(page.locator("#ax-login-email")).toBeVisible({ timeout: 30_000 });
  await page.locator("#ax-login-email").fill(email);
  await page.getByLabel(/^password$/i).fill(password);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page).toHaveURL(/\/app/, { timeout: 25_000 });
  await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible({ timeout: 20_000 });
}

async function withAuthedPage(browser: Browser, run: (page: Page) => Promise<void>) {
  const context = await browser.newContext({ storageState: authFile });
  const page = await context.newPage();
  try {
    await run(page);
  } finally {
    await context.close();
  }
}

test.describe.serial("signed-in login → apply path", () => {
  test.skip(!email || !password, "Set E2E_EMAIL and E2E_PASSWORD against local Vite+API.");

  test.beforeAll(async ({ browser }) => {
    fs.mkdirSync(authDir, { recursive: true });
    const context = await browser.newContext();
    const page = await context.newPage();
    await login(page);
    await context.storageState({ path: authFile });
    await context.close();
  });

  test("login lands on candidate workspace", async ({ browser }) => {
    await withAuthedPage(browser, async (page) => {
      await page.goto("/app");
      await expect(page).toHaveURL(/\/app/);
      await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
      await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
    });
  });

  test("AI Job Match: open job-setup and exercise apply preferences when unlocked", async ({ browser }) => {
    await withAuthedPage(browser, async (page) => {
      const nav = page.getByRole("navigation", { name: "Main" });
      await page.goto("/app");
      await nav.getByRole("link", { name: "AI Job Match", exact: true }).click();
      await expect(page).toHaveURL(/\/app\/job-setup/);
      await expect(page.getByRole("heading", { name: /job search setup/i })).toBeVisible({ timeout: 20_000 });

      await expect(page.getByRole("heading", { name: /agent job search and applying/i })).toBeVisible();
      const savePrefs = page.getByRole("button", { name: /save preferences/i });
      const lockedHint = page.getByText(/submit your job requirement/i);
      // Preferences unlock only after a non-draft brief; otherwise the apply card stays locked.
      if (await savePrefs.isVisible().catch(() => false)) {
        await savePrefs.click();
        await expect(page).toHaveURL(/\/app\/job-setup/);
      } else {
        await expect(lockedHint).toBeVisible();
      }
      await expect(page.getByRole("heading", { name: /job search setup/i })).toBeVisible();
    });
  });

  test("Discover Jobs shell loads after setup", async ({ browser }) => {
    await withAuthedPage(browser, async (page) => {
      const nav = page.getByRole("navigation", { name: "Main" });
      await page.goto("/app/job-setup");
      await nav.getByRole("link", { name: "Discover Jobs", exact: true }).click();
      await expect(page).toHaveURL(/\/app\/jobs/);
      await expect(page.getByRole("heading", { name: /^jobs$/i })).toBeVisible({ timeout: 20_000 });
    });
  });

  test("My Applications shell loads (apply outcomes)", async ({ browser }) => {
    await withAuthedPage(browser, async (page) => {
      const nav = page.getByRole("navigation", { name: "Main" });
      await page.goto("/app/jobs");
      await nav.getByRole("link", { name: "My Applications", exact: true }).click();
      await expect(page).toHaveURL(/\/app\/applications/);
      await expect(page.getByRole("heading", { name: /^applications$/i })).toBeVisible({ timeout: 20_000 });
      // Soft-launch: monetization off — no checkout from apply path.
      await expect(page).not.toHaveURL(/payment|checkout|billing\/checkout/i);
    });
  });

  test("legacy /app/automation redirects to applications", async ({ browser }) => {
    await withAuthedPage(browser, async (page) => {
      await page.goto("/app/automation");
      await expect(page).toHaveURL(/\/app\/applications/, { timeout: 15_000 });
      await expect(page.getByRole("heading", { name: /^applications$/i })).toBeVisible();
    });
  });

  test("end-to-end path: login → job-setup → jobs → applications", async ({ page }) => {
    await login(page);

    await page.goto("/app/job-setup");
    await expect(page.getByRole("heading", { name: /job search setup/i })).toBeVisible({ timeout: 20_000 });
    await expect(page.getByRole("heading", { name: /agent job search and applying/i })).toBeVisible();
    const savePrefs = page.getByRole("button", { name: /save preferences/i });
    if (await savePrefs.isVisible().catch(() => false)) {
      await savePrefs.click();
    }

    await page.goto("/app/jobs");
    await expect(page.getByRole("heading", { name: /^jobs$/i })).toBeVisible({ timeout: 20_000 });

    await page.goto("/app/applications");
    await expect(page.getByRole("heading", { name: /^applications$/i })).toBeVisible({ timeout: 20_000 });
    await expect(page).not.toHaveURL(/payment|checkout/i);
  });
});

