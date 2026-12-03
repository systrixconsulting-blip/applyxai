import { expect, test, type Page } from "@playwright/test";

const email = process.env.E2E_EMAIL || "";
const password = process.env.E2E_PASSWORD || "";

async function dismissWelcomeModalIfOpen(page: Page) {
  const remindLater = page.getByRole("button", { name: /remind me later/i });
  if (await remindLater.isVisible({ timeout: 3_000 }).catch(() => false)) {
    await remindLater.click();
    await expect(remindLater).toBeHidden();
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

    test("login, persistence, dashboard, profile, jobs, applications, role boundaries, and logout", async ({ page }) => {
      await page.goto("/login");
      await page.getByLabel(/email/i).fill(email);
      await page.getByPlaceholder("Your password").fill(password);
      await page.getByRole("button", { name: /log in to workspace|log in|sign in/i }).click();
      await expect(page).toHaveURL(/\/app/, { timeout: 20_000 });

      // Wait for dashboard render, then dismiss welcome dialog if shown.
      await expect(page.getByRole("heading", { name: /dashboard|home/i }).first()).toBeVisible({ timeout: 15_000 });
      await dismissWelcomeModalIfOpen(page);

      // Session persistence across reload
      await page.reload();
      await expect(page).toHaveURL(/\/app/);
      await expect(page.getByRole("heading", { name: /dashboard|home/i }).first()).toBeVisible({ timeout: 15_000 });
      await dismissWelcomeModalIfOpen(page);

      const nav = page.getByRole("navigation", { name: "Main" });

      // Profile access
      await nav.getByRole("link", { name: "Master Profile", exact: true }).click();
      await expect(page).toHaveURL(/\/app\/profile/);
      await expect(page.getByRole("heading", { name: /master profile/i }).first()).toBeVisible();

      // Jobs view
      await nav.getByRole("link", { name: "Jobs", exact: true }).click();
      await expect(page).toHaveURL(/\/app\/jobs/);
      await expect(page.getByRole("heading", { name: /jobs/i }).first()).toBeVisible();
      await expect(page.getByText("Senior Python Engineer").first()).toBeVisible();

      // Applications navigation & view
      await nav.getByRole("link", { name: "Applications", exact: true }).click();
      await expect(page).toHaveURL(/\/app\/applications/);
      await expect(page.getByRole("heading", { name: /applications/i }).first()).toBeVisible();
      await expect(page.getByText("Senior Python Engineer").first()).toBeVisible();

      // Automation view
      await nav.getByRole("link", { name: "Automation", exact: true }).click();
      await expect(page).toHaveURL(/\/app\/automation/);
      await expect(page.getByRole("heading", { name: /automation/i }).first()).toBeVisible();

      // Role boundaries: candidate cannot access admin, institute, or internal workspaces
      for (const restricted of ["/admin", "/institute", "/internal"]) {
        await page.goto(restricted);
        await expect(page).toHaveURL(/\/app/);
      }
      await dismissWelcomeModalIfOpen(page);

      // Logout + verify session cleared
      await page.getByRole("button", { name: /log out/i }).click();
      await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
      await page.goto("/app/profile");
      await expect(page).toHaveURL(/\/login/);
    });
  });
});
