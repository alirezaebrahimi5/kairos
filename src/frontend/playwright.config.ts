import { defineConfig, devices } from "@playwright/test";

/**
 * Minimum-viable Playwright config.
 *
 * We only run Chromium locally — one browser is enough for a smoke
 * test, and CI time is worth more than cross-browser coverage at this
 * stage.  The Next.js dev server is spun up by Playwright itself so
 * `npm run test:e2e` is a one-shot command.
 */
export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 60_000,
  retries: process.env.CI ? 2 : 0,
  fullyParallel: true,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : {
        // The smoke test relies on the backend being up as well.
        // We don't boot the backend here because it's a separate
        // process — run ``npm run dev`` (which invokes both) in
        // another terminal, or set E2E_BASE_URL to skip webServer.
        command: "npm run dev",
        url: "http://127.0.0.1:3000",
        reuseExistingServer: !process.env.CI,
        timeout: 120_000,
      },
});
