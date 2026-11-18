import { defineConfig } from "@playwright/test";
// Keep account forms out of Playwright failure-context archives.
process.env.PLAYWRIGHT_NO_COPY_PROMPT = "1";
export default defineConfig({
  testDir: "tests",
  testMatch: "*.spec.ts",
  workers: 1,
  retries: 0,
  reporter: "list",
  use: {
    headless: true,
    trace: "off",
    video: "off",
    screenshot: "off",
    serviceWorkers: "block",
  },
});
