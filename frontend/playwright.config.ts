import fs from "node:fs";
import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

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

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
