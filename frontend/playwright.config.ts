import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  timeout: 90000,
  workers: 1,
  webServer: process.env.E2E_URL
    ? undefined
    : {
        command: "npm run preview -- --port 4174",
        url: "http://127.0.0.1:4174",
        reuseExistingServer: false,
      },
  outputDir: "../artifacts/dashboard-tests",
  use: {
    channel: "chrome",
    baseURL: process.env.E2E_URL || "http://127.0.0.1:4174",
    viewport: { width: 1440, height: 960 },
    screenshot: "only-on-failure",
  },
});
