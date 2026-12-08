import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const evidenceDir = path.resolve("..", "docs", "audit", "production_remediation_20261207", "evidence", "browser");

test.beforeAll(() => {
  fs.mkdirSync(evidenceDir, { recursive: true });
});

test.describe("R2 public browser smoke (no live apply / payment / email)", () => {
  test("public homepage loads", async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(String(err)));
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });
    await page.goto("/");
    await expect(page.locator("body")).toBeVisible();
    await page.screenshot({ path: path.join(evidenceDir, "01_homepage.png"), fullPage: true });
    // Brand should be present on the landing composition.
    await expect(page.getByText(/ApplyX/i).first()).toBeVisible({ timeout: 15_000 });
    fs.writeFileSync(path.join(evidenceDir, "01_homepage_console.json"), JSON.stringify(errors, null, 2));
  });

  test("login page is reachable", async ({ page }) => {
    await page.goto("/login", { waitUntil: "domcontentloaded" });
    // DEF-018 root cause was a Playwright strict-mode .or() assertion matching three
    // simultaneous nodes (heading + copy + email). Form was already interactive.
    await expect(page.locator("#ax-login-email")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole("heading", { name: /welcome back/i })).toBeVisible();
    await expect(page.getByLabel(/^password$/i)).toBeVisible();
    await expect(page.getByRole("button", { name: /sign in/i })).toBeVisible();
    await page.screenshot({ path: path.join(evidenceDir, "02_login.png"), fullPage: true });
  });

  test("protected /app redirects to login when unauthenticated", async ({ page }) => {
    await page.goto("/app");
    await expect(page).toHaveURL(/\/login/);
    await page.screenshot({ path: path.join(evidenceDir, "03_app_redirect_login.png") });
  });
});
