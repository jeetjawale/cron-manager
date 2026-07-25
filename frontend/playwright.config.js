/* global process */
import { defineConfig } from "@playwright/test";

const backendPort = process.env.E2E_BACKEND_PORT || "5001";
const frontendPort = process.env.E2E_FRONTEND_PORT || "4173";
const frontendUrl = `http://127.0.0.1:${frontendPort}`;
const backendUrl = `http://127.0.0.1:${backendPort}`;

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  fullyParallel: false,
  workers: 1,
  use: {
    baseURL: frontendUrl,
    headless: true,
    channel: "chrome",
  },
  webServer: [
    {
      command: "venv/bin/python scripts/run_e2e_server.py",
      url: `${backendUrl}/api/health`,
      reuseExistingServer: !process.env.CI,
      cwd: "../backend",
      env: {
        ...process.env,
        E2E_BACKEND_PORT: backendPort,
        E2E_FRONTEND_URL: frontendUrl,
      },
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${frontendPort}`,
      url: frontendUrl,
      reuseExistingServer: !process.env.CI,
      cwd: ".",
      env: {
        ...process.env,
        VITE_API_URL: backendUrl,
      },
    },
  ],
});
