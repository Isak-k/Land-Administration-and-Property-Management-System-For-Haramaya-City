import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end smoke tests. Browsers must be installed once per machine with:
 *   npx playwright install
 * The web server command builds first because preview serves the production
 * bundle; adjust if your workflow prefers `npm run dev`. The preview host is
 * pinned to 127.0.0.1 because Vite otherwise binds IPv6 localhost only,
 * which fails the readiness probe below on some machines.
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:4173",
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: {
    command:
      "npm run build && npm run preview -- --host 127.0.0.1 --port 4173 --strictPort",
    url: "http://127.0.0.1:4173",
    reuseExistingServer: false,
    timeout: 180_000,
  },
});
