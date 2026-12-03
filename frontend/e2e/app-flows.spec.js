/* global process, Buffer */
import { readFile } from "node:fs/promises";
import { expect, test } from "@playwright/test";

const API_URL = `http://127.0.0.1:${process.env.E2E_BACKEND_PORT || "5001"}`;
const BOOTSTRAP_TOKEN =
  process.env.TEST_INITIAL_ADMIN_BOOTSTRAP_TOKEN || "example-test-bootstrap-token";

async function registerUser(request, username, password) {
  const response = await request.post(`${API_URL}/api/auth/register`, {
    headers: {
      "X-Forwarded-For": `e2e-${username}`,
    },
    data: { username, password, bootstrap_token: BOOTSTRAP_TOKEN },
  });
  expect(response.ok(), await response.text()).toBeTruthy();
  return response.json();
}

async function loginApi(request, username, password) {
  const response = await request.post(`${API_URL}/api/auth/login`, {
    data: { username, password },
  });
  expect(response.ok()).toBeTruthy();
  return response.json();
}

async function ensureAdminUser(request, username, password) {
  const session = await registerUser(request, username, password);
  if (session.role === "admin") return session;

  const bootstrapAdmin = await loginApi(request, "seed_admin", "Password123!");
  const usersResponse = await request.get(`${API_URL}/api/auth/users`, {
    headers: {
      Authorization: `Bearer ${bootstrapAdmin.token}`,
    },
  });
  expect(usersResponse.ok()).toBeTruthy();
  const users = await usersResponse.json();
  const user = users.find((candidate) => candidate.username === username);
  expect(user).toBeTruthy();

  const promoteResponse = await request.put(
    `${API_URL}/api/auth/users/${user.id}/role`,
    {
      headers: {
        Authorization: `Bearer ${bootstrapAdmin.token}`,
      },
      data: { role: "admin" },
    },
  );
  expect(promoteResponse.ok()).toBeTruthy();

  const refreshed = await loginApi(request, username, password);
  expect(refreshed.role).toBe("admin");
  return refreshed;
}

async function createJobApi(request, token, job) {
  const response = await request.post(`${API_URL}/api/jobs/`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
    data: {
      job_type: "shell",
      enabled: 0,
      env_vars: "{}",
      tags: "[]",
      retry_count: 0,
      retry_delay: 60,
      timeout_seconds: 10,
      notify_on_fail: 0,
      notify_on_recover: 0,
      ...job,
    },
  });
  expect(response.ok()).toBeTruthy();
  return response.json();
}

async function finishOnboarding(page, request) {
  const token = await page.evaluate(() => localStorage.getItem("cm_token"));
  if (!token) {
    throw new Error("missing auth token");
  }

  const response = await request.post(`${API_URL}/api/auth/onboarding/complete`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });
  expect(response.ok()).toBeTruthy();

  await page.evaluate(() => {
    localStorage.setItem("cm_onboarded", "1");
    window.dispatchEvent(new Event("cm-auth-changed"));
  });
}

async function loginViaUi(page, request, username, password) {
  await page.goto("/login");
  await page.getByPlaceholder("admin").fill(username);
  await page.getByPlaceholder("••••••••").fill(password);
  await page.getByRole("button", { name: "Sign In" }).click();
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem("cm_token")))
    .not.toBeNull();
  await finishOnboarding(page, request);
  await page.goto("/jobs");
  await expect(page.getByRole("heading", { name: "Jobs" })).toBeVisible();
}

function jobCard(page, name) {
  return page.locator("div.card").filter({ has: page.getByText(name, { exact: true }) }).first();
}

function pipelineCard(page, name) {
  return page.locator("div.card").filter({ has: page.getByText(name, { exact: true }) }).first();
}

test("first admin setup and regular user onboarding", async ({
  page,
}) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Register" }).click();
  await page.getByLabel("Username", { exact: true }).fill("seed_admin");
  await page.getByLabel("Password", { exact: true }).fill("Password123!");
  await page.getByLabel("Bootstrap token (first account only)").fill(BOOTSTRAP_TOKEN);
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page).toHaveURL(/\/onboarding$/);
  await expect.poll(() => page.evaluate(() => localStorage.getItem("cm_role"))).toBe("admin");
  await page.evaluate(() => localStorage.clear());
  await page.context().clearCookies();
  const username = "onboard_user";
  await page.goto("/login");
  await page.getByRole("button", { name: "Register" }).click();
  await page.getByPlaceholder("admin").fill(username);
  await page.getByPlaceholder("••••••••").fill("Password123!");
  await page.getByRole("button", { name: "Create Account" }).click();

  await expect(page).toHaveURL(/\/onboarding$/);
  await page.getByRole("button", { name: "Skip setup →" }).click();

  await expect(page).toHaveURL(/\/jobs$/);
  await expect(page.getByRole("heading", { name: "Jobs" })).toBeVisible();

  await page.goto("/");
  await expect(page).toHaveURL(/\/jobs$/);

  await page.goto("/users");
  await expect(page.getByText("Access Denied")).toBeVisible();
  await expect(page.getByText("Only admins can manage users")).toBeVisible();
});

