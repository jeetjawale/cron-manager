/* global process */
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
  await page.getByPlaceholder("jeet").fill(username);
  await page.getByPlaceholder("••••••••").fill(password);
  await page.getByRole("button", { name: "Sign In" }).click();
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem("cm_token")))
    .not.toBeNull();
  await finishOnboarding(page, request);
  await page.goto("/jobs");
  await expect(page.getByRole("heading", { name: "Jobs" })).toBeVisible();
}

test("password change forces reauth and clears the browser session", async ({
  page,
  request,
}) => {
  await registerUser(request, "alice_pw", "Password123!");
  await loginViaUi(page, request, "alice_pw", "Password123!");

  const dialogs = [];
  page.on("dialog", async (dialog) => {
    dialogs.push(dialog.message());
    await dialog.accept();
  });

  await page.goto("/account");
  await page.getByPlaceholder("Current password").fill("Password123!");
  await page.getByPlaceholder("New password").fill("Password456!");
  await page.getByRole("button", { name: "Update" }).click();

  await expect(page).toHaveURL(/\/login$/);
  await expect.poll(() => page.evaluate(() => localStorage.getItem("cm_token"))).toBeNull();
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem("cm_user")))
    .toBeNull();
  expect(dialogs).toContain("Password updated. Please sign in again.");

  await page.goto("/account");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByText("Sign in to your account")).toBeVisible();
});

test("logout and login recreate the live-log socket with the new auth state", async ({
  page,
  request,
}) => {
  await registerUser(request, "alice_socket", "Password123!");
  await registerUser(request, "bob_socket", "Password123!");

  await loginViaUi(page, request, "alice_socket", "Password123!");

  const firstSocket = await page.evaluate(async () => {
    const { getLiveLogSocket } = await import("/src/components/liveLogSocket.js");
    const socket = getLiveLogSocket();
    await new Promise((resolve, reject) => {
      if (socket.connected) {
        resolve();
        return;
      }
      socket.once("connect", resolve);
      socket.once("connect_error", (err) => reject(new Error(String(err))));
    });

    window.__e2eOldSocket = socket;
    return {
      id: socket.id,
      token: socket.io.opts.query.token,
      connected: socket.connected,
    };
  });

  expect(firstSocket.connected).toBeTruthy();
  expect(firstSocket.token).toBeTruthy();

  await page.getByTitle("Logout").click();
  await expect(page).toHaveURL(/\/login$/);
  await expect.poll(() => page.evaluate(() => localStorage.getItem("cm_token"))).toBeNull();
  await expect
    .poll(() => page.evaluate(() => window.__e2eOldSocket?.connected ?? true))
    .toBe(false);

  await loginViaUi(page, request, "bob_socket", "Password123!");

  const secondSocket = await page.evaluate(async () => {
    const { getLiveLogSocket } = await import("/src/components/liveLogSocket.js");
    const socket = getLiveLogSocket();
    await new Promise((resolve, reject) => {
      if (socket.connected) {
        resolve();
        return;
      }
      socket.once("connect", resolve);
      socket.once("connect_error", (err) => reject(new Error(String(err))));
    });

    return {
      sameInstance: socket === window.__e2eOldSocket,
      id: socket.id,
      token: socket.io.opts.query.token,
      connected: socket.connected,
    };
  });

  expect(secondSocket.connected).toBeTruthy();
  expect(secondSocket.sameInstance).toBe(false);
  expect(secondSocket.token).toBeTruthy();
  expect(secondSocket.token).not.toBe(firstSocket.token);
  expect(secondSocket.id).not.toBe(firstSocket.id);
});
