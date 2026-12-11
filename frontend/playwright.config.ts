import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, devices } from "@playwright/test";

const configDir = path.dirname(fileURLToPath(import.meta.url));

const dedicatedWindowsCache = "D:\\Playwright\\applyxainew";
const envCache = (process.env.PLAYWRIGHT_BROWSERS_PATH || "").trim();
const hasChromiumInDir = (dir: string): boolean => {
  try {
    return fs.existsSync(dir) && fs.readdirSync(dir).some((entry) => entry.startsWith("chromium"));
  } catch {
    return false;
  }
};
if (!hasChromiumInDir(envCache) && hasChromiumInDir(dedicatedWindowsCache)) {
  process.env.PLAYWRIGHT_BROWSERS_PATH = path.normalize(dedicatedWindowsCache);
}

const baseURL = process.env.E2E_BASE_URL || "http://127.0.0.1:5173";
const evidenceBrowser = path.resolve(
  configDir,
  "../docs/mp-s5/evidence/browser",
);

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  outputDir: path.join(evidenceBrowser, "test-results"),
  use: {
    baseURL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  reporter: [
    ["list"],
    ["json", { outputFile: path.join(evidenceBrowser, "playwright-results.json") }],
  ],
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
