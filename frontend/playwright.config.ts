import { defineConfig } from "@playwright/test";
import { PORT, SERVER_ENV } from "./e2e/env";

export default defineConfig({
  testDir: "e2e",
  workers: 1,
  timeout: 60_000,
  use: {
    baseURL: `http://localhost:${PORT}`,
    locale: "de-DE",
    timezoneId: "Europe/Berlin",
    // Ohne eigenen Download: ein vorhandenes Chromium angeben.
    launchOptions: { executablePath: process.env.PW_CHROMIUM },
  },
  webServer: {
    command: "sh ../scripts/e2e-server.sh",
    url: `http://localhost:${PORT}/api/health`,
    env: SERVER_ENV,
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
