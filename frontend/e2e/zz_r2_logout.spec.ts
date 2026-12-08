import { expect, test, type Browser } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const authFile = path.join(path.dirname(fileURLToPath(import.meta.url)), ".auth", "r2-candidate.json");

async function withAuthedPage(browser: Browser, run: (page: import("@playwright/test").Page) => Promise<void>) {
  const context = await browser.newContext({ storageState: authFile });
  const page = await context.newPage();
  try {
    await run(page);
  } finally {
    await context.close();
  }
}

test.describe("R2 logout (runs last)", () => {
  test.skip(!fs.existsSync(authFile), "Authenticated setup must run first.");

  test("logout clears session and blocks protected routes", async ({ browser }) => {
    await withAuthedPage(browser, async (page) => {
      await page.goto("/app");
      await page.getByRole("button", { name: /log out/i }).click();
      await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
      await page.goto("/app");
      await expect(page).toHaveURL(/\/login/);
    });
  });
});