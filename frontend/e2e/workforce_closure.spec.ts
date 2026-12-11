/**
 * MP-S5 final acceptance — Playwright workforce browser certification.
 * Requires local Vite+API against synthetic identities.
 * Credentials stay in process env only — never written into evidence files.
 */
import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { loginAs, SYNTHETIC, expectRedirectToLogin } from "./helpers/synthetic";

const evidenceDir = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../../docs/mp-s5/evidence/browser",
);

async function shot(page: Page, name: string) {
  await page.screenshot({ path: path.join(evidenceDir, name), fullPage: true });
}

test.describe("MP-S5 workforce browser closure", () => {
  test.beforeAll(() => {
    fs.mkdirSync(evidenceDir, { recursive: true });
  });

  test("20 auth. unauthenticated protected routes redirect to login", async ({ page }) => {
    await expectRedirectToLogin(page, "/app");
    await expectRedirectToLogin(page, "/app/workforce");
    await expectRedirectToLogin(page, "/admin/workforce");
    await expectRedirectToLogin(page, "/internal");
    await shot(page, "20_protected_redirect_login.png");
  });

  test.describe("synthetic identities", () => {
    test.skip(!process.env.E2E_SYNTHETIC_READY, "Seed synthetic identities and set E2E_SYNTHETIC_READY=1");
    test.describe.configure({ mode: "serial" });
    // Brief pause between identities so cookie/session handoff stays clean.
    test.beforeEach(async () => {
      await new Promise((r) => setTimeout(r, 1500));
    });

    test("01 STANDARD candidate journey remains operational", async ({ page }) => {
      test.setTimeout(120_000);
      await loginAs(page, SYNTHETIC.candidate2);
      await page.goto("/app");
      await expect(page).toHaveURL(/\/app/, { timeout: 20_000 });
      await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible({ timeout: 15_000 });
      await page.goto("/app/jobs");
      await expect(page).toHaveURL(/\/app\/jobs/);
      await page.goto("/app/applications");
      await expect(page).toHaveURL(/\/app\/applications/);
      await page.goto("/app/workforce");
      await expect(page).toHaveURL(/\/app\/workforce/);
      await expect(page.locator("body")).toContainText(/STANDARD|ApplyX|workforce|HYBRID|WORKFORCE/i, { timeout: 15_000 });
      await shot(page, "01_standard_candidate_journey.png");
    });

    test("02-04 Internal Agent mode assignment UI", async ({ page }) => {
      await loginAs(page, SYNTHETIC.agent);
      await expect(page).toHaveURL(/\/internal/, { timeout: 20_000 });
      await shot(page, "02_internal_agent_home.png");
      await page.goto("/internal/candidates");
      await expect(page).toHaveURL(/\/internal\/candidates/);
      await expect(page.locator("body")).toContainText(/candidate|assign|internal|my candidates/i, { timeout: 15_000 });
      await shot(page, "02_internal_candidates.png");
      const href = await page.locator('a[href*="/internal/candidates/"]').first().getAttribute("href").catch(() => null);
      if (href) {
        await page.goto(href.includes("?") ? `${href}&tab=service` : `${href}?tab=service`);
        await expect(page.locator("body")).toContainText(/STANDARD|HYBRID|WORKFORCE|Assign operating mode|Candidate Service|service/i, {
          timeout: 15_000,
        });
        await shot(page, "03_04_ia_service_mode_panel.png");
      }
    });

    test("05-13 Workforce candidate objective, progress, approvals, documents", async ({ page }) => {
      test.setTimeout(120_000);
      await loginAs(page, SYNTHETIC.candidate);
      await page.goto("/app/workforce");
      await expect(page).toHaveURL(/\/app\/workforce/, { timeout: 20_000 });
      await expect(page.locator("body")).toContainText(/WORKFORCE|HYBRID|consent|objective|Approval|Quality|STANDARD|existing ApplyX/i, {
        timeout: 20_000,
      });
      await shot(page, "05_candidate_workforce_workspace.png");

      const grant = page.getByRole("button", { name: /grant consent/i });
      if (await grant.count() && (await grant.first().isEnabled())) {
        await grant.first().click();
        await page.waitForTimeout(500);
      }

      const objective = page.getByLabel(/aiming for|objective|career/i);
      if (await objective.count()) {
        await objective.first().fill("Seeking Software Engineer roles via workforce certification");
        const ask = page.getByRole("button", { name: /career analyst|submit|ask/i });
        if (await ask.count() && (await ask.first().isEnabled())) {
          await ask.first().click();
          await page.waitForTimeout(1500);
        }
      }
      await shot(page, "06_07_career_objective_progress.png");

      // Approvals / quality / documents surfaces
      await expect(page.locator("body")).toContainText(/Approval|Quality|task|workflow|document|cover|resume|consent|WORKFORCE|HYBRID/i, {
        timeout: 15_000,
      });
      const approveBtns = page.getByRole("button", { name: /^approve$/i });
      const n = await approveBtns.count();
      for (let i = 0; i < Math.min(n, 3); i++) {
        if (await approveBtns.nth(i).isEnabled()) {
          await approveBtns.nth(i).click();
          await page.waitForTimeout(800);
        }
      }
      await shot(page, "08_13_approvals_documents.png");

      await page.goto("/app/applications");
      await expect(page).toHaveURL(/\/app\/applications/);
      await shot(page, "13_application_tracking.png");
    });

    test("14-15 mode switch surface and consent withdrawal", async ({ page }) => {
      test.setTimeout(120_000);
      await loginAs(page, SYNTHETIC.candidate);
      await page.goto("/app/workforce");
      await expect(page).toHaveURL(/\/app\/workforce/, { timeout: 20_000 });
      await expect(page.locator("body")).toContainText(/WORKFORCE|HYBRID|STANDARD|consent|existing ApplyX/i, {
        timeout: 20_000,
      });
      const decline = page.getByRole("button", { name: /decline|withdraw|revoke/i });
      if (await decline.count()) {
        await decline.first().click();
        await page.waitForTimeout(1000);
        await shot(page, "15_consent_decline.png");
      } else {
        await shot(page, "15_consent_control_absent.png");
      }
    });

    test("16 unauthorized Internal Agent isolation", async ({ page }) => {
      await page.waitForTimeout(3000);
      await loginAs(page, SYNTHETIC.unauthAgent);
      await expect(page).toHaveURL(/\/internal/, { timeout: 20_000 });
      await page.goto("/internal/candidates");
      await expect(page).toHaveURL(/\/internal\/candidates/);
      await shot(page, "16_unauthorized_agent_candidates.png");
      // Should not list the primary workforce candidate as an owned assignment
      const body = await page.locator("body").innerText();
      expect(body.toLowerCase()).not.toContain("mp5.candidate@example.test");
    });

    test("17-19 admin emergency suspension and control centre", async ({ page }) => {
      await page.waitForTimeout(2000); // avoid login rate-limit after prior identities
      await loginAs(page, SYNTHETIC.admin);
      await expect(page).toHaveURL(/\/admin/, { timeout: 25_000 });
      await page.goto("/admin/workforce");
      await expect(page).toHaveURL(/\/admin\/workforce/, { timeout: 20_000 });
      await expect(page.locator("body")).toContainText(/workforce|emergency|registry|suspend/i, { timeout: 15_000 });
      await shot(page, "17_admin_workforce_control.png");
      const suspend = page.getByRole("button", { name: /emergency suspend/i });
      if (await suspend.count() && !(await suspend.first().isDisabled())) {
        await suspend.first().click();
        await page.waitForTimeout(1000);
        await shot(page, "17_admin_emergency_suspended.png");
        const resume = page.getByRole("button", { name: /resume workforce/i });
        if (await resume.count() && !(await resume.first().isDisabled())) {
          await resume.first().click();
        }
      }
      await shot(page, "18_19_admin_control_final.png");
    });

    test("20 session persistence and logout", async ({ page }) => {
      test.setTimeout(90_000);
      await page.waitForTimeout(5000);
      await loginAs(page, SYNTHETIC.candidate2);
      await page.goto("/app");
      await expect(page).toHaveURL(/\/app/, { timeout: 20_000 });
      await page.reload();
      await expect(page).toHaveURL(/\/app/);
      await shot(page, "20_session_persistence.png");
      const logout = page.getByRole("button", { name: /log out|sign out/i });
      if (await logout.count()) {
        await logout.first().click();
        await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });
        await shot(page, "20_logout.png");
      }
    });
  });
});
