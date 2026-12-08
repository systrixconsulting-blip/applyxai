import { expect, test, type Browser, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const email = process.env.E2E_EMAIL || "e2e.r2@applyxai.local";
const password = process.env.E2E_PASSWORD || "E2eR2-Smoke!2026ApplyX";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const resumeFixture = path.join(__dirname, "fixtures", "e2e-resume.pdf");
const authDir = path.join(__dirname, ".auth");
const authFile = path.join(authDir, "r2-candidate.json");

async function login(page: Page) {
  await page.goto("/login");
  await page.getByLabel(/^email$/i).fill(email);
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

test.describe("R2 candidate browser smoke", () => {
  test("public homepage loads", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveURL(/\//);
    await expect(page.getByText(/ApplyXAI/i).first()).toBeVisible({ timeout: 20_000 });
  });

  test("candidate registration page is reachable", async ({ page }) => {
    await page.goto("/register");
    await expect(page.getByRole("heading", { name: /apply smarter on linkedin/i })).toBeVisible();
    await expect(page.getByLabel(/^email$/i)).toBeVisible();
    await expect(page.getByLabel(/^password$/i)).toBeVisible();
  });

  test("invalid login shows an error and stays on login", async ({ page }) => {
    await page.goto("/login");
    await expect(page.locator("#ax-login-email")).toBeVisible({ timeout: 30_000 });
    await page.locator("#ax-login-email").fill("definitely-not-a-user@applyxai.local");
    await page.getByLabel(/^password$/i).fill("WrongPassword!999");
    await page.getByRole("button", { name: /sign in/i }).click();
    await expect(page).toHaveURL(/\/login/);
    await expect(page.getByText(/invalid|incorrect|credentials|could not|failed/i).first()).toBeVisible({
      timeout: 15_000,
    });
  });

  test.describe.serial("authenticated journey", () => {
    test.skip(!email || !password, "Set E2E_EMAIL and E2E_PASSWORD for authenticated steps.");

    test.beforeAll(async ({ browser }) => {
      fs.mkdirSync(authDir, { recursive: true });
      const context = await browser.newContext();
      const page = await context.newPage();
      await login(page);
      await context.storageState({ path: authFile });
      await context.close();
    });

    test("valid login reaches dashboard", async ({ browser }) => {
      await withAuthedPage(browser, async (page) => {
        await page.goto("/app");
        await expect(page.getByText(/ready to take the next step/i)).toBeVisible();
      });
    });

    test("authenticated navigation survives page refresh", async ({ browser }) => {
      await withAuthedPage(browser, async (page) => {
        await page.goto("/app");
        await expect(page.getByText(/ready to take the next step/i)).toBeVisible();
        await page.reload({ waitUntil: "domcontentloaded" });
        await expect(page).toHaveURL(/\/app/);
        await expect(page.getByText(/ready to take the next step/i)).toBeVisible({ timeout: 20_000 });
      });
    });

    test("resume studio loads; upload when under plan limit", async ({ browser }) => {
      await withAuthedPage(browser, async (page) => {
        await page.goto("/app/resumes");
        await expect(page.getByRole("heading", { name: /^resumes$/i })).toBeVisible();

        const uploadBtn = page.getByRole("button", { name: /upload resume/i });
        await expect(uploadBtn).toBeVisible();
        if (await uploadBtn.isEnabled()) {
          const fileInput = page.getByLabel("Choose resume file");
          await fileInput.setInputFiles(resumeFixture);
          await expect(page.getByText(/e2e-resume/i).first()).toBeVisible({ timeout: 30_000 });
        } else {
          await expect(page.getByText(/plan allows|all \d+ resumes/i).first()).toBeVisible();
        }
      });
    });

    test("job marketplace shell loads", async ({ browser }) => {
      await withAuthedPage(browser, async (page) => {
        await page.goto("/app/jobs");
        await expect(page.getByRole("heading", { name: /^jobs$/i })).toBeVisible();
        await expect(page.getByRole("heading", { name: /browse all jobs/i })).toBeVisible();
      });
    });

    test("application management loads (mock destinations only)", async ({ browser }) => {
      await withAuthedPage(browser, async (page) => {
        await page.goto("/app/applications");
        await expect(page.getByRole("heading", { name: /^applications$/i })).toBeVisible();
        // Live destination apply must remain disabled; this certifies the management shell only.
        await expect(page).not.toHaveURL(/payment|checkout/i);
      });
    });

    test("settings page loads", async ({ browser }) => {
      await withAuthedPage(browser, async (page) => {
        await page.goto("/app/settings");
        await expect(page.getByRole("heading", { name: /^settings$/i })).toBeVisible();
      });
    });
  });

  test("unauthenticated protected routes redirect to login", async ({ page }) => {
    await page.goto("/app");
    await expect(page).toHaveURL(/\/login/);
    await page.goto("/app/jobs");
    await expect(page).toHaveURL(/\/login/);
    await page.goto("/admin");
    await expect(page).toHaveURL(/\/login/);
  });
});