test("admin can create, run, export, delete, and restore a job", async ({
  page,
  request,
}) => {
  const admin = await ensureAdminUser(request, "admin_jobs", "Password123!");
  await loginViaUi(page, request, "admin_jobs", "Password123!");

  await page.goto("/jobs");
  await page.getByRole("button", { name: /New Job/ }).first().click();
  await page.getByPlaceholder("Daily Backup").fill("Playwright Backup Job");
  await page.getByPlaceholder("/usr/bin/backup.sh").fill("echo playwright-backup");
  await page.getByPlaceholder("0 9 * * 1-5").fill("* * * * *");
  await page.getByRole("button", { name: "Create Job" }).click();

  await expect(page.getByText("Playwright Backup Job", { exact: true })).toBeVisible();

  const createdCard = jobCard(page, "Playwright Backup Job");
  await createdCard.getByTitle("Run now").click();
  const liveOutputDialog = page.locator("div.a-pop").filter({
    has: page.getByText("Live Output"),
  });
  await expect(liveOutputDialog.getByText("Live Output")).toBeVisible();
  await expect(
    liveOutputDialog.getByText("Completed with exit code 0").first(),
  ).toBeVisible();
  await liveOutputDialog.locator("button").last().click();
  await expect(page.getByText("Live Output")).toBeHidden();

  await page.goto("/backup");
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export JSON" }).click();
  const download = await downloadPromise;
  const backupRaw = await readFile(await download.path(), "utf8");

  page.once("dialog", (dialog) => dialog.accept());
  await page.goto("/jobs");
  await jobCard(page, "Playwright Backup Job").getByTitle("Delete").click();
  await expect(page.getByText("Playwright Backup Job", { exact: true })).toHaveCount(0);

  await page.goto("/backup");
  await page.locator('input[type="file"]').setInputFiles({
    name: "backup.json",
    mimeType: "application/json",
    buffer: Buffer.from(backupRaw, "utf8"),
  });
  await expect(page.getByText(/Imported \d+ jobs/)).toBeVisible();

  await page.goto("/jobs");
  await expect(page.getByText("Playwright Backup Job", { exact: true })).toBeVisible();

  expect(admin.role).toBe("admin");
});

test("admin can create and run a pipeline from existing jobs", async ({
  page,
  request,
}) => {
  const admin = await ensureAdminUser(request, "admin_pipeline", "Password123!");
  await createJobApi(request, admin.token, {
    name: "Pipeline Job A",
    command: "echo pipeline-a",
    cron_expr: "* * * * *",
  });
  await createJobApi(request, admin.token, {
    name: "Pipeline Job B",
    command: "echo pipeline-b",
    cron_expr: "* * * * *",
  });

  await loginViaUi(page, request, "admin_pipeline", "Password123!");

  await page.goto("/pipelines");
  await page.getByRole("button", { name: /New Pipeline/ }).first().click();
  await page.getByPlaceholder("Deploy Production").fill("Playwright Pipeline");
  await page.getByRole("button", { name: "+ Add Step" }).click();
  await page.getByRole("button", { name: "+ Add Step" }).click();

  const selects = page.locator("select.inp");
  await selects.nth(0).selectOption({ label: "Pipeline Job A" });
  await selects.nth(1).selectOption({ label: "Pipeline Job B" });
  await page.getByRole("button", { name: "Create Pipeline" }).click();

  await expect(page.getByText("Playwright Pipeline", { exact: true })).toBeVisible();

  const card = pipelineCard(page, "Playwright Pipeline");
  await card.getByTitle("Run pipeline").click();
  await card.getByTitle("View run history").click();
  await expect(card.getByText("Recent Runs")).toBeVisible();
  await expect(card.getByText("success")).toBeVisible();
});
