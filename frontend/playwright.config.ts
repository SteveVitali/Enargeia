import { defineConfig } from "@playwright/test";
// Keep account forms out of Playwright failure-context archives.
process.env.PLAYWRIGHT_NO_COPY_PROMPT = "1";
export default defineConfig({
  // Every *.spec.ts under tests/browser/, at any depth. Playwright fails a
  // run that finds no test (no --pass-with-no-tests anywhere).
  testDir: "tests/browser",
  testMatch: "**/*.spec.ts",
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
