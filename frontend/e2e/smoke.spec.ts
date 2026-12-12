import { expect, test, type Browser, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const email = process.env.E2E_EMAIL || "";
const password = process.env.E2E_PASSWORD || "";
const authFile = path.join(path.dirname(fileURLToPath(import.meta.url)), ".auth", "r2-candidate.json");

async function login(page: Page) {
  await page.goto("/login");
  await page.getByLabel(/^email$/i).fill(email);
  await page.getByLabel(/^password$/i).fill(password);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page).toHaveURL(/\/app/, { timeout: 20_000 });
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

test.describe("candidate smokes", () => {
  test("unauthenticated visits to protected routes redirect to login", async ({ page }) => {
    await page.goto("/app");
    await expect(page).toHaveURL(/\/login/);
    await page.goto("/admin");
    await expect(page).toHaveURL(/\/login/);
  });

  test.describe("authenticated candidate flows", () => {
    test.skip(!email || !password, "Set E2E_EMAIL and E2E_PASSWORD against local Vite+API.");

    test("session persistence, core pages, and role boundaries", async ({ browser }) => {
      test.skip(!fs.existsSync(authFile), "Run r2_candidate_journey authenticated setup first.");

      await withAuthedPage(browser, async (page) => {
        await page.goto("/app");
        await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible({ timeout: 15_000 });

        await page.reload();
        await expect(page).toHaveURL(/\/app/);

        const nav = page.getByRole("navigation", { name: "Main" });

        await nav.getByRole("link", { name: "Discover Jobs", exact: true }).click();
        await expect(page).toHaveURL(/\/app\/jobs/);
        await expect(page.getByRole("heading", { name: /^jobs$/i })).toBeVisible();

        await nav.getByRole("link", { name: "My Applications", exact: true }).click();
        await expect(page).toHaveURL(/\/app\/applications/);
        await expect(page.getByRole("heading", { name: /^applications$/i })).toBeVisible();

        await nav.getByRole("link", { name: "AI Job Match", exact: true }).click();
        await expect(page).toHaveURL(/\/app\/job-setup/);
        await expect(page.getByRole("heading", { name: /job search setup/i })).toBeVisible();

        await page.goto("/app/automation");
        await expect(page).toHaveURL(/\/app\/applications/);

        for (const restricted of ["/admin", "/institute", "/internal"]) {
          await page.goto(restricted);
          await expect(page).toHaveURL(/\/app/);
        }
      });
    });
  });
});