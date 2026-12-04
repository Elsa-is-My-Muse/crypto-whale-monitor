import { defineConfig, devices } from "@playwright/test";

const basePath = process.env.VITE_BASE_PATH || "/";
export default defineConfig({
  testDir: "./demo-e2e",
  outputDir: "test-results-demo",
  workers: 1,
  timeout: 30000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: `http://127.0.0.1:4173${basePath}`,
    locale: "en-US",
    trace: "retain-on-failure",
    ...devices["Desktop Chrome"],
    channel: process.env.CWM_BROWSER_CHANNEL,
    viewport: { width: 1440, height: 1100 },
  },
  webServer: {
    command: "npm run preview:demo -- --port 4173 --strictPort",
    url: `http://127.0.0.1:4173${basePath}`,
    reuseExistingServer: false,
    timeout: 30000,
  },
});
