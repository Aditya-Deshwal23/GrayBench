// Playwright (chromium only): smoke + keyboard + axe + layout-shift against the read-only API and
// `vite preview` (build first: make console-e2e). The "screenshots" project writes documentation
// images to docs/design/screens/ (make console-screens). Existing servers on the ports are reused.
import { defineConfig, devices } from "@playwright/test";

const WEB = "http://127.0.0.1:4173";

export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: WEB,
    viewport: { width: 1440, height: 900 },
    trace: "off",
  },
  projects: [
    {
      name: "smoke",
      testIgnore: /screenshots\.spec\.ts/,
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } },
    },
    {
      name: "screenshots",
      testMatch: /screenshots\.spec\.ts/,
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1440, height: 900 },
        deviceScaleFactor: 1,
      },
    },
  ],
  webServer: [
    {
      command:
        "cd ../.. && .venv/bin/python -m uvicorn console.api.app:app --host 127.0.0.1 --port 8787 --log-level warning",
      url: "http://127.0.0.1:8787/",
      reuseExistingServer: true,
      timeout: 60_000,
    },
    {
      command: "npx --no-install vite preview --port 4173 --strictPort",
      url: WEB,
      reuseExistingServer: true,
      timeout: 60_000,
    },
  ],
});
